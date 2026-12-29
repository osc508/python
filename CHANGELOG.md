# Changelog

The protocol is a draft, so expect breaking changes in 0.x releases.

## [0.3.0](https://github.com/osc508/python/releases/tag/v0.3.0) - 2026-12-29

- **Breaking:** `protected` on an element is now `secret`, and so is the field that's sent and the word `format` writes. A terminal that only knows `protected` presents the field as an ordinary one, but its value still isn't sent.
- **Breaking:** the active descendant is sent as `active_descendant` instead of `active`, and the selection as `selection` instead of `sel`. Your code doesn't change, but a terminal that only knows the old names ignores the new ones.

It follows [draft 0.3.22 of the spec](https://osc508.github.io/specification/0.3.22/).

## [0.2.0](https://github.com/osc508/python/releases/tag/v0.2.0) - 2026-12-26

- **Breaking for type checkers:** `Bounds` is a named tuple with `col`, `row`, `cols` and `rows`. Change `(2, 0, 10, 1)` to `Bounds(2, 0, 10, 1)`. Plain tuples still work when your program runs.
- `format` no longer marks an element with an empty key as focused when the focus is empty too.

It follows [draft 0.3.19 of the spec](https://osc508.github.io/spec/).

## [0.1.0](https://github.com/osc508/python/releases/tag/v0.1.0) - 2026-12-23

The first release of OSC 508 for Python. It needs Python 3.9 or later, has no dependencies, and works with any TUI framework.

It follows [draft 0.3.18 of the spec](https://osc508.github.io/spec/).
