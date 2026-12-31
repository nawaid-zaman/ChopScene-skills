"""ChopScene's command line, used by Claude (see SKILL.md) and by install.bat. Needs only Python itself.

    python chopscene.py setup [--yes]      what is missing on this computer; --yes installs it
    python chopscene.py start [--open]     run ChopScene for the current folder (keeps running); --open shows the page
    python chopscene.py wait               wait until ChopScene has a question or news for Claude, print it, end
    python chopscene.py answer ID [FILE]   hand in the answer (JSON from FILE or standard input)
    python chopscene.py add VIDEO|LINK     start a project from the chat (see `add --help` for the choices)
    python chopscene.py approve PROJECT    make the clips: all, --keep c1,c3, or JSON with changes on standard input
    python chopscene.py others PROJECT     ask for other moments (--keep c1 --wish "more humour")
    python chopscene.py resume PROJECT     carry on with a stopped project
    python chopscene.py status             what is running, and the projects of this folder
    python chopscene.py settings NAME=yes  ask_first and check_clips: yes or no
    python chopscene.py call METHOD PATH [JSON]   anything else the page can do
    python chopscene.py open | stop
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("CHOPSCENE_HOME") or Path.home() / ".chopscene")
ENV = HOME / "env"
PYTHON = Path(os.environ.get("CHOPSCENE_PYTHON") or ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))      # the variable: for developers
READY = ENV / "chopscene-ready.txt"
MARK = "Made by ChopScene"
PORT = 8777
ME = f'python "{Path(__file__).resolve()}"'

for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8", errors="replace")


class Problem(Exception):
    """Shown to the person or to Claude as it is, without technical details."""


def say(*text) -> None:
    print(*text, flush=True)


# --------------------------------------------------------------------------- #
# setup
# --------------------------------------------------------------------------- #
def requirements_stamp() -> str:
    return hashlib.sha1((ROOT / "requirements.txt").read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def packages_ready() -> bool:
    try:
        if os.environ.get("CHOPSCENE_PYTHON"):
            return PYTHON.exists()
        return PYTHON.exists() and READY.read_text() == requirements_stamp()
    except OSError:
        return False


def ffmpeg_ready() -> bool:
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return True
    local = Path(os.environ.get("LOCALAPPDATA") or "-")
    return any((local / "Microsoft" / "WinGet" / "Packages").glob("*FFmpeg*/**/ffmpeg.exe")) or Path(r"C:\ffmpeg\bin\ffmpeg.exe").exists()


def fits(command: list[str], needs: str = "sys") -> bool:
    """ChopScene's packages exist for Python 3.12, 3.13 and 3.14. Newer versions do not have all of them yet."""
    try:
        return subprocess.run([*command, "-c", f"import {needs}, sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 14))"],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def fitting_python() -> list[str]:
    commands = [[sys.executable]]
    for version in ("3.14", "3.13", "3.12"):
        commands += [["py", f"-{version}"], [f"python{version}"]]
    for command in commands:
        if fits(command):
            return command
    raise Problem(f"ChopScene needs Python 3.14 (3.13 and 3.12 also work); this is {sys.version.split()[0]}. "
                  "Get it with: winget install Python.Python.3.14   Then run this again.")


def setup(args) -> int:
    todo = []
    if not packages_ready():
        fitting_python()      # say it now, not after the person said yes
        todo.append(f"ChopScene's Python packages: about 1.5 GB on disk, in {ENV}")
    if not ffmpeg_ready():
        todo.append("ffmpeg, the program that cuts video: about 0.5 GB on disk" + (", installed with winget (Gyan.FFmpeg)" if shutil.which("winget") else ""))
    if not todo:
        say("ChopScene is ready. Nothing to install.")
        return 0
    if not args.yes:
        say("Still needed, once for this computer:")
        for t in todo:
            say("-", t)
        say("The first video also downloads the speech recognition model (0.5 GB for the default, Small).")
        say(f"\nTo install: {ME} setup --yes   (takes up to 10 minutes)")
        return 2
    if not ffmpeg_ready():
        if not shutil.which("winget"):
            raise Problem("ffmpeg is missing. Install it from ffmpeg.org so that `ffmpeg` works in a terminal, then run this again.")
        say("Installing ffmpeg...")
        if subprocess.run(["winget", "install", "-e", "--id", "Gyan.FFmpeg", "--accept-source-agreements", "--accept-package-agreements"]).returncode and not ffmpeg_ready():
            raise Problem("ffmpeg could not be installed. Run: winget install Gyan.FFmpeg")
    if not packages_ready():
        HOME.mkdir(parents=True, exist_ok=True)
        if not fits([str(PYTHON)], "pip"):      # not there, cut short, or made with a Python that does not fit
            say("Making a place for ChopScene's packages...")
            subprocess.run([*fitting_python(), "-m", "venv", "--clear", str(ENV)], check=True)
        say("Downloading the packages. This takes up to 10 minutes...")
        pip = [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "-q"]
        if subprocess.run([*pip, "-r", str(ROOT / "requirements.txt")]).returncode:
            raise Problem("The packages could not be installed. The lines above say why. Check the internet connection and run this again.")
        # Without its own OpenCV: it would clash with the headless one. Following the speaker also works without MediaPipe.
        if subprocess.run([*pip, "--no-deps", "mediapipe==1.5.0"]).returncode:
            say("MediaPipe is not available for this computer; the lighter face detector is used instead.")
        READY.write_text(requirements_stamp())
    say("ChopScene is ready.")
    return 0


# --------------------------------------------------------------------------- #
# the running server
# --------------------------------------------------------------------------- #
def is_ours(folder: Path) -> bool:
    try:
        return MARK in (folder / ".gitignore").read_text(encoding="utf-8")
    except OSError:
        return False


def folder_here() -> Path:
    """The ChopScene folder for the current folder. Something else with that name is left alone."""
    here = Path.cwd()
    if is_ours(here):
        return here
    for name in ("ChopScene", "ChopScene clips"):
        f = here / name
        if not f.exists() or is_ours(f) or (f.is_dir() and not any(f.iterdir())):
            return f
    raise Problem(f"{here} already has folders called ChopScene and ChopScene clips with other things in them. Use another folder.")


def request(url: str, method: str = "GET", body=None, form: dict | None = None, timeout: float = 60):
    data, head = None, {}
    if form is not None:
        data, head = urllib.parse.urlencode({k: v for k, v in form.items() if v is not None}).encode(), {"Content-Type": "application/x-www-form-urlencoded"}
    elif body is not None:
        data, head = json.dumps(body).encode(), {"Content-Type": "application/json"}
    req = urllib.request.Request(url, data=data, headers=head, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if "json" in (r.headers.get("Content-Type") or "") else f"({len(raw)} bytes, {r.headers.get('Content-Type')})"
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", "replace")
        try:
            text = json.loads(text)["detail"]
        except (ValueError, KeyError, TypeError):
            pass
        raise Problem(text if isinstance(text, str) else json.dumps(text))


def alive(info_file: Path) -> str | None:
    """The address in this file, if ChopScene answers there."""
    try:
        info = json.loads(info_file.read_text(encoding="utf-8"))
        cfg = request(info["url"] + "/api/config", timeout=5)
        return info["url"] if Path(cfg["folder"]) == Path(info["folder"]) else None
    except (OSError, ValueError, KeyError, TypeError, Problem):
        return None


def server(must: bool = True) -> str | None:
    here = Path.cwd()
    for d in (here, *here.parents):
        for f in (d / ".server.json", d / "ChopScene" / ".server.json", d / "ChopScene clips" / ".server.json"):
            if f.exists() and (url := alive(f)):
                return url
    if url := alive(HOME / "last.json"):
        return url
    if must:
        raise Problem(f"ChopScene is not running. Start it in the background: {ME} start")
    return None


def free_port() -> int:
    for port in (*range(PORT, PORT + 20), 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise Problem("No free port was found.")


def start(args) -> int:
    folder = folder_here()
    if url := alive(folder / ".server.json"):
        say(f"ChopScene is already running for this folder: {url}")
        if args.open:
            webbrowser.open(url)
        return 0
    if not packages_ready() or not ffmpeg_ready():
        raise Problem(f"ChopScene is not set up on this computer yet. See what is needed: {ME} setup")
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "CHOPSCENE_HOME": str(HOME), "CHOPSCENE_FOLDER": str(folder), "PYTHONIOENCODING": "utf-8"}
    HOME.mkdir(parents=True, exist_ok=True)
    with open(HOME / "server.log", "w", encoding="utf-8") as log:
        child = subprocess.Popen([str(PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
                                 cwd=ROOT, env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
        try:
            end = time.time() + 90
            while time.time() < end and child.poll() is None:
                try:
                    request(url + "/api/config", timeout=3)
                    break
                except (OSError, Problem):
                    time.sleep(0.3)
            else:
                child.kill()
                raise Problem("ChopScene did not start:\n" + (HOME / "server.log").read_text(encoding="utf-8", errors="replace")[-1500:])
            info = json.dumps({"url": url, "folder": str(folder)})
            for f in (folder / ".server.json", HOME / "last.json"):
                f.unlink(missing_ok=True)
                f.write_text(info, encoding="utf-8")
            say(f"ChopScene is running: {url}\nClips are saved in: {folder}")
            if args.open:
                webbrowser.open(url)
            child.wait()
        except KeyboardInterrupt:
            child.terminate()
    (folder / ".server.json").unlink(missing_ok=True)
    say("ChopScene has stopped.")
    return 0


# --------------------------------------------------------------------------- #
# Claude's side
# --------------------------------------------------------------------------- #
def wait(args) -> int:
    url, fresh, lost = server(), True, None
    while True:
        try:
            item = request(f"{url}/api/claude/next?fresh={'true' if fresh else 'false'}", "POST", timeout=60)["item"]
            fresh, lost = False, None
        except (OSError, Problem):
            lost = lost or time.time()
            if time.time() - lost > 12:
                say("ChopScene is not running any more, so there is nothing to wait for.")
                return 3
            time.sleep(1)
            continue
        if not item:
            continue
        if item["id"]:
            say(f"QUESTION {item['id']} ({item['kind']}) for project {item['project']}\n\n{item['text']}\n\n"
                f"Hand in the JSON with: {ME} answer {item['id']}   (JSON on standard input, or a file name after the id)")
        else:
            say(f"NEWS ({item['kind']})\n\n{item['text']}")
        return 0


def read_json(path: str | None) -> dict:
    raw = Path(path).read_bytes() if path and path != "-" else sys.stdin.buffer.read()
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise Problem("The JSON is not UTF-8 text.")
    except ValueError as exc:
        raise Problem(f"That is not valid JSON: {exc}")


def answer(args) -> int:
    request(f"{server()}/api/claude/answer/{args.id}", "POST", read_json(args.file))
    say("Accepted. Wait for the next one in the background again.")
    return 0


def add(args) -> int:
    url = server()
    cfg = request(url + "/api/config")
    options = {"format": args.design, "clip_length": args.length, "whisper_model": args.speech, "language": args.language, "video_type": args.type,
               "video_note": args.note, "captions": not args.no_captions, "show_title": not args.no_title, "outro": args.trailing, "test_mode": args.test}
    for what, given, known in (("design", args.design, cfg["formats"]), ("length", args.length, cfg["clip_lengths"]),
                               ("speech", args.speech, cfg["whisper_models"]), ("type", args.type, cfg["video_types"])):
        if given not in (ids := [x["id"] for x in known]):
            raise Problem(f"--{what} must be one of: {', '.join(ids)}")
    form = {"options": json.dumps(options), "origin": "chat"}
    if args.video.lower().startswith(("http://", "https://")):
        info = request(url + "/api/link/info", "POST", {"url": args.video}, timeout=180)
        heights = [q for q in info["qualities"] if q["height"] <= 1080] or info["qualities"][-1:]
        best = heights[0] if heights else {}
        form.update(url=info["url"], title=info["title"], duration=info.get("duration") or 0, quality=best.get("height"), size=best.get("size"))
    else:
        form["path"] = str(Path(args.video).expanduser().resolve())
    job = request(url + "/api/jobs", "POST", form=form, timeout=600)
    est = request(url + "/api/estimate", "POST", {"duration": job["source"]["duration"] or 60, "options": options})
    say(f'Started "{job["name"]}" (project {job["id"]}). About {max(1, round(est["total"] / 60))} minutes on this computer, plus the time the person takes to approve.')
    return 0


def approve(args) -> int:
    url = server()
    if args.changes:
        clips = read_json(args.changes)
        clips = clips.get("clips") if isinstance(clips, dict) else clips
    else:
        keep = args.keep.split(",") if args.keep else [c["id"] for c in request(f"{url}/api/jobs/{args.project}")["clips"]]
        clips = [{"id": k.strip()} for k in keep]
    request(f"{url}/api/jobs/{args.project}/approve", "POST", {"clips": clips})
    say(f"Approved: {len(clips)} clip{'s' if len(clips) != 1 else ''} will be made.")
    return 0


def others(args) -> int:
    keep = [k.strip() for k in args.keep.split(",")] if args.keep else []
    request(f"{server()}/api/jobs/{args.project}/others", "POST", {"keep": keep, "wish": args.wish})
    say("Asked. The question arrives through wait.")
    return 0


def resume(args) -> int:
    request(f"{server()}/api/jobs/{args.project}/retry", "POST")
    say("Carrying on.")
    return 0


def status(args) -> int:
    url = server(must=False)
    if not url:
        say("ChopScene is not running" + (" (and not set up yet)." if not packages_ready() else "."))
        return 0
    cfg, claude = request(url + "/api/config"), request(url + "/api/claude")
    say(f"Running: {url}\nFolder: {cfg['folder']}\nask_first: {'yes' if cfg['ask_first'] else 'no'}, check_clips: {'yes' if cfg['check_clips'] else 'no'}"
        f"\nQuestions waiting for Claude: {claude['waiting']}\nProjects:")
    for j in request(url + "/api/jobs"):
        say(f"- {j['id']}  {j['status']:9}  {j['clips']} clips  {j['name']}")
    return 0


def settings(args) -> int:
    body = {}
    for pair in args.change:
        name, _, value = pair.partition("=")
        if name not in ("ask_first", "check_clips") or value not in ("yes", "no"):
            raise Problem("Use ask_first=yes, ask_first=no, check_clips=yes or check_clips=no.")
        body[name] = value == "yes"
    cfg = request(server() + "/api/settings", "POST", body)
    say(f"ask_first: {'yes' if cfg['ask_first'] else 'no'}, check_clips: {'yes' if cfg['check_clips'] else 'no'}")
    return 0


def call(args) -> int:
    body = read_json("-") if args.json == "-" else json.loads(args.json) if args.json else None
    path = "/api/" + args.path.replace("\\", "/").rpartition("api/")[2]          # Git Bash turns "/api/x" into "C:/Program Files/Git/api/x"
    say(json.dumps(request(server() + urllib.parse.quote(path, safe="/?&=%.:"), args.method.upper(), body, timeout=600), indent=1, ensure_ascii=False))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def cmd(name, fn, *arguments):
        c = sub.add_parser(name)
        c.set_defaults(fn=fn)
        for flags, options in arguments:
            c.add_argument(*flags.split(), **options)
    yes = {"action": "store_true"}
    cmd("setup", setup, ("--yes", yes))
    cmd("start", start, ("--open", yes))
    cmd("wait", wait)
    cmd("answer", answer, ("id", {}), ("file", {"nargs": "?"}))
    cmd("add", add, ("video", {}), ("--design", {"default": "creator"}), ("--length", {"default": "standard"}), ("--speech", {"default": "small"}),
        ("--language", {"default": "auto", "choices": ["auto", "en"]}), ("--type", {"default": "other"}), ("--note", {"default": ""}),
        ("--no-captions", yes), ("--no-title", yes), ("--trailing", yes), ("--test", yes))
    cmd("approve", approve, ("project", {}), ("--keep", {"help": "c1,c3"}), ("--changes", {"help": "a file with JSON, or - for standard input"}))
    cmd("others", others, ("project", {}), ("--keep", {"help": "c1,c3"}), ("--wish", {"default": ""}))
    cmd("resume", resume, ("project", {}))
    cmd("status", status)
    cmd("settings", settings, ("change", {"nargs": "+"}))
    cmd("call", call, ("method", {}), ("path", {}), ("json", {"nargs": "?"}))
    cmd("open", lambda a: (webbrowser.open(server()), 0)[1])
    cmd("stop", lambda a: (request(server() + "/api/stop", "POST"), say("Stopped. The clips stay where they are."), 0)[2])
    args = p.parse_args()
    try:
        return args.fn(args)
    except Problem as exc:
        say(str(exc))
        return 1
    except (OSError, ValueError, http.client.HTTPException, subprocess.CalledProcessError) as exc:
        say(f"That did not work: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
