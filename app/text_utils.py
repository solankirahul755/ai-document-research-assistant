"""Small text clean-up helpers shared by indexing and answer generation."""

import re


# Private-use code points are how PDF fonts encode bullets/icons (Wingdings
# and friends). They render as empty boxes in the browser, so strip them.
_PRIVATE_USE = re.compile(r"[\uE000-\uF8FF\uf000-\uf0ff]")

_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u00a0": " ",
    "\u200b": "",
}


def clean_extracted_text(text: str) -> str:
    if not text:
        return ""

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    for source, replacement in _LIGATURES.items():
        text = text.replace(source, replacement)

    text = _PRIVATE_USE.sub("", text)

    # Tidy the gaps the removed glyphs leave behind.
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
