from __future__ import annotations

import pytest

from osc508 import Selection, one_line, split_text


@pytest.mark.parametrize(
    "text, line",
    [
        ("", ""),
        ("  a \n\t b  ", "a b"),
        ("\x1b[1;31mred\x1b[0m text", "red text"),
        ("\x1b]8;;https://example.com\x1b\\link\x1b]8;;\x07", "link"),
        ("\x1b(Bx", "x"),
        ("\x1b]never ends", "never ends"),
        ("│ a ──── b │", "a b"),
        ("█████░░ 50%", "50%"),
        ("⠋ Loading ⠙⠥ x", "Loading ⠙⠥ x"),
        ("a\u00a0\u3000b\u0007c", "a b c"),
        ("● on ✓", "● on ✓"),
    ],
)
def test_one_line(text: str, line: str) -> None:
    assert one_line(text) == line


@pytest.mark.parametrize(
    "text, parts",
    [
        ("", []),
        (" kept  ", [" kept  "]),
        ("word " * 300, ["word " * 204 + "word", "word " * 95]),
        ("a" * 600 + "\n" + "b b" * 200, ["a" * 600, "b b" * 200]),
        ("a\n" + "bb " * 400, ["a\n" + "bb " * 340 + "bb", "bb " * 59]),
        ("a" + "\n" * 2000, ["a"]),
        ("é" * 1000, ["é" * 512, "é" * 488]),
        ("x" + "é" * 600, ["x" + "é" * 511, "é" * 89]),
        ("😀" * 300, ["😀" * 256, "😀" * 44]),
    ],
)
def test_split_text(text: str, parts: list[str]) -> None:
    assert split_text(text) == parts


def test_caret() -> None:
    assert Selection.caret(3) == Selection(3, 3)
