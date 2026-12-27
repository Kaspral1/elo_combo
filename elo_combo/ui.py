"""The command bar: a dark capsule at the top of the screen."""
from __future__ import annotations

import html
import time

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QActionGroup, QColor, QPainter, QPainterPath, QPen, QKeyEvent
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QSlider, QTextBrowser, QVBoxLayout, QWidget)

from .lang import tr
from . import limits, usage

# until the claude command has said which models the account has
MODELS = [("claude-opus-5-6", "Opus 5.6", "claude"), ("sonnet", "Sonnet", "claude"), ("haiku", "Haiku", "claude"),
          ("claude-opus-5-5", "Opus 5.5", "claude_old")]
GROUPS = [("claude", ""), ("claude_old", tr("Older Claude", "Starsze Claude")), ("codex", "Codex"),
          ("ollama", tr("Local (Ollama)", "Lokalne (Ollama)"))]

HISTORY_MAX = 200
MIN_OPACITY = 40  # percent; below this white text is hard to read on a bright window
PLACES = [(tr("Top left", "Góra, po lewej"), 0.0, "top"), (tr("Top centre", "Góra, na środku"), 0.5, "top"), (tr("Top right", "Góra, po prawej"), 1.0, "top"),
          (tr("Bottom left", "Dół, po lewej"), 0.0, "bottom"), (tr("Bottom centre", "Dół, na środku"), 0.5, "bottom"), (tr("Bottom right", "Dół, po prawej"), 1.0, "bottom")]
LISTENING = tr("🎙 Listening…  (Ctrl ends, Esc cancels)", "🎙 Słucham…  (Ctrl kończy, Esc anuluje)")
CHECK_STEPS = [0, 2, 3, 5, 8, 10, 15, 20, 30, 45, 60, 90, 120]  # seconds between looks at the screen; 0: automatic

STYLE = """
QWidget#bar { color: #eaeaea; font-size: 14px; }
QLineEdit { background: transparent; border: none; color: #f2f2f2; font-size: 15px; padding: 6px 4px;
            selection-background-color: #ff8a3d; }
QLabel#status { color: #ffb27a; font-size: 12px; }
QLabel#grip { color: #8e8e93; font-size: 16px; padding: 4px 2px; }
QLabel#grip:hover { color: #fff; }
QLabel#usage { color: #8e8e93; font-size: 11px; }
QLabel#msg { color: #e6e6e6; font-size: 13px; padding: 2px 2px; }
QLabel#msg[kind="error"] { color: #ff7a7a; }
QLabel#msg[kind="info"] { color: #9a9a9a; }
QPushButton { background: #2c2c2e; color: #eee; border: 1px solid #3a3a3c; border-radius: 10px; padding: 5px 12px; }
QPushButton:hover { background: #3a3a3c; }
QPushButton#stop { background: #c8372d; border: none; color: white; font-weight: 600; }
QPushButton#ok { background: #ff8a3d; border: none; color: #1a1a1a; font-weight: 600; }
QPushButton#ready { background: #ff8a3d; border: none; color: #1a1a1a; font-weight: 600; padding: 3px 10px; font-size: 12px; border-radius: 9px; }
QPushButton#web { padding: 3px 9px; font-size: 12px; border-radius: 9px; }
QPushButton#web:checked { background: #2f6fde; border-color: #2f6fde; color: white; }
QPushButton#x { background: transparent; border: none; color: #888; padding: 2px 6px; font-size: 15px; }
QPushButton#x:hover { color: #fff; }
QPushButton#small { background: transparent; border: none; color: #9a9a9a; padding: 1px 6px; font-size: 11px; }
QPushButton#small:hover { color: #fff; }
QSlider::groove:horizontal { height: 4px; background: #3a3a3c; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #ff8a3d; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: #eaeaea; }
QTextBrowser { background: #1f1f21; color: #e6e6e6; border: 1px solid #333336; border-radius: 10px; font-size: 13px; }
QPushButton#model { padding: 3px 9px; font-size: 12px; border-radius: 9px; }
QPushButton#model:disabled { color: #8e8e93; }
QPushButton#model::menu-indicator { image: none; width: 0; }
QMenu { background: #2c2c2e; color: #eee; border: 1px solid #48484a; padding: 4px; font-size: 13px; }
QMenu::item { padding: 5px 14px 5px 26px; border-radius: 6px; }
QMenu::item:selected { background: #ff8a3d; color: #1a1a1a; }
QMenu::indicator { width: 12px; height: 12px; left: 7px; }
QMenu::separator { height: 1px; background: #48484a; margin: 4px 6px; }
"""

# added when the background lets much of the window behind through: grey text would be lost there
CLEAR = """
QLabel#usage, QLabel#grip, QLabel#msg, QLabel#msg[kind="info"], QPushButton#x, QPushButton#small { color: #ffffff; }
QLabel#status { color: #ffd9bd; }
QLineEdit { color: #ffffff; placeholder-text-color: #f0f0f0; }
"""


class _Input(QLineEdit):
    escape = pyqtSignal()
    pasted = pyqtSignal()

    def paste(self) -> None:
        super().paste()
        self.pasted.emit()

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.escape.emit()
            return
        # dictation apps (e.g. Handy) and terminals paste with Ctrl+Shift+V; QLineEdit ignores it
        mods = e.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        if e.key() == Qt.Key.Key_V and mods == (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
            self.paste()
            return
        if (e.key() == Qt.Key.Key_V and mods == Qt.KeyboardModifier.ControlModifier) or \
           (e.key() == Qt.Key.Key_Insert and mods == Qt.KeyboardModifier.ShiftModifier):
            self.paste()
            return
        super().keyPressEvent(e)


class ModelButton(QPushButton):
    """The chosen model, only as wide as its name, with a menu of all models."""
    chosen = pyqtSignal(str)
    WIDTH = 120       # a longer name is cut in the bar
    MENU_WIDTH = 260  # and in the menu

    def __init__(self, current: str, models):
        super().__init__()
        self.setObjectName("model")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._menu = QMenu(self)
        self._menu.setToolTipsVisible(True)
        self.setMenu(self._menu)
        self.current = current
        self.fill(models)

    def _cut(self, text: str, width: int) -> str:
        return self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, width)

    def fill(self, models) -> None:
        self._models = list(models)
        if not any(g.startswith("claude") for _, _, g in self._models):
            self._models = MODELS + self._models
        if all(k != self.current for k, _, _ in self._models):  # chosen earlier, but its provider has not answered (yet)
            kind = limits.provider(self.current)
            self._models.append((self.current, self.current.split(":", 1)[-1].split("/")[-1], kind))
        self._menu.clear()
        self._group = QActionGroup(self)
        for group, title in GROUPS:
            rows = [m for m in self._models if m[2] == group]
            if not rows:
                continue
            menu = self._menu.addMenu(title) if title else self._menu
            menu.setToolTipsVisible(True)
            for key, label, _ in rows:
                a = menu.addAction(self._cut(label, self.MENU_WIDTH).replace("&", "&&"))
                a.setToolTip(label)
                a.setCheckable(True)
                a.setChecked(key == self.current)
                self._group.addAction(a)
                a.triggered.connect(lambda _, k=key: self._choose(k))
            if not title:
                self._menu.addSeparator()
        self._show()

    def _choose(self, key: str) -> None:
        if key != self.current:
            self.current = key
            self._show()
            self.chosen.emit(key)

    def _show(self) -> None:
        label = next(l for k, l, _ in self._models if k == self.current)
        self.setText(self._cut(label, self.WIDTH).replace("&", "&&") + " ▾")
        who = {"claude": "Claude (Anthropic)", "codex": "Codex (OpenAI)", "ollama": tr("Ollama, on this computer", "Ollama, na tym komputerze")}
        self.setToolTip(f"{label}\n{who[limits.provider(self.current)]}")


class LimitRing(QWidget):
    """Two rings: how much of the 5 hour limit (outer) and of the weekly one (inner) is used."""
    clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.found: dict = {}

    @staticmethod
    def color(percent: int) -> str:
        return "#ff453a" if percent >= 90 else "#ffd60a" if percent >= 75 else "#ff8a3d"

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for slot, inset in (("five", 1.5), ("week", 6.0)):
            e = self.found.get(slot)
            if not e:
                continue
            r = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
            p.setPen(QPen(QColor("#48484a"), 2.6))
            p.drawEllipse(r)
            if e["percent"]:
                p.setPen(QPen(QColor(self.color(e["percent"])), 2.6, cap=Qt.PenCapStyle.RoundCap))
                p.drawArc(r, 90 * 16, -round(max(3, e["percent"]) * 3.6 * 16))

    def mouseReleaseEvent(self, e) -> None:
        self.clicked.emit()


class Bar(QWidget):
    submitted = pyqtSignal(str)
    stop_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    quiet_clicked = pyqtSignal()
    all_history = pyqtSignal()
    settings_clicked = pyqtSignal()
    drag_started = pyqtSignal()
    place_chosen = pyqtSignal(dict)
    resized = pyqtSignal()
    ready_clicked = pyqtSignal()  # what the agent waits for is ready
    answered = pyqtSignal(str)  # no | yes | once | always
    model_changed = pyqtSignal(str)
    hidden_by_user = pyqtSignal()
    voice_cancel = pyqtSignal()
    voice_lost = pyqtSignal()  # no transcript came
    copy_requested = pyqtSignal(str)
    resume_clicked = pyqtSignal(bool)  # True: go on with the unfinished task, False: forget it
    check_changed = pyqtSignal(int)  # seconds
    limits_clicked = pyqtSignal()

    def __init__(self, model: str, models=(), check_s: int = 2, opacity: int = 95):
        # A normal window, not Qt.Tool: KWin skips utility windows when it hands focus back
        # (e.g. after wl-copy), and Handy's paste would land in the previous app.
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("bar")
        self.setWindowTitle("elo_combo")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(700)
        self._alpha = 0
        self.set_opacity(opacity)
        self._press = None  # where the mouse went down on the grip or the background
        self._dragging = False
        self._busy = False
        self._esc_armed = False
        self._confirm_pending = False
        self._ask_kind = "confirm"
        self.voice_state = ""  # "" | "listening" | "transcribing"
        self._paused = False
        self._hold = ""  # why the next transcript should wait for Enter
        self._voice_timer = QTimer(self)
        self._voice_timer.setSingleShot(True)
        self._voice_timer.timeout.connect(self._voice_timeout)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 10, 14, 10)
        root.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.grip = QLabel("⠿")
        self.grip.setObjectName("grip")
        self.grip.setCursor(Qt.CursorShape.SizeAllCursor)
        self.grip.setToolTip(tr("Drag to move the bar. Click to choose a place.", "Przeciągnij, żeby przesunąć pasek. Kliknij, żeby wybrać miejsce."))
        row.addWidget(self.grip)
        self.dot = QLabel("●")
        self.dot.setStyleSheet("color:#ff8a3d; font-size: 14px;")
        row.addWidget(self.dot)
        self.input = _Input()
        self.input.setPlaceholderText(tr("What should I do?  (Enter sends, Esc hides)", "Co mam zrobić?  (Enter wysyła, Esc chowa)"))
        self.input.returnPressed.connect(self._on_return)
        self.input.escape.connect(self._on_escape)
        self.input.pasted.connect(self._on_pasted)
        row.addWidget(self.input, 1)
        self.model = ModelButton(model, models)
        self.model.chosen.connect(self.model_changed.emit)
        row.addWidget(self.model)
        self.web_btn = QPushButton(tr("Background", "W tle"))
        self.web_btn.setObjectName("web")
        self.web_btn.setCheckable(True)
        self.web_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.web_btn.setToolTip(tr("On: requests run in a separate background browser, without your mouse and keyboard",
                                   "Włączone: polecenia wykonuje osobna przeglądarka w tle, bez Twojej myszy i klawiatury"))
        row.addWidget(self.web_btn)
        self.quiet_btn = QPushButton(tr("Silence", "Ucisz"))
        self.quiet_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.quiet_btn.setToolTip(tr("Stop reading this reply. The task goes on, and the next reply will be read again.",
                                     "Przerwij czytanie tej odpowiedzi. Zadanie trwa dalej, następna odpowiedź znowu będzie czytana."))
        self.quiet_btn.clicked.connect(self.quiet_clicked.emit)
        self.quiet_btn.hide()
        row.addWidget(self.quiet_btn)
        self.pause_btn = QPushButton(tr("Pause", "Pauza"))
        self.pause_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pause_btn.setToolTip(tr("Pause the agent and take the mouse back. Continue goes on from the same place, without starting over.",
                                     "Wstrzymaj agenta i oddaj mysz. Dalej rusza od tego samego miejsca, bez zaczynania od nowa."))
        self.pause_btn.clicked.connect(self.pause_clicked.emit)
        self.pause_btn.hide()
        row.addWidget(self.pause_btn)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.clicked.connect(self.stop_clicked.emit)
        self.stop_btn.hide()
        row.addWidget(self.stop_btn)
        gear = QPushButton("⚙")
        gear.setObjectName("x")
        gear.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        gear.setToolTip(tr("Settings", "Ustawienia"))
        gear.clicked.connect(lambda: self.settings_clicked.emit())
        row.addWidget(gear)
        close = QPushButton("✕")
        close.setObjectName("x")
        close.setToolTip(tr("Hide the bar (the task goes on)", "Schowaj pasek (zadanie trwa dalej)"))
        close.clicked.connect(self._hide_by_user)
        row.addWidget(close)
        root.addLayout(row)

        self.status = QLabel("")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        self.status.hide()
        root.addWidget(self.status)

        self.usage = QLabel("")
        self.usage.setObjectName("usage")
        info = QHBoxLayout()
        info.setSpacing(2)
        info.addWidget(self.usage, 1)
        self.copy_btn = QPushButton(tr("Copy reply", "Kopiuj odpowiedź"))
        self.copy_btn.clicked.connect(lambda: self.copy_requested.emit(self.last_reply()))
        self.history_btn = QPushButton(tr("History", "Historia"))
        self.history_btn.clicked.connect(self.toggle_history)
        self.all_btn = QPushButton(tr("All conversations", "Wszystkie rozmowy"))
        self.all_btn.clicked.connect(self.all_history.emit)
        for b in (self.copy_btn, self.all_btn, self.history_btn):
            b.setObjectName("small")
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.hide()
            info.addWidget(b)
        root.addLayout(info)
        self.show_usage(usage.empty())

        pace = QHBoxLayout()
        pace.setSpacing(8)
        tip = (tr("The longest wait before the model looks at the screen again. Works at once, also during a task.\nShorter: faster work, but more tokens. Longer: for example when generating pictures.\nIf the screen changes and settles sooner, the model does not wait to the end. Auto: the model chooses the time.",
                  "Najdłuższy czas czekania, zanim model znowu spojrzy na ekran. Działa od razu, także w trakcie zadania.\n"
               "Krócej: szybsza praca, ale więcej tokenów. Dłużej: na przykład przy generowaniu zdjęć.\n"
               "Gdy ekran zmieni się i uspokoi wcześniej, model nie czeka do końca. Auto: czas wybiera model."))
        self.check = QSlider(Qt.Orientation.Horizontal)
        self.check.setRange(0, len(CHECK_STEPS) - 1)
        self.check.setPageStep(1)
        self.check.setFixedWidth(190)
        self.check.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.check_label = QLabel("")
        for w in (QLabel(tr("Check the screen every", "Sprawdzaj ekran co")), self.check, self.check_label):
            if w is not self.check:
                w.setObjectName("usage")
            w.setToolTip(tip)
            pace.addWidget(w)
        pace.addStretch(1)
        self.ready_btn = QPushButton(tr("Ready now", "Już gotowe"))
        self.ready_btn.setObjectName("ready")
        self.ready_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ready_btn.setToolTip(tr("End the wait: the agent looks at the screen at once and goes on",
                                     "Zakończ czekanie: agent od razu spojrzy na ekran i zacznie działać dalej"))
        self.ready_btn.clicked.connect(lambda: self.ready_clicked.emit())
        self.ready_btn.hide()
        pace.addWidget(self.ready_btn)
        self.ring = LimitRing()
        self.ring_label = QLabel("")
        self.ring_label.setObjectName("usage")
        for w in (self.ring, self.ring_label):
            w.hide()
            pace.addWidget(w)
        self.ring.clicked.connect(self.limits_clicked.emit)
        root.addLayout(pace)
        self.set_check(check_s)
        self.check.valueChanged.connect(self._on_check)

        self.msg = QLabel("")
        self.msg.setObjectName("msg")
        self.msg.setWordWrap(True)
        self.msg.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.msg.hide()
        root.addWidget(self.msg)

        self.history: list[tuple[str, str, str]] = []  # (time, kind, text)
        self.history_view = QTextBrowser()
        self.history_view.setFixedHeight(280)
        self.history_view.hide()
        root.addWidget(self.history_view)

        self.resume_row = QWidget()
        rr = QHBoxLayout(self.resume_row)
        rr.setContentsMargins(0, 0, 0, 0)
        self.resume_label = QLabel("")
        self.resume_label.setObjectName("status")
        rr.addWidget(self.resume_label, 1)
        for label, yes in ((tr("Resume", "Wznów"), True), (tr("Discard", "Odrzuć"), False)):
            b = QPushButton(label)
            b.setObjectName("ok" if yes else "")
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _, y=yes: self.resume_clicked.emit(y))
            rr.addWidget(b)
        self.resume_row.hide()
        root.addWidget(self.resume_row)

        self.confirm_row = QWidget()
        cr = QHBoxLayout(self.confirm_row)
        cr.setContentsMargins(0, 0, 0, 0)
        cr.addStretch(1)
        self._answers = {}
        for what, label in (("no", tr("Cancel", "Anuluj")), ("yes", tr("Continue", "Kontynuuj")), ("once", tr("Only in this task", "Tylko w tym zadaniu")), ("always", tr("Always", "Zawsze"))):
            b = QPushButton(label)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _, w=what: self._answer(w))
            if what in ("yes", "once"):
                b.setObjectName("ok")
            cr.addWidget(b)
            self._answers[what] = b
        self.confirm_row.hide()
        root.addWidget(self.confirm_row)

        self._msg_timer = QTimer(self)
        self._msg_timer.setSingleShot(True)
        self._msg_timer.timeout.connect(self._fade_msg)
        self.adjustSize()

    # ---- moving the bar ----
    def mousePressEvent(self, e) -> None:
        self._press = e.position() if e.button() == Qt.MouseButton.LeftButton else None

    def mouseMoveEvent(self, e) -> None:
        if self._press is None or (e.position() - self._press).manhattanLength() < QApplication.startDragDistance():
            return
        self._press = None
        self._dragging = True
        self.setFixedHeight(self.height())  # a window that cannot be resized is not tiled at the edges of the screen
        self.repaint()  # KWin learns the limits with the next frame
        if self.windowHandle() is not None and self.windowHandle().startSystemMove():  # Wayland: only KWin can move it
            self.drag_started.emit()
        else:
            self.end_drag()

    def mouseReleaseEvent(self, e) -> None:
        if self._press is not None and self.grip.geometry().contains(self._press.toPoint()):
            self._places_menu().popup(self.grip.mapToGlobal(self.grip.rect().bottomLeft()))
        self._press = None

    def end_drag(self) -> None:
        self._dragging = False
        self.setMinimumHeight(0)
        self.setMaximumHeight(16777215)
        self.adjustSize()

    def _places_menu(self) -> QMenu:
        self._menu = QMenu(self)
        for label, x, edge in PLACES:
            pos = {"x": x, "edge": edge, "gap": 12 if edge == "top" else 60}  # 60: above the panel
            self._menu.addAction(label).triggered.connect(lambda _, p=pos: self.place_chosen.emit(p))
        return self._menu

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if e.oldSize().height() != e.size().height():
            self.resized.emit()

    # ---- painting ----
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        r = self.rect().adjusted(1, 1, -1, -1)
        path.addRoundedRect(r.toRectF(), 22, 22)
        p.fillPath(path, QColor(22, 22, 24, self._alpha))
        p.setPen(QColor(255, 255, 255, 28))
        p.drawPath(path)

    def set_models(self, models) -> None:
        self.model.fill(models)

    def set_opacity(self, percent: int) -> None:
        """Only the background: the text and the buttons stay readable."""
        percent = max(MIN_OPACITY, min(100, int(percent)))
        self._alpha = round(percent * 2.55)
        style = STYLE + (CLEAR if percent < 80 else "")
        if style != self.styleSheet():
            self.setStyleSheet(style)
        self.update()

    def set_limits(self, found: dict | None, key: str = "") -> None:
        """What limits.read found; None: nothing known."""
        shown = bool(found and (found["five"] or found["week"]))
        self.ring.found = found if shown else {}
        for w in (self.ring, self.ring_label):
            w.setVisible(shown)
        if shown:
            names = (("five", tr("5 h", "5 godz.")), ("week", tr("week", "tydzień")))
            self.ring_label.setText(" · ".join(
                f'{name} <span style="color:#ffffff; font-weight:{700 if found[s]["percent"] >= 75 else 400}">{found[s]["percent"]}%</span>' for s, name in names if found[s]))
            for w in (self.ring, self.ring_label):
                w.setToolTip(limits.details(found, key))
        self.ring.update()

    def set_check(self, seconds: int) -> None:
        """Move the slider to the nearest step."""
        i = 0 if seconds <= 0 else min(range(1, len(CHECK_STEPS)), key=lambda k: abs(CHECK_STEPS[k] - seconds))
        self.check.setValue(i)
        self.check_label.setText(f"{CHECK_STEPS[i]} s" if i else "auto")

    def _on_check(self, i: int) -> None:
        self.check_label.setText(f"{CHECK_STEPS[i]} s" if i else "auto")
        self.check_changed.emit(CHECK_STEPS[i])

    # ---- history ----
    def add_history(self, kind: str, text: str) -> None:
        self.history.append((time.strftime("%H:%M"), kind, text))
        del self.history[:-HISTORY_MAX]
        self.history_btn.show()
        self.copy_btn.setVisible(bool(self.last_reply()))
        if self.history_view.isVisible():
            self._render_history()

    def last_reply(self) -> str:
        return next((t for _, k, t in reversed(self.history) if k == "say"), "")

    def clear_history(self) -> None:
        self.history.clear()
        for w in (self.history_view, self.all_btn, self.history_btn, self.copy_btn, self.msg):
            w.hide()
        self.adjustSize()

    def toggle_history(self) -> None:
        show = not self.history_view.isVisible()
        self.history_btn.setText(tr("Collapse", "Zwiń") if show else tr("History", "Historia"))
        if show:
            self._render_history()
        self.history_view.setVisible(show)
        self.all_btn.setVisible(show)
        self.adjustSize()

    def _render_history(self) -> None:
        look = {"user": (tr("You", "Ty"), "#ff8a3d"), "say": ("elo_combo", "#4cd964"), "error": (tr("Error", "Błąd"), "#ff7a7a"),
                "confirm": (tr("Question", "Pytanie"), "#ffd60a")}
        self.history_view.setHtml("".join(
            f'<p style="margin:4px"><span style="color:{look[k][1]}">{look[k][0]}</span> '
            f'<span style="color:#777">{t}</span><br>{html.escape(x).replace(chr(10), "<br>")}</p>'
            for t, k, x in self.history))
        bar = self.history_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    # ---- state from the agent ----
    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.stop_btn.setVisible(busy)
        self.pause_btn.setVisible(busy)
        self.set_paused(self._paused and busy)
        self.model.setEnabled(not busy)
        self.input.setPlaceholderText(tr("Add to the task…", "Dodaj do zadania…") if busy else tr("What should I do?  (Enter sends, Esc hides)",
                                                                          "Co mam zrobić?  (Enter wysyła, Esc chowa)"))
        self.dot.setStyleSheet(f"color:{'#ff8a3d' if not busy else '#4cd964'}; font-size: 14px;")
        if not busy:
            QTimer.singleShot(4000, lambda: (not self._busy) and self.status.hide() or self.adjustSize())
        self.adjustSize()

    def set_paused(self, paused: bool) -> None:
        self._paused = paused
        self.pause_btn.setText(tr("Continue", "Dalej") if paused else tr("Pause", "Pauza"))
        self.pause_btn.setObjectName("ok" if paused else "")
        self.pause_btn.style().unpolish(self.pause_btn)
        self.pause_btn.style().polish(self.pause_btn)
        if self._busy:
            self.dot.setStyleSheet(f"color:{'#ffd60a' if paused else '#4cd964'}; font-size: 14px;")

    def set_speaking(self, speaking: bool) -> None:
        self.quiet_btn.setVisible(speaking)
        self.adjustSize()

    def set_waiting(self, waiting: bool) -> None:
        self.ready_btn.setVisible(waiting)
        self.adjustSize()

    def set_status(self, text: str) -> None:
        self.status.setText(text)
        self.status.show()
        self.adjustSize()

    def show_usage(self, task: dict) -> None:
        by_model = usage.today()
        self.usage.setText(usage.line(task, usage.total(by_model)))
        self.usage.setToolTip(usage.details(by_model))

    def show_message(self, kind: str, text: str) -> None:
        if kind in ("say", "error"):
            self.add_history(kind, text)
        self._show_msg(kind, text)

    def _show_msg(self, kind: str, text: str) -> None:
        if kind == "info" and self.msg.isVisible() and self.msg.property("kind") in ("say", "error"):
            return  # don't hide a real answer behind a progress note
        self.msg.setProperty("kind", kind)
        self.msg.style().unpolish(self.msg)
        self.msg.style().polish(self.msg)
        self.msg.setText(text)
        self.msg.show()
        self.adjustSize()
        if kind == "info":
            self._msg_timer.start(5000)
        else:
            self._msg_timer.start(max(10000, min(40000, len(text) * 120)))

    def offer_resume(self, instruction: str) -> None:
        """Empty: nothing to resume."""
        text = tr("Unfinished task: ", "Niedokończone zadanie: ") + " ".join(instruction.split())
        self.resume_label.setText(self.resume_label.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, 440))
        self.resume_label.setToolTip(html.escape(instruction))
        self.resume_row.setVisible(bool(instruction))
        self.adjustSize()

    def ask(self, question: str, kind: str) -> None:
        self._confirm_pending = True
        self._ask_kind = kind
        for what, b in self._answers.items():
            b.setVisible(what in {"confirm": ("no", "yes"), "access": ("no", "once", "always"),
                                  "access_once": ("no", "once")}[kind])
        self._answers["no"].setText(tr("Cancel", "Anuluj") if kind == "confirm" else tr("Don't allow", "Nie pozwalaj"))
        self._msg_timer.stop()
        self.add_history("confirm", question)
        self._show_msg("say", "⚠ " + question)
        self._msg_timer.stop()
        self.confirm_row.show()
        if not self.isVisible():
            self.show()
        self.adjustSize()

    def close_ask(self) -> None:
        self._confirm_pending = False
        self.confirm_row.hide()
        self.msg.hide()
        self.adjustSize()

    def _answer(self, what: str) -> None:
        if self._confirm_pending:
            self.close_ask()
            self.answered.emit(what)

    def _fade_msg(self) -> None:
        if self._confirm_pending or self.underMouse() or self.input.hasFocus() and self.msg.property("kind") == "say":
            self._msg_timer.start(4000)
            return
        self.msg.hide()
        self.adjustSize()

    # ---- input ----
    def _on_return(self) -> None:
        text = self.input.text().strip()
        if self._confirm_pending:
            if not text:
                if self._ask_kind == "confirm":  # a permission needs a deliberate click
                    self._answer("yes")
                return
            self._answer("no")
        if not text:
            return
        self.input.clear()
        self.msg.hide()  # the previous answer stays in the history
        self.add_history("user", text)
        self.submitted.emit(text)

    # ---- dictation (Handy pastes the transcript into the focused bar) ----
    def start_voice(self, limit_s: int = 120) -> None:
        self.voice_state = "listening"
        self._hold = ""
        self.input.clear()
        self.input.setPlaceholderText(LISTENING)
        self.dot.setStyleSheet("color:#ff3b30; font-size: 14px;")
        self._voice_timer.stop()
        if limit_s:
            self._voice_timer.start(limit_s * 1000)

    def voice_left(self, seconds: float | None, silence: bool) -> None:
        """A countdown before the microphone goes off by itself. None: plenty of time."""
        if self.voice_state == "listening":
            self.input.setPlaceholderText(LISTENING if seconds is None else
                                          tr(f"🎙 {'Silence' if silence else 'Long recording'}, the microphone goes off in {max(0, round(seconds))} s",
                                             f"🎙 {'Cisza' if silence else 'Długie nagranie'}, wyłączę mikrofon za {max(0, round(seconds))} s"))

    def hold_voice(self, why: str) -> None:
        """The transcript will wait in the bar instead of being sent."""
        self._hold = why

    def stop_voice(self) -> None:
        self.voice_state = "transcribing"
        self.input.setPlaceholderText(tr("Transcribing…", "Przepisuję…"))
        self._voice_timer.start(300000)

    def end_voice(self) -> None:
        self.voice_state = ""
        self._voice_timer.stop()
        self.set_busy(self._busy)

    def _voice_timeout(self) -> None:
        import sys
        print(time.strftime("%H:%M:%S"), "VOICE timeout state=%r" % self.voice_state, file=sys.stderr, flush=True)
        if self.voice_state:
            self.end_voice()
            self.show_message("error", tr("No text came from Handy.", "Nie dostałem tekstu z Handy."))
            self.voice_lost.emit()

    def _on_pasted(self) -> None:
        import sys
        print(time.strftime("%H:%M:%S"), "VOICE pasted state=%r text=%r" % (self.voice_state, self.input.text()[:60]),
              file=sys.stderr, flush=True)
        if not self.voice_state:
            return
        # Handy may paste in pieces; send once the text stops changing
        QTimer.singleShot(400, self._submit_voice)

    def submit_voice_text(self, text: str) -> None:
        if self.voice_state != "transcribing" or not text.strip():
            return
        self.input.setText(text.strip())
        self._submit_voice()

    def _submit_voice(self) -> None:
        if not self.voice_state or not self.input.text().strip():
            return
        self.end_voice()
        if self._hold:
            self._show_msg("say", self._hold + tr(" The text is waiting in the bar. Enter sends it to the agent.",
                                                  " Tekst czeka w pasku. Enter wyśle go do agenta.")
                           + (tr(" The task is on hold until then; Continue goes on without this text.",
                                 " Zadanie stoi do tego czasu; Dalej rusza bez tego tekstu.") if self._paused else ""))
            self._hold = ""
            return
        self._on_return()

    def _on_escape(self) -> None:
        if self.voice_state:
            self.end_voice()
            self.voice_cancel.emit()
            return
        if self._confirm_pending:
            self._answer("no")
        elif self.input.text():
            self.input.clear()
        elif self._busy:
            if self._esc_armed:
                self.stop_clicked.emit()
                self._esc_armed = False
            else:
                self._esc_armed = True
                self.set_status(tr("Esc once more to stop", "Esc jeszcze raz, żeby zatrzymać"))
                QTimer.singleShot(1200, lambda: setattr(self, "_esc_armed", False))
        else:
            self._hide_by_user()

    def _hide_by_user(self) -> None:
        self.hide()
        self.hidden_by_user.emit()

    def focus_input(self) -> None:
        self.raise_()
        self.activateWindow()
        self.input.setFocus()
