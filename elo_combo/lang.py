"""The language of the app: Polish or English, from the setting `language` or, when that is "auto", from the system.

It is read once at the start, so that texts can also be module constants. A change works after a restart.
Every text for the user is written as tr("English", "Polski")."""
from __future__ import annotations

import json
import os

CONFIG = os.path.expanduser("~/.config/elo_combo/config.json")


def _setting() -> str:
    try:
        with open(CONFIG) as f:
            return json.load(f).get("language")
    except (OSError, ValueError, AttributeError):
        return ""


def pick(chosen: str) -> str:
    """"en" or "pl" for a value of the setting."""
    if chosen in ("en", "pl"):
        return chosen
    system = next((v for k in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG") if (v := os.environ.get(k))), "")
    return "pl" if system.lower().startswith("pl") else "en"


LANG = pick(_setting())


def tr(en, pl):
    return pl if LANG == "pl" else en
