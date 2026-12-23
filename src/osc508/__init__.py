"""Describes a terminal program's interface to screen readers and other consumers, over OSC 508."""

from ._client import Client
from ._element import (
    Action,
    ActionName,
    Bounds,
    CustomAction,
    Element,
    Live,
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
    "Presentation",
    "Priority",
    "Region",
    "Role",
    "Selection",
    "Tree",
    "TreeError",
    "format",
]
