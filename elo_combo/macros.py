"""Saved tasks. Steps are replayed without a model; elements are found again by role and name."""
from __future__ import annotations

import difflib
import json
import os
import re
import time

from .phrases import fold

DIR = os.path.expanduser("~/.local/share/elo_combo/macros")
REMOVED = os.path.join(DIR, "usuniete")


def _path(name: str) -> str:
    return os.path.join(DIR, (re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-") or "makro") + ".json")


def _retire(path: str) -> bool:
    """Old versions are moved aside, never erased."""
    if not os.path.exists(path):
        return False
    os.makedirs(REMOVED, exist_ok=True)
    os.replace(path, os.path.join(REMOVED, time.strftime("%Y%m%d-%H%M%S-") + os.path.basename(path)))
    return True


def save(name: str, task: dict) -> dict:
    """`task` is Agent.last_task. A task that told the user something is asked again, not replayed:
    a recorded answer would be out of date."""
    os.makedirs(DIR, exist_ok=True)
    acts = [s for s in task["steps"] if s["verb"] not in ("look", "wait")]
    m = {"name": name, "instruction": task["instruction"], "app": task["app"], "web": task.get("web", False),
         "mode": "steps" if acts and not task["said"] else "model",
         "steps": task["steps"], "created": time.strftime("%Y-%m-%d %H:%M")}
    path = _path(name)
    _retire(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # steps contain typed text
    with os.fdopen(fd, "w") as f:
        json.dump(m, f, indent=2, ensure_ascii=False)
    return m


def load_all() -> list[dict]:
    out = []
    try:
        files = sorted(os.listdir(DIR))
    except OSError:
        return []
    for fn in files:
        if fn.endswith(".json"):
            try:
                with open(os.path.join(DIR, fn)) as f:
                    out.append(json.load(f))
            except (OSError, ValueError):
                continue
    return out


def get(name: str) -> dict | None:
    return next((m for m in load_all() if fold(m["name"]) == fold(name)), None)


def delete(name: str) -> bool:
    return _retire(_path(name))


# ---- targets ----
def describe_target(target: str, obs) -> dict:
    """What to look for on replay instead of a one-time id or a raw point."""
    if target.startswith("#"):
        el = obs.elements[int(target[1:])]
        same = [e for e in obs.elements.values() if e.role == el.role and e.name == el.name]
        return {"role": el.role, "name": el.name, "nth": same.index(el)}
    x, y = (float(v) for v in target.split(","))
    c = obs.window["client"]
    return {"x": x / obs.scale, "y": y / obs.scale, "w": c["w"], "h": c["h"], "cls": obs.window["cls"]}


def find_target(d: dict, obs) -> str | None:
    if "role" not in d:
        c = (obs.window or {}).get("client") or {}
        if obs.window and obs.window["cls"] == d["cls"] and abs(c["w"] - d["w"]) <= 2 and abs(c["h"] - d["h"]) <= 2:
            return f"{d['x'] * obs.scale:.0f},{d['y'] * obs.scale:.0f}"
        return None
    if not d["name"]:
        return None  # nothing to recognise it by
    els = [e for e in obs.elements.values() if e.role == d["role"]]
    same = [e for e in els if e.name == d["name"]]
    if len(same) > d["nth"]:
        return f"#{same[d['nth']].id}"
    if len(d["name"]) >= 6 and not same:
        near = [e for e in els if difflib.SequenceMatcher(None, fold(e.name), fold(d["name"])).ratio() >= 0.88]
        if len(near) == 1:
            return f"#{near[0].id}"
    return None
