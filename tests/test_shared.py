"""The spec's shared examples of what a terminal sends.

replies.json is a copy of https://github.com/osc508/spec/blob/main/tests/replies.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from osc508._node import typed
from osc508._wire import Capabilities, Demand, Event, Idle, Scanner, from_sequence

EXAMPLES = json.loads(Path(__file__).with_name("replies.json").read_text("utf-8"))


def describe(event: Event, lines: bool) -> dict[str, Any]:
    """A message as the examples write it."""
    if isinstance(event, Capabilities):
        return {"kind": "capabilities", **event._asdict()}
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


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda example: str(example["name"]))
def test_reply(example: dict[str, Any]) -> None:
    scanner = Scanner()
    events = [
        from_sequence(sequence) for read in example["reads"] for sequence in scanner.scan(read)[0]
    ]
    lines = example.get("node", {}).get("multiline") is True
    assert [describe(event, lines) for event in events if event] == example["expect"]
