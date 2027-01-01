from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal

from ._element import ActionName, Bounds, Element, Priority, Region, Tree

# Limits that hold whatever the terminal advertises (§13).
MAX_DEPTH = 64
MAX_CHILDREN = 2000
MAX_TEXT = 1024
MAX_VALUE = 16 * 1024
MAX_CUSTOM_ACTIONS = 16
MAX_CELLS = 65535
"""The most columns or rows a terminal can have."""

Reason = Literal["too-deep", "too-many-children", "too-many-nodes", "too-large"]

_reasons: dict[Reason, str] = {
    "too-deep": "the tree is more than 64 levels deep",
    "too-many-children": "an element has more than 2000 children",
    "too-many-nodes": "the tree has more nodes than the terminal takes",
    "too-large": "the update is larger than the terminal takes",
}


class TreeError(Exception):
    """Why a tree can't be sent. These are bugs in the program: the terminal would turn the tree down
    too, and it still has the last one that could be sent."""

    def __init__(self, code: Reason) -> None:
        super().__init__(f"osc508: {_reasons[code]}")
        self.code: Reason = code


@dataclass
class Placed:
    """What the client needs to know about an element that the terminal has."""

    key: str
    actions: frozenset[ActionName]
    custom: frozenset[int]
    lines: bool


@dataclass
class Compiled:
    """A tree with ids. Nodes are kept as their JSON, so a later change to the program's elements
    can't reach them."""

    root: int
    focus: int
    presentation: str
    region: dict[str, int] | None
    nodes: dict[int, str] = field(default_factory=dict)
    placed: dict[int, Placed] = field(default_factory=dict)


class Compiler:
    """Gives elements ids that stay the same for as long as their keys do."""

    def __init__(self) -> None:
        self._ids: dict[str, int] = {}
        self._last = 0

    def _id(self, key: str) -> int:
        if key not in self._ids:
            self._last += 1
            self._ids[key] = self._last
        return self._ids[key]

    def compile(self, tree: Tree, max_nodes: int) -> Compiled:
        # Ids first, because relationships can point forwards.
        elements: list[tuple[Element, int, str, list[int]]] = []
        used: dict[str, int] = {}

        def place(element: Element, fallback: str, depth: int) -> int:
            if depth > MAX_DEPTH:
                raise TreeError("too-deep")
            if len(element.children) > MAX_CHILDREN:
                raise TreeError("too-many-children")
            if len(used) >= max_nodes:
                raise TreeError("too-many-nodes")
            key = element.key or fallback
            # A second element with a key is named after its place, so that the rest of the tree
            # still gets through.
            if key in used:
                key = fallback
            while key in used:
                key += "\0"
            used[key] = id = self._id(key)
            children: list[int] = []
            elements.append((element, id, key, children))
            for index, child in enumerate(element.children):
                children.append(place(child, f"{key}\0/{index}", depth + 1))
            return id

        root = place(tree.root, "\0root", 1)
        out = Compiled(
            root=root,
            focus=used.get(tree.focus or "", root),
            presentation=tree.presentation,
            region=_region(tree.region),
        )

        def related(keys: Iterable[str]) -> list[int]:
            return [used[key] for key in keys if key in used]

        for element, id, key, children in elements:
            wired = wire(element)
            node = {
                "id": id,
                **wired,
                "children": children or None,
                "labelled_by": related(element.labelled_by) or None,
                "described_by": related(element.described_by) or None,
                "controls": related(element.controls) or None,
                "active_descendant": used.get(element.active_descendant or ""),
            }
            out.nodes[id] = _json({name: value for name, value in node.items() if value is not None})
            out.placed[id] = Placed(
                key,
                frozenset(wired["actions"] or ()),
                frozenset(action["id"] for action in wired["custom_actions"] or ()),
                _has_lines(element),
            )
        # Drops ids that have been gone a while, so scrolling through a long history doesn't keep
        # every row of it.
        if len(self._ids) >= 4096 + 4 * len(used):
            self._ids = used
        return out


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _has_lines(element: Element) -> bool:
    """Whether an element's value can have more than one line."""
    return element.multiline or element.role in ("document", "code", "log")


def wire(element: Element) -> dict[str, Any]:
    """Copies an element, making it fit the limits (§13) and the rules on text (§12.1). Text that's too
    long is cut."""

    def text(value: str | None) -> str | None:
        return clean(value, MAX_TEXT) if value else None

    # A secret's value stays here, and so does how long it is (§12.3).
    value = None
    if element.value is not None and not element.secret:
        value = clean(element.value, MAX_VALUE, _has_lines(element))
    selection = None
    if element.selection and not element.secret:
        anchor, focus = (max(0, min(end, len(value or ""))) for end in element.selection)
        selection = {"anchor": anchor, "focus": focus}
    # The custom ones are listed by their labels instead (§9.1).
    actions = [action for action in element.actions if action != "custom"]
    custom = [
        {"id": action.id, "label": clean(action.label, MAX_TEXT)}
        for action in element.custom_actions
        if 1 <= action.id <= 65535
    ]
    return {
        "role": element.role,
        "label": text(element.label),
        "value": value,
        "description": text(element.description),
        "placeholder": text(element.placeholder),
        "lang": text(element.lang),
        "actions": actions or None,
        "custom_actions": custom[:MAX_CUSTOM_ACTIONS] or None,
        "selected": element.selected,
        "checked": element.checked,
        "expanded": element.expanded,
        "pressed": element.pressed,
        "has_popup": element.has_popup,
        "orientation": element.orientation,
        "busy": element.busy or None,
        "disabled": element.disabled or None,
        "required": element.required or None,
        "invalid": element.invalid or None,
        "secret": element.secret or None,
        "multiline": element.multiline or None,
        "multiselectable": element.multiselectable or None,
        "readonly": element.readonly or None,
        "num": _finite(element.num),
        "min": _finite(element.min),
        "max": _finite(element.max),
        "step": _finite(element.step),
        "pos": _index(element.pos) or None,
        "size": _index(element.size) or None,
        "level": _index(element.level) or None,
        "rows": _index(element.rows) or None,
        "cols": _index(element.cols) or None,
        "row": _index(element.row),
        "col": _index(element.col),
        "live": element.live,
        "selection": selection,
        "bounds": _cells(element.bounds) if element.bounds else None,
    }


def _finite(value: float | None) -> float | None:
    return value if value is not None and math.isfinite(value) else None


def _index(value: int | None) -> int | None:
    return value if value is not None and value >= 0 else None


def _cells(bounds: Bounds) -> list[int]:
    """The cells that bounds cover, without what's above or to the left of the screen (§7.5)."""

    def span(start: int, length: int) -> tuple[int, int]:
        first = max(0, min(start, MAX_CELLS))
        return first, max(0, min(start + length - first, MAX_CELLS))

    col, row, cols, rows = bounds
    left, width = span(col, cols)
    top, height = span(row, rows)
    return [left, top, width, height]


def _region(region: Region | None) -> dict[str, int] | None:
    if region is None or not 1 <= region.rows <= MAX_CELLS:
        return None
    if region.cursor is None or not 0 <= region.cursor < region.rows:
        return {"rows": region.rows}
    return {"rows": region.rows, "cursor": region.cursor}


_controls = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_controls_in_lines = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_surrogates = re.compile("[\ud800-\udfff]")


def clean(text: str, limit: int, lines: bool = False) -> str:
    """Replaces each control character with a space, so offsets into the text still hold, and cuts the
    text to a number of bytes without splitting a character."""
    if not text.isascii():
        text = _surrogates.sub("\ufffd", text)
    text = (_controls_in_lines if lines else _controls).sub(" ", text)
    data = text.encode()
    if len(data) <= limit:
        return text
    return data[: limit - len("…".encode())].decode(errors="ignore") + "…"


def typed(text: str, lines: bool) -> str:
    """Text for the program to put in an element, without control characters that nobody could have
    typed into it."""
    return (_controls_in_lines if lines else _controls).sub("", text)


def full_update(tree: Compiled, name: str, seq: int) -> str:
    """The whole tree, as an update that stands on its own."""
    head = {
        "seq": seq,
        "full": True,
        "root": tree.root,
        "focus": tree.focus,
        "name": clean(name, MAX_TEXT),
        "presentation": tree.presentation,
        "region": tree.region,
    }
    return _encode(head, tree.nodes.values())


def changes(before: Compiled, after: Compiled, seq: int) -> tuple[str, bool] | None:
    """What changed between two trees, and whether it has every node, which makes it no better than a
    full update. None if nothing did. Nodes that have gone are left for the terminal to notice (§8.3)."""
    head: dict[str, Any] = {"seq": seq}
    for name in ("root", "focus", "presentation", "region"):
        if getattr(before, name) != getattr(after, name):
            head[name] = getattr(after, name)
    nodes = [node for id, node in after.nodes.items() if before.nodes.get(id) != node]
    if not nodes and len(head) == 1:
        return None
    return _encode(head, nodes), len(nodes) == len(after.nodes)


def _encode(head: dict[str, Any], nodes: Iterable[str]) -> str:
    joined = ",".join(nodes)
    return _json(head)[:-1] + (f',"nodes":[{joined}]' if joined else "") + "}"


def encode_announcement(text: str, priority: Priority) -> str:
    return _json({"text": clean(text, MAX_TEXT), "priority": priority})
