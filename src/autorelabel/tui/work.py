"""The work view: a node's terminal with the task beside it, so the task stays in sight while you
work. Ctrl+] goes back to the task list (to mark tasks, switch nodes, check your work); the
terminal keeps running and is where you left it when you come back."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Markdown, Static

from .. import session as S
from .term import TermSession, TermView

STOPPED = (S.LOCKED, S.GRADING, S.GRADED, S.GRADING_INTERRUPTED, S.ABANDONED)


class WorkScreen(Screen[None]):
    DEFAULT_CSS = """
    #work-head { height: 1; padding: 0 1; background: $panel; layout: horizontal; }
    #work-title { width: 1fr; text-style: bold; }
    #work-clock { width: 22; content-align: right middle; text-style: bold; }
    #work-clock.low { color: $warning; }
    #work-clock.critical { color: $error; text-style: bold reverse; }
    #work-body { height: 1fr; }
    #work-task { width: 38%; min-width: 30; padding: 0 1; border-right: solid $panel-lighten-2; }
    #work-term { width: 1fr; }
    #work-term-title { height: 1; padding: 0 1; background: $panel; color: $text-muted; }
    """
    BINDINGS = [
        Binding("ctrl+right_square_bracket", "back", "Task list", key_display="Ctrl+]"),
        Binding("alt+left", "task(-1)", "Previous task", key_display="Alt+←"),
        Binding("alt+right", "task(1)", "Next task", key_display="Alt+→"),
        Binding("alt+up", "scroll_task(-4)", "Scroll the task", key_display="Alt+↑↓"),
        Binding("alt+down", "scroll_task(4)", "Scroll the task", show=False),
    ]

    def __init__(self, sess: S.Session, tasks: list[dict[str, Any]], index: int,
                 task_markdown: Callable[[dict[str, Any]], str], session: TermSession, term_title: str):
        super().__init__()
        self.sess, self.tasks, self.index = sess, tasks, index
        self.task_markdown = task_markdown
        self.session = session
        self.term_title = term_title

    def compose(self) -> ComposeResult:
        with Horizontal(id="work-head"):
            yield Static(id="work-title")
            yield Static(id="work-clock")
        with Horizontal(id="work-body"):
            with VerticalScroll(id="work-task"):
                yield Markdown(id="work-md")
            with Vertical(id="work-term"):
                yield Static(self.term_title, id="work-term-title")
                yield TermView(self.session, id="work-terminal")
        yield Footer()

    def on_mount(self) -> None:
        self.show_task()
        self.tick()
        self.set_interval(1.0, self.tick)
        self.query_one(TermView).focus()

    def show_task(self) -> None:
        t = self.tasks[self.index]
        self.query_one("#work-md", Markdown).update(self.task_markdown(t))
        self.query_one("#work-task", VerticalScroll).scroll_home(animate=False)
        mode = "EXAM" if self.sess.mode == "exam" else "PRACTICE"
        self.query_one("#work-title", Static).update(
            f"{self.sess.exam.upper()} {mode} · task {t['number']} of {len(self.tasks)}")

    def tick(self) -> None:
        from .exam import fmt_clock

        sess = self.sess = S.load(self.sess.id)
        if sess.state in STOPPED:
            self.app.pop_screen()             # the exam screen takes over (grading, or home)
            return
        clock = self.query_one("#work-clock", Static)
        if not sess.duration_s:
            clock.update("untimed")
            return
        rem = sess.remaining()
        clock.update(f"⏱ {fmt_clock(rem)}")
        clock.set_class(rem <= 600, "low")
        clock.set_class(rem <= 120, "critical")

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_task(self, step: int) -> None:
        self.index = (self.index + step) % len(self.tasks)
        self.show_task()

    def action_scroll_task(self, lines: int) -> None:
        self.query_one("#work-task", VerticalScroll).scroll_relative(y=lines, animate=False)
