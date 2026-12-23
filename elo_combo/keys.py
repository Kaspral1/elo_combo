"""Key names -> Linux input event codes (for `ydotool key`)."""
from __future__ import annotations

CODES = {
    "esc": 1, "escape": 1,
    "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11,
    "-": 12, "minus": 12, "=": 13, "equal": 13, "backspace": 14, "tab": 15,
    "q": 16, "w": 17, "e": 18, "r": 19, "t": 20, "y": 21, "u": 22, "i": 23, "o": 24, "p": 25,
    "[": 26, "]": 27, "enter": 28, "return": 28,
    "a": 30, "s": 31, "d": 32, "f": 33, "g": 34, "h": 35, "j": 36, "k": 37, "l": 38,
    ";": 39, "'": 40, "`": 41, "\\": 43,
    "z": 44, "x": 45, "c": 46, "v": 47, "b": 48, "n": 49, "m": 50,
    ",": 51, "comma": 51, ".": 52, "period": 52, "/": 53, "slash": 53,
    "space": 57, "capslock": 58,
    "f1": 59, "f2": 60, "f3": 61, "f4": 62, "f5": 63, "f6": 64, "f7": 65, "f8": 66, "f9": 67, "f10": 68,
    "f11": 87, "f12": 88,
    "home": 102, "up": 103, "pageup": 104, "pgup": 104, "left": 105, "right": 106, "end": 107,
    "down": 108, "pagedown": 109, "pgdn": 109, "insert": 110, "delete": 111, "del": 111,
    "menu": 127, "print": 99, "printscreen": 99,
}

MODS = {
    "ctrl": 29, "control": 29, "cmd": 29, "command": 29,
    "shift": 42, "alt": 56, "option": 56, "opt": 56, "altgr": 100,
    "meta": 125, "super": 125, "win": 125,
}


def parse_chord(chord: str) -> list[str]:
    """'ctrl+shift+t' -> ydotool events. Raises ValueError for unknown keys."""
    parts = [p for p in chord.lower().split("+") if p]
    if chord.endswith("++"):
        parts.append("+")
    mods, keys = [], []
    for p in parts:
        if p in MODS:
            mods.append(MODS[p])
        elif p in CODES:
            keys.append(CODES[p])
        elif p == "+":
            mods.append(42); keys.append(13)
        else:
            raise ValueError(f"unknown key '{p}'")
    if not keys and not mods:
        raise ValueError(f"empty key '{chord}'")
    ev = [f"{c}:1" for c in mods + keys]
    ev += [f"{c}:0" for c in reversed(mods + keys)]
    return ev
