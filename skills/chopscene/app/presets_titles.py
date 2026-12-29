"""Preset designs that show the clip's title the whole time, each in its own way, with captions that match.

Without a title they fall back to the full-screen video with the same captions. Loaded by presets.py."""
from __future__ import annotations

import math
from pathlib import Path

from . import render as r
from .presets import H, W, Face, cover, covered, face, look, phrases, places, simple
from .presets_captions import fade, fit, grow, key, pop, put, strong

GROUP = "With title"
PRESETS = [
    {"id": "hookcard", "name": "Hook Card", "tagline": "The title on white cards at the top, clean captions below."},
    {"id": "nativelabel", "name": "Native Label", "tagline": "Red and white labels, like text added in the app itself."},
    {"id": "hookbanner", "name": "Hook Banner", "tagline": "A loud title in white and yellow capitals slides in from both sides."},
    {"id": "headlinescript", "name": "Headline Script", "tagline": "A sunset header with a heavy headline and handwriting."},
    {"id": "storybars", "name": "Story Bars", "tagline": "Story progress bars and the title on top, big captions with a mint word."},
    {"id": "magazinecover", "name": "Magazine Cover", "tagline": "A fine frame and a large serif headline with one golden word."},
    {"id": "lowerthird", "name": "Studio Lower Third", "tagline": "A TV news banner with the title and a progress line."},
    {"id": "crossedtape", "name": "Crossed Tape", "tagline": "The title runs along two crossed tapes."},
    {"id": "deepfade", "name": "Deep Fade", "tagline": "The video melts into deep blue, with the title in large calm letters."},
    {"id": "questionsticker", "name": "Question Sticker", "tagline": "The title on a colourful sticker, the captions as its answer."},
]
for _p in PRESETS:
    _p["group"] = GROUP
# how high the video starts in the designs with a header above it (only while there is a title), and how high it is
HEADER = {"hookcard": (420, 1500), "nativelabel": (360, 1560), "hookbanner": (420, 1500), "headlinescript": (480, 1440), "storybars": (180, 1740), "deepfade": (0, 1300)}
SHAPES = {k: (W, h) for k, (_, h) in HEADER.items()}


# --------------------------------------------------------------------------- #
# tools
# --------------------------------------------------------------------------- #
def veil(stops: list[tuple], src: str, out: str) -> str:
    """Colour over the picture that changes from top to bottom. `stops` = (y, red, green, blue, how dense from 0 to 1), from
    top to bottom. It is one still picture, worked out once."""
    def line(i: int, scale: int = 1) -> str:
        e = f"{stops[-1][i] * scale:.4g}"
        for a, b in reversed(list(zip(stops, stops[1:]))):
            e = f"if(lt(Y,{b[0]}),{a[i] * scale:.4g}+({(b[i] - a[i]) * scale:.4g})*(Y-{a[0]})/{b[0] - a[0]},{e})"
        return f"if(lt(Y,{stops[0][0]}),{stops[0][i] * scale:.4g},{e})"
    return (f"color=c=black:s=2x{H}:r=30:d=0.03,format=rgba,geq=r='{line(1)}':g='{line(2)}':b='{line(3)}':a='{line(4, 255)}',"
            f"scale={W}:{H}:flags=neighbor,format=yuva420p[{out}v];[{src}][{out}v]overlay=0:0[{out}]")


def wrap(title: str, f: Face, px: float, space: float, width: float, most: int, least: int = 1) -> tuple[list[str], float]:
    """A title as at most `most` lines of about the same width, and the letter size at which they fit."""
    ws = title.split()
    room = max(f.width(w, 1, space) for w in ws)
    one = f.width(title, 1, space)
    for n in range(min(least, len(ws)), most + 1):
        size = min(px, width / room, width * n / one * (0.97 if n > 1 else 1))
        if size >= px * 0.98 or n >= min(most, len(ws)):
            break
    best = None
    for k in range(40):                                             # shrink until the lines work out
        s = size * 0.97 ** k
        limit = width / s
        costs: list[tuple] = [(0.0, 0, 0)]
        for z in range(1, len(ws) + 1):
            tries = [(costs[a][0] + (1 - w / limit) ** 2, a, costs[a][2] + 1) for a in range(z) if (w := f.width(" ".join(ws[a:z]), 1, space)) <= limit * 1.0001 and costs[a][2] < most]
            costs.append(min(tries) if tries else (9e9, 0, 99))
        if costs[-1][0] < 9e9:
            best, size = costs, s
            break
    if not best:
        return [title], width / one
    lines, z = [], len(ws)
    while z:
        a = best[z][1]
        lines.append(" ".join(ws[a:z]))
        z = a
    return lines[::-1], size


def caps(ass, words, f: Face, px: float, space: float, y: float, *, line: float = 1.2, lines: int = 1, left: float | None = None, width: float = 900, most: int = 6,
         wait: float | None = None, now: str | None = None, color: str = "FFFFFF", glow: tuple = (10, 0.85, 4), edge: float = 0, soft: int = 0, whole: bool = False,
         top: bool = False) -> None:
    """Captions around height `y` (or from `y` down with `top`). `wait` = how visible words are before they are spoken (None = not
    at all), `now` = the colour of the spoken word, `edge` = a black outline, `soft` = words fade in, `whole` = the phrase comes at once."""
    for p in phrases(words, f, px, space, width=width, lines=lines, most=most):
        size = p["px"]
        begin = y if top else y - len(p["lines"]) * line * size / 2
        for w, x, ty, wide, until in places(p, f, space, top=begin, line=line, left=left):
            cx, cy, s = x + wide / 2, ty + (f.up + f.down) * size / 2, p["s"] if whole else w["s"]
            border = f"\\bord{edge * size / px:.1f}\\3c&H000000&" if edge else ""
            if glow:
                put(ass, s if wait is None else p["s"], p["until"], cx, cy + glow[2], look(f, size, space, "000000", glow[1], f"\\blur{glow[0]}"), w["w"], 1)
            if wait is not None and not whole:
                put(ass, p["s"], s, cx, cy, look(f, size, space, color, wait) + border + (f"\\3a&H{round(255 * (1 - wait)):02X}&" if edge else ""), w["w"])
            if now and not whole:
                put(ass, s, until, cx, cy, look(f, size, space, now) + border, w["w"], 4)
                s = until
            put(ass, s, p["until"], cx, cy, look(f, size, space, color, extra=fade(soft) if soft else "") + border, w["w"], move=(0, 14, soft) if soft else None)


def shape(ass, start: float, end: float, x: float, y: float, w: float, h: float, color: str, *, corner: float = 0, alpha: float = 1.0, layer: int = 2, tags: str = "",
          round_top: bool = True, round_bottom: bool = True) -> None:
    """A rectangle with round corners whose top left corner is at x, y."""
    a, b = corner if round_top else 0, corner if round_bottom else 0
    k = 0.4477                                                         # the bend that makes a quarter of a circle
    pen = (f"m {a:.1f} 0 l {w - a:.1f} 0 b {w - a * k:.1f} 0 {w:.1f} {a * k:.1f} {w:.1f} {a:.1f} l {w:.1f} {h - b:.1f} b {w:.1f} {h - b * k:.1f} {w - b * k:.1f} {h:.1f} {w - b:.1f} {h:.1f} "
           f"l {b:.1f} {h:.1f} b {b * k:.1f} {h:.1f} 0 {h - b * k:.1f} 0 {h - b:.1f} l 0 {a:.1f} b 0 {a * k:.1f} {a * k:.1f} 0 {a:.1f} 0")
    where = "" if "\\move" in tags or "\\pos" in tags else f"\\pos({x:.1f},{y:.1f})"
    ass.add(start, end, f"{{\\an7{where}\\bord0\\shad0\\1c&H{color[4:6]}{color[2:4]}{color[0:2]}&\\1a&H{round(255 * (1 - alpha)):02X}&{tags}\\p1}}{pen}", layer=layer)


def card(ass, dur: float, cx: float, cy: float, w: float, h: float, back: str, f: Face, px: float, space: float, ink: str, what: str, corner: float, delay: float = 0.0) -> None:
    """One line of text on a card that pops up."""
    move = f"\\move({cx - 0.3 * w / 2:.1f},{cy - 0.3 * h / 2:.1f},{cx - w / 2:.1f},{cy - h / 2:.1f},0,200)" + "\\fscx30\\fscy30\\t(0,200,0.6,\\fscx100\\fscy100)"
    shape(ass, delay, dur, 0, 0, w, h, back, corner=corner, tags=move, layer=5)
    put(ass, delay, dur, cx, cy - 0.03 * px, look(f, px, space, ink, extra="\\fscx30\\fscy30\\t(0,200,0.6,\\fscx100\\fscy100)"), what, 6)


def plain_title(ass, title: str, dur: float, y: int) -> None:
    """A title in writing that the design's font does not have."""
    ass.add(0, dur, r._tags(5, 540, y, "Arial", 72, outline=4, extra="\\fe-1\\fad(200,0)") + r._wrap_title(title, 26), layer=6)


def design(name: str, titles, title_font: str, captions_at: tuple, draw, font: str, *, stops, plain: list, keep: int, title_y: int, grade: str = "", back: str = "black", upper: bool = False, over=None):
    """A builder. `titles(ass, title, dur, captions)` draws the title, `draw(ass, words, dur, title)` the captions; `stops` is the colour over the
    picture with a title, `plain` without one; `over` = more pictures on top when there is a title; `captions_at` = where simple captions go and `keep` where a slide that is shown whole ends."""
    def build(ass, words, title, dur, info, captions):
        title = " ".join(r._esc(title).split())
        title = title.upper() if upper else title
        if title:
            titles(ass, title, dur, captions) if face(title_font).has(title) else plain_title(ass, title, dur, title_y)
        if captions and words:
            simple(ass, words, captions_at[0], captions_at[1]) if not covered(face(font), words) else draw(ass, words, dur, title)
        top, high = HEADER.get(name, (0, H)) if title else (0, H)
        above = 60 if top else 120
        g = [r.SRC, *r._picture(info, cover(info, W, high) if high != H else r._cover_crop(info), W, high, above, min(keep, H - 120) - top if captions or not top else high - 120, "pic")]
        g.append((f"[pic]{grade or 'null'}" + (f",pad={W}:{H}:0:{top}:{back}" if high != H else "")) + "[full]")
        look_over = stops if title else plain if captions else None
        more, inputs = over("under") if over and title and face(title_font).has(title) else ([], [])
        g.append(veil(look_over, "full", "under" if more else "base") if look_over else "[full]null[base]")
        return ";".join(g + more), inputs
    return build


K = (0, 0, 0)


# --------------------------------------------------------------------------- #
# the designs
# --------------------------------------------------------------------------- #
def _hookcard_title(ass, title, dur, captions):
    f = face("Inter-ExtraBold")
    lines, px = wrap(title, f, 64, -0.035, 860, 4)
    step = 1.5 * px
    y = 300 - step * (len(lines) - 1) / 2
    for i, what in enumerate(lines):
        w = f.width(what, px, -0.035) + 0.84 * px
        for layer, dy, color, tags in ((4, 10, "000000", "\\1a&H90&\\blur12"), (5, 0, "FFFFFF", "")):
            shape(ass, 0, dur, 540 - w / 2, y - 0.79 * px + dy, w, 1.58 * px, color, corner=0.32 * px, layer=layer, tags=tags + "\\fad(120,0)")
        put(ass, 0, dur, 540, y - 0.02 * px, look(f, px, -0.035, "0C0C0E", extra="\\fad(120,0)"), what, 6)
        y += step


def _nativelabel_title(ass, title, dur, captions):
    f = face("TikTokSans-ExtraBold")
    lines, px = wrap(title, f, 68, -0.02, 880, 4, least=2)
    step = 1.6 * px
    y = 275 - step * (len(lines) - 1) / 2
    for i, what in enumerate(lines):
        card(ass, dur, 540, y, f.width(what, px, -0.02) + 0.8 * px, 1.55 * px, "FFFFFF" if i else "FF2D55", f, px, -0.02, "111111" if i else "FFFFFF", what, 0.24 * px, 0.25 * min(i, 2))
        y += step


def _hookbanner_title(ass, title, dur, captions):
    f = face("Montserrat-Black")
    lines, px = wrap(title, f, 88, -0.045, 960, 4, least=2)
    y = 300 - 1.1 * px * (len(lines) - 1) / 2
    for i, what in enumerate(lines):
        put(ass, 0.1 * i, dur, 540, y, look(f, px, -0.045, "FFDF1B" if i else "FFFFFF", extra="\\fad(200,0)"), what, 5, move=(-420 if i % 2 == 0 else 420, 0, 240))
        y += 1.1 * px


def _headlinescript_title(ass, title, dur, captions):
    f, g = face("AbrilFatface-Regular"), face("Yellowtail-Regular")
    ws, best = title.split(), None
    main = key([{"w": w} for w in ws])                              # the word that matters most belongs in the heavy letters
    for cut in range(1, len(ws) + 1):                                # the heavy part first, the handwriting last
        big, small = " ".join(ws[:cut]), " ".join(ws[cut:])
        lines, px = wrap(big, f, 220, -0.045, 940, 2)
        px = min(px, 300 / len(lines))
        sp = fit(g, small, 140, 860, 0) if small and g.has(small) else 0
        if small and not sp:
            continue
        cost = (0 if main < cut else 0.9) + abs(math.log(px / 190)) + (abs(math.log(sp / 120)) if small else 0.55) + 0.3 * (len(lines) - 1)
        if best is None or cost < best[0]:
            best = (cost, lines, px, small, sp)
    _, lines, px, small, sp = best
    rise = 0.05 * g.width(small, sp, 0) * max(0, 1 - px / 160) if small else 0      # the slanted line must not touch small heavy letters
    high = len(lines) * 0.92 * px + (0.75 * sp if small else 0) + rise
    y = 285 - high / 2 + 0.46 * px
    for i, what in enumerate(lines):
        put(ass, 0, dur, 540, y, look(f, px, -0.045, "7D1406", extra="\\fad(300,0)"), what, 5, move=(0, 100, 380))
        y += 0.92 * px
    if small:
        y += 0.375 * sp - 0.46 * px + 0.06 * px + rise
        for layer, dy, color, more in ((6, 4, "781E00", "\\blur8\\1a&H60&"), (7, 0, "FFFFFF", "")):
            put(ass, 0.35, dur, 540, y + dy, look(g, sp, 0, color, extra=f"{more}\\frz5\\clip(0,0,60,700)\\t(0,900,\\clip(0,0,{W},700))"), small, layer)


def _storybars_title(ass, title, dur, captions):
    f, n, gap = face("Manrope-Bold"), 5, 12
    w = (960 - gap * (n - 1)) / n
    for i in range(n):
        x = 60 + i * (w + gap)
        shape(ass, 0, dur, x, 150, w, 9, "FFFFFF", corner=4.5, alpha=0.32, layer=5)
        a, b = dur * i / n, dur * (i + 1) / n
        shape(ass, a, dur, x, 150, w, 9, "FFFFFF", corner=4.5, layer=6, tags=f"\\fscx1\\t(0,{(b - a) * 1000:.0f},\\fscx100)")
    lines, px = wrap(title, f, 50, -0.03, 940, 2)
    y = 218
    for what in lines:
        put(ass, 0, dur, 60, y + 3, look(f, px, -0.03, "000000", 0.7, "\\blur8"), what, 5, an=4)
        put(ass, 0, dur, 60, y, look(f, px, -0.03), what, 6, an=4)
        y += 1.2 * px


def _magazine_title(ass, title, dur, captions):
    f, g = face("BodoniModa-Regular"), face("BodoniModa-Italic")
    for x, y, w, h in ((44, 44, 992, 2), (44, 1874, 992, 2), (44, 46, 2, 1828), (1034, 46, 2, 1828)):
        shape(ass, 0, dur, x, y, w, h, "FFFFFF", alpha=0.45, layer=3)
    lines, px = wrap(title, f, 128, -0.035, 890, 4)
    ws = [{"w": w} for w in title.split()]
    main = key(ws) if len(ws) > 1 and any(strong(w) for w in ws) and g.has(title) else -1
    y, i = 1400 - 0.98 * px * (len(lines) - 0.5), 0
    for k, what in enumerate(lines):
        x = 88.0
        for w in what.split():
            h = g if i == main else f
            put(ass, 0.14 * k, dur, x, y, look(h, px, -0.035, "F0D9B5" if i == main else "FFFFFF", extra=fade(420)), w, 5, move=(0, 40, 480), an=4)
            x += h.width(w, px, -0.035) + max(0.2 * px, f.width(" ", px, -0.035))
            i += 1
        y += 0.98 * px
    shape(ass, 0, dur, 92, 1436, 880, 2, "FFFFFF", alpha=0.6, layer=4, tags="\\fscx1\\t(0,900,0.5,\\fscx100)")


def _lowerthird_title(ass, title, dur, captions):
    f = face("BarlowCondensed-Bold")
    lines, px = wrap(title, f, 66, 0.01, 770, 3)
    high = len(lines) * 1.12 * px + 54
    wipe = f"\\clip(0,0,80,{H})\\t(0,420,0.5,\\clip(0,0,960,{H}))"
    shape(ass, 0, dur, 80, 1365, 18, high, "FF3B30", layer=5, tags=wipe)
    shape(ass, 0, dur, 98, 1365, 842, high, "0B1F4B", layer=4, tags=wipe)
    for i, what in enumerate(lines):
        put(ass, 0.1, dur, 138, 1365 + 27 + (i + 0.5) * 1.12 * px, look(f, px, 0.01, extra=wipe), what, 6, move=(-60, 0, 450), an=4)
    shape(ass, 0.1, dur, 98, 1365 + high, 842, 10, "1A3A80", layer=4, tags="\\fad(300,0)")
    shape(ass, 0, dur, 98, 1365 + high, 842, 10, "FFFFFF", layer=5, tags=f"\\fscx0\\t(0,{dur * 1000:.0f},\\fscx100)")


TAPES = (("tapewhite", 9, 1, 0.0), ("tapeyellow", -7, -1, 0.12))         # picture, slant, direction, when it shoots in


def _crossedtape_title(ass, title, dur, captions):
    f, px, speed = face("Anton-Regular"), 72, 66
    unit = f"{title}   \u2022   "
    long = f.width(unit, px, 0.01)
    while long < 500:
        unit, long = unit * 2, long * 2
    text = unit * (math.ceil(1500 / long) + 1)
    lines = [(math.cos(math.radians(turn)), math.sin(math.radians(turn))) for _, turn, _, _ in TAPES]
    c, s = lines[1]
    top = [(540 + d * c - off * s, 1356 + d * s + off * c) for d, off in ((-720, -58), (720, -58), (720, 58), (-720, 58))]
    under = "\\iclip(m " + " l ".join(f"{x:.0f} {y:.0f}" for x, y in top) + ")"          # the white tape's words go below the yellow tape
    for (_, turn, way, start), (c, s), hide in zip(TAPES, lines, (under, "")):
        lap, t, first = long / speed, start + 0.3, True              # one lap moves the text by one title, then it starts again unseen
        while t < dur:
            x0, x1 = (-760 - long, -760) if way > 0 else (-760, -760 - long)
            ass.add(t, min(dur, t + lap), f"{{\\an4\\move({540 + x0 * c:.1f},{1356 + x0 * s:.1f},{540 + x1 * c:.1f},{1356 + x1 * s:.1f},0,{lap * 1000:.0f}){look(f, px, 0.01, '111111')}\\frz{-turn}{hide}"
                    + ("\\fad(160,0)" if first else "") + "}" + text.replace("  ", "\\h\\h"), layer=5)
            t, first = t + lap, False


def _tapes(before: str) -> tuple[list[str], list[list[str]]]:
    """The two tapes shoot in from the sides. They are pictures: drawing them as shapes takes three times as long."""
    g, inputs = [], []
    for i, (name, turn, way, start) in enumerate(TAPES, 1):
        x = f"{-way * W}*pow(1-clip((t-{start})/0.4,0,1),3)"
        g += [f"[{i}:v]format=yuva420p,loop=-1:1,setpts=N/30/TB,setsar=1,fps=30[{name}]",
              f"[{before}][{name}]overlay=x='{x}':y='1116+({x})*{math.tan(math.radians(turn)):.4f}':shortest=1[on{i}]"]
        inputs.append(["-i", str(Path(__file__).resolve().parent.parent / "frames" / f"{name}.webp")])
        before = f"on{i}"
    return [*g, f"[{before}]null[base]"], inputs


def _deepfade_title(ass, title, dur, captions):
    f = face("Manrope-Bold")
    lines, px = wrap(title, f, 104, -0.05, 900, 4)
    y = 1330 - 1.06 * px * (len(lines) - 0.5)
    for i, what in enumerate(lines):
        put(ass, 0.12 * i, dur, 80, y, look(f, px, -0.05, extra=fade(420)), what, 5, move=(0, 40, 480), an=4)
        y += 1.06 * px


TILT = math.radians(2.5)


def _tilted(x: float, y: float, cx: float = 540, cy: float = 1350) -> tuple[float, float]:
    dx, dy = x - cx, y - cy
    return cx + dx * math.cos(TILT) + dy * math.sin(TILT), cy - dx * math.sin(TILT) + dy * math.cos(TILT)


def _sticker_part(ass, start: float, end: float, x0: float, y0: float, x1: float, y1: float, color: str, corners: str, layer: int, tags: str = "") -> None:
    """A piece of the tilted sticker; `corners` names the round ones: a b on top, c d below (d is on the left)."""
    c, out = 52, []
    pts = [(x0, y0, "a"), (x1, y0, "b"), (x1, y1, "c"), (x0, y1, "d")]
    for i, (x, y, n) in enumerate(pts):
        if n not in corners:
            out.append(("m" if not out else "l", [(x, y)]))
            continue
        px, py = pts[i - 1][:2]
        nx, ny = pts[(i + 1) % 4][:2]
        def near(qx, qy, x=x, y=y):
            d = math.hypot(qx - x, qy - y) or 1
            k = min(c, d) / d
            return x + (qx - x) * k, y + (qy - y) * k
        out.append(("m" if not out else "l", [near(px, py)]))
        out.append(("b", [(x, y), (x, y), near(nx, ny)]))
    pen = " ".join(f"{k} " + " ".join("{:.1f} {:.1f}".format(*_tilted(*p)) for p in ps) for k, ps in out)
    ass.add(start, end, f"{{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H{color[4:6]}{color[2:4]}{color[0:2]}&{tags}\\p1}}{pen}", layer=layer)


def _sticker(title: str) -> tuple[list[str], float, float, float]:
    """The title's lines and size, and where the coloured and the white part of the sticker start."""
    f = face("Inter-ExtraBold")
    if not title or not f.has(title):
        return [], 0, 1250, 1250
    lines, px = wrap(title, f, 58, -0.04, 780, 3)
    return lines, px, 1290 - 84 - len(lines) * 1.16 * px, 1290


def _questionsticker_title(ass, title, dur, captions):
    f = face("Inter-ExtraBold")
    lines, px, top, white = _sticker(title)
    end = white + 168 if captions else white
    show = "\\fad(180,0)"
    _sticker_part(ass, 0, dur, 110, top + 24, 970, end + 24, "000000", "abcd", 2, "\\1a&H80&\\blur26" + show)
    stops = [(0, (122, 44, 255)), (0.55, (255, 47, 125)), (1, (255, 154, 61))]
    n = 36
    for i in range(n):                                               # the colours run from violet over pink to orange
        k = i / (n - 1)
        a, b = (stops[0], stops[1]) if k < stops[1][0] else (stops[1], stops[2])
        q = (k - a[0]) / (b[0] - a[0])
        c = "".join(f"{round(u + (v - u) * q):02X}" for u, v in zip(a[1], b[1]))
        x0, x1 = 110 + 52 + (860 - 104) * i / n, 110 + 52 + (860 - 104) * (i + 1) / n + 2
        which = ("ad" if not captions else "a") if i == 0 else ("bc" if not captions else "b") if i == n - 1 else ""
        _sticker_part(ass, 0, dur, 110 if i == 0 else x0, top, 970 if i == n - 1 else x1, white + (2 if captions else 0), c, which, 3, show)
    for i, what in enumerate(lines):
        x, y = _tilted(540, top + 42 + (i + 0.5) * 1.16 * px)
        put(ass, 0, dur, x, y, look(f, px, -0.04, extra="\\frz2.5" + show), what, 6)


def _questionsticker_caps(ass, words, dur, title):
    f, space = face("Inter-Bold"), -0.04
    _, _, _, white = _sticker(title)
    mine = title and white == 1290
    if not mine:
        _sticker_part(ass, 0, dur, 110, white + 24, 970, white + 192, "000000", "abcd", 2, "\\1a&H80&\\blur26")
    _sticker_part(ass, 0, dur, 110, white, 970, white + 168, "FFFFFF", "cd" if mine else "abcd", 4, "\\fad(180,0)")
    for p in phrases(words, f, 62, space, width=770, most=6):
        for w, x, y, wide, _ in places(p, f, space, top=white + 82 - 0.6 * p["px"], line=1.2):
            cx, cy = _tilted(x + wide / 2, y + (f.up + f.down) * p["px"] / 2)
            put(ass, p["s"], w["s"], cx, cy, look(f, p["px"], space, "C2C2CC", extra="\\frz2.5"), w["w"], 6)
            put(ass, w["s"], p["until"], cx, cy, look(f, p["px"], space, "17171C", extra="\\frz2.5"), w["w"], 6)


def _c(font: str, px: float, space: float, y: float, **kw):
    return lambda ass, words, dur, title: caps(ass, words, face(font), px, space, y, **kw)


def down(start: float, alpha: float, color: tuple = K, first: list | None = None) -> list:
    """Stops: `first` (a header), then darker from `start` (a part of the height) down to `alpha` a third further."""
    return (first or []) + [(round(start * H), *color, 0), (round(min(1.0, start + 0.32) * H), *color, alpha)]


def header(y: int, soft: int, color: tuple = K) -> list:
    """Stops: the header above `y` is solid and melts into the video below it."""
    return [(y + 4, *color, 1), (y + soft, *color, 0)]


BUILDERS = {
    "hookcard": design("hookcard", _hookcard_title, "Inter-ExtraBold", (1440, 78), _c("Inter-ExtraBold", 80, -0.035, 1440), "Inter-ExtraBold",
                       stops=down(0.56, 0.8, first=header(420, 150)), plain=down(0.56, 0.8), keep=1370, title_y=300),
    "nativelabel": design("nativelabel", _nativelabel_title, "TikTokSans-ExtraBold", (1380, 78), _c("TikTokSans-ExtraBold", 80, -0.015, 1385, lines=2, most=8, edge=6, glow=(), whole=True),
                          "TikTokSans-ExtraBold", stops=down(0.62, 0.6, first=header(360, 130)), plain=down(0.62, 0.6), keep=1270, title_y=275),
    "hookbanner": design("hookbanner", _hookbanner_title, "Montserrat-Black", (1420, 78), _c("Montserrat-Black", 72, -0.035, 1425, lines=2, most=8, edge=6, glow=(), wait=0.4), "Montserrat-Black",
                         stops=down(0.62, 0.7, first=header(420, 130)), plain=down(0.62, 0.7), keep=1310, title_y=300, upper=True),
    "headlinescript": design("headlinescript", _headlinescript_title, "AbrilFatface-Regular", (1460, 72), _c("DMSans-SemiBold", 68, -0.025, 1460), "DMSans-SemiBold",
                             stops=[(0, 255, 231, 168, 1), (220, 255, 198, 122, 1), (395, 217, 88, 42, 1), (520, 58, 15, 18, 0.92), (660, 4, 3, 3, 0), (1230, 0, 0, 0, 0), (1850, 0, 0, 0, 0.75)],
                             plain=down(0.64, 0.75), keep=1400, title_y=250),
    "storybars": design("storybars", _storybars_title, "Manrope-Bold", (1340, 84), _c("Manrope-ExtraBold", 108, -0.06, 1338, line=1.06, lines=2, left=70, width=930, wait=0.4, now="7DFFB2"),
                        "Manrope-ExtraBold", stops=down(0.46, 0.85, first=[(150, *K, 0.96), (330, *K, 0)]), plain=down(0.46, 0.85), keep=1200, title_y=250),
    "magazinecover": design("magazinecover", _magazine_title, "BodoniModa-Regular", (1520, 62), _c("DMSans-Medium", 56, 0, 1505, left=92, width=860, soft=280, glow=()), "DMSans-Medium",
                            stops=[(0, *K, 0.1), (768, *K, 0.1), (1460, *K, 0.9)], plain=down(0.55, 0.85), keep=960, title_y=1250, grade="eq=contrast=1.04:saturation=0.85"),
    "lowerthird": design("lowerthird", _lowerthird_title, "BarlowCondensed-Bold", (1240, 84), _c("Barlow-Bold", 88, -0.025, 1240, line=1.12, lines=2, left=80, width=900, most=7), "Barlow-Bold",
                         stops=down(0.48, 0.9, (2, 8, 26)), plain=down(0.48, 0.9, (2, 8, 26)), keep=1110, title_y=1450, upper=True),
    "crossedtape": design("crossedtape", _crossedtape_title, "Anton-Regular", (1090, 82), _c("Archivo-ExtraBold", 86, -0.03, 1085), "Archivo-ExtraBold",
                          stops=down(0.48, 0.65), plain=down(0.48, 0.65), keep=1010, title_y=1356, upper=True, over=_tapes),
    "deepfade": design("deepfade", _deepfade_title, "Manrope-Bold", (1440, 68), _c("Manrope-SemiBold", 66, -0.02, 1425, left=84, width=900, soft=250, glow=(), color="BCD0FF"), "Manrope-SemiBold",
                       stops=[(560, 10, 28, 255, 0), (1190, 9, 24, 200, 0.96), (1290, 9, 23, 192, 1), (1920, 10, 20, 170, 1)], plain=[(900, 10, 28, 255, 0), (1500, 10, 22, 184, 0.95)],
                       keep=900, title_y=1200, back="0x0917C0"),
    "questionsticker": design("questionsticker", _questionsticker_title, "Inter-ExtraBold", (1374, 62), _questionsticker_caps, "Inter-Bold",
                              stops=down(0.5, 0.6), plain=down(0.5, 0.6), keep=1130, title_y=1200),
}
