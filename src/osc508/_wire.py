from __future__ import annotations

import base64
import binascii
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, NamedTuple, Union

from ._element import ActionName, Selection

QUERY = "\x1b[?2508$p"
"""Asks whether the terminal supports the protocol (§6.1)."""

FENCE = "\x1b[c"
"""A question every terminal answers, so that no answer to the one before it means no (§6.1), and its
answer to this one comes last (§6.6)."""

DISABLE = "\x1b[?2508l"

NUMERIC_ACTIONS: tuple[ActionName, ...] = (
    "click",
    "focus",
    "expand",
    "collapse",
    "increment",
    "decrement",
    "scroll_into_view",
    "scroll_up",
    "scroll_down",
    "show_context_menu",
    "dismiss",
    "custom",
)
"""The actions terminals send as numbers, from 1 (§9.1)."""

MAX_INBOUND = 6 * 16 * 1024 * 4 // 3 + 256
"""The longest input sequence worth keeping: a set_value with the longest value there can be, escaped
and in base64."""


def enable(actions: bool, text_actions: bool) -> str:
    """Starts a session. The action modes are reset by the first, so they come after it (§6.2)."""
    return "\x1b[?2508h" + "\x1b[?2509h" * actions + "\x1b[?2510h" * text_actions


class Capabilities(NamedTuple):
    """What the terminal can take (§5.1). The defaults are what every terminal has to accept."""

    chunk: int = 4 * 1024
    """The largest single escape sequence, in bytes."""
    message: int = 256 * 1024
    """The largest message, in bytes of JSON."""
    nodes: int = 2000
    key: str | None = None
    """What the terminal wants back in every sequence, to tell the program from text that is only
    printed (§6.2). Never log it. Terminals from before draft 0.3.25 have none."""


class Demand(NamedTuple):
    resync: bool
    """The terminal rejected an update, rather than a consumer starting to want trees (§5)."""


@dataclass(frozen=True)
class Idle:
    pass


@dataclass(frozen=True)
class NodeAction:
    node: int
    name: ActionName
    details: dict[str, Any] = field(default_factory=dict)
    """The other fields of the `Action` it becomes."""


Event = Union[Capabilities, Demand, Idle, NodeAction]


def _session_key(numbers: list[int]) -> str | None:
    """The key at the start of `numbers`, if all of it is there and in range (§6.2)."""
    key = numbers[:3]
    if len(key) < 3 or not all(1 <= n <= 65535 for n in key):
        return None
    return ".".join(map(str, key))


def _with_key(params: str, key: str | None) -> str:
    """A sequence's parameters with the session key, if there is one (§6.2)."""
    return f"{params}:k={key}" if key else params


def clear(key: str | None) -> str:
    """Says that there's no tree right now (§4)."""
    return f"\x1b]508;{_with_key('t=clear', key)}\x1b\\"


def to_sequences(params: str, payload: str, group: int, limits: Capabilities) -> list[str]:
    """A message as escape sequences no longer than the terminal takes (§3.3), each with the session
    key. `group` is different for each message."""
    params = _with_key(params, limits.key)
    chunk = limits.chunk
    data = base64.b64encode(payload.encode()).decode().rstrip("=")

    def wrap(extra: str, piece: str) -> str:
        return f"\x1b]508;{params}{extra};{piece}\x1b\\"

    if len(wrap("", data)) <= chunk:
        return [wrap("", data)]
    room = chunk - len(wrap(f":i={group}:n=99999:m=1", ""))
    return [
        wrap(f":i={group}:n={n}" + ":m=1" * (at + room < len(data)), data[at : at + room])
        for n, at in enumerate(range(0, len(data), room))
    ]


_surrogate = re.compile("[\ud800-\udfff]")
_mode_report = re.compile(r"\x1b\[\?2508;([0-9]{1,9})\$y")
_device_attributes = re.compile(r"\x1b\[\?[0-9;]*c")
_own = re.compile(r"\x1b(?:\[\?508;[0-9;]*y\Z|\]508;)")
_message = re.compile(r"\x1b\[\?508;([0-9;]+)y")


def mode_report(sequence: str) -> int | None:
    """Reads a report on DEC private mode 2508: 1 and 2 mean the terminal speaks the protocol (§5)."""
    match = _mode_report.fullmatch(sequence)
    return int(match[1]) if match else None


def is_device_attributes(sequence: str) -> bool:
    return _device_attributes.fullmatch(sequence) is not None


def is_own(sequence: str) -> bool:
    """Whether a sequence is the protocol's, whatever revision it's from."""
    return mode_report(sequence) is not None or _own.match(sequence) is not None


def from_sequence(sequence: str) -> Event | None:
    """Reads one of the terminal's messages (§5, §9.3)."""
    if sequence.startswith("\x1b]508;"):
        return _text_action(sequence)
    match = _message.fullmatch(sequence)
    if not match:
        return None
    # An empty parameter is 0 (§5), and no number that means anything is longer than 10 digits.
    kind, *p = (int(n[:12] or "0") for n in match[1].split(";"))
    if kind == 1 and len(p) >= 5:
        least = Capabilities()
        return Capabilities(
            max(least.chunk, p[1] * 1024), max(least.message, p[2] * 1024), max(least.nodes, p[3]),
            _session_key(p[5:]),
        )
    if kind == 2:
        return Demand(resync=p[:1] == [1])
    if kind == 3:
        return Idle()
    if kind != 4 or len(p) < 3 or not 1 <= p[2] <= len(NUMERIC_ACTIONS):
        return None
    high, low, code = p[:3]
    # Each half of the id is 16 bits, and no node has the id 0.
    if high > 0xFFFF or low > 0xFFFF or not high + low:
        return None
    name = NUMERIC_ACTIONS[code - 1]
    if name != "custom":
        return NodeAction(high * 65536 + low, name)
    custom_id = p[3] if len(p) > 3 else 0
    if not 1 <= custom_id <= 65535:
        return None
    return NodeAction(high * 65536 + low, name, {"custom_id": custom_id})


def _text_action(sequence: str) -> NodeAction | None:
    """Reads a text action. It has to come in one piece, as every known terminal sends it."""
    body = re.sub(r"(?:\x07|\x1b\\)\Z", "", sequence[len("\x1b]508;") :])
    params, _, payload = body.partition(";")
    pairs = dict(pair.split("=", 1) for pair in params.split(":") if "=" in pair)
    node = pairs.get("node", "")
    if pairs.get("t") != "action" or not re.fullmatch("[0-9]{1,10}", node):
        return None
    if not 1 <= int(node) <= 0xFFFFFFFF:
        return None
    # Only the first chunk and the last at once is all of them (§3.3).
    if pairs.get("n", "0") != "0" or pairs.get("m") == "1":
        return None
    try:
        padding = "=" * (-len(payload.rstrip("=")) % 4)
        text = base64.b64decode(payload.rstrip("=") + padding, validate=True).decode()
        data = json.loads(text)
    except (binascii.Error, ValueError, RecursionError):
        return None
    if not isinstance(data, dict):
        return None
    if pairs.get("do") == "set_value":
        value, num = data.get("value"), _number(data.get("num"))
        if isinstance(value, str):
            # Half a surrogate pair isn't text.
            if _surrogate.search(value):
                return None
            return NodeAction(int(node), "set_value", {"value": value})
        if num is not None:
            return NodeAction(int(node), "set_value", {"num": num})
    if pairs.get("do") == "set_selection":
        anchor, focus = _offset(data.get("anchor")), _offset(data.get("focus"))
        if anchor is not None and focus is not None:
            selection = Selection(anchor, focus)
            return NodeAction(int(node), "set_selection", {"selection": selection})
    return None


def _number(value: object) -> float | None:
    # JSON's true and false are ints in Python.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return value if math.isfinite(value) else None
    except OverflowError:
        return None


def _offset(value: object) -> int | None:
    """A whole number from 0, however it's written: 2.0 is one, and 1.5 isn't (§8.6)."""
    number = _number(value)
    return int(number) if number is not None and number >= 0 and number % 1 == 0 else None


_start = re.compile(r"\x1b[\[\]]|\x1b\Z")
_whole = re.compile(
    r"\x1b\[[\x20-\x3f]*[^\x20-\x3f]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\|\x1b(?=[^\\]))"
)


class Scanner:
    """Finds CSI and OSC sequences in input that arrives in pieces."""

    def __init__(self) -> None:
        self._partial = ""
        """The start of a sequence that the input hasn't finished yet."""

    def scan(self, data: str) -> tuple[list[str], bool]:
        """The sequences that end in the input, and whether the input was nothing but whole ones of
        the protocol's."""
        text = self._partial + data
        # How far the new input is the protocol's own.
        covered = len(self._partial)
        self._partial = ""
        sequences: list[str] = []
        at = 0
        while start := _start.search(text, at):
            at = start.start()
            match = _whole.match(text, at)
            if not match:
                if len(text) - at <= MAX_INBOUND:
                    self._partial = text[at:]
                break
            whole = match[0]
            if whole.endswith("\x1b"):
                # An escape cuts a sequence short, and may start the next.
                at = match.end() - 1
                continue
            if at == covered and is_own(whole):
                covered = match.end()
            at = match.end()
            sequences.append(whole)
        return sequences, bool(data) and covered == len(text)
