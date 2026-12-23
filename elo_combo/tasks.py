"""Task state on disk, so that closing the app, a crash or a restart does not lose what the agent was doing."""
from __future__ import annotations

import json
import os
import time

DIR = os.path.expanduser("~/.local/share/elo_combo/tasks")
KEEP_S = 3 * 24 * 3600


def _path(name: str) -> str:
    return os.path.join(DIR, name + ".json")


def load(name: str) -> tuple[list[dict], dict | None]:
    """(short records of the last tasks, the unfinished task or None)"""
    try:
        with open(_path(name)) as f:
            d = json.load(f)
        fresh = time.time() - KEEP_S
        memory = [m for m in d.get("memory", []) if m.get("time", 0) > fresh]
        current, left = d.get("current"), d.get("unfinished")
        if current and current.get("time", 0) > fresh:  # the app was closed while this one was running
            memory = [*memory, brief(current)][-3:]
            left = current
        return memory, left if left and left.get("time", 0) > fresh else None
    except (OSError, ValueError, AttributeError, TypeError):
        return [], None


def save(name: str, memory: list[dict], current: dict | None, unfinished: dict | None) -> None:
    try:
        os.makedirs(DIR, mode=0o700, exist_ok=True)
        tmp = _path(name) + ".tmp"
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump({"memory": memory, "current": current, "unfinished": unfinished}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, _path(name))
    except OSError:
        pass  # a full disk must not stop the task


def brief(task: dict) -> dict:
    return {"instruction": task["instruction"], "replies": task["replies"][-3:], "steps": task["steps"][-8:],
            "end": task["end"], "files": task.get("files", [])[-12:], "time": task["time"]}
