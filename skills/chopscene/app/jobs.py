"""Job store and the processing pipeline.

One background worker takes the projects one at a time; inside a project, and for renders started
from edits, the Resource Governor decides how much may run side by side on this computer.  Every job
is persisted as ChopScene/<video>/.work/job.json, so results survive a restart; the finished clips lie in
ChopScene/<video>/ under their own titles.
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import re
import shutil
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import brain, brand, cancel, config, desk, download, estimate, post, render, tracking, transcribe, upscale
from .ffutil import NO_SOUND, probe
from .resources import governor

log = logging.getLogger("chopscene")

_lock = threading.RLock()
_jobs: dict[str, dict] = {}
_words_cache: dict[str, list[dict]] = {}
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="chopscene")
# Renders started from edits run here, side by side if the Resource Governor says the machine can take it.
_render_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="chopscene-render")
_clip_locks: dict[tuple[str, str], threading.Lock] = {}
_crop_locks: dict[tuple[str, str], threading.Lock] = {}
_clock: dict[str, dict] = {}

STAGES = [
    {"id": "download", "label": "Get video"},
    {"id": "transcribe", "label": "Transcribe"},
    {"id": "analyze", "label": "Claude picks"},
    {"id": "render", "label": "Make clips"},
    {"id": "check", "label": "Claude checks"},
]


def _submit(jid: str, fn, *args) -> None:
    """Queue work for a job. Clears any old cancel request and binds the worker to the job."""
    cancel.clear(jid)

    def run() -> None:
        cancel.bind(jid)
        try:
            fn(*args)
        except cancel.Cancelled:
            pass  # already tidied up where it was raised
        finally:
            cancel.bind(None)
            _sweep_job(jid)
    _executor.submit(run)


# --------------------------------------------------------------------------- #
# persistence
# --------------------------------------------------------------------------- #
_dirs: dict[str, Path] = {}         # project id -> its working folder


def job_dir(jid: str) -> Path:
    return _dirs[jid]


def _safe_name(text: str, longest: int) -> str:
    """`text` as a file or folder name on any computer."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", text)
    name = re.sub(r"\s+", " ", name).strip(" .")[:longest].strip(" .")
    return f"{name} video" if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", name) else name


def new_folder(name: str) -> str:
    """Make the folder for a new video, named after it, and return the project's id."""
    jid = uuid.uuid4().hex[:10]
    base = _safe_name(name, max(20, min(60, 150 - len(str(config.FOLDER))))) or "Video"      # Windows allows 260 characters in all
    with _lock:
        config.prepare_folder()
        for n in range(1, 1000):
            top = config.FOLDER / (base if n == 1 else f"{base} ({n})")
            try:
                top.mkdir()
                break
            except FileExistsError:
                continue
        work = top / config.WORK
        work.mkdir()
        config.hide(work)
        _dirs[jid] = work
    return jid


def drop_folder(jid: str) -> None:
    """Remove a project's files. Anything the person put next to the clips stays, and then the folder does too."""
    work = _dirs.get(jid)
    if not work:
        return
    shutil.rmtree(work, ignore_errors=True)
    try:
        work.parent.rmdir()
    except OSError:
        pass


def publish(jid: str) -> None:
    """Show the finished clips in the video's folder under their titles. They are the same files as the ones in the
    working folder (hard links), so they take no extra space; where that is impossible they are copied."""
    with _lock:
        job = _jobs.get(jid)
        if not job:
            return
        top, changed = job_dir(jid).parent, False
        wanted: dict[str, tuple[dict, Path]] = {}
        for c in job["clips"]:
            src = job_dir(jid) / "clips" / f"{c['id']}.mp4"
            if not c.get("version") or not src.exists():
                continue
            base, n = _safe_name(c["title"], max(20, min(90, 240 - len(str(top))))) or c["id"], 1
            while (name := f"{base}.mp4" if n == 1 else f"{base} ({n}).mp4").lower() in wanted:
                n += 1
            wanted[name.lower()] = (c, src)
            c["_name"] = name
        for old in list(job.get("published") or []):          # renamed, deleted or replaced clips
            keep = wanted.get(old.lower())
            path = top / old
            if keep and keep[0]["_name"] == old and path.exists() and os.path.samefile(path, keep[1]):
                continue
            _unlink(path)
        names = []
        for c, src in wanted.values():
            path = top / c.pop("_name")
            stem, n = path.stem, 2
            while path.exists() and not os.path.samefile(path, src):          # the person's own file, or an old one still open in a player
                path = top / f"{stem} ({n}).mp4"
                n += 1
            if not path.exists():
                try:
                    os.link(src, path)
                except OSError:
                    shutil.copy2(src, path)
            names.append(path.name)
            if c.get("file") != path.name:
                c["file"], changed = path.name, True
        if changed or names != job.get("published"):
            job["published"] = names
            _save(job)


def _save(job: dict) -> None:
    path = job_dir(job["id"]) / "job.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job, indent=1), encoding="utf-8")
    tmp.replace(path)


def load_all() -> None:
    with _lock:
        for p in config.FOLDER.glob(f"*/{config.WORK}/job.json"):
            try:
                job = json.loads(p.read_text(encoding="utf-8"))
                _dirs[job["id"]] = p.parent
            except Exception:
                continue
            if job.get("status") in ("queued", "running"):
                job["status"] = "error"
                job["error"] = "ChopScene was closed while this was running. Press Resume to continue."
            for c in job.get("clips", []):
                if c.get("status") in ("queued", "rendering"):
                    c["status"] = "error"
                    c["error"] = "Interrupted. Re-render this clip."
                if (c.get("post") or {}).get("status") == "writing":
                    c["post"] = {"status": "ready", "text": c["post"]["text"]}
            _jobs[job["id"]] = job
            if job["status"] == "review" and job["origin"] == "chat":
                desk.tell("review", job["id"], _review_text(job))


def get(jid: str) -> dict:
    with _lock:
        if jid not in _jobs:
            raise KeyError(jid)
        return copy.deepcopy(_jobs[jid])


def list_jobs() -> list[dict]:
    with _lock:
        rows = sorted(_jobs.values(), key=lambda j: j["created"], reverse=True)
        return [{
            "id": j["id"], "name": j["name"], "status": j["status"], "created": j["created"],
            "clips": len(j.get("clips", [])), "duration": j.get("source", {}).get("duration"),
            "thumb": next((f"/media/{j['id']}/clips/{c['id']}.jpg?v={c['version']}"
                           for c in j.get("clips", []) if c.get("version")), None),
        } for j in rows]


def mutate(jid: str, fn) -> dict:
    with _lock:
        job = _jobs[jid]
        fn(job)
        _save(job)
        return job


def _set(jid: str, **fields) -> dict:
    return mutate(jid, lambda j: j.update(fields))


def _clip(job: dict, cid: str) -> dict:
    for c in job["clips"]:
        if c["id"] == cid:
            return c
    raise KeyError(cid)


def _set_clip(jid: str, cid: str, **fields) -> None:
    mutate(jid, lambda j: _clip(j, cid).update(fields))


# --------------------------------------------------------------------------- #
# creating jobs
# --------------------------------------------------------------------------- #
def create_job(jid: str, filename: str, source: Path | None, info: dict, options: dict,
               link: dict | None = None, origin: str = "page") -> dict:
    """`origin` says where the person is: on the page, or in the chat with Claude. `source` is the uploaded file, or None when the video still has to be downloaded from `link`."""
    job = {
        "id": jid,
        "name": (Path(filename).stem if not link else filename)[:80] or "Untitled",
        "origin": origin,
        "filename": filename,
        "created": time.time(),
        "status": "queued",
        "stage": "download" if link else "transcribe",
        "message": "Waiting to start",
        "progress": 0.0,
        "error": None,
        "options": options,
        "link": link,  # {"url": ..., "height": int | None}
        "source": {"file": source.name if source else None, "duration": info["duration"],
                   "width": info.get("width"), "height": info.get("height"),
                   "has_audio": info.get("has_audio", True)},
        "next_clip": 1,
        "approved": False,        # the person said OK to the chosen moments
        "repick": None,           # {"wish"}: other moments were asked for
        "seen": [],               # moments the person did not want
        "aside": [],              # the ones just put aside: they come back when Claude finds nothing else
        "note": None,
        "unchecked": False,       # Claude was away when the clips were finished
        "clips": [],
    }
    with _lock:
        _jobs[jid] = job
        _save(job)
    _submit(jid, _run_pipeline, jid)
    return get(jid)


def approve(jid: str, picks: list[dict]) -> None:
    """The person said OK. `picks` are the moments to keep, with whatever they changed: {"id", "start", "end", "title"}."""
    job = get(jid)
    if job["status"] != "review":
        raise ValueError("This project is not waiting for an OK.")
    kept = {}
    for p in picks:
        c = _clip(job, str(p.get("id")))
        s, e = float(p.get("start", c["start"])), float(p.get("end", c["end"]))
        _validate_range(job, s, e)
        title = str(p.get("title") or c["title"]).strip()[:120]
        kept[c["id"]] = {"start": round(s, 2), "end": round(e, 2), "title": title,
                         "by_user": (round(s, 2), round(e, 2), title) != (c["start"], c["end"], c["title"])}
    if not kept:
        raise ValueError("Keep at least one moment, or ask Claude for others.")

    def apply(j):
        j["clips"] = [{**c, **kept[c["id"]], "status": "queued", "message": "Waiting"} for c in j["clips"] if c["id"] in kept]
        j.update(approved=True, status="queued", message="Waiting to start", error=None)
    mutate(jid, apply)
    _submit(jid, _run_pipeline, jid)


def pick_others(jid: str, keep: list[str], wish: str) -> None:
    """Ask Claude for other moments. The ones in `keep` stay in the list."""
    if get(jid)["status"] != "review":
        raise ValueError("This project is not waiting for an OK.")

    def apply(j):
        aside = [c for c in j["clips"] if c["id"] not in keep]
        j["seen"] += [{k: c[k] for k in ("title", "start", "end")} for c in aside]
        j["clips"] = [c for c in j["clips"] if c["id"] in keep]
        j.update(repick={"wish": brain.clean_note(wish)}, aside=aside, note=None, status="queued", message="Waiting to start", error=None)
    mutate(jid, apply)
    _submit(jid, _run_pipeline, jid)


def retry(jid: str) -> None:
    for c in get(jid)["clips"]:
        cancel.clear_clip(jid, c["id"])  # clips cancelled earlier render again on resume

    def reset(j):
        j["status"], j["error"], j["message"] = "queued", None, "Waiting to start"
        for c in j["clips"]:
            if c["status"] == "error":            # cancelled or failed: it is made again, so do not call it cancelled any more
                c.update(status="queued", error=None, message="Waiting", progress=0.0)
    mutate(jid, reset)
    _submit(jid, _run_pipeline, jid)


def delete_job(jid: str) -> None:
    cancel.request(jid)
    _clock.pop(jid, None)
    desk.forget(jid)
    with _lock:
        job = _jobs.pop(jid, None)
        _words_cache.pop(jid, None)
    for name in (job or {}).get("published") or []:
        _unlink(job_dir(jid).parent / name)
    drop_folder(jid)


def _sweep_job(jid: str) -> None:
    """A project deleted while something still had its files open: remove what Windows would not let go of then."""
    with _lock:
        gone = jid not in _jobs
    if gone:
        drop_folder(jid)


# --------------------------------------------------------------------------- #
# the pipeline
# --------------------------------------------------------------------------- #
def _words(jid: str) -> list[dict]:
    if jid not in _words_cache:
        path = job_dir(jid) / "words.json"
        _words_cache[jid] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    return _words_cache[jid]


def _clip_words(jid: str, clip: dict) -> list[dict]:
    """The words to use for a clip. "Re-subtitle" replaces them only for the part it listened to, so when the clip
    is extended later the added part still gets its captions from the original transcript."""
    own = clip.get("custom_words")
    if own is None:
        return _words(jid)
    lo, hi = clip.get("custom_range") or ([own[0]["s"], own[-1]["e"]] if own else [clip["start"], clip["end"]])
    first, last = (own[0]["s"], own[-1]["e"]) if own else (hi, lo)
    before = [w for w in _words(jid) if (w["s"] + w["e"]) / 2 < lo and w["e"] <= first + 0.1]
    after = [w for w in _words(jid) if (w["s"] + w["e"]) / 2 > hi and w["s"] >= last - 0.1]
    return before + own + after


STAGE_IDS = [st["id"] for st in STAGES]


def _plan(jid: str) -> dict:
    """Estimate and progress-bar slices for what is still left to do in this project."""
    job = get(jid)
    opts, src = job["options"], job["source"]
    dur = float(src.get("duration") or 0.0)
    done_clips = [c for c in job["clips"]]
    todo = [c for c in done_clips if c["status"] != "ready"]
    link = job.get("link") or {}
    need_download = src["file"] is None
    guess = (link.get("size") or dur * 600_000) if need_download else None   # ~4.8 Mbit/s if the size is unknown
    est = estimate.estimate(dur, opts, download_bytes=guess, skip_download=not need_download,
                            clips=todo if done_clips else None)
    if (job_dir(jid) / "words.json").exists():
        est["stages"]["transcribe"]["est"] = 0.0
    if done_clips:
        if not job.get("repick"):
            est["stages"]["analyze"]["est"] = 0.0
        if not todo:
            est["stages"]["render"]["est"] = 0.0
    est["total"] = sum(v["est"] for v in est["stages"].values())
    return {"est": est, "slices": estimate.slices(est)}


def _begin(jid: str) -> dict:
    plan = _plan(jid)
    now = time.time()
    c = {"est": plan["est"], "slices": plan["slices"], "stage": None, "t": now, "t0": now, "actual": {}, "last": 0.0, "last_p": -1.0}
    _clock[jid] = c
    return c


def _progress(jid: str, stage: str, message: str, frac: float = 0.0) -> None:
    """Record progress inside one step (frac 0..1). Works out the overall percentage and the time left."""
    c = _clock.get(jid) or _begin(jid)
    now = time.time()
    if c["stage"] != stage:
        if c["stage"]:
            c["actual"][c["stage"]] = now - c["t"]
        c["stage"], c["t"], c["last_p"] = stage, now, -1.0
    frac = min(1.0, max(0.0, frac))
    start, span = c["slices"][stage]
    overall = round(start + span * frac, 4)
    if abs(overall - c["last_p"]) < 0.002 and now - c["last"] < 0.6 and c["last_p"] >= 0:
        return                                       # too small a change to bother the disk and the browser
    c["last"], c["last_p"] = now, overall
    rem = estimate.remaining(c["est"], stage, frac, now - c["t"])
    idx = STAGE_IDS.index(stage)
    eta = {"remaining": round(rem),
           "stages": {sid: {"est": round(c["est"]["stages"][sid]["est"]),
                            "actual": round(c["actual"][sid]) if sid in c["actual"] else None,
                            "elapsed": round(now - c["t"]) if sid == stage else None,
                            "state": "done" if i < idx else "now" if i == idx else "next"}
                      for i, sid in enumerate(STAGE_IDS)},
           "learned": c["est"].get("learned", False)}
    _set(jid, stage=stage, message=message, progress=overall, eta=eta)


def _pmap(fn, items: list, workers: int) -> list:
    """Run fn over items, up to `workers` at a time, keeping the caller's project/clip binding for cancelling."""
    if workers <= 1 or len(items) <= 1:
        out = []
        for it in items:
            cancel.check()
            out.append(fn(it))
        return out
    ctx = cancel.context()

    def run(item):
        cancel.bind(*ctx)
        try:
            return fn(item)
        finally:
            cancel.bind(None)
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="chopscene-par") as ex:
        futures = [ex.submit(run, it) for it in items]
        try:
            return [f.result() for f in futures]
        except BaseException:
            for f in futures:
                f.cancel()
            raise


def _clip_text(words: list[dict], start: float, end: float) -> str:
    return " ".join(w["w"] for w in words if start <= (w["s"] + w["e"]) / 2 <= end)


def _run_pipeline(jid: str) -> None:
    try:
        cancel.check()  # cancelled while still waiting in the queue
        _set(jid, status="running", error=None)
        _begin(jid)
        job = get(jid)
        opts = job["options"]

        # 0. download from a link (skipped for uploads, and on retry if the file is already there)
        if job["source"]["file"] is None:
            link = job["link"]
            _progress(jid, "download", "Contacting the site", 0.0)
            t_dl = time.time()
            path = download.download(
                link["url"], link.get("height"), job_dir(jid),
                on_progress=lambda f, msg: _progress(jid, "download", msg, f))
            took = time.time() - t_dl
            if took > 3:
                estimate.record("download", path.stat().st_size / took)
            _progress(jid, "download", "Reading the video", 1.0)
            info = probe(path)

            def store(j):
                j["source"].update(file=path.name, duration=info["duration"], width=info["width"],
                                   height=info["height"], has_audio=info["has_audio"], fps=info.get("fps"))
            mutate(jid, store)
            job = get(jid)
            _begin(jid)                       # now the real duration is known: re-plan
        src = job["source"]
        if not src.get("has_audio", True):    # a link without sound, or a project from before uploads were checked
            raise RuntimeError(NO_SOUND)
        source = job_dir(jid) / src["file"]
        limit = config.TEST_SECONDS if opts.get("test_mode") else None
        language = None if opts.get("language") == "auto" else "en"
        audio_seconds = min(src["duration"], limit or src["duration"])

        # 1. transcribe (skipped on retry if we already have the words)
        words_path = job_dir(jid) / "words.json"
        if not words_path.exists():
            _progress(jid, "transcribe", "Preparing audio", 0.0)
            audio = job_dir(jid) / "audio.wav"
            transcribe.extract_audio(source, audio, duration=limit)
            _progress(jid, "transcribe", "Listening to the video", 0.0)
            state = {"note": "Listening to the video", "frac": 0.0, "t": None}

            def on_note(text: str) -> None:
                state["note"] = text
                _progress(jid, "transcribe", text, state["frac"])

            def on_frac(f: float) -> None:
                if state["t"] is None and f > 0:
                    state["t"] = time.time()          # start timing once decoding really runs (not model loading)
                state["frac"] = f
                _progress(jid, "transcribe", state["note"], f)

            words, meta = transcribe.transcribe_run(audio, opts["whisper_model"], language, on_progress=on_frac, on_note=on_note)
            if state["t"] and audio_seconds > 20:
                estimate.record(f"transcribe:{meta['engine']}:{opts['whisper_model']}",
                                (time.time() - state["t"]) / audio_seconds)
            words_path.write_text(json.dumps(words), encoding="utf-8")
            audio.unlink(missing_ok=True)
            _words_cache[jid] = words
            transcribe.release_if_tight()
        words = _words(jid)
        if not words:
            raise RuntimeError("No speech was detected in this video, so there is nothing to clip.")

        # 2. Claude picks the moments and names them
        job = get(jid)
        repick = job["repick"]
        if not job["approved"] and (repick or not job["clips"]):
            duration = min(src["duration"], limit or src["duration"])
            length = next(c for c in config.CLIP_LENGTHS if c["id"] == opts["clip_length"])
            rows = brain.lines(words)
            path = job_dir(jid) / "transcript.txt"
            path.write_text(brain.transcript(rows), encoding="utf-8")
            taken = [*job["seen"], *job["clips"]]
            _progress(jid, "analyze", "Claude is reading the transcript", 0.02)
            t_an = time.time()
            picks = desk.ask(
                "pick", jid, brain.pick_question(str(path), rows, duration, length, opts.get("video_type", "other"), opts.get("video_note", ""),
                                                 single=bool(limit), taken=taken, wish=(repick or {}).get("wish", "")),
                lambda a: brain.read_picks(a, rows, duration, length, single=bool(limit), taken=taken),
                mock=lambda: brain.mock_picks(rows, duration, length, taken))
            if not desk.is_mock() and time.time() - t_an < 1200:          # longer means Claude was away
                estimate.record("pick", (time.time() - t_an) / estimate.pick_guess(duration))
            if not picks and not job["clips"] and not repick:
                raise RuntimeError("Claude did not find a moment that works as a clip. Try a different clip length or a longer video.")

            def add(j):
                for p in picks:
                    cid = f"c{j['next_clip']}"
                    j["next_clip"] += 1
                    j["clips"].append({**_new_clip(cid, p["title"], p["start"], p["end"], opts["format"]),
                                       "why": p["why"], "says": brain.excerpt(rows, p["start"], p["end"])})
                if repick and not picks:
                    j["clips"] += j["aside"]
                    j["note"] = "Claude found no other moments that are good enough, so these are the ones from before."
                j["clips"].sort(key=lambda c: c["start"])
                j.update(repick=None, aside=[])
            mutate(jid, add)

        # the person looks at the choice first (unless switched off); approve() or pick_others() carries on from here
        job = get(jid)
        if not job["approved"]:
            if config.ask_first():
                def pause(j):
                    j.update(status="review", message="Waiting for your OK")
                    for c in j["clips"]:
                        c["status"], c["message"] = "picked", ""
                mutate(jid, pause)
                _clock.pop(jid, None)
                if job["origin"] == "chat":
                    desk.tell("review", jid, _review_text(get(jid)))
                return
            _set(jid, approved=True)
        if job["clips"] and jid in _clock:                    # the real clips are known now: sharpen the estimate for rendering
            c = _clock[jid]
            c["est"]["stages"]["render"] = _plan(jid)["est"]["stages"]["render"]
            c["est"]["total"] = sum(v["est"] for v in c["est"]["stages"].values())

        # 3. render (several at once if this machine has the room: the governor decides)
        job = get(jid)
        todo = [c for c in job["clips"] if c["status"] != "ready"]
        if todo:
            n = len(todo)
            fracs = {c["id"]: 0.0 for c in todo}
            lock = threading.Lock()
            t_rn = time.time()

            def on_clip_frac(cid: str, f: float) -> None:
                with lock:
                    fracs[cid] = f
                    total = sum(fracs.values()) / n
                    finished = sum(1 for v in fracs.values() if v >= 0.999)
                running = sum(1 for v in fracs.values() if 0 < v < 0.999)
                note = f"Rendering clips ({finished} of {n} done)" + (f", {running} at once" if running > 1 else "")
                _progress(jid, "render", note, total)

            _progress(jid, "render", f"Rendering clips (0 of {n} done)", 0.0)

            def one(c: dict) -> None:
                _render_clip(jid, c["id"], on_frac=lambda f: on_clip_frac(c["id"], f))
                on_clip_frac(c["id"], 1.0)                # also when it was cancelled or deleted: nothing left to wait for
            _pmap(one, todo, governor.workers_for("render", limit=n))
            publish(jid)
            ready = [c for c in get(jid)["clips"] if c["id"] in fracs and c["status"] == "ready"]
            if len(ready) == n and not cancel.job_cancelled():
                now_job = get(jid)
                secs = sum(c["end"] - c["start"] + (brand.trailing_seconds() if outro_on(now_job, c) else 0.0) for c in ready)
                estimate.record(f"render:{opts['format']}" + (":better" if opts.get("enhance", "better") == "better" else ""), max(0.01, (time.time() - t_rn - 2 * n)) / max(1.0, secs))

        # 4. Claude looks at the finished clips and corrects a bad one, once
        if config.check_clips():
            _check(jid)
        _set(jid, status="ready", stage="check", message="Done", progress=1.0,
             eta={"remaining": 0, "stages": {}, "learned": True})
        _clock.pop(jid, None)
        _report(jid)
    except cancel.Cancelled:
        _clock.pop(jid, None)
        _finish_cancel(jid)
        raise
    except Exception as exc:  # surface everything to the UI
        log.error("pipeline failed: %s", traceback.format_exc())
        _clock.pop(jid, None)
        try:
            job = _set(jid, status="error", error=str(exc) or exc.__class__.__name__, message="Stopped")
            if job["origin"] == "chat":
                desk.tell("stopped", jid, f'"{job["name"]}" (project {jid}) stopped: {job["error"]}')
        except KeyError:
            pass                              # the project was deleted while it was running


def _clock_text(s: float) -> str:
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _review_text(job: dict) -> str:
    """The chosen moments, for Claude to show in the chat."""
    rows = [f'- {c["id"]}: "{c["title"]}", {_clock_text(c["start"])} to {_clock_text(c["end"])} ({c["end"] - c["start"]:.0f} s). {c.get("why") or ""}'
            for c in job["clips"]]
    return (f'The person should approve the moments for "{job["name"]}" (project {job["id"]}). Show this list in the chat and ask which to keep, '
            "whether to change a title, start or end, or whether you should look for others.\n" + (f'{job["note"]}\n' if job.get("note") else "") + "\n".join(rows))


def _report(jid: str) -> None:
    """Tell the person in the chat that the clips are there. On the page they can see it."""
    job = get(jid)
    if job["origin"] != "chat":
        return
    rows = []
    for c in job["clips"]:
        seen = c.get("check") or {}
        said = "" if seen.get("ok", True) else f' You found: {seen["note"]}' + (" It was corrected once." if seen.get("fixed") else " It was not corrected.")
        rows.append(f'- "{c["title"]}" ({c["end"] - c["start"]:.0f} s): ' + (c.get("file") or f'not made: {c.get("error")}') + "." + said)
    desk.tell("finished", jid, f'"{job["name"]}" (project {jid}) is finished. Folder: {job_dir(jid).parent}\n' + "\n".join(rows)
              + ("\nThe clips were not checked, because you were away." if job["unchecked"] else ""))


# --------------------------------------------------------------------------- #
# Claude checks the finished clips
# --------------------------------------------------------------------------- #
CHECK_PATIENCE = 300.0          # the clips are done: do not wait longer than this for a Claude that is not there


def _sheets(jid: str, clips: list[dict]) -> list[str]:
    """Pictures for the check: a row per clip with its start, middle and end, four clips to a picture."""
    folder = job_dir(jid) / "check"
    folder.mkdir(exist_ok=True)
    out = []
    for n in range(0, len(clips), 4):
        group, args, graph = clips[n:n + 4], [], []
        for r, c in enumerate(group):
            took = c["end"] - c["start"]
            for at in (min(0.6, took / 4), took / 2, max(0.0, took - 0.6)):
                args += ["-ss", f"{at:.2f}", "-i", str(job_dir(jid) / "clips" / f"{c['id']}.mp4")]
            graph.append("".join(f"[{r * 3 + k}:v]scale=270:480,setsar=1[p{r}{k}];" for k in range(3)) + f"[p{r}0][p{r}1][p{r}2]hstack=3[r{r}]")
        graph.append("".join(f"[r{r}]" for r in range(len(group))) + f"vstack={len(group)}[o]" if len(group) > 1 else "[r0]null[o]")
        path = folder / f"check{n // 4 + 1}.jpg"
        try:
            render.run_ffmpeg([*args, "-filter_complex", ";".join(graph), "-map", "[o]", "-frames:v", "1", "-q:v", "4", str(path)])
            out.append(f"{path}   ({', '.join(c['id'] for c in group)})")
        except Exception as exc:
            log.warning("no check picture: %s", exc)
    return out


def _check(jid: str) -> None:
    job = get(jid)
    todo = {c["id"]: c for c in job["clips"] if c["status"] == "ready" and not c.get("check")}
    if not todo:
        return
    _progress(jid, "check", "Claude is checking the clips", 0.02)
    opts, clips = job["options"], list(todo.values())
    length = next(c for c in config.CLIP_LENGTHS if c["id"] == opts["clip_length"])
    duration = min(job["source"]["duration"], config.TEST_SECONDS if opts.get("test_mode") else job["source"]["duration"])
    rows = brain.lines(_words(jid))
    t0 = time.time()
    found = desk.ask("check", jid, brain.check_question(clips, rows, _sheets(jid, clips), length),
                     lambda a: brain.read_check(a, clips, rows, duration, length), mock=lambda: brain.mock_check(clips), give_up=CHECK_PATIENCE)
    if found is None:
        _set(jid, unchecked=True)
        return
    if not desk.is_mock():
        estimate.record("check", time.time() - t0)
    again = []

    def store(j):
        j["unchecked"] = False
        for c in j["clips"]:
            res, was = found.get(c["id"]), todo.get(c["id"])
            if not res:
                continue
            fix = res["fix"] if c["status"] == "ready" and all(c[k] == was[k] for k in ("version", "start", "end", "title")) else {}   # edited meanwhile: leave it
            c["check"] = {"ok": res["ok"], "note": res["note"], "fixed": bool(fix)}
            if fix:
                c.update({k: fix[k] for k in ("start", "end", "title") if k in fix})
                if "framing" in fix:
                    c["crop"] = {"mode": fix["framing"], "keys": []} if fix["framing"] in ("center", "whole") else {"mode": "auto", "engine": None, "keys": [], "range": None}
                c.update(status="queued", message="Waiting", progress=0.0, stale=True)
                again.append(c["id"])
    mutate(jid, store)
    if again:
        _progress(jid, "check", f"Correcting {len(again)} clip{'s' if len(again) > 1 else ''}", 0.5)
        _pmap(lambda cid: _render_clip(jid, cid), again, governor.workers_for("render", limit=len(again)))


KEEP = object()   # "leave this setting alone" marker for edit_clip


def title_on(job: dict, clip: dict) -> bool:
    """Whether this clip shows its title: its own switch if set, otherwise the project's."""
    own = clip.get("show_title")
    return job["options"].get("show_title", True) if own is None else bool(own)


def captions_on(job: dict, clip: dict) -> bool:
    """Whether this clip shows captions: its own switch if set, otherwise the project's."""
    own = clip.get("captions")
    return job["options"].get("captions", True) if own is None else bool(own)


def outro_on(job: dict, clip: dict) -> bool:
    """Whether the trailing video follows this clip: its own switch if set, otherwise the project's."""
    own = clip.get("outro")
    return bool(job["options"].get("outro", False) if own is None else own)


def crop_keys_for(clip: dict) -> list[dict]:
    """Where the portrait window sits during this clip ([] = the plain centred crop)."""
    c = clip.get("crop")
    if c and c.get("mode") == "whole":
        return [{"t": 0.0, "x": 0.5, "g": 0.0, "w": 1}]          # the whole picture, from the first moment to the last
    return [] if not c or c.get("mode") == "center" else list(c.get("keys") or [])


def _needs_tracking(job: dict, clip: dict, fmt: str | None = None) -> bool:
    """Should the speaker be looked for before this clip is rendered or previewed (in design `fmt`)?"""
    if (fmt or clip["format"]) not in render.CROPPING:
        return False
    c = clip.get("crop")
    if c is None:
        return bool(job["options"].get("follow", True)) and tracking.any_available()
    return c.get("mode") == "auto" and c.get("range") != [clip["start"], clip["end"]]


def _source_info(job: dict, jid: str | None = None) -> dict:
    src = job["source"]
    fps = src.get("fps")
    if not fps and jid:                          # projects made before the frame rate was stored
        try:
            fps = probe(job_dir(jid) / src["file"]).get("fps")
        except Exception:
            fps = None
    return {"width": src["width"], "height": src["height"], "has_audio": src["has_audio"], "fps": fps or 30.0}


def ensure_crop(jid: str, cid: str, *, fmt: str | None = None, govern: bool = False, on_progress=None,
                threads: int | None = None) -> None:
    """Find the speaker for this clip if that is wanted and not done yet, and keep the result on the clip.
    Never fails the clip: when tracking cannot run the clip is simply cropped in the middle."""
    with _crop_locks.setdefault((jid, cid), threading.Lock()):
        job = get(jid)
        clip = _clip(job, cid)
        if not _needs_tracking(job, clip, fmt):
            return
        rng = [clip["start"], clip["end"]]
        engine = None
        try:
            engine = tracking.choose_engine(os.environ.get("CHOPSCENE_TRACKER"))
            args = (str(job_dir(jid) / job["source"]["file"]), _source_info(job), clip["start"], clip["end"], engine)
            if govern:
                with governor.slot("render") as t:
                    res = tracking.analyse(*args, on_progress=on_progress, threads=t, keep_samples=False)
            else:
                res = tracking.analyse(*args, on_progress=on_progress, threads=threads, keep_samples=False)
            crop = {"mode": "auto", "engine": engine, "keys": res["keys"], "range": rng, "seconds": res["seconds"]}
        except cancel.Cancelled:
            raise
        except Exception as exc:
            log.warning("speaker tracking failed: %s", exc)
            crop = {"mode": "auto", "engine": engine, "keys": [], "range": rng, "error": str(exc)[:200]}
        mutate(jid, lambda j: _clip(j, cid).update(crop=crop))


def _shows_all(clip: dict, fmt: str) -> bool:
    """Does this clip show the whole picture from start to end in a design that normally cuts a window out?"""
    return fmt in render.CROPPING and tracking.only_whole(crop_keys_for(clip), clip["start"], clip["end"] - clip["start"])


WHOLE_NO_AI = "This clip shows the whole picture, and that part always uses the normal picture."


def ai_plan(jid: str, cid: str, fmt: str | None = None) -> dict:
    """Would AI upscaling help this clip in this design, and how long would it take on this computer?"""
    job = get(jid)
    clip = _clip(job, cid)
    p = upscale.plan(_source_info(job, jid), fmt or clip["format"], clip["end"] - clip["start"], render.CROPPING)
    if p["useful"] and _shows_all(clip, fmt or clip["format"]):
        p.update(useful=False, reason=WHOLE_NO_AI)
    p.update(upscale.memory())
    p["cached"] = bool(clip.get("ai") and (job_dir(jid) / "clips" / upscale.cache_name(cid)).exists())
    return p


def _ai_key(job: dict, clip: dict, reg: dict, scale: int, model: str, keys: list[dict]) -> str:
    payload = ["frames-2", job["source"]["file"], round(clip["start"], 2), round(clip["end"], 2), reg["kind"], reg["w"], reg["h"],
               scale, model, keys if reg["kind"] == "window" else None]
    return hashlib.sha1(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def ensure_enlarged(jid: str, cid: str, on_progress=None) -> dict | None:
    """The AI-enlarged picture for this clip: {"path","width","height"}, or None when it is not wanted, not possible
    or failed (the clip is then rendered the normal way and the reason is kept on the clip as `ai_error`)."""
    job = get(jid)
    clip = _clip(job, cid)
    path = job_dir(jid) / "clips" / upscale.cache_name(cid)
    if not clip.get("ai_upscale"):
        path.unlink(missing_ok=True)
        return None
    info = _source_info(job, jid)
    p = upscale.plan(info, clip["format"], clip["end"] - clip["start"], render.CROPPING)
    why = None
    if not p["installed"]:
        why = "The AI upscaler is not installed."
    elif not p["useful"]:
        why = p.get("reason")
    elif _shows_all(clip, clip["format"]):
        why = WHOLE_NO_AI
    if why:
        mutate(jid, lambda j: _clip(j, cid).update(ai_error=why))
        return None
    reg, scale, model = p["region"], p["scale"], p["model"]
    keys = crop_keys_for(clip) if reg["kind"] == "window" else []
    if any(k.get("w") for k in keys):
        keys = tracking.slice_keys(keys)       # the parts that show the whole picture use the source, not this slice
    key = _ai_key(job, clip, reg, scale, model, keys)
    ai = clip.get("ai")
    if ai and ai.get("key") == key and path.exists():
        return {"path": str(path), "width": ai["width"], "height": ai["height"]}
    try:
        _set_clip(jid, cid, message="Waiting for the AI upscaler")
        with governor.slot("upscale"):
            # our own other work may be using the memory: that is worth waiting for. Memory used by other programs is not.
            if not governor.wait_for_ram(upscale.min_free_bytes(), own=1,
                                         on_wait=lambda: _set_clip(jid, cid, message="Waiting for free memory")):
                m = upscale.memory()
                raise upscale.UpscaleError(
                    f"Only {m['ram_free_gb']} GB of memory was free and AI upscaling needs {m['ram_need_gb']:g} GB, so the "
                    "normal picture was used. Close some programs, then render this clip again.")
            _set_clip(jid, cid, message="AI upscaling")
            t0 = time.time()
            res = upscale.upscale_region(
                src=str(job_dir(jid) / job["source"]["file"]), info=info, start=clip["start"], end=clip["end"], reg=reg,
                scale=scale, model=model, keys=keys, out_path=path, workdir=job_dir(jid) / "clips",
                on_progress=on_progress,
                window_expr=lambda c0, cdur: render.window_expr_for(info, keys, c0, cdur, info["width"], reg["w"]))
        took = time.time() - t0
        mp = reg["w"] * reg["h"] / 1e6
        frames = max(1.0, (clip["end"] - clip["start"]) * res["fps"])
        if took > 8:
            estimate.record(f"upscale:{model}", took / (frames * mp))
        mutate(jid, lambda j: _clip(j, cid).update(ai={"key": key, "width": res["width"], "height": res["height"],
                                                       "seconds": round(took)}, ai_error=None))
        return {"path": str(path), "width": res["width"], "height": res["height"]}
    except Exception as exc:          # whatever went wrong (full disk, ffmpeg, driver): the normal picture is always possible
        log.warning("AI upscale failed: %s", exc)
        _unlink(path)
        mutate(jid, lambda j: _clip(j, cid).update(ai=None, ai_error=str(exc)[:300]))
        return None


def _unlink(path: Path) -> None:
    """Remove a file that is only in the way; a program still holding it open is not a reason to fail."""
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        log.info("could not remove %s: %s", path.name, exc)


def _prepare_ai(jid: str, cid: str, on_progress) -> tuple[dict | None, float, dict]:
    """The AI part of a render. It runs BEFORE the render permit is taken, with a permit of its own: holding a render
    permit while waiting for the upscaler could wait for itself forever when memory is short, and kept other clips waiting.
    Returns the enlarged picture (or None), its share of the progress bar, and the settings it was made for."""
    _set_clip(jid, cid, status="rendering", message="Preparing", progress=0.0, error=None)
    job = get(jid)
    if _needs_tracking(job, _clip(job, cid)):
        _set_clip(jid, cid, message="Finding the speaker")
        ensure_crop(jid, cid, govern=True)
        cancel.check()
    clip = _clip(get(jid), cid)
    share = 0.0
    try:
        pl = ai_plan(jid, cid)
        if pl["useful"]:
            secs = pl["seconds"] or 600
            share = min(0.95, secs / (secs + 0.7 * (clip["end"] - clip["start"])))
    except KeyError:
        raise
    except Exception as exc:
        log.warning("AI plan failed: %s", exc)
    enlarged = ensure_enlarged(jid, cid, on_progress=lambda f: on_progress(f * share))
    cancel.check()
    return enlarged, share, {k: clip.get(k) for k in ("start", "end", "format", "crop")}


def _new_clip(cid: str, name: str, start: float, end: float, fmt: str, title: str | None = None) -> dict:
    return {"id": cid, "name": name, "title": title or name, "start": round(start, 2), "end": round(end, 2),
            "format": fmt, "status": "queued", "error": None, "message": "", "progress": 0.0,
            "version": 0, "custom_words": None, "custom_range": None, "stale": False, "show_title": None, "captions": None, "outro": None, "crop": None,
            "ai_upscale": False, "ai": None}


# --------------------------------------------------------------------------- #
# rendering a single clip
# --------------------------------------------------------------------------- #
def _revert_clip(c: dict) -> None:
    """A cancelled render: keep the previous video if there is one, else mark it cancelled."""
    if c.get("version"):
        c["status"], c["error"] = "ready", None   # the old video is still there (and flagged "stale")
    else:
        c["status"], c["error"] = "error", "Cancelled"
    c["message"], c["progress"] = "", 0.0


def _finish_cancel(jid: str) -> None:
    """Called by the pipeline when it stops because of Cancel."""
    def apply(j):
        j["status"], j["message"], j["error"] = "cancelled", "Cancelled", None
        for c in j["clips"]:
            if c["status"] in ("queued", "rendering"):
                _revert_clip(c)
    try:
        mutate(jid, apply)
    except KeyError:
        return
    for f in (job_dir(jid) / "clips").glob("*.tmp.mp4"):
        f.unlink(missing_ok=True)


def cancel_job(jid: str) -> bool:
    """Stop whatever is running or queued for this project. Returns False if nothing was active."""
    job = get(jid)
    active = job["status"] in ("queued", "running") or any(c["status"] in ("queued", "rendering") for c in job["clips"])
    if not active:
        return False
    cancel.request(jid)

    def apply(j):
        if j["status"] in ("queued", "running"):
            j["message"] = "Cancelling…"
        for c in j["clips"]:
            if c["status"] == "queued" or (c["status"] == "rendering" and not c.get("progress")):
                _revert_clip(c)
    mutate(jid, apply)
    return True


def cancel_clip(jid: str, cid: str) -> bool:
    """Stop one clip's render (or its place in the queue) without touching the rest of the project."""
    clip = _clip(get(jid), cid)
    if clip["status"] not in ("queued", "rendering"):
        return False
    cancel.request_clip(jid, cid)

    def apply(j):
        c = _clip(j, cid)
        if c["status"] == "queued":
            _revert_clip(c)            # not started yet: it will be skipped when its turn comes
        else:
            c["message"] = "Cancelling…"
    mutate(jid, apply)
    return True


def _render_clip(jid: str, cid: str, on_frac=None, queued: bool = False) -> None:
    try:
        job = get(jid)
        clip = _clip(job, cid)
    except KeyError:
        return  # project or clip was deleted while waiting
    if queued and clip["status"] != "queued":
        return  # cancelled (or superseded) while waiting in the queue
    cdir = job_dir(jid) / "clips"
    out = cdir / f"{cid}.tmp.mp4"

    try:
        cancel.bind_clip(cid)
        cancel.check()
        with _clip_locks.setdefault((jid, cid), threading.Lock()):       # never two renders of the same clip at once
            cancel.check()

            def on_progress(f: float) -> None:
                _set_clip(jid, cid, progress=round(f, 3))
                if on_frac:
                    on_frac(f)

            enlarged, ai_share, made_for = None, 0.0, None
            if _clip(get(jid), cid).get("ai_upscale"):
                enlarged, ai_share, made_for = _prepare_ai(jid, cid, on_progress)
            # wait until the Resource Governor says this computer has room for another render
            with governor.slot("render", on_wait=lambda: _set_clip(jid, cid, message="Waiting for free resources")) as threads:
                cancel.check()
                job = get(jid)                                            # re-read: the clip may have been edited meanwhile
                clip = _clip(job, cid)
                opts, src = job["options"], job["source"]
                cdir.mkdir(exist_ok=True)
                _set_clip(jid, cid, status="rendering", message="Rendering", progress=round(ai_share, 3) if enlarged else 0.0,
                          error=None)
                if enlarged:
                    clip = {**clip, **made_for}      # the enlarged picture belongs to these settings; a newer edit renders again after this
                elif _needs_tracking(job, clip):
                    _set_clip(jid, cid, message="Finding the speaker")
                    ensure_crop(jid, cid, threads=threads)
                    cancel.check()
                    _set_clip(jid, cid, message="Rendering")
                    job = get(jid)
                    clip = _clip(job, cid)
                if not clip.get("ai_upscale") and not enlarged:
                    _unlink(cdir / upscale.cache_name(cid))                   # switched off: free the disk space
                    if clip.get("ai") or clip.get("ai_error"):
                        mutate(jid, lambda j: _clip(j, cid).update(ai=None, ai_error=None))
                words = _clip_words(jid, clip)
                render.render_clip(
                    src=str(job_dir(jid) / src["file"]),
                    info={"width": src["width"], "height": src["height"], "has_audio": src["has_audio"]},
                    start=clip["start"], end=clip["end"], title=clip["title"], words=words, fmt=clip["format"],
                    captions=captions_on(job, clip), show_title=title_on(job, clip),
                    outro=outro_on(job, clip), out_path=out, workdir=cdir, clip_id=cid,
                    on_progress=(lambda f: on_progress(ai_share + f * (1 - ai_share))) if enlarged else on_progress,
                    threads=threads, crop_keys=crop_keys_for(clip), enhance=opts.get("enhance", "better"),
                    enlarged=enlarged)
                out.replace(cdir / f"{cid}.mp4")
                render.make_thumb(cdir / f"{cid}.mp4", cdir / f"{cid}.jpg",
                                  at=min(1.5, max(0.3, (clip["end"] - clip["start"]) / 3)))
                mutate(jid, lambda j: _clip(j, cid).update(status="ready", message="", progress=1.0, stale=False,
                                                            version=_clip(j, cid)["version"] + 1))
                publish(jid)
    except cancel.Cancelled:
        _unlink(out)
        try:
            mutate(jid, lambda j: _revert_clip(_clip(j, cid)))
        except KeyError:
            pass
        if cancel.job_cancelled():
            raise          # the whole project was cancelled: unwind the pipeline
        # only this clip was cancelled: carry on with the rest
    except Exception as exc:
        _unlink(out)
        try:
            _set_clip(jid, cid, status="error", error=str(exc)[:600], message="")
            log.error("render failed: %s", traceback.format_exc())
        except KeyError:
            pass               # the clip (or the project) was deleted while it was being made: nothing to report
    finally:
        cancel.bind_clip(None)
        _sweep_clip(jid, cid)


def _submit_render(jid: str, cid: str) -> None:
    """Queue one clip's render. Renders from edits can run side by side, within what the governor allows."""
    cancel.clear(jid)

    def run() -> None:
        cancel.bind(jid)
        try:
            _render_clip(jid, cid, None, True)
        except cancel.Cancelled:
            pass
        finally:
            cancel.bind(None)
            _sweep_job(jid)
    _render_pool.submit(run)


def queue_render(jid: str, cid: str) -> None:
    cancel.clear_clip(jid, cid)
    _set_clip(jid, cid, status="queued", message="Waiting", error=None, progress=0.0, stale=True)
    _submit_render(jid, cid)


# --------------------------------------------------------------------------- #
# manual edits
# --------------------------------------------------------------------------- #
def _validate_range(job: dict, start: float, end: float) -> None:
    dur = job["source"]["duration"]
    if start < 0 or end > dur + 0.01:
        raise ValueError(f"Times must be inside the video (0 to {dur:.1f} s).")
    if end - start < 3:
        raise ValueError("A clip needs to be at least 3 seconds long.")
    if end - start > 600:
        raise ValueError("A clip can be at most 10 minutes long.")


def edit_clip(jid: str, cid: str, *, start: float | None = None, end: float | None = None,
              title: str | None = None, fmt: str | None = None, show_title=KEEP, captions=KEEP, outro=KEEP, crop=KEEP,
              ai_upscale=KEEP) -> None:
    job = get(jid)
    clip = _clip(job, cid)
    s = clip["start"] if start is None else float(start)
    e = clip["end"] if end is None else float(end)
    _validate_range(job, s, e)
    if fmt is not None and fmt not in render.BUILDERS:
        raise ValueError("Unknown format.")
    crop_value = KEEP
    if crop is not KEEP and crop is not None:
        crop_value = _crop_value(job, str(crop.get("mode")), crop.get("keys"), crop.get("engine"), [round(s, 2), round(e, 2)])

    def apply(j):
        c = _clip(j, cid)
        c["start"], c["end"] = round(s, 2), round(e, 2)
        if title is not None:
            c["title"] = title.strip()[:120]
        if fmt is not None:
            c["format"] = fmt
        if show_title is not KEEP:
            c["show_title"] = show_title
        if captions is not KEEP:
            c["captions"] = captions
        if outro is not KEEP:
            c["outro"] = outro
        if crop_value is not KEEP:
            c["crop"] = crop_value
        if ai_upscale is not KEEP:
            c["ai_upscale"] = bool(ai_upscale)
            c["ai_error"] = None
    mutate(jid, apply)
    queue_render(jid, cid)


def add_clip(jid: str, start: float, end: float, title: str | None) -> dict:
    job = get(jid)
    _validate_range(job, start, end)

    made: list[str] = []

    def add(j):
        cid = f"c{j['next_clip']}"
        j["next_clip"] += 1
        text = _clip_text(_words(jid), start, end)
        auto = " ".join(text.split()[:6]).strip(" .,") or "New clip"
        j["clips"].append(_new_clip(cid, "Manual clip", start, end, j["options"]["format"], (title or auto)))
        made.append(cid)
    mutate(jid, add)
    queue_render(jid, made[0])
    return {"id": made[0]}


def delete_clip(jid: str, cid: str) -> None:
    """Remove a clip at any time. If it is being made right now, that work is stopped and tidies up after itself."""
    cancel.request_clip(jid, cid)             # clip ids are never used twice, so this can stay set
    mutate(jid, lambda j: j.update(clips=[c for c in j["clips"] if c["id"] != cid]))
    publish(jid)
    _remove_clip_files(jid, cid)


def _remove_clip_files(jid: str, cid: str) -> None:
    cdir = job_dir(jid) / "clips"
    for f in [*cdir.glob(f"{cid}.*"), cdir / f"{cid}_raw.mp4", cdir / upscale.cache_name(cid)]:
        _unlink(f)


def _sweep_clip(jid: str, cid: str) -> None:
    """Called when work on a clip ends: if the clip was deleted meanwhile, remove what that work left behind."""
    with _lock:
        job = _jobs.get(jid)
        gone = job is not None and not any(c["id"] == cid for c in job["clips"])
    if gone:
        _remove_clip_files(jid, cid)
        _clip_locks.pop((jid, cid), None)
        _crop_locks.pop((jid, cid), None)


def _revert_after_cancel(jid: str, cid: str) -> None:
    try:
        mutate(jid, lambda j: _revert_clip(_clip(j, cid)))
    except KeyError:
        pass


def regenerate_title(jid: str, cid: str) -> None:
    job = get(jid)
    clip = _clip(job, cid)
    opts = job["options"]

    def task():
        try:
            if _clip(get(jid), cid)["status"] != "queued":
                return  # cancelled while waiting
            cancel.bind_clip(cid)
            _set_clip(jid, cid, status="rendering", message="Claude is writing a new title", progress=0.0)
            text = _clip_text(_clip_words(jid, clip), clip["start"], clip["end"])
            title = desk.ask("title", jid, brain.title_question(text, clip["title"], opts.get("video_type", "other"), opts.get("video_note", "")),
                             brain.read_title, mock=lambda: {"title": " ".join(text.split()[:6]).title() or "Untitled Moment"})
            _set_clip(jid, cid, title=title, stale=True)
            _render_clip(jid, cid)
        except cancel.Cancelled:
            _revert_after_cancel(jid, cid)
            if cancel.job_cancelled():
                raise
        except KeyError:
            return
        except Exception as exc:
            _set_clip(jid, cid, status="error", error=str(exc)[:600], message="")
        finally:
            cancel.bind_clip(None)
    cancel.clear_clip(jid, cid)
    _set_clip(jid, cid, status="queued", message="Waiting", error=None)
    _submit(jid, task)


def subtitles(jid: str, cid: str) -> str:
    clip = _clip(get(jid), cid)
    return render.srt(_clip_words(jid, clip), clip["start"], clip["end"])


def write_post(jid: str, cid: str) -> None:
    """Have the AI write the caption and hashtags for posting a clip. The video itself does not change, so this has its own
    thread and never waits for a render."""
    job = get(jid)
    clip, opts = _clip(job, cid), job["options"]
    said = _clip_text(_clip_words(jid, clip), clip["start"], clip["end"])
    if not said.strip():
        raise ValueError("Nothing is said in this clip, so there is nothing to write about.")
    started = time.time_ns()
    old = clip.get("post") or {}

    def begin(j):
        c = _clip(j, cid)
        if (c.get("post") or {}).get("status") == "writing":
            raise ValueError("The post text is already being written.")
        c["post"] = {"status": "writing", "text": old.get("text", ""), "id": started}

    def wanted() -> bool:
        """Is the clip still there and waiting for this text?"""
        try:
            return (_clip(get(jid), cid).get("post") or {}).get("id") == started
        except KeyError:
            return False

    def work() -> None:
        try:
            text = desk.ask("post", jid, brain.post_question(said, clip["title"], opts.get("video_note", "")),
                            brain.read_post, mock=lambda: {"caption": " ".join(said.split()[:12]), "hashtags": ["#test", "#clip"]},
                            give_up=60.0, wanted=wanted)
            if text is None:
                raise RuntimeError("Claude is not connected. Go to Claude Code, say \u201ccontinue chopping\u201d and try again.")
            result = {"status": "ready", "text": text}
        except Exception as exc:
            log.warning("post text failed: %s", exc)
            result = {"status": "error", "text": old.get("text", ""), "error": str(exc)[:400]}
        if wanted():
            _set_clip(jid, cid, post=result)
    mutate(jid, begin)
    threading.Thread(target=work, name="chopscene-post", daemon=True).start()


def save_post(jid: str, cid: str, text: str) -> None:
    """The person's own version of the post text."""
    def apply(j):
        c = _clip(j, cid)
        if (c.get("post") or {}).get("status") == "writing":
            raise ValueError("The post text is being written right now.")
        c["post"] = {"status": "ready", "text": text.strip()[:post.POST_CHARS]}
    mutate(jid, apply)


def resubtitle(jid: str, cid: str, model: str, language: str = "en") -> None:
    if model not in {m["id"] for m in config.WHISPER_MODELS}:
        raise ValueError("Unknown Whisper model.")
    job = get(jid)
    clip = _clip(job, cid)
    source = job_dir(jid) / job["source"]["file"]

    def task():
        try:
            if _clip(get(jid), cid)["status"] != "queued":
                return  # cancelled while waiting
            cancel.bind_clip(cid)
            _set_clip(jid, cid, status="rendering", message=f"Re-transcribing with {model}", progress=0.0)
            audio = job_dir(jid) / f"{cid}_resub.wav"
            transcribe.extract_audio(source, audio, start=clip["start"], duration=clip["end"] - clip["start"])
            words = transcribe.transcribe_words(
                audio, model, None if language == "auto" else "en",
                on_progress=lambda f: _set_clip(jid, cid, progress=round(f * 0.5, 3)))
            audio.unlink(missing_ok=True)
            transcribe.release_if_tight()
            absolute = [{"w": w["w"], "s": round(w["s"] + clip["start"], 3), "e": round(w["e"] + clip["start"], 3)} for w in words]
            _set_clip(jid, cid, custom_words=absolute, custom_range=[clip["start"], clip["end"]], stale=True)
            _render_clip(jid, cid)
        except cancel.Cancelled:
            (job_dir(jid) / f"{cid}_resub.wav").unlink(missing_ok=True)
            _revert_after_cancel(jid, cid)
            if cancel.job_cancelled():
                raise
        except KeyError:
            return
        except Exception as exc:
            log.error("resubtitle failed: %s", traceback.format_exc())
            _set_clip(jid, cid, status="error", error=str(exc)[:600], message="")
        finally:
            cancel.bind_clip(None)
    cancel.clear_clip(jid, cid)
    _set_clip(jid, cid, status="queued", message="Waiting", error=None)
    _submit(jid, task)


def restyle(jid: str, *, fmt: str | None, captions: bool | None, show_title: bool | None, outro: bool | None) -> None:
    if fmt is not None and fmt not in render.BUILDERS:
        raise ValueError("Unknown format.")

    def apply(j):
        o = j["options"]
        if fmt is not None:
            o["format"] = fmt
            for c in j["clips"]:
                c["format"] = fmt
        if captions is not None:
            o["captions"] = captions
            for c in j["clips"]:
                c["captions"] = None        # "apply to all" wins over per-clip switches
        if show_title is not None:
            o["show_title"] = show_title
            for c in j["clips"]:
                c["show_title"] = None      # "apply to all" wins over per-clip switches
        if outro is not None:
            o["outro"] = outro
            for c in j["clips"]:
                c["outro"] = None           # "apply to all" wins over per-clip switches
    mutate(jid, apply)
    for c in get(jid)["clips"]:
        queue_render(jid, c["id"])


# --------------------------------------------------------------------------- #
# framing: where the portrait window sits
# --------------------------------------------------------------------------- #
def _clean_keys(job: dict, keys: list) -> list[dict]:
    dur = job["source"]["duration"]
    if len(keys) > 300:
        raise ValueError("Too many framing points.")
    out = []
    for k in keys:
        try:
            t, x, g = float(k["t"]), float(k["x"]), float(k.get("g", 0.0))
        except (KeyError, TypeError, ValueError):
            raise ValueError("A framing point is not valid.")
        if not (0 <= t <= dur + 0.01 and 0 <= x <= 1 and 0 <= g <= 5):
            raise ValueError("A framing point is outside the video or the picture.")
        out.append({"t": round(t, 3), "x": round(x, 4), "g": round(g, 2), **({"w": 1} if k.get("w") else {})})
    return sorted(out, key=lambda k: k["t"])


def _crop_value(job: dict, mode: str, keys: list | None, engine: str | None, rng: list[float]) -> dict:
    if mode not in ("center", "whole", "auto", "manual"):
        raise ValueError("Unknown framing mode.")
    clean = _clean_keys(job, keys or [])
    if mode == "manual" and not clean:
        raise ValueError("Add at least one framing point.")
    if mode in ("center", "whole"):
        return {"mode": mode, "keys": []}
    if mode == "auto":
        return {"mode": "auto", "engine": engine, "keys": clean, "range": rng if clean else None}
    return {"mode": "manual", "keys": clean, "range": rng}


def set_crop(jid: str, cid: str, mode: str, keys: list | None = None, engine: str | None = None) -> None:
    """Change how this clip is framed, then render it again.
    mode: "center" (the middle), "whole" (all of the picture on a blurred background), "auto" (follow the speaker; keys are found at render time when none are given),
    "manual" (exactly these keys)."""
    job = get(jid)
    clip = _clip(job, cid)
    value = _crop_value(job, mode, keys, engine, [clip["start"], clip["end"]])
    mutate(jid, lambda j: _clip(j, cid).update(crop=value))
    queue_render(jid, cid)


def analyse_crop(jid: str, cid: str, engine: str | None = None, start: float | None = None,
                 end: float | None = None) -> dict:
    """Look for the speaker in this clip right now and report what was found (nothing is changed or rendered).
    `start` / `end` let the editor ask about a trim that is not saved yet."""
    job = get(jid)
    clip = _clip(job, cid)
    s = clip["start"] if start is None else float(start)
    e = clip["end"] if end is None else float(end)
    _validate_range(job, s, e)
    eng = tracking.choose_engine(engine or os.environ.get("CHOPSCENE_TRACKER"))
    with governor.slot("render") as threads:
        res = tracking.analyse(str(job_dir(jid) / job["source"]["file"]), _source_info(job), s, e,
                               eng, threads=threads, keep_samples=True)
    return res


def source_frame(jid: str, t: float, width: int = 960) -> Path:
    """One frame of the source video (for the framing editor), cached on disk."""
    job = get(jid)
    t = min(max(0.0, t), max(0.0, job["source"]["duration"] - 0.1))
    width = min(max(160, int(width)), 1920)
    fdir = job_dir(jid) / "frames"
    fdir.mkdir(exist_ok=True)
    out = fdir / f"f_{int(round(t * 10))}_{width}.jpg"
    if not out.exists():
        tmp = fdir / f"{out.stem}.tmp.jpg"
        render.run_ffmpeg(["-ss", f"{t:.3f}", "-i", str(job_dir(jid) / job["source"]["file"]), "-frames:v", "1",
                           "-vf", f"scale={width}:-2", "-q:v", "3", str(tmp)])
        tmp.replace(out)
        old = sorted(fdir.glob("f_*.jpg"), key=lambda f: f.stat().st_mtime, reverse=True)[300:]
        for f in old:
            f.unlink(missing_ok=True)
    return out


_preview_slots = threading.Semaphore(2)   # a preview is one small still: two at a time is light on any computer
_preview_locks: dict[str, threading.Lock] = {}
_prune_lock = threading.Lock()
PREVIEWS_KEPT = 1000                      # per project: every design for a dozen clips, about 20 MB


def _prune_previews(pdir: Path) -> None:
    """Keep the previews used last. Another preview may be written or shown meanwhile, so a file can vanish or be busy."""
    with _prune_lock:
        found = []
        for f in pdir.glob("*.jpg"):
            if f.name.endswith(".tmp.jpg"):                  # still being drawn
                continue
            try:
                found.append((f.stat().st_mtime, f))
            except OSError:
                pass
        found.sort(key=lambda x: x[0], reverse=True)
        for _, f in found[PREVIEWS_KEPT:]:
            try:
                f.unlink(missing_ok=True)
            except OSError:
                pass


def preview_path(jid: str, cid: str, fmt: str, start: float | None, end: float | None, title: str | None,
                 show_title: bool | None = None, captions: bool | None = None, at: float | None = None) -> Path:
    """A still frame of this clip in design `fmt`, rendered through the real pipeline and cached on disk."""
    if fmt not in render.BUILDERS:
        raise ValueError("Unknown format.")
    job = get(jid)
    clip = _clip(job, cid)
    opts, src = job["options"], job["source"]
    s = clip["start"] if start is None else float(start)
    e = clip["end"] if end is None else float(end)
    _validate_range(job, s, e)
    ttl = clip["title"] if title is None else title.strip()[:120]
    words = _clip_words(jid, clip)
    rel = render.rel_words(words, s, e)
    titled = title_on(job, clip) if show_title is None else show_title
    subbed = captions_on(job, clip) if captions is None else captions
    if _needs_tracking(job, clip, fmt):
        ensure_crop(jid, cid, fmt=fmt, govern=True)          # the first preview of a cropping design finds the speaker
        job = get(jid)
        clip = _clip(job, cid)
    keys = crop_keys_for(clip) if fmt in render.CROPPING else []
    logo = [brand.status("logo")["v"]] if fmt == "signature" else []            # a new logo needs a new picture
    key = hashlib.sha1(json.dumps([*logo, fmt, round(s, 2), round(e, 2), ttl, subbed, titled, rel, src["file"], keys,
                                   None if at is None else round(at, 2), opts.get("enhance", "better")], sort_keys=True).encode()).hexdigest()[:20]
    pdir = job_dir(jid) / "previews"
    pdir.mkdir(exist_ok=True)
    out = pdir / f"{key}.jpg"
    if out.exists():
        try:
            os.utime(out)                                    # used now: it is not one of the oldest any more
        except OSError:
            pass
        return out
    with _lock:
        lock = _preview_locks.setdefault(key, threading.Lock())
    with lock:
        if out.exists():
            return out
        with _preview_slots:
            tmp = pdir / f"{key}.tmp.jpg"
            render.render_preview(
                src=str(job_dir(jid) / src["file"]),
                info={"width": src["width"], "height": src["height"], "has_audio": src["has_audio"]},
                start=s, end=e, title=ttl, words=words, fmt=fmt, captions=subbed,
                show_title=titled, out_path=tmp, workdir=pdir, name=f"pv_{key}", crop_keys=keys, at=at,
                enhance=opts.get("enhance", "better"))
            tmp.replace(out)
            (pdir / f"pv_{key}.ass").unlink(missing_ok=True)
            (pdir / f"pv_{key}_mask.ass").unlink(missing_ok=True)
    _prune_previews(pdir)
    return out


def raw_clip(jid: str, cid: str) -> Path:
    job = get(jid)
    clip = _clip(job, cid)
    out = job_dir(jid) / "clips" / f"{cid}_raw.mp4"
    render.raw_cut(str(job_dir(jid) / job["source"]["file"]), clip["start"], clip["end"], out)
    return out
