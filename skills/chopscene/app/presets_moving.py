"""Preset designs with a second moving picture (soothing loops) or a special effect. Loaded by presets.py."""
from __future__ import annotations

import math
import random

from . import render as r
from .presets import H, LOOPS, W, cover, covered, face, look, phrases, places, shade, simple
from .presets_captions import fade, fit, grow, key, lead_big, pop, put, row, said, strong
from .presets_drawn import ink
from .presets_titles import caps, plain_title, wrap

PRESETS = [
    {"id": "halfandhalf", "group": "Two videos", "name": "Half and Half", "tagline": "The speaker on top, rolling coloured balls below, bold words on the line. No title."},
    {"id": "diagonalcut", "group": "Two videos", "name": "Diagonal Cut", "tagline": "Cut on the slant: liquid metal below, the words on a lime tape. No title."},
    {"id": "melt", "group": "Two videos", "name": "Melt", "tagline": "The speaker melts into flowing silk, with soft italic words. No title."},
    {"id": "tornsplit", "group": "Two videos", "name": "Torn Split", "tagline": "Torn paper between the speaker and calm raked sand. No title."},
    {"id": "liquidchrome", "group": "Wow", "name": "Liquid Chrome", "tagline": "The key words are filled with flowing liquid metal. No title."},
    {"id": "golddust", "group": "Wow", "name": "Gold Dust", "tagline": "Gold dust floats up around a shining gold title."},
    {"id": "glitchcut", "group": "Wow", "name": "Glitch Cut", "tagline": "The picture breaks for a moment on every strong word. No title."},
]
NO_TITLE = {p["id"] for p in PRESETS} - {"golddust"}
SHAPES = {"halfandhalf": (W, 1010), "diagonalcut": (W, 1420), "melt": (W, 1420), "tornsplit": (W, 1080)}


def loop(name: str, dur: float) -> list[str]:
    return ["-stream_loop", "-1", "-t", f"{dur + 1:.2f}", "-i", str(LOOPS / f"{name}.mp4")]


def top_picture(info: dict, high: int, above: int, keep: int) -> list[str]:
    """The speaker in the upper part of the screen."""
    return [r.SRC, *r._picture(info, cover(info, W, high), W, high, above, keep, "pic")]


def outlined(ass, words, f, px, space, y, *, line: float, edge: float, now: str, width: float = 960) -> None:
    """Bold words with a black edge that pop in one by one; the spoken one in colour."""
    for p in phrases(words, f, px, space, width=width, lines=2, upper=True):
        size = p["px"]
        border = f"\\bord{edge * size / px:.1f}\\3c&H000000&"
        for w, x, ty, wide, until in places(p, f, space, top=y - len(p["lines"]) * line * size / 2, line=line):
            cx, cy = x + wide / 2, ty + (f.up + f.down) * size / 2
            put(ass, w["s"], p["until"], cx, cy + 8, look(f, size, space, "000000", 0.5, border + "\\blur10"), w["w"], 2)
            put(ass, w["s"], until, cx, cy, look(f, size, space, now, extra=border + pop(60, 200)), w["w"], 4)
            put(ass, until, p["until"], cx, cy, look(f, size, space, extra=border), w["w"], 4)


# --------------------------------------------------------------------------- #
# two videos
# --------------------------------------------------------------------------- #
def _halfandhalf(ass, words, title, dur, info, captions):
    f = face("Montserrat-Black")
    if captions and words:
        simple(ass, words, 1010) if not covered(f, words) else outlined(ass, words, f, 92, -0.045, 1010, line=1.06, edge=11, now="FFE11A")
    g = [*top_picture(info, 1010, 40, 890 if captions else 970), "[1:v]fps=30,setsar=1,format=yuv420p[low]", f"[pic]pad={W}:{H}:0:0[p]", "[p][low]overlay=0:1010:shortest=1[base]"]
    return ";".join(g), [loop("balls", dur)]


def _diagonalcut(ass, words, title, dur, info, captions):
    f, c, s = face("Anton-Regular"), math.cos(math.radians(17)), math.sin(math.radians(17))
    edge = [(545 + a * c + b * s, 1071 - a * s + b * c) for a, b in ((-660, -76), (660, -76), (660, 76), (-660, 76))]
    pen = "m " + " l ".join(f"{x:.1f} {y:.1f}" for x, y in edge)
    ink(ass, 0, dur, pen, "000000", 1, "\\1a&H70&\\blur16")
    ink(ass, 0, dur, pen, "D8FF2E", 2)
    if captions and words and not covered(f, words):
        simple(ass, words, 1071)
    elif captions and words:
        for p in phrases(words, f, 106, 0.01, width=880, most=6, upper=True):
            put(ass, p["s"], p["until"], 545, 1071 - 0.02 * p["px"], look(f, p["px"], 0.01, "0B0B0D", extra="\\frz17\\fad(90,60)"), said(p["lines"][0]), 4, move=(420 * c, -420 * s, 220))
    # below the slanted line there is liquid metal; the tape covers the line itself
    g = [*top_picture(info, 1420, 60, 900), f"[pic]pad={W}:{H}:0:0[p]", "[1:v]fps=30,setsar=1,format=yuv420p,split[c1][c2]", f"[c1]crop={W}:340:0:0[a]",
         f"color=c=black:s={W}x340:r=30:d=0.03,format=gray,geq=lum='if(gt(Y+896,1230-X*{330 / W:.4f}),255,0)'[m]", "[a][m]alphamerge[slant]", f"[c2]crop={W}:684:0:340[low]",
         "[p][low]overlay=0:1236:shortest=1[q]", "[q][slant]overlay=0:896:shortest=1[base]"]
    return ";".join(g), [loop("chrome", dur)]


def _melt(ass, words, title, dur, info, captions):
    f, space, line = face("InstrumentSerif-Italic"), -0.025, 1.0
    if captions and words and not covered(f, words):
        simple(ass, words, 1360)
    elif captions and words:
        for p in phrases(words, f, 142, space, width=920, lines=2):
            px = p["px"]
            for w, x, y, wide, _ in places(p, f, space, top=1370 - len(p["lines"]) * line * px / 2, line=line):
                cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
                put(ass, w["s"], p["until"], cx, cy + 4, look(f, px, space, "320040", extra="\\blur14" + fade(350, 0.75)), w["w"], 2, move=(0, 24, 380))
                put(ass, w["s"], p["until"], cx, cy, look(f, px, space, extra="\\blur8\\t(0,350,0.6,\\blur0)" + fade(350)), w["w"], 4, move=(0, 24, 380))
    g = [*top_picture(info, 1420, 60, 900), f"[pic]pad={W}:{H}:0:0[p]", "[1:v]fps=30,setsar=1,format=yuv420p,split[c1][c2]", f"[c1]crop={W}:630:0:0[a]",
         f"color=c=black:s={W}x630:r=30:d=0.03,format=gray,geq=lum='255*(Y/630)*(Y/630)*(3-2*Y/630)'[m]", "[a][m]alphamerge[soft]", f"[c2]crop={W}:610:0:630[low]",
         "[p][low]overlay=0:1310:shortest=1[q]", "[q][soft]overlay=0:680:shortest=1[base]"]
    return ";".join(g), [loop("silk", dur)]


def torn(seed: int, x0: float, x1: float, y: float, rough: float) -> list[tuple]:
    """A torn edge from x0 to x1: big waves with ever finer teeth on them."""
    rnd = random.Random(seed)
    pts, waves = [], [(rough / 2 ** k, 0.006 * 2.1 ** k, rnd.uniform(0, 6.28)) for k in range(6)]
    x = x0
    while x <= x1:
        pts.append((x, y + sum(a * math.sin(x * w + p) for a, w, p in waves) + rnd.uniform(-1.5, 1.5)))
        x += 7
    return pts


def _tornsplit(ass, words, title, dur, info, captions):
    f, line = face("PermanentMarker-Regular"), 1.06
    papers = []
    for k in range(3):
        up, down = torn(k, -40, W + 40, 992, 13), torn(k + 10, -40, W + 40, 1226, 13)
        papers.append(("m " + " l ".join(f"{x:.0f} {y:.1f}" for x, y in up + down[::-1]), "m " + " l ".join(f"{x:.0f} {y:.1f}" for x, y in [(x, y + 9) for x, y in up] + [(x, y - 11) for x, y in down[::-1]])))
    t, k = 0.0, 0
    while t < dur - 0.01:                                                # the paper changes a little four times a second
        z = min(dur, 0.5 if t == 0 else t + 0.25)
        under, over = papers[k % 3]
        come = "\\move(1150,0,0,0,0,330)" if t == 0 else "\\pos(0,0)"
        for pen, color, tags, layer in ((under, "000000", "\\1a&H78&\\blur14", 2), (under, "FFFFFF", "", 3), (over, "F6EFDF", "", 4)):
            ass.add(t, z, f"{{\\an7{come}\\bord0\\shad0\\1c&H{color[4:6]}{color[2:4]}{color[0:2]}&{tags}\\p1}}{pen}", layer=layer)
        t, k = z, k + 1
    if captions and words and not covered(f, words):
        simple(ass, words, 1110, 72)
    elif captions and words:
        for p in phrases(words, f, 96, 0, width=930, most=6):
            px = p["px"]
            for w, x, y, wide, _ in places(p, f, 0, top=1110 - line * px / 2, line=line):
                put(ass, w["s"], p["until"], x + wide / 2, y + (f.up + f.down) * px / 2 - (x + wide / 2 - 540) * 0.026, look(f, px, 0, "1A1510", extra="\\frz1.5" + grow(125, 140)), w["w"], 6)
    g = [*top_picture(info, 1080, 40, 960), f"[pic]pad={W}:{H}:0:0[p]", f"[1:v]fps=30,setsar=1,format=yuv420p,crop={W}:840:0:160[low]", "[p][low]overlay=0:1080:shortest=1[base]"]
    return ";".join(g), [loop("sand", dur)]


# --------------------------------------------------------------------------- #
# wow
# --------------------------------------------------------------------------- #
def _liquidchrome(ass, words, title, dur, info, captions):
    f, small, space = face("Unbounded-Black"), face("Outfit-SemiBold"), -0.07
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1010 if captions else H - 120, "pic")]
    if not captions or not words:
        return ";".join(g + ["[pic]null[base]"]), []
    if not covered(f, words) or not covered(small, words):
        simple(ass, words, 1330)
        return ";".join(g + [shade(0.46, 0.65, "pic", "base")]), []
    mask = ass.mask(560)                                                 # the letters that let the metal through, from y = 1130 down
    for p in phrases(words, small, 66, -0.02, width=1150, most=6):
        lead, big = lead_big(p["lines"][0])
        for w, x in row(lead, small, fit(small, said(lead) or "a", 66, 900, -0.02), -0.02):
            px = fit(small, said(lead), 66, 900, -0.02)
            put(ass, w["s"], p["until"], x, 1112, look(small, px, -0.02, "000000", 0.8, "\\blur9"), w["w"], 1)
            put(ass, w["s"], p["until"], x, 1110, look(small, px, -0.02), w["w"])
        lines, px = wrap(said(big).lower(), f, 230, space, 940, 2)
        y = 130 + 0.42 * px
        for what in lines:
            put(mask, big[0]["s"], p["until"], 540, y - 60, look(f, px, space, extra=grow(122, 230)), what)
            put(ass, big[0]["s"], p["until"], 540, y + 1070, look(f, px, space, alpha=0, extra="\\bord2\\3c&HFFFFFF&\\3a&H30&" + grow(122, 230)), what, 5)
            y += 0.94 * px
    g += [shade(0.44, 0.75, "pic", "dark"), f"[1:v]fps=30,setsar=1,format=yuv420p,crop={W}:560:0:200,eq=brightness=0.12:contrast=1.2[metal]",
          f"color=c=black:s={W}x560:r=30:d={dur + 1:.2f},format=yuv420p,[MASK],format=gray[m]", "[metal][m]alphamerge[words]", "[dark][words]overlay=0:1130:shortest=1[base]"]
    return ";".join(g), [loop("chrome", dur)]


GOLD = [(0, (166, 111, 31)), (0.25, (255, 233, 171)), (0.42, (201, 142, 51)), (0.5, (255, 248, 221)), (0.58, (201, 142, 51)), (0.75, (255, 233, 171)), (1, (166, 111, 31))]


def _golddust(ass, words, title, dur, info, captions):
    f = face("PlayfairDisplay-Medium")
    title = " ".join(r._esc(title).split())
    if title and not f.has(title):
        plain_title(ass, title, dur, 1180)
    elif title:
        lines, px = wrap(title, f, 128, -0.03, 940, 3)
        y = 1350 - 1.02 * px * (len(lines) - 0.5)
        for what in lines:
            wide = f.width(what, px, -0.03)
            x0, n = 540 - wide / 2 - 10, 0
            put(ass, 0, dur, 540, y + 4, look(f, px, -0.03, "000000", 0.7, "\\blur12\\fad(600,0)"), what, 2)
            while x0 + n * 16 < 540 + wide / 2 + 10:                     # gold from left to right, in narrow slices
                a = x0 + n * 16
                k = ((a + 0.35 * y) / 700) % 1
                i = next(i for i in range(1, len(GOLD)) if GOLD[i][0] >= k)
                (p0, c0), (p1, c1) = GOLD[i - 1], GOLD[i]
                color = "".join(f"{round(u + (v - u) * (k - p0) / (p1 - p0)):02X}" for u, v in zip(c0, c1))
                put(ass, 0, dur, 540, y, look(f, px, -0.03, color, extra=f"\\clip({a:.0f},0,{a + 16:.0f},{H})\\fad(600,0)"), what, 4)
                n += 1
            t = 0.9
            while t < dur - 0.2:                                         # a gleam runs over the letters every four seconds
                for w, alpha in ((150, 0.3), (90, 0.35), (36, 0.5)):
                    put(ass, t, min(dur, t + 1.3), 540, y, look(f, px, -0.03, "FFFDF2", alpha, f"\\clip({-w - 80},0,-80,{H})\\t(0,1300,\\clip({W + 80 - w // 2},0,{W + 80 + w // 2},{H}))"), what, 5)
                t += 4
            y += 1.02 * px
    if captions and words:
        c = face("DMSans-Medium")
        simple(ass, words, 1470, 66) if not covered(c, words) else caps(ass, words, c, 62, -0.01, 1465, color="F8E9C8", soft=250, glow=(), width=900)
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1010 if title else 1340, "pic"), "[pic]eq=contrast=1.05:saturation=0.9,lutyuv=u=val-6:v=val+4[warm]", shade(0.44, 0.85, "warm", "dark", "14,8,0"),
         f"[1:v]fps=30,setsar=1,scale={W}:{H}:flags=bilinear,format=gray[m]", f"color=c=0xFFCF73:s={W}x{H}:r=30,format=yuv420p[gold]", "[gold][m]alphamerge[dust]", "[dark][dust]overlay=0:0:shortest=1[base]"]
    return ";".join(g), [loop("gold", dur)]


def _glitchcut(ass, words, title, dur, info, captions):
    f, space = face("Archivo-Black"), -0.06
    hits, ready = [(0.0, 0.2)], 0.9
    ps = phrases(words, f, 66, -0.04, width=1150, most=6, upper=True)
    for p in ps:
        ws = p["lines"][0]
        for w in ws:
            if w["s"] >= ready and w is ws[key(ws)] and strong({"w": w["w"].lower()}):
                hits.append((w["s"], w["s"] + 0.3))
                ready = w["s"] + 1.1
    if captions and words and not covered(f, words):
        simple(ass, words, 1330)
    elif captions and words:
        def glow(a, b, x, y, px, sp, what, o, tags=""):
            for dx, color in ((o, "FF0048"), (-o, "00F0FF")):
                put(ass, a, b, x + dx, y, look(f, px, sp, color, 0.9, tags), what, 3)
            put(ass, a, b, x, y, look(f, px, sp, extra=tags), what, 4)
        for n, p in enumerate(ps):
            lead, big = lead_big(p["lines"][0])
            px = fit(f, said(lead) or "a", 66, 900, -0.04)
            for w, x in row(lead, f, px, -0.04):
                glow(w["s"], p["until"], x, 1168, px, -0.04, w["w"], 4)
            px = fit(f, said(big), 176, 930, space)
            t, rnd = big[0]["s"], random.Random(n)
            while t < p["until"] - 0.01:                                 # twelve new positions a second while it breaks
                hit = next(((a, b) for a, b in hits if a - 0.01 <= t < b - 0.01), None)
                nxt = min([a for a, _ in hits if a > t + 0.01] + [p["until"]])
                z = min(p["until"], t + 1 / 12, nxt) if hit else min(p["until"], nxt)
                k = 1 - (t - hit[0]) / (hit[1] - hit[0]) if hit else 0
                tags = f"\\fax{rnd.uniform(-0.14, 0.14) * k:.3f}" if k else ""
                glow(t, z, 540 + rnd.uniform(-25, 25) * (k > 0), 1215 + 0.48 * px, px, space, said(big), 4 + (28 * k if k else 0), tags)
                t = z
    on = r.summed([f"between(t,{a:.3f},{b:.3f})" for a, b in hits])
    part = [("0", 96, 7, 311, 160), ("1", 40, 13, 457, -50), ("2", 124, 5, 733, 160)]
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1070 if captions else H - 120, "pic"),
         "[pic]split=4[whole][s0][s1][s2]", f"[whole]chromashift=cbh=-22:crh=22:enable='{on}'[g0]"]
    for i, high, m, step, turn in part:                                  # strips of the picture jump sideways and change colour
        y = f"mod(floor(t*12)*{step}+{m * 90},{H - 200})"
        y = f"2*floor({y}/2)"
        g += [f"[s{i}]crop={W}:{high}:0:'{y}',hue=h={turn}:s=1.8:b=0.6[b{i}]",
              f"[g{i}][b{i}]overlay=x='(mod(floor(t*12)*{m * 37},260)-130)':y='{y}':enable='{on}'[g{int(i) + 1}]"]
    dark = f"0.65*clip((Y/{H}-0.52)/0.32,0,1)" if captions else "0"
    g += [f"color=c=black:s=2x{H}:r=30:d=0.03,format=rgba,geq=r=0:g=0:b=0:a='255*(1-(1-{dark})*(1-0.17*lt(mod(Y,6),2)))',scale={W}:{H}:flags=neighbor,format=yuva420p[lines]", "[g3][lines]overlay=0:0[base]"]
    return ";".join(g), []


BUILDERS = {"halfandhalf": _halfandhalf, "diagonalcut": _diagonalcut, "melt": _melt, "tornsplit": _tornsplit, "liquidchrome": _liquidchrome, "golddust": _golddust, "glitchcut": _glitchcut}
