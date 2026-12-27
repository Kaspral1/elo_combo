"""Settings window: how the agent works, app permissions and the schedule of macros.

Changes are kept in `draft` until the user clicks Apply. Only the schedule is saved at once, with its own buttons.
"""
from __future__ import annotations

import datetime as dt
import threading

from PyQt6.QtCore import Qt, QTime, pyqtSignal
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QKeySequenceEdit, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QSlider, QTabWidget, QTableWidget,
                             QTableWidgetItem, QTimeEdit, QVBoxLayout, QWidget)

from .lang import tr
from . import access, apikey, desktop, kwin, lang, macros, providers, schedule, speech, ui

COFFEE = "https://buymeacoffee.com/kaspral"  # the same link as in .github/FUNDING.yml
LANGUAGES = [("auto", tr("The language of the system", "Język systemu")), ("en", "English"), ("pl", "Polski")]
STEPS = [(40, tr("40 steps", "40 kroków")), (80, tr("80 steps", "80 kroków")), (150, tr("150 steps", "150 kroków")), (300, tr("300 steps", "300 kroków")), (0, tr("No limit", "Bez ograniczeń"))]
EFFORT = [("low", tr("Short (fastest, fewest tokens)", "Krótkie (najszybciej, najmniej tokenów)")), ("medium", tr("Medium", "Średnie")), ("high", tr("Long (most careful)", "Długie (najdokładniej)"))]
SHOTS = [("auto", tr("Automatically, when needed", "Automatycznie, gdy są potrzebne")), ("always", tr("Always (more tokens)", "Zawsze (więcej tokenów)")), ("never", tr("Never", "Nigdy"))]
SHOT_WIDTH = [(800, tr("Small, 800 px (fewest tokens)", "Mały, 800 px (najmniej tokenów)")), (1120, tr("Medium, 1120 px", "Średni, 1120 px")), (1568, tr("Large, 1568 px", "Duży, 1568 px"))]
LOGIN = [("account", tr("Claude account (the claude program)", "Konto Claude (program claude)")), ("key", tr("My own API key", "Własny klucz API"))]
PROVIDERS = [("claude", "Claude (Anthropic)", "https://code.claude.com/docs/en/setup"), ("codex", "Codex (OpenAI)", "https://developers.openai.com/codex/cli"),
             ("ollama", tr("Ollama: free models on this computer", "Ollama: darmowe modele na tym komputerze"), "https://ollama.com/download")]
QUIET = [(1, "1 s"), (2, "2 s"), (3, "3 s"), (5, "5 s"), (10, "10 s")]
SILENCE = [(15, "15 s"), (30, "30 s"), (60, "1 min"), (120, "2 min"), (300, "5 min")]


class SettingsWindow(QWidget):
    changed = pyqtSignal()        # permissions
    prefs_changed = pyqtSignal()  # everything else
    opacity_preview = pyqtSignal(int)
    open_file = pyqtSignal()
    _apps = pyqtSignal(list)
    _voice_problem = pyqtSignal(str)
    _found = pyqtSignal(int, object, object)  # number of the check, providers.status, providers.discover

    def __init__(self, cfg: dict, by_user=lambda: True):
        super().__init__()
        self.cfg = cfg
        self._by_user = by_user  # False: the agent's own click may have pressed this
        self.setWindowTitle(tr("elo_combo settings", "Ustawienia elo_combo"))
        self.resize(600, 560)
        self.tabs = QTabWidget()
        # config key: new value. Also "access.mode", "access.terminals", "access.add", "access.remove" and "autostart"
        self.draft: dict = {}
        self._choices: dict[str, tuple[QComboBox, list]] = {}
        self._switches: dict[str, QCheckBox] = {}
        self.tabs.addTab(self._general_tab(), tr("General", "Ogólne"))
        self.tabs.addTab(self._models_tab(), tr("Models", "Modele"))
        self.tabs.addTab(self._access_tab(), tr("App access", "Dostęp do aplikacji"))
        self.tabs.addTab(self._schedule_tab(), tr("Schedule", "Harmonogram"))
        self.tabs.addTab(self._commands_tab(), tr("Commands", "Komendy"))
        self.tabs.addTab(self._voice_tab(), tr("Voice and shortcuts", "Głos i skróty"))
        self.tabs.addTab(self._look_tab(), tr("Appearance", "Wygląd"))
        self.resize(max(600, self.tabs.tabBar().sizeHint().width() + 60), 560)  # all tabs in view
        root = QVBoxLayout(self)
        root.addWidget(self.tabs)
        self.state = QLabel("")
        self.state.setWordWrap(True)
        about = QHBoxLayout()
        about.addWidget(self.state, 1)
        self.coffee = QLabel(f'<a href="{COFFEE}">{tr("☕ Buy me a coffee", "☕ Postaw mi kawę")}</a>')
        self.coffee.setOpenExternalLinks(True)
        self.coffee.setToolTip(COFFEE)
        about.addWidget(self.coffee, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(about)
        row = QHBoxLayout()
        f = QPushButton(tr("Other settings (file)", "Pozostałe ustawienia (plik)"))
        f.clicked.connect(self.open_file.emit)
        close = QPushButton(tr("Close", "Zamknij"))
        close.clicked.connect(self.close)
        self.undo = QPushButton(tr("Undo changes", "Cofnij zmiany"))
        self.undo.clicked.connect(self.discard)
        self.apply_btn = QPushButton(tr("Apply", "Zastosuj"))
        self.apply_btn.clicked.connect(self.apply)
        row.addWidget(f)
        row.addStretch(1)
        row.addWidget(self.undo)
        row.addWidget(self.apply_btn)
        row.addWidget(close)
        root.addLayout(row)
        self._apps.connect(self._fill_running)
        self._voice_problem.connect(lambda t: self._mark(t, bad=True))
        self._found.connect(self._fill_models)
        self._mark()

    def open(self, tab: int = 0) -> None:
        self.reload()
        self.tabs.setCurrentIndex(tab)
        self.show()
        self.raise_()
        self.activateWindow()
        threading.Thread(target=self._find_running, daemon=True).start()
        self._check_models()

    def closeEvent(self, e) -> None:
        self.setFocus()  # ends typing in a field, so that it counts
        if self.draft:
            q = QMessageBox(QMessageBox.Icon.Question, self.windowTitle(), tr("Save the changes?", "Zapisać zmiany?"), parent=self)
            save = q.addButton(tr("Save", "Zapisz"), QMessageBox.ButtonRole.AcceptRole)
            drop = q.addButton(tr("Don't save", "Nie zapisuj"), QMessageBox.ButtonRole.DestructiveRole)
            stay = q.addButton(tr("Cancel", "Anuluj"), QMessageBox.ButtonRole.RejectRole)
            q.setDefaultButton(save)
            q.setEscapeButton(stay)
            q.exec()
            if q.clickedButton() is drop:
                self.discard()
            elif q.clickedButton() is not save or not self.apply():
                return e.ignore()
        self._mark()
        super().closeEvent(e)

    # ---- changes wait here for Apply ----
    def _put(self, key: str, value, now) -> None:
        if value == now:
            self.draft.pop(key, None)
        else:
            self.draft[key] = value
        self._mark()

    def _get(self, key: str):
        return self.draft.get(key, self.cfg.get(key))

    def _mark(self, note: str = "", bad: bool = False) -> None:
        """Show whether something waits to be saved."""
        n = len(self.draft)
        text = note or (tr("Unsaved changes. Click Apply to use them.", "Niezapisane zmiany. Kliknij Zastosuj, żeby zaczęły działać.") if n else "")
        self.state.setText(text)
        self.state.setStyleSheet("font-weight: 600; color: %s;" % ("#e5484d" if bad else "#e07a2f" if n else "#2f9e57"))
        self.undo.setEnabled(bool(n))
        self.apply_btn.setStyleSheet("QPushButton { background: #ff8a3d; color: #1a1a1a; font-weight: 600; padding: 5px 14px; border-radius: 5px; }" if n else "")
        self.setWindowTitle(tr("elo_combo settings", "Ustawienia elo_combo") + (" •" if n else ""))

    def discard(self) -> None:
        self.draft.clear()
        self.reload()
        self.opacity_preview.emit(int(self.cfg["bar_opacity"]))
        self._mark(tr("The changes were undone.", "Cofnięto zmiany."))

    def apply(self) -> bool:
        """False: something could not be saved and still waits."""
        self.setFocus()
        if not self.draft:
            self._mark(tr("There is nothing to save.", "Nie ma nic do zapisania."))
            return True
        if (self.draft.get("access.mode") == "full" or self.draft.get("access.terminals") or self.draft.get("access.add")) and not self._by_user():
            self._mark(tr("Not saved: the agent clicked at the same moment. Click Apply again.",
                          "Nie zapisano: w tej samej chwili klikał agent. Kliknij Zastosuj jeszcze raz."), bad=True)
            return False
        connection = {"api_key", "claude_login"} & set(self.draft)
        if "api_key" in self.draft:  # never into the settings file
            try:
                apikey.save(self.draft["api_key"])
            except apikey.KeyStoreError as e:
                self._mark(str(e), bad=True)
                return False
            self.draft.pop("api_key")
            self.key.clear()
        d, self.draft = self.draft, {}
        taken = []
        for key in [k for k in d if k in desktop.SHORTCUTS]:
            if not desktop.set_shortcut(desktop.SHORTCUTS[key][0], d[key]):
                taken.append(d.pop(key))
        if "autostart" in d:
            desktop.set_autostart(d.pop("autostart"))
        a = self.cfg["access"]
        rights = {k: d.pop(k) for k in list(d) if k.startswith("access.")}
        for k in ("mode", "terminals"):
            a[k] = rights.get("access." + k, a[k])
        gone = rights.get("access.remove", set())
        a["allowed"] = [c for c in a["allowed"] if c not in gone]
        a["allowed"] += sorted(rights.get("access.add", set()) - set(a["allowed"]))
        self.cfg.update(d)
        self.prefs_changed.emit()
        if rights:
            self.changed.emit()
        self.reload()
        if taken:
            self._mark(tr(f"Saved, except for the shortcut {', '.join(taken)}: another program uses it. The previous one stays.",
                          f"Zapisano oprócz skrótu {', '.join(taken)}: używa go inny program. Zostaje poprzedni."), bad=True)
            return False
        if connection:
            self._check_models()
        self._mark(tr("✓ Saved", "✓ Zapisano"))
        return True

    def reload(self) -> None:
        self._fill_general()
        self._fill_commands()
        self._fill_keys()
        self._fill_access()
        self._fill_schedule()
        self._fill_look()
        self._fill_model()

    def _rows(self, form: QFormLayout) -> tuple:
        def choice(key: str, label: str, options: list, tip: str) -> None:
            c = QComboBox()
            c.setToolTip(tip)
            c.activated.connect(lambda _: self._pref(key, c.currentData()))
            self._choices[key] = (c, options)
            form.addRow(label, c)

        def switch(key: str, label: str) -> None:
            c = QCheckBox(label)
            c.clicked.connect(lambda on: self._pref(key, on))
            self._switches[key] = c
            form.addRow(c)
        return choice, switch

    # ---- how the agent works ----
    def _general_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        form = QFormLayout()
        choice, switch = self._rows(form)
        choice("language", tr("Language:", "Język (Language):"), LANGUAGES,
               tr("Works after elo_combo is started again.", "Działa po ponownym uruchomieniu elo_combo."))
        self.restart = QLabel(tr("The language will change when you start elo_combo again.",
                                 "Język zmieni się, gdy uruchomisz elo_combo ponownie."))
        self.restart.setWordWrap(True)
        self.restart.hide()
        form.addRow(self.restart)
        self._choices["language"][0].activated.connect(lambda _: self.restart.setVisible(lang.pick(self._get("language")) != lang.LANG))
        choice("max_steps", tr("Step limit for one task:", "Limit kroków w zadaniu:"), STEPS,
               tr("The agent stops after this many steps, and the task can be resumed. Waiting does not count as a step.",
                  "Po tylu krokach agent się zatrzymuje, a zadanie można wznowić. Czekanie nie liczy się jako krok."))
        hint = QLabel(tr("Works at once, also during a task. Without a limit the agent works until it is done or you stop it, so a long task can use many tokens.",
                         "Działa od razu, także w trakcie zadania. Bez ograniczeń agent pracuje, aż skończy albo go zatrzymasz, "
                      "więc długie zadanie może zużyć dużo tokenów."))
        hint.setWordWrap(True)
        form.addRow(hint)
        choice("effort", tr("Model's thinking:", "Myślenie modelu:"), EFFORT, tr("From the next task on. Local models may ignore it.",
                                                        "Od następnego zadania. Lokalne modele mogą to pomijać."))
        switch("instant_commands", tr("Run simple commands at once, without the model (new tab, scroll down, undo)",
                                      "Proste polecenia wykonuj od razu, bez modelu (nowa karta, przewiń, cofnij)"))
        switch("pause_on_input", tr("Pause the agent when I move the mouse or type (from the next task on)",
                                    "Wstrzymuj agenta, gdy ruszam myszką lub piszę (od następnego zadania)"))
        choice("quiet_s", tr("The agent goes on after:", "Agent rusza dalej po:"), QUIET, tr("This long without your mouse and keyboard.",
                                                             "Tyle czasu bez Twojej myszki i klawiatury."))
        choice("screenshots", tr("Screenshots for the model:", "Zrzuty ekranu dla modelu:"), SHOTS, tr("Never: the model gets only the list of controls and the text. It will not see pictures or icons.",
                                                                     "Nigdy: model dostaje tylko listę przycisków i tekst. Nie zobaczy zdjęć ani ikon."))
        choice("shot_width", tr("Screenshot size:", "Rozmiar zrzutów:"), SHOT_WIDTH, tr("The model can ask for one detailed screenshot when it has to read small details.",
                                                                "Model może poprosić o jeden dokładny zrzut, gdy musi odczytać szczegóły."))
        self.boot = QCheckBox(tr("Start elo_combo with the system", "Uruchamiaj elo_combo razem z systemem"))
        self.boot.clicked.connect(lambda on: self._put("autostart", on, desktop.autostart()))
        form.addRow(self.boot)
        v.addLayout(form)
        v.addWidget(QLabel(tr("Standing instructions for the agent (from the next task on):", "Stałe wskazówki dla agenta (od następnego zadania):")))
        self.custom = QPlainTextEdit()
        self.custom.setPlaceholderText(tr("For example: I use Firefox. Keep answers short. Do not put passwords here.",
                                          "Na przykład: Używam Firefoksa. Odpowiadaj krótko. Nie wpisuj tu haseł."))
        self.custom.textChanged.connect(lambda: self._pref("custom_instructions", self.custom.toPlainText().strip()))
        v.addWidget(self.custom, 1)
        return w

    def _show_key(self) -> None:
        self._key_form.setRowVisible(self.key_row, self._get("claude_login") == "key")
        self.key.setPlaceholderText(tr("Paste a key from the Claude Console. It is kept in KWallet.", "Wklej klucz z Claude Console. Trafi do KWallet."))

    def _forget_key(self) -> None:
        if not self._by_user():
            return
        self.key.clear()
        try:
            apikey.save("")
            self._check_models()
            self._mark(tr("The saved key was removed.", "Usunięto zapisany klucz."))
        except apikey.KeyStoreError as e:
            self._mark(str(e), bad=True)

    def _pref(self, key: str, value) -> None:
        self._put(key, value, speech.pick(self.cfg["voice"]) if key == "voice" else self.cfg.get(key))

    def _fill_general(self) -> None:
        self.boot.setChecked(self.draft.get("autostart", desktop.autostart()))
        for key, (c, options) in self._choices.items():
            now = speech.pick(self._get("voice")) if key == "voice" else self._get(key)
            c.clear()
            for value, label in options:
                c.addItem(label, value)
            if c.findData(now) < 0:  # set by hand in the file
                c.addItem(str(now), now)
            c.setCurrentIndex(c.findData(now))
        for key, c in self._switches.items():
            c.setChecked(bool(self._get(key)))
        if "api_key" not in self.draft:
            self.key.clear()
        self._show_key()
        if self.custom.toPlainText().strip() != (self._get("custom_instructions") or ""):
            self.custom.blockSignals(True)
            self.custom.setPlainText(self._get("custom_instructions") or "")
            self.custom.blockSignals(False)

    # ---- the models and how they are connected ----
    def _models_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self._checked = 0
        self._models: list = []
        form = QFormLayout()
        self.model = QComboBox()
        self.model.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)  # the list is filled after the first show
        self.model.activated.connect(lambda _: self._pref("model", self.model.currentData()))
        form.addRow(tr("Model in use:", "Używany model:"), self.model)
        v.addLayout(form)
        note = QLabel(tr("elo_combo finds what is installed on this computer. One of the three is enough.",
                         "elo_combo sam wykrywa, co jest zainstalowane na tym komputerze. Wystarczy jedno z trzech."))
        note.setWordWrap(True)
        v.addWidget(note)
        self._states: dict[str, QLabel] = {}
        self._how: dict[str, QLabel] = {}
        for who, title, link in PROVIDERS:
            box = QGroupBox(title)
            form = QFormLayout(box)
            state = QLabel("")
            state.setWordWrap(True)
            state.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._states[who] = state
            form.addRow(state)
            if who == "claude":
                choice, _ = self._rows(form)
                choice("claude_login", tr("Connect to Claude with:", "Łącz z Claude przez:"), LOGIN,
                       tr("From the next task on. An API key is paid for by use, apart from a Claude plan.",
                          "Od następnego zadania. Za klucz API płaci się według zużycia, osobno od abonamentu Claude."))
                self.key = QLineEdit()
                self.key.setEchoMode(QLineEdit.EchoMode.Password)
                self.key.textChanged.connect(lambda t: self._put("api_key", t.strip(), ""))
                self.key_row = QWidget()
                row = QHBoxLayout(self.key_row)
                row.setContentsMargins(0, 0, 0, 0)
                row.addWidget(self.key, 1)
                self.key_forget = QPushButton(tr("Remove key", "Usuń klucz"))
                self.key_forget.clicked.connect(self._forget_key)
                row.addWidget(self.key_forget)
                form.addRow(self.key_row)
                self._key_form = form
                self._choices["claude_login"][0].activated.connect(lambda _: self._show_key())
            more = QLabel(f'<a href="{link}">{tr("How to install", "Jak zainstalować")}</a>')
            more.setOpenExternalLinks(True)
            more.setToolTip(link)
            self._how[who] = more
            more.hide()
            form.addRow(more)
            v.addWidget(box)
        self.recheck = QPushButton(tr("Check again", "Sprawdź ponownie"))
        self.recheck.clicked.connect(self._check_models)
        v.addWidget(self.recheck, 0, Qt.AlignmentFlag.AlignLeft)
        v.addStretch(1)
        return w

    def _check_models(self) -> None:
        self._checked += 1
        n, by_key = self._checked, self.cfg.get("claude_login") == "key"
        for state in self._states.values():
            state.setText(tr("Checking…", "Sprawdzam…"))
            state.setStyleSheet("")
        threading.Thread(target=lambda: self._found.emit(n, providers.status(by_key), providers.discover()), daemon=True).start()

    def _fill_models(self, n: int, states: dict, models: list) -> None:
        if n != self._checked:  # an older check, overtaken by a newer one
            return
        for who, (works, text) in states.items():
            self._states[who].setText(("✓ " if works else "✗ ") + text)
            self._how[who].setVisible(not works)
            self._states[who].setStyleSheet("font-weight: 600; color: %s;" % ("#2f9e57" if works else "#e07a2f"))
        self._models = models
        self._fill_model()

    def _fill_model(self) -> None:
        now = self._get("model")
        self.model.clear()
        for key, label, group in self._models:
            self.model.addItem(f"{label}  ({group.removesuffix('_old').capitalize()})", key)
        if self.model.findData(now) < 0:  # its provider has not answered (yet)
            self.model.addItem(now.split(":", 1)[-1], now)
        self.model.setCurrentIndex(self.model.findData(now))

    # ---- the look of the bar ----
    def _look_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        form = QFormLayout()
        row = QHBoxLayout()
        self.opacity = QSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(ui.MIN_OPACITY, 100)
        self.opacity.setPageStep(5)
        self.opacity_label = QLabel("")
        self.opacity_label.setMinimumWidth(44)
        self.opacity.valueChanged.connect(self._opacity_moved)
        row.addWidget(self.opacity, 1)
        row.addWidget(self.opacity_label)
        form.addRow(tr("Bar background:", "Krycie tła paska:"), row)
        note = QLabel(tr("Less is more transparent. The text and the buttons stay fully visible. The bar shows the change at once, Apply keeps it.",
                         "Im mniej, tym bardziej przezroczyste. Tekst i przyciski zostają w pełni widoczne. Pasek od razu pokazuje zmianę, "
                      "a Zastosuj ją zapisuje."))
        note.setWordWrap(True)
        form.addRow(note)
        _, switch = self._rows(form)
        switch("on_top", tr("Keep the bar above all windows", "Pasek zawsze na wierzchu"))
        note = QLabel(tr("When off, the bar is an ordinary window: other windows can cover it and it has its place on the taskbar. "
                         "It comes forward when the agent asks a question.",
                         "Po wyłączeniu pasek jest zwykłym oknem: inne okna mogą go zasłonić i widać go na pasku zadań. "
                      "Wychodzi na wierzch, gdy agent o coś pyta."))
        note.setWordWrap(True)
        form.addRow(note)
        v.addLayout(form)
        v.addStretch(1)
        return w

    def _opacity_moved(self, percent: int) -> None:
        self.opacity_label.setText(f"{percent}%")
        self.opacity_preview.emit(percent)
        self._pref("bar_opacity", percent)

    def _fill_look(self) -> None:
        self.opacity.blockSignals(True)
        self.opacity.setValue(int(self._get("bar_opacity")))
        self.opacity.blockSignals(False)
        self.opacity_label.setText(f"{self.opacity.value()}%")

    # ---- the user's own commands ----
    def _commands_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        note = QLabel(tr("When you say or type a short phrase, the agent gets the whole request. Upper and lower case do not matter. Do not keep account passwords here.",
                         "Gdy powiesz lub wpiszesz krótkie hasło, agent dostanie całe polecenie. Wielkość liter i polskie znaki "
                      "nie mają znaczenia. Nie zapisuj tu haseł do kont."))
        note.setWordWrap(True)
        v.addWidget(note)
        self.commands = QTableWidget(0, 2)
        self.commands.setHorizontalHeaderLabels([tr("When I say", "Gdy powiem"), tr("Do", "Zrób")])
        self.commands.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.commands.setColumnWidth(0, 170)
        self.commands.verticalHeader().hide()
        self.commands.itemChanged.connect(lambda _: self._save_commands())
        v.addWidget(self.commands, 1)
        row = QHBoxLayout()
        add = QPushButton(tr("Add", "Dodaj"))
        add.clicked.connect(self._add_command)
        rm = QPushButton(tr("Remove selected", "Usuń zaznaczoną"))
        rm.clicked.connect(self._remove_command)
        row.addWidget(add)
        row.addWidget(rm)
        row.addStretch(1)
        v.addLayout(row)
        return w

    def _command_row(self, say: str = "", do: str = "") -> int:
        n = self.commands.rowCount()
        self.commands.insertRow(n)
        for column, text in enumerate((say, do)):
            self.commands.setItem(n, column, QTableWidgetItem(text))
        return n

    def _add_command(self) -> None:
        n = self._command_row()
        self.commands.setCurrentCell(n, 0)
        self.commands.editItem(self.commands.item(n, 0))

    def _remove_command(self) -> None:
        if self.commands.currentRow() >= 0:
            self.commands.removeRow(self.commands.currentRow())
            self._save_commands()

    def _save_commands(self) -> None:
        rows = []
        for r in range(self.commands.rowCount()):
            say, do = (it.text().strip() if (it := self.commands.item(r, c)) else "" for c in (0, 1))
            if say and do:  # a half-filled row waits for the rest
                rows.append({"say": say, "do": do})
        self._pref("commands", rows)

    def _fill_commands(self) -> None:
        self.commands.blockSignals(True)
        self.commands.setRowCount(0)
        for c in self._get("commands"):
            self._command_row(c["say"], c["do"])
        self.commands.blockSignals(False)

    # ---- voice and shortcuts ----
    def _voice_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        form = QFormLayout()
        choice, switch = self._rows(form)
        switch("speak", tr("Read the agent's replies aloud", "Czytaj odpowiedzi agenta na głos"))
        choice("voice", tr("Voice:", "Głos:"), speech.voices(), tr("Works on this computer, without the internet and without tokens.",
                                                     "Działa na tym komputerze, bez internetu i bez tokenów."))
        test = QPushButton(tr("Listen to the voice", "Posłuchaj głosu"))
        test.clicked.connect(lambda: threading.Thread(target=self._try_voice, args=(self._get("voice"),), daemon=True).start())
        form.addRow(test)
        choice("dictation_silence_s", tr("Turn the microphone off after silence:", "Wyłącz mikrofon po ciszy:"), SILENCE, tr("The text then waits in the bar for Enter.",
                                                                               "Tekst czeka wtedy w pasku na Enter."))
        self._keys: dict[str, QKeySequenceEdit] = {}
        for key, (_, label) in desktop.SHORTCUTS.items():
            e = QKeySequenceEdit()
            e.setMaximumSequenceLength(1)
            e.setClearButtonEnabled(True)
            e.editingFinished.connect(lambda k=key: self._set_key(k))
            e.keySequenceChanged.connect(lambda s, k=key: s.isEmpty() and self._set_key(k))  # the clear button ends no editing
            self._keys[key] = e
            form.addRow(label, e)
        self.key_note = QLabel(tr("Click a field and press a new shortcut.", "Kliknij pole i naciśnij nowy skrót."))
        self.key_note.setWordWrap(True)
        form.addRow(self.key_note)
        v.addLayout(form)
        note = QLabel(tr("Double Ctrl (dictation) and double Esc (stop) work apart from these shortcuts.",
                         "Dwa razy Ctrl (dyktowanie) i dwa razy Esc (stop) działają niezależnie od tych skrótów."))
        note.setWordWrap(True)
        v.addWidget(note)
        v.addStretch(1)
        return w

    def _try_voice(self, voice: str) -> None:
        try:
            speech.say(tr("Hello, this is how the agent's replies sound.", "Cześć, tak brzmią odpowiedzi agenta."), voice)
        except (OSError, ValueError, KeyError) as e:
            self._voice_problem.emit(tr("The voice does not work: ", "Głos nie działa: ") + (getattr(e, "filename", "") or str(e)))

    def _set_key(self, key: str) -> None:
        action, edit = desktop.SHORTCUTS[key][0], self._keys[key]
        spec, old = edit.keySequence().toString(), desktop.shortcut(action)
        if spec == old:
            return self._put(key, spec, old)
        if spec and not desktop.has_modifier(spec):
            self.key_note.setText(tr("A shortcut needs Ctrl, Alt or Meta, or an ordinary key would stop working.",
                                     "Skrót potrzebuje Ctrl, Alt lub Meta, inaczej przestałby działać zwykły klawisz."))
        else:
            return self._put(key, spec, old)
        self.draft.pop(key, None)
        self._mark()
        edit.setKeySequence(QKeySequence(old))

    def _fill_keys(self) -> None:
        for key, (action, _) in desktop.SHORTCUTS.items():
            self._keys[key].setKeySequence(QKeySequence(self.draft.get(key, desktop.shortcut(action))))
            self._keys[key].findChild(QLineEdit).setPlaceholderText(tr("none", "brak"))  # Qt puts its English text back each time

    # ---- access ----
    def _access_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.ask_mode = QRadioButton(tr("Ask about every app", "Pytaj o każdą aplikację"))
        self.full_mode = QRadioButton(tr("Full access: all apps without asking, terminals too",
                                         "Pełny dostęp: wszystkie aplikacje bez pytania, także terminale"))
        self.ask_mode.clicked.connect(lambda: self._set("mode", "ask"))
        self.full_mode.clicked.connect(lambda: self._set("mode", "full"))
        v.addWidget(self.ask_mode)
        v.addWidget(self.full_mode)
        self.box = QGroupBox(tr("When asking about every app", "Gdy pyta o każdą aplikację"))
        b = QVBoxLayout(self.box)
        self.terminals = QCheckBox(tr("Also allow asking about terminals (typing in them runs commands)",
                                      "Pozwalaj pytać też o terminale (pisanie w nich uruchamia polecenia)"))
        self.terminals.clicked.connect(lambda on: self._set("terminals", on))
        b.addWidget(self.terminals)
        b.addWidget(QLabel(tr("Apps allowed for good:", "Aplikacje dozwolone na stałe:")))
        self.allowed = QListWidget()
        self.allowed.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        b.addWidget(self.allowed)
        row = QHBoxLayout()
        self.running = QComboBox()
        self.running.setMinimumWidth(220)
        self.running.setEditable(True)  # to search in the list
        self.running.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.running.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.running.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        add = QPushButton(tr("Allow", "Zezwól"))
        add.clicked.connect(self._add_app)
        rm = QPushButton(tr("Remove access", "Odbierz dostęp"))
        rm.clicked.connect(self._remove_app)
        row.addWidget(self.running, 1)
        row.addWidget(add)
        row.addWidget(rm)
        b.addWidget(QLabel(tr("Allow in advance, so that the agent does not have to ask during a task (type a name to search):",
                              "Zezwól z góry, żeby agent nie musiał pytać w trakcie zadania (wpisz nazwę, aby szukać):")))
        b.addLayout(row)
        v.addWidget(self.box, 1)
        note = QLabel(tr("Administrator password windows, the password wallet and the windows of elo_combo are always blocked, also with full access. The agent cannot change these settings by itself, unless you allow it a terminal: there it can do whatever you can. elo_combo asks about choosing files and sharing the screen in every task.",
                         "Okna z hasłem administratora, portfel haseł i okna elo_combo są zablokowane zawsze, także przy "
                      "pełnym dostępie. Agent nie może sam zmienić tych ustawień, chyba że pozwolisz mu na terminal: tam ma "
                      "takie same możliwości jak Ty. O wybór pliku i udostępnianie ekranu elo_combo pyta przy każdym zadaniu."))
        note.setWordWrap(True)
        v.addWidget(note)
        return w

    def _set(self, key: str, value) -> None:
        now = self.cfg["access"]
        wider = value == "full" or key == "terminals" and value or key == "allowed" and set(value) - set(self._access()["allowed"])
        if wider and not self._by_user():
            return self._fill_access()
        if key == "allowed":  # only the difference: a question on the bar may add an app meanwhile
            self._put("access.add", set(value) - set(now["allowed"]), set())
            self._put("access.remove", set(now["allowed"]) - set(value), set())
        else:
            self._put("access." + key, value, now[key])
        self._fill_access()

    def _access(self) -> dict:
        """The permissions as they will be after Apply."""
        a, d = self.cfg["access"], self.draft
        return {"mode": d.get("access.mode", a["mode"]), "terminals": d.get("access.terminals", a["terminals"]),
                "allowed": sorted((set(a["allowed"]) | d.get("access.add", set())) - d.get("access.remove", set()))}

    def _fill_access(self) -> None:
        a = self._access()
        self.full_mode.setChecked(a["mode"] == "full")
        self.ask_mode.setChecked(a["mode"] != "full")
        self.box.setEnabled(a["mode"] != "full")
        self.terminals.setChecked(bool(a["terminals"]))
        self.allowed.clear()
        for cls in sorted(a["allowed"], key=access.label):
            it = QListWidgetItem(access.label(cls))
            it.setToolTip(cls)
            it.setData(Qt.ItemDataRole.UserRole, cls)
            self.allowed.addItem(it)

    def _refresh_apps(self) -> None:
        threading.Thread(target=self._find_running, daemon=True).start()

    def _find_running(self) -> None:
        try:
            found = {w["cls"].lower() for w in kwin.state()["windows"]}
        except Exception:
            found = set()
        known = [c for c in self.cfg["access"]["asked"] if access.can_remember(c)]
        now = sorted((c for c in found if access.can_remember(c) and c not in known), key=access.label)
        rest = sorted((c for c in access.installed() if c not in found and c not in known), key=lambda c: access.label(c).lower())
        self._apps.emit([(c, tr("the agent has asked before", "agent już o to pytał")) for c in known] + [(c, tr("open now", "otwarte teraz")) for c in now] + [(c, "") for c in rest])

    def _fill_running(self, found: list) -> None:
        self.running.clear()
        for c, why in found:
            if c not in self._access()["allowed"]:
                self.running.addItem(access.label(c) + (f"  ({why})" if why else ""), c)
        self.running.setCurrentIndex(0 if self.running.count() and "(" in self.running.itemText(0) else -1)
        self.running.lineEdit().setPlaceholderText(tr("Choose or type an app", "Wybierz lub wpisz aplikację"))

    def _add_app(self) -> None:
        name = self.running.currentText().strip()
        at = self.running.findText(name, Qt.MatchFlag.MatchFixedString)
        if at < 0:  # typed without the note in brackets
            at = next((i for i in range(self.running.count()) if self.running.itemText(i).split("  (")[0].lower() == name.lower()), -1)
        if at < 0 and name:
            return self._mark(tr(f"There is no app called “{name}”. Choose one from the list.", f"Nie znam aplikacji „{name}”. Wybierz ją z listy."), bad=True)
        c = self.running.itemData(at) if at >= 0 else None
        if c and c not in self._access()["allowed"]:
            self._set("allowed", [*self._access()["allowed"], c])
            self._refresh_apps()

    def _remove_app(self) -> None:
        gone = {it.data(Qt.ItemDataRole.UserRole) for it in self.allowed.selectedItems()}
        if gone:
            self._set("allowed", [x for x in self._access()["allowed"] if x not in gone])
            self._refresh_apps()

    # ---- schedule ----
    def _schedule_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.plan = QListWidget()
        self.plan.itemChanged.connect(self._toggle)
        v.addWidget(self.plan, 1)
        rm = QPushButton(tr("Remove from the schedule", "Usuń z harmonogramu"))
        rm.clicked.connect(self._remove_plan)
        v.addWidget(rm)
        box = QGroupBox(tr("Add", "Dodaj"))
        b = QVBoxLayout(box)
        row = QHBoxLayout()
        self.macro = QComboBox()
        self.time = QTimeEdit(QTime(8, 0))
        self.time.setDisplayFormat("HH:mm")
        row.addWidget(self.macro, 1)
        row.addWidget(self.time)
        b.addLayout(row)
        days = QHBoxLayout()
        self.days = []
        for name in schedule.DAYS:
            c = QCheckBox(name)
            c.setChecked(True)
            days.addWidget(c)
            self.days.append(c)
        b.addLayout(days)
        self.add_btn = QPushButton(tr("Add to the schedule", "Dodaj do harmonogramu"))
        self.add_btn.clicked.connect(self._add_plan)
        b.addWidget(self.add_btn)
        v.addWidget(box)
        note = QLabel(tr("Macros run while the computer and elo_combo are on. A notice appears 10 seconds before. A macro more than 30 minutes late is skipped. Desktop macros wait until the screen is unlocked, background browser macros do not.",
                         "Makra działają, gdy komputer i elo_combo są włączone. 10 sekund wcześniej pojawia się zapowiedź. "
                      "Makro spóźnione o ponad 30 minut jest pomijane. Makra pulpitu czekają na odblokowanie ekranu, "
                      "a makra przeglądarki w tle nie."))
        note.setWordWrap(True)
        v.addWidget(note)
        return w

    def _fill_schedule(self) -> None:
        self.plan.blockSignals(True)
        self.plan.clear()
        for s in schedule.load():
            it = QListWidgetItem(schedule.describe({**s, "enabled": True}))
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if s["enabled"] else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, s["id"])
            self.plan.addItem(it)
        self.plan.blockSignals(False)
        self.macro.clear()
        self.macro.addItems([m["name"] for m in macros.load_all()])
        self.add_btn.setEnabled(self.macro.count() > 0)
        self.add_btn.setText(tr("Add to the schedule", "Dodaj do harmonogramu") if self.macro.count() else tr("Save a macro first", "Najpierw zapisz makro"))

    def _toggle(self, it) -> None:
        items = schedule.load()
        for s in items:
            if s["id"] == it.data(Qt.ItemDataRole.UserRole):
                s["enabled"] = it.checkState() == Qt.CheckState.Checked
                if s["enabled"]:  # don't run at once for a time that has passed today
                    s["last"] = schedule.new(s["macro"], s["time"], s["days"], dt.datetime.now())["last"]
        self._store(items)

    def _store(self, items: list) -> None:
        schedule.store(items)
        if not self.draft:
            self._mark(tr("✓ Schedule saved", "✓ Zapisano harmonogram"))

    def _remove_plan(self) -> None:
        it = self.plan.currentItem()
        if it:
            self._store([s for s in schedule.load() if s["id"] != it.data(Qt.ItemDataRole.UserRole)])
            self._fill_schedule()

    def _add_plan(self) -> None:
        days = [i for i, c in enumerate(self.days) if c.isChecked()]
        if days and self.macro.currentText():
            self._store([*schedule.load(), schedule.new(self.macro.currentText(), self.time.time().toString("HH:mm"), days)])
            self._fill_schedule()
