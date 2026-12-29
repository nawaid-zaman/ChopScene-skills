"""Preset designs that cut the speaker out and put something behind or around them. Loaded by presets.py.

The mask comes from cutout.py as the first extra input ([1:v]): a small grey video, white where the person is."""
from __future__ import annotations

from . import render as r
from .presets import H, LOOPS, W, cover, covered, face, look, phrases, places, shade, simple
from .presets_captions import fade, fit, key, pop, put, said, strong
from .presets_framed import still
from .presets_moving import loop
from .presets_titles import caps, wrap

SLOW = " No title. Takes longer, because the speaker is cut out."
PRESETS = [
    {"id": "infront", "group": "Two videos", "name": "In Front", "tagline": "The speaker sits in front of flowing paper waves." + SLOW},
    {"id": "behindspeaker", "group": "Wow", "name": "Behind the Speaker", "tagline": "The key word stands giant behind the speaker's head." + SLOW},
    {"id": "popcutout", "group": "Wow", "name": "Pop Cutout", "tagline": "Black and white speaker with a white edge on loud colours." + SLOW},
    {"id": "neonoutline", "group": "Wow", "name": "Neon Outline", "tagline": "A glowing line follows the edge of the speaker." + SLOW},
    {"id": "ghostwords", "group": "Wow", "name": "Ghost Words", "tagline": "Large soft words build up behind the speaker." + SLOW},
    {"id": "freezepaint", "group": "Wow", "name": "Freeze and Paint", "tagline": "On strong words the picture freezes and paint splashes in." + SLOW},
]
NO_TITLE = {p["id"] for p in PRESETS}
SHAPES = {"behindspeaker": (W, 1600), "ghostwords": (W, 1500)}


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


def ghosts(words: list[dict], f, least: float, info: dict, every: bool = False) -> list[tuple[float, dict]]:
    """The words that matter, with the moment each one comes: one per phrase (or `every` one that is not a filler word), at least
    `least` seconds apart. None while a slide covers the place behind the speaker."""
    out: list[tuple[float, dict]] = []
    for p in phrases(words, f, 72, -0.03, width=900, lines=2, most=8):
        flat = [w for ln in p["lines"] for w in ln]
        for w in flat if every else [flat[key(flat)]]:
            hidden = any(a - 0.3 <= w["s"] <= b + fo for a, b, _, fo in info.get("whole") or [])
            if not hidden and strong(w) and w["w"].lower().strip("?!") not in WEAK and (not out or w["s"] - out[-1][0] >= least):
                out.append((w["s"], w))
    return out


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


def _behindspeaker(ass, words, title, dur, info, captions):
    f, big, high = face("Inter-Bold"), face("Anton-Regular"), 1600
    top = H - high
    if words and covered(big, words):
        found, cap = ghosts(words, f, 0.8, info, True), cap_height(big)
        back = ass.mask(H)
        for i, (t, w) in enumerate(found):
            what, until = w["w"].upper().strip("?!"), min(found[i + 1][0] if i + 1 < len(found) else dur, gone(t, info, dur))
            px = min(900, 1000 / big.width(what, 1))
            tall = min(2.4, 400 / (px * cap))
            middle = 330 + ((big.up + big.down) / 2 - big.up + cap / 2) * px * tall
            put(back, t, until, 540, middle, look(big, px, 0, "F3FF4A", extra=f"\\fscy{100 * tall:.1f}" + fade(70)), what, move=(0, 220, 260))
    if captions and words:
        simple(ass, words, 1470, 72) if not covered(f, words) else caps(ass, words, f, 72, -0.04, 1470, lines=2, wait=0.42, glow=(12, 0.85, 3))
    g = [r.SRC, *r._picture(info, cover(info, W, high), W, high, 160, 1040 if captions else high - 120, "pic"), f"[pic]{light(info)},split[p1][p2]",
         f"[p1]pad={W}:{H}:0:{top}:0x050505[b0]", f"color=c=black:s=2x160:r=30:d=0.03,format=rgba,geq=r=5:g=5:b=5:a='255*(1-Y/159)',scale={W}:160:flags=neighbor,format=yuva420p[top]",
         f"[b0][top]overlay=0:{top - 1}[b1]", f"[b1]{'[MASK]' if ass.second else 'null'}[b2]", mask(1), f"[m0]{solid(W, high)}[m]", "[p2][m]alphamerge[man]", f"[b2][man]overlay=0:{top}:shortest=1[b3]",
         shade(0.6, 0.75, "b3", "base")]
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
    f, small, high = face("InterTight-ExtraBold"), face("InterTight-Bold"), 1500
    top = H - high
    if words and covered(f, words):
        back, found = ass.mask(H), ghosts(words, small, 0.4, info, True)
        look_at = [(690, 0.0, 0), (525, 0.97, 0), (360, 0.62, 3), (195, 0.3, 7), (50, 0.0, 10)]          # height, how visible, how soft
        for i, (t, w) in enumerate(found):
            what = w["w"].lower().strip("?!")
            px = fit(f, what, 190, 960, -0.06)
            last = gone(t, info, dur)
            ends = [min(x, last) for x, _ in found[i + 1:i + 5]] + [last] * 4
            for d in range(4):
                (y0, a0, b0), (y1, a1, b1) = look_at[d:d + 2]
                tags = look(f, px, -0.06, "FFFFFF", a0, f"\\blur{b0}\\t(0,300,0.5,\\1a&H{round(255 * (1 - a1)):02X}&\\blur{b1})")
                start = t if d == 0 else ends[d - 1]
                put(back, start, ends[d] if d < 3 else min(ends[3], start + 0.3), 540, y1, tags, what, move=(0, y0 - y1, 300))
    if captions and words:
        simple(ass, words, 1470, 72) if not covered(small, words) else caps(ass, words, small, 74, -0.035, 1470, glow=(12, 0.6, 2))
    g = [r.SRC, *r._picture(info, cover(info, W, high), W, high, 100, 980 if captions else high - 120, "pic"), f"[pic]{light(info, 1.08)},colorbalance=rm=0.05:bm=-0.05[lit]",
         mask(2), f"[m0]{solid(W, high)}[m]", f"[m1]{soft(36, 0.4).replace(f'scale={W}:{H}', f'scale={W}:{high}')}[s]", "[lit][m]alphamerge[man]",
         f"color=c=0x5A2806:s={W}x{high}:r=30:d={dur + 1:.2f},format=yuv420p[ink]", "[ink][s]alphamerge[dim]",
         f"[2:v]setsar=1,format=yuv420p,loop=loop=-1:size=1,setpts=N/30/TB,trim=duration={dur + 1:.2f}[b0]", f"[b0]{'[MASK]' if ass.second else 'null'}[b1]",
         f"[b1][dim]overlay=0:{top}:shortest=1[b2]", f"[b2][man]overlay=0:{top}:shortest=1[b3]", shade(0.6, 0.62, "b3", "base", "70,28,4")]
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
