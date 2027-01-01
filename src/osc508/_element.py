from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, NamedTuple, Optional, Sequence, Union

Role = Literal[
    "generic", "group", "region", "heading", "paragraph", "text", "separator", "toolbar",
    "document", "log", "status", "alert", "timer", "figure", "image", "note", "code", "terminal",
    "button", "link", "checkbox", "radio", "radiogroup", "switch", "textbox", "searchbox",
    "combobox", "slider", "spinbutton", "progressbar", "meter", "scrollbar",
    "list", "listitem", "listbox", "option", "menu", "menubar", "menuitem", "menuitemcheckbox",
    "menuitemradio", "tablist", "tab", "tabpanel", "tree", "treeitem", "table", "grid", "row",
    "rowgroup", "cell", "gridcell", "columnheader", "rowheader",
    "dialog", "alertdialog", "tooltip",
]  # fmt: skip
"""What an element is. Roles are ARIA's (§7.6)."""

ActionName = Literal[
    "click", "focus", "expand", "collapse", "increment", "decrement", "scroll_into_view",
    "scroll_up", "scroll_down", "show_context_menu", "dismiss", "custom",
    "set_value", "set_selection",
]  # fmt: skip
"""Something that can be done to an element (§9.1)."""

Popup = Literal["menu", "listbox", "tree", "grid", "dialog"]
"""What an element opens (§7.3)."""

Orientation = Literal["horizontal", "vertical"]
"""Which way an element runs (§7.3)."""

Live = Literal["off", "polite", "assertive"]
"""How changes to an element are announced (§7.4)."""

Priority = Literal["polite", "assertive"]
"""How soon an announcement is spoken: once the screen reader has finished speaking, or right away."""

Presentation = Literal["replace", "supplement"]
"""Whether a tree stands in for the terminal's text or adds to it (§11.3)."""


class CustomAction(NamedTuple):
    """An action of the program's own (§9.2)."""

    id: int
    """From 1 to 65535."""
    label: str


class Selection(NamedTuple):
    """A caret, when both ends are equal, or a selection, as indexes into an element's `value`."""

    anchor: int
    focus: int

    @classmethod
    def caret(cls, index: int) -> Selection:
        """A caret, with nothing selected."""
        return cls(index, index)


class Bounds(NamedTuple):
    """A rectangle of cells, relative to the program's region: the whole screen for a fullscreen
    program. Terminals use it to show what a screen reader is reading, so give it to the focused
    element and to those that take actions."""

    col: int
    row: int
    cols: int
    rows: int

    def clip(self, to: Bounds) -> Optional[Bounds]:
        """The part that's inside `to`, such as the screen or the pane that the element is in.
        None if no cell of it is."""
        col, row = max(self.col, to.col), max(self.row, to.row)
        cols = min(self.col + self.cols, to.col + to.cols) - col
        rows = min(self.row + self.rows, to.row + to.rows) - row
        return Bounds(col, row, cols, rows) if cols > 0 and rows > 0 else None

    def union(self, other: Bounds) -> Bounds:
        """The smallest rectangle around both, such as for a label and the field next to it. One
        without cells doesn't count."""
        if other.cols <= 0 or other.rows <= 0:
            return self
        if self.cols <= 0 or self.rows <= 0:
            return other
        col, row = min(self.col, other.col), min(self.row, other.row)
        cols = max(self.col + self.cols, other.col + other.cols) - col
        rows = max(self.row + self.rows, other.row + other.rows) - row
        return Bounds(col, row, cols, rows)


@dataclass
class Element:
    """One control and what's inside it (§7.3). Fields left out aren't sent."""

    role: Role
    key: Optional[str] = None
    """Names the element, and has to be the same from one tree to the next for the terminal to see
    it as the same element. Use something that belongs to the thing shown, such as a file's path,
    rather than its row. Keys are unique in the whole tree. An element with no key is named after
    its parent and its place in it, and so is one whose key is already taken.

    Items in a list need a key. Without one, an item that scrolls into another's place looks like
    the same item with a new label (§7.2)."""
    label: Optional[str] = None
    value: Optional[str] = None
    description: Optional[str] = None
    placeholder: Optional[str] = None
    lang: Optional[str] = None

    actions: Sequence[ActionName] = ()
    """Actions the element accepts. The terminal offers no others."""
    custom_actions: Sequence[CustomAction] = ()

    selected: Optional[bool] = None
    """`False` says the element can be selected but isn't, which is different from leaving it out."""
    checked: Union[bool, Literal["mixed"], None] = None
    """`"mixed"` is only for a `checkbox` or `menuitemcheckbox` that stands for several others, when
    only some of them are checked (§7.3). Terminals take it for false on a `radio`, `menuitemradio`
    or `switch`."""
    expanded: Optional[bool] = None
    pressed: Optional[bool] = None
    has_popup: Optional[Popup] = None
    """What it opens, such as a menu for a button that opens one. `expanded` says whether that's
    open now."""
    orientation: Optional[Orientation] = None
    """Which way it runs, if that isn't the usual way for its role. It tells people which arrow keys
    to press. A `slider`, `tablist`, `toolbar`, `menubar` and `separator` are usually horizontal. A
    `scrollbar`, `listbox`, `menu` and `tree` are usually vertical, and a `radiogroup` has no usual
    way. Other roles can't have it (§7.3)."""

    busy: bool = False
    disabled: bool = False
    """Only for a `button`, `link`, `checkbox`, `switch`, `radio`, `radiogroup`, `textbox`,
    `searchbox`, `combobox`, `listbox`, `option`, `slider`, `spinbutton`, `scrollbar`, `menu`,
    `menubar`, `menuitem`, `menuitemcheckbox`, `menuitemradio`, `tablist`, `tab`, `tree`,
    `treeitem`, `grid`, `row`, `gridcell`, `columnheader`, `rowheader`, `group`, `toolbar`, or a
    `separator` that can have the focus (§7.3)."""
    required: bool = False
    """Only for a `checkbox`, `switch`, `radiogroup`, `textbox`, `searchbox`, `combobox`, `listbox`,
    `tree`, `spinbutton`, `gridcell`, `columnheader` or `rowheader` (§7.3). A choice between radio
    buttons is required as a whole, so set it on the `radiogroup` and not on each `radio`."""
    invalid: bool = False
    secret: bool = False
    """A secret. Its value is never sent (§12.3)."""
    multiline: bool = False
    multiselectable: bool = False
    readonly: bool = False

    num: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    step: Optional[float] = None

    pos: Optional[int] = None
    """From 1."""
    size: Optional[int] = None
    """May be more than the elements present, for long lists that only include what's on screen."""
    level: Optional[int] = None
    rows: Optional[int] = None
    cols: Optional[int] = None
    row: Optional[int] = None
    """From 0, like `col`."""
    col: Optional[int] = None

    live: Optional[Live] = None
    selection: Optional[Selection] = None
    bounds: Optional[Bounds] = None

    labelled_by: Sequence[str] = ()
    """Keys of other elements in the tree, like the next three."""
    described_by: Sequence[str] = ()
    controls: Sequence[str] = ()
    active_descendant: Optional[str] = None

    children: Sequence[Element] = ()

    def connect_list(
        self, list: Optional[Element], current: Optional[str], *, at_item: bool
    ) -> Optional[str]:
        """Connects this text field to the list that it filters (§7.10), and gives the key to use as
        the tree's `focus`.

        It sets the field's `controls` and `active_descendant`, and `expanded` if it's a combobox. An
        item that isn't in the list doesn't count. The field and the list need keys.

        Args:
            list: The list, or None while it isn't showing.
            current: The key of the item that Enter would choose.
            at_item: Whether the user went to that item, such as with the arrow keys. It has to be
                False again as soon as a key edits the text or moves the caret, because screen readers
                only echo typing while the field has the focus.
        """
        if self.role == "combobox":
            self.expanded = list is not None
        self.controls = () if list is None or list.key is None else (list.key,)
        if list is None or current is None or not list._shows(current):
            current = None
        self.active_descendant = None if at_item else current
        return current if at_item and current is not None else self.key

    def _shows(self, key: str) -> bool:
        """Whether something inside has the key."""
        return any(child.key == key or child._shows(key) for child in self.children)


class Region(NamedTuple):
    """The part of the screen an inline program draws in (§7.5)."""

    rows: int
    cursor: Optional[int] = None
    """The region's row the cursor is on after a frame, from 0. The last one if it's left out."""


@dataclass
class Tree:
    """A program's whole interface, as it is on screen now."""

    root: Element
    focus: Optional[str] = None
    """The key of the element the user's attention is on. Left out, or missing from the tree, means
    the root."""
    presentation: Presentation = "replace"
    region: Optional[Region] = None
    """Left out for fullscreen programs."""


@dataclass(frozen=True)
class Action:
    """Something a consumer asked the program to do."""

    key: str
    """The key of the element to act on."""
    name: ActionName
    custom_id: Optional[int] = None
    """For `custom`, the id of one of the element's `custom_actions`."""
    value: Optional[str] = None
    """For `set_value`, unless `num` is there. It has no control characters, except for line breaks
    and tabs if the element is multiline."""
    num: Optional[float] = None
    selection: Optional[Selection] = None
    """For `set_selection`."""
