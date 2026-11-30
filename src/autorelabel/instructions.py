"""The exam instructions, as the real exam keeps them on a page of their own: the nodes with their
addresses and root passwords, the network, the RHCE accounts, how to work and the rules. One text
for the text interface (its instructions screen) and the Exam Desk (its Instructions button), so
the two can't drift apart.
"""

from __future__ import annotations

from typing import Any

from . import session as S


def markdown(sess: S.Session, info: dict[str, Any], *, desk: bool = False) -> str:
    """`info` is Engine.candidate_info(sess). The desk's Markdown has no tables, so it lists the
    nodes; its terminals have buttons where the text interface has keys."""
    lines = [f"# {sess.exam.upper()} {'exam' if sess.mode == 'exam' else 'practice'} instructions", ""]
    if sess.duration_s:
        lines += [f"- You have **{sess.duration_s // 60} minutes** for **{len(sess.tasks)} tasks** "
                  f"({sum(t['points'] for t in sess.tasks)} points; 210 to pass).",
                  "- The clock starts when you start the exam. You'll get warnings before the end; at "
                  "zero the lab is **frozen** and graded automatically."]
    lines += [
        "- **Every node is rebooted before grading.** Only what survives the reboot counts.",
        "- Tasks may depend on each other (e.g. software repositories); do the first tasks first.",
        "",
        "## Your systems",
        "",
    ]
    if desk:
        for n in info["nodes"]:
            pw = f"root password `{n['root_password']}`" if n["root_password"] else "root password **unknown: see the tasks**"
            lines.append(f"- **{n['name']}**: `{n['fqdn']}`, {n['ip']}, {pw}")
    else:
        lines += ["| Node | Name | Address | root password |", "|---|---|---|---|"]
        for n in info["nodes"]:
            pw = f"`{n['root_password']}`" if n["root_password"] else "**unknown: see the tasks**"
            lines.append(f"| {n['name']} | {n['fqdn']} | {n['ip']} | {pw} |")
    if info["exam"] == "rhce":
        acc, ctl = info["accounts"], info["control"]
        lines += [
            "",
            f"Network {info['network']} · DNS {info['dns']} · utility server `{info['utility']}` "
            "(repositories, Git, Ansible content).",
            "",
            "## Accounts",
            "",
            f"- **Work on `control` as `{ctl['user']}`** (password `{acc.get('student', '?')}`), in "
            f"`{ctl['project_dir']}`. `{ctl['user']}` may use sudo.",
            f"- Managed nodes have a user **`ansible`** with the password `{acc.get('ansible', '?')}`.",
            f"- Git repository: `{info['git_url']}` (user `{ctl['user']}`, same password).",
        ]
        if desk and info.get("code_server_enabled"):
            lines.append(f"- VS Code in your browser (code-server): **Open VS Code** above the terminals "
                         f"(password: the `{ctl['user']}` password).")
        elif info.get("code_server"):
            lines.append(f"- VS Code in your browser (code-server): **{info['code_server']}** "
                         f"(password: the `{ctl['user']}` password).")
        lines += ["", "## Inventory groups", "", info["inventory_md"]]
        elsewhere = (f"- From another terminal: `./autorelabel ssh control` (as {ctl['user']}), "
                     "`./autorelabel ssh node1` (as root) or `./autorelabel console node1` "
                     "(serial console; **Ctrl+]** to leave).")
    else:
        lines += [
            "",
            f"Network {info['network']} · gateway {info['gateway']} · DNS {info['dns']} · "
            f"utility server `{info['utility']}` (repositories, NTP, NFS, Flatpak).",
        ]
        elsewhere = ("- From another terminal: `./autorelabel ssh node1` (as root) or `./autorelabel console node1` "
                     "(serial console: GRUB, emergency mode; **Ctrl+]** to leave).")
    lines += ["", "## How to work", ""]
    if desk:
        lines += ["- Pick a node above the terminals, then **New shell** (SSH) or **Open console** (its serial "
                  "console: a node without network, GRUB, emergency mode).",
                  elsewhere]
    else:
        lines += [elsewhere,
                  "- From this screen: select a node in the bottom bar and press **s** (SSH) or **c** (console); "
                  "you return here when you exit.",
                  *(["- Keep the time left in view in another terminal: `./autorelabel exam timer`."]
                    if sess.duration_s else [])]
    lines += [
        "",
        "## Rules",
        "",
        "- Do **not** modify the `mgmt0` interface, the `vagrant` account or its sudo rule: they are how "
        "your work is graded.",
        "- Don't touch the utility server.",
    ]
    return "\n".join(lines)
