"""KDE settings of elo_combo itself: global shortcuts and starting with the system."""
from __future__ import annotations

import os
import subprocess

from PyQt6.QtGui import QKeySequence

from .lang import tr

COMPONENT = "elo_combo"
ACTION_ID = [COMPONENT, "toggle", "elo_combo", tr("Show or hide the elo_combo bar", "Pokaż lub ukryj pasek elo_combo")]
VOICE_ID = [COMPONENT, "voice", "elo_combo", tr("Dictate a request to elo_combo (Handy)", "Dyktuj polecenie dla elo_combo (Handy)")]
PAUSE_ID = [COMPONENT, "pause", "elo_combo", tr("Pause the elo_combo task or go on", "Wstrzymaj zadanie elo_combo lub rusz dalej")]
CLAUDE_ID = [COMPONENT, "claude", "elo_combo", tr("Dictate in the Claude app", "Dyktuj w aplikacji Claude")]
SHORTCUTS = {"shortcut": (ACTION_ID, tr("Show or hide the bar:", "Pokaż lub ukryj pasek:")), "voice_shortcut": (VOICE_ID, tr("Start or stop dictation:",
                                                                                                "Zacznij lub skończ dyktowanie:")),
             "pause_shortcut": (PAUSE_ID, tr("Pause / continue:", "Pauza / dalej:")), "claude_shortcut": (CLAUDE_ID, tr("Dictate in the Claude app:",
                                                                                               "Dyktuj w aplikacji Claude:"))}
AUTOSTART = os.path.expanduser("~/.config/autostart/elo_combo.desktop")


# ---- shortcuts (KGlobalAccel) ----
def qt_key(spec: str) -> int:
    seq = QKeySequence.fromString(spec)
    return seq[0].toCombined() if seq.count() else 0


def has_modifier(spec: str) -> bool:
    """Shift alone does not count: Shift+A is a letter. Function keys are fine without one."""
    parts = spec.split("+")
    return bool({"Ctrl", "Alt", "Meta"} & set(parts)) or parts[-1][:1] == "F" and parts[-1][1:].isdigit()


def call(method: str, *args: str) -> list[int]:
    out = subprocess.run(["busctl", "--user", "call", "org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel", method, *args],
                         capture_output=True, text=True, timeout=5).stdout.split()
    return [int(x) for x in out[2:]] if out[:1] == ["ai"] else []


def shortcut(action: list[str]) -> str:
    """The key that works now; it may have been changed in System Settings."""
    keys = [k for k in call("shortcut", "as", "4", *action) if k]
    return QKeySequence(keys[0]).toString() if keys else ""


def set_shortcut(action: list[str], spec: str) -> bool:
    """False: another program has this key, and the old one stays."""
    old, key = shortcut(action), qt_key(spec)
    call("doRegister", "as", "4", *action)

    def put(k: int) -> list[int]:  # NoAutoloading | SetPresent
        return call("setShortcut", "asaiu", "4", *action, *(["1", str(k)] if k else ["0"]), "6")
    if not key:
        put(0)
        return True
    if key in put(key):
        return True
    put(qt_key(old))
    return False


# ---- autostart ----
def autostart() -> bool:
    try:
        with open(AUTOSTART) as f:
            return "Hidden=true" not in f.read().split("\n")
    except OSError:
        return False


def set_autostart(on: bool) -> None:
    """Off keeps the file and marks it hidden, which is how KDE switches an entry off for one user."""
    try:
        with open(AUTOSTART) as f:
            lines = [x for x in f.read().rstrip("\n").split("\n") if not x.startswith("Hidden=")]
    except OSError:
        lines = ["[Desktop Entry]", "Type=Application", "Name=elo_combo",
                 "Exec=" + os.path.expanduser("~/.local/bin/elo_combo") + " run", "Icon=input-mouse", "Terminal=false",
                 "X-KDE-autostart-phase=2"]
    os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
    with open(AUTOSTART, "w") as f:
        f.write("\n".join(lines + ([] if on else ["Hidden=true"])) + "\n")
