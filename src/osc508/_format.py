from __future__ import annotations

import json
from typing import Iterator

from ._element import Element, Tree

_STATES = ("busy", "disabled", "required", "invalid", "protected", "multiselectable", "readonly")


def format(tree: Tree) -> str:
    """Writes a tree out for a test to compare, one element to a line, without a terminal (§11.5):

        group "Files"
          option "main.go" selected 1/2 [click] *

    The focus is marked with a star. Don't log the result: it has everything that's on screen in it
    (§12.4).
    """
    return "\n".join(_lines(tree.root, "", tree.focus))


def _quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def _lines(element: Element, indent: str, focus: str | None) -> Iterator[str]:
    parts: list[str] = [element.role]
    if element.label:
        parts.append(_quoted(element.label))
    if element.value is not None:
        parts.append(f"value={_quoted('' if element.protected else element.value)}")
    if element.placeholder:
        parts.append(f"placeholder={_quoted(element.placeholder)}")
    if element.description:
        parts.append(f"({element.description})")
    if element.selected:
        parts.append("selected")
    if element.checked is not None:
        parts.append(f"checked={str(element.checked).lower()}")
    if element.pressed is not None:
        parts.append(f"pressed={str(element.pressed).lower()}")
    if element.expanded is not None:
        parts.append("expanded" if element.expanded else "collapsed")
    parts += [state for state in _STATES if getattr(element, state)]
    if element.level:
        parts.append(f"level={element.level}")
    if element.pos:
        parts.append(f"{element.pos}/{element.size or '?'}")
    if element.selection:
        parts.append(f"caret={element.selection.focus}")
    actions = [*element.actions, *(action.label for action in element.custom_actions)]
    if actions:
        parts.append(f"[{', '.join(actions)}]")
    if element.key is not None and element.key == focus:
        parts.append("*")
    yield indent + " ".join(parts)
    for child in element.children:
        yield from _lines(child, indent + "  ", focus)
