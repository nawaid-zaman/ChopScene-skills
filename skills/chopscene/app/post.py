"""Post text: the caption and hashtags someone pastes next to a clip when they post it."""
from __future__ import annotations

import re
import unicodedata

CAPTION_CHARS = 300            # what is asked for; a longer one is refused or cut at LONGEST
LONGEST = 500
TAGS = 5
POST_CHARS = 2200              # the longest text Instagram and TikTok take; also the limit for the person's own changes

RULES = f"""Write the text a person pastes next to this clip when they post it on TikTok, Instagram Reels or YouTube Shorts.

Caption: one to three short sentences, at most {CAPTION_CHARS} characters, in the language of the clip. The first sentence makes people want to watch, the rest says what they get from it. Say only what the clip says: never invent facts, names, numbers or promises. Do not simply repeat the title. No stock clickbait, no quotes around it, at most one emoji.

Hashtags: 3 to {TAGS}, each one word without spaces. Specific to what is said first, one broader one last. No general ones like #fyp or #viral."""


def _tag(text: str) -> str:
    """Letters, vowel signs and digits of every language; a hashtag ends at anything else."""
    return "".join(ch for ch in unicodedata.normalize("NFC", text) if unicodedata.category(ch)[0] in "LMN" or ch in "_\u200c\u200d")


def tidy(caption: str, tags: list[str]) -> str:
    """The text as it is shown: the caption, an empty line, the hashtags. Empty when there is no caption."""
    caption = re.sub(r"\s+", " ", "".join(ch for ch in caption if ch.isspace() or unicodedata.category(ch) != "Cc")).strip()
    caption = re.sub(r"^[\"\u201c\u201e\u00ab](.*)[\"\u201d\u201c\u00bb]$", r"\1", caption).strip()
    kept: dict[str, str] = {}
    for tag in map(_tag, tags):
        if tag and not tag.isdigit():
            kept.setdefault(tag.casefold(), "#" + tag)
    return "\n\n".join(p for p in (caption, " ".join(list(kept.values())[:TAGS])) if p) if caption else ""
