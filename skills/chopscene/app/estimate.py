"""Time estimates for the whole workflow and for each step.

Every estimate starts from a rough starting guess for an average laptop and is replaced by what this computer
actually measured the last time it did the same kind of work (stored in calibration.json in ChopScene's own folder), so the numbers
get more accurate the more you use ChopScene. While a job runs, the current step is also re-estimated from its
own live speed.
"""
from __future__ import annotations

import json
import math
import threading
import time

from . import brand, config, transcribe
from . import render
from .resources import governor

STAGES = ["download", "transcribe", "analyze", "render", "check"]

_lock = threading.Lock()
_cache: dict | None = None

# --- starting guesses, measured on a 4-core / 8-thread laptop; scaled for other CPUs -------------------------
WHISPER_SPEED = {   # seconds of work per second of audio, original engine
    "tiny": 0.15, "base": 0.22, "small": 0.35, "medium": 1.1, "large": 2.6}
FASTER_FACTOR = 0.55      # faster-whisper int8, one part at a time, relative to the original engine (measured 0.58)
RENDER_RATE = {"signature": 0.62, "fullbleed": 0.58, "blurframe": 0.68, "cinema": 0.58, "creator": 0.58, "aurora": 0.8, "highlighter": 0.65, "wavecut": 0.73,
               "letterwindow": 0.78, "movingbox": 0.63, "stickerpop": 0.6, "bigword": 0.6, "tinytype": 0.85, "redcircle": 0.9, "emojibeat": 0.77, "speechbubble": 1.28,
               "curvedwords": 0.61, "chunkycartoon": 0.8, "chalkoutline": 1.01, "blackoutword": 1.07, "hookcard": 0.83, "crossedtape": 0.76, "questionsticker": 1.04, "diagonalcut": 0.97,
               "tornsplit": 0.65, "golddust": 0.94, "glitchcut": 0.74, "liquidglass": 1.08, "duotone": 0.84, "chatbubbles": 0.85, "camcorder": 0.64, "holographic": 0.7,
               "voltage": 0.65, "neonnight": 0.85, "voicering": 1.14, "peachhaze": 0.8, "torncollage": 0.99, "bento": 0.76, "neobrutal": 1.08, "infront": 2.81,
               "behindspeaker": 2.85, "popcutout": 3.17, "neonoutline": 3.51, "ghostwords": 2.47, "freezepaint": 1.62}
PICK_SECONDS = (45.0, 60.0)   # Claude picking the moments: this long plus this much per hour of video
CHECK_SECONDS = 45.0         # Claude looking at the finished clips
ENHANCE_FACTOR = 1.25      # the "Better" quality setting (sharper resize, more careful encoder settings) vs Standard (measured: 1.05x to 1.5x depending on the design)
TRACK_RATE = 0.22         # finding the speaker costs about this many seconds per second of clip (face detector, measured)
CLIP_FACTOR = 1.6         # a video usually yields about duration / (average clip length x 1.6) clips


def _path():
    return config.HOME / "calibration.json"


def _load() -> dict:
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(_path().read_text(encoding="utf-8"))
        except Exception:
            _cache = {}
    return _cache


def record(key: str, value: float) -> None:
    """Remember a measured rate (seconds per unit) for this kind of work on this machine."""
    if not (value > 0 and math.isfinite(value)):
        return
    with _lock:
        c = _load()
        old = c.get(key)
        c[key] = {"rate": value if not old else round(0.5 * old["rate"] + 0.5 * value, 5),
                  "n": (old["n"] + 1) if old else 1, "t": int(time.time())}
        try:
            _path().parent.mkdir(parents=True, exist_ok=True)
            _path().write_text(json.dumps(c, indent=1), encoding="utf-8")
        except OSError:
            pass


def _rate(key: str, prior: float) -> tuple[float, bool]:
    c = _load().get(key)
    return (c["rate"], True) if c else (prior, False)


def _cpu_scale() -> float:
    """>1 means slower than the machine the starting guesses came from."""
    n = max(1, governor.snap.logical)
    return min(3.0, max(0.5, (8 / n) ** 0.7))


def clip_count(duration: float, length: dict) -> int:
    avg = (length["min"] + length["max"]) / 2
    return max(1, int(round(duration / (avg * CLIP_FACTOR))))


def engine_in_use() -> str:
    pref = transcribe.engine_preference()
    return "faster" if pref in ("auto", "faster") and transcribe.faster_available() else "original"


def pick_guess(audio: float) -> float:
    return PICK_SECONDS[0] + PICK_SECONDS[1] * audio / 3600


def estimate(duration: float, opts: dict, *, download_bytes: float | None = None, test_mode: bool = False,
             clips: list[dict] | None = None, skip_download: bool = True) -> dict:
    """Seconds per step for a video `duration` seconds long. `clips` (start/end) refines titles and rendering
    once the real clips are known."""
    limit = config.TEST_SECONDS if (test_mode or opts.get("test_mode")) else None
    audio = min(duration, limit or duration)
    st: dict[str, dict] = {}

    # download
    if not skip_download and download_bytes:
        bps, learned = _rate("download", 4e6)
        st["download"] = {"est": download_bytes / bps, "learned": learned}
    else:
        st["download"] = {"est": 0.0, "learned": True}

    # transcription
    eng = engine_in_use()
    model = opts.get("whisper_model", "small")
    prior = WHISPER_SPEED.get(model, 0.5) * (FASTER_FACTOR if eng == "faster" else 1.0) * _cpu_scale()
    if eng == "faster":
        prior /= max(1.0, min(1.55, 0.85 + 0.25 * governor.workers_for("whisper", transcribe.RAM_FASTER.get(model, 3) * 1024 ** 3)))   # measured: 3 parts at once = 1.6x
    rate, learned = _rate(f"transcribe:{eng}:{model}", prior)
    st["transcribe"] = {"est": audio * rate + 6, "learned": learned}

    # clips
    length = next((c for c in config.CLIP_LENGTHS if c["id"] == opts.get("clip_length")), config.CLIP_LENGTHS[1])
    if clips is not None:
        n_clips = max(1, len(clips))
        clip_seconds = sum(c["end"] - c["start"] for c in clips) or n_clips * (length["min"] + length["max"]) / 2
    else:
        n_clips = 1 if limit else clip_count(audio, length)      # a test run makes one clip
        clip_seconds = n_clips * (length["min"] + length["max"]) / 2

    # Claude: picking and naming the moments, checking the clips
    rate, learned = _rate("pick", 1.0)
    st["analyze"] = {"est": pick_guess(audio) * rate, "learned": learned}
    rate, learned = _rate("check", CHECK_SECONDS)
    st["check"] = {"est": rate if config.check_clips() else 0.0, "learned": learned}

    # rendering
    fmt = opts.get("format", "fullbleed")
    better = opts.get("enhance", "better") == "better"
    rrate, learned = _rate(f"render:{fmt}:better" if better else f"render:{fmt}",
                           RENDER_RATE.get(fmt, 0.55) * _cpu_scale() * (ENHANCE_FACTOR if better else 1.0))
    if not learned and fmt in render.CROPPING and opts.get("follow", True):
        rrate += TRACK_RATE * _cpu_scale()            # a measured rate already includes the time spent finding the speaker
    extra = brand.trailing_seconds() * n_clips if opts.get("outro") else 0.0
    st["render"] = {"est": (clip_seconds + extra) * rrate + 2 * n_clips, "learned": learned}

    total = sum(s["est"] for s in st.values())
    return {"stages": st, "total": total, "clips": n_clips, "engine": eng,
            "learned": all(s["learned"] for k, s in st.items() if s["est"] > 0)}


def remaining(est: dict, current: str, frac: float, stage_elapsed: float) -> float:
    """Seconds left for a running job: what the current step still needs, plus the steps after it."""
    stages = est["stages"]
    cur = stages.get(current, {"est": 0.0})
    left = cur["est"] * (1 - frac)
    if frac > 0.04 and stage_elapsed > 4:        # trust the live speed more and more as the step progresses
        live = stage_elapsed * (1 - frac) / frac
        w = min(1.0, frac / 0.3)
        left = w * live + (1 - w) * left
    later = STAGES[STAGES.index(current) + 1:] if current in STAGES else []
    return max(0.0, left + sum(stages[s]["est"] for s in later if s in stages))


def slices(est: dict) -> dict[str, tuple[float, float]]:
    """Share of the progress bar each step gets: proportional to how long it is expected to take
    (with a small floor so quick steps stay visible)."""
    weights = {s: max(est["stages"][s]["est"], 0.0) for s in STAGES}
    floor = max(est["total"], 1.0) * 0.015
    for s in STAGES:
        if s != "download" or weights[s] > 0:
            weights[s] = max(weights[s], floor)
    tot = sum(weights.values()) or 1.0
    out, pos = {}, 0.0
    for s in STAGES:
        span = weights[s] / tot
        out[s] = (round(pos, 4), round(span, 4))
        pos += span
    return out
