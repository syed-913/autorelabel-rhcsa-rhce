"""The text interface's own terminal: a node's shell or console beside the task (the work view).

The program runs on a PTY owned by this process, through the Exam Desk's Terminal: the same
command lines, the same output flow control, and the same rule that a locked exam takes no input.
pyte keeps the screen and TermView draws it. Every key a shell, vim or less needs goes to the
program; autorelabel keeps only RESERVED (and Shift+PageUp/PageDown for the scrollback).
"""

from __future__ import annotations

import asyncio
import secrets
import threading
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

import pyte
from pyte.screens import Char, Margins, StaticDefaultDict
from rich.segment import Segment
from rich.style import Style
from textual import _xterm_parser, events
from textual.geometry import Region
from textual.keys import _character_to_key
from textual.strip import Strip
from textual.widget import Widget

from ..desk.terminals import Terminal

SCROLLBACK_LINES = 5000
ALT_SCREENS = (47, 1047, 1049)          # private modes of the alternate screen (vim, less, nmtui)
DECCKM = 1 << 5                         # pyte keeps private modes shifted left by 5
BRACKETED_PASTE = 2004 << 5
CONSOLE_SIZE_DELAY = 0.4                # as the Exam Desk: tell a console its size once resizing stops
# Keys that stay with the work view while the terminal has the focus; everything else goes to it.
RESERVED = frozenset({"ctrl+right_square_bracket", "alt+left", "alt+right", "alt+up", "alt+down"})
ENDED_HINT = "Press Enter to start it again, or Ctrl+] for the task list."

_CURSOR = {"up": "A", "down": "B", "right": "C", "left": "D", "home": "H", "end": "F"}
_TILDE = {"insert": 2, "delete": 3, "pageup": 5, "pagedown": 6, "f5": 15, "f6": 17, "f7": 18, "f8": 19,
          "f9": 20, "f10": 21, "f11": 23, "f12": 24}
_SS3 = {"f1": "P", "f2": "Q", "f3": "R", "f4": "S"}
_MODIFIERS = {"shift": 1, "alt": 2, "ctrl": 4}
_PLAIN = {"enter": "\r", "tab": "\t", "backspace": "\x7f", "escape": "\x1b", "space": " "}


def encode_key(key: str, character: str | None, app_cursor: bool = False) -> bytes | None:
    """What an xterm sends for a key Textual reports, or None when it sends nothing."""
    *mods, name = key.split("+")
    bits = sum(_MODIFIERS.get(m, 0) for m in mods)
    if name in _CURSOR:
        if bits:
            return f"\x1b[1;{bits + 1}{_CURSOR[name]}".encode()
        return (("\x1bO" if app_cursor else "\x1b[") + _CURSOR[name]).encode()
    if name in _TILDE:
        return f"\x1b[{_TILDE[name]}{f';{bits + 1}' if bits else ''}~".encode()
    if name in _SS3:
        return (f"\x1b[1;{bits + 1}{_SS3[name]}" if bits else f"\x1bO{_SS3[name]}").encode()
    if name == "tab" and "shift" in mods:
        return b"\x1b[Z"
    if not character and mods == ["ctrl"] and len(name) == 1 and name.isalpha():
        character = chr(ord(name.lower()) & 0x1F)            # Ctrl+C: 0x03
    character = character or _PLAIN.get(name)
    if character:
        return (("\x1b" if "alt" in mods else "") + character).encode()
    return None


def _keep_alt_with_punctuation() -> None:
    """Textual drops Alt from Alt+punctuation: Alt+. (bash: the last argument again) arrives as a
    plain ".". Name it "alt+full_stop", the way Alt+letter keys are named, so the terminal can send
    ESC . like any xterm. Patched at import, before the app's input parser starts."""
    cls = _xterm_parser.XTermParser
    if getattr(cls, "_autorelabel_alt", False):
        return
    original = cls._sequence_to_key_events

    def keyed(self: Any, sequence: str, alt: bool = False) -> Any:
        if alt and len(sequence) == 1 and sequence.isprintable() and not sequence.isalnum():
            yield events.Key(f"alt+{_character_to_key(sequence)}", sequence)
            return
        yield from original(self, sequence, alt)

    cls._sequence_to_key_events = keyed
    cls._autorelabel_alt = True


_keep_alt_with_punctuation()


# --------------------------------------------------------------------------- the screen
class VtScreen(pyte.Screen):
    """pyte's screen, plus what a terminal for a shell and vim needs: answers to the program's
    questions (where is the cursor), the lines that scroll off the top, and the alternate screen
    that full-screen programs draw on and leave again."""

    def __init__(self, columns: int, lines: int, reply: Callable[[bytes], Any]):
        self.reply = reply
        self.history: deque[dict[int, Char]] = deque(maxlen=SCROLLBACK_LINES)
        self.main: Any = None                     # the normal screen's lines while the alternate one shows
        super().__init__(columns, lines)

    def write_process_input(self, data: str) -> None:
        self.reply(data.encode())

    def index(self) -> None:
        top, bottom = self.margins or Margins(0, self.lines - 1)
        if self.main is None and top == 0 and self.cursor.y == bottom:
            self.history.append(self.buffer[top])
        super().index()

    def erase_in_display(self, how: int = 0, *args: Any, **kwargs: Any) -> None:
        super().erase_in_display(how, *args, **kwargs)
        if how == 3:                               # `clear` also clears the scrollback
            self.history.clear()

    def set_mode(self, *modes: int, **kwargs: Any) -> None:
        if kwargs.get("private") and self.main is None and any(m in ALT_SCREENS for m in modes):
            if 1049 in modes:
                self.save_cursor()
            self.main, self.buffer = self.buffer, self._blank()
            self.dirty.update(range(self.lines))
        super().set_mode(*modes, **kwargs)

    def reset_mode(self, *modes: int, **kwargs: Any) -> None:
        if kwargs.get("private") and self.main is not None and any(m in ALT_SCREENS for m in modes):
            self.buffer, self.main = self.main, None
            if 1049 in modes:
                self.restore_cursor()
            self.dirty.update(range(self.lines))
        super().reset_mode(*modes, **kwargs)

    def _blank(self) -> defaultdict:
        return defaultdict(lambda: StaticDefaultDict(self.default_char))

    @property
    def alternate(self) -> bool:
        return self.main is not None


def _ignoring_private(name: str) -> Callable[..., Any]:
    """pyte passes `private=True` for any CSI that starts with "?", but most of its handlers don't
    take it: vim's `CSI ? 4 m` (xterm's modifyOtherKeys query) stopped the screen. Those queries
    aren't for this terminal, so they are ignored, as xterm ignores the ones it doesn't know."""
    base = getattr(pyte.Screen, name)

    def handler(self: VtScreen, *args: Any, private: bool = False, **kwargs: Any) -> Any:
        return None if private else base(self, *args, **kwargs)

    handler.__name__ = name
    return handler


for _name in ("select_graphic_rendition", "report_device_status", "cursor_up", "cursor_down", "cursor_back",
              "cursor_forward", "cursor_down1", "cursor_up1", "cursor_to_column", "cursor_position",
              "cursor_to_line", "insert_lines", "delete_lines", "insert_characters", "delete_characters",
              "erase_characters", "clear_tab_stop", "set_margins"):
    setattr(VtScreen, _name, _ignoring_private(_name))


# --------------------------------------------------------------------------- one program
class TermSession:
    """One program in a terminal (SSH to a node, or its console) and its screen. It outlives the
    work view: leave with Ctrl+], come back later, and it is where you left it."""

    def __init__(self, kind: str, node: str, argv: list[str], hint: str, *,
                 read_only: Callable[[], bool] = lambda: False,
                 on_size: Callable[[int, int], Any] | None = None):
        self.kind, self.node, self.argv, self.hint = kind, node, argv, hint
        self.read_only = read_only
        self.on_size = on_size          # a console can't pass on its size: tell the node (Engine.size_console)
        self.screen = VtScreen(100, 30, self._reply)
        self.stream = pyte.ByteStream(self.screen)
        self.view: TermView | None = None
        self.offset = 0                 # scrollback lines shown above the screen
        self.term: Terminal | None = None
        self.client: Any = None
        self._sizing: asyncio.TimerHandle | None = None

    @property
    def title(self) -> str:
        return f"{'console' if self.kind == 'console' else 'SSH'} {self.node}"

    @property
    def exited(self) -> bool:
        return self.term is None or self.term.exited

    def start(self) -> None:
        loop = asyncio.get_running_loop()
        term = Terminal(f"tui-{self.node}-{self.kind}-{secrets.token_hex(3)}", self.node, self.kind, self.argv,
                        title=self.title, cols=self.screen.columns, rows=self.screen.lines,
                        read_only=self.read_only, ended_hint=ENDED_HINT)
        term._keep(f"\x1b[2m{self.hint}\x1b[0m\r\n".encode())
        term.start(loop)
        self.term, self.client = term, None
        self.client = term.attach(self._output)
        if self.on_size:
            self._console_resized()

    def close(self) -> None:
        if self._sizing:
            self._sizing.cancel()
        if self.term:
            self.term.close()

    def _output(self, data: bytes) -> None:
        try:
            self.stream.feed(data)
        except Exception:               # a sequence pyte can't take: keep the screen, restart the parser
            self.stream = pyte.ByteStream(self.screen)
        if self.client is not None and self.term is not None:
            self.term.ack(self.client, len(data))
        self.offset = min(self.offset, len(self.screen.history))
        if self.view is not None:
            self.view.changed()

    def _reply(self, data: bytes) -> None:
        if self.term is not None:
            self.term.write(data)

    def send(self, data: bytes) -> str:
        """Typed or pasted input: "ok", "read-only" or "ended" (see Terminal.write)."""
        self.offset = 0
        return self.term.write(data) if self.term else "ended"

    def resize(self, cols: int, rows: int) -> None:
        cols, rows = max(2, cols), max(2, rows)
        if (cols, rows) == (self.screen.columns, self.screen.lines):
            return
        self.screen.resize(rows, cols)
        self.screen.dirty.update(range(rows))
        if self.term is not None:
            self.term.resize(cols, rows)
        if self.on_size:
            self._console_resized()

    def _console_resized(self) -> None:
        if self._sizing:
            self._sizing.cancel()
        self._sizing = asyncio.get_running_loop().call_later(CONSOLE_SIZE_DELAY, self._size_console)

    def _size_console(self) -> None:
        self._sizing = None
        if self.on_size and not self.exited and not self.read_only():
            cols, rows = self.screen.columns, self.screen.lines
            threading.Thread(target=self.on_size, args=(cols, rows), daemon=True).start()

    def scroll(self, lines: int) -> None:
        """Positive: back into the scrollback. The alternate screen has none."""
        top = 0 if self.screen.alternate else len(self.screen.history)
        self.offset = max(0, min(top, self.offset + lines))


SESSIONS: dict[str, TermSession] = {}


def close_all(prefix: str = "", *, keep: bool = False) -> None:
    """End the programs of the terminals whose key starts with `prefix` (all of them by default),
    or with `keep`, of all the others."""
    for key in [k for k in SESSIONS if k.startswith(prefix) != keep]:
        SESSIONS.pop(key).close()


# --------------------------------------------------------------------------- the widget
def _color(name: str) -> str | None:
    if name == "default":
        return None
    bright = name.startswith("bright")
    base = name.removeprefix("bright")
    base = "yellow" if base == "brown" else base
    if len(base) == 6 and all(c in "0123456789abcdefABCDEF" for c in base):
        return f"#{base}"
    return f"bright_{base}" if bright else base


_BLANK = Char(" ")


class TermView(Widget, can_focus=True):
    """Draws a TermSession's screen and sends it the keys and pastes."""

    DEFAULT_CSS = """
    TermView { width: 1fr; height: 1fr; background: $background; color: $foreground; }
    """

    def __init__(self, session: TermSession, **kwargs: Any):
        super().__init__(**kwargs)
        self.session = session
        self._styles: dict[tuple, Style] = {}
        self._cursor_y = 0
        self._told_read_only = False

    def on_mount(self) -> None:
        self.session.view = self

    def on_unmount(self) -> None:
        if self.session.view is self:
            self.session.view = None

    def on_resize(self, event: events.Resize) -> None:
        self.session.resize(event.size.width, event.size.height)
        self.refresh()

    def on_focus(self) -> None:
        self.refresh()

    def on_blur(self) -> None:
        self.refresh()

    def changed(self) -> None:
        """New output: redraw the lines that changed, and the old and new cursor lines."""
        screen = self.session.screen
        if self.session.offset:
            self.refresh()
        else:
            width = self.size.width
            rows = screen.dirty | {self._cursor_y, screen.cursor.y}
            self.refresh(*(Region(0, y, width, 1) for y in rows if 0 <= y < self.size.height))
        screen.dirty.clear()
        self._cursor_y = screen.cursor.y

    # --- drawing -------------------------------------------------------------------------
    def _style(self, ch: Char, cursor: bool) -> Style:
        key = (ch.fg, ch.bg, ch.bold, ch.italics, ch.underscore, ch.strikethrough, ch.reverse, cursor)
        style = self._styles.get(key)
        if style is None:
            style = Style(color=_color(ch.fg), bgcolor=_color(ch.bg), bold=ch.bold or None,
                          italic=ch.italics or None, underline=(ch.underscore or cursor == "under") or None,
                          strike=ch.strikethrough or None, reverse=(ch.reverse != (cursor is True)) or None)
            self._styles[key] = style
        return style

    def render_line(self, y: int) -> Strip:
        s = self.session
        screen = s.screen
        width = self.size.width
        base = self.rich_style
        offset = 0 if screen.alternate else s.offset
        if y < offset:
            history = screen.history
            line: dict[int, Char] = history[len(history) - offset + y]
            row = -1
        else:
            row = y - offset
            line = screen.buffer.get(row) or {}
        cursor_x = -1
        cursor: bool | str = False
        if row == screen.cursor.y and not screen.cursor.hidden:
            cursor_x, cursor = screen.cursor.x, (True if self.has_focus else "under")
        segments: list[Segment] = []
        text: list[str] = []
        current: Style | None = None
        cells = min(screen.columns, width)            # a wide character's second cell is skipped below
        for x in range(cells):
            ch = line.get(x) or _BLANK
            if ch.data == "":                       # the second half of a wide character
                continue
            style = self._style(ch, cursor if x == cursor_x else False)
            if style is not current and text:
                segments.append(Segment("".join(text), base + current if current else base))
                text = []
            current = style
            text.append(ch.data)
        if text:
            segments.append(Segment("".join(text), base + current if current else base))
        if cells < width:
            segments.append(Segment(" " * (width - cells), base))
        return Strip(segments, width).crop(0, width)

    # --- input ---------------------------------------------------------------------------
    async def on_key(self, event: events.Key) -> None:
        if event.key in RESERVED:
            return                                    # the work view's own keys
        event.stop()
        event.prevent_default()
        s = self.session
        if event.key in ("shift+pageup", "shift+pagedown"):
            s.scroll(self.size.height // 2 * (1 if event.key == "shift+pageup" else -1))
            self.refresh()
            return
        if s.exited:
            if event.key == "enter":
                s.screen.dirty.update(range(s.screen.lines))
                s.start()
            return
        data = encode_key(event.key, event.character, DECCKM in s.screen.mode)
        if data:
            self._sent(s.send(data))

    def on_paste(self, event: events.Paste) -> None:
        event.stop()
        s = self.session
        text = event.text.replace("\r\n", "\r").replace("\n", "\r")
        if BRACKETED_PASTE in s.screen.mode:
            text = f"\x1b[200~{text}\x1b[201~"
        if text and not s.exited:
            self._sent(s.send(text.encode()))

    def _sent(self, result: str) -> None:
        if self.session.offset == 0 and result == "ok":
            self.refresh()
        if result == "read-only" and not self._told_read_only:
            self._told_read_only = True
            self.notify("The exam is locked: the terminal no longer takes input.", severity="warning")

    def on_mouse_scroll_up(self, event: events.MouseScrollUp) -> None:
        self._wheel(event, 3)

    def on_mouse_scroll_down(self, event: events.MouseScrollDown) -> None:
        self._wheel(event, -3)

    def _wheel(self, event: events.Event, lines: int) -> None:
        """The wheel scrolls back through the output; in a full-screen program (less, man, vim) it
        sends arrow keys, as most terminals do."""
        event.stop()
        s = self.session
        if s.screen.alternate:
            if not s.exited:
                key = encode_key("up" if lines > 0 else "down", None, DECCKM in s.screen.mode) or b""
                s.send(key * abs(lines))
            return
        s.scroll(lines)
        self.refresh()
