"""ChopScene - the local server behind the page. Started by scripts/chopscene.py."""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import threading

from . import brain, brand, config, desk, estimate, jobs, render, tracking, transcribe, upscale
from . import download as ytdl
from . import resources
from .ffutil import NO_SOUND, FFmpegError, probe

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app = FastAPI(title="ChopScene")


def _code_stamp() -> int:
    """Newest change of the program files. If it differs from when this server started, an update waits for a restart."""
    return max(f.stat().st_mtime_ns for f in Path(__file__).parent.glob("*.py"))


_started_with = _code_stamp()
ALLOWED = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}


class LocalOnly:
    """Only ChopScene's own page may talk to this server. Without this, any website open in the browser could quietly send
    requests to it (start projects, use up the Claude plan), because the server listens on this computer without a password."""

    NAMES = {"localhost", "127.0.0.1", "::1"}

    def __init__(self, app):
        self.app = app

    @staticmethod
    def _host_name(value: str) -> str:
        value = value.strip().lower()
        return value[1:].split("]", 1)[0] if value.startswith("[") else value.split(":", 1)[0]

    def _refusal(self, scope) -> str | None:
        head = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        host = head.get("host", "")
        if self._host_name(host) not in self.NAMES:
            return "Open ChopScene at http://localhost, not through another address."
        origin = head.get("origin")
        if origin is not None and origin.lower() != f"{scope.get('scheme', 'http')}://{host.lower()}":
            return "Requests from other websites are not allowed."
        if head.get("sec-fetch-site") in ("cross-site", "same-site") and scope["path"] != "/":
            return "Requests from other websites are not allowed."
        return None

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            why = self._refusal(scope)
            if why:
                return await JSONResponse({"detail": why}, status_code=403)(scope, receive, send)
        await self.app(scope, receive, send)


app.add_middleware(LocalOnly)


@app.on_event("startup")
def _startup() -> None:
    try:
        config.find_binary("ffmpeg")
    except RuntimeError as exc:
        logging.warning(exc)
    resources.governor.start(config.FOLDER)
    jobs.load_all()


def _job(jid: str) -> dict:
    try:
        return jobs.get(jid)
    except KeyError:
        raise HTTPException(404, "Project not found.")


def _made(jid: str) -> dict:
    """A project whose moments were approved: before that there is no clip to change."""
    job = _job(jid)
    if job["status"] == "review":
        raise HTTPException(400, "Approve the moments first.")
    return job


def _bad(exc: Exception):
    raise HTTPException(400, str(exc))


# --------------------------------------------------------------------------- #
# config & settings
# --------------------------------------------------------------------------- #
@app.get("/api/config")
def get_config():
    return {
        "needs_restart": _code_stamp() != _started_with,
        "formats": render.FORMATS,
        "folder": str(config.FOLDER),
        "ask_first": config.ask_first(),
        "check_clips": config.check_clips(),
        "resource_mode": resources.mode(),
        "engine": transcribe.engine_preference(),
        "faster_available": transcribe.faster_available(),
        "trackers": {e: tracking.available(e) for e in tracking.ENGINES},
        "tracker": os.environ.get("CHOPSCENE_TRACKER", "auto"),
        "cropping": sorted(render.CROPPING),
        "shapes": render.SHAPES,
        "video_types": brain.video_type_list(),
        "note_max": brain.NOTE_MAX,
        "whisper_models": config.WHISPER_MODELS,
        "clip_lengths": config.CLIP_LENGTHS,
        "stages": jobs.STAGES,
        "ffmpeg": config.ffmpeg_ok(),
        "logo": brand.status("logo"),
        "trailing": brand.trailing_status(),
        "test_minutes": round(config.TEST_SECONDS / 60),
        "mock": desk.is_mock(),
    }


class Settings(BaseModel):
    ask_first: bool | None = None         # show the chosen moments before clips are made
    check_clips: bool | None = None       # Claude looks at the finished clips
    resource_mode: str | None = None      # auto | gentle | max
    engine: str | None = None             # auto | faster | original
    tracker: str | None = None            # auto | yunet | mediapipe  (face engine for following the speaker)


@app.post("/api/settings")
def save_settings(body: Settings):
    values = {}
    if body.ask_first is not None:
        values["CHOPSCENE_ASK_FIRST"] = "1" if body.ask_first else "0"
    if body.check_clips is not None:
        values["CHOPSCENE_CHECK"] = "1" if body.check_clips else "0"
    if body.resource_mode:
        if body.resource_mode not in resources.MODES:
            raise HTTPException(400, "Unknown performance mode.")
        values["CHOPSCENE_RESOURCES"] = body.resource_mode
    if body.engine:
        if body.engine not in ("auto", "faster", "original"):
            raise HTTPException(400, "Unknown transcription engine.")
        values["CHOPSCENE_ENGINE"] = body.engine
    if body.tracker:
        if body.tracker not in ("auto", *tracking.ENGINES):
            raise HTTPException(400, "Unknown face engine.")
        values["CHOPSCENE_TRACKER"] = body.tracker
    if values:
        config.save_env(values)
    return get_config()


@app.get("/api/resources")
def get_resources():
    """What this computer has free right now and how much work ChopScene is allowed to run side by side."""
    st = resources.governor.status()
    st["description"] = resources.governor.describe()
    return st


class EstimateBody(BaseModel):
    duration: float
    options: dict = {}
    size: float | None = None            # download size in bytes for a link


@app.post("/api/estimate")
def get_estimate(body: EstimateBody):
    """How long a video of this length will take to process on this computer, per step."""
    opts = _clean_options(body.options or {})
    est = estimate.estimate(max(1.0, body.duration), opts, download_bytes=body.size, skip_download=body.size is None)
    return {"total": round(est["total"]), "learned": est["learned"], "clips": est["clips"], "engine": est["engine"],
            "stages": {k: {"est": round(v["est"]), "learned": v["learned"]} for k, v in est["stages"].items()}}


# --------------------------------------------------------------------------- #
# the user's logo (Signature design) and trailing video
# --------------------------------------------------------------------------- #
@app.get("/api/logo.png")
def logo_picture():
    path = brand.path("logo")
    if path is None or not path.is_file():
        raise HTTPException(404, "There is no logo.")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})


@app.post("/api/logo")
def logo_upload(file: UploadFile = File(...)):
    try:
        return brand.save_logo(file.file.read(brand.LOGO_BYTES + 1))
    except ValueError as exc:
        _bad(exc)


@app.delete("/api/logo")
def logo_reset():
    return brand.reset("logo")


@app.get("/api/trailing.mp4")
def trailing_video():
    path = brand.path("trailing")
    if path is None or not path.is_file():
        raise HTTPException(404, "There is no trailing video.")
    return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "no-cache"})


@app.post("/api/trailing")
def trailing_upload(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(400, "Use an MP4, MOV, MKV, AVI, WEBM or M4V video.")
    try:
        return brand.save_trailing(file.file, ext)
    except ValueError as exc:
        _bad(exc)


@app.delete("/api/trailing")
def trailing_reset():
    brand.reset("trailing")
    return brand.trailing_status()


# --------------------------------------------------------------------------- #
# optional AI upscaler (Upscayl): download, speed test, remove
# --------------------------------------------------------------------------- #
_ai_install = {"running": False, "frac": 0.0, "note": "", "error": None}
_ai_test = {"running": False, "error": None}


def _upscale_status() -> dict:
    models = upscale.installed_models()
    return {
        "program": upscale.program_installed(), "installed": bool(models) and upscale.program_installed(),
        "model": models[0] if models else None,
        "download": upscale.download_plan(["fast"]),
        "licence": "AGPL-3.0", "source": "github.com/upscayl/upscayl-ncnn",
        "benchmark": upscale.benchmark_data().get("fast"),
        "install": dict(_ai_install), "test": dict(_ai_test),
        "min_factor": upscale.MIN_FACTOR, "slow_limit": upscale.SLOW_LIMIT, **upscale.memory(),
    }


@app.get("/api/upscale")
def upscale_status():
    return _upscale_status()


@app.post("/api/upscale/install")
def upscale_install():
    """Download the program and its small model. Only ever started by the user's click on Download."""
    if _ai_install["running"]:
        return _upscale_status()
    _ai_install.update(running=True, frac=0.0, note="Starting", error=None)

    def work() -> None:
        try:
            upscale.install(["fast"], lambda f, note: _ai_install.update(frac=round(f, 3), note=note))
        except Exception as exc:
            logging.getLogger("chopscene").warning("upscaler download failed: %s", exc)
            _ai_install.update(error=f"Could not download: {str(exc)[:200]}")
        finally:
            _ai_install["running"] = False
    threading.Thread(target=work, daemon=True, name="upscale-install").start()
    return _upscale_status()


@app.post("/api/upscale/test")
def upscale_test():
    """Time the upscaler on a few real frames so ChopScene can tell how long a clip would take."""
    if not upscale.installed_models():
        _bad(ValueError("Download the AI upscaler first."))
    if _ai_test["running"]:
        return _upscale_status()
    mem = upscale.memory()
    if not mem["memory_ok"]:
        _bad(ValueError(f"Only {mem['ram_free_gb']} GB of memory is free and AI upscaling needs {mem['ram_need_gb']:g} GB. "
                        "Close some programs and try again."))
    video = None
    for j in sorted(config.FOLDER.glob(f"*/{config.WORK}/job.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            src = json.loads(j.read_text(encoding="utf-8")).get("source") or {}
            f = j.parent / src.get("file", "")
            if f.is_file():
                video = str(f)
                at = min(30.0, max(1.0, float(src.get("duration") or 20) / 3))
                break
        except Exception:
            continue
    _ai_test.update(running=True, error=None)
    try:
        with resources.governor.slot("upscale"):
            upscale.run_benchmark("fast", video, at if video else 0.0)
    except Exception as exc:
        _ai_test["error"] = str(exc)[:300]
    finally:
        _ai_test["running"] = False
    return _upscale_status()


@app.delete("/api/upscale")
def upscale_remove():
    if _ai_install["running"]:
        _bad(ValueError("A download is in progress."))
    if _ai_test["running"] or resources.governor.status()["active"].get("upscale"):
        _bad(ValueError("The AI upscaler is working right now. Wait for it to finish or cancel that clip first."))
    try:
        upscale.uninstall()
    except upscale.UpscaleError as exc:
        _bad(exc)
    return _upscale_status()


# --------------------------------------------------------------------------- #
# jobs
# --------------------------------------------------------------------------- #
def _clean_options(raw: dict) -> dict:
    fmt = raw.get("format", "creator")
    if fmt not in render.BUILDERS:
        _bad(ValueError("Unknown format."))
    length = raw.get("clip_length", "standard")
    if length not in {c["id"] for c in config.CLIP_LENGTHS}:
        _bad(ValueError("Unknown clip length."))
    wm = raw.get("whisper_model", "small")
    if wm not in {m["id"] for m in config.WHISPER_MODELS}:
        _bad(ValueError("Unknown Whisper model."))
    return {
        "format": fmt,
        "clip_length": length,
        "whisper_model": wm,
        "language": "auto" if raw.get("language") == "auto" else "en",
        "captions": bool(raw.get("captions", True)),
        "show_title": bool(raw.get("show_title", True)),
        "follow": bool(raw.get("follow", True)),
        "enhance": raw.get("enhance") if raw.get("enhance") in render.ENHANCE else "better",
        "video_type": raw.get("video_type") if raw.get("video_type") in {t["id"] for t in brain.VIDEO_TYPES} else "other",
        "video_note": brain.clean_note(raw.get("video_note")),
        "outro": bool(raw.get("outro", False)) and brand.status("trailing")["available"],
        "test_mode": bool(raw.get("test_mode", False)),
    }


def _take(video: Path, dest: Path) -> None:
    """The person's own video for a project: the same file under a second name when the disk allows it, otherwise a copy."""
    try:
        os.link(video, dest)
    except OSError:
        shutil.copyfile(video, dest)


class LinkBody(BaseModel):
    url: str


@app.post("/api/link/info")
def link_info(body: LinkBody):
    """Look up a video link: title, length and the quality choices with estimated sizes."""
    try:
        return ytdl.video_info(body.url)
    except ytdl.DownloadError as exc:
        _bad(exc)


@app.post("/api/jobs")
async def create_job(file: UploadFile | None = File(None), options: str = Form("{}"),
                     url: str | None = Form(None), quality: int | None = Form(None),
                     title: str | None = Form(None), duration: float | None = Form(None),
                     size: float | None = Form(None), path: str | None = Form(None), origin: str = Form("page")):
    """A new project from an upload, a link, or (from the chat) a `path` on this computer."""
    try:
        opts = _clean_options(json.loads(options or "{}"))
    except json.JSONDecodeError:
        raise HTTPException(400, "Bad options.")
    origin = "chat" if origin == "chat" else "page"

    if url:  # a link instead of an upload: the worker downloads it first
        try:
            clean_url = ytdl.check_url(url)
        except ytdl.DownloadError as exc:
            _bad(exc)
        if quality is not None and not 100 <= quality <= 4400:
            raise HTTPException(400, "Unknown quality.")
        jid = jobs.new_folder((title or "Video").strip())
        return jobs.create_job(jid, (title or "Video").strip(), None, {"duration": float(duration or 0)}, opts,
                               link={"url": clean_url, "height": quality, "size": size}, origin=origin)

    local = Path(path) if path else None
    if local and not local.is_file():
        raise HTTPException(400, f"There is no file at {path}")
    if not local and file is None:
        raise HTTPException(400, "Choose a video file or paste a link.")
    name = local.name if local else file.filename or ""
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(400, f"Unsupported file type “{ext or 'unknown'}”. Use MP4, MOV, MKV, AVI, WEBM or M4V.")
    jid = jobs.new_folder(Path(name).stem)
    dest = jobs.job_dir(jid) / f"source{ext}"
    try:
        if local:
            await run_in_threadpool(_take, local, dest)
        else:
            with dest.open("wb") as out:
                while chunk := await file.read(1 << 20):
                    out.write(chunk)
    except BaseException:  # upload cancelled or connection dropped: leave nothing behind
        jobs.drop_folder(jid)
        raise
    try:
        info = await run_in_threadpool(probe, dest)
    except FFmpegError as exc:
        jobs.delete_job(jid)
        raise HTTPException(400, str(exc))
    if not info["has_audio"]:
        jobs.delete_job(jid)
        raise HTTPException(400, NO_SOUND)
    job = jobs.create_job(jid, name, dest, info, opts, origin=origin)
    return job


@app.get("/api/jobs")
def list_jobs():
    return jobs.list_jobs()


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    return _job(jid)


@app.delete("/api/jobs/{jid}")
def delete_job(jid: str):
    _job(jid)
    jobs.delete_job(jid)
    return {"ok": True}


@app.post("/api/jobs/{jid}/retry")
def retry_job(jid: str):
    job = _made(jid)
    if job["status"] == "ready" and job["unchecked"]:      # finished, but Claude was away for the check
        if any(c["status"] in ("queued", "rendering") for c in job["clips"]):
            raise HTTPException(400, "Wait until the clips have finished rendering.")
    elif job["status"] not in ("error", "cancelled"):
        raise HTTPException(400, "Only a stopped or cancelled project can be resumed.")
    jobs.retry(jid)
    return {"ok": True}


class Approval(BaseModel):
    clips: list[dict]              # {"id"} to keep, with "start", "end" and "title" when changed


@app.post("/api/jobs/{jid}/approve")
def approve(jid: str, body: Approval):
    """The person agrees with these moments: make the clips."""
    _job(jid)
    try:
        jobs.approve(jid, body.clips)
    except KeyError:
        raise HTTPException(404, "One of these moments does not exist.")
    except (TypeError, ValueError) as exc:
        _bad(exc)
    return {"ok": True}


class Others(BaseModel):
    keep: list[str] = []
    wish: str = ""


@app.post("/api/jobs/{jid}/others")
def pick_others(jid: str, body: Others):
    """Ask Claude for other moments; the ones in `keep` stay."""
    _job(jid)
    try:
        jobs.pick_others(jid, body.keep, body.wish)
    except ValueError as exc:
        _bad(exc)
    return {"ok": True}


@app.get("/api/jobs/{jid}/source")
def source_video(jid: str):
    """The original video, to listen to a moment before it is approved."""
    job = _job(jid)
    if not job["source"]["file"]:
        raise HTTPException(404, "The video is not here yet.")
    return FileResponse(jobs.job_dir(jid) / job["source"]["file"])


@app.post("/api/jobs/{jid}/open")
def open_folder(jid: str):
    """Show the finished clips in the file explorer."""
    _job(jid)
    folder = jobs.job_dir(jid).parent
    if os.name == "nt":
        os.startfile(folder)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)])
    return {"ok": True}


# --------------------------------------------------------------------------- #
# Claude: questions out, answers in (see desk.py)
# --------------------------------------------------------------------------- #
@app.get("/api/claude")
def claude_state():
    return desk.state()


@app.post("/api/claude/next")
def claude_next(fresh: bool = False):
    return {"item": desk.next_item(20.0, fresh)}


@app.post("/api/claude/answer/{tid}")
def claude_answer(tid: str, body: dict):
    try:
        return {"ok": True, "kind": desk.answer(tid, body)}
    except KeyError:
        raise HTTPException(404, "Nobody is waiting for this answer any more (it was cancelled or already answered).")
    except ValueError as exc:
        _bad(exc)


@app.post("/api/claude/finish")
def claude_finish():
    """The person pressed "I'm done" on the page."""
    desk.tell("done", None, "The person pressed \"I'm done\" on the page. Stop ChopScene and say in one or two sentences where the clips are.")
    return {"ok": True}


@app.post("/api/stop")
def stop_server():
    threading.Timer(0.3, os._exit, (0,)).start()
    return {"ok": True}


@app.get("/api/jobs/{jid}/clips/{cid}/preview/{fmt}.jpg")
def clip_preview(jid: str, cid: str, fmt: str, start: float | None = None, end: float | None = None,
                 title: str | None = None, show_title: bool | None = None, captions: bool | None = None,
                 at: float | None = None):
    """A real frame of this clip in the given design (cached), for the design picker."""
    _job(jid)
    try:
        path = jobs.preview_path(jid, cid, fmt, start, end, title, show_title, captions, at)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except FFmpegError as exc:
        raise HTTPException(500, str(exc))
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/jobs/{jid}/frame.jpg")
def source_frame(jid: str, t: float = 0.0, w: int = 960):
    """One frame of the source video, for the framing editor."""
    _job(jid)
    try:
        path = jobs.source_frame(jid, t, w)
    except FFmpegError as exc:
        raise HTTPException(500, str(exc))
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


class CropBody(BaseModel):
    mode: str
    keys: list[dict] = []
    engine: str | None = None


@app.put("/api/jobs/{jid}/clips/{cid}/crop")
def set_crop(jid: str, cid: str, body: CropBody):
    """Change how this clip is framed (centre / whole picture / follow the speaker / your own points) and render it again."""
    _made(jid)
    try:
        jobs.set_crop(jid, cid, body.mode, body.keys, body.engine)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    except ValueError as exc:
        _bad(exc)
    return {"ok": True}


class AnalyseBody(BaseModel):
    engine: str | None = None
    start: float | None = None
    end: float | None = None


@app.post("/api/jobs/{jid}/clips/{cid}/crop/analyse")
async def analyse_crop(jid: str, cid: str, body: AnalyseBody):
    """Look for the speaker in this clip now and return the framing found. Nothing is saved or rendered."""
    _job(jid)
    if body.engine and body.engine not in tracking.ENGINES:
        raise HTTPException(400, "Unknown face engine.")
    try:
        return await run_in_threadpool(jobs.analyse_crop, jid, cid, body.engine, body.start, body.end)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/jobs/{jid}/clips/{cid}/cancel")
def cancel_clip(jid: str, cid: str):
    """Stop just this clip's render. Its previous video (if any) stays in place."""
    _job(jid)
    try:
        return {"ok": True, "cancelled": jobs.cancel_clip(jid, cid)}
    except KeyError:
        raise HTTPException(404, "Clip not found.")


@app.post("/api/jobs/{jid}/cancel")
def cancel_job(jid: str):
    """Stop the running step (or queued renders). Finished work is kept so it can be resumed."""
    _job(jid)
    return {"ok": True, "cancelled": jobs.cancel_job(jid)}


class Restyle(BaseModel):
    format: str | None = None
    captions: bool | None = None
    show_title: bool | None = None
    outro: bool | None = None


@app.post("/api/jobs/{jid}/restyle")
def restyle(jid: str, body: Restyle):
    _made(jid)
    try:
        jobs.restyle(jid, fmt=body.format, captions=body.captions, show_title=body.show_title,
                     outro=body.outro if brand.status("trailing")["available"] else None)
    except ValueError as exc:
        _bad(exc)
    return {"ok": True}


# --------------------------------------------------------------------------- #
# clips
# --------------------------------------------------------------------------- #
class NewClip(BaseModel):
    start: float
    end: float
    title: str | None = None


@app.post("/api/jobs/{jid}/clips")
def add_clip(jid: str, body: NewClip):
    _made(jid)
    try:
        return jobs.add_clip(jid, body.start, body.end, body.title)
    except ValueError as exc:
        _bad(exc)


class ClipEdit(BaseModel):
    start: float | None = None
    end: float | None = None
    title: str | None = None
    format: str | None = None
    show_title: bool | None = None   # true/false = this clip's own switch; null = follow the project
    captions: bool | None = None     # same idea for captions
    outro: bool | None = None        # same idea for the trailing video
    crop: dict | None = None         # {"mode": "auto" | "center" | "whole" | "manual", "keys": [...], "engine": ...}
    ai_upscale: bool | None = None   # enlarge this clip's picture with the AI upscaler (optional download)


@app.patch("/api/jobs/{jid}/clips/{cid}")
def edit_clip(jid: str, cid: str, body: ClipEdit):
    _made(jid)
    try:
        extra = {k: getattr(body, k) for k in ("show_title", "captions", "outro", "crop", "ai_upscale") if k in body.model_fields_set}
        jobs.edit_clip(jid, cid, start=body.start, end=body.end, title=body.title, fmt=body.format, **extra)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    except ValueError as exc:
        _bad(exc)
    return {"ok": True}


@app.get("/api/jobs/{jid}/clips/{cid}/upscale")
def clip_upscale_plan(jid: str, cid: str, fmt: str | None = None):
    """Would AI upscaling help this clip (in design `fmt`), and how long would it take on this computer?"""
    _job(jid)
    if fmt is not None and fmt not in render.BUILDERS:
        raise HTTPException(400, "Unknown format.")
    try:
        return jobs.ai_plan(jid, cid, fmt)
    except KeyError:
        raise HTTPException(404, "Clip not found.")


@app.delete("/api/jobs/{jid}/clips/{cid}")
def delete_clip(jid: str, cid: str):
    _made(jid)
    jobs.delete_clip(jid, cid)
    return {"ok": True}


class Resub(BaseModel):
    model: str = "medium"
    language: str = "en"


@app.post("/api/jobs/{jid}/clips/{cid}/resubtitle")
def resubtitle(jid: str, cid: str, body: Resub):
    _made(jid)
    try:
        jobs.resubtitle(jid, cid, body.model, body.language)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    except ValueError as exc:
        _bad(exc)
    return {"ok": True}


@app.post("/api/jobs/{jid}/clips/{cid}/retitle")
def retitle(jid: str, cid: str):
    _made(jid)
    try:
        jobs.regenerate_title(jid, cid)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    return {"ok": True}


class PostText(BaseModel):
    text: str


@app.post("/api/jobs/{jid}/clips/{cid}/post")
def write_post(jid: str, cid: str):
    """Ask the AI for a caption and hashtags to post this clip with. The answer appears in the clip as `post`."""
    _made(jid)
    try:
        jobs.write_post(jid, cid)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    except ValueError as exc:
        _bad(exc)
    return {"ok": True}


@app.put("/api/jobs/{jid}/clips/{cid}/post")
def save_post(jid: str, cid: str, body: PostText):
    _made(jid)
    try:
        jobs.save_post(jid, cid, body.text)
    except KeyError:
        raise HTTPException(404, "Clip not found.")
    except ValueError as exc:
        _bad(exc)
    return {"ok": True}


def _file_name(clip: dict) -> str:
    """The clip's title as a file name: letters of every language, including the vowel signs of Hindi, Arabic, Thai ..."""
    return "".join(ch for ch in clip["title"] if ch.isalnum() or ch in " -_\u2019'" or unicodedata.category(ch)[0] == "M").strip() or clip["id"]


@app.get("/api/jobs/{jid}/clips/{cid}/subtitles")
def subtitles(jid: str, cid: str):
    """The clip's words as a subtitle file: {"name": "Title.srt", "text": "1\\n00:00:00,000 --> ..."}"""
    clip = next((c for c in _made(jid)["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "Clip not found.")
    text = jobs.subtitles(jid, cid)
    if not text:
        raise HTTPException(400, "Nothing is said in this clip, so there are no subtitles.")
    return {"name": f"{_file_name(clip)}.srt", "text": text}


@app.get("/api/jobs/{jid}/clips/{cid}/download")
def download(jid: str, cid: str, raw: bool = False):
    job = _job(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "Clip not found.")
    safe = _file_name(clip)
    if raw:
        path = jobs.raw_clip(jid, cid)
        return FileResponse(path, media_type="video/mp4", filename=f"{safe} (raw).mp4")
    path = jobs.job_dir(jid) / "clips" / f"{cid}.mp4"
    if not path.exists():
        raise HTTPException(404, "This clip is not rendered yet.")
    return FileResponse(path, media_type="video/mp4", filename=f"{safe}.mp4")


# --------------------------------------------------------------------------- #
# media & front end
# --------------------------------------------------------------------------- #
@app.get("/media/{jid}/clips/{name}")
def media(jid: str, name: str):
    base = (jobs.job_dir(jid) / "clips").resolve()
    target = (base / name).resolve()
    if target.parent != base or target.suffix not in {".mp4", ".jpg"} or not target.is_file():
        raise HTTPException(404)
    return FileResponse(target, headers={"Cache-Control": "no-cache"})


@app.get("/")
def index():
    return FileResponse(config.WEB / "index.html", headers={"Cache-Control": "no-cache"})


class _FreshStatic(StaticFiles):
    """The page files are re-checked on every load, so an update is never hidden behind an old cached copy."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", _FreshStatic(directory=config.WEB), name="static")


@app.exception_handler(Exception)
async def _unhandled(_, exc: Exception):
    logging.exception("unhandled")
    return JSONResponse({"detail": f"{exc.__class__.__name__}: {exc}"}, status_code=500)
