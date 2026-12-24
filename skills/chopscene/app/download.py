"""Fetch a video from a link with yt-dlp (YouTube and most other video sites)."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from . import cancel
from .config import find_binary


class DownloadError(RuntimeError):
    pass


def check_url(url: str) -> str:
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise DownloadError("Paste a full video link that starts with https://")
    return url


def _base_opts() -> dict:
    opts: dict = {
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "noplaylist": True,
        "ffmpeg_location": str(Path(find_binary("ffmpeg")).parent),
        "socket_timeout": 30,
    }
    if shutil.which("node"):  # YouTube needs a JavaScript runtime for some formats
        opts["js_runtimes"] = {"node": {}}
    return opts


def _clean(exc: Exception) -> str:
    msg = str(exc)
    for junk in ("ERROR: ", "\x1b[0;31mERROR:\x1b[0m "):
        msg = msg.replace(junk, "")
    return msg.strip()[:400]


def video_info(url: str) -> dict:
    """Title, duration and the quality choices (with estimated download sizes)."""
    import yt_dlp

    url = check_url(url)
    try:
        with yt_dlp.YoutubeDL({**_base_opts(), "skip_download": True}) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise DownloadError(_clean(exc)) from exc
    if info.get("_type") == "playlist" and info.get("entries"):
        info = info["entries"][0]
    if info.get("is_live"):
        raise DownloadError("Live streams can't be downloaded. Try again once the stream has ended.")

    formats = info.get("formats") or []
    audio = [f for f in formats if f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")]
    audio_size = max((f.get("filesize") or f.get("filesize_approx") or 0 for f in audio), default=0)
    by_height: dict[int, int] = {}
    for f in formats:
        h = f.get("height")
        if not h or f.get("vcodec") in (None, "none"):
            continue
        size = f.get("filesize") or f.get("filesize_approx") or 0
        by_height[h] = max(by_height.get(h, 0), size)
    if not by_height:
        raise DownloadError("No downloadable video formats were found for this link.")
    qualities = [{"height": h, "label": f"{h}p", "size": (s + audio_size) if s else None}
                 for h, s in sorted(by_height.items(), reverse=True)]
    return {
        "title": info.get("title") or "Video",
        "channel": info.get("uploader") or info.get("channel") or "",
        "duration": info.get("duration") or 0,
        "thumbnail": info.get("thumbnail"),
        "qualities": qualities,
        "url": url,
    }


def _format(height: int | None) -> str:
    if not height:
        return "bv*[vcodec^=avc1]+ba[ext=m4a]/bv*+ba/b"
    return (f"bv*[height<={height}][vcodec^=avc1]+ba[ext=m4a]/bv*[height<={height}]+ba/"
            f"b[height<={height}]/b")


def download(url: str, height: int | None, dest_dir: Path,
             on_progress: Callable[[float, str], None] | None = None) -> Path:
    """Download into dest_dir/source.<ext> and return the file. Progress is 0..1."""
    import yt_dlp

    url = check_url(url)
    dest_dir.mkdir(parents=True, exist_ok=True)
    seen: list[str] = []

    def hook(d: dict) -> None:
        cancel.check()
        if d.get("status") != "downloading" or not on_progress:
            return
        name = d.get("filename", "")
        if name not in seen:
            seen.append(name)
        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
        frac = (d.get("downloaded_bytes") or 0) / total if total else 0.0
        # video is the big stream, audio is the small one that follows it
        overall = frac * 0.92 if len(seen) <= 1 else 0.92 + frac * 0.08
        speed, eta = d.get("speed"), d.get("eta")
        bits = [f"Downloading {int(overall * 100)}%"]
        if speed:
            bits.append(f"{speed / 1e6:.1f} MB/s")
        if eta:
            bits.append(f"{int(eta // 60)}:{int(eta % 60):02d} left")
        on_progress(min(overall, 0.99), " · ".join(bits))

    opts = {**_base_opts(), "format": _format(height), "merge_output_format": "mp4",
            "outtmpl": str(dest_dir / "source.%(ext)s"), "progress_hooks": [hook], "overwrites": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
    except Exception as exc:
        raise DownloadError(_clean(exc)) from exc
    files = [p for p in dest_dir.glob("source.*") if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".m4v"}]
    if not files:
        raise DownloadError("The download finished but no video file was produced.")
    return max(files, key=lambda p: p.stat().st_mtime)
