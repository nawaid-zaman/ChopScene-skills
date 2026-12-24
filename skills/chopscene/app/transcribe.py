"""Speech to text with word-level timestamps.

Two engines run the same OpenAI Whisper models:

* ``original``  the reference openai-whisper implementation (one decode at a time).
* ``faster``    faster-whisper (CTranslate2, int8 on CPU): the same weights, much less time and RAM. It can also split a
                long recording at quiet moments and decode the pieces in parallel, with the number of pieces decided
                by the Resource Governor from the free RAM and CPU of the machine it runs on.

If the faster engine is not available (not installed, offline model download), the original engine is used.
"""
from __future__ import annotations

import gc
import logging
import os
import threading
import wave
from pathlib import Path
from typing import Callable

import numpy as np

from . import cancel
from .config import find_binary
from .ffutil import run_ffmpeg
from .resources import GB, governor

log = logging.getLogger("chopscene.transcribe")

_models: dict[str, object] = {}
_fw_models: dict[tuple, object] = {}
_lock = threading.Lock()
_decode_lock = threading.Lock()

DEFAULT_ENGINE = "auto"       # faster-whisper when installed (checked: same text and timings as the original, 1.7-2.7x quicker)
FW_NAMES = {"tiny": "tiny", "base": "base", "small": "small", "medium": "medium", "large": "large-v3"}
# approximate RAM one decode needs, in GB
RAM_ORIGINAL = {"tiny": 1.0, "base": 1.3, "small": 2.5, "medium": 5.5, "large": 10.5}
RAM_FASTER = {"tiny": 0.5, "base": 0.7, "small": 1.2, "medium": 2.8, "large": 5.0}
CHUNK_SECONDS = 150.0       # target piece length for parallel decoding
OVERLAP = 1.0               # each piece also hears this much of its neighbours; words are assigned by midpoint
MIN_PARALLEL_SECONDS = 240  # shorter recordings are not worth splitting


def _belongs_to_last(raw: str, words: list[dict]) -> bool:
    """Speech recognition hands out "24-hour" and "a.m." in pieces. A piece starts without a space, and with a sign."""
    return bool(words and raw and not raw[0].isspace() and not raw.strip()[:1].isalnum())


def _device() -> str:
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"


def engine_preference() -> str:
    e = (os.environ.get("CHOPSCENE_ENGINE") or DEFAULT_ENGINE).strip().lower()
    return e if e in ("auto", "faster", "original") else DEFAULT_ENGINE


def faster_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def get_model(name: str):
    """The original engine's model (also used to pre-load it before the progress bar starts)."""
    with _lock:
        if name not in _models:
            import whisper

            _models[name] = whisper.load_model(name, device=_device())
        return _models[name]


def extract_audio(src: str | Path, out: str | Path, start: float = 0.0, duration: float | None = None) -> None:
    find_binary("ffmpeg")
    args = []
    if start:
        args += ["-ss", f"{start:.3f}"]
    if duration:
        args += ["-t", f"{duration:.3f}"]
    run_ffmpeg([*args, "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(out)])


# --------------------------------------------------------------------------- #
# public entry point
# --------------------------------------------------------------------------- #
def release_if_tight() -> None:
    """Let go of the loaded speech model (1 to 10 GB) when this computer needs the memory for the next steps.
    With plenty of memory it stays loaded, so the next transcription starts at once."""
    free, total = governor.free_ram(), governor.snap.ram_total
    if free >= max(6 * GB, 0.25 * total):
        return
    with _lock:
        if not _models and not _fw_models:
            return
        _models.clear()
        _fw_models.clear()
    gc.collect()
    log.info("speech model released: %.1f GB was free, now %.1f GB", free / GB, governor.free_ram() / GB)


def transcribe_words(audio: str | Path, model_name: str, language: str | None = "en",
                     on_progress: Callable[[float], None] | None = None) -> list[dict]:
    """Return [{w, s, e}, ...] with times in seconds from the start of `audio`."""
    return transcribe_run(audio, model_name, language, on_progress)[0]


def transcribe_run(audio: str | Path, model_name: str, language: str | None = "en",
                   on_progress: Callable[[float], None] | None = None,
                   engine: str | None = None, on_note: Callable[[str], None] | None = None) -> tuple[list[dict], dict]:
    """Like transcribe_words, but also says which engine ran and how it was split: ``(words, meta)``."""
    pref = engine or engine_preference()
    if pref in ("auto", "faster") and faster_available():
        try:
            return _faster(audio, model_name, language, on_progress, on_note)
        except cancel.Cancelled:
            raise
        except Exception as exc:  # offline model download, unsupported CPU ...
            if pref == "faster":
                raise
            log.warning("faster engine failed, using the original: %s", exc)
            if on_note:
                on_note("The faster engine was not available, using the standard one")
    words = _original(audio, model_name, language, on_progress)
    return words, {"engine": "original", "workers": 1, "chunks": 1, "model": model_name}


# --------------------------------------------------------------------------- #
# original engine
# --------------------------------------------------------------------------- #
def _original(audio, model_name, language, on_progress) -> list[dict]:
    import tqdm as tqdm_module
    import whisper  # noqa: F401  (ensures whisper.transcribe is importable)

    model = get_model(model_name)
    ev = cancel.current_event()          # the worker's cancel flag, captured for the helper thread
    abandoned = threading.Event()
    box: dict = {}

    def work() -> None:
        # One decode at a time: Whisper installs hooks on the shared model, so two decodes must never overlap.
        with _decode_lock:
            if abandoned.is_set():
                return
            original = tqdm_module.tqdm   # always the real tqdm here: the patch below is only applied under this lock

            class Reporting(original):
                def update(self, n=1):
                    if abandoned.is_set() or (ev is not None and ev.is_set()):
                        raise cancel.Cancelled()
                    out = super().update(n)
                    if on_progress and self.total:
                        on_progress(min(1.0, self.n / self.total))
                    return out

            tqdm_module.tqdm = Reporting
            try:
                box["result"] = model.transcribe(
                    str(audio),
                    word_timestamps=True,
                    language=language,
                    fp16=_device() == "cuda",
                    condition_on_previous_text=False,
                    verbose=False,
                )
            except BaseException as exc:  # handed back to the calling thread
                box["err"] = exc
            finally:
                tqdm_module.tqdm = original

    # Whisper only yields between 30-second windows, which can take a while on a slow CPU. Running it in a
    # helper thread lets Cancel return at once; the helper then stops at its next window without blocking anything.
    helper = threading.Thread(target=work, daemon=True)
    helper.start()
    while helper.is_alive():
        helper.join(0.25)
        if ev is not None and ev.is_set():
            abandoned.set()
            raise cancel.Cancelled()
    if "err" in box:
        raise box["err"]

    words = []
    for seg in box["result"].get("segments", []):
        for w in seg.get("words", []):
            text = w["word"].strip()
            if _belongs_to_last(w["word"], words):
                words[-1].update(w=words[-1]["w"] + text, e=round(float(w["end"]), 3))
                continue
            if text:
                words.append({"w": text, "s": round(float(w["start"]), 3), "e": round(float(w["end"]), 3)})
    return words


# --------------------------------------------------------------------------- #
# faster engine (+ parallel pieces)
# --------------------------------------------------------------------------- #
def _load_pcm(path: str | Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        if w.getframerate() != 16000 or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise RuntimeError("Unexpected audio format.")
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16)


def plan_pieces(pcm: np.ndarray, workers: int, target: float = CHUNK_SECONDS) -> list[tuple[float, float]]:
    """Cut points chosen at the quietest moment near each multiple of `target` seconds.
    Returns (start, end) pairs that tile the recording without gaps."""
    sr = 16000
    total = len(pcm) / sr
    if workers <= 1 or total < MIN_PARALLEL_SECONDS:
        return [(0.0, total)]
    n = max(2, int(round(total / target)))
    n = max(n, workers)                       # at least one piece per worker
    hop = int(0.05 * sr)
    frames = len(pcm) // hop
    energy = np.sqrt(np.mean(pcm[: frames * hop].astype(np.float32).reshape(frames, hop) ** 2, axis=1))
    smooth = np.convolve(energy, np.ones(6) / 6, mode="same")          # ~0.3 s windows
    cuts = [0.0]
    for k in range(1, n):
        ideal = total * k / n
        lo, hi = int(max(cuts[-1] + 20, ideal - 12) / 0.05), int(min(total - 20, ideal + 12) / 0.05)
        if hi <= lo:
            cuts.append(ideal)
            continue
        cuts.append((lo + int(np.argmin(smooth[lo:hi]))) * 0.05)
    cuts.append(total)
    return [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]


def _fw_model(name: str, workers: int, threads: int):
    import faster_whisper

    key = (name, workers, threads)
    with _lock:
        if key not in _fw_models:
            _fw_models.clear()      # only ever keep one; they are large
            gpu = _device() == "cuda"
            _fw_models[key] = faster_whisper.WhisperModel(
                FW_NAMES.get(name, name), device="cuda" if gpu else "cpu",
                compute_type="float16" if gpu else "int8", cpu_threads=threads, num_workers=workers)
        return _fw_models[key]


def _faster(audio, model_name, language, on_progress, on_note) -> tuple[list[dict], dict]:
    gpu = _device() == "cuda"
    pcm = _load_pcm(audio)
    total = len(pcm) / 16000
    if total < 1:
        return [], {"engine": "faster", "workers": 1, "chunks": 1, "model": model_name}
    ram_each = RAM_FASTER.get(model_name, 3.0) * GB
    workers = 1 if gpu else governor.workers_for("whisper", ram_each)
    pieces = plan_pieces(pcm, workers)
    workers = min(workers, len(pieces))
    threads = governor.threads_for("whisper", workers)
    if on_note:
        on_note(f"Loading Whisper “{model_name}”" + (" (the first run downloads it)" if not _fw_cached(model_name) else ""))
    model = _fw_model(model_name, workers, max(1, threads))
    if on_note:
        on_note("Listening to the video" + (f" · {workers} parts at once" if workers > 1 else ""))
    ev = cancel.current_event()
    abandoned = threading.Event()
    done_sec = [0.0] * len(pieces)
    lock = threading.Lock()
    lang_box = {"lang": language}

    def report() -> None:
        if on_progress:
            on_progress(min(1.0, sum(done_sec) / total))

    def run_piece(i: int) -> list[dict]:
        a, b = pieces[i]
        lo, hi = max(0.0, a - OVERLAP), min(total, b + OVERLAP)
        audio_arr = pcm[int(lo * 16000): int(hi * 16000)].astype(np.float32) / 32768.0
        if abandoned.is_set() or (ev is not None and ev.is_set()):
            raise cancel.Cancelled()
        governor.throttle("whisper")
        with governor.hold("whisper"):
            segs, info = model.transcribe(
                audio_arr, language=lang_box["lang"], word_timestamps=True, beam_size=BEAM_SIZE,
                condition_on_previous_text=False, vad_filter=False)
            if lang_box["lang"] is None:
                lang_box["lang"] = info.language
            out: list[dict] = []
            for seg in segs:
                if abandoned.is_set() or (ev is not None and ev.is_set()):
                    raise cancel.Cancelled()
                for w in (seg.words or []):
                    text = w.word.strip()
                    if not text:
                        continue
                    s, e = lo + float(w.start), lo + float(w.end)
                    mid = (s + e) / 2
                    if _belongs_to_last(w.word, out):
                        out[-1].update(w=out[-1]["w"] + text, e=round(e, 3))
                    elif (i == 0 or mid >= a) and (i == len(pieces) - 1 or mid < b):   # each word belongs to one piece
                        out.append({"w": text, "s": round(s, 3), "e": round(e, 3)})
                with lock:
                    done_sec[i] = min(b - a, max(0.0, seg.end - (a - lo)))
                    report()
            with lock:
                done_sec[i] = b - a
                report()
            return out

    results: list[list[dict] | None] = [None] * len(pieces)
    err: list[BaseException] = []

    def worker(idx_queue: list[int]) -> None:
        while True:
            with lock:
                if not idx_queue or err or abandoned.is_set():
                    return
                i = idx_queue.pop(0)
            try:
                results[i] = run_piece(i)
            except BaseException as exc:
                with lock:
                    err.append(exc)
                return

    queue = list(range(len(pieces)))
    if language is None and len(pieces) > 1:
        # find the language once, on the first piece, so every piece agrees
        try:
            results[0] = run_piece(0)
        except BaseException as exc:
            err.append(exc)
        queue = queue[1:]
    threads_list = [threading.Thread(target=worker, args=(queue,), daemon=True) for _ in range(workers)]
    for t in threads_list:
        t.start()
    while any(t.is_alive() for t in threads_list):
        for t in threads_list:
            t.join(0.2)
        if ev is not None and ev.is_set():
            abandoned.set()
            raise cancel.Cancelled()
    if err:
        raise err[0]
    words = [w for part in results for w in (part or [])]
    return words, {"engine": "faster", "workers": workers, "chunks": len(pieces), "model": model_name,
                   "threads": threads, "language": lang_box["lang"]}


BEAM_SIZE = int(os.environ.get("CHOPSCENE_BEAM", "5"))


def _fw_cached(model_name: str) -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache

        r = try_to_load_from_cache(f"Systran/faster-whisper-{FW_NAMES.get(model_name, model_name)}", "model.bin")
        return isinstance(r, str)
    except Exception:
        return False
