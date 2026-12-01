"""The text interface's own terminal (the work view): keys, screen, and a real shell in it."""

from __future__ import annotations

import asyncio
import time

import pytest
from textual._xterm_parser import XTermParser
from textual.app import App, ComposeResult

from autorelabel import paths
from autorelabel import session as S
from autorelabel.tui import term as T
from autorelabel.tui.term import TermSession, TermView, VtScreen, encode_key


@pytest.mark.parametrize(("key", "char", "app", "expected"), [
    ("a", "a", False, b"a"),
    ("enter", "\r", False, b"\r"),
    ("tab", "\t", False, b"\t"),
    ("shift+tab", None, False, b"\x1b[Z"),
    ("backspace", "\x7f", False, b"\x7f"),
    ("escape", "\x1b", False, b"\x1b"),
    ("ctrl+c", "\x03", False, b"\x03"),
    ("ctrl+c", None, False, b"\x03"),
    ("ctrl+@", "\x00", False, b"\x00"),
    ("up", None, False, b"\x1b[A"),
    ("up", None, True, b"\x1bOA"),            # vim and less switch the arrows to application mode
    ("ctrl+left", None, False, b"\x1b[1;5D"),
    ("shift+right", None, True, b"\x1b[1;2C"),
    ("home", None, False, b"\x1b[H"),
    ("delete", None, False, b"\x1b[3~"),
    ("pagedown", None, False, b"\x1b[6~"),
    ("f1", None, False, b"\x1bOP"),
    ("f5", None, False, b"\x1b[15~"),
    ("alt+d", "d", False, b"\x1bd"),
    ("alt+shift+b", "B", False, b"\x1bB"),
    ("alt+full_stop", ".", False, b"\x1b."),
    ("é", "é", False, "é".encode()),
    ("f24", None, False, None),
])
def test_keys_send_what_an_xterm_sends(key, char, app, expected):
    assert encode_key(key, char, app) == expected


def test_alt_with_punctuation_keeps_the_alt():
    """Textual dropped Alt from Alt+. (bash: the last argument again)."""
    parser = XTermParser()
    keys = [e for e in [*parser.feed("\x1b."), *parser.feed("")] if hasattr(e, "key")]
    assert [(k.key, k.character) for k in keys] == [("alt+full_stop", ".")]
    assert encode_key(keys[0].key, keys[0].character) == b"\x1b."


def _text(screen: VtScreen) -> list[str]:
    return [line.rstrip() for line in screen.display]


def test_the_screen_keeps_scrollback_and_the_alternate_screen():
    import pyte

    replies: list[bytes] = []
    screen = VtScreen(20, 5, replies.append)
    stream = pyte.ByteStream(screen)
    stream.feed(b"".join(f"line {i}\r\n".encode() for i in range(12)))
    assert len(screen.history) == 8 and _text(screen)[:4] == ["line 8", "line 9", "line 10", "line 11"]
    stream.feed(b"\x1b[?1049h\x1b[H\x1b[2JVIM\r\n~\r\n~\r\n~\r\n~\r\n~")      # vim draws, even scrolls
    assert _text(screen)[0] != "line 8" and screen.alternate
    assert len(screen.history) == 8                                          # its lines aren't kept
    stream.feed(b"\x1b[?1049l")
    assert _text(screen)[:4] == ["line 8", "line 9", "line 10", "line 11"] and not screen.alternate
    stream.feed(b"\x1b[6n")
    assert replies == [b"\x1b[5;1R"]                   # the console's size question gets an answer
    stream.feed(b"\x1b[3J")
    assert not screen.history                          # `clear`
    stream.feed(b"\x1b[?4m\x1b[?6n\x1b[?1A\x1b[?r\r\nstill drawing")     # private queries vim and others send
    assert "still drawing" in _text(screen)[-1] and replies == [b"\x1b[5;1R"]


class _Host(App[None]):
    def __init__(self, session: TermSession):
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        yield TermView(self.session)


async def _until(pilot, test, seconds: float = 8.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        await pilot.pause(0.05)
    return test()


def test_a_shell_runs_in_the_terminal_and_gets_every_key():
    session = TermSession("ssh", "node1", ["sh"], "SSH to node1 as root.")

    async def run() -> None:
        app = _Host(session)
        async with app.run_test(size=(80, 20)) as pilot:
            session.start()
            view = app.query_one(TermView)
            view.focus()
            await pilot.pause()
            assert await _until(pilot, lambda: "SSH to node1 as root." in "\n".join(_text(session.screen)))
            await pilot.press(*"echo", "space", *"hi$((6*7))", "enter")
            assert await _until(pilot, lambda: "hi42" in _text(session.screen)), _text(session.screen)
            await pilot.press("tab", "ctrl+c")                  # to the shell, not to Textual
            assert app.focused is view and not session.exited
            await pilot.press(*"sleep", "space", "3", "0", "enter")
            await pilot.pause(0.3)
            await pilot.press("ctrl+c")                          # interrupts the sleep: a new prompt at once

            def prompt_after_sleep() -> bool:
                lines = [x for x in _text(session.screen) if x]
                return lines[-1] == "$" and "sleep 30" in "".join(lines[-3:])

            assert await _until(pilot, prompt_after_sleep, 5), _text(session.screen)
            assert session.screen.columns == 80 and session.screen.lines == 20      # the PTY has the view's size
            await pilot.press(*"exit", "enter")
            assert await _until(pilot, lambda: session.exited)
            assert await _until(pilot, lambda: any("Press Enter to start it again" in x for x in _text(session.screen)))
            await pilot.press("enter")                          # starts it again
            assert await _until(pilot, lambda: not session.exited)
        session.close()

    asyncio.run(run())


def test_the_work_view_keeps_the_task_beside_the_terminal(tmp_path, monkeypatch):
    from textual.widgets import Markdown

    from autorelabel.tui.work import WorkScreen

    monkeypatch.setattr(paths, "SESSIONS", tmp_path / "sessions")
    sess = S.Session(id="w1", exam="rhcsa", mode="practice", seed=1, created=time.time(), state=S.IN_PROGRESS,
                     duration_s=0, started=time.time(), tasks=[])
    sess.dir.mkdir(parents=True)
    sess.save()
    tasks = [{"number": i, "title": f"Task {i}"} for i in (1, 2, 3)]
    session = TermSession("ssh", "node2", ["sh"], "SSH to node2 as root.")

    class Base(App[None]):
        def on_mount(self) -> None:
            session.start()
            self.push_screen(WorkScreen(sess, tasks, 1, lambda t: f"## {t['title']}", session, "node2 · SSH"))

    async def run() -> None:
        app = Base()
        async with app.run_test(size=(120, 30)) as pilot:
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, WorkScreen) and isinstance(app.focused, TermView)
            md = screen.query_one("#work-md", Markdown)
            assert "Task 2" in md.source
            await pilot.press("alt+right")
            assert "Task 3" in md.source
            await pilot.press("alt+right", "alt+left", "alt+left")
            assert "Task 2" in md.source
            assert 70 <= session.screen.columns < 120           # beside the task, not over it
            await pilot.press("ctrl+right_square_bracket")
            await pilot.pause()
            assert not isinstance(app.screen, WorkScreen) and not session.exited   # still running
        session.close()

    asyncio.run(run())


def test_close_all_ends_only_the_sessions_asked_for():
    class Fake:
        def __init__(self):
            self.closed = False

        def close(self):
            self.closed = True

    a, b = Fake(), Fake()
    T.SESSIONS.update({"s1:ssh:node1": a, "s2:ssh:node1": b})
    try:
        T.close_all("s2:", keep=True)
        assert a.closed and not b.closed and list(T.SESSIONS) == ["s2:ssh:node1"]
    finally:
        T.close_all()
    assert b.closed and not T.SESSIONS
