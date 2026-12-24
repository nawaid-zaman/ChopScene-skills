"""Paths, settings and ffmpeg discovery.

Three places: ROOT is the skill itself (never written to, so an update cannot lose anything), HOME keeps what belongs to
this computer (Python packages, settings, logo, trailing video), and FOLDER is the ChopScene folder inside the folder
Claude Code works in, with one folder of finished clips per video."""
from __future__ import annotations

import glob
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("CHOPSCENE_HOME") or Path.home() / ".chopscene")
FOLDER = Path(os.environ.get("CHOPSCENE_FOLDER") or Path.cwd() / "ChopScene")
WORK = ".work"                  # inside each video's folder: the source, transcript and everything needed to edit later
WEB = ROOT / "web"
ENV_FILE = HOME / "settings.env"

HOME.mkdir(parents=True, exist_ok=True)
load_dotenv(ENV_FILE)


def hide(path: Path) -> None:
    """Windows does not hide names that start with a dot by itself."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(str(path), 2)


def prepare_folder() -> None:
    """Make the ChopScene folder. Its own .gitignore keeps videos out of any Git project around it."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    note = FOLDER / ".gitignore"
    if not note.exists():
        note.write_text("# Made by ChopScene: videos and clips stay out of Git.\n*\n", encoding="utf-8")
        hide(note)


prepare_folder()


def ask_first() -> bool:
    """Show the chosen moments and wait for an OK before clips are made?"""
    return os.environ.get("CHOPSCENE_ASK_FIRST", "1") != "0"


def check_clips() -> bool:
    """Does Claude look at the finished clips?"""
    return os.environ.get("CHOPSCENE_CHECK", "1") != "0"

# --------------------------------------------------------------------------- #
# ffmpeg
# --------------------------------------------------------------------------- #
_bins: dict[str, str] = {}


def find_binary(name: str) -> str:
    """Locate ffmpeg / ffprobe, including a fresh winget install that the
    current shell's PATH may not know about yet."""
    if name in _bins:
        return _bins[name]
    found = shutil.which(name)
    if not found:
        local = os.environ.get("LOCALAPPDATA")
        candidates: list[str] = []
        if local:
            candidates += glob.glob(
                os.path.join(local, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "**", f"{name}.exe"),
                recursive=True,
            )
            candidates.append(os.path.join(local, "Microsoft", "WinGet", "Links", f"{name}.exe"))
        candidates += [rf"C:\ffmpeg\bin\{name}.exe", rf"C:\Program Files\ffmpeg\bin\{name}.exe",
                       f"/usr/local/bin/{name}", f"/opt/homebrew/bin/{name}"]
        found = next((c for c in candidates if os.path.exists(c)), None)
    if not found:
        raise RuntimeError(f"{name} was not found. Install ffmpeg (winget install Gyan.FFmpeg) and restart.")
    _bins[name] = found
    # Whisper shells out to a bare "ffmpeg", so make sure it is on PATH.
    bindir = str(Path(found).parent)
    if bindir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = bindir + os.pathsep + os.environ.get("PATH", "")
    return found


def ffmpeg_ok() -> bool:
    try:
        find_binary("ffmpeg")
        find_binary("ffprobe")
        return True
    except RuntimeError:
        return False


def fonts_dir() -> str | None:
    """Folder libass should search for fonts (Windows ships them centrally)."""
    win = os.environ.get("WINDIR")
    if win and Path(win, "Fonts").exists():
        return str(Path(win, "Fonts")).replace("\\", "/")
    for p in ("/usr/share/fonts", "/Library/Fonts"):
        if Path(p).exists():
            return p
    return None


TEST_SECONDS = 300.0        # a test run looks at this much of the video


def save_env(values: dict[str, str]) -> None:
    """Upsert KEY=value lines in the settings file and refresh os.environ."""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    for key, val in values.items():
        os.environ[key] = val
        new = f'{key}="{val}"'
        for i, line in enumerate(lines):
            if line.split("=", 1)[0].strip() == key:
                lines[i] = new
                break
        else:
            lines.append(new)
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Options offered in the UI
# --------------------------------------------------------------------------- #
WHISPER_MODELS = [
    {"id": "tiny", "label": "Tiny", "hint": "Fastest, roughest"},
    {"id": "base", "label": "Base", "hint": "Fast"},
    {"id": "small", "label": "Small", "hint": "Balanced"},
    {"id": "medium", "label": "Medium", "hint": "Accurate, slower"},
    {"id": "large", "label": "Large", "hint": "Best, needs a strong GPU"},
]

CLIP_LENGTHS = [
    {"id": "short", "label": "Short", "min": 20, "max": 60, "hint": "20–60 s"},
    {"id": "standard", "label": "Standard", "min": 30, "max": 120, "hint": "30–120 s"},
    {"id": "long", "label": "Long", "min": 60, "max": 180, "hint": "1–3 min"},
    {"id": "story", "label": "Story", "min": 60, "max": 300, "hint": "1–5 min"},
]
