"""Macros run at a set time on chosen weekdays, while elo_combo is running."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import uuid

from .lang import tr
from .phrases import fold

PATH = os.path.expanduser("~/.config/elo_combo/schedule.json")
LATE = dt.timedelta(minutes=30)  # a run missed by more than this is skipped
DAYS = tr(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), ("pon", "wt", "śr", "czw", "pt", "sob", "nd"))
_DAY = {"poniedzial": 0, "wtor": 1, "srod": 2, "czwart": 3, "piat": 4, "sobot": 5, "niedziel": 6}
_HOURS = ("polnocy pierwszej drugiej trzeciej czwartej piatej szostej siodmej osmej dziewiatej dziesiatej jedenastej "
          "dwunastej trzynastej czternastej pietnastej szesnastej siedemnastej osiemnastej dziewietnastej dwudziestej").split()
_MINUTES = {"pietnascie": 15, "trzydziesci": 30, "czterdziesci piec": 45, "dziesiec": 10, "dwadziescia": 20,
            "czterdziesci": 40, "piecdziesiat": 50, "piec": 5}
_HOUR_WORDS = {**{w: i for i, w in enumerate(_HOURS)}, "poludnie": 12, "dwudziestej pierwszej": 21,
               "dwudziestej drugiej": 22, "dwudziestej trzeciej": 23}
_alt = lambda d: "|".join(sorted(d, key=len, reverse=True))
_TIME = re.compile(r"\b(?:o|w)\s+(?:godzinie\s+)?(?:(\d{1,2})(?:[:. ](\d{2}))?|(%s)(?:\s+(%s))?)\b" % (_alt(_HOUR_WORDS), _alt(_MINUTES)))
_DAY_WORD = r"(?:poniedzial\w*|wtor\w*|srod\w*|czwart(?:ek|ki)\w*|piat(?:ek|ki)\w*|sobot\w*|niedziel\w*)"
_DAYS_RE = re.compile(r"\b(codziennie|w dni robocze|w weekendy?|(?:w|we|co)\s+%s(?:(?:\s*,\s*|\s+i\s+|\s+)(?:w\s+|we\s+|co\s+)?%s)*)\b"
                      % (_DAY_WORD, _DAY_WORD))
# the same in English: "run macro mail every weekday at 8:30 pm"
_EN_DAY = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
_EN_WORD = r"(?:%s)s?" % "|".join(_EN_DAY)
_EN_DAYS = re.compile(r"\b(every ?day|daily|(?:on |every )(?:weekdays?|working days?|weekends?)|(?:on|every)\s+%s(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s+)"
                      r"(?:on\s+|every\s+)?%s)*)\b" % (_EN_WORD, _EN_WORD))
_EN_HOURS = "one two three four five six seven eight nine ten eleven twelve".split()
_EN_TIME = re.compile(r"\bat\s+(?:(noon|midnight)|(\d{1,2}|%s)(?:[:. ]([0-5]\d))?(?:\s*(o'?clock))?(?:\s*([ap])\.?m\b\.?)?)(?!\w)" % "|".join(_EN_HOURS))
_EN_VERB = re.compile(r"^(?:run|repeat|schedule)\b\s*(?:(?:the )?macro\b)?[\s:]*")
_VERB = re.compile(r"^(?:uruchamiaj|odpalaj|powtarzaj|wykonuj)\b\s*(?:makro\b)?[\s:]*")


def parse(text: str):
    """'Uruchamiaj makro poczta codziennie o 8:00' -> (name, 'HH:MM', [weekdays]), or None.
    The name is '' or the time None when that part is missing."""
    f = fold(text)
    if _EN_VERB.match(f):
        return _parse_en(f)
    if not re.search(r"\b(?:uruchamiaj|odpalaj|powtarzaj|wykonuj)\b", f):
        return None
    m = _DAYS_RE.search(f)
    if not m:
        return None
    d = m.group(1)
    if d == "codziennie":
        days = list(range(7))
    elif d == "w dni robocze":
        days = list(range(5))
    elif d.startswith("w weekend"):
        days = [5, 6]
    else:
        days = sorted({n for k, n in _DAY.items() if k in d})
    rest = f[:m.start()] + " " + f[m.end():]
    at = None
    t = _TIME.search(rest)
    if t:
        h = int(t.group(1)) if t.group(1) else _HOUR_WORDS[t.group(3)]
        mi = int(t.group(2) or 0) if t.group(1) else _MINUTES.get(t.group(4), 0)
        if h < 24 and mi < 60:
            at = f"{h:02d}:{mi:02d}"
        rest = rest[:t.start()] + " " + rest[t.end():]
    return _VERB.sub("", rest.strip(" ,.")).strip(" ,.:"), at, days


def _parse_en(f: str):
    m = _EN_DAYS.search(f)
    if not m:
        return None
    d = m.group(1)
    if "weekend" in d:
        days = [5, 6]
    elif "weekday" in d or "working" in d:
        days = list(range(5))
    else:
        days = sorted(n for k, n in _EN_DAY.items() if k in d) or list(range(7))
    rest = f[:m.start()] + " " + f[m.end():]
    at = None
    t = _EN_TIME.search(rest)
    if t:
        h = {"noon": 12, "midnight": 0}.get(t[1]) if t[1] else int(t[2]) if t[2].isdigit() else _EN_HOURS.index(t[2]) + 1
        if t[5] and not 1 <= h <= 12:
            h = 24  # "13 pm" is no time
        elif t[5]:
            h = h % 12 + (12 if t[5] == "p" else 0)
        if h < 24:
            at = f"{h:02d}:{int(t[3] or 0):02d}"
        rest = rest[:t.start()] + " " + rest[t.end():]
    return re.sub(r"\s+", " ", _EN_VERB.sub("", rest.strip(" ,."))).strip(" ,.:"), at, days


def load() -> list[dict]:
    try:
        with open(PATH) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def store(items: list[dict]) -> None:
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH + ".tmp", "w") as f:
        json.dump(items, f, indent=2, ensure_ascii=False)
    os.replace(PATH + ".tmp", PATH)


def new(macro: str, at: str, days: list[int], now: dt.datetime | None = None) -> dict:
    s = {"id": uuid.uuid4().hex[:8], "macro": macro, "time": at, "days": days, "enabled": True, "last": ""}
    now = now or dt.datetime.now()
    if slot(s, now) <= now:
        s["last"] = slot(s, now).isoformat()  # today's time has passed: start with the next one
    return s


def slot(s: dict, now: dt.datetime) -> dt.datetime:
    h, m = (int(v) for v in s["time"].split(":"))
    return now.replace(hour=h, minute=m, second=0, microsecond=0)


def due(s: dict, now: dt.datetime) -> bool:
    at = slot(s, now)
    return bool(s["enabled"]) and now.weekday() in s["days"] and at <= now <= at + LATE and s["last"] != at.isoformat()


def mark(sid: str, now: dt.datetime) -> None:
    items = load()
    for s in items:
        if s["id"] == sid:
            s["last"] = slot(s, now).isoformat()
    store(items)


def describe(s: dict) -> str:
    d = sorted(s["days"])
    days = {7: tr("every day", "codziennie"), 0: tr("never", "nigdy")}.get(len(d)) or \
        (tr("on weekdays", "w dni robocze") if d == [0, 1, 2, 3, 4] else ", ".join(DAYS[i] for i in d))
    return f"{s['macro']}: {days} {tr('at', 'o')} {s['time']}" + ("" if s["enabled"] else tr(" (off)", " (wyłączone)"))
