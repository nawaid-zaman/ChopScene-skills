"""The render engine: the final-video designs, built as one ffmpeg pass per clip.

Every format outputs 1080x1920 (9:16) H.264/AAC. Titles and captions are drawn
with libass (an ASS file generated per clip) so fonts, outlines and the
word-by-word highlight all render consistently.
The six first designs are here, the preset designs are in presets.py.
"""
from __future__ import annotations

import re
import textwrap
import unicodedata
from pathlib import Path
from typing import Callable

from . import brand, config, cutout, tracking
from .ffutil import even_sound, run_ffmpeg

W, H = 1080, 1920

AMBER = "&H00129CF3"       # #F39C12
WHITE = "&H00FFFFFF"
SOFT = "&H00E8E8E8"
BLACK = "&H00000000"
YELLOW = "&H0000D4FF"      # #FFD400

FORMATS = [
    {"id": "creator", "name": "Creator Pop",
     "tagline": "Full screen with big word-by-word highlighted captions. No title."},
    {"id": "fullbleed", "name": "Full Bleed",
     "tagline": "The video fills the whole screen. Title on top, clean captions in the lower third."},
    {"id": "blurframe", "name": "Blur Frame",
     "tagline": "The full, uncropped video floats over a soft blurred copy of itself."},
    {"id": "cinema", "name": "Cinema",
     "tagline": "Letterboxed on black with fine amber rules and elegant serif captions."},
    {"id": "aurora", "name": "Aurora",
     "tagline": "A slowly moving gradient backdrop with a framed video and pill captions."},
    {"id": "signature", "name": "Signature",
     "tagline": "Square frame on a dark canvas with your logo, title above and captions below. The original ChopScene look."},
]


# --------------------------------------------------------------------------- #
# ASS subtitle writer
# --------------------------------------------------------------------------- #
def _ts(t: float) -> str:
    cs = int(round(max(0.0, t) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _esc(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\r", " ").replace("\n", " ").strip()


class Ass:
    def __init__(self, height: int = 1920) -> None:
        self.events: list[str] = []
        self.height = height
        self.second: Ass | None = None

    def mask(self, height: int) -> "Ass":
        """A second set of letters, `height` pixels high, that a design uses to cut something else into their shape:
        its graph says [MASK] where they are drawn."""
        self.second = self.second or Ass(height)
        return self.second

    def add(self, start: float, end: float, text: str, style: str = "Base", layer: int = 0) -> None:
        if end <= start:
            end = start + 0.05
        self.events.append(f"Dialogue: {layer},{_ts(start)},{_ts(end)},{style},,0,0,0,,{text}")

    def render(self) -> str:
        head = (
            f"[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: {self.height}\nWrapStyle: 0\n"
            "ScaledBorderAndShadow: yes\nYCbCr Matrix: None\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Base,Arial,56,{WHITE},{WHITE},{BLACK},{BLACK},-1,0,0,0,100,100,0,0,1,4,0,2,90,90,60,1\n"
            f"Style: Pill,Arial,52,{WHITE},{WHITE},&H8C140A0A,&H00000000,-1,0,0,0,100,100,0,0,3,18,0,2,90,90,60,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )
        return head + "\n".join(self.events) + "\n"


def _outline(color: str) -> str:
    """ASS styles take &HAABBGGRR, but inside a line the colour and its see-through part are two separate tags."""
    alpha, bgr = color[2:4], color[4:]
    return f"\\3c&H{bgr}&\\3a&H{alpha}&" if alpha != "00" else f"\\3c{color}&"


def _tags(an: int, x: int, y: int, fn: str, fs: int, *, bold=True, italic=False, color=WHITE,
          outline=4, outline_color=BLACK, shadow=0, spacing=0, extra: str = "") -> str:
    return (f"{{\\an{an}\\pos({x},{y})\\fn{fn}\\fs{fs}\\b{1 if bold else 0}\\i{1 if italic else 0}"
            f"\\1c{color}&{_outline(outline_color)}\\bord{outline}\\shad{shadow}\\fsp{spacing}{extra}}}")


def rel_words(words: list[dict], start: float, end: float) -> list[dict]:
    """Words that fall inside [start, end], with times relative to the clip."""
    dur = end - start
    out = []
    for w in words:
        mid = (w["s"] + w["e"]) / 2
        if start <= mid <= end:
            out.append({"w": w["w"], "s": max(0.0, w["s"] - start), "e": min(dur, max(w["e"] - start, w["s"] - start + 0.05))})
    return out


def _chunks(words: list[dict], max_dur: float, max_words: int) -> list[dict]:
    chunks, cur = [], []

    def flush():
        if cur:
            chunks.append({"s": cur[0]["s"], "e": cur[-1]["e"], "text": " ".join(w["w"] for w in cur)})
            cur.clear()

    for w in words:
        if cur and (w["e"] - cur[0]["s"] > max_dur or len(cur) >= max_words or w["s"] - cur[-1]["e"] > 0.8):
            flush()
        cur.append(w)
        if re.search(r"[.!?]$", w["w"]) and len(cur) >= 3:
            flush()
    flush()
    return chunks


def srt(words: list[dict], start: float, end: float) -> str:
    """The words of a clip as a subtitle file (SRT), at most two lines at a time. Empty when nothing is said."""
    def clock(t: float) -> str:
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    chunks, out = _chunks(rel_words(words, start, end), 5.0, 14), []
    for i, c in enumerate(chunks):
        until = chunks[i + 1]["s"] if i + 1 < len(chunks) else end - start
        text = textwrap.fill(c["text"], max(42, len(c["text"]) // 2 + 6), break_long_words=False, break_on_hyphens=False)
        out.append(f"{i + 1}\n{clock(c['s'])} --> {clock(max(c['s'] + 0.2, min(c['e'] + 0.3, until)))}\n{text}\n")
    return "\n".join(out)


def caption_chunks(ass: Ass, words: list[dict], prefix: str, *, style="Base", max_dur=2.0, max_words=7,
                   upper=False) -> None:
    chunks = _chunks(words, max_dur, max_words)
    for i, c in enumerate(chunks):
        nxt = chunks[i + 1]["s"] if i + 1 < len(chunks) else c["e"] + 0.4
        end = max(c["s"] + 0.2, min(c["e"] + 0.3, nxt))
        text = _esc(c["text"].upper() if upper else c["text"])
        ass.add(c["s"], end, prefix + text, style)


POP_WIDTH = 920            # of the 1080 pixels: leaves a margin on both sides


def _impact_width(text: str, size: float) -> float:
    """About how wide a line of capitals in Impact is. Wide scripts such as Chinese take a full square per character."""
    em = sum(1.0 if unicodedata.east_asian_width(ch) in "WF" else {"M": .66, "W": .82, "I": .28, " ": .18}.get(ch, .28 if ch in ".,'!:;" else .53)
             for ch in text)
    return em * size * 0.8           # the size of an ASS font counts the whole line height, so the letters are smaller


def caption_pop(ass: Ass, words: list[dict], prefix: str, *, hi=YELLOW, base=WHITE, size=118, group=3) -> None:
    """Word-by-word highlighted captions: the whole group shows, the active word glows."""
    groups, cur = [], []
    for w in words:
        if cur and (len(cur) >= group or w["s"] - cur[-1]["e"] > 0.6):
            groups.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.,!?;:]$", w["w"]):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    for gi, g in enumerate(groups):
        group_end = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else g[-1]["e"] + 0.4
        wide = _impact_width(" ".join(_esc(w["w"].upper()) for w in g), size) * 1.06          # the active word is 12 % bigger
        fit = f"{{\\fs{int(size * POP_WIDTH / wide)}}}" if wide > POP_WIDTH else ""              # long words: smaller letters, away from the edges
        for wi, active in enumerate(g):
            start = g[0]["s"] if wi == 0 else active["s"]
            end = g[wi + 1]["s"] if wi + 1 < len(g) else min(active["e"] + 0.35, group_end)
            parts = []
            for j, w in enumerate(g):
                word = _esc(w["w"].upper())
                if j == wi:
                    parts.append(f"{{\\1c{hi}&\\fscx112\\fscy112}}{word}{{\\1c{base}&\\fscx100\\fscy100}}")
                else:
                    parts.append(word)
            ass.add(start, end, prefix + fit + " ".join(parts))


def title_event(ass: Ass, text: str, dur: float, prefix: str, *, wrap: int = 0, upper=False) -> None:
    text = _esc(text.upper() if upper else text)
    if wrap:
        text = _wrap_title(text, wrap)
    if text:
        ass.add(0.0, dur, prefix.replace("}", "\\fad(350,0)}", 1) + text, layer=1)


def _fit(sw: int, sh: int, mw: int, mh: int) -> tuple[int, int]:
    s = min(mw / sw, mh / sh)
    return max(2, int(sw * s) // 2 * 2), max(2, int(sh * s) // 2 * 2)


def _wrap_title(text: str, limit: int) -> str:
    """Split a long title on the last space before `limit` (v1 behaviour)."""
    if len(text) <= limit:
        return text
    cut = text.rfind(" ", 0, limit)
    return text[:cut] + "\\N" + text[cut + 1:] if cut != -1 else text[:limit] + "\\N" + text[limit:]


# --------------------------------------------------------------------------- #
# the crop window: where a landscape picture is cut for the designs that crop it
# --------------------------------------------------------------------------- #
CROPPING = {"signature", "fullbleed", "creator"}       # designs that cut a window out of the picture


def summed(parts: list[str]) -> str:
    """The sum of many ffmpeg expressions. ffmpeg gives up on more than about 100 in a row, so they are added in pairs."""
    if len(parts) < 2:
        return parts[0] if parts else "0"
    half = len(parts) // 2
    return f"({summed(parts[:half])}+{summed(parts[half:])})"


def _window_expr(info: dict, total: float, win: float) -> str | None:
    """ffmpeg expression for the left edge (in pixels) of a window `win` wide inside a picture `total` wide.
    It follows the clip's focus keys: a key with a glide moves the window smoothly, one without jumps at once.
    None when the window never moves (the caller then uses the plain centred crop)."""
    f = info.get("focus")
    if not f or not f.get("keys") or total - win < 2:
        return None
    ks = tracking.slice_keys(f["keys"])
    start, dur = float(f["start"]), float(f["duration"])
    pos = [min(max(k["x"] * total - win / 2, 0.0), total - win) for k in ks]
    base = max([i for i, k in enumerate(ks) if k["t"] <= start + 1e-3] or [0])
    prev = pos[base]
    terms = []
    for i in range(base + 1, len(ks)):
        rel = ks[i]["t"] - start
        if rel >= dur:
            break
        d = pos[i] - prev
        if abs(d) < 0.5:
            continue
        prev = pos[i]
        g = ks[i]["g"]
        if g <= 0.04:
            terms.append(f"{d:.2f}*gte(t,{max(rel, 0.0):.3f})")
        else:
            r = f"clip((t-{rel:.3f})/{g:.3f},0,1)"
            terms.append(f"{d:.2f}*({r}*{r}*(3-2*{r}))")
    return summed([f"{pos[base]:.1f}", *terms])


ENHANCE = ("better", "standard")
SHARPEN_FROM = 1.3          # only sharpen when the picture is stretched at least this much (a shrunk picture is already crisp)


def _better(info: dict) -> bool:
    return info.get("enhance", "better") == "better"


def _flags(info: dict) -> str:
    """Scaler used when resizing the picture. Lanczos keeps more fine detail than ffmpeg's default (bicubic)."""
    return ":flags=lanczos" if _better(info) else ""


def _sharp(info: dict, factor: float) -> str:
    """A light sharpening step after enlarging the picture (the enlarged picture is slightly soft)."""
    return ",unsharp=5:5:0.6:5:5:0.0" if _better(info) and factor >= SHARPEN_FROM else ""


def window_expr_for(info: dict, keys: list[dict], start: float, duration: float, total: int, win: int) -> str | None:
    """The moving-slice expression for a part of a clip that starts at `start` (used by the AI upscaler, which
    cuts the slice out of the source itself)."""
    return _window_expr({**info, "focus": {"keys": keys, "start": start, "duration": duration}}, total, win)


def _cover_crop(info: dict) -> str:
    """Fill the 1080x1920 frame with the picture, cutting the sides. The cut moves with the focus keys.
    The cut is made first, on the original pixels, and only the slice that is kept is enlarged (much less work
    than enlarging the whole picture and throwing most of it away, and the same result)."""
    fl, sh = _flags(info), _sharp(info, H / max(1, info["height"]))
    iw, ih = info["width"], info["height"]
    if iw * H <= ih * W:                       # no wider than 9:16: nothing to slide, cut a little off top and bottom
        return f"scale={W}:{H}:force_original_aspect_ratio=increase{fl},crop={W}:{H}{sh}"
    cw = min(iw, int(round(ih * W / H / 2)) * 2)          # width of the slice: 608 of a 1920x1080 picture
    expr = _window_expr(info, iw, cw)
    x = f"'{expr}'" if expr else f"{(iw - cw) // 2}"
    return f"crop={cw}:{ih}:x={x}:y=0,scale={W}:{H}{fl}{sh}"


def _square_crop(info: dict) -> str:
    """A square cut of the picture (Signature design). The cut moves with the focus keys."""
    plain = "crop=w='min(iw,ih)':h='min(iw,ih)'"
    iw, ih = info["width"], info["height"]
    if iw <= ih:
        return plain
    expr = _window_expr(info, iw, ih)
    return plain if expr is None else f"crop=w={ih}:h={ih}:x='{expr}':y=0"


def _fit_scale(info: dict, fw: int, fh: int) -> str:
    """Resize the whole picture to fw x fh (the designs that show it uncropped)."""
    return f"scale={fw}:{fh}{_flags(info)}{_sharp(info, fw / max(1, info['width']))}"


def _picture(info: dict, crop: str, w: int, h: int, top: int, bottom: int, out: str) -> list[str]:
    """The picture of a cropping design, from [src] to [out], w x h big. `crop` cuts the window out of it.
    While nobody is in the picture (a slide, a photo) the WHOLE picture is shown instead, on a blurred copy of itself,
    placed between `top` and `bottom` so that captions do not cover it. [WHOLE] stands for the source video."""
    spans = info.get("whole")
    if not spans:
        return [f"[src]{crop}[{out}]"]
    full = info.get("original") or info                     # the source, also when an AI-enlarged slice is used
    fw, fh = _fit(full["width"], full["height"], w, bottom - top)
    x, y = (w - fw) // 2, min(max((h - fh) // 2, top), bottom - fh)
    bw, bh = w // 8 * 2, h // 8 * 2
    # the background: dark pictures keep their brightness, bright ones are dimmed so that white captions stand out
    dim = "lutyuv=y=minval+0.04*(maxval-minval)+(val-minval)*(0.95-0.47*(val-minval)/(maxval-minval))"
    always = len(spans) == 1 and spans[0][0] <= 0 and spans[0][1] >= info["length"] - 0.001
    layer = "whole" if not always else out
    g = ["[WHOLE]split[wa][wb]",
         f"[wa]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},gblur=sigma=26,"
         f"{dim},eq=saturation=1.2,scale={w}:{h}:flags=bicubic[wbg]",
         f"[wb]{_fit_scale(full, fw, fh)}[wfg]"]
    if always:
        return ["[src]nullsink", *g, f"[wbg][wfg]overlay={x}:{y}[{out}]"]
    soft = "".join(f",fade=t=in:st={a:.3f}:d={fi:.3f}:alpha=1:enable='between(t,{a:.3f},{a + fi + 0.04:.3f})'"
                   for a, _, fi, _ in spans if fi)
    soft += "".join(f",fade=t=out:st={b:.3f}:d={fo:.3f}:alpha=1:enable='between(t,{b:.3f},{b + fo + 0.04:.3f})'"
                    for _, b, _, fo in spans if fo)

    def edge(t: float) -> float:                             # just before the first frame (at 30 a second) after the cut
        return round(t * 30) / 30 - 0.01
    on = summed([f"between(t,{edge(a):.3f},{edge(b + fo):.3f})" for a, b, _, fo in spans])
    return [f"[src]{crop}[cut]", *g,
            f"[wbg][wfg]overlay={x}:{y}{',format=yuva420p' + soft if soft else ''}[{layer}]",
            f"[cut][{layer}]overlay=0:0:enable='{on}'[{out}]"]


# --------------------------------------------------------------------------- #
# the six designs - each returns (filter graph ending in [base], extra inputs)
# --------------------------------------------------------------------------- #
SRC = "[0:v]setsar=1,fps=30[src]"


def _signature(ass, words, title, dur, info, captions):
    t = _tags(7, 83, 476, "Georgia", 50, bold=False, outline=0)
    title_event(ass, title, dur, t, wrap=34)
    if captions:
        caption_chunks(ass, words, _tags(8, 540, 1650, "Arial", 54, outline=4), max_dur=2.0, max_words=6)
    logo = brand.path("logo")
    g = [SRC,
         f"color=c=0x131313:s={W}x{H}:r=30[bg]",
         *_picture(info, f"{_square_crop(info)},scale=940:940{_flags(info)}"
                         f"{_sharp(info, 940 / max(1, min(info['width'], info['height'])))}", 940, 940, 0, 940, "fg"),
         f"[bg][fg]overlay=70:640:shortest=1{'[t1]' if logo else '[base]'}"]
    if not logo:
        return ";".join(g), []
    g += [# any shape of logo fits above the title: at most 420 wide and 160 high, centred on the same line
         "[1:v]scale=420:160:force_original_aspect_ratio=decrease[lg]",
         "[t1][lg]overlay=105:'332-floor(h/2)'[base]"]
    return ";".join(g), [["-i", str(logo)]]


def _fullbleed(ass, words, title, dur, info, captions):
    title_event(ass, title, dur, _tags(8, 540, 104, "Arial", 58, outline=6, shadow=2), wrap=26)      # high up, to stay clear of the face
    if captions:
        caption_chunks(ass, words, _tags(2, 540, 1500, "Arial", 66, outline=6, shadow=2), max_dur=1.8, max_words=5)
    g = [SRC, *_picture(info, _cover_crop(info), W, H, 280, 1320, "base")]
    return ";".join(g), []


def _blurframe(ass, words, title, dur, info, captions):
    fw, fh = _fit(info["width"], info["height"], W, 1400)
    fy = (H - fh) // 2
    title_event(ass, title, dur, _tags(2, 540, max(260, fy - 60), "Arial", 60, outline=0, shadow=3), wrap=24)
    if captions:
        cy = fy + fh + 70 if fy + fh < 1450 else fy + fh - 260
        caption_chunks(ass, words, _tags(8, 540, cy, "Arial", 58, outline=5, shadow=2), max_dur=2.0, max_words=6)
    g = [SRC, "[src]split[a][b]",
         "[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=10,"
         f"eq=brightness=-0.14:saturation=1.3,scale={W}:{H}:flags=bicubic[bg]",
         f"[b]{_fit_scale(info, fw, fh)}[fg]",
         f"[bg][fg]overlay=(W-w)/2:{fy}[base]"]
    return ";".join(g), []


def _cinema(ass, words, title, dur, info, captions):
    fw, fh = _fit(info["width"], info["height"], W, 1300)
    fy, fx = (H - fh) // 2, (W - fw) // 2
    title_event(ass, title, dur,
                _tags(2, 540, max(230, fy - 70), "Georgia", 40, bold=False, outline=0, spacing=5, color=SOFT),
                wrap=28, upper=True)
    if captions:
        caption_chunks(ass, words, _tags(8, 540, fy + fh + 90, "Georgia", 56, bold=False, italic=True,
                                         color=SOFT, outline=3, shadow=1), max_dur=2.2, max_words=7)
    g = [SRC, f"color=c=black:s={W}x{H}:r=30[bg]", f"[src]{_fit_scale(info, fw, fh)}[fg]",
         f"[bg][fg]overlay={fx}:{fy}:shortest=1[t1]",
         f"[t1]drawbox=x=90:y={fy - 28}:w=900:h=2:color=0xF39C12@0.9:t=fill,"
         f"drawbox=x=90:y={fy + fh + 26}:w=900:h=2:color=0xF39C12@0.9:t=fill[base]"]
    return ";".join(g), []


def _creator(ass, words, title, dur, info, captions):
    if captions:
        caption_pop(ass, words, _tags(5, 540, 1210, "Impact", 118, bold=False, outline=9, shadow=4, extra="\\q2"))
    # the big captions sit at 1210: a whole slide stays above them
    g = [SRC, *_picture(info, f"{_cover_crop(info)},eq=brightness=-0.04", W, H, 120, 1108 if captions else H - 120, "base")]
    return ";".join(g), []


def _aurora(ass, words, title, dur, info, captions):
    fw, fh = _fit(info["width"], info["height"], 1000, 1100)
    fx, fy = (W - fw) // 2, (H - fh) // 2 - 40
    title_event(ass, title, dur, _tags(2, 540, max(280, fy - 70), "Segoe UI Semibold", 64, bold=False, outline=0, shadow=2), wrap=24)
    if captions:
        cy = fy + fh + 80
        caption_chunks(ass, words, _tags(8, 540, cy, "Segoe UI Semibold", 50, bold=False, outline=18,
                                         outline_color="&H8C140A0A"), style="Pill", max_dur=1.9, max_words=5)
    g = [SRC,
         f"gradients=s={W}x{H}:r=30:c0=0x2b1466:c1=0x0b3a5e:c2=0x5a1f6e:nb_colors=3:x0=0:y0=0:x1={W}:y1={H}:speed=0.02[bg]",
         f"[src]{_fit_scale(info, fw, fh)}[fg]",
         f"[bg][fg]overlay={fx}:{fy}:shortest=1[t1]",
         f"[t1]drawbox=x={fx - 2}:y={fy - 2}:w={fw + 4}:h={fh + 4}:color=white@0.30:t=2[base]"]
    return ";".join(g), []


BUILDERS = {"signature": _signature, "fullbleed": _fullbleed, "blurframe": _blurframe,
            "cinema": _cinema, "creator": _creator, "aurora": _aurora}

from . import presets  # noqa: E402 - it uses the helpers above

BUILDERS.update(presets.BUILDERS)
CROPPING |= set(presets.BUILDERS)
NO_TITLE = {"creator"} | presets.NO_TITLE              # designs that never show a title
SHAPES = {"signature": (940, 940), **presets.SHAPES}   # how big the picture is in a design that does not fill 1080x1920 with it
FORMATS = [{"group": "Classic", "title": f["id"] not in NO_TITLE, **f} for f in FORMATS + presets.PRESETS]
for _f in FORMATS:                         # 1, 2, 3 … for the featured designs, 0 for the others
    _f["featured"] = presets.FEATURED.index(_f["id"]) + 1 if _f["id"] in presets.FEATURED else 0

# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #
CUT_SHARE = 0.7            # how much of the progress bar cutting out the speaker gets, in the designs that need it


def _compose(*, info: dict, start: float, end: float, title: str, words: list[dict], fmt: str, captions: bool,
             show_title: bool, workdir: Path, name: str, crop_keys: list[dict] | None = None,
             enhance: str = "better", original: dict | None = None, cut: Callable[[dict], dict] | None = None) -> tuple[str, list, float]:
    """Build the video filtergraph (ending in [vmain]) and any extra inputs for one design.
    `original` is the source video's own size when the first input is an AI-enlarged slice of it; the source is then
    the input after the extra ones. `cut` makes the mask of the speaker, for the designs that need one."""
    if fmt not in BUILDERS:
        fmt = "signature"
    dur = end - start
    info = {**info, "enhance": enhance if enhance in ENHANCE else "better"}
    if crop_keys:
        info = {**info, "length": dur, "original": original, "whole": tracking.whole_spans(crop_keys, start, dur)}
        if not original:                    # an enlarged slice was already cut out where the speaker is
            info["focus"] = {"keys": crop_keys, "start": start, "duration": dur}
    ass, spoken = Ass(), rel_words(words, start, end)
    if fmt in presets.CUTOUT:
        plan = {**presets.cut_plan(fmt, info, spoken, dur), "dur": dur, "whole": info.get("whole")}
        info["cutout"] = cut(plan) if cut else {"path": f"{name}_matte.mkv", "light": 110.0}
    graph, extra = BUILDERS[fmt](ass, spoken, title if show_title else "", dur, info, captions)
    if "[WHOLE]" in graph:                  # the whole picture always comes from the source itself
        if original:
            graph = graph.replace("[WHOLE]", f"[{1 + len(extra)}:v]setsar=1,fps=30,", 1)
        else:
            graph = graph.replace("[src]", "[both];[both]split[src][full]", 1).replace("[WHOLE]", "[full]", 1)
    fd = config.fonts_dir() if fmt not in presets.BUILDERS else presets.FONTS.as_posix()
    opt = f":fontsdir='{fd.replace(':', chr(92) + ':')}'" if fd else ""
    if ass.second:                          # also without captions: some designs have words of their own
        (workdir / f"{name}_mask.ass").write_text(ass.second.render(), encoding="utf-8")
        graph = graph.replace("[MASK]", f"subtitles=filename='{name}_mask.ass'{opt}")
    if ass.events:
        ass_name = f"{name}.ass"
        (workdir / ass_name).write_text(ass.render(), encoding="utf-8")
        graph += f";[base]subtitles=filename='{ass_name}'{opt},setsar=1,format=yuv420p[vmain]"
    else:
        graph += ";[base]setsar=1,format=yuv420p[vmain]"
    return graph, extra, dur


def encoder_args(enhance: str) -> list[str]:
    """Video encoder settings.

    Standard keeps the old quick setting (CRF 21). Better lowers the CRF to 19 and turns on adaptive quantisation
    mode 3, which gives dark scenes more bits. Measured on 10 s of dark and bright talking-head footage, "fast" /
    CRF 18 looked almost the same as "veryfast" / CRF 19 (SSIM 0.9764 vs 0.9756) but took 1.8x as long and 28 %
    more space, so the quick preset stays - weak computers are not made to wait for a gain nobody can see."""
    if enhance != "better":
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-profile:v", "high", "-x264-params", "aq-mode=3"]


def _graph_args(graph: str, file: Path) -> list[str]:
    """How ffmpeg gets the filter graph. Windows allows 32,767 letters in a command: a very long graph goes through a file."""
    if len(graph) < 20000:
        return ["-filter_complex", graph]
    file.write_text(graph, encoding="utf-8")
    return ["-/filter_complex", file.name]


def render_clip(*, src: str, info: dict, start: float, end: float, title: str, words: list[dict],
                fmt: str, captions: bool, show_title: bool, outro: bool, out_path: Path,
                workdir: Path, clip_id: str, on_progress: Callable[[float], None] | None = None,
                threads: int | None = None, crop_keys: list[dict] | None = None, enhance: str = "better",
                enlarged: dict | None = None) -> None:
    """`enlarged` = {"path", "width", "height"}: a video of the part of the picture the design uses, already enlarged
    by the AI upscaler. It then replaces the source picture (the sound still comes from the source)."""
    workdir.mkdir(parents=True, exist_ok=True)
    original = None
    if enlarged:
        original = dict(info)
        info = {**info, "width": enlarged["width"], "height": enlarged["height"]}
    matte = workdir / f"{clip_id}_matte.mkv"
    share = CUT_SHARE if fmt in presets.CUTOUT else 0.0          # finding the outline of the speaker takes most of the time

    def cut(plan: dict) -> dict:
        part = ["-i", enlarged["path"]] if enlarged else ["-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", src]
        return cutout.make(part, out=matte, threads=threads, on_progress=on_progress and (lambda f: on_progress(f * share)), **plan)

    graph, extra, dur = _compose(info=info, start=start, end=end, title=title, words=words, fmt=fmt,
                                 captions=captions, show_title=show_title, workdir=workdir, name=clip_id,
                                 crop_keys=crop_keys, enhance=enhance, original=original, cut=cut)

    a_in = 0 if not enlarged else 1 + len(extra)               # which input carries the sound
    graph += (f";[{a_in}:a]{even_sound(src, start, dur)}aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a0]" if info["has_audio"]
              else f";anullsrc=r=48000:cl=stereo:d={dur:.3f}[a0]")

    source_in = ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", src]
    inputs = [["-i", enlarged["path"]], *extra, source_in] if enlarged else [source_in, *extra]
    total = dur
    trail = brand.trailing() if outro else None
    if trail:
        od = trail["duration"]
        total += od
        oi = len(inputs)
        inputs.append(["-i", trail["path"]])
        graph += (f";[{oi}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,"
                  f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x131313,setsar=1,fps=30,format=yuv420p[tv]"
                  + (f";[{oi}:a]{even_sound(trail['path'])}aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{od:.3f}[ta]" if trail["has_audio"]
                     else f";anullsrc=r=48000:cl=stereo:d={od:.3f}[ta]") +
                  ";[vmain][a0][tv][ta]concat=n=2:v=1:a=1[vout][aout]")
        vmap, amap = "[vout]", "[aout]"
    else:
        vmap, amap = "[vmain]", "[a0]"

    args = [a for group in inputs for a in group]
    listing = workdir / f"{clip_id}_graph.txt"
    args += [*_graph_args(graph, listing), "-map", vmap, "-map", amap,
             *encoder_args(enhance), "-pix_fmt", "yuv420p", "-r", "30",
             *(["-threads", str(threads)] if threads else []),
             "-c:a", "aac", "-b:a", "192k" if enhance == "better" else "160k", "-movflags", "+faststart", str(out_path)]
    try:
        run_ffmpeg(args, cwd=workdir, total=total, on_progress=on_progress and (lambda f: on_progress(share + f * (1 - share))), threads=threads)
    finally:
        matte.unlink(missing_ok=True)
        listing.unlink(missing_ok=True)


def render_preview(*, src: str, info: dict, start: float, end: float, title: str, words: list[dict],
                   fmt: str, captions: bool, show_title: bool, out_path: Path, workdir: Path, name: str,
                   crop_keys: list[dict] | None = None, at: float | None = None, enhance: str = "better") -> None:
    """One small still frame through the real pipeline, so a design preview looks exactly like the final clip.
    `at` is the moment in the clip (seconds from its start) to show."""
    workdir.mkdir(parents=True, exist_ok=True)
    dur = end - start
    at = min(1.5, max(0.3, dur / 3)) if at is None else min(max(0.0, at), max(0.0, dur - 0.1))
    matte = workdir / f"{name}_matte.mkv"

    def cut(plan: dict) -> dict:                               # only the pictures around the moment that is shown
        return cutout.make(["-ss", f"{start:.3f}", "-t", f"{min(dur, at + 1.0):.3f}", "-i", src], out=matte, **{**plan, "spans": [(at - 0.5, at + 0.2)]})

    graph, extra, dur = _compose(info=info, start=start, end=end, title=title, words=words, fmt=fmt,
                                 captions=captions, show_title=show_title, workdir=workdir, name=name,
                                 crop_keys=crop_keys, enhance=enhance, cut=cut)
    graph += ";[vmain]scale=360:640:flags=bicubic[pv]"
    inputs = [["-ss", f"{start:.3f}", "-t", f"{min(dur, at + 1.0):.3f}", "-i", src], *extra]
    args = [a for group in inputs for a in group]
    listing = workdir / f"{name}_graph.txt"
    args += [*_graph_args(graph, listing), "-map", "[pv]", "-an", "-ss", f"{at:.2f}", "-frames:v", "1", "-q:v", "4", str(out_path)]
    try:
        run_ffmpeg(args, cwd=workdir)
    finally:
        matte.unlink(missing_ok=True)
        listing.unlink(missing_ok=True)


def make_thumb(video: Path, out: Path, at: float = 1.0) -> None:
    run_ffmpeg(["-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=405:-2", "-q:v", "4", str(out)])


def raw_cut(src: str, start: float, end: float, out: Path) -> None:
    run_ffmpeg(["-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", src,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac",
                "-movflags", "+faststart", str(out)], total=end - start)
