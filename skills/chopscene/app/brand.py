"""The user's own logo and trailing video. There is no default for either: without one, nothing is shown or added."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import BinaryIO

from . import config
from .ffutil import FFmpegError, probe, run_ffmpeg
from .resources import governor

DIR = config.HOME / "brand"
MB = 1024 * 1024
LOGO_BYTES = 10 * MB
LOGO_SIDE = 8000
TRAIL_BYTES = 500 * MB
TRAIL_SECONDS = 60


# --------------------------------------------------------------------------- #
# which file is in use: brand/<kind>.txt holds the name of the user's own file, without it there is none
# --------------------------------------------------------------------------- #
def path(kind: str) -> Path | None:
    try:
        own = DIR / Path((DIR / f"{kind}.txt").read_text(encoding="utf-8").strip()).name
        if own.is_file():
            return own
    except OSError:
        pass
    return None


def status(kind: str) -> dict:
    """`v` changes whenever the file does, so nothing old is shown from a cache."""
    f = path(kind)
    if f is None:
        return {"custom": False, "available": False, "v": "none"}
    try:
        st = f.stat()
        v = hashlib.sha1(f"{f.name}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:10]
    except OSError:
        v = "none"
    return {"custom": f.parent == DIR, "available": v != "none", "v": v}


def _tidy(kind: str, keep: str = "") -> None:
    """Remove files that are no longer used. A recent one may still be read by a clip that is being made."""
    for f in DIR.glob(f"{kind}_*"):
        try:
            if f.name != keep and time.time() - f.stat().st_mtime > 3600:
                f.unlink()
        except OSError:
            pass


def _use(kind: str, out: Path) -> dict:
    tmp = DIR / f"{kind}.tmp"
    tmp.write_text(out.name, encoding="utf-8")
    tmp.replace(DIR / f"{kind}.txt")
    _tidy(kind, out.name)
    return status(kind)


def reset(kind: str) -> dict:
    (DIR / f"{kind}.txt").unlink(missing_ok=True)
    _tidy(kind)
    return status(kind)


# --------------------------------------------------------------------------- #
# logo
# --------------------------------------------------------------------------- #
def _is_picture(data: bytes) -> bool:
    return data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff") or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")


def save_logo(data: bytes) -> dict:
    if len(data) > LOGO_BYTES:
        raise ValueError("This picture is larger than 10 MB. Save a smaller version and try again.")
    if not _is_picture(data):
        raise ValueError("Use a PNG, JPG or WebP picture for the logo.")
    DIR.mkdir(parents=True, exist_ok=True)
    name = f"logo_{time.time_ns()}"
    raw, out = DIR / f"{name}.upload", DIR / f"{name}.png"
    try:
        raw.write_bytes(data)
        info = probe(raw)
        if max(info["width"], info["height"]) > LOGO_SIDE:
            raise ValueError(f"This picture is larger than {LOGO_SIDE} pixels. Save a smaller version and try again.")
        # three times the size it has in a clip is plenty, and keeps every render quick
        run_ffmpeg(["-i", str(raw), "-frames:v", "1",
                    "-vf", "scale=w='min(iw,1260)':h='min(ih,480)':force_original_aspect_ratio=decrease:flags=lanczos,format=rgba", str(out)])
        if not out.is_file():
            raise FFmpegError("no picture")
    except FFmpegError:
        out.unlink(missing_ok=True)
        raise ValueError("This picture could not be read. Save it again as a PNG and try once more.")
    finally:
        raw.unlink(missing_ok=True)
    return _use("logo", out)


# --------------------------------------------------------------------------- #
# trailing video ("outro" in the saved projects)
# --------------------------------------------------------------------------- #
_trail: dict = {"v": None, "info": None}


def trailing() -> dict | None:
    """The trailing video in use: {"path", "duration", "has_audio"}, or None when there is none."""
    st = status("trailing")
    if not st["available"]:
        return None
    if _trail["v"] != st["v"]:
        f = path("trailing")
        info = probe(f)
        _trail.update(v=st["v"], info={"path": str(f), "duration": info["duration"], "has_audio": info["has_audio"]})
    return _trail["info"]


def trailing_seconds() -> float:
    try:
        t = trailing()
    except FFmpegError:
        t = None
    return t["duration"] if t else 0.0


def trailing_status() -> dict:
    return {**status("trailing"), "seconds": round(trailing_seconds(), 1), "max_seconds": TRAIL_SECONDS}


def save_trailing(stream: BinaryIO, ext: str) -> dict:
    """Keep the user's video in the shape of a clip (1080x1920, 30 fps), so adding it to a clip needs no extra work."""
    DIR.mkdir(parents=True, exist_ok=True)
    name = f"trailing_{time.time_ns()}"
    raw, out = DIR / f"{name}.upload{ext}", DIR / f"{name}.mp4"
    done = False
    try:
        size = 0
        with raw.open("wb") as f:
            while chunk := stream.read(MB):
                size += len(chunk)
                if size > TRAIL_BYTES:
                    raise ValueError("This video is larger than 500 MB. Save a smaller version and try again.")
                f.write(chunk)
        info = probe(raw)
        dur = info["duration"]
        if dur < 0.5:
            raise ValueError("This video is shorter than half a second.")
        if dur > TRAIL_SECONDS + 0.5:
            raise ValueError(f"This video is {round(dur)} seconds long. A trailing video can be at most {TRAIL_SECONDS} seconds.")
        threads = governor.threads_for("render", 2)
        sound = ["-map", "0:a:0", "-af", "aresample=48000,apad", "-c:a", "aac", "-ac", "2", "-b:a", "192k"] if info["has_audio"] else ["-an"]
        run_ffmpeg(["-i", str(raw), "-map", "0:v:0",
                    "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x131313,"
                           "setsar=1,fps=30,format=yuv420p",
                    *sound, "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", str(threads),
                    "-movflags", "+faststart", str(out)], threads=threads)
        if probe(out)["duration"] <= 0:
            raise FFmpegError("empty")
        done = True
    except FFmpegError:
        raise ValueError("This video could not be read. Save it again as an MP4 and try once more.")
    finally:
        raw.unlink(missing_ok=True)
        if not done:
            out.unlink(missing_ok=True)
    _use("trailing", out)
    return trailing_status()
