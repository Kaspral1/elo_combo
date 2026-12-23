"""Which apps the agent may see and use. Checked in code, whatever the model writes.

config["access"] = {"mode": "ask" | "full", "allowed": [window classes], "terminals": bool,
                    "asked": [window classes the agent has asked about]}
  ask:  every app needs the user's permission, for one task or for good. Terminals are refused
        unless "terminals" is on, because typing there runs commands.
  full: every app, without asking.
Password and authorization windows, and elo_combo's own windows, are never allowed.
Only the user widens this: `narrowed` drops what was written into config.json past the settings window, and app.py
ignores a click that came together with the agent's own input.
"""
from __future__ import annotations

import functools
import time

from .lang import LANG, tr
from .actuation import TERMINALS, _desktop_files

DEFAULT = {"mode": "ask", "allowed": [], "terminals": False, "asked": []}
OWN = ("elo_combo",)
SECRET = ("polkit", "kwallet", "ksecret", "pinentry", "ksshaskpass", "gcr-prompter", "kdesu", "kscreenlocker",
          "org.kde.kscreen")
# Portal windows are file pickers but also "share your screen?" prompts: always ask, never remember
PORTAL = ("xdg-desktop-portal",)
RUNNERS = ("krunner",)  # runs any command typed into it, like a terminal


def kind(cls: str) -> str:
    c = cls.lower()
    if any(c == o or c.endswith("." + o) for o in OWN):
        return "own"
    if any(s in c for s in SECRET):
        return "secret"
    if any(s in c for s in PORTAL):
        return "portal"
    if any(c == t or c.endswith("." + t) for t in RUNNERS):
        return "terminal"
    if any(c == t or c.endswith("." + t) or c.startswith(t + "-") for t in TERMINALS):
        return "terminal"
    return "app"


def decide(cls: str, settings: dict, granted=()) -> str:
    """'yes', 'ask' or 'no'. `granted`: classes allowed for the current task."""
    c, k = cls.lower(), kind(cls)
    if not c or k in ("own", "secret"):
        return "no"
    if c in granted:
        return "yes"
    if k == "portal":
        return "ask"
    if settings.get("mode") == "full":
        return "yes"
    if k == "terminal" and not settings.get("terminals"):
        return "no"
    return "yes" if c in settings.get("allowed", []) else "ask"


def can_remember(cls: str) -> bool:
    return kind(cls) in ("app", "terminal")


def narrowed(found: dict, sealed: dict) -> dict:
    """What both the config file and our own copy allow. An editor in the agent's hands could change only the first."""
    return {**found, "mode": "full" if found["mode"] == sealed.get("mode") == "full" else "ask",
            "terminals": bool(found["terminals"] and sealed.get("terminals")),
            "allowed": [c for c in found["allowed"] if c in sealed.get("allowed", [])]}


@functools.lru_cache(1)
def _names(_minute: int) -> dict[str, str]:
    """Window class -> name, for every way a window of an installed app may call itself."""
    out: dict[str, str] = {}
    for stem, txt in _desktop_files():
        lines = txt.splitlines()
        wm = next((l.split("=", 1)[1].strip().lower() for l in lines if l.startswith("StartupWMClass=")), "")
        name = next((n for key in (f"Name[{LANG}]=", "Name=") for l in lines if l.startswith(key) and (n := l[len(key):].strip())), "")
        if name:
            out.setdefault(stem.lower(), name)
            if wm:
                out.setdefault(wm, name)
    return out


def installed() -> list[str]:
    """Window classes of the installed apps, as far as their desktop entries tell. One for each name."""
    best: dict[str, str] = {}
    for cls, name in _names(int(time.time() // 60)).items():
        if can_remember(cls):
            best.setdefault(name, cls)
            if cls.count(".") > best[name].count("."):  # "org.kde.ark" rather than "ark"
                best[name] = cls
    return list(best.values())


def label(cls: str) -> str:
    """A readable app name for a window class."""
    c = cls.lower()
    if c == "plasmashell":
        return tr("Desktop and Plasma panel", "Pulpit i panel Plasma")
    return _names(int(time.time() // 60)).get(c) or cls.rsplit(".", 1)[-1] or cls
