from __future__ import annotations

import pytest

from osc508 import Element

LIST = Element(
    "listbox",
    "list",
    children=[
        Element("option", "a"),
        Element("group", "more", children=[Element("option", "b")]),
        Element("option", "c", hidden=True),
    ],
)


@pytest.mark.parametrize(
    "shown, current, at_item, focus, active",
    [
        (LIST, "a", False, "field", "a"),
        (LIST, "a", True, "a", None),
        (LIST, "b", True, "b", None),
        (LIST, "c", True, "field", None),
        (LIST, "gone", True, "field", None),
        (LIST, None, True, "field", None),
        (None, "a", True, "field", None),
    ],
)
def test_connect_list(
    shown: Element | None, current: str | None, at_item: bool, focus: str, active: str | None
) -> None:
    field = Element("combobox", "field")
    assert field.connect_list(shown, current, at_item=at_item) == focus
    assert field.active_descendant == active
    assert field.controls == (("list",) if shown else ())
    assert field.expanded == (shown is not None)


def test_textbox_is_not_expanded() -> None:
    field = Element("textbox", "field")
    assert field.connect_list(LIST, "a", at_item=False) == "field"
    assert field.expanded is None
