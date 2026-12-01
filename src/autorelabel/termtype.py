"""The terminal type an SSH session from your own terminal reports to the nodes.

ssh sends the local TERM to the node, and programs there (clear, vim, less, top) look it up in the
node's terminal database. RHEL 10 describes the common terminals; a newer one, such as Ghostty
(xterm-ghostty) or kitty (xterm-kitty), is not in it, and `clear` stops with "unknown terminal
type". Those are reported as xterm-256color, which they all understand.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

FALLBACK = "xterm-256color"

# /usr/share/terminfo in RHEL 10.0's ncurses-base (6.4-14.20240127.el10), which every install has.
_LISTED = """
    alacritty ansi ansi80x25 ansis Apple_Terminal aterm bterm cons25 cygwin dumb eterm Eterm
    Eterm-256color Eterm-88color eterm-color Eterm-color foot foot+base foot-direct gnome gnome-256color
    hurd jfbterm kitty konsole konsole-256color linux mach mach-bold mach-color mach-gnu mach-gnu-color
    mlterm mrxvt nsterm nsterm-256color nxterm pcansi putty putty-256color rxvt rxvt-16color
    rxvt-256color rxvt-88color rxvt-basic rxvt-color rxvt-cygwin rxvt-cygwin-native rxvt-unicode
    rxvt-unicode-256color rxvt-xpm screen screen-16color screen-256color screen.Eterm screen.gnome
    screen.konsole screen.konsole-256color screen.linux screen.linux-s screen.mlterm
    screen.mlterm-256color screen.mrxvt screen.putty screen.putty-256color screen.rxvt screen.teraterm
    screen.vte screen.vte-256color screen.xterm-256color screen.xterm-new screen.xterm-r6
    screen.xterm-xfree86 st st-16color st-256color stterm stterm-16color stterm-256color sun sun1 sun2
    teraterm teraterm2.3 tmux tmux-256color tmux-direct vs100 vt100 vt100-am vt100-nav vt102 vt200 vt220
    vt52 vte vte-256color vwmterm wsvt25 wsvt25m xfce xterm xterm-1002 xterm-1003 xterm-1005 xterm-1006
    xterm-16color xterm-24 xterm-256color xterm-88color xterm-8bit xterm-basic xterm-bold xterm-color
    xterm-direct xterm-direct16 xterm-direct2 xterm-direct256 xterm-hp xterm-mono xterm-new xterm-nic
    xterm-noapp xterm-old xterm-p370 xterm-p371 xterm-pcolor xterm-r5 xterm-r6 xterms xterm-sco
    xterm-sun xterm-utf8 xterm-vt220 xterm-vt52 xterm-x10mouse xterm-x11hilite xterm-x11mouse
    xterm-xf86-v32 xterm-xf86-v33 xterm-xf86-v333 xterm-xf86-v40 xterm-xf86-v43 xterm-xf86-v44
    xterm-xfree86 xterm-xi
"""
RHEL10 = frozenset(_LISTED.split())


def node_term(term: str | None) -> str | None:
    """`term` when the nodes know it, otherwise xterm-256color. No TERM stays none."""
    if not term or term in RHEL10:
        return term
    return FALLBACK


def ssh_env(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """The environment for an interactive ssh to a node: this one, with a TERM the node knows."""
    env = dict(os.environ if environ is None else environ)
    term = node_term(env.get("TERM"))
    if term:
        env["TERM"] = term
    return env
