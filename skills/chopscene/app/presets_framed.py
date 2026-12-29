"""Preset designs with a background around the video, and full-screen ones with a strong title look. Loaded by presets.py.

The backgrounds are pictures in frames/ and loops in loops/, drawn by tools/make_design_frames.py with the same positions."""
from __future__ import annotations

import math
import re
from pathlib import Path

from . import render as r
from .presets import H, W, Face, cover, covered, face, look, phrases, places, simple
from .presets_captions import fade, key, pop, put, strong
from .presets_drawn import ink
from .presets_moving import loop
from .presets_titles import caps, plain_title, shape, veil, wrap

FRAMES = Path(__file__).resolve().parent.parent / "frames"
FULL, FRAMED = "With title", "Framed"
PRESETS = [
    {"id": "swissred", "group": FULL, "name": "Swiss Red", "tagline": "Black and white video with the title on a big red block."},
    {"id": "liquidglass", "group": FULL, "name": "Liquid Glass", "tagline": "Title and captions on a frosted glass panel."},
    {"id": "bordeaux", "group": FULL, "name": "Bordeaux", "tagline": "The video sinks into wine red, with a large italic title."},
    {"id": "duotone", "group": FULL, "name": "Duotone", "tagline": "Indigo and coral picture with a huge poster title."},
    {"id": "chatbubbles", "group": "Captions", "name": "Chat Bubbles", "tagline": "What is said appears as chat messages. No title."},
    {"id": "camcorder", "group": FULL, "name": "Camcorder", "tagline": "Old home video look with REC, a running clock and the title."},
    {"id": "nowplaying", "group": FRAMED, "name": "Now Playing", "tagline": "Like a music player, with the title and a progress bar."},
    {"id": "holographic", "group": FRAMED, "name": "Holographic", "tagline": "Shimmering pastel foil around the video."},
    {"id": "haloedge", "group": FRAMED, "name": "Halo Edge", "tagline": "A ring of rainbow light turns around the video."},
    {"id": "voltage", "group": FRAMED, "name": "Voltage", "tagline": "Electric green light pulses behind the video."},
    {"id": "neonnight", "group": FRAMED, "name": "Neon Night", "tagline": "A pink neon tube around the video, glowing letters."},
    {"id": "voicering", "group": FRAMED, "name": "Voice Ring", "tagline": "The speaker in a circle, with bars that move while they talk."},
    {"id": "peachhaze", "group": FRAMED, "name": "Peach Haze", "tagline": "Soft drifting peach colours and an arched picture."},
    {"id": "titanium", "group": FRAMED, "name": "Titanium", "tagline": "Dark metal with a silver title that gleams."},
    {"id": "midnightgold", "group": FRAMED, "name": "Midnight Gold", "tagline": "Deep blue with fine gold lines and elegant capitals."},
    {"id": "film35", "group": FRAMED, "name": "35mm Film", "tagline": "Warm old film with a light leak and yellow italic captions."},
    {"id": "papereditorial", "group": FRAMED, "name": "Paper Editorial", "tagline": "A magazine page with a large serif headline."},
    {"id": "frontpage", "group": FRAMED, "name": "Front Page", "tagline": "A newspaper front page with a dotted black and white picture."},
    {"id": "instantphoto", "group": FRAMED, "name": "Instant Photo", "tagline": "A taped instant photo with handwritten captions."},
    {"id": "torncollage", "group": FRAMED, "name": "Torn Collage", "tagline": "Torn coloured paper with marker writing."},
    {"id": "nordiccalm", "group": FRAMED, "name": "Nordic Calm", "tagline": "Quiet, light and simple in soft green."},
    {"id": "bento", "group": FRAMED, "name": "Bento", "tagline": "Tidy colourful boxes: title, clock, video and captions."},
    {"id": "posterdot", "group": FRAMED, "name": "Poster Dot", "tagline": "A big orange dot and heavy poster letters."},
    {"id": "neobrutal", "group": FRAMED, "name": "Neo Brutal", "tagline": "Bright yellow, thick black borders and hard shadows."},
    {"id": "seventiessun", "group": FRAMED, "name": "Seventies Sun", "tagline": "Warm rainbow arches from the seventies."},
    {"id": "retrodesktop", "group": FRAMED, "name": "Retro Desktop", "tagline": "Old computer windows, the captions get typed."},
]
NO_TITLE = {"chatbubbles"}
# where the video goes: width, height, x, y
BOX = {
    "nowplaying": (860, 860, 110, 170), "holographic": (900, 900, 90, 470), "haloedge": (896, 896, 92, 478), "voltage": (920, 850, 80, 490), "neonnight": (834, 816, 123, 527),
    "voicering": (770, 770, 155, 475), "peachhaze": (860, 860, 110, 500), "titanium": (960, 960, 60, 430), "midnightgold": (860, 860, 110, 498), "film35": (984, 1500, 48, 210),
    "papereditorial": (920, 730, 80, 646), "frontpage": (940, 790, 70, 566), "instantphoto": (770, 830, 151, 415), "torncollage": (840, 816, 120, 490), "nordiccalm": (900, 860, 90, 490),
    "bento": (980, 700, 50, 524), "posterdot": (700, 700, 330, 680), "neobrutal": (872, 772, 78, 488), "seventiessun": (800, 880, 140, 500), "retrodesktop": (872, 800, 74, 274),
    "bordeaux": (1080, 1090, 0, 0),
}
SHAPES = {k: v[:2] for k, v in BOX.items()}


# --------------------------------------------------------------------------- #
# tools
# --------------------------------------------------------------------------- #
def block(title: str, f: Face, px: float, space: float, width: float, high: float, line: float, most: int = 6) -> tuple[list[str], float]:
    """A title as lines that fit into width x high."""
    for k in range(40):
        lines, size = wrap(title, f, px * 0.95 ** k, space, width, most)
        if len(lines) * line * size <= high:
            break
    return lines, size


def heading(font: str, px: float, space: float, area: tuple, color: str, *, line: float = 1.08, left: bool = False, upper: bool = False, top: bool = False, turn: float = 0,
            tags: str = "", back: list = (), rise: bool = True, layer: int = 6):
    """Writes the title into `area` = (x, y, width, height), in its middle or from its `top` down. `back` = extra soft copies behind it: (colour, alpha, blur)."""
    def write(ass, title, dur):
        f, (ax, ay, aw, ah) = face(font), area
        lines, size = block(title, f, px, space, aw, ah, line)
        y = ay + (0 if top else (ah - len(lines) * line * size) / 2)
        mx, my = ax + aw / 2, ay + ah / 2
        for i, what in enumerate(lines):
            x, ty = (ax if left else mx), y + (i + 0.5) * line * size
            if turn:
                c, s, dx, dy = math.cos(math.radians(turn)), math.sin(math.radians(turn)), x - mx, ty - my
                x, ty = mx + dx * c + dy * s, my - dx * s + dy * c
            more = tags + (f"\\frz{turn}" if turn else "")
            for color2, alpha, blur in back:
                put(ass, 0, dur, x, ty, look(f, size, space, color2, alpha, f"\\blur{blur}\\fad(300,0)" + more), what, layer - 1, an=4 if left else 5)
            put(ass, 0.1 * i if rise else 0, dur, x, ty, look(f, size, space, color, extra=(fade(380) if rise else "") + more), what, layer, move=(0, 34, 420) if rise else None, an=4 if left else 5)
        return lines, size, y
    write.font, write.upper = font, upper
    return write


def rounded(w: int, h: int, top: float, bottom: float) -> str:
    """A still mask (white = visible) with round corners."""
    return (f"color=c=black:s={w}x{h}:r=30:d=0.03,format=gray,geq=lum='st(0,if(lt(Y,{h / 2}),{top},{bottom}))*0+255*clip(0.5+ld(0)-hypot(max(abs(X+0.5-{w / 2})-{w / 2}+ld(0),0),"
            f"max(abs(Y+0.5-{h / 2})-{h / 2}+ld(0),0)),0,1)'")


def still(name: str) -> list[str]:
    return ["-i", str(FRAMES / f"{name}.webp")]


STILL = "scale=in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p,loop=-1:1,setpts=N/30/TB,setsar=1,fps=30"


def framed(name: str, title_draw, caps_draw, font: str, *, at: tuple, corner: tuple | None = None, back: str | None = None, moving: bool = False, grade: str = "", turn: float = 0, front: str = ""):
    """A builder for a design with a background. `at` = height and size of simple captions, `corner` = round corners (top, bottom), `front` = filters
    from [v0] to [v1] that change the finished video box."""
    w, h, x, y = BOX[name]

    def build(ass, words, title, dur, info, captions):
        title = " ".join(r._esc(title).split())
        if title:
            t = title.upper() if title_draw.upper else title
            title_draw(ass, t, dur) if face(title_draw.font).has(t) else plain_title(ass, title, dur, 290)
        if captions and words:
            simple(ass, words, *at) if not covered(face(font), words) else caps_draw(ass, words, dur)
        g = [r.SRC, *r._picture(info, cover(info, w, h), w, h, 0, h, "pic"), f"[pic]{grade or 'null'}[v0]", front or "[v0]null[v1]"]
        px, py = x, y
        if turn:
            c, s = abs(math.cos(math.radians(turn))), abs(math.sin(math.radians(turn)))
            ow, oh = 2 * math.ceil((w * c + h * s) / 2 + 1), 2 * math.ceil((h * c + w * s) / 2 + 1)
            px, py = round(x + (w - ow) / 2), round(y + (h - oh) / 2)
        if corner or turn:
            g += [f"{rounded(w, h, *(corner or (2, 2)))}[m]", "[v1][m]alphamerge[v2]", f"[v2]rotate={math.radians(turn):.5f}:ow={ow}:oh={oh}:c=black@0[v3]" if turn else "[v2]null[v3]"]
        else:
            g.append("[v1]null[v3]")
        if moving:
            hh = {"haloedge": (1080, 386)}.get(name)                    # a loop that only fills a part of the screen
            g.append("[1:v]fps=30,setsar=1,format=yuv420p," + (f"pad={W}:{H}:0:{hh[1]}:0x050507" if hh else f"scale={W}:{H}:flags=bicubic") + "[back]")
        else:
            g.append(f"[1:v]{STILL}[back]")
        g.append(f"[back][v3]overlay={px}:{py}:shortest=1[base]")
        return ";".join(g), [loop(name, dur) if moving else still(back or name)]
    return build


def _c(font: str, px: float, space: float, y: float, **kw):
    kw = {"glow": (), **kw}
    return lambda ass, words, dur: caps(ass, words, face(font), px, space, y, **kw)


def full(draw, font: str, *, at: tuple, title_draw=None, dark: list, plain: list | None = None, keep: int, grade: str = "", upper: bool = False):
    """A builder for a design where the video fills the screen. `dark` = colour over the picture with a title, `plain` without one."""
    def build(ass, words, title, dur, info, captions):
        title = " ".join(r._esc(title).split())
        if title and title_draw:
            t = title.upper() if title_draw.upper else title
            title_draw(ass, t, dur) if face(title_draw.font).has(t) else plain_title(ass, title, dur, 1240)
        if captions and words:
            simple(ass, words, *at) if not covered(face(font), words) else draw(ass, words, dur, title)
        g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, keep if captions or title else H - 120, "pic"), f"[pic]{grade or 'null'}[full]"]
        over = dark if title or not title_draw else plain if captions else None
        g.append(veil(over, "full", "base") if over and (captions or title) else "[full]null[base]")
        return ";".join(g), []
    return build


K = (0, 0, 0)


def gleam(ass, dur: float, f: Face, px: float, space: float, what: str, x: float, y: float, every: float = 4.0, an: int = 5) -> None:
    """A soft light that runs over a line of text now and then."""
    t = 0.9
    while t < dur - 0.2:
        for w, alpha in ((170, 0.3), (100, 0.35), (40, 0.5)):
            put(ass, t, min(dur, t + 1.3), x, y, look(f, px, space, "FFFFFF", alpha, f"\\clip({-w - 80},0,-80,{H})\\t(0,1300,\\clip({W + 80 - w // 2},0,{W + 80 + w // 2},{H}))"), what, 7, an=an)
        t += every


# --------------------------------------------------------------------------- #
# full screen
# --------------------------------------------------------------------------- #
def _swissred_title(ass, title, dur):
    f = face("InterTight-ExtraBold")
    lines, px = block(title, f, 104, -0.055, 720, 430, 0.95)
    high = len(lines) * 0.95 * px + 90
    top = 1040 + max(0, (420 - high) / 2) if high < 420 else 1040
    shape(ass, 0, dur, 0, top, 830, high, "F0231A", layer=4, tags=f"\\clip(0,0,1,{H})\\t(0,420,0.5,\\clip(0,0,840,{H}))")
    for i, what in enumerate(lines):
        put(ass, 0.15, dur, 60, top + 42 + (i + 0.5) * 0.95 * px, look(f, px, -0.055, extra=fade(280)), what, 5, move=(-60, 0, 360), an=4)


_swissred_title.font, _swissred_title.upper = "InterTight-ExtraBold", False


def _liquidglass(ass, words, title, dur, info, captions):
    f, g, title = face("Inter-Bold"), face("Inter-SemiBold"), " ".join(r._esc(title).split())
    lines, tp = ([], 0) if not title else block(title, g, 44, -0.02, 850, 110, 1.22, 2) if g.has(title) else ([], 0)
    head = (len(lines) * 1.22 * tp + 24) if lines else 0
    show = bool(captions and words) or bool(lines)
    high = 2 * round((58 + head + (196 if captions and words else 0) + 46) / 2)
    x, w, y = 60, 960, 1530 - high
    if title and not lines:
        plain_title(ass, title, dur, 1000)
    if show:
        # bright edges, a light gradient and a gleam that crosses the panel
        ring = [(0, "FFFFFF", 0.55, 2), (4, "FFFFFF", 0.14, 10)]
        for inset, color, alpha, wide in ring:
            pen = _round_pen(x + inset, y + inset, w - 2 * inset, high - 2 * inset, 60 - inset)
            ink(ass, 0, dur, pen, color, 3, f"\\1a&HFF&\\bord{wide / 2}\\3c&HFFFFFF&\\3a&H{round(255 * (1 - alpha)):02X}&" + ("\\blur5" if wide > 4 else ""))
        inside = _round_pen(x, y, w, high, 60)
        t = 0.6
        while t < dur:
            ass.add(t, min(dur, t + 2.6), f"{{\\an7\\move(-500,0,1500,0,0,2600)\\bord0\\shad0\\1c&HFFFFFF&\\1a&HD0&\\blur14\\p1}}m 0 {y + high + 40} l 150 {y + high + 40} l 290 {y - 40} l 140 {y - 40}", layer=2)
            t += 5
        ty = y + 52
        for i, what in enumerate(lines):
            put(ass, 0, dur, x + 58, ty + (i + 0.5) * 1.22 * tp, look(g, tp, -0.02, alpha=0.84, extra="\\fad(250,0)"), what, 5, an=4)
        if captions and words and not covered(f, words):
            simple(ass, words, round(y + 58 + head + 90), 62)
        elif captions and words:
            caps(ass, words, f, 80, -0.045, y + 58 + head + 92, line=1.12, lines=2, left=x + 58, width=840, wait=0.42, glow=())
        graph = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, y - 20, "pic"), "[pic]split[p][q]",
                 f"[q]crop={w}:{high}:{x}:{y},scale={w // 6}:{high // 6 // 2 * 2},gblur=sigma=5,scale={w}:{high}:flags=bicubic,lutyuv=y='clip(val*1.12+22,16,235)',eq=saturation=1.5[blur]",
                 f"{rounded(w, high, 60, 60)}[m]", "[blur][m]alphamerge[glass]", f"[p][glass]overlay={x}:{y}[base]"]
        # the gleam must stay inside the panel
        ass.events = [e.replace("\\blur14\\p1", f"\\blur14\\clip({inside})\\p1") for e in ass.events]
    else:
        graph = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, H - 120, "base")]
    return ";".join(graph), []


def _round_pen(x: float, y: float, w: float, h: float, corners) -> str:
    """A rectangle with round corners in screen coordinates; `corners` = one size or (top left, top right, bottom right, bottom left)."""
    a, b, c, d = corners if isinstance(corners, tuple) else (corners,) * 4
    k = 0.4477
    p = lambda u, v: f"{x + u:.1f} {y + v:.1f}"                          # noqa: E731
    return (f"m {p(a, 0)} l {p(w - b, 0)} b {p(w - b * k, 0)} {p(w, b * k)} {p(w, b)} l {p(w, h - c)} b {p(w, h - c * k)} {p(w - c * k, h)} {p(w - c, h)} "
            f"l {p(d, h)} b {p(d * k, h)} {p(0, h - d * k)} {p(0, h - d)} l {p(0, a)} b {p(0, a * k)} {p(a * k, 0)} {p(a, 0)}")


_bordeaux_title = heading("BodoniModa-Italic", 108, -0.035, (60, 1100, 960, 236), "FFD9D2", line=1.08)


def _bordeaux(ass, words, title, dur, info, captions):
    title = " ".join(r._esc(title).split())
    if title:
        if face("BodoniModa-Italic").has(title):
            _bordeaux_title(ass, title, dur)
            shape(ass, 0.2, dur, 500, 1356, 80, 2, "FFD9D2", layer=4, tags="\\fad(400,0)")
        else:
            plain_title(ass, title, dur, 1210)
    if captions and words:
        f, y = face("Jost-Medium"), 1425 if title else 1300
        simple(ass, words, y, 66) if not covered(f, words) else caps(ass, words, f, 64, 0.02, y, color="FFD9D2", soft=300, glow=())
    g = [r.SRC, *r._picture(info, cover(info, W, 1090), W, 1090, 60, 860, "pic"), f"[pic]eq=saturation=0.9,pad={W}:{H}:0:0:0x470A18[p]",
         veil([(700, 0x47, 0x0A, 0x18, 0), (1086, 0x47, 0x0A, 0x18, 1), (1920, 0x2C, 0x05, 0x10, 1)], "p", "base")]
    return ";".join(g), []


def _duotone_title(ass, title, dur):
    f = face("LeagueGothic-Regular")
    lines, px = block(title, f, 215, -0.01, 940, 540, 0.86, 5)
    y = 1550 - len(lines) * 0.86 * px
    for i, what in enumerate(lines):
        a, b = y + i * 0.86 * px, y + (i + 1) * 0.86 * px
        put(ass, 0.1 * i, dur, 64, (a + b) / 2, look(f, px, -0.01, "FF8A5C" if i == len(lines) - 1 and i else "FFE9D6", extra=f"\\clip(0,{a - 4:.0f},{W},{b + 4:.0f})"), what, 5, move=(0, 0.9 * px, 360), an=4)
    return y


_duotone_title.font, _duotone_title.upper = "LeagueGothic-Regular", True


def _duotone(ass, words, title, dur, info, captions):
    title, y = " ".join(r._esc(title).split()), 1400.0
    if title:
        if face("LeagueGothic-Regular").has(title.upper()):
            y = _duotone_title(ass, title.upper(), dur) - 62
        else:
            plain_title(ass, title, dur, 1400)
            y = 1230
    f = face("Barlow-Bold")
    if captions and words:
        simple(ass, words, round(y), 70) if not covered(f, words) else caps(ass, words, f, 72, -0.02, y, color="FFE9D6", left=70, width=900, glow=(9, 0.8, 2))
    # every grey turns into a colour between indigo and coral: worked out for each plane from the brightness alone
    v = "clip((val-16)/219*1.55-0.06,0,1)"
    red, green, blue = f"max(255*{v},38)", f"max(92*{v},13)", f"max(71*{v},145)"
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 860 if title else 1300, "pic"), "[pic]format=gray,split=3[a][b][c]",
         f"[a]lut=c0='16+219/255*(0.2126*{red}+0.7152*{green}+0.0722*{blue})'[y]",
         f"[b]scale={W // 2}:{H // 2},lut=c0='128+224/255*(-0.1146*{red}-0.3854*{green}+0.5*{blue})'[u]",
         f"[c]scale={W // 2}:{H // 2},lut=c0='128+224/255*(0.5*{red}-0.4542*{green}-0.0458*{blue})'[v]", "[y][u][v]mergeplanes=0x001020:yuv420p[base]"]
    return ";".join(g), []


def _chatbubbles(ass, words, dur, title):
    f, px, space, line = face("Inter-Medium"), 60, -0.03, 1.24
    ps = phrases(words, f, px, space, width=720, lines=2, most=9)
    out, mine = [], False
    for i, p in enumerate(ps):
        out.append({"s": p["s"], "lines": [" ".join(w["w"] for w in ln) for ln in p["lines"]], "px": p["px"], "me": mine})
        last = next((w for w in words if abs(w["s"] - p["lines"][-1][-1]["s"]) < 0.001), None)
        if (last and re.search(r"[.!?…]$", last["w"])) or (i + 1 < len(ps) and ps[i + 1]["s"] - p["e"] > 0.6) or sum(m["me"] == mine for m in out[-3:]) == 3:
            mine = not mine                                              # a new thought comes from the other side
    for m in out:
        m["w"] = max(f.width(x, m["px"], space) for x in m["lines"]) + 84
        m["h"] = len(m["lines"]) * line * m["px"] + 56
    for i, m in enumerate(out):
        x = W - 80 - m["w"] if m["me"] else 64
        y, tail = 1530 - m["h"], (56, 56, 14, 56) if m["me"] else (56, 56, 56, 14)
        for j in range(i, min(i + 6, len(out))):
            a = m["s"] if j == i else out[j]["s"]
            b = out[j + 1]["s"] if j + 1 < len(out) else dur
            push = out[j]["h"] + 26 if j > i else 0
            old, y = y, y - push
            seen = lambda v: min(1.0, max(0.0, (v - 880) / 150))         # noqa: E731  (older messages fade out at the top)
            if seen(old) <= 0:
                break
            move = f"\\move(0,{push:.1f},0,0,0,220)" if push else "\\pos(0,0)"
            for color, layer, alpha, extra in (("000000", 2, 0.3, "\\blur14"), ("0A78FF" if m["me"] else "FFFFFF", 3, 1.0, "")):
                a0, a1 = 255 - round(255 * alpha * seen(old)), 255 - round(255 * alpha * seen(y))
                ass.add(a, b, f"{{\\an7{move}\\bord0\\shad0\\1c&H{color[4:6]}{color[2:4]}{color[0:2]}&\\1a&H{a0:02X}&\\t(0,220,\\1a&H{a1:02X}&){extra}" + ("\\fad(110,0)" if j == i else "")
                        + "\\p1}" + _round_pen(x, y + (10 if layer == 2 else 0), m["w"], m["h"], tail), layer=layer)
            for n, what in enumerate(m["lines"]):
                put(ass, a, b, x + 42, y + 26 + (n + 0.5) * line * m["px"], look(f, m["px"], space, "FFFFFF" if m["me"] else "0C0C0E", seen(old), f"\\t(0,220,\\1a&H{255 - round(255 * seen(y)):02X}&)" + ("\\fad(110,0)" if j == i else "")),
                    what, 4, an=4, move=(0, push, 220) if push else None)


def _camcorder(ass, words, title, dur, info, captions):
    f, title = face("VT323-Regular"), " ".join(r._esc(title).split())

    def tape(a, b, x, y, px, what, o=4, an=4, tags="", move=None):
        for dx, color in ((o, "FF003C"), (-o, "00DCFF")):
            put(ass, a, b, x + dx, y, look(f, px, 0.02, color, 0.75, tags), what, 4, an=an, move=move)
        put(ass, a, b, x, y, look(f, px, 0.02, extra=tags), what, 5, an=an, move=move)
    tape(0, dur, 132, 206, 70, "REC", 3)
    for i in range(math.ceil(dur)):
        shape(ass, i, min(dur, i + 0.5), 74, 187, 38, 38, "FF2A2A", corner=19, layer=5)
        tape(i, min(dur, i + 1), 960, 206, 70, f"{i // 3600:02d}:{i // 60 % 60:02d}:{i % 60:02d}", 3, an=6)
    t = 0.0
    while t < dur:                                                       # a stripe of disturbance wanders down the picture
        ass.add(t, min(dur, t + 8), f"{{\\an7\\move(0,-120,0,2000,0,8000)\\bord0\\shad0\\1c&HFFFFFF&\\1a&HC4&\\blur5\\p1}}m 0 0 l {W} 0 l {W} 40 l 0 40", layer=2)
        t += 8.4
    low = 1290.0
    if title:
        t2 = title.upper()
        if f.has(t2):
            lines, px = block(t2, f, 72, 0.02, 920, 140, 1.0, 2)
            for i, what in enumerate(lines):
                tape(0, dur, 74, 1500 + (i - (len(lines) - 1) / 2) * px, px, what, 3)
        else:
            plain_title(ass, title, dur, 1500)
    if captions and words and not covered(f, words):
        simple(ass, words, 1300)
    elif captions and words:
        for p in phrases(words, f, 122, 0, width=930, lines=2):
            for w, x, y, wide, _ in places(p, f, 0, top=low - len(p["lines"]) * 0.95 * p["px"] / 2, line=0.95, left=74):
                tape(w["s"], p["until"], x, y + (f.up + f.down) * p["px"] / 2, p["px"], w["w"], 4)
    dark = "0.55*clip((Y/1920-0.5)/0.32,0,1)" if captions or title else "0"
    g = [r.SRC, *r._picture(info, r._cover_crop(info), W, H, 120, 1150 if captions else 1380, "pic"),
         "[pic]eq=saturation=1.35:contrast=0.92:brightness=0.03,chromashift=cbh=-8:crh=8[p]",
         f"color=c=black:s=2x{H}:r=30:d=0.03,format=rgba,geq=r=0:g=0:b='30*(1-lt(mod(Y,8),4))':a='255*(1-(1-{dark})*(1-0.2*lt(mod(Y,8),4)))',scale={W}:{H}:flags=neighbor,format=yuva420p[lines]", "[p][lines]overlay=0:0[base]"]
    return ";".join(g), []


# --------------------------------------------------------------------------- #
# framed
# --------------------------------------------------------------------------- #
def _clock(s: float) -> str:
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def _nowplaying(ass, words, title, dur, info, captions):
    f, g, title = face("PlusJakartaSans-Bold"), face("PlusJakartaSans-ExtraBold"), " ".join(r._esc(title).split())
    if title and f.has(title):
        lines, px = block(title, f, 50, -0.035, 860, 110, 1.15, 2)
        for i, what in enumerate(lines):
            put(ass, 0, dur, 110, 1140 + (i - (len(lines) - 1) / 2) * 1.15 * px, look(f, px, -0.035), what, 5, an=4)
    elif title:
        plain_title(ass, title, dur, 1135)
    shape(ass, 0, dur, 110, 1232, 860, 10, "FFFFFF", corner=5, alpha=0.25, layer=4)
    shape(ass, 0, dur, 110, 1232, 860, 10, "FFFFFF", corner=5, layer=5, tags=f"\\fscx1\\t(0,{dur * 1000:.0f},\\fscx100)")
    shape(ass, 0, dur, 0, 0, 26, 26, "FFFFFF", corner=13, layer=6, tags=f"\\move(97,1224,957,1224,0,{dur * 1000:.0f})")
    for i in range(math.ceil(dur)):
        for x, an, what in ((110, 4, _clock(i)), (970, 6, "-" + _clock(max(0, dur - i)))):
            put(ass, i, min(dur, i + 1), x, 1285, look(f, 32, 0, alpha=0.65), what, 5, an=an)
    if captions and words:
        simple(ass, words, 1430, 70) if not covered(g, words) else caps(ass, words, g, 78, -0.04, 1435, line=1.18, lines=2, left=110, width=860, wait=0.4, glow=())
    w, h, x, y = BOX["nowplaying"]
    g2 = [r.SRC, *r._picture(info, cover(info, w, h), w, h, 0, h, "pic"), "[pic]split[p][q]",
          f"[q]crop=480:{h}:190:0,scale=54:96,gblur=sigma=5,scale={W}:{H}:flags=bicubic,lutyuv=y='clip((val-16)*1.5+44,16,150)',eq=saturation=1.9[far]", veil([(0, 0x78, 0x54, 0x2C, 0.5), (1920, 0x26, 0x18, 0x0E, 0.82)], "far", "back"),
          f"{rounded(w, h, 44, 44)}[m]", "[p][m]alphamerge[v]", f"[back][v]overlay={x}:{y}[base]"]
    return ";".join(g2), []


def _voicering(ass, words, dur):
    """Bars around the circle that are long while words are spoken."""
    f, space = face("Outfit-SemiBold"), -0.025
    caps(ass, words, f, 82, space, 1465, wait=0.4, now="FFB35C", glow=(), width=940)


def _loud(words: list[dict], t: float) -> float:
    """About how loud it is at a moment, guessed from the words."""
    for w in words:
        if w["s"] - 0.03 <= t <= w["e"] + 0.12:
            k = (t - w["s"]) / max(0.12, w["e"] - w["s"])
            return max(0.12, min(1.0, 1.1 - 0.75 * k))
    return 0.06


def _ring_bars(ass, words, dur):
    colors = ["FF7F52", "FF8F52", "FF9F52", "FFAF52", "FFBF52", "FFCF52"]
    last, n = 0.06, int(dur * 15)
    for i in range(n + 1):
        t = i / 15
        now = _loud(words, t)
        last = max(now, last * 0.72)
        pens = [[] for _ in colors]
        for k in range(120):
            a = math.radians(k * 3)
            m = min(k, 120 - k)
            h = 12 + 100 * last * (0.35 + 0.65 * abs(math.sin(k * 1.7 + t * 3))) * (1 - 0.35 * m / 60)
            ux, uy, s, c = math.sin(a), -math.cos(a), math.cos(a) * 4.5, math.sin(a) * 4.5
            p = [(540 + ux * d + e * s, 860 + uy * d + e * c) for d, e in ((400, -1), (400 + h, -1), (400 + h, 1), (400, 1))]
            pens[min(5, m // 10)].append("m " + " l ".join(f"{x:.0f} {y:.0f}" for x, y in p))
        for color, pen in zip(colors, pens):
            ink(ass, t, min(dur, t + 1 / 15), " ".join(pen), color, 3)


def _bento_extra(ass, words, dur):
    f = face("InterTight-Bold")
    shape(ass, 0, dur, 714, 170, 316, 330, "FFFFFF", corner=52, layer=3)
    for i in range(math.ceil(dur)):
        put(ass, i, min(dur, i + 1), 758, 262, look(f, 88, -0.05, "111111"), _clock(i), 5, an=4)
    last, hist = 0.06, [0.06] * 18
    for i in range(int(dur * 10) + 1):
        t = i / 10
        last = max(_loud(words, t), last * 0.6)
        hist = hist[1:] + [last * (0.6 + 0.4 * abs(math.sin(i * 1.9)))]
        pen = " ".join("m " + " l ".join(f"{x:.1f} {y:.1f}" for x, y in ((758 + k * 12.8, 412 - 45 * v), (765 + k * 12.8, 412 - 45 * v), (765 + k * 12.8, 412 + 45 * v), (758 + k * 12.8, 412 + 45 * v))) for k, v in enumerate(max(0.1, v) for v in hist))
        ink(ass, t, min(dur, t + 0.1), pen, "111111", 5)


def _bento_title(ass, title, dur):
    shape(ass, 0, dur, 50, 170, 640, 330, "FF5B2E", corner=52, layer=3)
    heading("InterTight-Bold", 72, -0.05, (98, 200, 550, 270), "FFFFFF", line=1.04, left=True, rise=False)(ass, title, dur)


_bento_title.font, _bento_title.upper = "InterTight-Bold", False


def _bento_caps(ass, words, dur):
    shape(ass, 0, dur, 50, 1248, 980, 270, "C9F24B", corner=52, layer=3)
    caps(ass, words, face("InterTight-Bold"), 82, -0.045, 1383, line=1.08, lines=2, left=98, width=880, color="111111", wait=0.3, glow=())


def _with(extra, build):
    """The same design with something drawn that needs all words, also when the captions are off."""
    def run(ass, words, title, dur, info, captions):
        extra(ass, words, dur)
        return build(ass, words, title, dur, info, captions)
    return run


def _titanium_title(ass, title, dur):
    f = face("InterTight-Bold")
    lines, px = block(title, f, 92, -0.045, 940, 230, 1.04)
    y = 285 - len(lines) * 1.04 * px / 2
    steps = [(0.0, (244, 245, 247)), (0.5, (169, 172, 180)), (1.0, (109, 112, 120))]
    for i, what in enumerate(lines):
        cy = y + (i + 0.5) * 1.04 * px
        a, b, n = cy - 0.42 * px, cy + 0.42 * px, 12                     # silver: light at the top, dark below, in thin slices
        for k in range(n):
            q = (k + 0.5) / n
            (p0, c0), (p1, c1) = steps[:2] if q < 0.5 else steps[1:]
            color = "".join(f"{round(u + (v - u) * (q - p0) / (p1 - p0)):02X}" for u, v in zip(c0, c1))
            ya, yb = (0 if k == 0 else round(a + (b - a) * k / n)), (H if k == n - 1 else round(a + (b - a) * (k + 1) / n))
            put(ass, 0, dur, 540, cy, look(f, px, -0.045, color, extra=f"\\clip(0,{ya},{W},{yb})"), what, 5)
        gleam(ass, dur, f, px, -0.045, what, 540, cy)


_titanium_title.font, _titanium_title.upper = "InterTight-Bold", False


def _foil_edge(ass, words, dur):
    """A white, slightly see-through edge around the video."""
    ink(ass, 0, dur, _round_pen(90, 470, 900, 900, 56), "FFFFFF", 3, "\\1a&HFF&\\bord10\\3c&HFFFFFF&\\3a&H40&")


def _peach_caps(ass, words, dur):
    f, space = face("DMSans-SemiBold"), -0.03
    for p in phrases(words, f, 70, space, width=820, most=6):
        px, spots = p["px"], list(places(p, f, space, top=1460 - 0.6 * p["px"], line=1.2))
        a, b = spots[0][1] - 50, spots[-1][1] + spots[-1][3] + 50
        ink(ass, p["s"], p["until"], _round_pen(a, 1391, b - a, 138, 69), "FFFFFF", 3, "\\1a&H48&\\fad(60,0)")
        for w, x, y, wide, _ in spots:
            cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
            put(ass, p["s"], w["s"], cx, cy, look(f, px, space, "4A1F2B", 0.38), w["w"], 5)
            put(ass, w["s"], p["until"], cx, cy, look(f, px, space, "4A1F2B"), w["w"], 5)


def _editorial_title(ass, title, dur):
    f, g = face("InstrumentSerif-Regular"), face("InstrumentSerif-Italic")
    lines, px = block(title, f, 158, -0.035, 930, 410, 0.9)
    ws = [{"w": w} for w in title.split()]
    main = key(ws) if len(ws) > 1 and any(strong(w) for w in ws) and g.has(title) else -1
    y, i = 206 + (410 - len(lines) * 0.9 * px) / 2, 0
    for k, what in enumerate(lines):
        x = 80.0
        for w in what.split():
            h = g if i == main else f
            put(ass, 0.1 * k, dur, x, y + (k + 0.5) * 0.9 * px, look(h, px, -0.035, "1C1A16", extra=fade(380)), w, 5, move=(0, 40, 430), an=4)
            x += h.width(w, px, -0.035) + max(0.18 * px, f.width(" ", px, -0.035))
            i += 1
    for yy in (176, 1520):
        shape(ass, 0, dur, 80, yy, 920, 2, "1C1A16", layer=4, tags="\\fscx1\\t(0,900,0.5,\\fscx100)")


_editorial_title.font, _editorial_title.upper = "InstrumentSerif-Regular", False


def _quoted(ass, words, dur):
    f, space = face("PlayfairDisplay-SemiBoldItalic"), 0
    marks = f.has("\u201c\u201d")
    for p in phrases(words, f, 72, space, width=860, most=6):
        what = " ".join(w["w"] for w in p["lines"][0])
        put(ass, p["s"], p["until"], 540, 1434, look(f, p["px"], space, "141414", extra="\\fad(80,0)"), f"\u201c{what}\u201d" if marks else what, 5)


def _handwritten(ass, words, dur):
    """On the lower edge of the photo, turned with it, written from left to right."""
    f, t = face("Caveat-Bold"), math.radians(2.6)
    for p in phrases(words, f, 106, 0, width=760, most=6):
        px = p["px"]
        for w, x, y, wide, _ in places(p, f, 0, top=-0.5 * px, line=1.0):
            dx, dy = x + wide / 2 - 540, 432.0
            cx, cy = 540 + dx * math.cos(t) + dy * math.sin(t), 915 - dx * math.sin(t) + dy * math.cos(t)
            a, b = cx - wide / 2 - 14, cx + wide / 2 + 20
            put(ass, w["s"], p["until"], cx, cy, look(f, px, 0, "2B3A67", extra=f"\\frz2.6\\clip(0,0,{a:.0f},{H})\\t(0,200,\\clip(0,0,{b:.0f},{H}))"), w["w"], 5)


def _collage_title(ass, title, dur):
    from .presets_moving import torn
    f = face("PermanentMarker-Regular")
    lines, px = block(title, f, 78, 0, 800, 200, 1.08)
    high = len(lines) * 1.08 * px + 84
    y0 = 310 - high / 2
    up, down = torn(5, 70, 950, y0, 6), torn(6, 70, 950, y0 + high, 6)
    c, s = math.cos(math.radians(-2.4)), math.sin(math.radians(-2.4))
    pts = [(510 + (x - 510) * c - (y - 310) * s, 310 + (x - 510) * s + (y - 310) * c) for x, y in up + down[::-1]]
    pen = "m " + " l ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    for color, tags, layer, dy in (("000000", "\\1a&H98&\\blur10", 3, 12), ("FDF8EA", "", 4, 0)):
        ass.add(0, dur, f"{{\\an7\\move(-1000,{dy},0,{dy},0,330)\\bord0\\shad0\\1c&H{color[4:6]}{color[2:4]}{color[0:2]}&{tags}\\p1}}{pen}", layer=layer)
    for i, what in enumerate(lines):
        dy = (i - (len(lines) - 1) / 2) * 1.08 * px
        put(ass, 0, dur, 112 - dy * s, 310 + dy * c + (510 - 112) * 0.0419, look(f, px, 0, "161616", extra="\\frz2.4"), what, 5, move=(-1000, 0, 330), an=4)


_collage_title.font, _collage_title.upper = "PermanentMarker-Regular", False


def _labels(ass, words, dur):
    f, space = face("CourierPrime-Bold"), -0.05
    for p in phrases(words, f, 76, space, width=860, most=6):
        px, line = p["px"], p["lines"][0]
        for i, w in enumerate(line):
            what = " ".join(x["w"] for x in line[:i + 1])
            wide = f.width(what, px, space)
            end = line[i + 1]["s"] if i + 1 < len(line) else p["until"]
            shape(ass, w["s"], end, 540 - wide / 2 - 26, 1410, wide + 52, 100, "161616", layer=4, tags="\\org(540,1460)\\frz1.4")
            put(ass, w["s"], end, 540, 1462, look(f, px, space, extra="\\frz1.4"), what, 5)


def _posterdot_title(ass, title, dur):
    f = face("InterTight-Black")
    lines, px = block(title, f, 132, -0.055, 940, 470, 0.9)
    for i, what in enumerate(lines):
        put(ass, 0.08 * i, dur, 64, 180 + (i + 0.5) * 0.9 * px, look(f, px, -0.055, "111111", extra=fade(350)), what, 6, move=(0, 40, 420), an=4)


_posterdot_title.font, _posterdot_title.upper = "InterTight-Black", False


def _hard_box(ass, a, b, x, y, w, h, color, off=16, layer=3, tags="", dx=0.0):
    for ox, oy, c, inset, lay in ((off, off, "000000", 0, layer), (dx, dx, "000000", 0, layer + 1), (dx, dx, color, 8, layer + 2)):
        shape(ass, a, b, x + ox + inset, y + oy + inset, w - 2 * inset, h - 2 * inset, c, layer=lay, tags=tags)


def _brutal_title(ass, title, dur):
    f = face("SpaceGrotesk-Bold")
    lines, px = block(title, f, 82, -0.05, 810, 200, 1.02)
    high = max(170, len(lines) * 1.02 * px + 80)
    _hard_box(ass, 0, dur, 64, 440 - high, 900, high, "FFFFFF")
    for i, what in enumerate(lines):
        put(ass, 0, dur, 108, 440 - high / 2 + (i - (len(lines) - 1) / 2) * 1.02 * px, look(f, px, -0.05, "000000"), what, 6, an=4)


_brutal_title.font, _brutal_title.upper = "SpaceGrotesk-Bold", False


def _brutal_caps(ass, words, dur):
    f, space = face("SpaceGrotesk-Bold"), -0.045
    for n, p in enumerate(phrases(words, f, 78, space, width=800, most=6)):
        color = ("FF7BD5", "7BE0FF", "A6FF7B")[n % 3]
        for a, b, d in ((p["s"], p["s"] + 0.07, 9), (p["s"] + 0.07, p["until"], 0)):       # the box is pressed down for a moment
            _hard_box(ass, a, b, 64, 1350, 900, 170, color, dx=d)
            for w, x, y, wide, _ in places(p, f, space, top=1435 - 0.6 * p["px"], line=1.2, left=108):
                put(ass, max(a, w["s"]), b, x + wide / 2 + d, y + (f.up + f.down) * p["px"] / 2 + d, look(f, p["px"], space, "000000"), w["w"], 6)


def _sun_caps(ass, words, dur):
    f = face("Shrikhand-Regular")
    for p in phrases(words, f, 82, 0, width=800, most=6):
        px = p["px"]
        for w, x, y, wide, _ in places(p, f, 0, top=1470 - 0.6 * px, line=1.2):
            put(ass, w["s"], p["until"], x + wide / 2, y + (f.up + f.down) * px / 2, look(f, px, 0, "5B2314", extra="\\frz8\\t(0,200,\\frz0)" + pop(80, 220)), w["w"], 5, move=(0, 28, 180))


def _desktop_title(ass, title, dur):
    f = face("PixelifySans-Regular")
    px, what = 42, title
    while f.width(what, px, 0) > 790 and px > 26:
        px -= 1
    while f.width(what + "...", px, 0) > 790 and len(what) > 4 and px <= 26:
        what = what[:-1]
    put(ass, 0, dur, 86, 231, look(f, px, 0), what if what == title else what.rstrip() + "...", 5, an=4)


_desktop_title.font, _desktop_title.upper = "PixelifySans-Regular", False


def _desktop_caps(ass, words, dur):
    f, g = face("VT323-Regular"), face("PixelifySans-Regular")
    put(ass, 0, dur, 156, 1171, look(g, 40, 0), "captions.txt", 5, an=4)
    for p in phrases(words, f, 98, 0, width=780, lines=2):
        px, steps, done = p["px"], [], [""] * len(p["lines"])
        for i, ln in enumerate(p["lines"]):
            for w in ln:
                done[i] += " " if done[i] else ""
                base, n = done[i], len(w["w"])
                for k in range(1, n + 1):                                # typed letter by letter within a fifth of a second
                    done[i] = base + w["w"][:k]
                    steps.append((w["s"] + 0.2 * (k - 1) / n, list(done)))
        steps = [s for j, s in enumerate(steps) if j + 1 == len(steps) or steps[j + 1][0] - s[0] > 0.012]
        for j, (t, now) in enumerate(steps):
            end = steps[j + 1][0] if j + 1 < len(steps) else p["until"]
            for i, what in enumerate(now):
                if what:
                    put(ass, t, end, 172, 1306 + i * px, look(f, px, 0, "111111"), what, 5, an=4)
            last = max(i for i, x in enumerate(now) if x)
            cx, u = 172 + f.width(now[last], px, 0) + 8, t
            while u < end - 0.01:                                        # the blinking cursor
                z = min(end, (math.floor(u * 4 + 1e-6) + 1) / 4)
                if math.floor(u * 4 + 1e-6) % 2 == 0:
                    shape(ass, u, z, cx, 1306 + last * px - 0.36 * px, 0.4 * px, 0.72 * px, "111111", layer=5)
                u = z


def _desktop_mouse(ass, words, dur):
    pen = "m 4 4 l 4 70 l 20 56 l 31 82 l 42 77 l 31 52 l 53 52"
    tags = "\\bord3\\3c&H000000&\\shad0\\1c&HFFFFFF&\\p1"
    ass.add(0, min(dur, 1), f"{{\\an7\\pos(980,1500){tags}}}{pen}", layer=8)
    if dur > 1:
        ass.add(1, min(dur, 2.4), f"{{\\an7\\move(980,1500,865,1015,0,1400){tags}}}{pen}", layer=8)
    if dur > 2.4:
        ass.add(2.4, dur, f"{{\\an7\\pos(865,1015){tags}}}{pen}", layer=8)


def _volt_caps(ass, words, dur):
    colors = [(0xD4, 0xFF, 0x3A), (0x3D, 0xF0, 0x7F)]
    n = 46
    for i in range(n):                                                   # the lime strip changes to green from left to right
        c = "".join(f"{round(a + (b - a) * i / (n - 1)):02X}" for a, b in zip(*colors))
        x0, x1 = 80 + 920 * i / n, 80 + 920 * (i + 1) / n
        shape(ass, 0, dur, 80, 1376, 920, 140, c, corner=32, layer=3, tags=f"\\clip({x0:.0f},0,{x1:.0f},{H})")
    caps(ass, words, face("SpaceGrotesk-SemiBold"), 78, -0.05, 1446, width=850, color="04140A", glow=())


def _film_front() -> str:
    # a warm light leak at the right edge and darker corners, on the video itself
    return ("color=c=black:s=164x250:r=30:d=0.03,format=rgba,geq=r='st(0,clip(1-hypot(X/164-1.05,(Y/250-0.3)*1.52)/0.62,0,1))*0+255*gt(ld(0),0.02)':g='116*gt(clip(1-hypot(X/164-1.05,(Y/250-0.3)*1.52)/0.62,0,1),0.02)':"
            "b='30*gt(clip(1-hypot(X/164-1.05,(Y/250-0.3)*1.52)/0.62,0,1),0.02)':a='255*max(0.5*clip(1-hypot(X/164-1.05,(Y/250-0.3)*1.52)/0.62,0,1),0.5*clip((hypot(X/164-0.5,Y/250-0.5)-0.45)/0.3,0,1))',"
            "scale=984:1500:flags=bicubic,format=yuva420p[leak];[v0][leak]overlay=0:0,eq=brightness='0.012*sin(t*31)*sin(t*7.3)':eval=frame[v1]")


def _dots(w: int, h: int) -> str:
    return (f"color=c=black:s={w}x{h}:r=30:d=0.03,format=rgba,geq=r=0:g=0:b=0:a='255*0.42*clip(2.9-hypot(mod(X,8)-3.5,mod(Y,8)-3.5),0,1)',format=yuva420p[dots];[v0][dots]overlay=0:0[v1]")


def _neon_front(w: int, h: int) -> str:
    return (f"color=c=black:s={w}x2:r=30:d=0.03,format=rgba,geq=r='255*lt(X,{w / 2})':g='150*gte(X,{w / 2})':b='if(lt(X,{w / 2}),200,255)':a='255*0.24*max(clip(1-X/{w}/0.45,0,1),clip((X/{w}-0.5)/0.5,0,1))',"
            f"scale={w}:{h}:flags=neighbor,format=yuva420p[tint];[v0][tint]overlay=0:0[v1]")


GLOW = lambda a, b: [(b, 0.95, 26), (a, 1.0, 7)]                        # noqa: E731  (two are enough: every layer costs time)


def _neon_caps(ass, words, dur):
    f = face("TiltNeon-Regular")
    for p in phrases(words, f, 88, 0, width=880, most=6):
        px = p["px"]
        for w, x, y, wide, _ in places(p, f, 0, top=1465 - 0.6 * px, line=1.2):
            cx, cy = x + wide / 2, y + (f.up + f.down) * px / 2
            for a, b, k in ((w["s"], w["s"] + 0.04, 0.5), (w["s"] + 0.04, w["s"] + 0.08, 1.0), (w["s"] + 0.08, w["s"] + 0.12, 0.5), (w["s"] + 0.12, p["until"], 1.0)):   # it flickers on
                for color, alpha, blur in GLOW("18D8FF", "0090FF"):
                    put(ass, a, b, cx, cy, look(f, px, 0, color, alpha * k, f"\\blur{blur}"), w["w"], 4)
                put(ass, a, b, cx, cy, look(f, px, 0, "E2FBFF", k), w["w"], 5)


GREY = "lutyuv=u=128:v=128"
_top = (90, 170, 900, 270)                                               # the usual place for the title: above the video
BUILDERS = {
    "swissred": full(lambda ass, words, dur, title: caps(ass, words, face("InterTight-SemiBold"), 72, -0.03, 972 if title else 1400, left=60, width=920), "InterTight-SemiBold", at=(960, 72), title_draw=_swissred_title,
                     dark=[(768, *K, 0), (1382, *K, 0.5)], plain=[(1000, *K, 0), (1500, *K, 0.65)], keep=900, grade=f"eq=contrast=1.15:gamma=1.12,{GREY}"),
    "liquidglass": _liquidglass, "bordeaux": _bordeaux, "duotone": _duotone, "camcorder": _camcorder, "nowplaying": _nowplaying,
    "chatbubbles": full(_chatbubbles, "Inter-Medium", at=(1330, 78), dark=[(845, *K, 0), (1460, *K, 0.55)], keep=960),
    "holographic": _with(_foil_edge, framed("holographic", heading("Syne-Bold", 80, -0.045, _top, "17142B", line=1.04), _c("Syne-Bold", 74, -0.03, 1470, color="17142B", width=920), "Syne-Bold", at=(1470, 70), corner=(56, 56), moving=True)),
    "haloedge": framed("haloedge", heading("Manrope-Bold", 76, -0.045, (90, 160, 900, 270), "FFFFFF", line=1.06), _c("Manrope-Bold", 80, -0.035, 1490, wait=0.4, width=920), "Manrope-Bold", at=(1490, 74), corner=(64, 64), moving=True),
    "voltage": framed("voltage", heading("SpaceGrotesk-SemiBold", 88, -0.06, (80, 170, 920, 290), "FFFFFF", line=1.02, left=True), _volt_caps, "SpaceGrotesk-SemiBold", at=(1446, 68), corner=(32, 32), moving=True),
    "neonnight": framed("neonnight", heading("TiltNeon-Regular", 92, 0, (90, 170, 900, 290), "FFE6FB", back=GLOW("FF3DF0", "FF00C8"), rise=False, tags="\\t(0,60,\\alpha&HB0&)\\t(60,120,\\alpha&H00&)"), _neon_caps, "TiltNeon-Regular",
                        at=(1465, 74), corner=(40, 40), front=_neon_front(834, 816)),
    "voicering": _with(_ring_bars, framed("voicering", heading("Outfit-Bold", 72, -0.03, (100, 150, 880, 210), "FFFFFF"), _voicering, "Outfit-SemiBold", at=(1465, 74), corner=(385, 385))),
    "peachhaze": framed("peachhaze", heading("Fraunces-SemiBold", 80, -0.045, (80, 180, 920, 290), "4A1F2B", line=1.06), _peach_caps, "DMSans-SemiBold", at=(1460, 70), corner=(430, 60), moving=True),
    "titanium": framed("titanium", _titanium_title, _c("InterTight-Medium", 76, -0.03, 1480, color="C9CCD3", soft=250, width=920), "InterTight-Medium", at=(1480, 72), corner=(40, 40)),
    "midnightgold": framed("midnightgold", heading("CormorantGaramond-SemiBold", 70, 0.08, (90, 160, 900, 270), "E7C987", line=1.12, upper=True), _c("CormorantGaramond-MediumItalic", 86, 0, 1475, color="F7EFDC", soft=300, width=900), "CormorantGaramond-MediumItalic", at=(1475, 72)),
    "film35": framed("film35", heading("EBGaramond-Medium", 38, 0.2, (90, 80, 900, 110), "F4E6CC", line=1.3, upper=True, rise=False), _c("EBGaramond-MediumItalic", 82, 0, 1330, color="FFD95A", whole=True, wait=1.0, glow=(6, 0.95, 3), width=880), "EBGaramond-MediumItalic",
                     at=(1330, 78), corner=(44, 44), back="film", grade="eq=contrast=1.06:saturation=1.1,lutyuv=u=val-7:v=val+5", front=_film_front()),
    "papereditorial": framed("papereditorial", _editorial_title, _c("InstrumentSerif-Italic", 86, 0, 1450, color="1C1A16", left=80, width=920, soft=300), "InstrumentSerif-Italic", at=(1450, 72)),
    "frontpage": framed("frontpage", heading("PlayfairDisplay-Black", 116, -0.03, (70, 178, 940, 330), "141414", line=0.97, rise=False), _quoted, "PlayfairDisplay-SemiBoldItalic", at=(1430, 70),
                        grade=f"{GREY},lutyuv=y='clip((val-16)*1.35+24,16,212)':u=126:v=130", front=_dots(940, 790)),
    "instantphoto": framed("instantphoto", heading("Caveat-Bold", 100, 0, (80, 170, 920, 150), "2C2A28", line=0.95, rise=False), _handwritten, "Caveat-Bold", at=(1355, 66), turn=-2.6, grade="eq=contrast=0.95:saturation=0.9,lutyuv=u=val-3:v=val+3"),
    "torncollage": framed("torncollage", _collage_title, _labels, "CourierPrime-Bold", at=(1460, 70), turn=1.8, grade=f"eq=contrast=1.25:gamma=1.25,{GREY}"),
    "nordiccalm": framed("nordiccalm", heading("DMSans-Medium", 72, -0.05, (90, 170, 900, 280), "1F2A24", line=1.1, left=True), _c("DMSans-Medium", 72, -0.03, 1440, color="1F2A24", left=90, width=900, wait=0.35), "DMSans-Medium", at=(1440, 70), corner=(36, 36)),
    "bento": _with(_bento_extra, framed("bento", _bento_title, _bento_caps, "InterTight-Bold", at=(1383, 72), corner=(52, 52))),
    "posterdot": framed("posterdot", _posterdot_title, _c("InterTight-Bold", 76, -0.035, 1500, color="111111", left=70, width=940), "InterTight-Bold", at=(1500, 70), corner=(350, 350)),
    "neobrutal": framed("neobrutal", _brutal_title, _brutal_caps, "SpaceGrotesk-Bold", at=(1435, 70), grade="eq=saturation=1.1"),
    "seventiessun": framed("seventiessun", heading("Shrikhand-Regular", 80, -0.02, (60, 150, 960, 220), "FFF3D6", line=1.08), _sun_caps, "Shrikhand-Regular", at=(1470, 72), corner=(400, 40), grade="eq=saturation=1.12,lutyuv=u=val-7:v=val+5"),
    "retrodesktop": _with(_desktop_mouse, framed("retrodesktop", _desktop_title, _desktop_caps, "VT323-Regular", at=(1355, 66), grade="eq=contrast=1.05")),
}


def _desktop(ass, words, title, dur, info, captions, _build=BUILDERS["retrodesktop"]):
    """The window for the captions is only there when there are any."""
    graph, extra = _build(ass, words, title, dur, info, captions)
    if captions and words:
        graph = graph[:-len("[base]")] + f"[one];[2:v]{STILL}[note];[one][note]overlay=120:1120:shortest=1[base]"
        extra = [*extra, still("retronote")]
    return graph, extra


BUILDERS["retrodesktop"] = _desktop
