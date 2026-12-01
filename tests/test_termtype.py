"""SSH from your own terminal reports a terminal type the RHEL 10 nodes know, so `clear`, vim and less
work there from Ghostty, kitty or WezTerm too."""

from __future__ import annotations

import argparse
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from autorelabel import commands
from autorelabel import session as S
from autorelabel.termtype import node_term, ssh_env


@pytest.mark.parametrize("term", ["xterm-ghostty", "xterm-kitty", "wezterm", "contour"])
def test_a_terminal_the_nodes_do_not_know_is_reported_as_xterm_256color(term):
    assert node_term(term) == "xterm-256color"


@pytest.mark.parametrize("term", ["xterm-256color", "xterm", "tmux-256color", "screen-256color", "alacritty",
                                  "foot", "vt220", "linux", "dumb"])
def test_a_terminal_the_nodes_know_is_kept(term):
    assert node_term(term) == term


def test_no_terminal_type_stays_none():
    assert node_term(None) is None and node_term("") == ""
    assert "TERM" not in ssh_env({"HOME": "/home/me"})


def test_ssh_env_changes_only_term():
    assert ssh_env({"TERM": "xterm-ghostty", "LANG": "C.UTF-8"}) == {"TERM": "xterm-256color", "LANG": "C.UTF-8"}


def test_autorelabel_ssh_passes_the_node_term(monkeypatch):
    started = {}
    monkeypatch.setenv("TERM", "xterm-ghostty")
    monkeypatch.setattr(commands, "_current", lambda: SimpleNamespace(state=S.IN_PROGRESS, exam="rhcsa"))
    monkeypatch.setattr(commands, "_lab_ip", lambda node: ("172.25.250.11", "autorelabel-node1"))
    monkeypatch.setattr("os.execvpe", lambda file, argv, env: started.update(argv=argv, env=env))
    commands.cmd_ssh(argparse.Namespace(node="node1", user=None))
    assert started["argv"][-1] == "root@172.25.250.11"
    assert started["env"]["TERM"] == "xterm-256color"


def test_the_whole_window_ssh_in_the_tui_passes_the_node_term(monkeypatch):
    from autorelabel.tui import exam

    ran = {}
    monkeypatch.setenv("TERM", "xterm-ghostty")
    monkeypatch.setattr(exam.subprocess, "run", lambda cmd, env: ran.update(cmd=cmd, env=env))
    screen = SimpleNamespace(terminal_command=lambda kind, node: (["ssh", "root@node1"], "SSH to node1.", ""),
                             app=SimpleNamespace(suspend=nullcontext))
    exam.ExamScreen.open_terminal(screen, "ssh", "node1")
    assert ran["env"]["TERM"] == "xterm-256color"
