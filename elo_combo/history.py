"""Every task and conversation on disk, one small file each: for the user's window and for the agent's `history` command."""
from __future__ import annotations

import html
import json
import os
import subprocess
import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
                             QTextBrowser, QVBoxLayout, QWidget)

from .lang import tr
from .phrases import fold

DIR = os.path.expanduser("~/.local/share/elo_combo/history")
ENDS = {"done": tr("done", "gotowe"), "not finished": tr("unfinished", "niedokończone"), "declined by the user": tr("cancelled", "anulowane")}
LOOK = {"user": (tr("You", "Ty"), "#d9661f"), "say": ("elo_combo", "#2e9e4f"), "error": (tr("Error", "Błąd"), "#d64545"),
        "confirm": (tr("Question", "Pytanie"), "#b58900"), "answer": (tr("Your answer", "Twoja odpowiedź"), "#d9661f"), "step": (tr("Step", "Krok"), "#888888")}


class Entry:
    """One task. Written after every event, so a crash loses nothing."""

    def __init__(self, instruction: str, web: bool = False, app: str = "", when: float | None = None):
        self.data = {"time": when or time.time(), "web": web, "app": app, "end": "not finished", "events": []}
        self.path = ""
        self.add("user", instruction, when)

    def add(self, kind: str, text: str, when: float | None = None) -> None:
        self.data["events"].append({"time": when or time.time(), "kind": kind, "text": text})
        self.save()

    def finish(self, end: str) -> None:
        self.data["end"] = end
        self.save()

    def save(self) -> None:
        try:
            if not self.path:
                os.makedirs(DIR, mode=0o700, exist_ok=True)
                base = os.path.join(DIR, time.strftime("%Y%m%d-%H%M%S", time.localtime(self.data["time"])))
                n = 0
                while not self.path:
                    n += 1
                    path = f"{base}-{n}.json"
                    try:
                        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
                        self.path = path
                    except FileExistsError:
                        pass
            with open(os.open(self.path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                json.dump(self.data, f, ensure_ascii=False)
            os.replace(self.path + ".tmp", self.path)
        except OSError:
            pass  # a full disk must not stop the task


def load_all() -> list[dict]:
    """Newest first."""
    out = []
    try:
        names = sorted((n for n in os.listdir(DIR) if n.endswith(".json")), reverse=True)
    except OSError:
        return []
    for name in names:
        path = os.path.join(DIR, name)
        try:
            with open(path) as f:
                d = json.load(f)
            if d["events"]:
                out.append({**d, "path": path})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(out, key=lambda d: -d["time"])


def search(items: list[dict], query: str) -> list[dict]:
    """Entries with the most words of the query, the newest first among equals. Endings are ignored: Polish inflects."""
    words = [w[:max(4, len(w) - 2)] for w in fold(query).split()]
    if not words:
        return items
    hits = []
    for d in items:
        text = fold(" ".join(e["text"] for e in d["events"]))
        n = sum(w in text for w in words)
        if n:
            hits.append((n, d))
    best = max((n for n, _ in hits), default=0)
    return [d for n, d in sorted(hits, key=lambda h: -h[0]) if n * 2 > best]


def when(d: dict, fmt: str = "%Y-%m-%d %H:%M") -> str:
    return time.strftime(fmt, time.localtime(d["time"]))


def plain(d: dict) -> str:
    return "\n".join(f"[{when(e, '%H:%M')}] {LOOK.get(e['kind'], LOOK['step'])[0]}: {e['text']}" for e in d["events"])


def for_model(query: str, skip: str = "") -> str:
    """What the agent gets for `history "words"`. skip: the file of the running task."""
    found = search([d for d in load_all() if d["path"] != skip], query)
    if not found:
        return "nothing found"
    rows = []
    for i, d in enumerate(found[:6 if query else 12]):
        ev = d["events"]
        rows.append(f"## {when(d)} [{d['end']}]" + (" (background browser)" if d["web"] else ""))
        rows.append("user: " + " / ".join(e["text"] for e in ev if e["kind"] == "user")[:500 if query else 160])
        if query:
            said = " / ".join(e["text"] for e in ev if e["kind"] in ("say", "confirm", "answer", "error"))
            rows.append("you: " + (said[-1500:] if i < 2 else said[-400:]))
            steps = [e["text"][:100] for e in ev if e["kind"] == "step"]
            if steps and i < 2:
                rows.append("last steps: " + "; ".join(steps[-15:]))
    more = len(found) - (6 if query else 12)
    return "\n".join(rows)[:7000] + (f"\n({more} older not shown)" if more > 0 else "")


class HistoryWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("elo_combo history", "Historia elo_combo"))
        self.resize(940, 620)
        self.items: list[dict] = []
        self.current: dict | None = None
        root = QHBoxLayout(self)
        left, right = QVBoxLayout(), QVBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search the history", "Szukaj w historii"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._fill)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.currentItemChanged.connect(self._show)
        left.addWidget(self.search)
        left.addWidget(self.list)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.text = QTextBrowser()
        row = QHBoxLayout()
        self.steps = QPushButton(tr("Show steps", "Pokaż kroki"))
        self.steps.setCheckable(True)
        self.steps.toggled.connect(lambda _: self._show(self.list.currentItem()))
        copy, trash = QPushButton(tr("Copy", "Kopiuj")), QPushButton(tr("Move to trash", "Przenieś do kosza"))
        copy.clicked.connect(self._copy)
        trash.clicked.connect(self._trash)
        self.buttons = [self.steps, copy, trash]
        for b in self.buttons:
            row.addWidget(b)
        right.addWidget(self.info)
        right.addWidget(self.text, 1)
        right.addLayout(row)
        root.addLayout(left, 2)
        root.addLayout(right, 3)

    def open(self) -> None:
        self.reload()
        self.show()
        self.raise_()
        self.activateWindow()

    def reload(self) -> None:
        keep = (self.current or {}).get("path", "")
        self.items = load_all()
        self._fill(select=keep)

    def _fill(self, _=None, select: str = "") -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for d in search(self.items, self.search.text()):
            first = " ".join(d["events"][0]["text"].split())[:90]
            it = QListWidgetItem(f"{first}\n{when(d)} · {ENDS.get(d['end'], d['end'])}")
            it.setData(Qt.ItemDataRole.UserRole, d)
            self.list.addItem(it)
            if d["path"] == select:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        if self.list.count() and self.list.currentRow() < 0:
            self.list.setCurrentRow(0)
        self._show(self.list.currentItem())

    def _show(self, item, _=None) -> None:
        d = self.current = item.data(Qt.ItemDataRole.UserRole) if item else None
        for b in self.buttons:
            b.setEnabled(bool(d))
        if not d:
            self.info.setText(tr("Nothing found", "Nic nie znalazłem") if self.items else tr("The history is empty", "Historia jest pusta"))
            return self.text.clear()
        n = sum(e["kind"] == "step" for e in d["events"])
        self.info.setText(" · ".join(x for x in (when(d), ENDS.get(d["end"], d["end"]), d["app"][:60],
                                                 tr("in background", "w tle") if d["web"] else "", tr(f"steps: {n}", f"kroki: {n}")) if x))
        rows = []
        for e in d["events"]:
            if e["kind"] == "step" and not self.steps.isChecked():
                continue
            who, color = LOOK.get(e["kind"], LOOK["step"])
            rows.append(f'<p style="margin:6px"><b style="color:{color}">{who}</b> <span style="color:#888">'
                        f'{when(e, "%H:%M")}</span><br>{html.escape(e["text"]).replace(chr(10), "<br>")}</p>')
        self.text.setHtml("".join(rows))

    def _copy(self) -> None:
        if self.current:
            subprocess.run(["wl-copy", "--", plain(self.current)], timeout=3)
            self.info.setText(tr("Copied", "Skopiowano"))

    def _trash(self) -> None:
        d = self.current
        if not d or QMessageBox.question(self, tr("Trash", "Kosz"), tr("Move this conversation to the trash?", "Przenieść tę rozmowę do kosza?")) != QMessageBox.StandardButton.Yes:
            return
        r = subprocess.run(["gio", "trash", d["path"]], capture_output=True, text=True)
        self.reload()
        if r.returncode:
            self.info.setText(tr("That did not work: ", "Nie udało się: ") + r.stderr.strip()[:120])
