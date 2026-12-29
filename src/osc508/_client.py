from __future__ import annotations

import threading
from typing import Callable

from ._element import Action, Priority, Tree
from ._node import (
    Compiled,
    Compiler,
    TreeError,
    changes,
    encode_announcement,
    full_update,
    typed,
)
from ._wire import (
    DISABLE,
    FENCE,
    QUERY,
    Capabilities,
    Demand,
    Idle,
    NodeAction,
    Scanner,
    clear,
    enable,
    from_sequence,
    is_device_attributes,
    mode_report,
    to_sequences,
)

RESYNCS_BEFORE_FULL = 3
"""How many times the terminal can lose its place among incremental updates before the rest of the
session is full ones (§8.4)."""


class Client:
    """A program's side of a session.

    Every method can be called from any thread. Callbacks run on the thread that called `feed`.

    Args:
        name: The program's display name.
        write: Writes to the terminal. Each call is one or more whole sequences, and has to stay whole
            among the program's own output. Other output can go between calls.
        on_demand: Called when the terminal starts wanting trees, or needs a whole one again. Draw a
            frame and publish its tree.
        on_action: Called when a consumer acts on an element. Without it, the terminal isn't told that
            actions are welcome.
        text_actions: OSC sequences in the program's input reach `feed`, and its own input parser
            doesn't take them for typing. If not, text actions aren't asked for (§9.3).
    """

    def __init__(
        self,
        name: str,
        write: Callable[[str], object],
        *,
        on_demand: Callable[[], object] | None = None,
        on_action: Callable[[Action], object] | None = None,
        text_actions: bool = False,
    ) -> None:
        self._name = name
        self._write = write
        self._on_demand = on_demand
        self._on_action = on_action
        self._text_actions = text_actions
        self._changed = threading.Condition(threading.RLock())
        """Guards everything below, and says when `_fences` goes down."""
        self._compiler = Compiler()
        self._scanner = Scanner()
        self._asked = False
        self._supported: bool | None = None
        self._assumed = False
        """The terminal only seemed to say no, by answering a fence first."""
        self._fences = 0
        """Answers to fences that are still to come."""
        self._suspended = False
        self._closed = False
        self._forget()
        self._seq = 0
        self._group = 0
        """The last message's (§3.3)."""

    def _forget(self) -> None:
        self._limits = Capabilities()
        self._wanted = False
        self._sent: Compiled | None = None
        """The tree the terminal has, or None if it needs a full one."""
        self._shown = False
        """The terminal may have a tree, even if it needs a full one."""
        self._since_full = 0
        """Incremental updates since the last full one."""
        self._resyncs = 0

    @property
    def supported(self) -> bool | None:
        """Whether the terminal supports the protocol, or None if it hasn't answered yet."""
        return self._supported

    @property
    def wanted(self) -> bool:
        """Whether anything is reading trees. It's cheap, so check it before building one."""
        return self._wanted

    def start(self) -> None:
        """Asks the terminal whether it supports the protocol. The answer comes in through `feed`, and
        starts the session."""
        with self._changed:
            if not self._asked and not self._closed:
                self._asked = True
                self._fence(QUERY)

    def feed(self, data: str) -> bool:
        """Takes the program's input, which can be split anywhere, and looks for the terminal's messages
        in it. It returns whether the input was nothing but whole messages of the protocol's, so that a
        program that passes one sequence at a time can drop those. Others are safe to skip."""
        callbacks: list[Callable[[], object]] = []
        with self._changed:
            sequences, own = self._scanner.scan(data)
            for sequence in sequences:
                callback = self._receive(sequence)
                if callback:
                    callbacks.append(callback)
        # Without the lock, so that a callback can wait for another thread that uses the client.
        for callback in callbacks:
            callback()
        return own

    def _receive(self, sequence: str) -> Callable[[], object] | None:
        """Handles a sequence, and returns what to call once the lock is free."""
        if is_device_attributes(sequence):
            if self._fences:
                self._fences -= 1
                self._changed.notify_all()
            if self._asked and self._supported is None:
                self._assumed = True
                self._supported = False
            return None
        report = mode_report(sequence)
        if report is not None:
            if self._supported is False and self._assumed and report in (1, 2):
                # The answer that seemed to mean no was to someone else's question, so the one to this
                # client's is to come.
                self._supported = None
                self._fences += 1
            self._assumed = False
            if self._asked and self._supported is None:
                self._supported = report in (1, 2)
                if self._supported and not self._suspended and not self._closed:
                    self._enable()
            return None
        if not self._supported or self._closed or self._suspended:
            return None
        event = from_sequence(sequence)
        if isinstance(event, Capabilities):
            self._limits = event
        elif isinstance(event, Demand):
            # Only a terminal that rejected an incremental update counts against them, not a consumer
            # attaching (§8.4).
            if event.resync and self._wanted and self._since_full:
                self._resyncs += 1
            # The terminal can ask again about the same one, which counts once.
            self._since_full = 0
            self._sent = None
            self._wanted = True
            return self._on_demand
        elif isinstance(event, Idle):
            self._wanted = False
            self._sent = None
        elif isinstance(event, NodeAction):
            return self._act(event)
        return None

    def _act(self, event: NodeAction) -> Callable[[], object] | None:
        # Terminals aren't meant to send actions the element didn't list, so one that does isn't
        # listened to.
        placed = self._sent.placed.get(event.node) if self._sent else None
        on_action = self._on_action
        if not placed or not on_action:
            return None
        details = dict(event.details)
        if event.name == "custom":
            if details["custom_id"] not in placed.custom:
                return None
        elif event.name not in placed.actions:
            return None
        if "value" in details:
            details["value"] = typed(details["value"], placed.lines)
        action = Action(placed.key, event.name, **details)
        return lambda: on_action(action)

    def publish(self, tree: Tree) -> TreeError | None:
        """Sends what has changed since the last tree. It does nothing if nothing has, or if no one
        wants trees.

        If the tree can't be sent, it returns the reason, and the terminal still has the last one that
        could. It doesn't raise it, because that would stop the program only for the people whose
        assistive technology reads the tree."""
        with self._changed:
            if not self._wanted:
                return None
            try:
                self._publish(tree)
            except TreeError as error:
                return error
            return None

    def _publish(self, tree: Tree) -> None:
        after = self._compiler.compile(tree, self._limits.nodes)
        before = self._sent
        update, full = "", True
        if before:
            changed = changes(before, after, self._seq + 1)
            if changed is None:
                return
            update, full = changed
        if full or self._resyncs >= RESYNCS_BEFORE_FULL:
            update, full = full_update(after, self._name, self._seq + 1), True
        if len(update.encode()) > self._limits.message:
            raise TreeError("too-large")
        self._send("t=update:f=1" if full else "t=update", update)
        self._seq += 1
        self._sent = after
        self._shown = True
        self._since_full = 0 if full else self._since_full + 1

    def clear(self) -> None:
        """Says that there's no tree right now, such as on a screen the program can't describe yet
        (§4). Consumers go back to the terminal's text, and the session goes on, so publish a tree
        again when there is one. It does nothing if the terminal has no tree, or if no one wants
        trees."""
        with self._changed:
            if self._wanted and self._shown:
                self._write(clear(self._limits.key))
                self._sent = None
                self._shown = False
                self._since_full = 0

    def announce(self, text: str, priority: Priority = "polite") -> None:
        """Asks for something to be said that isn't on screen as an element, such as "Copied to
        clipboard" (§4). Where it is on screen, use a `status` element. It does nothing if no one wants
        trees."""
        with self._changed:
            if self._wanted:
                self._send("t=announce", encode_announcement(text, priority))

    def _send(self, params: str, payload: str) -> None:
        self._group = (self._group + 1) % 0x80000000
        for sequence in to_sequences(params, payload, self._group, self._limits):
            self._write(sequence)

    def suspend(self, timeout: float = 1.0) -> bool:
        """Ends the session before the program hands the terminal to another, such as an editor, or
        stops itself (§6.4).

        It waits until the terminal has sent its last messages for the session, for up to `timeout`
        seconds, and returns whether it has (§6.6). Another thread has to keep passing input to `feed`
        until then. A program that reads its input on this thread can pass a `timeout` of 0, and then
        read input until `drained` is true."""
        with self._changed:
            if not self._suspended and not self._closed:
                self._end()
            self._suspended = True
            return self._drain(timeout)

    def resume(self) -> None:
        """Starts a session again after `suspend`."""
        with self._changed:
            if self._suspended and not self._closed:
                self._suspended = False
                if self._supported:
                    self._enable()

    def close(self, timeout: float = 1.0) -> bool:
        """Ends the session for good. It waits like `suspend` does."""
        with self._changed:
            if not self._suspended and not self._closed:
                self._end()
            self._closed = True
            return self._drain(timeout)

    @property
    def drained(self) -> bool:
        """Whether the terminal has answered everything it was asked. After `suspend` or `close`, that
        means that nothing it sent can reach whatever reads the terminal next."""
        return not self._fences

    def _enable(self) -> None:
        actions = self._on_action is not None
        self._write(enable(actions, actions and self._text_actions))

    def _end(self) -> None:
        """Resets the mode, and forgets the session, because the terminal does too."""
        self._forget()
        if self._supported:
            self._fence(DISABLE)

    def _fence(self, message: str) -> None:
        """Sends a message and then something that every terminal answers."""
        self._fences += 1
        self._write(message + FENCE)

    def _drain(self, timeout: float) -> bool:
        return self._changed.wait_for(lambda: self.drained, timeout)
