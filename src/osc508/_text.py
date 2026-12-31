from __future__ import annotations

import re

from ._node import MAX_TEXT

_escapes = re.compile(
    r"\x1b(?:\[[0-?]*[ -/]*[@-~]|[\]PX^_][^\x07\x1b]*(?:\x07|\x1b\\)|[ -/]*[0-~])"
)
_drawing = re.compile("[\x00-\x1f\x7f-\x9f\u2500-\u259f]")
_SPACES = b"\t\n\v\f\r "


def one_line(text: str) -> str:
    """Text as one line, for a label. It takes out what only means something to the eye: colors and
    other escape sequences, box drawing and blocks, a braille pattern on its own, which is a frame of
    a spinner, and the spaces and line breaks that line things up."""
    words = _drawing.sub(" ", _escapes.sub("", text)).split()
    return " ".join(word for word in words if len(word) > 1 or not "\u2800" <= word <= "\u28ff")


def split_text(text: str) -> list[str]:
    """Splits text into parts that each fit into one label or one announcement, which are cut off
    otherwise. It splits at line ends or spaces if it can, and drops the spaces there. Empty text has
    no parts."""
    data = text.encode(errors="replace")
    if len(data) <= MAX_TEXT:
        return [text] if text else []
    parts = []
    while len(data) > MAX_TEXT:
        end = MAX_TEXT
        while data[end] & 0xC0 == 0x80:
            end -= 1
        cut = end
        if data[end] not in _SPACES:
            line = data.rfind(b"\n", 0, end)
            space = max(data.rfind(byte, 0, end) for byte in _SPACES)
            if line >= MAX_TEXT // 2:
                cut = line
            elif space >= 0:
                cut = space
        parts.append(data[:cut].rstrip(_SPACES))
        data = data[cut:].lstrip(_SPACES)
    parts.append(data)
    return [part.decode() for part in parts if part]
