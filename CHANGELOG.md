# Changelog

The protocol is a draft, so expect breaking changes in 0.x releases.

## [0.5.1](https://github.com/osc508/python/releases/tag/v0.5.1) - 2027-01-01

- `orientation` on an element says that it runs another way than is usual for its role, such as `"vertical"` on a slider that goes up and down. It tells people which arrow keys to press. `format` writes it as `orientation=vertical`. It needs a terminal that follows draft 0.3.28, and others ignore it.

## [0.5.0](https://github.com/osc508/python/releases/tag/v0.5.0) - 2026-12-31

- **Breaking:** `hidden` on an element is gone, and the spec no longer has it. Leave the element out of the tree instead, which does the same and sends less.
- `Element.connect_list` connects a text field to the list that it filters, and says where the focus belongs: on the field while the user types, and on an item once they've gone to it. Programs did this by hand before, and it's easy to get wrong.
- `has_popup` on an element says that it opens a menu, listbox, tree, grid or dialog, such as `"menu"` on a button that opens a menu. Without it, screen readers don't say that there's a menu. `format` writes it as `has_popup=menu`. It needs a terminal that follows the next draft of the spec, and others ignore it.
- `one_line` makes text one line for a label: it takes out colors and other escape sequences, box drawing, spinners and the spaces that line things up. `split_text` splits text that's too long for one label or announcement, at line ends or spaces, where it would be cut off otherwise. Neither happens by itself, because indentation means something in code.
- `Selection.caret` describes a caret, without giving its place twice.
- The documentation says which roles can be required and disabled, and that "mixed" is only for check boxes and menu items that work like them.

## [0.4.1](https://github.com/osc508/python/releases/tag/v0.4.1) - 2026-12-31

- `hidden` on an element keeps it, and everything inside it, from screen readers. Leaving the element out does the same and sends less, so use it only where that's hard.
- `Bounds.clip` cuts bounds to the screen or a pane, and gives `None` if nothing of them is left. `Bounds.union` is the smallest rectangle around two. Programs did this by hand before.

## [0.4.0](https://github.com/osc508/python/releases/tag/v0.4.0) - 2026-12-29

- **Update this together with your terminal.** The terminal now gives each session a key, and ignores sequences that don't repeat it. The library does that for you, and your code doesn't change. Programs built with earlier versions are read as plain text in terminals that follow this draft, and this version still works in terminals from before it.
- **Security:** Text printed in the terminal could give a screen reader a false description of the screen. It couldn't run commands. Update Ectoplasm, and update fzf, lazygit and OpenCode at the same time, or they'll be read as plain text.

It follows [draft 0.3.25 of the spec](https://osc508.github.io/specification/0.3.25/).

## [0.3.0](https://github.com/osc508/python/releases/tag/v0.3.0) - 2026-12-29

- **Breaking:** `protected` on an element is now `secret`, and so is the field that's sent and the word `format` writes. A terminal that only knows `protected` presents the field as an ordinary one, but its value still isn't sent.
- **Breaking:** the active descendant is sent as `active_descendant` instead of `active`, and the selection as `selection` instead of `sel`. Your code doesn't change, but a terminal that only knows the old names ignores the new ones.

It follows [draft 0.3.22 of the spec](https://osc508.github.io/specification/0.3.22/).

## [0.2.0](https://github.com/osc508/python/releases/tag/v0.2.0) - 2026-12-26

- **Breaking for type checkers:** `Bounds` is a named tuple with `col`, `row`, `cols` and `rows`. Change `(2, 0, 10, 1)` to `Bounds(2, 0, 10, 1)`. Plain tuples still work when your program runs.
- `format` no longer marks an element with an empty key as focused when the focus is empty too.

It follows [draft 0.3.19 of the spec](https://osc508.github.io/specification/0.3.19/).

## [0.1.0](https://github.com/osc508/python/releases/tag/v0.1.0) - 2026-12-23

The first release of OSC 508 for Python. It needs Python 3.9 or later, has no dependencies, and works with any TUI framework.

It follows [draft 0.3.18 of the spec](https://osc508.github.io/specification/0.3.18/).
