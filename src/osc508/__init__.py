"""Adds OSC 508 support to terminal programs, to make them accessible."""

from ._client import Client
from ._element import (
    Action,
    ActionName,
    Bounds,
    CustomAction,
    Element,
    Live,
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

__all__ = [
    "Action",
    "ActionName",
    "Bounds",
    "Client",
    "CustomAction",
    "Element",
    "Live",
    "Popup",
    "Presentation",
    "Priority",
    "Region",
    "Role",
    "Selection",
    "Tree",
    "TreeError",
    "format",
]
