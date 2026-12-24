"""Follow the speaker.

For the designs that crop a landscape video down to a portrait window, this works out where the window should be
at every moment of a clip and returns it as a few crop keyframes:

    {"t": seconds in the source video, "x": where the window is centred (0 = left edge, 1 = right edge),
     "g": seconds the window takes to glide there (0 = jump at once)}

How it works, all by code:
  1. Camera cuts are found with ffmpeg's scene detector, to the exact frame, so the crop jumps with the picture.
  2. The clip is sampled at 8 frames a second and a face detector finds every face.
  3. Faces are followed from frame to frame. How much each mouth moves tells who is talking.
  4. A speaker is chosen for every moment (looking a little ahead and behind, and not flickering between people).
  5. The window stays still while the speaker stays in a comfortable zone, glides when they move or someone else
     starts talking, and jumps at camera cuts.

Two interchangeable face engines are built in, compared on real footage:
  * "mediapipe" Google face landmarks. The mouth is read from how far the lips open. Faces it misses (dark, turned)
                are filled in by YuNet, so nobody drops out of the picture. The most accurate on the test footage.
  * "yunet"     tiny OpenCV face detector on its own. The mouth is read from how much the pixels around it change,
                which is less reliable (beards, glasses and head movement count as "talking").
"""
from __future__ import annotations

import bisect
import math
import re
import subprocess
import sys
import tempfile
import time
import types
from dataclasses import dataclass
from typing import Callable

import numpy as np

from . import cancel, config
from .ffutil import NO_WINDOW

MODELS = config.ROOT / "models"
YUNET_MODEL = MODELS / "face_detection_yunet_2023mar.onnx"
LANDMARKER_MODEL = MODELS / "face_landmarker.task"

FPS = 8.0                  # how often a clip is sampled
FRAME_W = 768              # width the frames are looked at (faces are found on this small copy)
SCENE_THRESHOLD = 0.12     # ffmpeg scene score above which two frames are a camera cut (low: dark rooms score low)
ENGINES = {"yunet": "YuNet", "mediapipe": "MediaPipe"}
WINDOW = 5                 # samples either side used to decide who is talking (~0.6 s at 8 fps)
GHOST = 4                  # samples (~0.5 s) a lost face is held in place before it is forgotten
MIN_RUN = 9                # a new speaker must hold for this many samples (~1.1 s) before the window moves to them
DEAD_ZONE = 0.17           # fraction of the window width the speaker may drift before the window follows
SETTLE = 0.35              # seconds the speaker must stay outside the zone before the window follows


# --------------------------------------------------------------------------- #
# availability
# --------------------------------------------------------------------------- #
def _mediapipe():
    """Import MediaPipe. It imports matplotlib for drawing helpers we never use, so stand in for it when absent."""
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        for name in ("matplotlib", "matplotlib.pyplot"):
            sys.modules.setdefault(name, types.ModuleType(name))
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision
    return mp, mpp, vision


_avail: dict[str, str | None] = {}


def available(engine: str) -> str | None:
    """None when the engine can run, otherwise a short reason why not."""
    if engine in _avail:
        return _avail[engine]
    why: str | None = None
    try:
        if engine == "yunet":
            import cv2
            if not hasattr(cv2, "FaceDetectorYN"):
                why = "This OpenCV build has no face detector."
            elif not YUNET_MODEL.exists():
                why = "The YuNet model file is missing (models/face_detection_yunet_2023mar.onnx)."
        elif engine == "mediapipe":
            _mediapipe()
            if not LANDMARKER_MODEL.exists():
                why = "The MediaPipe model file is missing (models/face_landmarker.task)."
        else:
            why = "Unknown engine."
    except Exception as exc:  # not installed or broken
        why = f"{engine} is not installed ({exc.__class__.__name__})."
    _avail[engine] = why
    return why


def choose_engine(preference: str | None) -> str:
    """The engine to use for a preference of auto / yunet / mediapipe."""
    order = [preference] if preference in ENGINES else []
    order += [e for e in ("mediapipe", "yunet") if e not in order]      # MediaPipe reads mouths best; YuNet is the light fallback
    for e in order:
        if available(e) is None:
            return e
    raise RuntimeError(available("yunet") or "No face detector is available.")


def any_available() -> bool:
    return any(available(e) is None for e in ENGINES)


# --------------------------------------------------------------------------- #
# face engines
# --------------------------------------------------------------------------- #
@dataclass
class Face:
    x: float
    y: float
    w: float
    h: float                              # face box in pixels of the analysis frame
    mouth: tuple[float, float]            # mouth centre
    mouth_w: float                        # distance between the mouth corners
    jaw: float | None = None              # MediaPipe only: gap between the lips, as a share of the face height


class YuNet:
    name = "yunet"

    def __init__(self, size: tuple[int, int], threads: int | None = None):
        import cv2
        if threads:
            cv2.setNumThreads(int(threads))
        self.cv2 = cv2
        self.det = cv2.FaceDetectorYN.create(str(YUNET_MODEL), "", size, 0.6, 0.3, 20)

    def detect(self, frame: np.ndarray) -> list[Face]:
        _, res = self.det.detect(frame)
        out: list[Face] = []
        for r in (res if res is not None else []):
            rm, lm = (r[10], r[11]), (r[12], r[13])           # the two mouth corners
            out.append(Face(float(r[0]), float(r[1]), float(r[2]), float(r[3]),
                            ((rm[0] + lm[0]) / 2, (rm[1] + lm[1]) / 2), math.hypot(lm[0] - rm[0], lm[1] - rm[1])))
        return out

    def close(self) -> None:
        pass


class MediaPipe:
    """MediaPipe face landmarks read the mouth (how far the lips open). It sometimes misses a dark or turned face,
    so when it finds fewer faces than a moment ago, YuNet is asked too and any face only YuNet found is added
    (placed on screen, but with no mouth reading)."""
    name = "mediapipe"

    def __init__(self, size: tuple[int, int], threads: int | None = None):
        mp, mpp, vision = _mediapipe()
        self.mp = mp
        opts = vision.FaceLandmarkerOptions(
            base_options=mpp.BaseOptions(model_asset_path=str(LANDMARKER_MODEL)),
            running_mode=vision.RunningMode.IMAGE, num_faces=6, output_face_blendshapes=False,
            min_face_detection_confidence=0.3, min_face_presence_confidence=0.3)
        self.lm = vision.FaceLandmarker.create_from_options(opts)
        self.fill = YuNet(size, threads) if available("yunet") is None else None
        self.recent = 0                                           # faces seen in the last sample
        self.filled = 0                                           # how many faces YuNet had to add

    def detect(self, frame: np.ndarray) -> list[Face]:
        h, w = frame.shape[:2]
        img = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=np.ascontiguousarray(frame[:, :, ::-1]))
        res = self.lm.detect(img)
        out: list[Face] = []
        for lms in res.face_landmarks:
            pts = np.array([(p.x * w, p.y * h) for p in lms], dtype=np.float32)
            x0, y0 = pts.min(axis=0)
            x1, y1 = pts.max(axis=0)
            lip = (pts[13] + pts[14]) / 2                      # inner lips, upper and lower
            gap = float(np.linalg.norm(pts[13] - pts[14]) / max(1.0, float(y1 - y0)))
            out.append(Face(float(x0), float(y0), float(x1 - x0), float(y1 - y0), (float(lip[0]), float(lip[1])),
                            float(np.linalg.norm(pts[61] - pts[291])), gap))
        if self.fill is not None and len(out) < max(1, self.recent):
            for y in self.fill.detect(frame):
                cx, cy = y.x + y.w / 2, y.y + y.h / 2
                if not any(math.hypot(cx - (m.x + m.w / 2), cy - (m.y + m.h / 2)) < 0.6 * max(m.w, y.w) for m in out):
                    out.append(y)
                    self.filled += 1
        self.recent = len(out)
        return out

    def close(self) -> None:
        try:
            self.lm.close()
        except Exception:
            pass


def _make(engine: str, size: tuple[int, int], threads: int | None):
    return (YuNet if engine == "yunet" else MediaPipe)(size, threads)


# --------------------------------------------------------------------------- #
# following faces from frame to frame and measuring mouth movement
# --------------------------------------------------------------------------- #
@dataclass
class _Track:
    id: int
    cx: float
    cy: float
    w: float
    h: float
    mouth: tuple[float, float]
    mouth_w: float
    last: int
    roi: np.ndarray | None = None
    jaw: float | None = None


class Follower:
    """Keeps the same id on a face from one sample to the next and says how much its mouth moved."""

    def __init__(self, engine: str):
        import cv2
        self.cv2 = cv2
        self.engine = engine
        self.tracks: list[_Track] = []
        self.next_id = 1

    def reset(self) -> None:
        self.tracks = []                    # a camera cut: nobody carries over

    def _roi(self, gray: np.ndarray, mx: float, my: float, mw: float) -> np.ndarray | None:
        x0, x1 = int(round(mx - 0.8 * mw)), int(round(mx + 0.8 * mw))
        y0, y1 = int(round(my - 0.45 * mw)), int(round(my + 0.8 * mw))
        h, w = gray.shape
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        if x1 - x0 < 6 or y1 - y0 < 4:
            return None
        roi = self.cv2.resize(gray[y0:y1, x0:x1], (24, 16), interpolation=self.cv2.INTER_AREA).astype(np.float32)
        return (roi - roi.mean()) / (roi.std() + 4.0)

    def update(self, faces: list[Face], gray: np.ndarray | None, idx: int) -> list[dict]:
        pairs = []
        for fi, f in enumerate(faces):
            for tr in self.tracks:
                d = math.hypot(f.x + f.w / 2 - tr.cx, f.y + f.h / 2 - tr.cy) / max(f.w, tr.w, 1.0)
                if d < 0.7:
                    pairs.append((d, fi, tr))
        pairs.sort(key=lambda p: p[0])
        used_f: set[int] = set()
        used_t: set[int] = set()
        match: dict[int, _Track] = {}
        for _, fi, tr in pairs:
            if fi in used_f or tr.id in used_t:
                continue
            used_f.add(fi)
            used_t.add(tr.id)
            match[fi] = tr
        out = []
        for fi, f in enumerate(faces):
            tr = match.get(fi)
            fresh = tr is None or idx - tr.last > 2           # new face, or one that was lost for a moment
            if tr is None:
                tr = _Track(self.next_id, 0, 0, 0, 0, f.mouth, f.mouth_w, idx)
                self.next_id += 1
                self.tracks.append(tr)
            else:
                a = 0.6                                        # smooth the mouth position so landmarks do not jitter
                f_mouth = (a * f.mouth[0] + (1 - a) * tr.mouth[0], a * f.mouth[1] + (1 - a) * tr.mouth[1])
                f.mouth, f.mouth_w = f_mouth, a * f.mouth_w + (1 - a) * tr.mouth_w
            act = 0.0
            if f.w >= 24:                                      # tinier faces cannot be read reliably
                if f.jaw is not None:
                    if tr.jaw is not None and not fresh:
                        act = abs(f.jaw - tr.jaw)
                    tr.jaw = f.jaw
                elif gray is not None:
                    roi = self._roi(gray, f.mouth[0], f.mouth[1], f.mouth_w)
                    if roi is not None and tr.roi is not None and not fresh:
                        act = float(np.mean(np.abs(roi - tr.roi)))
                    tr.roi = roi
            tr.cx, tr.cy, tr.w, tr.h, tr.mouth, tr.mouth_w, tr.last = f.x + f.w / 2, f.y + f.h / 2, f.w, f.h, f.mouth, f.mouth_w, idx
            out.append({"id": tr.id, "box": (f.x, f.y, f.w, f.h), "act": act})
        seen = {o["id"] for o in out}
        for tr in self.tracks:                                   # a face lost for a moment: hold it where it was
            if tr.id not in seen and 0 < idx - tr.last <= GHOST:
                out.append({"id": tr.id, "box": (tr.cx - tr.w / 2, tr.cy - tr.h / 2, tr.w, tr.h), "act": 0.0, "ghost": True})
        self.tracks = [t for t in self.tracks if idx - t.last <= 8]
        return out


# --------------------------------------------------------------------------- #
# ffmpeg: camera cuts and sampled frames
# --------------------------------------------------------------------------- #
def _run_logged(cmd: list[str]) -> str:
    """Run ffmpeg, give back what it printed, and stop quickly when the user cancels."""
    ev = cancel.current_event()
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as err:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err, creationflags=NO_WINDOW)
        while True:
            try:
                proc.wait(0.25)
                break
            except subprocess.TimeoutExpired:
                if ev is not None and ev.is_set():
                    proc.kill()
                    proc.wait()
                    raise cancel.Cancelled()
        err.seek(0)
        return err.read()


def detect_cuts(src: str, start: float, end: float, threads: int | None = None) -> list[float]:
    """Times (in the source video) where the camera cuts to a different shot."""
    cmd = [config.find_binary("ffmpeg"), "-hide_banner", "-nostats", "-loglevel", "info",
           "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", *(["-threads", str(threads)] if threads else []),
           "-i", str(src), "-an", "-vf", f"scale=192:-2,select=gt(scene\\,{SCENE_THRESHOLD}),showinfo", "-f", "null", "-"]
    text = _run_logged(cmd)
    cuts = [start + float(m.group(1)) for m in re.finditer(r"pts_time:\s*([0-9.]+)", text)]
    return [c for c in cuts if c - start > 0.15]


def _frames(src: str, start: float, end: float, fw: int, fh: int, threads: int | None):
    """Yield BGR frames sampled FPS times a second, as (index, frame)."""
    cmd = [config.find_binary("ffmpeg"), "-hide_banner", "-loglevel", "error",
           "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", *(["-threads", str(threads)] if threads else []),
           "-i", str(src), "-an", "-vf", f"fps={FPS},scale={fw}:{fh}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    size = fw * fh * 3
    try:
        i = 0
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield i, np.frombuffer(buf, np.uint8).reshape(fh, fw, 3)
            i += 1
    finally:
        proc.kill()
        proc.wait()


# --------------------------------------------------------------------------- #
# deciding who to follow, and where the window goes
# --------------------------------------------------------------------------- #
def _pick_speakers(shot: list[dict]) -> None:
    """Fill in `pick` (the id of the face to follow, or None) on every sample of one camera shot."""
    n = len(shot)
    ids = sorted({f["id"] for s in shot for f in s["faces"]})
    series = {i: np.zeros(n) for i in ids}
    for k, s in enumerate(shot):
        for f in s["faces"]:
            series[f["id"]][k] = f["act"]
    kernel = np.ones(2 * WINDOW + 1)
    score = {i: np.convolve(a, kernel, mode="same") for i, a in series.items()}
    prev: int | None = None
    picks: list[int | None] = []
    for k, s in enumerate(shot):
        here = {f["id"]: f for f in s["faces"]}
        if not here:
            picks.append(None)
            continue
        if len(here) == 1:
            prev = next(iter(here))
            picks.append(prev)
            continue
        ranked = sorted(here, key=lambda i: score[i][k], reverse=True)
        best, second = ranked[0], ranked[1]
        if score[best][k] > 1.15 * score[second][k] + 1e-6:
            prev = best                                         # someone is clearly talking
        elif prev not in here:                                   # nobody clearly is: keep the last speaker, else the biggest face
            prev = max(here, key=lambda i: here[i]["box"][2] * here[i]["box"][3])
        picks.append(prev)
    # a speaker must hold for a moment before the window moves to them: absorb very short runs
    runs: list[list] = []
    for k, p in enumerate(picks):
        if runs and runs[-1][0] == p:
            runs[-1][2] = k
        else:
            runs.append([p, k, k])
    for r_i in range(1, len(runs)):
        p, a, b = runs[r_i]
        if p is not None and b - a + 1 < MIN_RUN and runs[r_i - 1][0] is not None:
            runs[r_i][0] = runs[r_i - 1][0]
    for p, a, b in runs:
        for k in range(a, b + 1):
            if p is not None and any(f["id"] == p for f in shot[k]["faces"]):
                shot[k]["pick"] = p
            else:
                ids_here = [f for f in shot[k]["faces"]]
                shot[k]["pick"] = max(ids_here, key=lambda f: f["box"][2] * f["box"][3])["id"] if ids_here else None


def _median(vals: list[float]) -> float:
    return float(np.median(vals)) if vals else 0.5


def _shot_keys(shot: list[dict], shot_start: float, shot_end: float, prev_x: float, cw_frac: float,
               fw: int) -> list[dict]:
    """Crop keyframes for one camera shot: jump to the speaker at the cut, then follow them calmly."""
    targets: list[tuple[float, float | None, int | None]] = []
    for s in shot:
        x = None
        for f in s["faces"]:
            if f["id"] == s.get("pick"):
                x = (f["box"][0] + f["box"][2] / 2) / fw
        targets.append((s["t"], x, s.get("pick")))
    xs = [x for _, x, _ in targets]
    smooth: list[float | None] = []
    for k, x in enumerate(xs):                                   # median of three, so one bad frame does not matter
        window = [v for v in xs[max(0, k - 1): k + 2] if v is not None]
        smooth.append(float(np.median(window)) if x is not None and window else x)
    first = [x for (t, _, _), x in zip(targets, smooth) if x is not None and t - shot_start >= 0.06][:4]
    cur = _median(first) if first else (0.5 if not any(x is not None for x in smooth) else prev_x)
    keys = [{"t": round(shot_start, 3), "x": round(cur, 4), "g": 0.0}]
    dz = DEAD_ZONE * cw_frac
    outside_since: float | None = None
    following = next((p for (t, x, p), sm in zip(targets, smooth) if p is not None and sm is not None
                      and t - shot_start >= 0.06), None)        # whose face the window is on now
    for k, (t, _, pick) in enumerate(targets):
        x = smooth[k]
        if x is None or t - shot_start < 0.06 or t > shot_end - 0.25:     # no moves right before a cut: the jump is coming
            continue
        switched = False
        if following is None:
            following = pick
        if pick is not None and following is not None and pick != following:
            # someone else is chosen: only follow them once they have held it for a moment, so a short "mm-hm"
            # or a detector blip does not make the window twitch
            if sum(1 for _, _, p in targets[k:k + MIN_RUN] if p == pick) < MIN_RUN - 1:
                continue
            following, switched = pick, True
        if abs(x - cur) > dz:
            if outside_since is None:
                outside_since = t
            if switched or t - outside_since >= SETTLE:
                ahead = [v for (tt, _, p), v in zip(targets[k:], smooth[k:]) if v is not None and tt - t <= 0.5 and p == pick]
                goal = _median(ahead)
                if abs(goal - cur) > 0.015:
                    keys.append({"t": round(t, 3), "x": round(goal, 4), "g": 0.5 if switched else 0.9})
                    cur = goal
                outside_since = None
        else:
            outside_since = None
    return keys


def analyse(src: str, info: dict, start: float, end: float, engine: str = "yunet",
            on_progress: Callable[[float], None] | None = None, threads: int | None = None,
            keep_samples: bool = True) -> dict:
    """Work out where the portrait window should be for the part of the video from `start` to `end`."""
    t0 = time.time()
    iw, ih = int(info["width"]), int(info["height"])
    cw_frac = (ih * 9 / 16) / iw
    base = {"engine": engine, "keys": [], "cuts": [], "samples": [], "crop_frac": round(min(1.0, cw_frac), 4)}
    if cw_frac >= 0.995 or end - start < 0.5:
        return {**base, "seconds": 0.0, "stats": {"note": "The video is already portrait or too short to move a window."}}
    why = available(engine)
    if why:
        raise RuntimeError(why)

    cuts = detect_cuts(src, start, end, threads)
    if on_progress:
        on_progress(0.05)
    fw = min(FRAME_W, iw)
    fh = max(2, int(round(ih * fw / iw / 2)) * 2)
    det = _make(engine, (fw, fh), threads)
    follower = Follower(engine)
    import cv2
    shots: list[list[dict]] = [[]]
    shot_starts = [start]
    total = max(1, int((end - start) * FPS))
    det_time = 0.0
    n_faces = 0
    n_frames = 0
    frames = _frames(src, start, end, fw, fh, threads)
    try:
        for i, frame in frames:
            cancel.check()
            t = start + i / FPS
            k = bisect.bisect_right(cuts, t - 0.02)                 # which camera shot this sample belongs to
            while len(shots) <= k:
                shots.append([])
                shot_starts.append(cuts[len(shots) - 2])
                follower.reset()
            d0 = time.time()
            faces = det.detect(frame)
            det_time += time.time() - d0
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if engine == "yunet" else None   # mediapipe reads the lips from landmarks
            tracked = follower.update(faces, gray, i)
            shots[k].append({"t": t, "faces": tracked})
            n_faces += 1 if tracked else 0
            n_frames += 1
            if on_progress and i % 8 == 0:
                on_progress(0.05 + 0.95 * min(1.0, (i + 1) / total))
    finally:
        frames.close()                                    # stops ffmpeg at once, also when cancelled
        det.close()

    keys: list[dict] = []
    prev_x = 0.5
    switches = 0
    for n_shot, (sh, s0) in enumerate(zip(shots, shot_starts)):
        if not sh:
            continue
        _pick_speakers(sh)
        s1 = cuts[n_shot] if n_shot < len(cuts) else end
        sk = _shot_keys(sh, s0, s1, prev_x, cw_frac, fw)
        if keys and abs(sk[0]["x"] - keys[-1]["x"]) < 0.012:
            sk = sk[1:]                            # a cut that does not change the framing needs no jump
        keys += sk
        prev_x = keys[-1]["x"]
        picks = [s.get("pick") for s in sh if s.get("pick") is not None]
        switches += sum(1 for a, b in zip(picks, picks[1:]) if a != b)
    samples = []
    if keep_samples:
        for sh, k in zip(shots, range(len(shots))):
            for s in sh:
                samples.append([round(s["t"], 3), k, [
                    [round(f["box"][0] / fw, 4), round(f["box"][1] / fh, 4), round(f["box"][2] / fw, 4),
                     round(f["box"][3] / fh, 4), f["id"], round(f["act"], 3), 1 if f["id"] == s.get("pick") else 0]
                    for f in s["faces"]]])
    seconds = time.time() - t0
    return {**base, "keys": keys, "cuts": [round(c, 3) for c in cuts], "samples": samples,
            "seconds": round(seconds, 2),
            "stats": {"frames": n_frames, "frames_with_face": n_faces, "shots": len(shots), "cuts": len(cuts),
                      "keys": len(keys), "speaker_switches": switches,
                      "detect_ms_per_frame": round(1000 * det_time / max(1, n_frames), 1)}}


# --------------------------------------------------------------------------- #
# the window position at any moment (the same maths the renderer gives to ffmpeg)
# --------------------------------------------------------------------------- #
def clamp_center(x: float, cw_frac: float) -> float:
    """The window cannot leave the picture, so its centre stays this far from the edges."""
    half = min(0.5, cw_frac / 2)
    return min(max(float(x), half), 1.0 - half)


def ease(r: float) -> float:
    r = min(1.0, max(0.0, r))
    return r * r * (3 - 2 * r)


def normalise_keys(keys: list[dict]) -> list[dict]:
    """Sorted, with each glide shortened so it finishes before the next key starts."""
    ks = sorted(({"t": float(k["t"]), "x": float(k["x"]), "g": max(0.0, float(k.get("g", 0.0)))} for k in keys),
                key=lambda k: k["t"])
    for a, b in zip(ks, ks[1:]):
        a_g = a["g"]
        a["g"] = min(a_g, max(0.0, b["t"] - a["t"]))
    return ks


def window_center(keys: list[dict], t: float, cw_frac: float) -> float:
    """Where the window is centred (0..1 of the picture width) at source time `t`."""
    ks = normalise_keys(keys)
    if not ks:
        return 0.5
    pos = [clamp_center(k["x"], cw_frac) for k in ks]
    v = pos[0]
    for i in range(1, len(ks)):
        g = ks[i]["g"]
        r = 1.0 if t >= ks[i]["t"] and g <= 0.04 else ease((t - ks[i]["t"]) / g) if g > 0.04 else 0.0
        v += (pos[i] - pos[i - 1]) * r
    return v
