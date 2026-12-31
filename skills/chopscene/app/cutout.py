"""Cuts the speaker out of the picture, for the designs that put something behind or around them.

The result is a small grey video (white = person) that the normal ffmpeg pass uses as a mask. MODNet (models/modnet.onnx)
looks at ten pictures a second; in between, the mask is carried along with the movement, which is about as good and
much faster. Runs on the processor, nothing leaves the computer.
"""
from __future__ import annotations

import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from . import cancel, config
from .ffutil import NO_WINDOW, FFmpegError, find_binary

MODEL = config.ROOT / "models" / "modnet.onnx"
FPS = 30
STEP = 3                    # every third picture is looked at
CUT = 26.0                  # average change in brightness between two pictures from which on it is a new camera shot
SOMEBODY = (0.03, 0.06)     # a person covers at least this part of the picture (below the first: nobody, above the second: somebody)

_sessions: dict[int, object] = {}
_lock = threading.Lock()


def _session(threads: int):
    with _lock:
        if threads not in _sessions:
            if not MODEL.exists():
                raise RuntimeError("The file models/modnet.onnx is missing. This design needs it to cut out the speaker. Get ChopScene again, or choose another design.")
            import onnxruntime as ort

            o = ort.SessionOptions()
            o.intra_op_num_threads = threads
            o.log_severity_level = 3
            _sessions[threads] = ort.InferenceSession(str(MODEL), o, providers=["CPUExecutionProvider"])
        return _sessions[threads]


def _threads(allowed: int | None) -> int:
    import psutil

    real = psutil.cpu_count(logical=False) or 2          # more than the real cores makes it slower, not faster
    return max(1, min(4, real, allowed or 4))


class _Key:
    def __init__(self, i: int, rgb: np.ndarray, grey: np.ndarray, shot: int, raw: np.ndarray) -> None:
        self.i, self.grey, self.shot, self.raw, self.m = i, grey, shot, raw, raw


class _Tracker:
    """Turns pictures into masks, in order, a few pictures late."""

    def __init__(self, session, w: int, h: int) -> None:
        self.s, self.w, self.h = session, w, h
        self.flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
        self.y, self.x = np.mgrid[0:h, 0:w].astype(np.float32)
        self.keys: list[_Key] = []
        self.between: list[tuple[int, np.ndarray]] = []
        self.last: tuple[int, np.ndarray, np.ndarray] | None = None
        self.shot, self.there = 0, True
        self.light: list[float] = []
        self.found: list[tuple[int, np.ndarray]] = []       # (picture, what the model itself took for the person)

    def _look(self, i: int, rgb: np.ndarray, grey: np.ndarray) -> None:
        x = (rgb.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        m = self.s.run(None, {"input": x})[0][0, 0]
        part = float(m.mean())
        self.there = part > SOMEBODY[0] if self.there else part > SOMEBODY[1]
        if self.there:
            self.found = [*self.found[-24:], (i, (m > 0.5).astype(np.uint8))]
            sure = m > 0.8
            if sure.any():
                self.light.append(float(grey[sure].mean()))
        else:
            m = np.ones_like(m)                             # nobody to cut out: show the picture as it is
        self.keys.append(_Key(i, rgb, grey, self.shot, m))

    def _carry(self, m: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """The mask of picture `a`, moved to where things are in picture `b`."""
        f = self.flow.calc(b, a, None)
        return cv2.remap(m, self.x + f[..., 0], self.y + f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def _settle(self, n: int) -> None:
        """Take out what blinks: of a mask and its two neighbours the middle value counts."""
        k = self.keys[n]
        if 0 < n < len(self.keys) - 1 and self.keys[n - 1].shot == k.shot == self.keys[n + 1].shot:
            a, b = self.keys[n - 1], self.keys[n + 1]
            p, q = self._carry(a.raw, a.grey, k.grey), self._carry(b.raw, b.grey, k.grey)
            k.m = np.maximum(np.minimum(p, q), np.minimum(np.maximum(p, q), k.raw))

    def _ready(self, a: _Key, b: _Key):
        """Everything after key a up to and including key b."""
        for i, grey in [x for x in self.between if a.i < x[0] < b.i]:
            t = (i - a.i) / (b.i - a.i)
            yield self._carry(a.m, a.grey, grey) * (1 - t) + self._carry(b.m, b.grey, grey) * t
        self.between = [x for x in self.between if x[0] > b.i]
        yield b.m

    def _next(self):
        n = len(self.keys)
        if n >= 2:
            self._settle(n - 2)
        if n == 2:
            yield self.keys[0].m
        elif n == 3:
            yield from self._ready(self.keys[0], self.keys[1])
            self.keys.pop(0)

    def add(self, i: int, rgb: np.ndarray):
        grey = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        if self.last and float(cv2.absdiff(grey, self.last[2]).mean()) > CUT:
            if self.keys[-1].i != self.last[0]:
                self._look(*self.last)
                yield from self._next()
            self.shot += 1
            self.there = True
            self._look(i, rgb, grey)
            yield from self._next()
        elif not self.keys or i - self.keys[-1].i >= STEP:
            self._look(i, rgb, grey)
            yield from self._next()
        else:
            self.between.append((i, grey))
        self.last = (i, rgb, grey)

    def end(self):
        if not self.last:
            return
        if self.keys[-1].i != self.last[0]:
            self._look(*self.last)
            yield from self._next()
        if len(self.keys) == 1:
            yield self.keys[0].m
        else:
            yield from self._ready(self.keys[-2], self.keys[-1])
        self.keys, self.between, self.last = [], [], None


class _Hands:
    """Puts back hands that the model lost. It misses them when a microphone or the edge of the picture separates them from the
    body. A part of the picture is added when it has the colour of the person's own skin, when it moves, and when a good part of
    that place belonged to the person a moment earlier or later. Same use as _Tracker, half a second later."""
    NEAR = 18               # pictures before and after that are looked at
    FAR = (6, 12, 18)

    def __init__(self, tracker: _Tracker) -> None:
        self.t, self.w, self.h = tracker, tracker.w, tracker.h
        self.waiting: list[tuple[np.ndarray, int, int]] = []            # pictures whose mask is not there yet
        self.seen: list[tuple[np.ndarray, np.ndarray, np.ndarray, int, int]] = []      # (picture as YCrCb, mask, sure part of the mask, shot, number)
        self.at = self.shot = 0
        self.grey: np.ndarray | None = None
        self.skin: np.ndarray | None = None

    @property
    def light(self) -> list[float]:
        return self.t.light

    def _fill(self, n: int) -> np.ndarray:
        ycc, m, sure, shot, _ = self.seen[n]
        if m.min() > 0.99:                                              # nobody there: all of the picture is shown
            return m
        y, cr, cb = cv2.split(ycc)
        colour = (y > 35) & (cr > 136) & (cr < 182) & (cb > 72) & (cb < 128)
        own = colour & (sure > 0)
        if own.sum() > 0.004 * own.size:
            now = np.array([np.median(cr[own]), np.median(cb[own])], np.float32)
            self.skin = now if self.skin is None else self.skin * 0.9 + now * 0.1
        if self.skin is None:
            return m
        near = [self.seen[k] for k in range(max(0, n - self.NEAR), min(len(self.seen), n + self.NEAR + 1)) if self.seen[k][3] == shot]
        others = [self.seen[k] for d in self.FAR for k in (n - d, n + d) if 0 <= k < len(self.seen) and self.seen[k][3] == shot]
        if not others:
            return m
        moved = np.zeros_like(y)
        for o in others:
            moved = cv2.max(moved, cv2.absdiff(y, cv2.extractChannel(o[0], 0)))
        moves = moved > 16
        if moves.mean() > 0.5:                                          # the camera itself moves
            return m
        mine = colour & (np.abs(cr - self.skin[0]) < 13) & (np.abs(cb - self.skin[1]) < 13) & moves
        mine = cv2.morphologyEx(mine.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        mine = cv2.morphologyEx(mine, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        if not cv2.countNonZero(mine & (1 - sure)):
            return m
        ever = near[0][2]
        for o in near[1:]:
            ever = cv2.max(ever, o[2])
        numbers = {o[4] for o in near}
        for i, there in self.t.found:
            if i in numbers:
                ever = cv2.max(ever, there)
        count, label, stats, _ = cv2.connectedComponentsWithStats(mine)
        area = stats[:, cv2.CC_STAT_AREA]
        known = np.bincount(label.ravel(), weights=ever.ravel(), minlength=count)
        good = (area > 0.0008 * y.size) & (area < 0.12 * y.size) & (known > 0.3 * area)
        good[0] = False
        if not good.any():
            return m
        return np.maximum(m, cv2.GaussianBlur(good[label].astype(np.float32), (0, 0), 1.2))

    def _out(self, all_of_them: bool = False):
        while self.at < len(self.seen) - (0 if all_of_them else self.NEAR):
            yield self._fill(self.at)
            self.at += 1
            if self.at > self.NEAR:
                self.seen.pop(0)
                self.at -= 1

    def _take(self, masks):
        for m in masks:
            ycc, shot, i = self.waiting.pop(0)
            self.seen.append((ycc, m, (m > 0.5).astype(np.uint8), shot, i))
            yield from self._out()

    def add(self, i: int, rgb: np.ndarray):
        grey = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        if self.grey is not None and float(cv2.absdiff(grey, self.grey).mean()) > CUT:
            self.shot += 1
        self.grey = grey
        self.waiting.append((cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb), self.shot, i))
        yield from self._take(self.t.add(i, rgb))

    def end(self):
        yield from self._take(self.t.end())
        yield from self._out(True)
        self.seen, self.waiting, self.at, self.grey = [], [], 0, None


def _small(crop: str, w: int, h: int) -> str:
    """The design's own cut of the picture, but small. A cut in front is kept as it is; the enlarging after it is left out."""
    head, _, _ = crop.partition(",scale=") if crop.startswith("crop=") else (crop, "", "")
    return f"{head},scale={w}:{h}:flags=area,format=rgb24"


def make(inputs: list[str], crop: str, dur: float, out: Path, *, w: int, h: int, spans: list[tuple[float, float]] | None = None,
         whole: list[tuple] | None = None, soft_top: bool = False, threads: int | None = None,
         on_progress: Callable[[float], None] | None = None) -> dict:
    """Write the mask video for a clip. `spans` = only these seconds are needed (the rest stays black), `whole` = when a
    slide is shown whole (all white then), `soft_top` = the picture starts below the top of the screen, so nobody may end in a
    hard line there. Returns how bright the speaker is (0 to 255)."""
    tr = _Hands(_Tracker(_session(_threads(threads)), w, h))
    limit = ["-threads", str(threads), "-filter_threads", str(threads)] if threads else []
    size, total, done, busy, broken = w * h * 3, max(1, round(dur * FPS)), 0, False, False
    low = np.clip((np.linspace(0, 1, h, dtype=np.float32) - 0.60) / 0.16, 0, 1)[:, None]
    top = np.clip(np.arange(h, dtype=np.float32) / (0.035 * h), 0, 1)[:, None] if soft_top else None

    heads: list[float | None] = []                         # where the head begins in every picture, 0 = top, 1 = bottom

    def save(m: np.ndarray, i: int) -> None:
        full = np.flatnonzero((m > 0.5).sum(axis=1) > 0.07 * w)
        heads.append(float(full[0]) / h if len(full) and m.min() < 0.99 else None)
        # near the bottom the table, arms and cups under a person belong to them: no holes there
        m = np.maximum(m, np.maximum.accumulate(m, axis=0) * low)
        t = i / FPS
        for a, b, fi, fo in whole or []:
            k = min(1.0, (t - a + 0.001) / fi if fi else float(t >= a - 0.01)) if t < b else (1 - (t - b) / fo if fo else 0.0)
            if k > 0:
                m = np.maximum(m, k)
        if top is not None:
            m = m * top
        enc.stdin.write((m * 255).clip(0, 255).astype(np.uint8).tobytes())

    with tempfile.TemporaryFile() as err:
        dec = subprocess.Popen([find_binary("ffmpeg"), "-hide_banner", "-loglevel", "error", *limit, *inputs, "-an", "-vf", f"setsar=1,fps={FPS},{_small(crop, w, h)}",
                                "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=err, creationflags=NO_WINDOW)
        enc = subprocess.Popen([find_binary("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", str(FPS),
                                "-i", "-", "-c:v", "ffv1", str(out)], stdin=subprocess.PIPE, stderr=err, creationflags=NO_WINDOW)
        try:
            i = 0
            nothing = np.zeros((h, w), np.float32)
            while True:
                raw = dec.stdout.read(size)
                if len(raw) < size:
                    break
                cancel.check()
                t = i / FPS
                wanted = (spans is None or any(a <= t <= b for a, b in spans)) and not any(a + fi <= t < b for a, b, fi, _ in whole or [])
                if busy and not wanted:
                    for m in tr.end():
                        save(m, done)
                        done += 1
                if wanted:
                    for m in tr.add(i, np.frombuffer(raw, np.uint8).reshape(h, w, 3)):
                        save(m, done)
                        done += 1
                else:
                    save(nothing, done)
                    done += 1
                busy = wanted
                i += 1
                if on_progress and i % 15 == 0:
                    on_progress(min(1.0, i / total))
            for m in tr.end():
                save(m, done)
                done += 1
            enc.stdin.close()
            if dec.wait() or enc.wait() or not done:
                err.seek(0)
                raise FFmpegError(err.read().decode("utf-8", "replace").strip()[:900] or "The speaker could not be cut out of the picture.")
        except BaseException:
            broken = True
            raise
        finally:
            for p in (dec, enc):
                if p.poll() is None:
                    p.kill()
                    p.wait()
            dec.stdout.close()
            if broken:
                out.unlink(missing_ok=True)
    return {"path": str(out), "light": float(np.mean(tr.light)) if tr.light else 110.0, "heads": heads}
