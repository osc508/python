"""Adds OSC 508 support to terminal programs, to make them accessible."""

from ._client import Client
from ._element import (
    Action,
    ActionName,
    Bounds,
    CustomAction,
    Element,
    Live,
    Orientation,
    Popup,
    Presentation,
    Priority,
    Region,
    Role,
    Selection,
    Tree,
)
from ._format import format
from ._node import TreeError
from ._text import one_line, split_text

__all__ = [
    "Action",
    "ActionName",
    "Bounds",
    "Client",
    "CustomAction",
    "Element",
    "Live",
    "Orientation",
    "Popup",
    "Presentation",
    "Priority",
    "Region",
    "Role",
    "Selection",
    "Tree",
    "TreeError",
    "format",
    "one_line",
    "split_text",
]
