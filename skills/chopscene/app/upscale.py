"""Optional AI upscaling of one clip with Upscayl's command-line program (upscayl-ncnn, GPU through Vulkan).

Nothing here is installed with ChopScene. The user clicks Download in Settings (the sizes are shown first), the
program and its model files land in bin/upscayl/, and a short speed test on THIS computer decides whether the
feature is usable and how long a clip will take. Upscayl is AGPL-3.0 software: it is downloaded from its own
GitHub project and run as a separate program, it is never bundled with ChopScene.

How a clip is upscaled: only the part of the picture the design really uses is enlarged (the slice that follows
the speaker, or the whole picture for designs that show it uncropped). It is cut out of the source in short
chunks, enlarged by the AI frame by frame, packed into a high-quality intermediate video, and that video then
goes through the normal render in place of the original picture.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from . import cancel, config, render
from .ffutil import NO_WINDOW, probe, run_ffmpeg
from .resources import GB, governor

DIR = config.HOME / "bin" / "upscayl"
MODELS_DIR = DIR / "models"
RELEASE = "20251207-174704"
_OS = {"Windows": "windows", "Linux": "linux", "Darwin": "macos"}.get(platform.system(), "windows")
BIN_URL = f"https://github.com/upscayl/upscayl-ncnn/releases/download/{RELEASE}/upscayl-bin-{RELEASE}-{_OS}.zip"
BIN_MB = {"windows": 2.4, "linux": 4.0, "macos": 9.3}[_OS]
# a fixed version of the model files, so they cannot change under us
MODEL_COMMIT = "a00d55fee90e0f9435d5eaa86e76700df8199af8"
MODEL_URL = f"https://raw.githubusercontent.com/upscayl/upscayl/{MODEL_COMMIT}/resources/models/"
# SHA-256 of every file that is downloaded. The programs' values are the ones GitHub publishes for that release; the model
# files were compared with the project's own record of that version. A file that differs is thrown away.
SHA256 = {
    "windows": "1f0f65c5d2ade866555e2ac467d35952c35a47080a4060fe56a1ab028f67258a",
    "linux": "a9fab3c770b62f2b7a35d8d6d61eb4e8b3aef79128b665c919d080b85a2292f2",
    "macos": "277419791281a56eae0c739c70120b974d7267cf7c2de8e86dc09798d4b314db",
    "upscayl-lite-4x.bin": "85ee266b632a765a725425ba6a5620c088c8aa2939a03063b2d83b3462724cc1",
    "upscayl-lite-4x.param": "22174924330297357434ad21ed0af7f4b820008d2a502b492754d130d4142714",
}
EXE = DIR / ("upscayl-bin.exe" if _OS == "windows" else "upscayl-bin")

# the AI always enlarges 4x inside; the finished size is then chosen with -s
# Only the small model is offered. The 33 MB "standard" model was tried too (SSIM 0.853 vs 0.924 on a 360p test, and
# 27 s per frame instead of 1.7 s on an Intel Iris Xe) and looked over-smoothed, so it is not worth the wait.
MODELS = {
    "fast": {"file": "upscayl-lite-4x", "label": "Upscayl Lite", "mb": 2.4,
             "note": "Small and quick; works on most graphics chips."},
}
CHUNK_SECONDS = 4.0              # the clip is upscaled this much at a time (keeps temporary disk use small and cancelling quick)
MAX_FPS = 30.0
MIN_FACTOR = 1.25                # below this much stretching the AI has nothing to add
SLOW_LIMIT = 40.0                # warn when a clip would take more than this many times its own length
MIN_FREE_GB = 4.0                # memory that must be free before AI upscaling is offered or started
SAMPLE_FRAMES = 4

_lock = threading.Lock()
_bench_file = DIR / "benchmark.json"


class UpscaleError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# installation
# --------------------------------------------------------------------------- #
def installed_models() -> list[str]:
    return [k for k, m in MODELS.items()
            if (MODELS_DIR / f"{m['file']}.bin").exists() and (MODELS_DIR / f"{m['file']}.param").exists()]


def program_installed() -> bool:
    return EXE.exists()


def download_plan(models: list[str] | None = None) -> dict:
    """What a download would fetch, with sizes, so the user can decide first."""
    want = models or ["fast"]
    items = []
    if not program_installed():
        items.append({"name": f"Upscayl program ({RELEASE})", "mb": BIN_MB})
    for k in want:
        if k in MODELS and k not in installed_models():
            items.append({"name": f"{MODELS[k]['label']} model ({MODELS[k]['file']})", "mb": MODELS[k]["mb"]})
    return {"items": items, "mb": round(sum(i["mb"] for i in items), 1)}


def min_free_bytes() -> float:
    """How much memory must be free. The environment variable CHOPSCENE_AI_MIN_FREE_GB changes the 4 GB rule."""
    try:
        return max(0.0, float(os.environ.get("CHOPSCENE_AI_MIN_FREE_GB") or MIN_FREE_GB)) * GB
    except ValueError:
        return MIN_FREE_GB * GB


def memory() -> dict:
    """Is there enough free memory for AI upscaling at this moment?"""
    free, need = governor.free_ram(), min_free_bytes()
    return {"memory_ok": free >= need, "ram_free_gb": math.floor(free / GB * 10) / 10, "ram_need_gb": round(need / GB, 1)}


def _verify(path: Path, name: str) -> None:
    """Make sure a downloaded file is exactly the one that was reviewed for ChopScene."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256.get(name):
        path.unlink(missing_ok=True)
        raise UpscaleError("The downloaded file is not the expected one (it may be damaged or changed), so it was not installed.")


def _fetch(url: str, dest: Path, on_bytes: Callable[[int], None] | None = None) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "ChopScene"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            if on_bytes:
                on_bytes(len(chunk))
    tmp.replace(dest)


def install(models: list[str] | None = None, on_progress: Callable[[float, str], None] | None = None) -> None:
    """Download the program and the chosen models. Safe to repeat: whatever is already there is kept."""
    plan = download_plan(models)
    total = sum(i["mb"] for i in plan["items"]) * 1e6 or 1.0
    done = [0]

    def tick(n: int, note: str) -> None:
        done[0] += n
        if on_progress:
            on_progress(min(1.0, done[0] / total), note)

    DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        if not program_installed():
            z = Path(td) / "upscayl.zip"
            _fetch(BIN_URL, z, lambda n: tick(n, "Downloading the program"))
            _verify(z, _OS)
            with zipfile.ZipFile(z) as zf:
                names = zf.namelist()
                if not any(n.rsplit("/", 1)[-1].startswith("upscayl-bin") for n in names):
                    raise UpscaleError("The download did not contain the upscaling program.")
                # the zip holds the program (and its DLLs) possibly inside one folder; flatten it, skip bundled models
                for n in names:
                    if n.endswith("/") or "models/" in n.replace("\\", "/"):
                        continue
                    target = DIR / n.replace("\\", "/").rsplit("/", 1)[-1]
                    with zf.open(n) as src, open(target, "wb") as out:
                        shutil.copyfileobj(src, out)
            if _OS != "windows":
                EXE.chmod(0o755)
        for k in (models or ["fast"]):
            if k not in MODELS or k in installed_models():
                continue
            for ext in ("param", "bin"):
                name = f"{MODELS[k]['file']}.{ext}"
                part = Path(td) / name
                _fetch(MODEL_URL + name, part, lambda n, k=k: tick(n, f"Downloading the {MODELS[k]['label'].lower()} model"))
                _verify(part, name)
                shutil.move(str(part), MODELS_DIR / name)
    if on_progress:
        on_progress(1.0, "Done")


def uninstall() -> None:
    shutil.rmtree(DIR, ignore_errors=True)
    if EXE.exists():
        raise UpscaleError("Some files are still in use. Try again in a moment.")


# --------------------------------------------------------------------------- #
# running the program
# --------------------------------------------------------------------------- #
def _run(args: list[str], *, timeout: float | None = None) -> subprocess.CompletedProcess:
    """Run the upscaler, stopping it promptly if the clip or project is cancelled."""
    proc = subprocess.Popen([str(EXE), *args], cwd=str(DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    ev = cancel.current_event()
    end = time.time() + timeout if timeout else None
    killed = False
    out_chunks: list[str] = []
    reader = threading.Thread(target=lambda: out_chunks.append(proc.stdout.read() if proc.stdout else ""), daemon=True)
    reader.start()
    while proc.poll() is None:
        if (ev is not None and ev.is_set()) or (end and time.time() > end):
            killed = True
            proc.kill()
            break
        time.sleep(0.2)
    proc.wait()
    reader.join(2)
    if ev is not None and ev.is_set():
        raise cancel.Cancelled()
    out = "".join(out_chunks)
    if killed:
        raise UpscaleError("The upscaler did not finish in time.")
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, "")


def _enlarge_dir(src: Path, dst: Path, model: str, scale: int) -> None:
    """Enlarge every picture in src into dst (4x inside the network, then resized to `scale`)."""
    dst.mkdir(parents=True, exist_ok=True)
    args = ["-i", str(src), "-o", str(dst), "-m", str(MODELS_DIR), "-n", MODELS[model]["file"],
            "-s", str(scale), "-f", "png", "-j", "1:2:2"]
    res = _run(args)
    n_in, n_out = len(list(src.glob("*.png"))), len(list(dst.glob("*.png")))
    if res.returncode != 0 or n_out < n_in:
        tail = (res.stdout or "").strip().splitlines()[-4:]
        raise UpscaleError("The upscaler stopped early: " + (" ".join(tail)[:300] or f"exit code {res.returncode}"))


# --------------------------------------------------------------------------- #
# the speed test
# --------------------------------------------------------------------------- #
def benchmark_data() -> dict:
    try:
        return json.loads(_bench_file.read_text(encoding="utf-8"))
    except Exception:
        return {}


def run_benchmark(model: str, video: str | None = None, at: float = 10.0) -> dict:
    """Time the upscaler on a few real frames of a 608x1080 slice and store seconds per megapixel for this model."""
    if not program_installed() or model not in installed_models():
        raise UpscaleError("Download the upscaler first.")
    w, h = 608, 1080
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        a, b = tdp / "one", tdp / "few"
        a.mkdir()
        b.mkdir()
        if video:
            vf = f"crop='min(iw,{w})':'min(ih,{h})',scale={w}:{h}"
            run_ffmpeg(["-ss", f"{max(0.0, at):.2f}", "-i", video, "-frames:v", str(SAMPLE_FRAMES + 1), "-vf", vf, str(tdp / "f%03d.png")])
        else:   # no video yet: a synthetic but detailed picture
            run_ffmpeg(["-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=10", "-frames:v", str(SAMPLE_FRAMES + 1), str(tdp / "f%03d.png")])
        frames = sorted(tdp.glob("f*.png"))
        if len(frames) < SAMPLE_FRAMES + 1:
            raise UpscaleError("Could not take sample pictures for the speed test.")
        shutil.copy(frames[0], a / frames[0].name)
        for f in frames[1:SAMPLE_FRAMES + 1]:
            shutil.copy(f, b / f.name)
        t0 = time.time()
        _enlarge_dir(a, tdp / "o1", model, 2)
        t_one = time.time() - t0                    # includes loading the network onto the graphics chip
        t0 = time.time()
        _enlarge_dir(b, tdp / "o4", model, 2)
        t_few = time.time() - t0
    per_frame = max(0.02, (t_few - t_one) / (SAMPLE_FRAMES - 1)) if t_few > t_one else max(0.02, t_few / SAMPLE_FRAMES)
    mpx = w * h / 1e6
    data = benchmark_data()
    data[model] = {"sec_per_mpx": round(per_frame / mpx, 4), "startup": round(max(0.0, t_one - per_frame), 2),
                   "sec_per_frame_at_608x1080": round(per_frame, 3), "at": int(time.time())}
    _bench_file.parent.mkdir(parents=True, exist_ok=True)
    _bench_file.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data[model]


# --------------------------------------------------------------------------- #
# planning: is it useful for this clip, and how long will it take?
# --------------------------------------------------------------------------- #
def region(info: dict, fmt: str, cropping: set[str]) -> dict:
    """Which part of the source picture the design will use, and how much it is stretched.
    `kind` is "window" (the slice that follows the speaker) or "full" (the whole picture)."""
    iw, ih = info["width"], info["height"]
    target_w, target_h = render.SHAPES.get(fmt, (1080, 1920))
    if fmt in cropping and fmt != "signature" and iw * target_h > ih * target_w:
        cw = min(iw, int(round(ih * target_w / target_h / 2)) * 2)
        return {"kind": "window", "w": cw, "h": ih, "factor": target_h / ih}
    if fmt == "signature":
        side = min(iw, ih)
        return {"kind": "window" if iw > ih else "full", "w": side, "h": side, "factor": 940 / side}
    if fmt in cropping:                             # narrower than the design: whole picture, cut top and bottom
        return {"kind": "full", "w": iw, "h": ih, "factor": max(target_w / iw, target_h / ih)}
    fit_w = {"blurframe": target_w, "cinema": target_w, "aurora": 1000}.get(fmt, target_w)
    return {"kind": "full", "w": iw, "h": ih, "factor": fit_w / iw}


def plan(info: dict, fmt: str, duration: float, cropping: set[str], model: str | None = None) -> dict:
    """Is AI upscaling worthwhile for this clip in this design, and what would it cost on this computer?"""
    reg = region(info, fmt, cropping)
    models = installed_models()
    bench = benchmark_data()
    model = model if model in models else (models[0] if models else None)
    out = {"region": reg, "factor": round(reg["factor"], 2), "useful": reg["factor"] >= MIN_FACTOR,
           "scale": 2 if reg["factor"] <= 2.0 else 3 if reg["factor"] <= 3.0 else 4,
           "installed": bool(models) and program_installed(), "model": model, "seconds": None, "tested": False}
    if not out["useful"]:
        out["reason"] = "This design shrinks the video, so there is nothing for the AI to add."
    b = bench.get(model) if model else None
    if b:
        fps = min(float(info.get("fps") or 30.0), MAX_FPS)
        frames = max(1, int(math.ceil(duration * fps)))
        mpx = reg["w"] * reg["h"] / 1e6
        chunks = max(1, int(math.ceil(duration / CHUNK_SECONDS)))
        out["seconds"] = round(frames * mpx * b["sec_per_mpx"] + chunks * 4.0 + b["startup"] + frames * 0.03)
        out["tested"] = True
        out["too_slow"] = out["seconds"] > SLOW_LIMIT * max(1.0, duration)
    return out


def cache_name(cid: str) -> str:
    return f"{cid}_up.mkv"


# --------------------------------------------------------------------------- #
# the work itself
# --------------------------------------------------------------------------- #
def upscale_region(*, src: str, info: dict, start: float, end: float, reg: dict, scale: int, model: str,
                   keys: list[dict] | None, out_path: Path, workdir: Path,
                   on_progress: Callable[[float], None] | None = None, window_expr=None) -> dict:
    """Make `out_path`: the used part of the source between start and end, enlarged by the AI (video only).
    Returns {"width","height","fps"} of the new video. `window_expr(start, duration)` gives the ffmpeg x expression
    for a moving slice (supplied by render.py so the maths lives in one place)."""
    if model not in installed_models() or not program_installed():
        raise UpscaleError("The AI upscaler is not installed.")
    fps = min(float(info.get("fps") or 30.0), MAX_FPS)
    dur = end - start
    # count in whole frames, not seconds: 4 s is not a whole number of frames at 29.97 or 23.976 fps, and rounding every
    # chunk up made the picture slowly fall behind the sound
    per_chunk = max(1, int(round(CHUNK_SECONDS * fps)))
    total = max(1, int(round(dur * fps)))
    n_chunks = math.ceil(total / per_chunk)
    cw, ch = int(reg["w"]), int(reg["h"])
    iw, ih = info["width"], info["height"]
    workdir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="up_", dir=str(workdir)))
    try:
        segs: list[Path] = []
        out_w = out_h = 0
        for k in range(n_chunks):
            cancel.check()
            frames = min(per_chunk, total - k * per_chunk)
            c0 = start + k * per_chunk / fps
            cdur = frames / fps
            fin, fout = work / "in", work / "out"
            shutil.rmtree(fin, ignore_errors=True)
            shutil.rmtree(fout, ignore_errors=True)
            fin.mkdir()
            if reg["kind"] == "window":
                x = window_expr(c0, cdur) if window_expr else None
                xs = f"x='{x}'" if x else f"x={(iw - cw) // 2}"
                vf = f"crop={cw}:{ch}:{xs}:y=0,fps={fps:.6f}"
            else:
                vf = f"fps={fps:.6f}"
            run_ffmpeg(["-ss", f"{c0:.4f}", "-t", f"{cdur + 3 / fps:.4f}", "-i", src, "-an", "-vf", vf, "-frames:v", str(frames),
                        "-compression_level", "1", str(fin / "%05d.png")])
            cancel.check()
            got = len(list(fin.glob("*.png")))
            if not got:
                if segs:
                    break                      # the picture ends a little before the sound
                raise UpscaleError("No pictures could be read from this part of the video.")
            _enlarge_dir(fin, fout, model, scale)
            for i in range(got + 1, frames + 1):       # a gap in the source: hold the last picture so the sound stays in step
                shutil.copy(fout / f"{got:05d}.png", fout / f"{i:05d}.png")
            seg = work / f"seg{k:03d}.mkv"
            run_ffmpeg(["-framerate", f"{fps:.6f}", "-i", str(fout / "%05d.png"), "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "14", "-pix_fmt", "yuv420p", str(seg)])
            segs.append(seg)
            if not out_w:
                p = probe(seg)
                out_w, out_h = p["width"], p["height"]
            if on_progress:
                on_progress((k + 1) / n_chunks)
        listing = work / "list.txt"
        listing.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
        tmp = out_path.with_suffix(".part.mkv")
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(tmp)])
        tmp.replace(out_path)
        return {"width": out_w, "height": out_h, "fps": fps}
    finally:
        shutil.rmtree(work, ignore_errors=True)
