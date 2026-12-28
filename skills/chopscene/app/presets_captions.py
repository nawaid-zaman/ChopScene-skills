"""Preset designs that are all about the words: the video fills the screen and only the captions differ. No title.

Loaded by presets.py, which has the tools used here."""
from __future__ import annotations

import math

from . import render as r
from .presets import H, W, Face, covered, face, look, phrases, places, shade, simple, text

GROUP = "Captions"
PRESETS = [
    {"id": "quietluxe", "name": "Quiet Luxe", "tagline": "Small, calm words that end in one large elegant serif word. No title."},
    {"id": "movingbox", "name": "Moving Box", "tagline": "A violet box glides from word to word. No title."},
    {"id": "limeimpact", "name": "Lime Impact", "tagline": "Tall capitals punch in, the spoken word in lime. No title."},
    {"id": "typestack", "name": "Type Stack", "tagline": "Wide capitals stacked edge to edge, the key line in orange. No title."},
    {"id": "karaokeglow", "name": "Karaoke Glow", "tagline": "Words light up with a warm glow as they are spoken. No title."},
    {"id": "lyrics", "name": "Lyrics", "tagline": "Lines scroll up like in a music app. No title."},
    {"id": "stickerpop", "name": "Sticker Pop", "tagline": "Bouncy, tilted sticker letters in pink and violet. No title."},
    {"id": "bigword", "name": "Big Word", "tagline": "One huge word at a time, right as it is spoken. No title."},
    {"id": "tinytype", "name": "Tiny Type", "tagline": "Small quiet words on a teal and orange film look. No title."},
    {"id": "wordpile", "name": "Word Pile", "tagline": "Words drop in at different sizes, the key word huge and yellow. No title."},
    {"id": "redword", "name": "Red Word", "tagline": "A thin serif line, then the last words hit in big red capitals. No title."},
    {"id": "monoserif", "name": "Mono Serif", "tagline": "Black and white film with a large flowing italic word. No title."},
    {"id": "spreadwords", "name": "Spread Words", "tagline": "Words appear left, middle and right, out of a blur. No title."},
    {"id": "monochips", "name": "Mono Chips", "tagline": "Every word on its own dark key, the spoken one turns white. No title."},
]
for _p in PRESETS:
    _p["group"] = GROUP
NO_TITLE = {p["id"] for p in PRESETS}
SMALL = set("a an and are as at be been but by can did do does for from get got had has have he her here him his how i if in into is it its just "
            "like me my no not now of off on one or our out she so than that the their them then there they this to too up us was we were what "
            "when where which who will with would you your you're it's i'm they're we're don't that's kind really very".split())


# --------------------------------------------------------------------------- #
# tools
# --------------------------------------------------------------------------- #
def fit(f: Face, what: str, most: float, width: float, space: float) -> float:
    """The largest letter size up to `most` at which `what` is not wider than `width`."""
    return min(most, width / max(0.01, f.width(what, 1, space)))


def strong(w: dict) -> bool:
    """Not a filler word such as "and" or "you're"."""
    return w["w"].lower().replace("\u2019", "'").strip("?!") not in SMALL


def key(ws: list[dict]) -> int:
    """The word that matters most in a phrase: the longest one that is not a filler word."""
    return max(range(len(ws)), key=lambda i: (strong(ws[i]), len(ws[i]["w"]), i))


def lead_big(ws: list[dict]) -> tuple[list[dict], list[dict]]:
    """A phrase as a small beginning and its last word, or its last two when the last one is very short."""
    n = 1 if len(ws) < 3 or len(ws[-1]["w"]) > 3 else 2
    return ws[:-n], ws[-n:]


def said(ws: list[dict]) -> str:
    return " ".join(w["w"] for w in ws)


def row(ws: list[dict], f: Face, px: float, space: float, left: float | None = None):
    """(word, x of its middle) for one line, centred or from `left`."""
    gap = max(f.width(" ", px, space), 0.26 * px)
    wides = [f.width(w["w"], px, space) for w in ws]
    x = left if left is not None else (W - sum(wides) - gap * (len(ws) - 1)) / 2
    for w, wide in zip(ws, wides):
        yield w, x + wide / 2
        x += wide + gap


def put(ass, start: float, end: float, x: float, y: float, tags: str, what: str, layer: int = 3, *, move: tuple | None = None, an: int = 5) -> None:
    """Text with its middle at x, y. `move` = (dx, dy, ms): it comes from there."""
    if end - start < 0.02:
        return
    where = f"\\move({x + move[0]:.1f},{y + move[1]:.1f},{x:.1f},{y:.1f},0,{move[2]})" if move else f"\\pos({x:.1f},{y:.1f})"
    ass.add(start, end, f"{{\\an{an}{where}{tags}}}{what}", layer=layer)


def fade(ms: int, alpha: float = 1.0, start: float = 0.0) -> str:
    return f"\\1a&H{round(255 * (1 - start)):02X}&\\t(0,{ms},0.6,\\1a&H{round(255 * (1 - alpha)):02X}&)"


def grow(start: int, ms: int, more: str = "") -> str:
    """From `start` % to its real size."""
    return f"\\fscx{start}\\fscy{start}\\t(0,{ms},0.5,\\fscx100\\fscy100{more})"


def pop(start: int, ms: int) -> str:
    """From `start` % to its real size, a little too far on the way."""
    return f"\\fscx{start}\\fscy{start}\\t(0,{ms * 6 // 10},\\fscx110\\fscy110)\\t({ms * 6 // 10},{ms},\\fscx100\\fscy100)"


def design(draw, font: str, y: int, keep: int, *, dark: tuple = (), grade: str = "", after: str = ""):
    """A builder for a design that fills the screen: `draw(ass, words, dur)` writes the captions around height `y`, `keep` is
    where the captions begin (a slide that is shown whole ends there), `dark` = arguments for `shade`."""
    def build(ass, words, title, dur, info, captions):
        if captions and words:
            simple(ass, words, y) if not covered(face(font), words) else draw(ass, words, dur)
        g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, keep if captions else H - 120, "pic")]
        g.append(f"[pic]{grade or 'null'}[graded]")
        g.append(shade(*dark[:2], "graded", "dark", *dark[2:]) if captions and dark else "[graded]null[dark]")
        g.append(f"[dark]{after or 'null'}[base]" if not after.startswith("[") else after)
        return ";".join(g), []
    return build


# --------------------------------------------------------------------------- #
# the designs
# --------------------------------------------------------------------------- #
def _quietluxe(ass, words, dur):
    f, g = face("DMSans-Medium"), face("InstrumentSerif-Italic")
    cream = "F6F1E7"
    for p in phrases(words, f, 66, -0.01, width=1150, most=7):
        lead, big = lead_big(p["lines"][0])
        px = fit(f, said(lead) or "a", 66, 900, -0.01)
        for w, x in row(lead, f, px, -0.01):
            put(ass, p["s"], p["until"], x, 1196, look(f, px, -0.01, "000000", 0.55, "\\blur10"), w["w"], 1)
            put(ass, w["s"], p["until"], x, 1193, look(f, px, -0.01, cream, extra=fade(350)), w["w"], move=(0, 14, 300))
        px = fit(g, said(big), 230, 940, -0.02)
        put(ass, big[0]["s"], p["until"], 540, 1335, look(g, px, -0.02, cream, extra="\\blur8\\t(0,400,0.6,\\blur0)" + fade(420)), said(big), move=(0, 26, 380))


def _movingbox(ass, words, dur):
    f, space, line = face("Poppins-ExtraBold"), -0.02, 1.36
    for p in phrases(words, f, 96, space, width=900, lines=2):
        px, old = p["px"], None
        spots = list(places(p, f, space, top=1330 - len(p["lines"]) * line * px / 2, line=line))
        high = (f.up + f.down) * px
        for w, x, y, wide, until in spots:
            for start, end, alpha in ((p["s"], w["s"], 0.6), (w["s"], p["until"], 1.0)):
                if end > start:
                    text(ass, start, end, x, y, look(f, px, space, alpha=alpha), w["w"], 4)
            text(ass, p["s"], p["until"], x, y + 5, look(f, px, space, "000000", 0.6, "\\blur9"), w["w"], 1)
            bx, by, bw, bh = x - 0.2 * px, y + high / 2 - 0.63 * px, wide + 0.38 * px, 1.26 * px
            ox, oy, ow, oh = old or (bx, by, bw, bh)
            c = 26 * px / 96
            pen = (f"m {c:.0f} 0 l {bw - c:.0f} 0 b {bw:.0f} 0 {bw:.0f} 0 {bw:.0f} {c:.0f} l {bw:.0f} {bh - c:.0f} b {bw:.0f} {bh:.0f} {bw:.0f} {bh:.0f} {bw - c:.0f} {bh:.0f} "
                   f"l {c:.0f} {bh:.0f} b 0 {bh:.0f} 0 {bh:.0f} 0 {bh - c:.0f} l 0 {c:.0f} b 0 0 0 0 {c:.0f} 0")
            for layer, dy, more in ((2, 14, "\\1a&H78&\\blur16"), (3, 0, "")):
                ass.add(w["s"], until, f"{{\\an7\\move({ox:.1f},{oy + dy:.1f},{bx:.1f},{by + dy:.1f},0,150)\\bord0\\shad0\\1c&HFF3B6D&{more}"
                                       f"\\fscx{100 * ow / bw:.1f}\\fscy{100 * oh / bh:.1f}\\t(0,150,\\fscx100\\fscy100)\\p1}}{pen}", layer=layer)
            old = (bx, by, bw, bh)


def _limeimpact(ass, words, dur):
    f, line = face("Anton-Regular"), 1.16
    for p in phrases(words, f, 160, 0, width=920, lines=2, most=7, upper=True):
        px = p["px"]
        for w, x, y, wide, until in places(p, f, 0, top=1310 - len(p["lines"]) * line * px / 2, line=line):
            cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
            put(ass, w["s"], p["until"], cx, cy + 9, look(f, px, 0, "000000", 0.75, "\\blur16"), w["w"], 1)
            put(ass, w["s"], until, cx, cy, look(f, px, 0, "C6FF1A", extra=grow(130, 120)), w["w"], 4)
            put(ass, until, p["until"], cx, cy, look(f, px), w["w"])


def stack(ws: list[dict], f: Face, space: float, width: float, most: float, rows: int = 3) -> list[tuple[list[dict], float]]:
    """Words as up to three lines that are each as wide as they can be: [(words, size), ...]."""
    n, best = len(ws), None
    for a in range(1, n + 1):
        for b in range(a, n + 1):
            parts = [x for x in (ws[:a], ws[a:b], ws[b:]) if x]
            if len(parts) > rows or (len(parts) == 1 and n > 2):
                continue
            sizes = [fit(f, said(x), most, width, space) for x in parts]
            cost = sum(abs(math.log(s / 170)) ** 1.5 for s in sizes) / len(sizes) + 0.35 * abs(len(parts) - min(rows, (n + 1) // 2))
            if best is None or cost < best[0]:
                best = (cost, list(zip(parts, sizes)))
    return best[1]


def _typestack(ass, words, dur):
    f, space = face("Archivo-Black"), -0.045
    for p in phrases(words, f, 100, space, width=1900, most=6, upper=True):
        ws = p["lines"][0]
        lines = stack(ws, f, space, 880, 250)
        k = min(1.0, 600 / sum(s * 0.84 for _, s in lines))
        main, y = ws[key(ws)], 1310 - sum(s * k * 0.84 for _, s in lines) / 2
        for part, size in lines:
            px = size * k
            cy = y + 0.42 * px
            box = f"\\clip(0,{y - 0.25 * px:.0f},{W},{y + 0.88 * px:.0f})"
            # the letters' box is higher than the capitals: its middle is not the middle of the letters
            dy = (f.up + f.down) * px / 2 - f.up * px + 0.35 * px
            put(ass, part[0]["s"], p["until"], 84, cy + dy, look(f, px, space, "FF5A2B" if main in part and len(lines) > 1 and strong(main) else "FFFFFF", extra=box), said(part), move=(0, px * 0.95, 200), an=4)
            y += px * 0.84


def _karaokeglow(ass, words, dur):
    f, space = face("PlusJakartaSans-Bold"), -0.03
    for p in phrases(words, f, 94, space, width=900, lines=2):
        for w, x, y, _, _ in places(p, f, space, top=1360 - len(p["lines"]) * 0.62 * p["px"], line=1.24):
            text(ass, p["s"], p["until"], x, y, look(f, p["px"], space, extra=f"\\1a&HA8&\\t({(w['s'] - p['s']) * 1000:.0f},{(w['s'] - p['s']) * 1000 + 180:.0f},\\1a&H00&)"), w["w"], 3)
            for size, alpha in ((22, 0.75), (7, 0.4)):
                text(ass, w["s"], p["until"], x, y, look(f, p["px"], space, "FFECC8", extra=f"\\blur{size}" + fade(200, alpha)), w["w"], 2)


def _lyrics(ass, words, dur):
    f, space, step, base = face("PlusJakartaSans-ExtraBold"), -0.035, 126, 1290
    ps = phrases(words, f, 88, space, width=900, most=6)

    def state(d: int) -> tuple[float, float, float]:             # how visible, how blurred, how big a line is `d` lines away
        a = abs(d)
        return max(0.0, min(1.0, 1.15 - a * 0.36)) * (0.6 if a else 1), min(5, a * 2.2), 100 if not a else 94
    for i, p in enumerate(ps):
        start = 0.0 if i == 0 else max(0.0, p["s"] - 0.12)
        end = ps[i + 1]["s"] - 0.12 if i + 1 < len(ps) else dur
        ms = min(380, max(60, int((end - start) * 1000)))
        for j in range(max(0, i - 2), min(len(ps), i + 4)):
            d, q = j - i, ps[j]
            a1, b1, s1 = state(d)
            a0, b0, s0 = state(d + 1) if i else state(d)
            go = f"\\move(80,{base + (d + (1 if i else 0)) * step},80,{base + d * step},0,{ms})"
            hexa = lambda a: f"{round(255 * (1 - a)):02X}"       # noqa: E731
            size = f"\\fscx{s0}\\fscy{s0}\\blur{b0:.1f}\\t(0,{ms},\\fscx{s1}\\fscy{s1}\\blur{b1:.1f})"
            if d:
                ass.add(start, end, f"{{\\an4{go}{look(f, q['px'], space)}\\1a&H{hexa(a0)}&{size}\\t(0,{ms},\\1a&H{hexa(a1)}&)}}{said(q['lines'][0])}", layer=2)
                continue
            parts = []
            for w in q["lines"][0]:                              # one line of text, in which every word lights up at its moment
                t = max(0, (w["s"] - start) * 1000)
                parts.append(f"{{\\1a&H{hexa(0.45)}&\\t({t:.0f},{t + 90:.0f},\\1a&H00&)}}{w['w']}")
            ass.add(start, end, f"{{\\an4{go}{look(f, q['px'], space)}{size}}}{' '.join(parts)}", layer=3)


def _stickerpop(ass, words, dur):
    f, space, line, tilt = face("BowlbyOne-Regular"), -0.01, 1.2, math.radians(4)
    for p in phrases(words, f, 112, space, width=860, lines=2, most=6, upper=True):
        px, ws = p["px"], [w for ln in p["lines"] for w in ln]
        main = ws[key(ws)]
        for w, x, y, wide, _ in places(p, f, space, top=1310 - len(p["lines"]) * line * px / 2, line=line):
            dx, dy = x + wide / 2 - 540, y + (f.up + f.down) * px / 2 - 1310
            cx, cy = 540 + dx * math.cos(tilt) + dy * math.sin(tilt), 1310 - dx * math.sin(tilt) + dy * math.cos(tilt)
            move = pop(30, 250) + "\\frz-14\\t(0,200,0.6,\\frz4)"
            edge = 17 * px / 112
            for layer, down, color, bord, more in ((1, 26, "000000", edge, "\\1a&H73&\\3a&H73&\\blur14"), (2, 12, "1B0B3A", edge, ""), (2, 6, "1B0B3A", edge, ""), (3, 0, "FFFFFF", edge, ""),
                                                   (4, 0, "5A2BFF" if w is main and len(ws) > 1 and strong(w) else "FF3D7F", 0, "")):
                c = f"&H{color[4:6]}{color[2:4]}{color[0:2]}&"
                put(ass, w["s"], p["until"], cx, cy + down, look(f, px, space, color) + f"\\bord{bord:.1f}\\3c{c}{more}{move}", w["w"], layer)


def _bigword(ass, words, dur):
    f, space = face("InterTight-Black"), -0.06
    for p in phrases(words, f, 100, space, width=1100, most=6):
        ws = p["lines"][0]
        main = ws[key(ws)]
        for i, w in enumerate(ws):
            end = ws[i + 1]["s"] if i + 1 < len(ws) else p["until"]
            what = w["w"].lower()
            px = fit(f, what, 240, 900, space)
            color = "FFE14A" if w is main and len(ws) > 1 and strong(w) else "FFFFFF"
            put(ass, w["s"], end, 540, 1318, look(f, px, space, "000000", 0.65, "\\blur20"), what, 1)
            for far, alpha, blur in ((190, 0.2, 18), (90, 0.4, 12)):         # it leaves a trail while it lands
                put(ass, w["s"], min(end, w["s"] + 0.2), 540, 1300, look(f, px, space, color, extra=f"\\blur{blur}\\1a&H{round(255 * (1 - alpha)):02X}&\\t(0,200,\\1a&HFF&)"), what, 2, move=(0, far, 200))
            put(ass, w["s"], end, 540, 1300, look(f, px, space, color, extra="\\blur5\\t(0,160,\\blur0)" + grow(116, 200)), what)


def _tinytype(ass, words, dur):
    f, space = face("DMSans-Regular"), 0.02
    for p in phrases(words, f, 50, space, width=860, most=8):
        what = said(p["lines"][0]).lower()
        put(ass, p["s"], p["until"], 540, 1332, look(f, p["px"], space, "000000", 0.7, "\\blur10"), what, 1)
        put(ass, p["s"], p["until"], 540, 1330, look(f, p["px"], space, extra="\\blur3\\t(0,280,\\blur0)\\fad(260,140)"), what)


def _wordpile(ass, words, dur):
    f, space = face("InterTight-Black"), -0.06
    for p in phrases(words, f, 100, space, width=1500, most=7):
        ws = p["lines"][0]
        k = key(ws)
        rows = []
        for part in (ws[:k], ws[k + 1:]):
            cut = [part] if len(part) <= 3 else [part[:(len(part) + 1) // 2], part[(len(part) + 1) // 2:]]
            rows.append([(x, fit(f, said(x), 150, 620, space), False) for x in cut if x])
        rows = rows[0] + [([ws[k]], fit(f, ws[k]["w"], 320, 880, space), True)] + rows[1]
        high = sum(s * (1.04 if main else 0.92) for _, s, main in rows)
        small = min(1.0, 660 / high)
        y = 1300 - high * small / 2
        for part, size, main in rows:
            px = size * small
            for w, x in row(part, f, px, space, 78):
                tilt = "\\frz4" if main and f.width(w["w"], px, space) < 760 else ""
                put(ass, w["s"], p["until"], x, y + 0.46 * px + 6, look(f, px, space, "000000", 0.7, "\\blur13" + tilt), w["w"], 1)
                put(ass, w["s"], p["until"], x, y + 0.46 * px, look(f, px, space, "FFE14A" if main else "FFFFFF", extra=tilt + grow(170, 160)), w["w"])
            y += px * (1.04 if main else 0.92)


def _redword(ass, words, dur):
    f, g = face("PlayfairDisplay-Regular"), face("Archivo-Black")
    for p in phrases(words, f, 82, -0.02, width=1300, most=7):
        lead, big = lead_big(p["lines"][0])
        px = fit(f, said(lead) or "a", 82, 920, -0.02)
        for w, x in row(lead, f, px, -0.02, 78):
            put(ass, w["s"], p["until"], x, 1196, look(f, px, -0.02, "000000", 0.6, "\\blur10"), w["w"], 1)
            put(ass, w["s"], p["until"], x, 1192, look(f, px, -0.02, extra=fade(200)), w["w"])
        what = said(big).upper()
        px = fit(g, what, 220, 930, -0.06)
        put(ass, big[0]["s"], p["until"], 72, 1255 + 0.42 * px, look(g, px, -0.06, "FF1F2D", extra=grow(135, 160)), what, an=4)


def _monoserif(ass, words, dur):
    f, g = face("PlayfairDisplay-Regular"), face("PlayfairDisplay-Italic")
    for p in phrases(words, f, 62, 0, width=1100, most=7):
        lead, big = lead_big(p["lines"][0])
        px = fit(f, said(lead) or "a", 62, 900, 0)
        for w, x in row(lead, f, px, 0):
            put(ass, w["s"], p["until"], x, 1160, look(f, px, 0, "000000", 0.6, "\\blur9"), w["w"], 1)
            put(ass, w["s"], p["until"], x, 1158, look(f, px, 0, extra=fade(250, 0.94)), w["w"])
        px = fit(g, said(big), 270, 940, -0.055)
        put(ass, big[0]["s"], p["until"], 540, 1328, look(g, px, -0.055, "000000", 0.5, "\\blur22"), said(big), 1)
        put(ass, big[0]["s"], p["until"], 540, 1320, look(g, px, -0.055, extra="\\blur12\\t(0,420,0.6,\\blur0)" + fade(400)), said(big), move=(-40, 0, 420))


def _spreadwords(ass, words, dur):
    f, space = face("InterTight-ExtraBold"), -0.045
    for p in phrases(words, f, 92, space, width=1250, most=6):
        ws = p["lines"][0]
        n = min(3, len(ws))
        cuts = [round(i * len(ws) / n) for i in range(n + 1)]
        parts = [ws[a:b] for a, b in zip(cuts, cuts[1:])]
        px = min(fit(f, said(x), 96, 880, space) for x in parts)
        wides = [f.width(said(x), px, space) for x in parts]
        apart = wides[0] + wides[-1] < 860                                    # the first and the last fit next to each other
        spots = {1: [(540, 1290)], 2: [(60 + wides[0] / 2, 1210), (970 - wides[-1] / 2, 1360)],
                 3: [(60 + wides[0] / 2, 1190), (540, 1340), (970 - wides[-1] / 2, 1190 if apart else 1490)]}[n]
        for part, (x, y) in zip(parts, spots):
            put(ass, part[0]["s"], p["until"], x, y + 5, look(f, px, space, "000000", 0.8, "\\blur11"), said(part), 1)
            put(ass, part[0]["s"], p["until"], x, y, look(f, px, space, extra="\\blur10\\t(0,200,\\blur0)" + grow(135, 210)), said(part))


class _Chips:
    """Measures words as keys: the word and the room around it."""

    def __init__(self, f: Face) -> None:
        self.f = f

    def width(self, what: str, px: float, space: float = 0.0) -> float:
        return 0.3 * px if what == " " else self.f.width(what, px, space) + 0.9 * px


def _monochips(ass, words, dur):
    f, space = face("JetBrainsMono-Bold"), -0.04
    for p in phrases(words, _Chips(f), 60, space, width=940, lines=2, most=8, upper=True):
        px, high = p["px"], 1.78 * p["px"]
        y = 1320 - (len(p["lines"]) * (high + 0.3 * px) - 0.3 * px) / 2
        ws = [w for ln in p["lines"] for w in ln]
        after = {id(a): b["s"] for a, b in zip(ws, ws[1:])}
        for ln in p["lines"]:
            wides = [_Chips(f).width(w["w"], px, space) for w in ln]
            x = (W - sum(wides) - 0.3 * px * (len(ln) - 1)) / 2
            for w, wide in zip(ln, wides):
                a, b, c = round(wide), round(high), round(0.24 * px)
                pen = f"m {c} 0 l {a - c} 0 b {a} 0 {a} 0 {a} {c} l {a} {b - c} b {a} {b} {a} {b} {a - c} {b} l {c} {b} b 0 {b} 0 {b} 0 {b - c} l 0 {c} b 0 0 0 0 {c} 0"
                until = min(after.get(id(w), p["until"]), w["e"] + 0.45)
                for start, end, back, ink, alpha, edge, up in ((p["s"], w["s"], "121214", "FFFFFF", 0.35, 0.28, 0), (w["s"], until, "FFFFFF", "111111", 1, 0, 1),
                                                               (until, p["until"], "121214", "FFFFFF", 1, 0.28, 0)):
                    if end - start < 0.02:
                        continue
                    where = f"\\move({x:.1f},{y - 10:.1f},{x:.1f},{y:.1f},100,300)" if up else f"\\pos({x:.1f},{y:.1f})"
                    see = lambda v: f"{round(255 * (1 - v)):02X}"             # noqa: E731
                    ass.add(start, end, f"{{\\an7{where}\\bord2\\shad0\\1c&H{back[4:6]}{back[2:4]}{back[0:2]}&\\1a&H{see(alpha if up else 0.82 * alpha)}&"
                                        f"\\3c&HFFFFFF&\\3a&H{see(edge * alpha)}&\\p1}}{pen}", layer=2)
                    put(ass, start, end, x + wide / 2, y + high / 2 - 0.02 * px, look(f, px, space, ink, alpha), w["w"], move=None if not up else (0, -10, 300))
                x += wide + 0.3 * px
            y += high + 0.3 * px


# orange light from the right, teal below, darker towards the edges; worked out once on a small picture
TEAL = (f"[dark]format=gbrp[t1];color=c=black:s=135x240:r=30:d=0.03,format=gbrp,"
        "geq=r='255-251*clip(Y/240*1.15-X/900,0,1)':g='154-60*clip(Y/240*1.15-X/900,0,1)':b='74+20*clip(Y/240*1.15-X/900,0,1)',"
        f"scale={W}:{H}:flags=bilinear,format=gbrp[t2];[t1][t2]blend=all_mode=softlight:all_opacity=0.75,format=yuv420p[t3];"
        "color=c=0x001620:s=135x240:r=30:d=0.03,format=rgba,geq=r=0:g=22:b=32:a='184*clip((hypot((X-67)/67,(Y-100)/140)-0.6)/0.7,0,1)',"
        f"scale={W}:{H}:flags=bilinear,format=yuva420p[t4];[t3][t4]overlay=0:0[base]")

BUILDERS = {
    "quietluxe": design(_quietluxe, "InstrumentSerif-Italic", 1290, 1130, dark=(0.45, 0.8, "10,7,4")),
    "movingbox": design(_movingbox, "Poppins-ExtraBold", 1330, 1190, dark=(0.48, 0.65)),
    "limeimpact": design(_limeimpact, "Anton-Regular", 1310, 1120, dark=(0.46, 0.78), grade="eq=contrast=1.06"),
    "typestack": design(_typestack, "Archivo-Black", 1310, 1020, dark=(0.42, 0.86)),
    "karaokeglow": design(_karaokeglow, "PlusJakartaSans-Bold", 1350, 1220, dark=(0.48, 0.82)),
    "lyrics": design(_lyrics, "PlusJakartaSans-ExtraBold", 1310, 1010, dark=(0.42, 0.95, "34,38,22", 0.28)),
    "stickerpop": design(_stickerpop, "BowlbyOne-Regular", 1310, 1120, grade="eq=saturation=1.1"),
    "bigword": design(_bigword, "InterTight-Black", 1300, 1160, dark=(0.46, 0.7)),
    "tinytype": design(_tinytype, "DMSans-Regular", 1330, 1270, grade="eq=contrast=1.06:saturation=0.75", after=TEAL),
    "wordpile": design(_wordpile, "InterTight-Black", 1300, 960, dark=(0.4, 0.8)),
    "redword": design(_redword, "Archivo-Black", 1290, 1130, dark=(0.46, 0.72), grade="eq=contrast=1.08:saturation=0.55"),
    "monoserif": design(_monoserif, "PlayfairDisplay-Italic", 1290, 1110, dark=(0.48, 0.6), grade="eq=contrast=1.14:gamma=1.14,lutyuv=u=128:v=128"),
    "spreadwords": design(_spreadwords, "InterTight-ExtraBold", 1290, 1130, dark=(0.46, 0.6)),
    "monochips": design(_monochips, "JetBrainsMono-Bold", 1320, 1200, dark=(0.5, 0.55)),
}
