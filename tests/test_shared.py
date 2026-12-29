"""The spec's shared examples: what a terminal sends, and what a program sends for a tree.

replies.json and trees.json are copies of the ones in https://github.com/osc508/spec/tree/main/tests.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from osc508 import Bounds, CustomAction, Element, Region, Selection, Tree, format
from osc508._node import Compiler, changes, full_update, typed
from osc508._wire import Capabilities, Demand, Event, Idle, Scanner, from_sequence

REPLIES = json.loads(Path(__file__).with_name("replies.json").read_text("utf-8"))
TREES = json.loads(Path(__file__).with_name("trees.json").read_text("utf-8"))


def describe(event: Event, lines: bool) -> dict[str, Any]:
    """A message as the examples write it."""
    if isinstance(event, Capabilities):
        found = {"kind": "capabilities", **event._asdict()}
        if event.key is None:
            del found["key"]
        return found
    if isinstance(event, Demand):
        return {"kind": "demand", "reason": int(event.resync)}
    if isinstance(event, Idle):
        return {"kind": "idle"}
    details = dict(event.details)
    if "selection" in details:
        details = details["selection"]._asdict()
    if "value" in details:
        details["value"] = typed(details["value"], lines)
    return {"kind": "action", "node": event.node, "action": event.name, **details}


@pytest.mark.parametrize("example", REPLIES, ids=lambda example: str(example["name"]))
def test_reply(example: dict[str, Any]) -> None:
    scanner = Scanner()
    events = [
        from_sequence(sequence) for read in example["reads"] for sequence in scanner.scan(read)[0]
    ]
    lines = example.get("node", {}).get("multiline") is True
    assert [describe(event, lines) for event in events if event] == example["expect"]


def element(json: dict[str, Any]) -> Element:
    """An element as the examples write it. It fails on a field that `Element` doesn't have."""
    fields = dict(json)
    fields["children"] = [element(child) for child in json.get("children", [])]
    if "custom_actions" in fields:
        fields["custom_actions"] = [CustomAction(**action) for action in fields["custom_actions"]]
    if "bounds" in fields:
        fields["bounds"] = Bounds(*fields["bounds"])
    if "selection" in fields:
        fields["selection"] = Selection(**fields["selection"])
    return Element(**fields)


def shared_tree(json: dict[str, Any]) -> Tree:
    fields = {**json, "root": element(json["root"])}
    if "region" in fields:
        fields["region"] = Region(**fields["region"])
    return Tree(**fields)


@pytest.mark.parametrize("example", TREES, ids=lambda example: str(example["name"]))
def test_tree(example: dict[str, Any]) -> None:
    compiler = Compiler()
    tree = shared_tree(example["tree"])
    assert format(tree) == example["format"]
    first = compiler.compile(tree, 2000)
    assert json.loads(full_update(first, "t", 1)) == example["update"]
    if "then" in example:
        change = changes(first, compiler.compile(shared_tree(example["then"]), 2000), 2)
        assert (json.loads(change[0]) if change else None) == example["change"]
