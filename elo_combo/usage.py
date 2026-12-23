"""Token usage counter: per task, and per day and model in a small JSON file."""
from __future__ import annotations

import json
import os
import threading
import time

from .lang import LANG, tr

PATH = os.path.expanduser("~/.local/state/elo_combo-usage.json")
FIELDS = ("input", "output", "cache_read", "cost_usd", "replies")
_lock = threading.Lock()


def empty() -> dict:
    return dict.fromkeys(FIELDS, 0)


def from_cli(u: dict, cost: float = 0.0) -> dict:
    """Claude CLI `usage` -> our fields. Tokens written to the cache count as new input."""
    return {"input": (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0),
            "output": u.get("output_tokens") or 0, "cache_read": u.get("cache_read_input_tokens") or 0,
            "cost_usd": cost, "replies": 1}


def add(a: dict, b: dict) -> dict:
    return {k: a.get(k, 0) + b.get(k, 0) for k in FIELDS}


def _load() -> dict:
    try:
        with open(PATH) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def record(model: str, u: dict) -> None:
    with _lock:
        data = _load()
        day = data.setdefault(time.strftime("%Y-%m-%d"), {})
        day[model] = add(day.get(model, {}), u)
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        with open(PATH + ".tmp", "w") as f:
            json.dump(data, f, indent=2)
        os.replace(PATH + ".tmp", PATH)


def today() -> dict:
    """Today's usage by model."""
    return _load().get(time.strftime("%Y-%m-%d"), {})


def total(by_model: dict) -> dict:
    t = empty()
    for u in by_model.values():
        t = add(t, u)
    return t


def fmt(n: float) -> str:
    if n < 1000:
        return str(int(n))
    if LANG != "pl":
        return f"{n / 1000:.1f}k" if n < 999_950 else f"{n / 1e6:.2f}M"
    if n < 999_950:
        return f"{n / 1000:.1f} tys.".replace(".", ",", 1)
    return f"{n / 1e6:.2f} mln".replace(".", ",", 1)


def line(task: dict, day: dict) -> str:
    def part(u):
        return tr(f"{fmt(u['input'] + u['output'])} (+{fmt(u['cache_read'])} cached)",
                  f"{fmt(u['input'] + u['output'])} (+{fmt(u['cache_read'])} z cache)")
    return tr(f"Tokens · task: {part(task)} · today: {part(day)}", f"Tokeny · zadanie: {part(task)} · dziś: {part(day)}")


def details(by_model: dict) -> str:
    rows = [tr(f"{m}: input {fmt(u['input'])}, output {fmt(u['output'])}, cached {fmt(u['cache_read'])}, replies {u['replies']}",
               f"{m}: wejście {fmt(u['input'])}, wyjście {fmt(u['output'])}, z cache {fmt(u['cache_read'])}, "
            f"odpowiedzi {u['replies']}") + (tr(f", about ${u['cost_usd']:.2f} at API list prices", f", wg cennika API ok. ${u['cost_usd']:.2f}") if u["cost_usd"] else "") for m, u in by_model.items()]
    return tr("Today:\n", "Dzisiaj:\n") + ("\n".join(rows) or tr("nothing used", "brak zużycia"))
