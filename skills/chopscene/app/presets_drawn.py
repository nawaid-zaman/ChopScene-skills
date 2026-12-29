"""Preset designs with something drawn around the words: circles, stickers, bubbles, chalk. Loaded by presets.py."""
from __future__ import annotations

import math
import random
import re

from . import render as r
from .presets import H, W, covered, face, look, phrases, places
from .presets_captions import design, fade, fit, grow, key, lead_big, pop, put, said, strong
from .presets_titles import caps, shape, wrap

GROUP = "Captions"
PRESETS = [
    {"id": "redcircle", "name": "Red Circle", "tagline": "The key word gets circled by hand in red. No title."},
    {"id": "emojibeat", "name": "Emoji Beat", "tagline": "A bouncing sticker picture that fits the words. No title."},
    {"id": "speechbubble", "name": "Speech Bubble", "tagline": "The words in a comic speech bubble under the speaker. No title."},
    {"id": "curvedwords", "name": "Curved Words", "tagline": "Heavy words on two smiling curves, the key words in red. No title."},
    {"id": "chunkycartoon", "name": "Chunky Cartoon", "tagline": "Thick orange cartoon letters that hop in, the title on a small sticker."},
    {"id": "chalkoutline", "name": "Chalk Outline", "tagline": "Wobbly chalk letters with a hand-drawn star and wave. No title."},
    {"id": "blackoutword", "name": "Blackout Word", "tagline": "At the strongest words the screen goes black and only the word is left. No title."},
]
for _p in PRESETS:
    _p["group"] = GROUP
NO_TITLE = {p["id"] for p in PRESETS} - {"chunkycartoon"}


# --------------------------------------------------------------------------- #
# drawing by hand
# --------------------------------------------------------------------------- #
def curve(points: list[tuple], steps: int = 14) -> list[tuple]:
    """A path of cubic curves: [start, (c1, c2, end), ...] as many short lines."""
    out, p = [points[0]], points[0]
    for a, b, c in points[1:]:
        for i in range(1, steps + 1):
            t = i / steps
            u = 1 - t
            out.append(tuple(u ** 3 * p[k] + 3 * u * u * t * a[k] + 3 * u * t * t * b[k] + t ** 3 * c[k] for k in (0, 1)))
        p = c
    return out


def lengths(pts: list[tuple]) -> list[float]:
    out = [0.0]
    for a, b in zip(pts, pts[1:]):
        out.append(out[-1] + math.dist(a, b))
    return out


def along(pts: list[tuple], ls: list[float], at: float) -> tuple[float, float, float]:
    """The point `at` pixels along a path, and its direction in degrees."""
    at = min(max(at, 0.0), ls[-1])
    i = next((i for i in range(1, len(ls)) if ls[i] >= at), len(ls) - 1)
    k = (at - ls[i - 1]) / ((ls[i] - ls[i - 1]) or 1)
    (ax, ay), (bx, by) = pts[i - 1], pts[i]
    return ax + (bx - ax) * k, ay + (by - ay) * k, math.degrees(math.atan2(by - ay, bx - ax))


def stroke(pts: list[tuple], width: float, part: float = 1.0) -> str:
    """A line with round ends along `pts`, as a libass drawing. `part` = how much of it is drawn already."""
    if part < 1:
        ls = lengths(pts)
        end = ls[-1] * max(part, 0.001)
        n = sum(x < end for x in ls)
        pts = pts[:n] + [along(pts, ls, end)[:2]]
    one, two = [], []
    for i, (x, y) in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        d = math.dist(a, b) or 1
        nx, ny = -(b[1] - a[1]) / d * width / 2, (b[0] - a[0]) / d * width / 2
        one.append((x + nx, y + ny))
        two.append((x - nx, y - ny))

    def cap(c, p, q):                                                     # half a circle from p to q around c
        s = math.atan2(p[1] - c[1], p[0] - c[0])
        return [(c[0] + width / 2 * math.cos(s - math.pi * k / 5), c[1] + width / 2 * math.sin(s - math.pi * k / 5)) for k in range(1, 5)]
    ring = one + cap(pts[-1], one[-1], two[-1]) + two[::-1] + cap(pts[0], two[0], one[0])
    return "m " + " l ".join(f"{x:.1f} {y:.1f}" for x, y in ring)


def ink(ass, start: float, end: float, pen: str, color: str, layer: int = 4, tags: str = "") -> None:
    """A drawing in screen coordinates."""
    if end - start > 0.01:
        ass.add(start, end, f"{{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H{color[4:6]}{color[2:4]}{color[0:2]}&{tags}\\p1}}{pen}", layer=layer)


def draw_in(ass, start: float, end: float, ms: int, pts: list[tuple], width: float, color: str, layer: int = 4) -> None:
    """A line that is drawn within `ms` and then stays."""
    n = max(1, round(ms / 1000 * 30))
    for i in range(n):
        a = start + i / 30
        if a < end:
            ink(ass, a, min(end, a + 1 / 30), stroke(pts, width, 1 - (1 - (i + 1) / n) ** 2.4), color, layer)
    ink(ass, start + n / 30, end, stroke(pts, width), color, layer)


# --------------------------------------------------------------------------- #
# the designs
# --------------------------------------------------------------------------- #
def _redcircle(ass, words, dur):
    f, space, line = face("Inter-ExtraBold"), -0.05, 1.4
    for p in phrases(words, f, 92, space, width=900, lines=2):
        px = p["px"]
        spots = list(places(p, f, space, top=1330 - len(p["lines"]) * line * px / 2, line=line))
        flat = [w for ln in p["lines"] for w in ln]
        main = flat[key(flat)] if any(strong(w) for w in flat) else None
        for w, x, y, wide, _ in spots:
            cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
            put(ass, p["s"], p["until"], cx, cy + 4, look(f, px, space, "000000", 0.75, "\\blur12"), w["w"], 1)
            put(ass, p["s"], w["s"], cx, cy, look(f, px, space, alpha=0.38), w["w"])
            put(ass, w["s"], p["until"], cx, cy, look(f, px, space), w["w"])
            if w is main:
                bw, bh = wide + 0.52 * px, 1.36 * px
                at = lambda u, v, bw=bw, bh=bh, cx=cx, cy=cy: (cx - bw / 2 + u * bw / 100, cy + 0.03 * px - bh / 2 + v * bh / 100)      # noqa: E731
                ring = curve([at(22, 14), (at(50, -4), at(98, 2), at(99, 46)), (at(100, 92), at(60, 102), at(34, 98)), (at(8, 94), at(-4, 70), at(2, 42)), (at(8, 14), at(44, 2), at(78, 8))])
                draw_in(ass, w["s"] + 0.05, p["until"], 330, ring, 0.12 * px, "FF2B2B", 5)
        if len(p["lines"]) == 2 and main not in p["lines"][1]:              # nothing circled below: a quick line under it
            row = [s for s in spots if any(s[0] is w for w in p["lines"][1])]
            a, b, y = row[0][1], row[-1][1] + row[-1][3], row[0][2] + (f.up + f.down) * px / 2 + 0.62 * px
            draw_in(ass, p["lines"][1][-1]["s"] + 0.1, p["until"], 230, curve([(a, y + 10), ((a + (b - a) * 0.3, y - 6), (a + (b - a) * 0.65, y - 8), (b, y + 2))]), 0.12 * px, "FF2B2B", 5)


# --- small sticker pictures, on a field of 100 x 100 -------------------------------------------------------------------------
def _poly(*pts) -> list[tuple]:
    return list(pts)


def _circle(x: float, y: float, rad: float, tall: float = 1.0) -> list[tuple]:
    return [(x + rad * math.cos(a * math.pi / 18), y + rad * tall * math.sin(a * math.pi / 18)) for a in range(36)]


def _box(x: float, y: float, w: float, h: float, c: float = 6) -> list[tuple]:
    out = []
    for cx, cy, s in ((x + w - c, y + c, -90), (x + w - c, y + h - c, 0), (x + c, y + h - c, 90), (x + c, y + c, 180)):
        out += [(cx + c * math.cos(math.radians(s + k * 18)), cy + c * math.sin(math.radians(s + k * 18))) for k in range(6)]
    return out


def _star(x: float, y: float, rad: float, n: int = 5, inner: float = 0.48) -> list[tuple]:
    return [(x + rad * (1 if k % 2 == 0 else inner) * math.sin(k * math.pi / n), y - rad * (1 if k % 2 == 0 else inner) * math.cos(k * math.pi / n)) for k in range(2 * n)]


def _line(pts: list[tuple], w: float) -> list[tuple]:
    nums = [float(v) for v in re.findall(r"-?[\d.]+", stroke(pts, w))]
    return list(zip(nums[::2], nums[1::2]))


_HEART = curve([(50, 90), ((10, 62), (4, 40), (8, 28)), ((14, 8), (42, 6), (50, 28)), ((58, 6), (86, 8), (92, 28)), ((96, 40), (90, 62), (50, 90))])
_FLAME = curve([(50, 96), ((16, 96), (12, 66), (24, 48)), ((32, 36), (30, 26), (28, 18)), ((44, 24), (48, 34), (48, 40)), ((56, 30), (56, 14), (50, 4)), ((82, 22), (90, 52), (84, 72)), ((80, 88), (66, 96), (50, 96))])
_FLAME2 = curve([(50, 94), ((32, 94), (30, 76), (40, 64)), ((46, 56), (46, 52), (46, 48)), ((62, 56), (70, 70), (66, 82)), ((63, 90), (57, 94), (50, 94))])
_BULB = curve([(36, 70), ((36, 58), (18, 54), (18, 34)), ((18, 14), (34, 4), (50, 4)), ((66, 4), (82, 14), (82, 34)), ((82, 54), (64, 58), (64, 70)), ((60, 70), (40, 70), (36, 70))])
_ROCKET = curve([(50, 2), ((74, 20), (74, 50), (66, 72)), ((60, 74), (40, 74), (34, 72)), ((26, 50), (26, 20), (50, 2))])
_EYE = curve([(2, 50), ((24, 14), (76, 14), (98, 50)), ((76, 86), (24, 86), (2, 50))])
_BUBBLE = _box(4, 10, 92, 62, 22)
ICONS: dict[str, list] = {
    "heart": [("FF3B5C", _HEART), ("FF8FA3", _circle(29, 28, 7, 1.2))],
    "star": [("FFC21A", _star(50, 54, 50)), ("FFE27A", _star(48, 52, 26))],
    "fire": [("FF5A1F", _FLAME), ("FFC92E", _FLAME2)],
    "bulb": [("FFD53D", _BULB), ("FFF1B0", _circle(38, 28, 8)), ("9AA3B2", _box(36, 73, 28, 9, 4)), ("6F7888", _box(40, 85, 20, 8, 4))],
    "money": [("E0A100", _circle(50, 52, 46)), ("FFCB2E", _circle(50, 48, 44)), ("FFE07A", _circle(50, 48, 34)), ("B87E00", "$")],
    "clock": [("E8453C", _circle(50, 50, 48)), ("FFFFFF", _circle(50, 50, 38)), ("2A2F3A", _line([(50, 50), (50, 24)], 7)), ("2A2F3A", _line([(50, 50), (68, 60)], 7))],
    "question": [("7A5CFF", _circle(50, 50, 48)), ("FFFFFF", "?")],
    "warning": [("FFB800", _poly((50, 4), (98, 92), (2, 92))), ("2A2200", _line([(50, 36), (50, 62)], 10)), ("2A2200", _circle(50, 78, 6))],
    "check": [("23B85C", _circle(50, 50, 48)), ("FFFFFF", _line([(28, 52), (44, 68), (74, 34)], 12))],
    "cross": [("F03A3A", _circle(50, 50, 48)), ("FFFFFF", _line([(32, 32), (68, 68)], 12)), ("FFFFFF", _line([(68, 32), (32, 68)], 12))],
    "rocket": [("FF8A1F", _poly((38, 74), (50, 100), (62, 74))), ("E8453C", _poly((30, 50), (10, 78), (36, 72))), ("E8453C", _poly((70, 50), (90, 78), (64, 72))), ("F4F6FA", _ROCKET),
               ("3D8BFF", _circle(50, 36, 10)), ("E8453C", _poly((50, 2), (62, 12), (38, 12)))],
    "trophy": [("E0A100", _line(curve([(24, 20), ((2, 20), (6, 52), (32, 50))]), 7)), ("E0A100", _line(curve([(76, 20), ((98, 20), (94, 52), (68, 50))]), 7)),
               ("FFC92E", curve([(20, 8), ((26, 8), (70, 8), (80, 8)), ((80, 50), (66, 62), (50, 62)), ((34, 62), (20, 50), (20, 8))])), ("E0A100", _box(44, 60, 12, 20, 2)), ("8A5A1F", _box(28, 80, 44, 14, 4))],
    "target": [("F03A3A", _circle(50, 50, 48)), ("FFFFFF", _circle(50, 50, 37)), ("F03A3A", _circle(50, 50, 26)), ("FFFFFF", _circle(50, 50, 15)), ("F03A3A", _circle(50, 50, 6))],
    "lock": [("9AA3B2", _line(curve([(28, 48), ((28, 2), (72, 2), (72, 48))]), 11)), ("FFC21A", _box(16, 44, 68, 52, 10)), ("7A5200", _circle(50, 64, 8)), ("7A5200", _line([(50, 66), (50, 82)], 7))],
    "chart": [("FFFFFF", _box(2, 4, 96, 92, 12)), ("8FD3A8", _box(16, 58, 14, 26, 3)), ("4CC27A", _box(40, 44, 14, 40, 3)), ("23B85C", _box(64, 28, 14, 56, 3)), ("F03A3A", _line([(16, 44), (40, 30), (54, 34), (82, 12)], 6))],
    "bubble": [("FFFFFF", _BUBBLE), ("FFFFFF", _poly((22, 60), (20, 94), (50, 66))), ("3D8BFF", _circle(29, 41, 6)), ("3D8BFF", _circle(50, 41, 6)), ("3D8BFF", _circle(71, 41, 6))],
    "crown": [("FFC21A", _poly((6, 26), (28, 50), (50, 12), (72, 50), (94, 26), (84, 84), (16, 84))), ("F03A5C", _circle(50, 66, 7)), ("3D8BFF", _circle(29, 68, 5)), ("3D8BFF", _circle(71, 68, 5)),
              ("FFDF70", _circle(6, 24, 6)), ("FFDF70", _circle(50, 10, 6)), ("FFDF70", _circle(94, 24, 6))],
    "eye": [("FFFFFF", _EYE), ("3D8BFF", _circle(50, 50, 22)), ("101828", _circle(50, 50, 11)), ("FFFFFF", _circle(57, 43, 5))],
    "bolt": [("FFC21A", _poly((60, 0), (14, 56), (44, 56), (34, 100), (86, 38), (54, 38)))],
    "people": [("5B7CFA", _circle(28, 32, 16)), ("5B7CFA", curve([(2, 90), ((2, 40), (54, 40), (54, 90)), ((40, 90), (16, 90), (2, 90))])), ("FF7A59", _circle(70, 30, 18)),
               ("FF7A59", curve([(40, 94), ((40, 40), (100, 40), (100, 94)), ((80, 94), (60, 94), (40, 94))]))],
    "book": [("3D8BFF", _poly((2, 16), (48, 24), (48, 90), (2, 80))), ("2F6FE0", _poly((98, 16), (52, 24), (52, 90), (98, 80))), ("FFFFFF", _poly((8, 12), (49, 20), (49, 82), (8, 72))), ("F0F3FA", _poly((92, 12), (51, 20), (51, 82), (92, 72)))],
    "music": [("7A5CFF", _circle(26, 80, 16, 0.8)), ("7A5CFF", _circle(76, 70, 16, 0.8)), ("7A5CFF", _line([(38, 78), (38, 20)], 8)), ("7A5CFF", _line([(88, 68), (88, 10)], 8)), ("7A5CFF", _poly((34, 14), (92, 2), (92, 24), (34, 36)))],
    "globe": [("2E9BE6", _circle(50, 50, 48)), ("3FBF6B", curve([(20, 30), ((36, 10), (54, 22), (48, 36)), ((44, 52), (30, 46), (28, 60)), ((18, 58), (14, 44), (20, 30))])), ("3FBF6B", curve([(58, 52), ((78, 40), (92, 56), (82, 72)), ((72, 88), (62, 84), (60, 74)), ((60, 66), (52, 60), (58, 52))]))],
    "phone": [("1E2430", _box(24, 2, 52, 96, 12)), ("6FC3FF", _box(30, 14, 40, 66, 3)), ("FFFFFF", _circle(50, 89, 4))],
    "muscle": [("4B5563", _box(2, 28, 14, 44, 5)), ("6B7280", _box(16, 18, 16, 64, 5)), ("9AA3B2", _box(30, 44, 40, 12, 3)), ("6B7280", _box(68, 18, 16, 64, 5)), ("4B5563", _box(84, 28, 14, 44, 5))],
    "food": [("7A4A1F", _line([(50, 26), (56, 6)], 6)), ("3FBF6B", _circle(68, 12, 11, 0.6)), ("F03A3A", _circle(36, 58, 32, 1.15)), ("F03A3A", _circle(64, 58, 32, 1.15)), ("FF8A8A", _circle(28, 44, 7))],
    "home": [("FFE6C2", _box(18, 44, 64, 50, 3)), ("E8453C", _poly((50, 4), (98, 50), (2, 50))), ("8A5A1F", _box(42, 62, 18, 32, 2))],
    "sun": [("FFB01F", _star(50, 50, 50, 10, 0.72)), ("FFD53D", _circle(50, 50, 28))],
    "moon": [("FFD98A", curve([(66, 4), ((20, 20), (20, 80), (70, 94)), ((20, 106), (-10, 60), (12, 28)), ((24, 10), (46, 0), (66, 4))]))],
    "sparkle": [("FFD53D", _star(42, 56, 42, 4, 0.3)), ("FFE27A", _star(80, 22, 20, 4, 0.3)), ("FFE27A", _star(84, 82, 14, 4, 0.3))],
}
_MEAN = {
    "heart": "love loved loves loving heart care kindness marriage relationship wife husband girlfriend boyfriend romantic dating feel feeling feelings",
    "star": "best great amazing star famous special perfect excellent incredible wonderful favorite favourite",
    "fire": "fire hot burn burning energy passion motivated motivation intense crazy insane viral",
    "bulb": "idea ideas think thinking thought thoughts mind brain smart clever creative solution understand realize realise insight learned imagine",
    "money": "money dollar dollars cash rich wealth pay paid price cost expensive buy sell sold income salary million billion profit bank invest investment budget",
    "clock": "time times hour hours minute minutes second seconds day days week weeks month months year years late early wait waiting today tomorrow yesterday soon schedule",
    "question": "why how question questions ask asked asking wonder guess confused",
    "warning": "danger dangerous careful warning risk risky mistake mistakes problem problems afraid fear scared scary worry stop avoid",
    "check": "yes correct true done agree easy finally exactly",
    "cross": "wrong false bad worst fail failed failure hate hated lie lies lying lost lose losing reject rejected impossible",
    "rocket": "fast faster start started launch grow growing growth startup business build built company move moving",
    "trophy": "win winning winner won success successful champion victory achieve achieved goal goals prize",
    "target": "focus focused target aim plan strategy purpose specific point",
    "lock": "secret secrets private safe safety secure security hidden password trust protect",
    "chart": "increase increased percent data number numbers sales market results result improve improved better numbers",
    "bubble": "say says said talk talking talked speak speaking tell telling told conversation call called word words voice listen listening hear heard story",
    "crown": "power powerful king queen leader leaders leadership boss control command commanding confident confidence strongest respect status president",
    "eye": "see seeing saw look looking looked watch watching watched eye eyes face attention notice noticed show",
    "bolt": "power electric shock quick quickly suddenly change changed instantly",
    "people": "people person someone everybody everyone friend friends family team group together community guys crowd audience human humans",
    "book": "book books read reading study studied school learn learning university teacher student students history write writing wrote lesson",
    "music": "music song songs sing singing dance dancing sound band",
    "globe": "world country countries travel travelling traveling earth global city everywhere place",
    "phone": "phone phones app apps internet online social media instagram tiktok youtube computer technology ai video videos camera",
    "muscle": "body strong strength gym exercise workout training train muscle health healthy fit sport sports working worked",
    "food": "food eat eating ate drink hungry cook cooking restaurant sugar meal breakfast dinner lunch",
    "home": "home house room rooms live living apartment",
    "sun": "happy happiness morning smile joy fun light summer hope positive",
    "moon": "sleep sleeping tired night dream dreams rest calm quiet alone",
}
MEAN = {w: k for k, ws in reversed(_MEAN.items()) for w in ws.split()}


def _icon(ass, name: str, start: float, end: float, cx: float, cy: float, size: float) -> None:
    """A sticker picture that jumps in and then rocks gently."""
    f = face("Montserrat-Black")
    layers = ICONS[name]
    n = 8

    def at(k: float, dy: float, pts: list[tuple]) -> str:
        return "m " + " l ".join(f"{cx + (x - 50) * k * size / 100:.1f} {cy + dy + (y - 50) * k * size / 100:.1f}" for x, y in pts)

    def show(a: float, b: float, k: float, dy: float, tags: str) -> None:
        for i, (color, what) in enumerate(layers):
            if isinstance(what, str):
                put(ass, a, b, cx, cy + dy, look(f, 60 * k * size / 100, 0, color, extra=tags), what, 6 + i)
            else:
                if i == 0:
                    ink(ass, a, b, at(k, dy + 14, what), "000000", 5, tags + "\\1a&H78&\\blur16")
                ink(ass, a, b, at(k, dy, what), color, 6 + i, tags)
    for i in range(n):
        x = (i + 1) / n - 1
        k = 1 + 2.9 * x ** 3 + 1.9 * x * x
        if start + i / 30 < end:
            show(start + i / 30, min(end, start + (i + 1) / 30), max(0.05, 0.4 + 0.6 * k), -150 * (1 - k), f"\\org({cx:.0f},{cy:.0f})\\frz4")
    t, up = start + n / 30, True
    while t < end - 0.01:                                               # from one side to the other in 0.8 s
        z = min(end, t + 0.8)
        a, b = (4, 11) if up else (11, 4)
        show(t, z, 1, 0, f"\\org({cx:.0f},{cy:.0f})\\frz{a}\\t(0,800,\\frz{b})")
        t, up = z, not up


def _emojibeat(ass, words, dur):
    f, space, line = face("Poppins-ExtraBold"), -0.045, 1.16
    last, quiet = "", 0
    for p in phrases(words, f, 90, space, width=920, lines=2):
        px = p["px"]
        flat = [w for ln in p["lines"] for w in ln]
        found = [MEAN[t] for w in sorted(flat, key=lambda w: (not strong(w), -len(w["w"]))) if (t := re.sub(r"[^\w]", "", w["w"].lower())) in MEAN]
        name = next((x for x in found if x != last), None)
        quiet = 0 if name else quiet + 1
        if not name and quiet >= 2:                                      # nothing fitting for a while: something neutral
            name, quiet = ("bubble" if last != "bubble" else "sparkle"), 0
        if name:
            _icon(ass, name, p["s"], p["until"], 540, 1105, 230)
            last = name
        for w, x, y, wide, until in places(p, f, space, top=1262, line=line):
            cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
            put(ass, p["s"], p["until"], cx, cy + 5, look(f, px, space, "000000", 0.7, "\\blur11"), w["w"], 1)
            put(ass, p["s"], w["s"], cx, cy, look(f, px, space, alpha=0.4), w["w"])
            put(ass, w["s"], until, cx, cy, look(f, px, space, "FFE04A"), w["w"])
            put(ass, until, p["until"], cx, cy, look(f, px, space), w["w"])


def _speechbubble(ass, words, dur):
    f, space = face("Bangers-Regular"), 0.01
    for x, y, w, h, c in ((0, 0, W, 26, "FFFFFF"), (0, H - 26, W, 26, "FFFFFF"), (0, 26, 26, H - 52, "FFFFFF"), (W - 26, 26, 26, H - 52, "FFFFFF"),
                          (26, 26, W - 52, 10, "111111"), (26, H - 36, W - 52, 10, "111111"), (26, 36, 10, H - 72, "111111"), (W - 36, 36, 10, H - 72, "111111")):
        shape(ass, 0, dur, x, y, w, h, c, layer=7)
    body = curve([(450, 96), ((200, 96), (34, 160), (34, 262)), ((34, 364), (200, 426), (450, 426)), ((700, 426), (866, 364), (866, 262)), ((866, 160), (720, 96), (540, 98)), ((553, 69), (567, 39), (580, 10)), ((537, 39), (493, 67), (450, 96))])

    def pen(k: float, off: float) -> str:
        return "m " + " l ".join(f"{560 + (x + 90 - 560) * k + off:.1f} {1070 + y * k + off:.1f}" for x, y in body)
    line = 1.04
    for p in phrases(words, f, 108, space, width=690, lines=2, upper=True):
        for i in range(8):
            a = p["s"] + i / 30
            b = p["until"] if i == 7 else min(p["until"], a + 1 / 30)
            x = (i + 1) / 8 - 1
            k = 0.3 + 0.7 * (1 + 2.9 * x ** 3 + 1.9 * x * x)
            ink(ass, a, b, pen(k, 13), "111111", 3, "\\bord5\\3c&H111111&")
            ink(ass, a, b, pen(k, 0), "FFFFFF", 4, "\\bord6\\3c&H111111&")
        for w, x, y, wide, _ in places(p, f, space, top=1330 - len(p["lines"]) * line * p["px"] / 2, line=line):
            put(ass, p["s"], p["until"], x + wide / 2, y + (f.up + f.down) * p["px"] / 2, look(f, p["px"], space, "111111", extra=pop(40, 230)), w["w"], 6)


def _on_curve(ass, pts, f, px, space, ws: list[dict], until: float, color: str, together: bool) -> None:
    """Words along a path, letter by letter."""
    ls = lengths(pts)
    gap = max(f.width(" ", px, space), 0.24 * px)
    at = (ls[-1] - sum(f.width(w["w"], px, space) for w in ws) - gap * (len(ws) - 1)) / 2
    lift = (f.up - f.down) / 2 * px                                      # from the line the letters stand on to their middle
    for w in ws:
        s = ws[0]["s"] if together else w["s"]
        for ch in w["w"]:
            wide = f.width(ch, px, space)
            x, y, turn = along(pts, ls, at + wide / 2)
            x, y = x + lift * math.sin(math.radians(turn)), y - lift * math.cos(math.radians(turn))
            put(ass, s, until, x, y + 6, look(f, px, 0, "000000", 0.7, f"\\blur12\\frz{-turn:.1f}"), ch, 1)
            put(ass, s, until, x, y, look(f, px, 0, color, extra=f"\\frz{-turn:.1f}" + (grow(125, 200) if together else "")), ch, 4)
            at += wide
        at += gap


def _curvedwords(ass, words, dur):
    f, space = face("InterTight-Black"), -0.03
    high = curve([(36, 1010), ((190, 1420), (890, 1420), (1044, 1010))], 60)
    low = curve([(130, 1290), ((330, 1580), (750, 1580), (950, 1290))], 60)
    far, near = lengths(high)[-1], lengths(low)[-1]
    for p in phrases(words, f, 90, space, width=1040, most=6):
        lead, big = lead_big(p["lines"][0])
        if lead:
            _on_curve(ass, high, f, fit(f, said(lead), 118, far * 0.86, space), space, lead, p["until"], "FFFFFF", False)
        _on_curve(ass, low, f, fit(f, said(big), 190, near * 0.9, space), space, big, p["until"], "FF4B3A", True)


def _chunkycartoon(ass, words, dur):
    f, line = face("LilitaOne-Regular"), 1.06
    dark = "\\bord12\\3c&H05142B&"
    for p in phrases(words, f, 116, 0, width=930, lines=2):
        px, n = p["px"], 0
        for w, x, y, wide, until in places(p, f, 0, top=1280 - len(p["lines"]) * line * px / 2, line=line):
            cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
            turn = f"\\frz{-14 if n % 2 else 14}\\t(0,170,\\frz0)" + pop(50, 230)
            put(ass, w["s"], p["until"], cx, cy + 10, look(f, px, 0, "2B1405", extra=dark + turn), w["w"], 3, move=(0, 60, 170))
            put(ass, w["s"], until, cx, cy, look(f, px, 0, "FFFFFF", extra=dark + turn), w["w"], 4, move=(0, 60, 170))
            put(ass, until, p["until"], cx, cy, look(f, px, 0, "FFB41F", extra=dark), w["w"], 4)
            n += 1


def _title_sticker(ass, title, dur):
    f = face("Montserrat-Black")
    title = " ".join(r._esc(title).split()).upper()
    if not title:
        return
    if not f.has(title):
        ass.add(0, dur, r._tags(5, 540, 1530, "Arial", 46, outline=4, extra="\\fe-1") + r._wrap_title(title, 30), layer=7)
        return
    lines, px = wrap(title, f, 44, -0.03, 560, 3)
    wide, high = max(f.width(x, px, -0.03) for x in lines) + 70, len(lines) * 1.05 * px + 48
    cy = 1430 + high / 2
    t, up = 0.0, True
    while t < dur - 0.01:                                                # it rocks gently from side to side
        z = min(dur, t + 1.0)
        rock = f"\\org(540,{cy:.0f})\\frz{5 if up else 1}\\t(0,1000,\\frz{1 if up else 5})" + ("\\fad(200,0)" if t == 0 else "")
        shape(ass, t, z, 540 - wide / 2, 1440, wide, high, "000000", corner=22, layer=5, alpha=0.4, tags=rock + "\\blur14")
        shape(ass, t, z, 540 - wide / 2, 1430, wide, high, "FF5A1F", corner=22, layer=6, tags=rock)
        for i, x in enumerate(lines):
            put(ass, t, z, 540, 1430 + 23 + (i + 0.5) * 1.05 * px, look(f, px, -0.03, extra=rock), x, 7)
        t, up = z, not up


def _chalkoutline(ass, words, dur):
    f, space, line = face("LondrinaOutline-Regular"), 0.01, 0.96
    for n, p in enumerate(phrases(words, f, 185, space, width=900, lines=2)):
        px, shake = p["px"], random.Random(n)
        top = 1330 - len(p["lines"]) * line * px / 2
        spots = list(places(p, f, space, top=top, line=line))
        wob = [[(shake.uniform(-3, 3), shake.uniform(-3, 3), shake.uniform(-1.2, 1.2)) for _ in range(len(spots) + 3)] for _ in range(4)]
        star = [(96, 40), (114, 80), (158, 85), (125, 115), (135, 159), (96, 136), (58, 159), (67, 115), (34, 85), (78, 80), (96, 40)]
        star = [(x, y + top - 160) for x, y in star]
        ticks = [[(936, top - 130), (948, top - 90)], [(986, top - 112), (976, top - 76)], [(900, top - 106), (922, top - 76)]]
        y0 = top + len(p["lines"]) * line * px + 40
        wave = [(176 + 6 * i, y0 + 13 * math.sin(i / 25 * 2 * math.pi)) for i in range(119)]
        t, k = p["s"], 0
        while t < p["until"] - 0.01:                                     # a new shaky drawing five times a second
            fast = t - p["s"] < 0.55
            z = min(p["until"], t + (1 / 30 if fast else 0.2))
            v = wob[int((t - p["s"]) / 0.2) % 4]
            for i, (w, x, y, wide, _) in enumerate(spots):
                if w["s"] < z - 0.005:
                    a = max(t, w["s"])
                    dx, dy, turn = v[i]
                    put(ass, a, z, x + wide / 2 + dx, y + (f.up + f.down) * px / 2 + dy, look(f, px, space, extra=f"\\bord2.3\\3c&HFFFFFF&\\frz{3 + turn:.1f}"), w["w"], 4)
            age = t - p["s"]
            for i, (pts, begin, long, wd) in enumerate([(star, 0, 0.4, 8), (wave, 0.1, 0.45, 8)] + [(tk, 0.2, 0.2, 8) for tk in ticks]):
                part = 1 - (1 - min(1.0, max(0.0, (age - begin + 1 / 30) / long))) ** 2.5
                if part > 0.02:
                    dx, dy, _ = v[len(spots) + min(i, 2)]
                    ink(ass, t, z, stroke([(x + dx, y + dy) for x, y in pts], wd, part), "FFFFFF", 4)
            t, k = z, k + 1


def _blackoutword(ass, words, dur):
    f, space = face("Manrope-ExtraBold"), -0.05
    caps(ass, words, f, 90, space, 1385, glow=(12, 0.8, 4))
    free = 1.2                                                          # not at the very start: the first picture has to show the speaker
    for p in phrases(words, f, 90, space, width=900, most=6):
        ws = p["lines"][0]
        w = ws[key(ws)]
        if not strong(w) or len(w["w"]) < 5 or w["s"] < free:
            continue
        follow = next((x["s"] for x in words if x["s"] > w["s"] + 0.01), dur)
        end = min(dur, w["s"] + min(0.95, max(0.6, follow - w["s"])))
        full = f"m 0 0 l {W} 0 l {W} {H} l 0 {H}"
        ink(ass, max(0, w["s"] - 0.3), w["s"], full, "000000", 7, "\\1a&HFF&\\t(\\1a&H50&)")
        ink(ass, w["s"], end, full, "000000", 7)
        px = fit(f, w["w"], 250, 960, -0.075)
        put(ass, w["s"], end, 540, 880, look(f, px, -0.075, alpha=0.6, extra="\\blur34"), w["w"], 8)
        put(ass, w["s"], end, 540, 880, look(f, px, -0.075, extra=f"\\fscx118\\fscy118\\t(0,180,0.4,\\fscx100\\fscy100)\\t(180,{(end - w['s']) * 1000:.0f},\\fscx104\\fscy104)"), w["w"], 9)
        free = end + 3.0


def _chunky(ass, words, title, dur, info, captions):
    _title_sticker(ass, title, dur)
    return design(_chunkycartoon, "LilitaOne-Regular", 1290, 1130, dark=(0.56, 0.5), grade="eq=saturation=1.2:brightness=0.03")(ass, words, title, dur, info, captions)


BUILDERS = {
    "redcircle": design(_redcircle, "Inter-ExtraBold", 1330, 1180, dark=(0.5, 0.85)),
    "emojibeat": design(_emojibeat, "Poppins-ExtraBold", 1360, 960, dark=(0.46, 0.75)),
    "speechbubble": design(_speechbubble, "Bangers-Regular", 1330, 1050),
    "curvedwords": design(_curvedwords, "InterTight-Black", 1330, 980, dark=(0.44, 0.55)),
    "chunkycartoon": _chunky,
    "chalkoutline": design(_chalkoutline, "LondrinaOutline-Regular", 1330, 1000, dark=(0.46, 0.66)),
    "blackoutword": design(_blackoutword, "Manrope-ExtraBold", 1385, 1290, dark=(0.54, 0.6)),
}
