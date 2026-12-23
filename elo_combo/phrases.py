"""Requests handled on this computer without a model: instant actions, notes and macros."""
from __future__ import annotations

import re
import time
import unicodedata

from .actuation import BROWSERS, TERMINALS

REPEAT_WINDOW_S = 30


def fold(s: str) -> str:
    """Lower case, no Polish diacritics, single spaces, no punctuation at the ends."""
    s = s.lower().replace("ł", "l")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip(" \t\n.,!?;:\"'„”“")


# ---- instant actions ----
_ANYWHERE = {"cofnij": "ctrl+z", "cofnij to": "ctrl+z", "undo": "ctrl+z",
             "ponow": "ctrl+shift+z", "ponow to": "ctrl+shift+z", "redo": "ctrl+shift+z",
             "kopiuj": "ctrl+c", "kopiuj to": "ctrl+c", "skopiuj": "ctrl+c", "copy": "ctrl+c",
             "wklej": "ctrl+v", "wklej to": "ctrl+v", "paste": "ctrl+v",
             "zaznacz wszystko": "ctrl+a", "select all": "ctrl+a",
             "nowe okno": "ctrl+n", "otworz nowe okno": "ctrl+n", "new window": "ctrl+n"}
_BROWSER = {"nowa karta": "ctrl+t", "otworz nowa karte": "ctrl+t", "nowa karte": "ctrl+t", "new tab": "ctrl+t",
            "zamknij karte": "ctrl+w", "zamknij te karte": "ctrl+w", "close tab": "ctrl+w",
            "przywroc karte": "ctrl+shift+t", "nastepna karta": "ctrl+tab", "poprzednia karta": "ctrl+shift+tab",
            "odswiez": "f5", "odswiez strone": "f5", "reload": "f5",
            "wstecz": "alt+left", "wroc": "alt+left", "go back": "alt+left",
            "do przodu": "alt+right", "go forward": "alt+right"}
_SCROLL = re.compile(r"^(?:przewin|przewijaj|scrolluj|scroll|zjedz|podjedz)?\s*(?:strone\s+|page\s+)?(?:troche\s+)?"
                     r"(?:(?:w|na|do)\s+)?(dol|gora|gore|gory|down|up)(?:\s+(?:troche|a bit))?$")
_AGAIN = ("jeszcze", "jeszcze raz", "dalej", "again", "more")
_OPEN = re.compile(r"^\s*(?:otwórz|otworz|uruchom|włącz|wlacz|odpal|przełącz na|open|launch|wejdź na|wejdz na|go to)\s+(.+?)[\s.!]*$",
                   re.IGNORECASE)
_URL = re.compile(r"^(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/\S*)?$", re.IGNORECASE)

_last_scroll = ("", 0.0)


def instant(text: str, window: dict | None):
    """[("key", "ctrl+t")], [("scroll", "down", 8)], [("url", ...)], [("app", name)] or None."""
    global _last_scroll
    f = fold(text)
    if not f or len(f) > 60:
        return None
    cls = ((window or {}).get("cls") or "").lower()
    if f in _ANYWHERE:
        # Ctrl+C interrupts the program in a terminal, so those go to the model
        return None if not cls or any(t in cls for t in TERMINALS) else [("key", _ANYWHERE[f])]
    if f in _BROWSER:
        return [("key", _BROWSER[f])] if any(b in cls for b in BROWSERS) else None
    if f in ("na sam dol", "przewin na sam dol", "na koniec strony"):
        return [("key", "ctrl+end")] if any(b in cls for b in BROWSERS) else None
    if f in ("na sama gore", "przewin na sama gore", "na poczatek strony"):
        return [("key", "ctrl+home")] if any(b in cls for b in BROWSERS) else None
    direction = ""
    m = _SCROLL.match(f)
    if m and f not in ("up", "gora", "gore", "gory", "dol", "do gory"):
        direction = "up" if m.group(1) in ("gora", "gore", "gory", "up") else "down"
    elif f in _AGAIN and time.monotonic() - _last_scroll[1] < REPEAT_WINDOW_S:
        direction = _last_scroll[0]
    if direction:
        _last_scroll = (direction, time.monotonic())
        return [("scroll", direction, 2 if "troch" in f or "a bit" in f else 6)]
    m = _OPEN.match(text)
    if m:
        what = m.group(1).strip(" \"'„”“")
        if _URL.match(what):
            return [("url", what if "://" in what else "https://" + what)]
        if len(what.split()) <= 3:
            return [("app", what)]
    return None


# ---- does a new request build on the last task? ----
_FOLLOW_START = ("kontynuuj", "dalej", "jeszcze", "teraz", "a teraz", "a ", "ale", "dobra", "dobrze", "ok", "okej", "nie", "tak",
                 "popraw", "powtorz", "zrob to", "zrob tak", "to samo", "tak samo", "cofnij", "wroc", "nastepn", "kolejn",
                 "continue", "again", "now ", "also", "no,", "yes")
_POINTING = {"to", "ten", "ta", "te", "tym", "tej", "tego", "tam", "tu", "tutaj", "je", "go", "ja", "ich", "nim", "niej",
             "nich", "it", "that", "this", "them", "there", "poprzednio", "poprzedni", "wczesniej", "ostatni", "ostatnie"}


def follows_up(text: str) -> bool:
    f = fold(text)
    words = re.findall(r"\w+", f)
    return f.startswith(_FOLLOW_START) or len(words) <= 14 and any(w in _POINTING for w in words)


# ---- notes and macros ----


def _rest(text: str, *starts: str) -> str | None:
    """Text after one of the phrases (compared without diacritics), or None."""
    words = text.strip().split()
    for s in starts:
        n = len(s.split())
        if len(words) >= n and fold(" ".join(words[:n])) == s:
            return " ".join(words[n:]).strip()
    return None


_WHICH = r"(?: (?:to|ostatnie\w*|poprzednie\w*|przerwane\w*|wczesniejsze\w*|niedokonczone\w*))?"
_RESUME = re.compile(r"(?:(?:no|to|dobra|dobrze|ok|okej|teraz|prosze|mozesz|czy)[, ]+)*(?:"
                     r"(?:wznow|wznowic|kontynuuj|kontynuowac|dokoncz|dokonczyc)" + _WHICH + r"(?: zadani\w+| prac\w+)?(?: dalej)?|"
                     r"(?:wroc|wrocic) do" + _WHICH + r" zadania)")


_NUMBERS = {"dwie": 2, "trzy": 3, "piec": 5, "osiem": 8, "dziesiec": 10, "pietnascie": 15, "dwadziescia": 20,
            "trzydziesci": 30, "czterdziesci": 40, "piecdziesiat": 50, "szescdziesiat": 60}


def route(text: str, macro_names=()):
    """("note_text", body) | ("note_screen", caption) | ("note_selection",) | ("note_clipboard",) | ("note_show",) |
    ("note_copy",) | ("macro_save", name) | ("macro_run", name) | ("macro_list",) | ("macro_delete", name) |
    ("schedule_add", name, time, days) | ("schedule_del", name) | ("schedule_show",) |
    ("settings",) | ("access_open",) | ("access_revoke",) | ("check", seconds) | ("resume",) | ("files",) | ("web", task) | ("web_show",) | None"""
    f = fold(text)
    if f in ("daj pelny dostep", "wlacz pelny dostep", "ustawienia dostepu", "uprawnienia", "uprawnienia agenta", "pokaz uprawnienia"):
        return ("access_open",)
    if f.replace("_", " ") in ("ustawienia elo combo", "otworz ustawienia elo combo", "pokaz ustawienia elo combo"):
        return ("settings",)
    if f in ("odwolaj pelny dostep", "wylacz pelny dostep", "odwolaj dostep", "zabierz dostep"):
        return ("access_revoke",)
    if _RESUME.fullmatch(f):
        return ("resume",)
    if f in ("sprawdzaj automatycznie", "odswiezaj automatycznie"):
        return ("check", 0)
    m = re.fullmatch(r"(?:sprawdzaj|odswiezaj|patrz)(?: na)?(?: ekran| zrzuty| zrzut ekranu)? co (\w+) ?(s|sek\w*|min\w*)", f)
    if m and (m[1].isdigit() or m[1] in _NUMBERS):
        return ("check", (int(m[1]) if m[1].isdigit() else _NUMBERS[m[1]]) * (60 if m[2].startswith("min") else 1))
    if f in ("pokaz przegladarke zadan", "otworz przegladarke zadan"):
        return ("web_show",)
    task = _rest(text, "w tle", "w osobnej przegladarce", "w przegladarce zadan")
    if task:
        return ("web", task.lstrip(".,:;- "))
    if f in ("pokaz harmonogram", "otworz harmonogram", "harmonogram"):
        return ("schedule_show",)
    name = _rest(text, "nie uruchamiaj juz makra", "nie uruchamiaj makra", "wylacz harmonogram makra", "usun harmonogram makra")
    if name:
        return ("schedule_del", name.strip(" .,:;\"'„”“"))
    from . import schedule
    sch = schedule.parse(text)
    if sch and (sch[0] in [fold(n) for n in macro_names] or f.startswith(("uruchamiaj makro", "odpalaj makro"))):
        return ("schedule_add", *sch)
    if f in ("pokaz historie", "otworz historie", "historia", "pokaz historie rozmow", "historia rozmow", "show history"):
        return ("history",)
    if f in ("pokaz pliki agenta", "otworz pliki agenta", "pliki agenta", "folder agenta", "otworz folder agenta", "pokaz folder agenta"):
        return ("files",)
    if f in ("pokaz notatki", "otworz notatki", "notatki", "show notes"):
        return ("note_show",)
    if f in ("skopiuj ostatnia notatke", "kopiuj ostatnia notatke", "copy last note"):
        return ("note_copy",)
    if f in ("zapisz zaznaczenie", "save selection"):
        return ("note_selection",)
    if f in ("zapisz schowek", "save clipboard"):
        return ("note_clipboard",)
    if f in ("zapisz to", "zapisz ekran", "zapisz zrzut", "zapisz zrzut ekranu", "save this"):
        return ("note_screen", "")
    body = _rest(text, "zapisz to z notatka", "zapisz ekran z notatka", "zapisz zrzut z notatka", "save this with note")
    if body:
        return ("note_screen", body)
    for start in ("zapisz notatke", "dodaj notatke", "zanotuj", "save note"):
        body = _rest(text, start)
        if body:
            head = text.strip()[: len(text.strip()) - len(body)].rstrip()
            # "zapisz notatkę w Kate" is a task for the model, "zapisz notatkę. W Kate..." is a note
            if head[-1:] not in ".,:;" and fold(body.split()[0]) in ("w", "we", "do", "na", "in", "to") and start != "zanotuj":
                return None
            return ("note_text", body.lstrip(".,:;- "))
    if f in ("pokaz makra", "lista makr", "makra", "show macros"):
        return ("macro_list",)
    name = _rest(text, "zapisz jako makro", "zapisz to jako makro", "zapisz makro", "save macro")
    if name is not None:
        return ("macro_save", name.strip(" .,:;\"'„”“"))
    name = _rest(text, "usun makro", "delete macro")
    if name:
        return ("macro_delete", name.strip(" .,:;\"'„”“"))
    name = _rest(text, "uruchom makro", "odpal makro", "wykonaj makro", "makro", "run macro")
    if name:
        return ("macro_run", name.strip(" .,:;\"'„”“"))
    for n in macro_names:
        if fold(n) == f:
            return ("macro_run", n)
    return None
