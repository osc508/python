from __future__ import annotations

import base64
import json
import re
import threading
import time
from typing import Any

import pytest

from osc508 import (
    Action,
    Bounds,
    Client,
    CustomAction,
    Element,
    Region,
    Selection,
    Tree,
    TreeError,
    format,
)
from osc508._node import Compiler

DEMAND = "\x1b[?508;2y"
RESYNC = "\x1b[?508;2;1y"


class Fake:
    """A client, and a terminal at the other end of its escape sequences."""

    def __init__(self, supported: bool = True, answers: bool = True, **options: Any) -> None:
        self.written: list[str] = []
        self.actions: list[Action] = []
        self.supported = supported
        self.answers = answers
        self._replies: list[str] = []
        options.setdefault("on_action", self.actions.append)
        self.client = Client("test", self.write, **options)
        self.client.start()
        self.reply()

    def write(self, data: str) -> None:
        self.written.append(data)
        if "\x1b[?2508$p" in data and self.supported:
            self._replies.append("\x1b[?2508;2$y")
        if "\x1b[c" in data:
            self._replies.append("\x1b[?62;22c")

    def reply(self) -> None:
        while self.answers and self._replies:
            self.client.feed(self._replies.pop(0))

    def messages(self, kind: str) -> list[dict[str, Any]]:
        found, partial = [], ""
        for data in self.written:
            for params, payload in re.findall(rf"\x1b\]508;t={kind}([^;]*);([^\x1b]*)", data):
                partial += payload
                if ":m=1" not in params:
                    found.append(decode(partial))
                    partial = ""
        return found

    @property
    def updates(self) -> list[dict[str, Any]]:
        return self.messages("update")


def decode(payload: str) -> Any:
    return json.loads(base64.b64decode(payload + "=" * (-len(payload) % 4)))


def encode(value: object) -> str:
    return base64.b64encode(json.dumps(value).encode()).decode()


def files(*labels: str, focus: str | None = None) -> Tree:
    options = [Element("option", key=label, label=label, actions=["click"]) for label in labels]
    return Tree(
        Element("listbox", key="list", label="Files", children=options), focus=focus or labels[0]
    )


def group(*children: Element) -> Tree:
    return Tree(Element("group", children=children))


def test_sends_only_the_query_to_a_terminal_without_the_protocol() -> None:
    fake = Fake(supported=False)
    fake.client.feed(DEMAND)
    fake.client.publish(files("a"))
    assert fake.written == ["\x1b[?2508$p\x1b[c"]
    assert fake.client.supported is False
    assert not fake.client.wanted


def test_repeats_the_session_key() -> None:
    fake = Fake()
    fake.written.clear()
    fake.client.feed("\x1b[?508;1;1;4;1024;10000;7;12345;54321;33333y" + DEMAND)
    fake.client.publish(files("a", "b"))
    fake.client.publish(files("a", "b", focus="b"))
    fake.client.announce("hi")
    fake.client.clear()
    # The terminal starts a session over if the mode is set again.
    fake.client.feed("\x1b[?508;1;1;4;1024;10000;7;1;2;3y" + DEMAND)
    fake.client.publish(files(*(str(n) + "x" * 900 for n in range(9))))
    for start in (
        "t=update:f=1:k=12345.54321.33333;",
        "t=update:k=12345.54321.33333;",
        "t=announce:k=12345.54321.33333;",
        "t=clear:k=12345.54321.33333\x1b\\",
        "t=update:f=1:k=1.2.3:i=",
    ):
        assert start in "".join(fake.written)
    assert all(":k=" in sequence and len(sequence) <= 4096 for sequence in fake.written)
    # The next session has its own.
    fake.client.suspend(0)
    fake.client.resume()
    fake.client.feed(DEMAND)
    fake.client.publish(files("a"))
    assert "t=update:f=1;" in fake.written[-1]


def test_sends_a_full_tree_on_demand_then_only_what_changed() -> None:
    fake = Fake(text_actions=True)
    assert fake.written[1] == "\x1b[?2508h\x1b[?2509h\x1b[?2510h"
    fake.client.publish(files("a", "b"))
    assert fake.updates == []

    fake.client.feed("\x1b[?508;1;1;4;1024;10000;7y" + DEMAND)
    fake.client.publish(files("a", "b"))
    fake.client.publish(files("a", "b"))
    fake.client.publish(files("a", "b", focus="b"))
    fake.client.publish(files("a", "b", "c"))
    full, focus, added = fake.updates
    assert full == {
        "seq": 1,
        "full": True,
        "root": 1,
        "focus": 2,
        "name": "test",
        "presentation": "replace",
        "region": None,
        "nodes": [
            {"id": 1, "role": "listbox", "label": "Files", "children": [2, 3]},
            {"id": 2, "role": "option", "label": "a", "actions": ["click"]},
            {"id": 3, "role": "option", "label": "b", "actions": ["click"]},
        ],
    }
    assert focus == {"seq": 2, "focus": 3}
    assert [node["id"] for node in added["nodes"]] == [1, 4]
    assert added["focus"] == 2


@pytest.mark.parametrize(
    "demand, full", [(RESYNC, [1, 0, 1, 0, 1, 0, 1, 1, 1, 1]), (DEMAND, [1, 0] * 5)]
)
def test_stops_sending_changes_if_the_terminal_keeps_losing_them(
    demand: str, full: list[int]
) -> None:
    fake = Fake()
    for turn in range(5):
        fake.client.feed(demand if turn else DEMAND)
        fake.client.publish(files("a", "b", "c", f"x{turn}"))
        fake.client.publish(files("a", "b", "c", f"y{turn}"))
    assert [int("full" in update) for update in fake.updates] == full
    fake.client.feed("\x1b[?508;3y")
    assert not fake.client.wanted


def test_numbers_the_chunks_of_a_long_message() -> None:
    fake = Fake()
    fake.client.feed(DEMAND)
    fake.client.publish(files(*(f"file number {n}" for n in range(300))))
    chunks = [data for data in fake.written if "t=update" in data]
    assert len(chunks) > 2
    assert all(len(chunk) <= 4096 for chunk in chunks)
    assert [re.findall(r":n=(\d+)", chunk) for chunk in chunks] == [
        [str(n)] for n in range(len(chunks))
    ]
    assert [":m=1" in chunk for chunk in chunks] == [True] * (len(chunks) - 1) + [False]
    assert len(fake.updates[0]["nodes"]) == 301


def test_passes_on_the_actions_an_element_listed() -> None:
    fake = Fake(text_actions=True)
    fake.client.feed(DEMAND)
    fake.client.publish(
        group(
            Element(
                "button",
                key="go",
                label="Go",
                actions=["click"],
                custom_actions=[CustomAction(3, "Stage")],
            ),
            Element("searchbox", key="query", label="Query", actions=["set_value", "set_selection"]),
        )
    )
    data = (
        "abc\x1b[?508;4;0;2;1y\x1b[A\x1b[?508;4;0;2;2y\x1b[?508;4;0;2;12;3y\x1b[?508;4;0;9;1y"
        f"\x1b]508;t=action:node=3:do=set_value;{encode({'value': 'naïve'})}\x1b\\"
        f"\x1b]508;t=action:node=3:do=set_selection;{encode({'anchor': 1, 'focus': 2})}\x07"
    )
    assert not any(fake.client.feed(character) for character in data)
    assert fake.actions == [
        Action("go", "click"),
        Action("go", "custom", custom_id=3),
        Action("query", "set_value", value="naïve"),
        Action("query", "set_selection", selection=Selection(1, 2)),
    ]


@pytest.mark.parametrize(
    "data, own",
    [
        (DEMAND, True),
        (DEMAND + "\x1b[?508;3y", True),
        ("\x1b[?2508;2$y", True),
        ("\x1b[?508;9y", True),
        ("\x1b]508;t=x;\x1b\\", True),
        ("", False),
        ("j", False),
        (f"j{DEMAND}", False),
        (f"{DEMAND}j", False),
        (f"{DEMAND}\x1b", False),
        (f"\x1b{DEMAND}", False),
        ("\x1b[?62;c", False),
        ("\x1b[?2026;2$y", False),
        ("\x1b]508;t=x;\x1b[?62;c", False),
    ],
)
def test_says_whether_input_was_only_the_protocols(data: str, own: bool) -> None:
    client = Fake().client
    # A sequence that was cut short doesn't get in the way of a whole one.
    client.feed("\x1b[?5")
    assert client.feed(data) is own


def test_announces_only_while_something_is_listening() -> None:
    fake = Fake()
    fake.client.announce("Nobody")
    fake.client.feed(DEMAND)
    fake.client.announce("Copied\n2 files")
    fake.client.announce("Disk full", "assertive")
    assert fake.messages("announce") == [
        {"text": "Copied 2 files", "priority": "polite"},
        {"text": "Disk full", "priority": "assertive"},
    ]


def test_suspends_and_resumes() -> None:
    fake = Fake()
    fake.client.feed(DEMAND)
    assert not fake.client.suspend(timeout=0)
    assert fake.written[-1] == "\x1b[?2508l\x1b[c"
    fake.client.feed(DEMAND)
    assert not fake.client.wanted
    fake.reply()
    assert fake.client.drained
    fake.client.resume()
    assert fake.written[-1] == "\x1b[?2508h\x1b[?2509h"
    fake.client.feed(DEMAND)
    assert fake.client.wanted
    fake.client.publish(files("a"))
    assert fake.updates[-1]["full"]


def test_close_waits_for_every_answer_from_another_thread() -> None:
    fake = Fake(answers=False)
    fake.client.feed("\x1b[?2508;2$y")
    drained = []
    closing = threading.Thread(target=lambda: drained.append(fake.client.close(timeout=10)))
    closing.start()
    fake.client.feed("\x1b[?62;22c")
    time.sleep(0.05)
    assert closing.is_alive()
    fake.client.feed("\x1b[?62;22c")
    closing.join(5)
    assert drained == [True]
    assert fake.written[1:] == ["\x1b[?2508h\x1b[?2509h", "\x1b[?2508l\x1b[c"]


def test_close_gives_up_on_a_terminal_that_never_answers() -> None:
    assert not Fake(answers=False).client.close(timeout=0.01)


def test_callbacks_can_use_the_client_from_another_thread() -> None:
    def publish() -> None:
        thread = threading.Thread(target=lambda: fake.client.publish(files("a")))
        thread.start()
        thread.join(5)

    fake = Fake(on_demand=publish)
    fake.client.feed(DEMAND)
    assert len(fake.updates) == 1


def test_an_answer_to_someone_elses_question_isnt_a_no() -> None:
    fake = Fake(answers=False)
    fake.client.feed("\x1b[?62;22c")
    assert fake.client.supported is False
    fake.client.feed("\x1b[?2508;2$y")
    assert fake.client.supported is True
    fake.client.close(timeout=0)
    fake.client.feed("\x1b[?62;22c")
    assert not fake.client.drained
    fake.client.feed("\x1b[?62;22c")
    assert fake.client.drained


def test_cleans_and_cuts_text_and_keeps_secrets() -> None:
    fake = Fake()
    fake.client.feed(DEMAND)
    fake.client.publish(
        group(
            Element("text", label="a\x1b[31m\nb\ud800"),
            Element("text", label="é" * 2000),
            Element("code", value="one\n\ttwo\r"),
            Element("textbox", value="hunter2", secret=True, selection=Selection(7, 7)),
            Element("textbox", value="👋 hi", selection=Selection(0, 99)),
            Element("textbox", value=""),
        )
    )
    nodes = fake.updates[0]["nodes"][1:]
    assert nodes[0]["label"] == "a [31m b\ufffd"
    assert len(nodes[1]["label"].encode()) <= 1024
    assert nodes[1]["label"].endswith("é…")
    assert nodes[2]["value"] == "one\n\ttwo "
    assert nodes[3] == {"id": 5, "role": "textbox", "secret": True}
    assert nodes[4]["selection"] == {"anchor": 0, "focus": 4}
    assert nodes[5] == {"id": 7, "role": "textbox", "value": ""}


def test_says_why_a_tree_cant_be_sent() -> None:
    fake = Fake()
    fake.client.feed(DEMAND)

    def code(tree: Tree) -> str:
        error = fake.client.publish(tree)
        assert isinstance(error, TreeError)
        return error.code

    deep = Element("text")
    for _ in range(70):
        deep = Element("group", children=[deep])
    assert code(Tree(deep)) == "too-deep"
    assert code(files(*map(str, range(2001)))) == "too-many-children"
    assert code(files(*map(str, range(2000)))) == "too-many-nodes"
    big = Element("code", value="x" * 16 * 1024)
    assert code(group(*[big] * 20)) == "too-large"
    assert fake.updates == []
    assert fake.client.publish(files("a")) is None
    assert len(fake.updates) == 1


def test_names_an_element_after_its_place_if_its_key_is_taken() -> None:
    fake = Fake()
    fake.client.feed(DEMAND)
    fake.client.publish(files("a", "b", "a"))
    fake.client.publish(files("a", "b", "a"))
    assert len(fake.updates) == 1
    fake.client.feed("\x1b[?508;4;0;2;1y\x1b[?508;4;0;4;1y")
    assert [action.key for action in fake.actions] == ["a", "list\0/2"]


def test_sends_only_numbers_that_terminals_take() -> None:
    fake = Fake()
    fake.client.feed(DEMAND)
    nan, infinity = float("nan"), float("inf")
    tree = group(
        Element("progressbar", num=nan, min=-infinity, max=infinity, bounds=Bounds(-1, 2, 4, 1)),
        Element("option", pos=0, size=-3, row=-1, col=0),
        Element("slider", num=-0.5, min=-1, max=1, step=0.1),
    )
    tree.region = Region(4, cursor=9)
    fake.client.publish(tree)
    [update] = fake.updates
    assert update["region"] == {"rows": 4}
    assert update["nodes"][1:] == [
        {"id": 2, "role": "progressbar", "bounds": [0, 2, 3, 1]},
        {"id": 3, "role": "option", "col": 0},
        {"id": 4, "role": "slider", "num": -0.5, "min": -1, "max": 1, "step": 0.1},
    ]

    # More rows than a terminal can have is no region.
    fake.client.publish(Tree(Element("group"), region=Region(65536)))
    assert fake.updates[-1]["region"] is None


def test_takes_control_characters_out_of_values_from_outside() -> None:
    fake = Fake(text_actions=True)
    fake.client.feed(DEMAND)
    fake.client.publish(
        group(
            Element("textbox", actions=["set_value"]),
            Element("textbox", multiline=True, actions=["set_value"]),
        )
    )
    payload = encode({"value": "ls\n\t\x1b[2J\x9brm\r"})
    for node in (2, 3):
        fake.client.feed(f"\x1b]508;t=action:node={node}:do=set_value;{payload}\x1b\\")
    assert [action.value for action in fake.actions] == ["ls[2Jrm", "ls\n\t[2Jrm"]


def test_format() -> None:
    assert format(files("a", "b")) == (
        'listbox "Files"\n  option "a" [click] *\n  option "b" [click]'
    )
    # Empty text is no key and no focus.
    assert format(Tree(Element("text", key=""), focus="")) == "text"


def test_counts_a_repeated_demand_for_one_update_once() -> None:
    fake = Fake()
    fake.client.feed(DEMAND)
    fake.client.publish(files("a", "x", "y"))
    fake.client.publish(files("b", "x", "y"))
    for _ in range(4):
        fake.client.feed(RESYNC)
    fake.client.publish(files("a", "x", "y"))
    fake.client.publish(files("b", "x", "y"))
    assert ["full" in update for update in fake.updates] == [True, False, True, False]


def test_forgets_the_ids_of_elements_that_are_gone() -> None:
    compiler = Compiler()
    first = compiler.compile(files("kept", "0"), 2000)
    for label in range(1, 6000):
        compiler.compile(files("kept", str(label)), 2000)
    last = compiler.compile(files("kept", "0"), 2000)
    assert list(last.nodes)[:2] == list(first.nodes)[:2]
    # Its old id was forgotten along the way.
    assert list(last.nodes)[2] > 6000


def test_clears_the_tree_until_the_next_one() -> None:
    fake = Fake()
    cleared = "\x1b]508;t=clear\x1b\\"
    fake.client.feed(DEMAND)
    fake.client.clear()  # there's no tree yet
    assert cleared not in fake.written
    fake.client.publish(files("a", "x", "y"))
    fake.client.publish(files("b", "x", "y"))
    fake.client.feed(DEMAND)  # the terminal still has the old one
    fake.client.clear()
    fake.client.clear()
    assert fake.written.count(cleared) == 1
    assert fake.client.wanted
    fake.client.publish(files("b", "x", "y"))
    assert ["full" in update for update in fake.updates] == [True, False, True]
    fake.client.feed("\x1b[?508;3y")
    fake.client.clear()  # no one wants trees
    fake.client.suspend(timeout=0)
    fake.client.resume()
    fake.client.feed(DEMAND)
    fake.client.clear()  # a new session has none
    assert fake.written.count(cleared) == 1
