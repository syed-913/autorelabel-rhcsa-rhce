"""A session never outlives its lab: removing the lab ends the sessions that needed it, and a proctor
whose lab is gone stops its clock (no desktop warnings for an exam that can no longer run)."""

from __future__ import annotations

import pytest

from autorelabel import config, paths, proctor
from autorelabel import lab as lab_mod
from autorelabel import session as S
from autorelabel.engine import Engine


@pytest.fixture()
def sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "SESSIONS", tmp_path / "sessions")
    made = {}
    for sid, exam, state in [("20261201-070000-aaaaaa", "rhcsa", S.IN_PROGRESS),
                             ("20261201-060000-bbbbbb", "rhcsa", S.READY),
                             ("20261201-050000-cccccc", "rhcsa", S.GRADED),
                             ("20261201-040000-dddddd", "rhce", S.IN_PROGRESS)]:
        s = S.Session(id=sid, exam=exam, mode="exam", seed=1, created=0.0, duration_s=600, state=state)
        s.save()
        made[sid] = s
    S.set_current(made["20261201-070000-aaaaaa"])
    return made


class _FakeLab:
    def __init__(self, removed: list[str], exam: str):
        self.removed, self.exam = removed, exam

    def destroy(self, *, on_line=None) -> None:
        self.removed.append(self.exam)


def test_destroying_a_lab_ends_the_sessions_that_need_it(sessions, monkeypatch):
    removed: list[str] = []
    monkeypatch.setattr(Engine, "lab", lambda self, exam: _FakeLab(removed, exam))
    ended = Engine(config.Settings()).destroy_lab("rhcsa")
    assert removed == ["rhcsa"]
    assert sorted(ended) == ["20261201-060000-bbbbbb", "20261201-070000-aaaaaa"]
    states = {sid: S.load(sid).state for sid in sessions}
    assert states == {"20261201-070000-aaaaaa": S.ABANDONED,     # its proctor stops at the next tick
                      "20261201-060000-bbbbbb": S.ABANDONED,     # ready, never started
                      "20261201-050000-cccccc": S.GRADED,        # results stay
                      "20261201-040000-dddddd": S.IN_PROGRESS}   # the other exam's lab is not touched
    assert not S._current_file().exists()


def test_preparing_a_session_keeps_it(sessions):
    ended = Engine(config.Settings()).end_sessions_on_lab("rhcsa", keep="20261201-070000-aaaaaa")
    assert ended == ["20261201-060000-bbbbbb"]
    assert S.load("20261201-070000-aaaaaa").state == S.IN_PROGRESS
    assert S.current().id == "20261201-070000-aaaaaa"


def test_a_proctor_whose_lab_is_gone_stops_without_a_warning(sessions, tmp_path, monkeypatch):
    monkeypatch.setattr(lab_mod, "STATE_FILE", tmp_path / "lab.json")       # removed with the lab
    monkeypatch.setattr(proctor, "Engine", lambda: None)
    monkeypatch.setattr(proctor, "_notify", lambda *a: pytest.fail("a desktop warning was sent"))
    assert proctor._loop("20261201-070000-aaaaaa") == 0
    assert S.load("20261201-070000-aaaaaa").state == S.ABANDONED


def test_the_exam_screen_goes_home_when_its_exam_ends_elsewhere(sessions):
    from types import SimpleNamespace

    from autorelabel.tui.exam import ExamScreen

    sess = sessions["20261201-070000-aaaaaa"]
    sess.transition(S.ABANDONED, reason="lab removed")         # ./autorelabel lab destroy, in another window
    calls: list[str] = []
    app = SimpleNamespace(pop_to_home=lambda: calls.append("home"),
                          notify=lambda msg, **kw: calls.append(msg))
    screen = SimpleNamespace(sess=sess, app=app)
    app.screen = screen
    ExamScreen.tick(screen)
    assert calls == ["home", "This exam has ended: its lab was removed."]


def test_the_work_view_closes_when_its_exam_ends(sessions):
    import asyncio

    from textual.app import App

    from autorelabel.tui.term import TermSession
    from autorelabel.tui.work import WorkScreen

    sess = sessions["20261201-070000-aaaaaa"]
    session = TermSession("ssh", "node1", ["sh"], "SSH to node1 as root.")

    class Base(App[None]):
        def on_mount(self) -> None:
            session.start()
            self.push_screen(WorkScreen(sess, [{"number": 1, "title": "Task 1"}], 0, lambda t: t["title"],
                                        session, "node1 · SSH"))

    async def run() -> None:
        app = Base()
        async with app.run_test(size=(120, 30)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen, WorkScreen)
            S.load(sess.id).transition(S.ABANDONED, reason="lab removed")
            await pilot.pause(1.5)                               # its clock ticks every second
            assert not isinstance(app.screen, WorkScreen)
        session.close()

    asyncio.run(run())
