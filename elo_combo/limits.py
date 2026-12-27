"""How much of the plan is used (5 hours and week) and which Claude models the account has.

Both come from the signed-in command line tools, without a request to a model, so asking uses no tokens.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import threading
import time

from .lang import tr
from .model import ModelError, _env, claude_env

ALIASES = ("sonnet", "haiku")  # saved by their short names, which always mean the newest one


def provider(key: str) -> str:
    """'codex', 'ollama' or 'claude' for a model key of the config."""
    head = key.split(":", 1)[0]
    return head if head in ("codex", "ollama") else "claude"


def _claude(subtype: str, timeout: float = 25) -> dict:
    """One control request to the Claude Code CLI."""
    exe = shutil.which("claude", path=_env()["PATH"])
    if not exe:
        raise ModelError("claude: not found")
    p = subprocess.Popen([exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--tools", "",
                          "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--safe-mode", "--no-session-persistence"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=claude_env(),
                         cwd=os.path.expanduser("~"), start_new_session=True)
    timer = threading.Timer(timeout, p.kill)
    timer.start()
    try:
        p.stdin.write(json.dumps({"type": "control_request", "request_id": "1", "request": {"subtype": subtype}}) + "\n")
        p.stdin.flush()
        for line in p.stdout:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("type") == "control_response":
                r = r.get("response") or {}
                if r.get("subtype") != "success":
                    break
                return r.get("response") or {}
        raise ModelError(f"claude: no answer to {subtype}")
    except OSError as e:
        raise ModelError(f"claude: {e}")
    finally:
        timer.cancel()
        p.kill()
        p.wait()


def claude_models() -> list[tuple[str, str, str]]:
    """[(key, label, "claude" | "claude_old")]"""
    out, seen = [], set()
    for m in _claude("initialize").get("models") or []:
        value = m.get("value") or ""
        key = value if value in ALIASES else m.get("resolvedModel") or value
        if value == "default" or not key or key in seen:
            continue
        seen.add(key)
        out.append((key, m.get("displayName") or key, "claude_old" if m.get("overflow") else "claude"))
    return out


def _entry(name: str, percent, resets) -> dict | None:
    if not isinstance(percent, (int, float)):
        return None
    if isinstance(resets, str):
        try:
            resets = dt.datetime.fromisoformat(resets).timestamp()
        except ValueError:
            resets = None
    return {"name": name, "percent": max(0, min(100, round(percent))), "resets": resets}


def from_claude(r: dict) -> dict:
    limits = r.get("rate_limits") or {}
    five, week = (limits.get(k) or {} for k in ("five_hour", "seven_day"))
    out = {"five": _entry("five", five.get("utilization"), five.get("resets_at")),
           "week": _entry("week", week.get("utilization"), week.get("resets_at")), "more": []}
    for x in limits.get("limits") or []:  # a separate weekly limit of one model
        model = ((x.get("scope") or {}).get("model") or {}).get("display_name")
        e = _entry(model, x.get("percent"), x.get("resets_at")) if model else None
        if e:
            out["more"].append(e)
    return out


def from_codex(r: dict) -> dict:
    out = {"five": None, "week": None, "more": []}
    for w in ((r.get("rateLimits") or {}).get(k) for k in ("primary", "secondary")):
        if w:
            slot = "five" if (w.get("windowDurationMins") or 0) <= 1440 else "week"
            out[slot] = _entry(slot, w.get("usedPercent"), w.get("resetsAt"))
    return out


def read(key: str) -> dict:
    """{"five": entry or None, "week": entry or None, "more": [entries]} for the plan behind a model.
    Both None: no plan (a local model, an API key). Raises ModelError when it could not be read."""
    kind = provider(key)
    if kind == "claude":
        return from_claude(_claude("get_usage"))
    if kind == "codex":
        from .providers import CodexSession
        s = CodexSession("", "low", "")
        try:
            return from_codex(s.limits())
        finally:
            s.stop()
    return {"five": None, "week": None, "more": []}


def when(resets: float | None) -> str:
    """The reset as a clock time, with the day when it is not today."""
    if not resets:
        return ""
    t = time.localtime(resets)
    clock = time.strftime("%H:%M", t)
    return clock if t[:3] == time.localtime()[:3] else time.strftime("%d.%m ", t) + clock


def details(found: dict, key: str) -> str:
    who = "Codex" if provider(key) == "codex" else "Claude"
    rows = [tr(f"{who} plan used:", f"Zużycie planu {who}:")]
    names = {"five": tr("5 hours (outer ring)", "5 godzin (kółko zewnętrzne)"), "week": tr("Week (inner ring)", "Tydzień (kółko wewnętrzne)")}
    for e in (found["five"], found["week"], *found["more"]):
        if e:
            name = names.get(e["name"]) or tr(f"Week, {e['name']} only", f"Tydzień, tylko {e['name']}")
            rows.append(f"{name}: {e['percent']}%" + (tr(", resets ", ", odnowi się ") + when(e["resets"]) if e["resets"] else ""))
    return "\n".join(rows + [tr("Click to refresh.", "Kliknij, żeby odświeżyć.")])
