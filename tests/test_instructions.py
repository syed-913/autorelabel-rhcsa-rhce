"""The exam instructions: one text for the text interface and the Exam Desk."""

from __future__ import annotations

from types import SimpleNamespace

from autorelabel.instructions import markdown


def session(exam="rhcsa", duration=9000):
    return SimpleNamespace(exam=exam, mode="exam", duration_s=duration,
                           tasks=[{"points": 15}, {"points": 15}])


def info(exam="rhcsa", **extra):
    nodes = [{"name": "node1", "fqdn": "node1.lab.example.com", "ip": "172.25.250.11", "root_password": "redhat8"},
             {"name": "node2", "fqdn": "node2.lab.example.com", "ip": "172.25.250.12", "root_password": None}]
    out = {"exam": exam, "nodes": nodes, "network": "172.25.250.0/24", "gateway": "172.25.250.254",
           "dns": "172.25.250.254", "utility": "utility.lab.example.com"}
    if exam == "rhce":
        out.update(accounts={"student": "s3cret", "ansible": "an5ible"},
                   control={"fqdn": "control.lab.example.com", "ip": "172.25.250.20", "user": "student",
                            "project_dir": "/home/student/ansible"},
                   inventory_md="- `node1.lab.example.com` → group **dev**", git_url="http://utility/git/ansible.git",
                   code_server="", code_server_enabled=True)
    out.update(extra)
    return out


def test_both_give_every_node_its_address_and_root_password():
    for desk in (False, True):
        text = markdown(session(), info(), desk=desk)
        assert "172.25.250.11" in text and "`redhat8`" in text
        assert "unknown: see the tasks" in text                 # node2's is reset by a task
        assert "mgmt0" in text and "Don't touch the utility server." in text


def test_the_desk_lists_the_nodes_where_the_text_interface_has_a_table():
    """The desk's small Markdown has no tables."""
    assert "| node1 |" in markdown(session(), info())
    desk = markdown(session(), info(), desk=True)
    assert "|" not in desk
    assert "- **node1**: `node1.lab.example.com`, 172.25.250.11, root password `redhat8`" in desk


def test_each_says_how_to_work_in_its_own_terms():
    assert "press **s** (SSH)" in markdown(session(), info())
    desk = markdown(session(), info(), desk=True)
    assert "**New shell**" in desk and "**Open console**" in desk and "press **s**" not in desk


def test_rhce_gives_the_accounts_and_the_desk_points_to_its_vs_code_button():
    desk = markdown(session("rhce", 14400), info("rhce"), desk=True)
    assert "password `s3cret`" in desk and "`an5ible`" in desk
    assert "**Open VS Code** above the terminals" in desk
    tui = markdown(session("rhce", 14400), info("rhce", code_server="http://127.0.0.1:18080/"))
    assert "http://127.0.0.1:18080/" in tui


def test_practice_has_no_clock_lines():
    text = markdown(session(duration=0), info(), desk=True)
    assert "minutes" not in text and "Every node is rebooted before grading" in text
