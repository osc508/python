# Changelog

The protocol is a draft, so expect breaking changes in 0.x releases.

## [0.2.0](https://github.com/osc508/python/releases/tag/v0.2.0) - 2026-12-26

- **Breaking for type checkers:** `Bounds` is a named tuple with `col`, `row`, `cols` and `rows`. Change `(2, 0, 10, 1)` to `Bounds(2, 0, 10, 1)`. Plain tuples still work when your program runs.
- `format` no longer marks an element with an empty key as focused when the focus is empty too.

It follows [draft 0.3.19 of the spec](https://osc508.github.io/spec/).

## [0.1.0](https://github.com/osc508/python/releases/tag/v0.1.0) - 2026-12-23

The first release of OSC 508 for Python. It needs Python 3.9 or later, has no dependencies, and works with any TUI framework.

It follows [draft 0.3.18 of the spec](https://osc508.github.io/spec/).
