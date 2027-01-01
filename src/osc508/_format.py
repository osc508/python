from __future__ import annotations

import json
from typing import Iterator

from ._element import Element, Tree
from ._node import wire

_STATES = (
    "busy",
    "disabled",
    "required",
    "invalid",
    "secret",
    "multiselectable",
    "readonly",
)


def format(tree: Tree) -> str:
    """Writes a tree out as it would be sent, for a test to compare, one element to a line, without a
    terminal (§11.5):

        group "Files"
          option "main.py" selected 1/2 [click] *

    The focus is marked with a star. Don't log the result: it has everything that's on screen in it
    (§12.4).
    """
    return "\n".join(_lines(tree.root, "", tree.focus))


def _quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def _lines(element: Element, indent: str, focus: str | None) -> Iterator[str]:
    node = wire(element)
    parts: list[str] = [node["role"]]
    if node["label"]:
        parts.append(_quoted(node["label"]))
    value = "" if element.secret and element.value is not None else node["value"]
    if value is not None:
        parts.append(f"value={_quoted(value)}")
    if node["placeholder"]:
        parts.append(f"placeholder={_quoted(node['placeholder'])}")
    if node["description"]:
        parts.append(f"({node['description']})")
    if node["selected"]:
        parts.append("selected")
    for state in ("checked", "pressed"):
        if node[state] is not None:
            parts.append(f"{state}={str(node[state]).lower()}")
    if node["expanded"] is not None:
        parts.append("expanded" if node["expanded"] else "collapsed")
    if node["has_popup"]:
        parts.append(f"has_popup={node['has_popup']}")
    if node["orientation"]:
        parts.append(f"orientation={node['orientation']}")
    parts += [state for state in _STATES if node[state]]
    if node["level"]:
        parts.append(f"level={node['level']}")
    if node["num"] is not None:
        # 42.0 as 42, as in the other languages.
        num = node["num"]
        parts.append(f"num={int(num) if num % 1 == 0 else num}")
    if node["pos"]:
        parts.append(f"{node['pos']}/{node['size'] or '?'}")
    if node["selection"]:
        parts.append(f"caret={node['selection']['focus']}")
    actions = [*(node["actions"] or ()), *(action["label"] for action in node["custom_actions"] or ())]
    if actions:
        parts.append(f"[{', '.join(actions)}]")
    if element.key and element.key == focus:
        parts.append("*")
    yield indent + " ".join(parts)
    for child in element.children:
        yield from _lines(child, indent + "  ", focus)
