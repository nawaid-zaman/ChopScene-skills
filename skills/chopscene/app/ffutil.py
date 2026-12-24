"""Thin ffmpeg / ffprobe helpers."""
from __future__ import annotations

import json
import logging
import re
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable

from . import cancel
from .config import find_binary

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


log = logging.getLogger("chopscene")


class FFmpegError(RuntimeError):
    pass


UNREADABLE = "This file cannot be read as a video. It may be damaged or not fully copied. Check that it plays, or save it again as an MP4."
NO_SOUND = "This video has no sound. ChopScene finds clips by listening to what is said, so it needs a video with speech."


def probe(path: str | Path) -> dict:
    """Return duration, display size (rotation aware) and audio presence."""
    cmd = [find_binary("ffprobe"), "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", str(path)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", creationflags=NO_WINDOW)
    if res.returncode != 0:
        log.warning("ffprobe could not read %s: %s", path, res.stderr.strip()[:300])
        raise FFmpegError(UNREADABLE)
    info = json.loads(res.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        raise FFmpegError("There is no picture in this file, only sound. Choose a video.")
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = rot or int(float((v.get("tags") or {}).get("rotate", 0) or 0))
    if abs(rot) % 180 == 90:
        w, h = h, w
    dur = float(info.get("format", {}).get("duration") or v.get("duration") or 0)
    fps = 0.0
    try:
        num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
        fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    except ValueError:
        pass
    return {"duration": dur, "width": w, "height": h, "has_audio": has_audio, "fps": round(fps, 3)}


LOUDNESS = -14.0           # LUFS: the level YouTube, TikTok and Instagram play videos at
MAX_BOOST = 24.0           # dB: more than this would only bring up the noise of an almost silent recording


def even_sound(path: str | Path, start: float | None = None, duration: float | None = None) -> str:
    """The ffmpeg audio filter that brings this stretch of sound to LOUDNESS (with a comma at the end), or "" when there is
    nothing to measure. It measures first and then turns the volume up or down once, so quiet and loud moments keep their
    character; the limiter only catches peaks that would crackle."""
    part = ([] if start is None else ["-ss", f"{start:.3f}"]) + ([] if duration is None else ["-t", f"{duration:.3f}"])
    res = subprocess.run([find_binary("ffmpeg"), "-hide_banner", "-nostats", *part, "-i", str(path), "-map", "0:a:0", "-vn",
                          "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    found = re.search(r'"input_i"\s*:\s*"(-?[\d.]+)"', res.stderr)          # "-inf" for silence does not match
    if res.returncode or not found or float(found[1]) < -60:
        return ""
    gain = min(MAX_BOOST, LOUDNESS - float(found[1]))
    return f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false,"          # 0.84 = -1.5 dB


def run_ffmpeg(args: list[str], *, cwd: str | Path | None = None, total: float | None = None,
               on_progress: Callable[[float], None] | None = None, threads: int | None = None) -> None:
    """Run ffmpeg, reporting 0..1 progress when `total` seconds is known. `threads` caps how many CPU threads
    it may use (the Resource Governor decides this so several renders can share the machine)."""
    limit = ["-filter_threads", str(threads), "-filter_complex_threads", str(threads)] if threads else []
    cmd = [find_binary("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error",
           "-progress", "pipe:1", "-nostats", *limit, *args]
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as err:
        proc = subprocess.Popen(cmd, cwd=str(cwd) if cwd else None, stdout=subprocess.PIPE,
                                stderr=err, text=True, encoding="utf-8", errors="replace",
                                creationflags=NO_WINDOW)
        assert proc.stdout is not None
        ev = cancel.current_event()
        if ev is not None:
            def watch() -> None:
                while proc.poll() is None:
                    if ev.wait(0.3):
                        proc.terminate()
                        return
            threading.Thread(target=watch, daemon=True).start()
        for line in proc.stdout:
            line = line.strip()
            if on_progress and total and line.startswith("out_time_us="):
                try:
                    on_progress(max(0.0, min(1.0, int(line.split("=")[1]) / 1e6 / total)))
                except ValueError:
                    pass
        proc.wait()
        if ev is not None and ev.is_set():
            raise cancel.Cancelled()
        if proc.returncode != 0:
            err.seek(0)
            raise FFmpegError(err.read().strip()[:900] or f"ffmpeg exited with {proc.returncode}")
