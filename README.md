# OSC 508 for Python

[OSC 508](https://osc508.github.io) is a draft escape sequence protocol that
lets a terminal program describe its interface using semantics similar to ARIA
alongside each frame it draws. OSC 508 support gives assistive technology such
as screen readers access to a semantic tree representation of the UI instead of
a grid of characters.

This library adds OSC 508 support to terminal programs written in Python. After
each frame, give it an accessibility tree that describes what's on screen. It
sends the terminal only what changed, sends the whole tree again when the
terminal asks, and passes user actions, such as clicks, back to the program. It
has no dependencies, and works with any TUI framework. It follows [draft 0.3.26
of the spec](https://osc508.github.io/specification/0.3.26/).

```sh
pip install osc508
```

The protocol is a draft, so expect breaking changes in 0.x releases.

The [API documentation](https://osc508.github.io/libraries/python/latest/) covers every type.

```python
from osc508 import Client, Element, Tree

client = Client(
    "myapp",
    terminal.write,  # has to keep each call whole
    on_demand=app.redraw,
    on_action=lambda action: app.post(lambda: app.act(action)),
)
client.start()

# For everything the program reads from the terminal:
client.feed(data)

# After each frame:
if client.wanted:
    error = client.publish(
        Tree(
            Element(
                "listbox",
                key="files",
                label="Files",
                children=[
                    Element(
                        "option",
                        key="file:main.py",
                        label="main.py, modified",
                        selected=True,
                        pos=1,
                        size=1,
                        actions=["click"],
                    ),
                ],
            ),
            focus="file:main.py",
        )
    )
    if error:
        log(error)

# Before handing the terminal to another program, and before exiting:
client.suspend()  # then client.resume()
client.close()
```

## Handling input

Pass everything your program reads from the terminal through `client.feed`
before you handle it yourself.

OSC 508 is two-way, so the terminal sends messages back to your program. They
arrive mixed in with key presses. The client needs to see them to know when to
send the accessibility tree, and when the user has clicked something.

`feed` returns `True` when the input was for the client, so your own input
handling can skip it:

```python
data = read_input()

if not client.feed(data):
    # Not an OSC 508 message, so handle it as usual.
    handle_key(data)
```

## Opening other programs and exiting

Some programs hand the terminal over to another one for a while, such as when
lazygit opens your editor to write a commit message. Tell the client before you
do that, and again when you're back:

```python
client.suspend()
subprocess.run([editor, path])
client.resume()
```

While the client is suspended, the terminal stops showing your program's
accessibility tree and stops sending it messages. Without this, a screen reader
could keep describing your program while the editor is open, and leftover OSC
508 messages could end up in the editor as if the user had typed them.

Before your program exits, call `client.close()`, which does the same cleanup.

`suspend` and `close` wait for the terminal's last messages. That's usually
instant, but can take up to a second. Another thread has to keep passing input
to `client.feed` until they've finished. If your program reads its input on the
same thread, pass `timeout=0`, and then keep reading input until
`client.drained` is `True`.
