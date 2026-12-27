"""Parse one line of the action language."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Command:
    verb: str
    args: list = field(default_factory=list)
    raw: str = ""


class ParseError(Exception):
    pass


FILES = {"write", "append", "read", "files", "run", "keep"}   # the agent's own folder; they never touch the screen
QUERIES = {"read", "files", "run", "history"}                 # the model gets an answer after the reply
_BODY = re.compile(r"^\s*`?(write|append)\b(.*?)<<-?\s*[\"']?(\w+)[\"']?\s*`?\s*$", re.IGNORECASE)


def body_start(line: str) -> tuple[str, str] | None:
    """`write notes.md <<EOF`: (the line without the marker, the marker). The lines up to the marker are the text."""
    m = _BODY.match(line)
    return (f"{m[1].lower()} {m[2].strip()}", m[3]) if m else None


VERBS = {"click", "move", "drag", "scroll", "type", "set", "key", "open", "wait", "look", "say", "history",
         "write", "append", "read", "files", "run", "keep", "confirm", "done", "arrow", "highlight", "box", "circle", "note", "draw", "clear"}
TARGET = re.compile(r"^(#\d+|-?\d{1,6}(?:\.\d+)?,-?\d{1,6}(?:\.\d+)?)$")  # no screen is a million pixels wide


ESC = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "“": "“", "”": "”"}


def tokenize(s: str) -> list[str]:
    """Bare words and "quoted strings" (with \\n, \\t, \\" escapes; typographic quotes accepted)."""
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c.isspace():
            i += 1
            continue
        if c in '"“':
            close = '"' if c == '"' else '”'
            i += 1
            buf = []
            while i < n and s[i] != close:
                if s[i] == "\\" and i + 1 < n:
                    buf.append(ESC.get(s[i + 1], "\\" + s[i + 1]))
                    i += 2
                    continue
                buf.append(s[i])
                i += 1
            i += 1
            out.append("".join(buf))
        else:
            j = i
            while j < n and not s[j].isspace():
                j += 1
            out.append(s[i:j])
            i = j
    return out


def parse(line: str, body: str | None = None) -> Command | None:
    """body: the text that followed `write path <<EOF`"""
    line = line.strip()
    if line.startswith("```") and " " not in line:  # the edge of a code block, "```" or "```sh"
        return None
    if line.startswith("`"):  # a command in code marks; a single ` at the end may be the key itself
        line = line.strip("`").strip()
    if not line or line.startswith(("```", "#!", "//")):
        return None
    verb = line.split(None, 1)[0].lower()
    if verb not in VERBS:
        raise ParseError(f"unknown command '{line[:40]}'")
    rest = line[len(verb):].strip()
    parts = tokenize(rest)
    c = Command(verb, parts, line)
    if verb in ("click", "move") and (not parts or not TARGET.match(parts[0])):
        raise ParseError(f"{verb} needs a target like #3 or 100,200")
    if verb == "drag" and (len(parts) < 2 or not all(TARGET.match(p) for p in parts[:2])):
        raise ParseError("drag needs two targets")
    if verb == "set" and (len(parts) < 2 or not TARGET.match(parts[0])):
        raise ParseError('set needs a target and "text"')
    if verb in ("type", "say", "confirm", "open") and not parts:
        raise ParseError(f'{verb} needs "text"')
    if verb in ("write", "append"):
        c.args = [*parts[:1], *([body] if body is not None else parts[1:2])]
        if len(c.args) < 2:
            raise ParseError(f"{verb} needs a path and <<EOF, then the text and a line with only EOF")
    if verb in ("read", "run", "keep") and not parts:
        raise ParseError(f"{verb} needs a path")
    if verb == "key" and not parts:
        raise ParseError("key needs keys")
    if verb == "wait":
        try:
            if parts and parts[0].lower() == "long":
                c.args = ["long", max(5, min(int(float(parts[1])), 3600)) if len(parts) > 1 else 300]
            elif parts and parts[0].lower() == "change":
                c.args = ["change", max(5, min(int(float(parts[1])), 300)) if len(parts) > 1 else 120]
            else:
                c.args = [max(0, min(int(float(parts[0])), 60000))] if parts else [500]
        except (ValueError, OverflowError):  # OverflowError: `wait inf`
            raise ParseError("wait needs milliseconds, or `wait change 120` with seconds")
    return c
