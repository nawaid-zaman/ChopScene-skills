"""The preset designs: looks made with ChopScene's own fonts and moving backgrounds.

They are drawn with the same single ffmpeg pass as the six first designs, so they are about as fast. Every word is
placed by itself, which needs to know how wide it is: `Face` reads that (and the outlines of the letters) straight
from the font files in the fonts folder.
"""
from __future__ import annotations

import math
import re
import struct
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import render as r

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
LOOPS = ROOT / "loops"            # soothing videos that repeat without a visible seam
W, H = 1080, 1920

# the best ones, in this order: the picker shows them first, in a group of their own; they also stay in their own group
FEATURED = ["creator", "behindspeaker", "ghostwords", "quietluxe", "diagonalcut", "hookbanner", "popcutout", "liquidchrome", "magazinecover"]
PRESETS = [
    {"id": "highlighter", "name": "Highlighter", "group": "Captions",
     "tagline": "A yellow marker runs over each word as it is spoken. No title."},
    {"id": "wavecut", "name": "Wave Cut", "group": "Two videos",
     "tagline": "The speaker on top, flowing paint below, a moving wave between them. No title."},
    {"id": "letterwindow", "opens_with_title": True, "name": "Letter Window", "group": "Wow",
     "tagline": "The title fills the screen with the video inside its letters, then opens up."},
]
NO_TITLE = {"highlighter", "wavecut"}
SHAPES = {"wavecut": (1080, 1260)}      # the picture in designs that do not fill the whole screen with it


# --------------------------------------------------------------------------- #
# fonts
# --------------------------------------------------------------------------- #
class Face:
    """One font file: how wide its letters are and what they look like. All measures are parts of the font size."""

    def __init__(self, path: Path) -> None:
        self.b = b = path.read_bytes()
        self.t = {}
        for i in range(struct.unpack(">H", b[4:6])[0]):
            tag, _, off, _ = struct.unpack(">4sLLL", b[12 + 16 * i:28 + 16 * i])
            self.t[tag.decode("latin-1")] = off
        self.em = struct.unpack(">H", b[self.t["head"] + 18:self.t["head"] + 20])[0]
        self.long_loca = struct.unpack(">h", b[self.t["head"] + 50:self.t["head"] + 52])[0]
        up, down = struct.unpack(">HH", b[self.t["OS/2"] + 74:self.t["OS/2"] + 78])
        self.up, self.down = up / self.em, down / self.em          # libass counts a font size as this whole height
        n = struct.unpack(">H", b[self.t["hhea"] + 34:self.t["hhea"] + 36])[0]
        glyphs = struct.unpack(">H", b[self.t["maxp"] + 4:self.t["maxp"] + 6])[0]
        wide = struct.unpack(f">{2 * n}H", b[self.t["hmtx"]:self.t["hmtx"] + 4 * n])[::2]
        self.adv = list(wide) + [wide[-1]] * (glyphs - n)
        self.map = self._cmap()
        self.family, self.bold, self.italic = self._names()

    def _names(self) -> tuple[str, bool, bool]:
        o = self.t["name"]
        _, count, start = struct.unpack(">HHH", self.b[o:o + 6])
        got = {}
        for k in range(count):
            p, _, _, what, size, off = struct.unpack(">6H", self.b[o + 6 + 12 * k:o + 18 + 12 * k])
            if p == 3:
                got.setdefault(what, self.b[o + start + off:o + start + off + size].decode("utf-16-be"))
        style = got.get(2, "Regular")
        return got[1], "Bold" in style, "Italic" in style

    def _cmap(self) -> dict[int, int]:
        o, b, out = self.t["cmap"], self.b, {}
        for k in range(struct.unpack(">H", b[o + 2:o + 4])[0]):
            s = o + struct.unpack(">HHL", b[o + 4 + 8 * k:o + 12 + 8 * k])[2]
            kind = struct.unpack(">H", b[s:s + 2])[0]
            if kind == 12:
                for g in range(struct.unpack(">L", b[s + 12:s + 16])[0]):
                    a, z, first = struct.unpack(">LLL", b[s + 16 + 12 * g:s + 28 + 12 * g])
                    out.update({c: first + c - a for c in range(a, z + 1)})
            elif kind == 4:
                n = struct.unpack(">H", b[s + 6:s + 8])[0] // 2
                ends = struct.unpack(f">{n}H", b[s + 14:s + 14 + 2 * n])
                rest = struct.unpack(f">{3 * n}H", b[s + 16 + 2 * n:s + 16 + 8 * n])
                for i in range(n):
                    a, delta, ro = rest[i], rest[n + i], rest[2 * n + i]
                    for c in range(a, min(ends[i], 0xFFFE) + 1):
                        if ro:
                            at = s + 16 + 6 * n + 2 * i + ro + 2 * (c - a)
                            g = struct.unpack(">H", b[at:at + 2])[0]
                            g = (g + delta) & 0xFFFF if g else 0
                        else:
                            g = (c + delta) & 0xFFFF
                        if g:
                            out.setdefault(c, g)
        return out

    def has(self, text: str) -> bool:
        return all(ord(c) in self.map for c in text if not c.isspace())

    def width(self, text: str, px: float, space: float = 0.0) -> float:
        """How wide `text` is at letter size `px`. `space` is extra room per letter, as a part of the size."""
        return sum(self.adv[self.map.get(ord(c), 0)] / self.em + space for c in text) * px

    def size(self, px: float) -> float:
        """The size to ask libass for, so that the letters come out `px` big."""
        return px * (self.up + self.down)

    # --- outlines -----------------------------------------------------------
    def _glyph(self, g: int, depth: int = 0) -> list[list[tuple[float, float, bool]]]:
        b = self.b
        at = self.t["loca"] + g * (4 if self.long_loca else 2)
        a, z = struct.unpack(">LL", b[at:at + 8]) if self.long_loca else [2 * v for v in struct.unpack(">HH", b[at:at + 4])]
        if a == z or depth > 5:
            return []
        o = self.t["glyf"] + a
        n = struct.unpack(">h", b[o:o + 2])[0]
        o += 10
        if n < 0:                                   # made of other letters, such as é
            out = []
            while True:
                flags, sub = struct.unpack(">HH", b[o:o + 4])
                o += 4
                dx, dy = struct.unpack(">hh" if flags & 1 else ">bb", b[o:o + (4 if flags & 1 else 2)])
                o += 4 if flags & 1 else 2
                xx, xy, yx, yy = 1.0, 0.0, 0.0, 1.0
                if flags & 8:
                    xx = yy = struct.unpack(">h", b[o:o + 2])[0] / 16384
                    o += 2
                elif flags & 0x40:
                    xx, yy = [v / 16384 for v in struct.unpack(">hh", b[o:o + 4])]
                    o += 4
                elif flags & 0x80:
                    xx, xy, yx, yy = [v / 16384 for v in struct.unpack(">4h", b[o:o + 8])]
                    o += 8
                if not flags & 2:
                    dx = dy = 0
                out += [[(x * xx + y * yx + dx, x * xy + y * yy + dy, on) for x, y, on in c] for c in self._glyph(sub, depth + 1)]
                if not flags & 0x20:
                    return out
        ends = struct.unpack(f">{n}H", b[o:o + 2 * n])
        o += 2 * n
        o += 2 + struct.unpack(">H", b[o:o + 2])[0]
        flags, total = [], ends[-1] + 1
        while len(flags) < total:
            f = b[o]
            o += 1
            flags.append(f)
            if f & 8:
                flags += [f] * b[o]
                o += 1
        axes = []
        for short, same in ((2, 16), (4, 32)):
            v, vs = 0, []
            for f in flags[:total]:
                if f & short:
                    v += b[o] if f & same else -b[o]
                    o += 1
                elif not f & same:
                    v += struct.unpack(">h", b[o:o + 2])[0]
                    o += 2
                vs.append(v)
            axes.append(vs)
        pts = [(x, y, bool(f & 1)) for x, y, f in zip(*axes, flags)]
        return [pts[(ends[i - 1] + 1 if i else 0):ends[i] + 1] for i in range(n)]

    def outline(self, text: str) -> list[list[tuple]]:
        """The letters as closed curves: [start, (control, end), (None, end), ...], y pointing down, for a size of 1."""
        out, x0 = [], 0.0
        for ch in text:
            g = self.map.get(ord(ch), 0)
            for c in self._glyph(g):
                pts = [(x0 + x / self.em, -y / self.em, on) for x, y, on in c]
                if len(pts) < 2:
                    continue
                full = []                           # put in the points that TrueType leaves out between two controls
                for i, p in enumerate(pts):
                    q = pts[i - 1]
                    if not p[2] and not q[2]:
                        full.append(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, True))
                    full.append(p)
                first = next(i for i, p in enumerate(full) if p[2])
                full = full[first:] + full[:first + 1]
                curve, ctrl = [full[0][:2]], None
                for p in full[1:]:
                    if p[2]:
                        curve.append((ctrl, p[:2]))
                        ctrl = None
                    else:
                        ctrl = p[:2]
                out.append(curve)
            x0 += self.adv[g] / self.em
        return out


@lru_cache(maxsize=None)
def face(name: str) -> Face:
    return Face(FONTS / f"{name}.ttf")


# --------------------------------------------------------------------------- #
# captions
# --------------------------------------------------------------------------- #
def _clean(word: str) -> str:
    return re.sub(r"[.,;:]+$", "", r._esc(word)) or r._esc(word)


def phrases(words: list[dict], f: Face, px: float, space: float, *, width: float, lines: int = 1, most: int = 8,
            upper: bool = False) -> list[dict]:
    """Cut the words into short phrases of one or two lines that fit `width`. A phrase never runs over the end of a
    sentence or over a pause, and the cuts are chosen so that no single word is left behind.
    Each one is {"s", "e", "until", "lines": [[word, ...], ...], "px"}; `until` is when it leaves the screen."""
    runs, cur = [], []
    for w in words:
        if cur and w["s"] - cur[-1]["e"] > 0.6:
            runs.append(cur)
            cur = []
        t = _clean(w["w"])
        t = t.upper() if upper else t
        cur.append({"w": t, "s": w["s"], "e": w["e"], "wide": f.width(t, px, space), "comma": w["w"][-1:] in ",;:"})
        if re.search(r"[.!?…。？！؟]$", w["w"]):
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    gap = f.width(" ", px, space)

    def wide(ws: list[dict]) -> float:
        return sum(w["wide"] for w in ws) + gap * (len(ws) - 1)

    def split(ws: list[dict]) -> list[list[dict]]:
        if lines == 1 or len(ws) < 3 or wide(ws) < width * 0.55:
            return [ws]
        cut = min(range(1, len(ws)), key=lambda i: max(wide(ws[:i]), wide(ws[i:]) * 1.02))
        return [ws[:cut], ws[cut:]]

    out = []
    for run in runs:
        best: list[tuple[float, int]] = [(0.0, 0)]
        for z in range(1, len(run) + 1):
            tries = []
            for a in range(max(0, z - most), z):
                ws = run[a:z]
                over = max(wide(line) for line in split(ws)) / width
                if over > 1 and len(ws) > 1:
                    continue
                full = min(1.0, wide(ws) / (width * lines * 0.86))
                cost = (1 - full) ** 2 + (0.6 if len(ws) == 1 and len(run) > 1 else 0) + 0.08
                if z < len(run):
                    cost -= 0.25 if run[z - 1]["comma"] else 0
                cost += 0.2 * sum(w["comma"] for w in ws[:-1])
                cost += max(0.0, ws[-1]["e"] - ws[0]["s"] - 1.7 * lines) * 0.6
                tries.append((best[a][0] + cost, a))
            best.append(min(tries))
        cuts, z = [], len(run)
        while z:
            cuts.append((best[z][1], z))
            z = best[z][1]
        for a, z in reversed(cuts):
            ls = split(run[a:z])
            out.append({"s": run[a]["s"], "e": run[z - 1]["e"], "lines": ls, "px": px * min(1.0, width / max(wide(x) for x in ls))})
    for i, p in enumerate(out):
        nxt = out[i + 1]["s"] if i + 1 < len(out) else p["e"] + 0.5
        p["until"] = max(p["s"] + 0.1, nxt if nxt - p["e"] < 0.6 else p["e"] + 0.4)
    return out


def places(p: dict, f: Face, space: float, *, top: float, line: float, left: float | None = None):
    """Where every word of a phrase goes: (word, x, y of the top of the letters' box, width, until). Centred, or from
    `left`. `until` is when the next word starts."""
    ws = [w for ln in p["lines"] for w in ln]
    after = {id(a): b["s"] for a, b in zip(ws, ws[1:])}
    y = top
    for ln in p["lines"]:
        scale = p["px"]
        wides = [f.width(w["w"], scale, space) for w in ln]
        gap = f.width(" ", scale, space)
        x = left if left is not None else (W - sum(wides) - gap * (len(ln) - 1)) / 2
        for w, wide in zip(ln, wides):
            yield w, x, y + (line * scale - (f.up + f.down) * scale) / 2, wide, after.get(id(w), p["until"])
            x += wide + gap
        y += line * scale


def look(f: Face, px: float, space: float = 0.0, color: str = "FFFFFF", alpha: float = 1.0, extra: str = "") -> str:
    """The libass tags for a font, with a colour written as RRGGBB."""
    return (f"\\fn{f.family}\\fs{f.size(px):.2f}\\b{int(f.bold)}\\i{int(f.italic)}\\fsp{space * px:.2f}\\bord0\\shad0\\q2"
            f"\\1c&H{color[4:6]}{color[2:4]}{color[0:2]}&\\1a&H{round(255 * (1 - alpha)):02X}&{extra}")


def text(ass, start: float, end: float, x: float, y: float, tags: str, what: str, layer: int = 2) -> None:
    ass.add(start, end, f"{{\\an7\\pos({x:.1f},{y:.1f}){tags}}}{what}", layer=layer)


def shadow(ass, p: dict, f: Face, space: float, spots: list, *, blur: float = 12, dy: float = 4, alpha: float = 0.7,
           spoken: bool = False) -> None:
    """A soft dark glow behind a phrase, so that white words can be read on a bright picture."""
    for w, x, y, _, _ in spots:
        text(ass, w["s"] if spoken else p["s"], p["until"], x, y + dy, look(f, p["px"], space, "000000", alpha, f"\\blur{blur}"), w["w"], 1)


def simple(ass, words: list[dict], y: int, size: int = 84, color: str = "&H0000E6FF") -> None:
    """Captions for writing the design's own font does not have (Arabic, Hindi, Chinese, ...): the spoken word in colour.
    libass picks a font that has the letters; \\fe-1 keeps right-to-left words in order around the coloured one."""
    r.caption_pop(ass, words, r._tags(5, 540, y, "Arial", size, outline=5, shadow=2, extra="\\q2\\fe-1"), hi=color, size=size, group=4)


def covered(f: Face, words: list[dict]) -> bool:
    return all(f.has(w["w"]) for w in words)


def _path(curves: list, sx: float, sy: float, dx: float, dy: float, fine: int = 8) -> str:
    """Closed curves as a libass drawing, `fine` steps per pixel."""
    out = []

    def at(p) -> str:
        return f"{round((p[0] * sx + dx) * fine)} {round((p[1] * sy + dy) * fine)}"
    for c in curves:
        out.append("m " + at(c[0]))
        prev = c[0]
        for ctrl, end in c[1:]:
            if ctrl is None:
                out.append("l " + at(end))
            else:
                a = (prev[0] + 2 / 3 * (ctrl[0] - prev[0]), prev[1] + 2 / 3 * (ctrl[1] - prev[1]))
                b = (end[0] + 2 / 3 * (ctrl[0] - end[0]), end[1] + 2 / 3 * (ctrl[1] - end[1]))
                out.append(f"b {at(a)} {at(b)} {at(end)}")
            prev = end
    return " ".join(out)


# --------------------------------------------------------------------------- #
# pictures
# --------------------------------------------------------------------------- #
def shade(start: float, alpha: float, src: str, out: str, color: str = "0,0,0", ramp: float = 0.32) -> str:
    """Darken the lower part of the picture: from `start` (a part of the height) down to `alpha` a third further (`ramp`).
    It is one still picture, worked out once, that stays on screen."""
    red, green, blue = color.split(",")
    return (f"color=c=black:s=2x{H}:r=30:d=0.03,format=rgba,geq=r={red}:g={green}:b={blue}:a='255*{alpha}*clip((Y/{H}-{start})/{ramp},0,1)',"
            f"scale={W}:{H}:flags=neighbor,format=yuva420p[{out}s];[{src}][{out}s]overlay=0:0[{out}]")


def cover(info: dict, w: int, h: int) -> str:
    """Fill w x h with the picture, cutting what does not fit. The cut follows the speaker."""
    iw, ih = info["width"], info["height"]
    fl, sharp = r._flags(info), r._sharp(info, max(w / iw, h / ih))
    if iw * h <= ih * w:
        return f"scale={w}:{h}:force_original_aspect_ratio=increase{fl},crop={w}:{h}:(iw-{w})/2:(ih-{h})*0.35{sharp}"
    cw = min(iw, int(round(ih * w / h / 2)) * 2)
    expr = r._window_expr(info, iw, cw)
    return f"crop={cw}:{ih}:x={f"'{expr}'" if expr else (iw - cw) // 2}:y=0,scale={w}:{h}{fl}{sharp}"


# --------------------------------------------------------------------------- #
# the designs
# --------------------------------------------------------------------------- #
def _highlighter(ass, words, title, dur, info, captions):
    f, space, line = face("BricolageGrotesque-ExtraBold"), -0.025, 1.34
    if captions and not covered(f, words):
        simple(ass, words, 1330)
    elif captions:
        for p in phrases(words, f, 96, space, width=900, lines=2):
            px = p["px"]
            spots = list(places(p, f, space, top=1340 - len(p["lines"]) * line * px / 2, line=line))
            shadow(ass, p, f, space, spots)
            for w, x, y, wide, until in spots:
                if w["s"] > p["s"]:
                    text(ass, p["s"], w["s"], x, y, look(f, px, space, alpha=0.5), w["w"])
                text(ass, w["s"], p["until"], x, y, look(f, px, space), w["w"])
                # the marker: a stroke with uneven corners that is uncovered from left to right, with the dark word on it
                a, b, c, d = x - 0.19 * px, y + (f.up + f.down) * px / 2 - 0.6 * px, x + wide + 0.16 * px, y + (f.up + f.down) * px / 2 + 0.6 * px
                wipe = f"\\clip({a:.0f},{b:.0f},{a:.0f},{d:.0f})\\t(0,180,0.5,\\clip({a:.0f},{b:.0f},{c + 2:.0f},{d:.0f}))"
                k = px / 96
                pen = (f"m {22 * k:.0f} {4 * k:.0f} l {c - a - 8 * k:.0f} 0 b {c - a:.0f} 0 {c - a:.0f} {2 * k:.0f} {c - a - k:.0f} {10 * k:.0f} "
                       f"l {c - a - 9 * k:.0f} {d - b - 22 * k:.0f} b {c - a - 11 * k:.0f} {d - b:.0f} {c - a - 18 * k:.0f} {d - b:.0f} {c - a - 30 * k:.0f} {d - b:.0f} "
                       f"l {6 * k:.0f} {d - b - 3 * k:.0f} b 0 {d - b - 3 * k:.0f} 0 {d - b - 6 * k:.0f} {k:.0f} {d - b - 12 * k:.0f} "
                       f"l {8 * k:.0f} {20 * k:.0f} b {9 * k:.0f} {8 * k:.0f} {14 * k:.0f} {4 * k:.0f} {22 * k:.0f} {4 * k:.0f}")
                end = min(until, w["e"] + 0.45)
                ass.add(w["s"], end, f"{{\\an7\\pos({a:.1f},{b:.1f})\\bord0\\shad0\\1c&H1EFFF0&{wipe}\\p1}}{pen}", layer=3)
                text(ass, w["s"], end, x, y, look(f, px, space, "141400", extra=wipe), w["w"], 4)
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1190 if captions else H - 120, "pic")]
    g.append(shade(0.48, 0.72, "pic", "base") if captions else "[pic]null[base]")
    return ";".join(g), []


def _wavecut(ass, words, title, dur, info, captions):
    f, space, line = face("PlusJakartaSans-ExtraBold"), -0.045, 1.2
    if captions and not covered(f, words):
        simple(ass, words, 940, 76)
    elif captions:
        for p in phrases(words, f, 80, space, width=880, lines=2):
            spots = list(places(p, f, space, top=1030 - len(p["lines"]) * line * p["px"], line=line, left=70))
            shadow(ass, p, f, space, spots, blur=14, alpha=0.9)
            for w, x, y, _, _ in spots:
                if w["s"] > p["s"]:
                    text(ass, p["s"], w["s"], x, y, look(f, p["px"], space, alpha=0.45), w["w"])
                text(ass, w["s"], p["until"], x, y, look(f, p["px"], space), w["w"])
    # paint.mp4: 900 rows of paint with the white wave line, then 200 rows that say where the wave is see-through
    g = [r.SRC, *r._picture(info, cover(info, W, 1260), W, 1260, 60, 820 if captions else 1020, "top"),
         f"[top]pad={W}:{H}:0:0[pic]",
         "[1:v]fps=30,setsar=1,format=yuv420p,split=3[l1][l2][l3]", f"[l1]crop={W}:200:0:0[lc]", f"[l2]crop={W}:200:0:900,format=gray[lm]",
         "[lc][lm]alphamerge[wave]", f"[l3]crop={W}:700:0:200[paint]",
         "[pic][paint]overlay=0:1220:shortest=1[p1]", "[p1][wave]overlay=0:1020:shortest=1[base]"]
    return ";".join(g), [["-stream_loop", "-1", "-t", f"{dur + 1:.2f}", "-i", str(LOOPS / "paint.mp4")]]


def letter_lines(title: str) -> dict:
    """The title in big letters that fill the screen: the lines, and the point the camera flies through (the thickest
    part of a letter near the middle) with how far it has to zoom until only the video is left."""
    f, ws = face("Anton-Regular"), title.upper().split()
    while len(ws) > 13:                                     # a very long title: the shortest neighbours stay on one line
        i = min(range(len(ws) - 1), key=lambda i: len(ws[i]) + len(ws[i + 1]))
        ws[i:i + 2] = [ws[i] + " " + ws[i + 1]]

    def measure(s: str) -> dict:
        curves = f.outline(s)
        xs = [p[0] for c in curves for q in c for p in ([q] if isinstance(q[0], float) else [p for p in q if p])]
        ys = [p[1] for c in curves for q in c for p in ([q] if isinstance(q[0], float) else [p for p in q if p])]
        x0, x1, y0 = min(xs), max(xs), min(ys)
        full = -y0 * 980 / (x1 - x0)                        # as high as it gets when the line is 980 wide
        h = min(full, 640)                                  # one or two letters alone: not wider than they are high
        return {"curves": curves, "x0": x0, "wide": x1 - x0, "tall": -y0, "h": h, "px": 980 * h / full}

    best, n = None, len(ws)
    cache: dict[str, dict] = {}
    for bits in range(1 << (n - 1)):
        rows, cur = [], [ws[0]]
        for i, w in enumerate(ws[1:]):
            if bits >> i & 1:
                rows.append(" ".join(cur))
                cur = [w]
            else:
                cur.append(w)
        rows.append(" ".join(cur))
        if len(rows) > 7:
            continue
        ms = [cache.get(s) or cache.setdefault(s, measure(s)) for s in rows]
        k = (1130 - 34 * (len(ms) - 1)) / sum(m["h"] for m in ms)
        cost = abs(math.log(k)) * 2 + math.log(max(m["h"] for m in ms) / min(m["h"] for m in ms))
        if best is None or cost < best[0]:
            best = (cost, min(1.35, k), ms)
    _, k, ms = best
    y = 820 - (sum(m["h"] * k + 34 for m in ms) - 34) / 2
    rows, solid = [], np.zeros((H, W), np.uint8)
    for m in ms:
        y += m["h"] * k
        sx, sy = m["px"] / m["wide"], m["h"] * k / m["tall"]
        rows.append((m["curves"], sx, sy, 540 - m["px"] / 2 - m["x0"] * sx, y))
        flat = []
        for c in m["curves"]:
            pts, prev = [c[0]], c[0]
            for ctrl, end in c[1:]:
                pts += [end] if ctrl is None else [((1 - t) ** 2 * prev[0] + 2 * t * (1 - t) * ctrl[0] + t * t * end[0],
                                                    (1 - t) ** 2 * prev[1] + 2 * t * (1 - t) * ctrl[1] + t * t * end[1]) for t in (.25, .5, .75, 1)]
                prev = end
            flat.append(np.array([(px * sx + rows[-1][3], py * sy + y) for px, py in pts]).round().astype(np.int32))
        cv2.fillPoly(solid, flat, 255)
        y += 34
    for hx, hy in ((30, 52), (24, 42), (16, 30), (9, 16)):
        room = cv2.erode(solid, np.ones((2 * hy + 1, 2 * hx + 1), np.uint8), borderValue=0)
        ys, xs = np.nonzero(room)
        if len(xs):
            i = int(np.argmin((xs - 540.0) ** 2 + (ys - 820.0) ** 2))
            return {"rows": rows, "x": int(xs[i]), "y": int(ys[i]), "zoom": max(1080 / hx, 1920 / hy) * 0.65}
    return {"rows": rows, "x": 540, "y": 820, "zoom": 90.0}


def _letterwindow(ass, words, title, dur, info, captions):
    title = r._esc(title)
    hold = min(2.4, max(1.3, 1.0 + 0.1 * len(title.split()))) if title else 0.0
    big = face("Anton-Regular")
    opens = min(hold + 0.95, dur) if title and big.has(title) else hold
    if title and big.has(title):
        spot = letter_lines(title)
        for i in range(int(math.ceil(opens * 30))):
            t = i / 30
            k = 1 + 0.03 * t + min(1.0, max(0.0, (t - hold) / 0.95)) ** 3 * spot["zoom"]
            holes = []
            for curves, sx, sy, dx, dy in spot["rows"]:
                X, Y = (dx - spot["x"]) * k + spot["x"], (dy - spot["y"]) * k + spot["y"]
                seen = [c for c in curves if max(e[0] for _, e in c[1:]) * sx * k + X > -200 and min(e[0] for _, e in c[1:]) * sx * k + X < W + 200
                        and max(e[1] for _, e in c[1:]) * sy * k + Y > -200 and min(e[1] for _, e in c[1:]) * sy * k + Y < H + 200]
                holes.append(_path(seen, sx * k, sy * k, X, Y))
            ass.add(i / 30 - 0.004 if i else 0, (i + 1) / 30 - 0.004,
                    f"{{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H1C4AFF&\\iclip(4,{' '.join(h for h in holes if h)})\\p1}}m 0 0 l {W} 0 l {W} {H} l 0 {H}", layer=5)
    elif title:                               # letters this font does not have: the title on a plain card
        ass.add(0, hold, f"{{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H1C4AFF&\\fad(0,250)\\p1}}m 0 0 l {W} 0 l {W} {H} l 0 {H}", layer=5)
        ass.add(0, hold, r._tags(5, 540, 820, "Arial", 130, outline=0, extra="\\fad(0,250)") + r._wrap_title(title, 16), layer=6)
    f, space = face("Inter-Bold"), -0.04
    if captions and not covered(f, words):
        simple(ass, words, 1440)
    elif captions:
        for p in phrases(words, f, 78, space, width=940, most=6):
            low = p["s"] < opens - 0.25
            spots = list(places(p, f, space, top=1530 if low else 1390, line=1.2))
            if not low:
                shadow(ass, p, f, space, spots, blur=11, alpha=0.9, spoken=True)
            for w, x, y, _, _ in spots:
                text(ass, w["s"], p["until"], x, y, look(f, p["px"], space), w["w"], 6)
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1330 if captions else H - 120, "pic")]
    g.append(shade(0.56, 0.6, "pic", "base") if captions else "[pic]null[base]")
    return ";".join(g), []


BUILDERS = {"highlighter": _highlighter, "wavecut": _wavecut, "letterwindow": _letterwindow}

from . import presets_captions, presets_cutout, presets_drawn, presets_framed, presets_moving, presets_titles  # noqa: E402  (they use the tools above)
from .presets_cutout import cut_plan  # noqa: E402,F401

CUTOUT = set(presets_cutout.BUILDERS)                  # these need the mask of the speaker (cutout.py)
for _m in (presets_framed, presets_cutout, presets_moving, presets_titles, presets_drawn, presets_captions):         # in the picker they come the other way round
    PRESETS[1:1] = _m.PRESETS
    NO_TITLE |= getattr(_m, "NO_TITLE", set())
    SHAPES.update(getattr(_m, "SHAPES", {}))
    BUILDERS.update(_m.BUILDERS)
