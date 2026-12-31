"""Preset designs that cut the speaker out and put something behind or around them. Loaded by presets.py.

The mask comes from cutout.py as the first extra input ([1:v]): a small grey video, white where the person is."""
from __future__ import annotations

import math

from . import render as r
from .presets import H, LOOPS, W, _clean, cover, covered, face, look, phrases, places, shade, simple
from .presets_captions import SMALL, fade, key, pop, put, row, said, strong
from .presets_framed import still
from .presets_moving import loop
from .presets_titles import caps, wrap

SLOW = " No title. Takes longer, because the speaker is cut out."
PRESETS = [
    {"id": "infront", "group": "Two videos", "name": "In Front", "tagline": "The speaker sits in front of flowing paper waves." + SLOW},
    {"id": "behindspeaker", "group": "Wow", "name": "Word Collage", "tagline": "Every word, as a collage of big and small letters above the speaker." + SLOW},
    {"id": "popcutout", "group": "Wow", "name": "Pop Cutout", "tagline": "Black and white speaker with a white edge on loud colours." + SLOW},
    {"id": "neonoutline", "group": "Wow", "name": "Neon Outline", "tagline": "A glowing line follows the edge of the speaker." + SLOW},
    {"id": "ghostwords", "group": "Wow", "name": "Ghost Words", "tagline": "The subtitle builds up in large soft lines behind the speaker." + SLOW},
    {"id": "freezepaint", "group": "Wow", "name": "Freeze and Paint", "tagline": "On strong words the picture freezes and paint splashes in." + SLOW},
]
NO_TITLE = {p["id"] for p in PRESETS}
SHAPES = {"behindspeaker": (W, 1440), "ghostwords": (W, 1440)}


# --------------------------------------------------------------------------- #
# tools
# --------------------------------------------------------------------------- #
def lift(g: float) -> str:
    """Dark parts get `g` times as bright, bright parts hardly change: a white shirt does not lose its folds."""
    return f"16+219*(1-pow(1-clip((val-16)/219,0,1),{g:.3f}))"


def slides(info: dict) -> str:
    """When a slide is shown whole, as an ffmpeg expression; "0" when that never happens."""
    return r.summed([f"between(t,{a:.3f},{b + fo:.3f})" for a, b, _, fo in info.get("whole") or []])


def light(info: dict, more: float = 1.0) -> str:
    """Make a dark speaker brighter, so that they stand out from what is behind them. A bright one stays as they are."""
    g = min(1.7, max(1.0, 92 / max(1.0, info["cutout"]["light"]))) * more
    return f"lutyuv=y='{lift(g)}',eq=saturation={1 + (g - 1) * 0.4:.3f}"


def mask(n: int) -> str:
    return f"[1:v]fps=30,format=gray,split={n}" + "".join(f"[m{i}]" for i in range(n))


def solid(w: int = W, h: int = H) -> str:
    """The person: a little tighter than the mask, so that nothing of the old background shines through at the edge."""
    return f"lut=y='clip((val-40)*1.35,0,255)',scale={w}:{h}:flags=bicubic"


def around(px: float) -> str:
    """The person and about `px` pixels around them, with a smooth edge."""
    return f"scale=540:960:flags=bilinear,gblur=sigma={px * 0.44:.2f},lut=y='clip((val-30)*6,0,255)',scale={W}:{H}:flags=bicubic"


def soft(px: float, alpha: float, dy: int = 0) -> str:
    """A soft shadow or glow in the shape of the person."""
    move = f",pad=270:{480 + dy // 4}:0:{dy // 4},crop=270:480:0:0" if dy else ""
    return f"scale=270:480:flags=bilinear,gblur=sigma={px / 4:.2f},lut=y='val*{alpha}'{move},scale={W}:{H}:flags=bilinear"


def plain(color: str, dur: float, out: str) -> str:
    return f"color=c=0x{color}:s={W}x{H}:r=30:d={dur + 1:.2f},format=yuv420p[{out}]"


def steps(values: list[tuple[float, float]]) -> str:
    """An ffmpeg expression that jumps to a new value at every given moment: [(from second, value), ...]."""
    parts, old = [], 0.0
    for t, v in values:
        if v != old:
            parts.append(f"{v - old:g}*gte(t,{t:.3f})" if t > 0 else f"{v - old:g}")
        old = v
    return r.summed(parts)


def gone(t: float, info: dict, dur: float) -> float:
    """When a word that came at `t` has to go at the latest: when a slide comes."""
    return min([a for a, _, _, _ in info.get("whole") or [] if a > t] + [dur])


def cap_height(f) -> float:
    return -min(p[1] for c in f.outline("H") for p in [c[0]] + [e for _, e in c[1:]])


WEAK = set("trying try going go goes get gets getting got make makes making kind one own way thing things something lot say says said know think want need put let come comes".split())


class Until:
    """Letters that are gone at `last` at the latest."""
    def __init__(self, ass, last: float) -> None:
        self.ass, self.last = ass, last

    def add(self, start: float, end: float, text: str, **more) -> None:
        if start < self.last - 0.02:
            self.ass.add(start, min(end, self.last), text, **more)


def on_slides(words: list[dict], info: dict) -> tuple[list[list[dict]], list[tuple[float, list[dict]]]]:
    """The words cut into runs between the slides, and for every slide that is shown whole its end and the words spoken
    meanwhile: those cannot stand behind the speaker."""
    spans, runs, last = info.get("whole") or [], [], None
    hidden: list[list[dict]] = [[] for _ in spans]
    for w in words:
        slide = next((i for i, (a, b, _, fo) in enumerate(spans) if a - 0.15 <= w["s"] <= b + fo), None)
        if slide is not None:
            hidden[slide].append(w)
            continue
        part = sum(a <= w["s"] for a, _, _, _ in spans)
        if part != last:
            runs.append([])
        runs[-1].append(w)
        last = part
    return runs, [(b + fo, ws) for (_, b, _, fo), ws in zip(spans, hidden) if ws]


# --------------------------------------------------------------------------- #
# the designs
# --------------------------------------------------------------------------- #
def _infront(ass, words, title, dur, info, captions):
    f, space, line = face("BricolageGrotesque-ExtraBold"), -0.04, 1.1
    if captions and words and not covered(f, words):
        simple(ass, words, 1400)
    elif captions and words:
        for p in phrases(words, f, 100, space, width=920, lines=2):
            px = p["px"]
            for w, x, y, wide, _ in places(p, f, space, top=1400 - len(p["lines"]) * line * px / 2, line=line):
                cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
                put(ass, w["s"], p["until"], cx, cy + 4, look(f, px, space, "000000", 0.85, "\\blur14"), w["w"], 2)
                put(ass, w["s"], p["until"], cx, cy, look(f, px, space, extra=pop(70, 200)), w["w"], 4)
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1240 if captions else H - 120, "pic"), f"[pic]{light(info)}[lit]",
         mask(2), f"[m0]{solid()}[m]", f"[m1]{soft(40, 0.6)}[s]", "[lit][m]alphamerge[man]", plain("140A3C", dur, "ink"), "[ink][s]alphamerge[dim]",
         "[2:v]fps=30,setsar=1,format=yuv420p[bg]", "[bg][dim]overlay=0:0:shortest=1[b1]", "[b1][man]overlay=0:0:shortest=1[b2]", shade(0.56, 0.72, "b2", "base", "9,10,40")]
    return ";".join(g), [["-i", info["cutout"]["path"]], loop("waves", dur)]


def head_top(info: dict, a: float, b: float, top: int, high: int, share: float = 0.1) -> float:
    """How high on the screen the head reaches between two moments."""
    seen = [x for x in (info["cutout"].get("heads") or [])[max(0, int(a * 30)):int(b * 30) + 1] if x is not None]
    return top + (sorted(seen)[int(len(seen) * share)] if seen else 0.0) * high


QUIET = SMALL | WEAK | set("because sometimes actually basically maybe probably just also really much more most been being some any every each about into over after before while still even".split())
LOOSE = set("a an the my your his her its our their to of in on at by for from with and or but so i i'm you're they're we're it's he's she's is are was were am be not very if when that because as like how he she they we you used have has had do does did can will would could should who what where than then kind".split())


def sheets(words: list[dict], more: float = 1.0) -> list[dict]:
    """Cut the words into collages of words that belong together and stay on the screen together: about four to nine words,
    or `more` times as many when the letters are smaller."""
    ws: list[dict] = []
    for w in words:
        if ws and w["w"][:1] == "-" and len(w["w"]) > 1:                    # "Kissinger", "-like" is one word
            ws[-1] = {**ws[-1], "w": ws[-1]["w"] + _clean(w["w"]), "e": w["e"], "end": w["w"][-1:]}
        else:
            ws.append({"w": _clean(w["w"]), "s": w["s"], "e": w["e"], "end": w["w"][-1:]})
    best: list[tuple[float, int]] = [(0.0, 0)]
    for z in range(1, len(ws) + 1):
        tries = []
        for a in range(max(0, z - round(11 * more)), z):
            part, cost = ws[a:z], 0.5
            n, long, letters = len(part), part[-1]["e"] - part[0]["s"], len(said(part))
            cost += 0.09 * max(0, 5 * more - n) ** 2 + 0.25 * max(0, n - 9 * more) ** 2 + 0.07 * max(0, letters - 44 * more) + 0.4 * max(0.0, long - 4.5 * more) + 0.9 * max(0.0, 2.4 - long)
            for x, y in zip(part, part[1:]):                                # a break that was not made
                cost += (4.5 if x["end"] in ".!?\u061f\u2026" else 0.25 if x["end"] in ",;:" else 0) + 1.5 * max(0.0, y["s"] - x["e"] - 0.45) + (2.5 if x["end"] in "?\u061f" or y["s"] - x["e"] > 0.7 else 0)
            if z < len(ws) and part[-1]["end"] not in ".!?\u061f\u2026,;:" and ws[z]["s"] - part[-1]["e"] < 0.45:
                cost += 0.35 + (0.9 if part[-1]["w"].lower() in LOOSE else 0) - (0.25 if ws[z]["w"].lower() in LOOSE else 0)
            tries.append((best[a][0] + cost, a))
        best.append(min(tries))
    cuts, z = [], len(ws)
    while z:
        cuts.append((best[z][1], z))
        z = best[z][1]
    return [{"s": ws[a]["s"], "e": ws[z - 1]["e"], "words": ws[a:z]} for a, z in reversed(cuts)]


def collage(ws: list[dict], big, thin, wide: float, high: float) -> tuple[list[tuple], float]:
    """Words of different sizes that fill a block `wide` across and at most `high` tall, read line by line: the words that
    carry the meaning in heavy capitals, the small ones between them in flowing letters.
    Gives (word, heavy, x of its middle, foot of the letters, size, stretch) with 0, 0 at the top middle, and the height."""
    cap, tall, drop, gap = cap_height(big), 0.72, 0.24, 17
    loud = [w["w"].lower().replace("\u2019", "'").strip("?!") not in QUIET for w in ws]
    if not any(loud):
        loud[key(ws)] = True
    if all(loud) and len(ws) > 2:
        loud[min(range(len(ws)), key=lambda i: len(ws[i]["w"]))] = False
    text = [w["w"].upper() if x else w["w"] for w, x in zip(ws, loud)]
    each = [big.width(t, 1 / cap) if x else thin.width(t, 1, -0.02) for t, x in zip(text, loud)]     # at a height (heavy) or size (flowing) of 1

    def line(a: int, z: int) -> tuple[float, float, float, float, float]:
        """The best way to draw one line: (cost, height, height of the capitals, size of the flowing letters, stretch)"""
        heavy, light = sum(each[i] for i in range(a, z) if loud[i]), sum(each[i] for i in range(a, z) if not loud[i])
        swing = any(c in "fgjpqy" for i in range(a, z) if not loud[i] for c in text[i])
        gaps, tries = 27.0 * (z - a - 1), []
        for k in (0.62, 0.75, 0.9, 1.05, 1.2) if heavy and light else (1.0,):
            for st in (0.85, 1.0, 1.15, 1.35) if heavy else (1.0,):
                h = min(185.0 if heavy else 135.0, (wide - gaps) / (heavy * st + light * k))
                size = h * k
                tight = max(0.0, (tall + (drop if swing else 0)) * size - h) if heavy else 0.0
                cost = 1.1 * abs(math.log(h / (150 if heavy else 120))) ** 1.5 + 0.5 * abs(math.log(st)) + tight / 60
                cost += 5 * max(0.0, math.log(h / 160)) if heavy else 0
                cost += 3 * max(0.0, math.log(84 / size)) if light else 0
                cost += 4 * max(0.0, math.log(size / 128)) if light and heavy else 0           # a small word stays small
                cost += 2.5 * max(0.0, math.log(95 / h)) if heavy else 0.12
                cost += 2.2 * max(0.0, 1 - (h * (heavy * st + light * k) + gaps) / wide)          # it does not fill the line
                tries.append((cost, h if heavy else (tall + (drop if swing else 0)) * h, h, size, st))
        return min(tries)

    n, found = len(ws), []
    done = {(a, z): line(a, z) for a in range(n) for z in range(a + 1, n + 1)}
    for bits in range(1 << (n - 1)):
        cuts = [0, *[i + 1 for i in range(n - 1) if bits >> i & 1], n]
        if len(cuts) > 7:
            continue
        rows = [done[c] for c in zip(cuts, cuts[1:])]
        block = sum(x[1] for x in rows) + gap * (len(rows) - 1)
        cost = sum(x[0] for x in rows) / len(rows) + 4 * max(0.0, block / high - 1) + 0.8 * max(0.0, 0.72 - block / high)
        cost += 0.15 * sum(abs(math.log(x[1] / y[1])) < 0.12 for x, y in zip(rows, rows[1:]))    # two lines of the same height look dull
        found.append((cost, cuts, rows, block))
    _, cuts, rows, block = min(found, key=lambda x: x[0])
    small, y, out = min(1.0, high / block), 0.0, []
    for a, z, (_, h, caps_, size, st) in zip(cuts, cuts[1:], rows):
        heavy = any(loud[a:z])
        wides = [each[i] * (caps_ * st if loud[i] else size) for i in range(a, z)]
        room = (wide - sum(wides)) / max(1, z - a - 1)
        room = room if z - a > 1 and room < 70 else 27.0
        x = -(sum(wides) + room * (z - a - 1)) / 2
        swing = any(c in "fgjpqy" for i in range(a, z) if not loud[i] for c in text[i])
        ink = (tall + (drop if swing else 0)) * size
        for i, w in zip(range(a, z), wides):
            foot = y + h if loud[i] else y + (max(0.0, h - ink) / 2 if heavy else 0) + tall * size
            out.append(({**ws[i], "w": text[i]}, loud[i], (x + w / 2) * small, foot * small, (caps_ / cap if loud[i] else size) * small, st if loud[i] else 1.0))
            x += w + room
        y += h + gap
    return out, block * small


COLLAGE, ACROSS = 0.60 / 0.85, 784          # the size of the letters, and how wide the block is: smaller letters, more words in a line


def _behindspeaker(ass, words, title, dur, info, captions):
    """The whole subtitle as a collage of big and small words in the dark above the speaker, and behind them where they reach."""
    big, thin, f, high = face("Anton-Regular"), face("PlayfairDisplay-SemiBoldItalic"), face("Inter-Bold"), 1440
    top = H - high
    if captions and words and not (covered(big, words) and covered(thin, words) and covered(f, words)):
        simple(ass, words, 1470, 72)
    elif captions and words:
        back, (runs, hidden) = ass.mask(H), on_slides(words, info)
        for last, ws in hidden:
            caps(Until(ass, last), ws, f, 72, -0.04, 1470, lines=2, wait=0.42, glow=(12, 0.85, 3))
        for run in runs:
            ps = sheets(run, ACROSS / COLLAGE / 833)
            for n, p in enumerate(ps):
                after = ps[n + 1]["s"] if n + 1 < len(ps) else gone(p["s"], info, dur)
                until = after if after - p["e"] < 1.6 else p["e"] + 1.2       # stays until the next words come
                head = min(640.0, max(420.0, head_top(info, p["s"], until, top, high, 0.35)))
                spots, block = collage(p["words"], big, thin, ACROSS / COLLAGE, min(500.0, (head - 100) / COLLAGE))
                start = max(100, 100 + (head - 100 - block * COLLAGE) / 2)   # in the middle between the head and the strip at the top that apps cover
                for w, loud, x, foot, px, st in spots:
                    x, foot, px = x * COLLAGE, foot * COLLAGE, px * COLLAGE
                    g, up = (big, big.up) if loud else (thin, thin.up)
                    y = start + foot + ((g.up + g.down) / 2 - up) * px
                    tags = look(g, px, 0 if loud else -0.02, "F3FF4A" if loud else "FFFFFF", extra=f"\\fscx{100 * st:.1f}" + fade(120)) + "\\fad(0,90)"
                    put(back, w["s"], until, 540 + x, y, tags, w["w"], move=(0, 26, 160))
    g = [r.SRC, *r._picture(info, cover(info, W, high), W, high, 160, 880 if captions else high - 120, "pic"), f"[pic]{light(info)},split[p1][p2]",
         f"[p1]pad={W}:{H}:0:{top}:0x050505[b0]", f"color=c=black:s=2x160:r=30:d=0.03,format=rgba,geq=r=5:g=5:b=5:a='255*(1-Y/159)',scale={W}:160:flags=neighbor,format=yuva420p[top]",
         f"[b0][top]overlay=0:{top - 1}[b1]", f"[b1]{'[MASK]' if ass.second else 'null'}[b2]", mask(1), f"[m0]{solid(W, high)}[m]", "[p2][m]alphamerge[man]", f"[b2][man]overlay=0:{top}:shortest=1[base]"]
    return ";".join(g), [["-i", info["cutout"]["path"]]]


def _popcutout(ass, words, title, dur, info, captions):
    f, space, wide = face("Archivo-Black"), -0.045, 1.2
    turns, starts = (0, 192, -62, 96), []                               # orange, blue, pink, green
    ps = phrases(words, f, 86, space, width=900 / wide, lines=2, upper=True) if words and covered(f, words) else []
    for i, p in enumerate(ps):
        starts.append(p["s"] if i else 0.0)
        if not captions:
            continue
        for n, ln in enumerate(p["lines"]):
            what, px, a = said(ln), p["px"], ln[0]["s"]
            bw, bh, y = f.width(what, px, space) * wide + 56, 1.3 * px, 1400 + (n - (len(p["lines"]) - 1) / 2) * 1.3 * p["px"]
            hit = f"\\org(540,1400)\\frz3\\t(0,1,\\frz3)"
            start = "\\fscx{0:.0f}\\fscy{1:.0f}\\t(0,190,0.5,\\fscx{2:.0f}\\fscy100)"
            put(ass, a, p["until"], 540, y, f"\\bord0\\shad0\\1c&H{'FFFFFF' if n else '111111'}&{hit}{start.format(140, 140, 100)}\\p1", f"m 0 0 l {bw:.0f} 0 l {bw:.0f} {bh:.0f} l 0 {bh:.0f}", 3)
            put(ass, a, p["until"], 540, y, look(f, px, space, "111111" if n else "FFFFFF", extra=hit + start.format(140 * wide, 140, 100 * wide)), what, 4)
    if captions and words and not ps:
        simple(ass, words, 1400)
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1260 if captions else H - 120, "pic")]
    gain = min(1.9, max(1.0, 112 / max(1.0, info["cutout"]["light"])))
    g += [f"[pic]lutyuv=y='{lift(gain * 1.15)}':u=128:v=128:enable='not({slides(info)})',eq=contrast=1.12:enable='not({slides(info)})'[lit]", mask(3), f"[m0]{solid()}[m]", f"[m1]{around(12)}[e]", f"[m2]{soft(26, 0.5, 18)}[s]",
          "[lit][m]alphamerge[man]", plain("FFFFFF", dur, "white"), "[white][man]overlay=0:0:shortest=1[card]", "[card][e]alphamerge[cut]",
          plain("40001A", dur, "ink"), "[ink][s]alphamerge[dim]",
          f"[2:v]fps=30,setsar=1,format=yuv420p,hue=h='{steps([(s, turns[i % 4]) for i, s in enumerate(starts)])}'[bg]", "[bg][dim]overlay=0:0:shortest=1[b1]", "[b1][cut]overlay=0:0:shortest=1[base]"]
    return ";".join(g), [["-i", info["cutout"]["path"]], loop("popdots", dur)]


def _neonoutline(ass, words, title, dur, info, captions):
    f, space, line = face("TiltNeon-Regular"), 0.0, 1.14
    if captions and words and not covered(f, words):
        simple(ass, words, 1420)
    elif captions and words:
        for p in phrases(words, f, 98, space, width=920, lines=2):
            px = p["px"]
            for w, x, y, wide, _ in places(p, f, space, top=1420 - len(p["lines"]) * line * px / 2, line=line):
                cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
                put(ass, p["s"], w["s"], cx, cy, look(f, px, space, "EAFFFF", 0.22), w["w"], 3)
                for blur, color, alpha in ((26, "0090FF", 0.8), (7, "19E3FF", 0.8)):
                    put(ass, w["s"], p["until"], cx, cy, look(f, px, space, color, alpha, f"\\bord3\\3c&H{color[4:6]}{color[2:4]}{color[0:2]}&\\3a&H50&\\blur{blur}"), w["w"], 2)
                put(ass, w["s"], p["until"], cx, cy, look(f, px, space, "EAFFFF", extra="\\1a&H90&\\t(60,61,\\1a&H00&)\\t(100,101,\\1a&H90&)\\t(140,141,\\1a&H00&)"), w["w"], 4)
    on = "gte(t,0.7)+between(t,0.1,0.16)+between(t,0.26,0.4)+between(t,0.5,0.56)"        # the tube flickers on
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1260 if captions else H - 120, "pic"), f"[pic]{light(info)},split[p1][p2]",
         # the room goes dark, blue on the left and pink on the right
         "[p1]lutyuv=y='16+(val-16)*0.42'[dark]", f"color=c=black:s={W}x2:r=30:d=0.03,format=rgba,geq=r='255*gt(X,{W // 2})':g='160*lt(X,{W // 2})':b=230:a='80*pow(abs(X/{W}-0.5)*2,0.8)',scale={W}:{H}:flags=neighbor,format=yuva420p,split[t1][t2]",
         "[dark][t1]overlay=0:0[room]",
         mask(3), f"[m0]{solid()}[m]", f"[m1]{around(7)}[e]",
         "[m2]scale=270:480:flags=bilinear,split[g1][g2]", "[g1]gblur=sigma=5,format=gbrp,lutrgb=r='val*0.95':g='val*0.16':b='val*0.86'[near]", "[g2]gblur=sigma=20,format=gbrp,lutrgb=r='val*0.66':g='val*0.16':b='val*0.95'[far]",
         f"[near][far]blend=all_mode=screen,format=yuv444p,hue=h='18*sin(t*0.9)',scale={W}:{H}:flags=bilinear:out_range=tv,format=yuv420p,lutyuv=y='max(val-16,0)'[glow]",
         f"[room]format=yuv420p[r1];[r1][glow]blend=c0_mode=addition:c1_mode=grainmerge:c2_mode=grainmerge:shortest=1:enable='{on}'[b1]", plain("FFF2FF", dur, "white"), "[white][e]alphamerge[tube]", f"[b1][tube]overlay=0:0:shortest=1:enable='{on}'[b2]",
         "[p2][t2]overlay=0:0[tinted]", "[tinted][m]alphamerge[man]", "[b2][man]overlay=0:0:shortest=1[b3]", shade(0.58, 0.75, "b3", "base", "8,2,24")]
    return ";".join(g), [["-i", info["cutout"]["path"]]]


def _ghostwords(ass, words, title, dur, info, captions):
    """The whole subtitle in large soft lines behind the speaker: the line being spoken is bright, the two before it fade."""
    f, small, high, line, space = face("InterTight-ExtraBold"), face("InterTight-Bold"), 1440, 111, -0.055
    top = H - high
    if captions and words and not covered(f, words):
        simple(ass, words, 1470, 72)
    elif captions and words:
        back, cap, (runs, hidden) = ass.mask(H), cap_height(f), on_slides(words, info)
        for last, ws in hidden:
            caps(Until(ass, last), ws, small, 74, -0.035, 1470, glow=(12, 0.6, 2))
        for run in runs:
            ps = phrases(run, f, 111, space, width=1000, most=4)
            last = gone(run[0]["s"], info, dur)
            def foot(p):
                return head_top(info, p["s"], p["until"], top, high) + 0.34 * cap * p["px"]
            feet = [foot(p) for p in ps]
            # the lines move up just before the next one begins, so that they never lie on top of each other
            turn = [max(q["s"] - 0.2, o["lines"][0][-1]["s"] + 0.06) if o else q["s"] for o, q in zip([None, *ps], ps)]
            shown = [(1.0, 0.0), (0.5, 2.0), (0.22, 5.0)]                     # how visible and how soft a line is, by age
            for i, p in enumerate(ps):
                px = p["px"]
                off = ((f.up + f.down) / 2 - f.up + cap / 2) * px - cap * px
                for w, x in row(p["lines"][0], f, px, space):
                    for age in range(3):
                        if i + age >= len(ps):
                            break
                        q = ps[i + age]
                        a = w["s"] if age == 0 else turn[i + age]
                        b = turn[i + age + 1] if i + age + 1 < len(ps) else min(last, q["until"])
                        b = min(b, last)
                        if age == 0 and b - p["e"] > 1.6:
                            b = p["e"] + 1.6
                        y = feet[i + age] + off - age * line
                        if y < 60:
                            break
                        alpha, blur = shown[age]
                        if age == 0:
                            tags, move = fade(110), (0, 26, 160)
                        else:
                            was_alpha, was_blur = shown[age - 1]
                            tags = f"\\1a&H{round(255 * (1 - was_alpha)):02X}&\\blur{was_blur}\\t(0,200,0.6,\\1a&H{round(255 * (1 - alpha)):02X}&\\blur{blur})"
                            move = (0, feet[i + age - 1] + off - (age - 1) * line - y, 200)
                        if age == 0:
                            put(back, a, b, x, y + 5, look(f, px, space, "6A3208", extra="\\blur16" + fade(110, 0.55)), w["w"], 1, move=move)
                        put(back, a, b, x, y, look(f, px, space, extra=tags), w["w"], 3, move=move)
    g = [r.SRC, *r._picture(info, cover(info, W, high), W, high, 100, 880 if captions else high - 120, "pic"), f"[pic]{light(info, 1.08)},colorbalance=rm=0.05:bm=-0.05[lit]",
         mask(2), f"[m0]{solid(W, high)}[m]", f"[m1]{soft(36, 0.4).replace(f'scale={W}:{H}', f'scale={W}:{high}')}[s]", "[lit][m]alphamerge[man]",
         f"color=c=0x5A2806:s={W}x{high}:r=30:d={dur + 1:.2f},format=yuv420p[ink]", "[ink][s]alphamerge[dim]",
         f"[2:v]setsar=1,format=yuv420p,loop=loop=-1:size=1,setpts=N/30/TB,trim=duration={dur + 1:.2f}[b0]", f"[b0]{'[MASK]' if ass.second else 'null'}[b1]",
         f"[b1][dim]overlay=0:{top}:shortest=1[b2]", f"[b2][man]overlay=0:{top}:shortest=1[base]"]
    return ";".join(g), [["-i", info["cutout"]["path"]], still("ghostwords")]


HOLD = 13 / 30                                                          # how long the picture stands still


def moments(words: list[dict], dur: float) -> list[dict]:
    """When the picture freezes: on a strong word, not in the first second and with some seconds in between.
    {"a": the freeze, "b": back to normal, "say": the big words, "until": when those go}."""
    f, out, free = face("Inter-Bold"), [], 1.2
    ps = phrases(words, f, 78, -0.04, width=880, most=6)
    for n, p in enumerate(ps):
        ws = p["lines"][0]
        i = key(ws)
        a = round(ws[i]["s"] * 30) / 30
        if not strong(ws[i]) or len(ws[i]["w"]) < 4 or a < free or a > dur - 1.4 or p["until"] - a < HOLD + 0.7:
            continue
        b = next((q["until"] for q in ps[n:] if q["until"] - a >= 2.2), dur)
        b = min(b, a + 3.6, dur)
        out.append({"a": a, "b": dur if dur - b < 0.7 else b, "say": ws[i:], "until": min(p["until"], dur)})
        free = b + 3.4
    if not out and dur > 3:
        a = round(dur * 0.4 * 30) / 30
        out = [{"a": a, "b": min(dur, a + 2.6), "say": [], "until": a}]
    return out[:12]


def _freezepaint(ass, words, title, dur, info, captions):
    f, big = face("Inter-Bold"), face("Anton-Regular")
    segs = moments(words if covered(f, words) and covered(big, words) else [], dur)
    if captions and words and not (covered(f, words) and covered(big, words)):
        simple(ass, words, 1400)
    elif captions and words:
        taken = {id(w) for s in segs for w in s["say"]}
        for p in phrases(words, f, 78, -0.04, width=880, most=6):
            mine = next((s for s in segs if s["say"] and abs(s["say"][-1]["e"] - p["lines"][0][-1]["e"]) < 1e-6), None)
            for w, x, y, wide, _ in places(p, f, -0.04, top=1400 - 0.6 * p["px"], line=1.2):
                if mine and w["s"] >= mine["say"][0]["s"] - 1e-6:
                    continue
                until, cy = mine["a"] if mine else p["until"], y + (f.up + f.down) * p["px"] / 2
                put(ass, w["s"], until, x + wide / 2, cy + 3, look(f, p["px"], -0.04, "000000", 0.9, "\\blur11"), w["w"], 1)
                put(ass, w["s"], until, x + wide / 2, cy, look(f, p["px"], -0.04), w["w"], 3)
        for s in segs:
            if s["say"]:
                lines, px = wrap(said(s["say"]).upper(), big, 230, 0, 900, 2)
                for i, what in enumerate(lines):
                    y = 1330 + (i - (len(lines) - 1) / 2) * 1.06 * px
                    for dy, color, layer in ((10, "101010", 5), (0, "FFFFFF", 6)):
                        put(ass, s["a"] + HOLD, s["until"], 540, y + dy, look(big, px, 0, color, extra=f"\\org(540,1330)\\frz4\\fscx145\\fscy145\\t(0,170,0.5,\\fscx100\\fscy100)"), what, layer)
    for s in segs:                                                      # a white flash when it freezes
        ass.add(s["a"], s["a"] + 0.1, f"{{\\an7\\pos(0,0)\\bord0\\shad0\\1c&HFFFFFF&\\1a&H20&\\t(0,90,\\1a&HFF&)\\p1}}m 0 0 l {W} 0 l {W} {H} l 0 {H}", layer=8)
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1300 if captions else H - 120, "pic")]
    dark = shade(0.56, 0.6, "plain", "calm") if captions else "[plain]null[calm]"
    if not segs:
        return ";".join(g + ["[pic]null[plain]", dark, "[calm]null[base]"]), []
    z = "scale=1166:2074:flags=bilinear,crop=1080:1920:43:107"
    # leaving pictures out and filling the gap with the last one makes it stand still; the mask gets the same
    stop = "select='not(" + r.summed([f"between(t,{s['a'] + 0.017:.3f},{s['a'] + HOLD - 0.017:.3f})" for s in segs]) + ")',fps=30"
    frozen = r.summed([f"between(t,{s['a'] - 0.01:.3f},{s['a'] + HOLD - 0.017:.3f})" for s in segs])
    on = r.summed([f"between(t,{s['a'] - 0.01:.3f},{s['b'] - 0.017 if s['b'] < dur else dur + 1:.3f})" for s in segs])
    g += ["[pic]split[plain][p1]", dark, f"[p1]{stop},{z},split[z1][z2]", "[z1]lutyuv=y='16+(val-16)*0.4':u=128:v=128[b0]",
          f"[2:v]setsar=1,format=yuv420p,split={len(segs)}" + "".join(f"[k{i}]" for i in range(len(segs)))]
    for i, s in enumerate(segs):
        t = s["a"] + HOLD
        g += [f"[k{i}]setpts=PTS-STARTPTS+{t:.3f}/TB,tpad=stop_mode=clone:stop_duration={max(0.1, s['b'] - t):.3f}[c{i}]",
              f"[b{i}][c{i}]overlay=0:0:eof_action=pass:enable='between(t,{t - 0.01:.3f},{s['b']:.3f})'[b{i + 1}]"]
    g += [mask(2), f"[m0]{stop},{solid()},{z}[m]", f"[m1]{stop},{around(10)},{z}[e]", f"[z2]{light(info)},lutyuv=u=128:v=128:enable='{frozen}'[lit]", "[lit][m]alphamerge[man]", plain("FFFFFF", dur, "white"),
          "[white][man]overlay=0:0:shortest=1[card]", "[card][e]alphamerge[cut]", f"[b{len(segs)}][cut]overlay=0:0:shortest=1[w1]", shade(0.62, 0.6, "w1", "wild") if captions else "[w1]null[wild]",
          f"[calm][wild]overlay=0:0:eof_action=pass:enable='{on}'[base]"]
    return ";".join(g), [["-i", info["cutout"]["path"]], ["-i", str(LOOPS / "strokes.mp4")]]


BUILDERS = {"infront": _infront, "behindspeaker": _behindspeaker, "popcutout": _popcutout, "neonoutline": _neonoutline, "ghostwords": _ghostwords, "freezepaint": _freezepaint}


def cut_plan(fmt: str, info: dict, words: list[dict], dur: float) -> dict:
    """What cutout.make needs to know for a design: its cut of the picture, the size of the mask and which seconds count."""
    w, h = SHAPES.get(fmt, (W, H))
    plan = {"crop": cover(info, w, h) if fmt in SHAPES else r._cover_crop(info), "w": 288, "h": round(288 * h / w / 32) * 32, "soft_top": fmt in SHAPES}
    if fmt == "freezepaint":
        f, big = face("Inter-Bold"), face("Anton-Regular")
        plan["spans"] = [(s["a"] - 0.1, s["b"] + 0.1) for s in moments(words if covered(f, words) and covered(big, words) else [], dur)]
    return plan
