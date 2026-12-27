"""Local notes: one folder per note with note.json and an optional image.jpg."""
from __future__ import annotations

import json
import os
import subprocess
import time

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
                             QPushButton, QVBoxLayout, QWidget)

from .lang import tr
from . import kwin
from .phrases import fold

DIR = os.path.expanduser("~/.local/share/elo_combo/notes")


class NoteError(Exception):
    pass


def save(text: str = "", image: QImage | None = None, app: str = "") -> str:
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    base = path = os.path.join(DIR, time.strftime("%Y%m%d-%H%M%S"))
    n = 1
    while os.path.exists(path):
        n += 1
        path = f"{base}-{n}"
    os.mkdir(path, 0o700)
    if image is not None and not image.save(os.path.join(path, "image.jpg"), "JPEG", 88):
        raise NoteError(tr("The picture could not be saved.", "Nie udało się zapisać obrazu."))
    _write(path, {"text": text, "app": app, "created": time.strftime("%Y-%m-%d %H:%M")})
    return path


def _write(path: str, data: dict) -> None:
    f = os.path.join(path, "note.json")
    with open(f + ".tmp", "w") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(f + ".tmp", f)


def load_all() -> list[dict]:
    """Newest first."""
    out = []
    try:
        names = sorted(os.listdir(DIR), reverse=True)
    except OSError:
        return []
    for name in names:
        path = os.path.join(DIR, name)
        try:
            with open(os.path.join(path, "note.json")) as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        img = os.path.join(path, "image.jpg")
        out.append({**d, "path": path, "image": img if os.path.exists(img) else ""})
    return out


def screenshot() -> QImage:
    """The monitor under the pointer."""
    path = os.path.join(kwin.RUNTIME_DIR, "note.png")
    subprocess.run(["spectacle", "-b", "-n", "-m", "-o", path + ".new.png"], capture_output=True, timeout=10)
    if os.path.exists(path + ".new.png"):
        os.replace(path + ".new.png", path)
        img = QImage(path)
        if not img.isNull():
            return img
    raise NoteError(tr("The screenshot could not be taken.", "Nie udało się zrobić zrzutu ekranu."))


def _wl(*args: str) -> bytes:
    return subprocess.run(["wl-paste", *args], capture_output=True, timeout=3).stdout


def from_clipboard(primary: bool = False) -> tuple[str, QImage | None]:
    """Text or image from the clipboard (or the current selection). Passwords and files are refused."""
    sel = ["-p"] if primary else []
    types = _wl(*sel, "-l").decode("utf-8", "replace").split("\n")
    if any("password" in t.lower() for t in types):
        raise NoteError(tr("The clipboard holds a password, so it is not saved.", "Schowek zawiera hasło, nie zapisuję go."))
    if any(t.startswith("text/uri-list") for t in types):
        raise NoteError(tr("The clipboard holds files, and a note takes text or a picture.",
                           "W schowku są pliki, a notatka przyjmuje tekst albo obraz."))
    if any(t.startswith("text/") or t in ("UTF8_STRING", "STRING") for t in types):
        text = _wl(*sel, "-n").decode("utf-8", "replace").strip()
        if text:
            return text, None
    kind = next((t for t in ("image/png", "image/jpeg") if t in types), "")
    if kind:
        img = QImage.fromData(_wl(*sel, "-t", kind))
        if not img.isNull():
            return "", img
    raise NoteError(tr("Nothing is selected.", "Nic nie jest zaznaczone.") if primary else tr("The clipboard is empty.", "Schowek jest pusty."))


def copy(note: dict) -> None:
    """An image note copies its image, a text note its text."""
    if note["image"]:
        with open(note["image"], "rb") as f:
            subprocess.run(["wl-copy", "-t", "image/jpeg"], stdin=f, timeout=3)
    else:
        subprocess.run(["wl-copy", "--", note.get("text", "")], timeout=3)


class NotesWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("elo_combo notes", "Notatki elo_combo"))
        self.resize(860, 560)
        root = QHBoxLayout(self)
        left, right = QVBoxLayout(), QVBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search the notes", "Szukaj w notatkach"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._fill)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.currentItemChanged.connect(self._show)
        new = QPushButton(tr("New note", "Nowa notatka"))
        new.clicked.connect(self._new)
        for w in (self.search, self.list, new):
            left.addWidget(w)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText(tr("Text or description", "Treść albo opis"))
        self.info = QLabel()
        self.info.setWordWrap(True)
        row = QHBoxLayout()
        self.buttons = []
        for label, fn in ((tr("Save", "Zapisz"), self._save), (tr("Copy", "Kopiuj"), self._copy), (tr("Move to trash", "Przenieś do kosza"), self._trash)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.buttons.append(b)
        right.addWidget(self.image)
        right.addWidget(self.text, 1)
        right.addWidget(self.info)
        right.addLayout(row)
        root.addLayout(left, 2)
        root.addLayout(right, 3)
        self.current: dict | None = None

    def open(self) -> None:
        self.reload()
        self.show()
        self.raise_()
        self.activateWindow()

    def reload(self, select: str = "") -> None:
        self.notes = load_all()
        self._fill(select=select)

    def _fill(self, _=None, select: str = "") -> None:
        q = fold(self.search.text())
        self.list.blockSignals(True)
        self.list.clear()
        for n in self.notes:
            if q and q not in fold(n.get("text", "") + " " + n.get("app", "")):
                continue
            first = (n.get("text", "").strip().split("\n")[0] or tr("Screenshot", "Zrzut ekranu"))[:70]
            it = QListWidgetItem(("🖼 " if n["image"] else "") + first + "\n" + n.get("created", ""))
            it.setData(Qt.ItemDataRole.UserRole, n)
            self.list.addItem(it)
            if n["path"] == select:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        if self.list.count() and self.list.currentRow() < 0:
            self.list.setCurrentRow(0)
        self._show(self.list.currentItem())

    def _show(self, item, _=None) -> None:
        n = self.current = item.data(Qt.ItemDataRole.UserRole) if item else None
        self.text.setPlainText(n.get("text", "") if n else "")
        self.info.setText(" · ".join(x for x in (n.get("created"), (n.get("app") or "")[:90]) if x) if n else tr("No notes", "Brak notatek"))
        pix = QPixmap(n["image"]) if n and n["image"] else QPixmap()
        self.image.setVisible(not pix.isNull())
        if not pix.isNull():
            self.image.setPixmap(pix.scaled(500, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
        for b in self.buttons:
            b.setEnabled(bool(n))
        self.text.setEnabled(bool(n))

    def _new(self) -> None:
        self.search.clear()
        self.reload(save(""))
        self.text.setFocus()

    def _save(self) -> None:
        n = self.current
        if n:
            _write(n["path"], {**{k: v for k, v in n.items() if k not in ("path", "image")}, "text": self.text.toPlainText()})
            self.reload(n["path"])
            self.info.setText(tr("Saved", "Zapisano"))

    def _copy(self) -> None:
        if self.current:
            copy(self.current)
            self.info.setText(tr("Copied the ", "Skopiowano ") + (tr("picture", "obraz") if self.current["image"] else tr("text", "tekst")))

    def _trash(self) -> None:
        n = self.current
        if not n or QMessageBox.question(self, tr("Trash", "Kosz"), tr("Move this note to the trash?", "Przenieść tę notatkę do kosza?")) != QMessageBox.StandardButton.Yes:
            return
        r = subprocess.run(["gio", "trash", n["path"]], capture_output=True, text=True)
        self.reload()
        if r.returncode:
            self.info.setText(tr("That did not work: ", "Nie udało się: ") + r.stderr.strip()[:120])
