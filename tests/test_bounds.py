from __future__ import annotations

import pytest

from osc508 import Bounds


@pytest.mark.parametrize(
    ("bounds", "expected"),
    [
        (Bounds(12, 6, 3, 1), Bounds(12, 6, 3, 1)),
        (Bounds(-5, -5, 80, 24), Bounds(10, 5, 20, 10)),
        (Bounds(5, 14, 10, 4), Bounds(10, 14, 5, 1)),
        (Bounds(25, 3, 10, 4), Bounds(25, 5, 5, 2)),
        (Bounds(30, 5, 5, 1), None),
        (Bounds(10, 0, 5, 5), None),
        (Bounds(12, 6, 0, 1), None),
        (Bounds(12, 6, 3, -1), None),
    ],
)
def test_clip(bounds: Bounds, expected: Bounds | None) -> None:
    pane = Bounds(10, 5, 20, 10)
    assert bounds.clip(pane) == expected
    assert pane.clip(bounds) == expected


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        (Bounds(10, 3, 20, 1), Bounds(2, 3, 28, 1)),
        (Bounds(-1, 5, 4, 2), Bounds(-1, 3, 9, 4)),
        (Bounds(3, 3, 1, 1), Bounds(2, 3, 6, 1)),
        (Bounds(50, 50, 0, 1), Bounds(2, 3, 6, 1)),
    ],
)
def test_union(other: Bounds, expected: Bounds) -> None:
    label = Bounds(2, 3, 6, 1)
    assert label.union(other) == expected
    assert other.union(label) == expected
