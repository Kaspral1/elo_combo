"""Settings window: how the agent works, app permissions and the schedule of macros."""
from __future__ import annotations

import datetime as dt
import threading

from PyQt6.QtCore import Qt, QTime, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QKeySequenceEdit, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QPlainTextEdit, QPushButton, QRadioButton, QTabWidget, QTableWidget,
                             QTableWidgetItem, QTimeEdit, QVBoxLayout, QWidget)

from .lang import tr
from . import access, desktop, kwin, lang, macros, schedule, speech

LANGUAGES = [("auto", tr("The language of the system", "Język systemu")), ("en", "English"), ("pl", "Polski")]
STEPS = [(40, tr("40 steps", "40 kroków")), (80, tr("80 steps", "80 kroków")), (150, tr("150 steps", "150 kroków")), (300, tr("300 steps", "300 kroków")), (0, tr("No limit", "Bez ograniczeń"))]
EFFORT = [("low", tr("Short (fastest, fewest tokens)", "Krótkie (najszybciej, najmniej tokenów)")), ("medium", tr("Medium", "Średnie")), ("high", tr("Long (most careful)", "Długie (najdokładniej)"))]
SHOTS = [("auto", tr("Automatically, when needed", "Automatycznie, gdy są potrzebne")), ("always", tr("Always (more tokens)", "Zawsze (więcej tokenów)")), ("never", tr("Never", "Nigdy"))]
SHOT_WIDTH = [(800, tr("Small, 800 px (fewest tokens)", "Mały, 800 px (najmniej tokenów)")), (1120, tr("Medium, 1120 px", "Średni, 1120 px")), (1568, tr("Large, 1568 px", "Duży, 1568 px"))]
QUIET = [(1, "1 s"), (2, "2 s"), (3, "3 s"), (5, "5 s"), (10, "10 s")]
SILENCE = [(15, "15 s"), (30, "30 s"), (60, "1 min"), (120, "2 min"), (300, "5 min")]


class SettingsWindow(QWidget):
    changed = pyqtSignal()        # permissions
    prefs_changed = pyqtSignal()  # the first tab
    open_file = pyqtSignal()
    _apps = pyqtSignal(list)

    def __init__(self, cfg: dict, by_user=lambda: True):
        super().__init__()
        self.cfg = cfg
        self._by_user = by_user  # False: the agent's own click may have pressed this
        self.setWindowTitle(tr("elo_combo settings", "Ustawienia elo_combo"))
        self.resize(600, 560)
        self.tabs = QTabWidget()
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self.prefs_changed.emit)
        self._choices: dict[str, tuple[QComboBox, list]] = {}
        self._switches: dict[str, QCheckBox] = {}
        self.tabs.addTab(self._general_tab(), tr("General", "Ogólne"))
        self.tabs.addTab(self._access_tab(), tr("App access", "Dostęp do aplikacji"))
        self.tabs.addTab(self._schedule_tab(), tr("Schedule", "Harmonogram"))
        self.tabs.addTab(self._commands_tab(), tr("Commands", "Komendy"))
        self.tabs.addTab(self._voice_tab(), tr("Voice and shortcuts", "Głos i skróty"))
        root = QVBoxLayout(self)
        root.addWidget(self.tabs)
        row = QHBoxLayout()
        f = QPushButton(tr("Other settings (file)", "Pozostałe ustawienia (plik)"))
        f.clicked.connect(self.open_file.emit)
        close = QPushButton(tr("Close", "Zamknij"))
        close.clicked.connect(self.close)
        row.addWidget(f)
        row.addStretch(1)
        row.addWidget(close)
        root.addLayout(row)
        self._apps.connect(self._fill_running)

    def open(self, tab: int = 0) -> None:
        self.reload()
        self.tabs.setCurrentIndex(tab)
        self.show()
        self.raise_()
        self.activateWindow()
        threading.Thread(target=self._find_running, daemon=True).start()

    def closeEvent(self, e) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            self.prefs_changed.emit()
        super().closeEvent(e)

    def reload(self) -> None:
        self._fill_general()
        self._fill_commands()
        self._fill_keys()
        self._fill_access()
        self._fill_schedule()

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
        self._choices["language"][0].activated.connect(lambda _: self.restart.setVisible(lang.pick(self.cfg["language"]) != lang.LANG))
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
        self.boot.clicked.connect(desktop.set_autostart)
        form.addRow(self.boot)
        v.addLayout(form)
        v.addWidget(QLabel(tr("Standing instructions for the agent (from the next task on):", "Stałe wskazówki dla agenta (od następnego zadania):")))
        self.custom = QPlainTextEdit()
        self.custom.setPlaceholderText(tr("For example: I use Firefox. Keep answers short. Do not put passwords here.",
                                          "Na przykład: Używam Firefoksa. Odpowiadaj krótko. Nie wpisuj tu haseł."))
        self.custom.textChanged.connect(lambda: self._pref("custom_instructions", self.custom.toPlainText().strip()))
        v.addWidget(self.custom, 1)
        return w

    def _pref(self, key: str, value) -> None:
        self.cfg[key] = value
        self._save_timer.start(500)

    def _fill_general(self) -> None:
        self.boot.setChecked(desktop.autostart())
        for key, (c, options) in self._choices.items():
            now = speech.pick(self.cfg["voice"]) if key == "voice" else self.cfg.get(key)
            c.clear()
            for value, label in options:
                c.addItem(label, value)
            if c.findData(now) < 0:  # set by hand in the file
                c.addItem(str(now), now)
            c.setCurrentIndex(c.findData(now))
        for key, c in self._switches.items():
            c.setChecked(bool(self.cfg.get(key)))
        if self.custom.toPlainText().strip() != self.cfg.get("custom_instructions", ""):
            self.custom.blockSignals(True)
            self.custom.setPlainText(self.cfg.get("custom_instructions", ""))
            self.custom.blockSignals(False)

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
        for c in self.cfg["commands"]:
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
        test.clicked.connect(lambda: threading.Thread(target=speech.say, args=(tr("Hello, this is how the agent's replies sound.",
                                                                                  "Cześć, tak brzmią odpowiedzi agenta."), self.cfg["voice"]),
                                                      daemon=True).start())
        form.addRow(test)
        choice("dictation_silence_s", tr("Turn the microphone off after silence:", "Wyłącz mikrofon po ciszy:"), SILENCE, tr("The text then waits in the bar for Enter.",
                                                                               "Tekst czeka wtedy w pasku na Enter."))
        self._keys: dict[str, QKeySequenceEdit] = {}
        for key, (_, label) in desktop.SHORTCUTS.items():
            e = QKeySequenceEdit()
            e.setMaximumSequenceLength(1)
            e.setClearButtonEnabled(True)
            e.editingFinished.connect(lambda k=key: self._set_key(k))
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

    def _set_key(self, key: str) -> None:
        action, edit = desktop.SHORTCUTS[key][0], self._keys[key]
        spec, old = edit.keySequence().toString(), desktop.shortcut(action)
        if spec == old:
            return
        if spec and not desktop.has_modifier(spec):
            self.key_note.setText(tr("A shortcut needs Ctrl, Alt or Meta, or an ordinary key would stop working.",
                                     "Skrót potrzebuje Ctrl, Alt lub Meta, inaczej przestałby działać zwykły klawisz."))
        elif desktop.set_shortcut(action, spec):
            self.key_note.setText(tr(f"Saved: {spec}", f"Zapisane: {spec}") if spec else tr("The shortcut is off.", "Skrót wyłączony."))
            return self._pref(key, spec)
        else:
            self.key_note.setText(tr(f"{spec} is already used by another program. The previous shortcut stays.",
                                     f"{spec} jest już zajęty przez inny program. Zostaje poprzedni skrót."))
        edit.setKeySequence(QKeySequence(old))

    def _fill_keys(self) -> None:
        for key, (action, _) in desktop.SHORTCUTS.items():
            self._keys[key].setKeySequence(QKeySequence(desktop.shortcut(action)))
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
        a = self.cfg["access"]
        wider = value == "full" or key == "terminals" and value or key == "allowed" and set(value) - set(a["allowed"])
        if wider and not self._by_user():
            return self._fill_access()
        self.cfg["access"][key] = value
        self.changed.emit()
        self._fill_access()

    def _fill_access(self) -> None:
        a = self.cfg["access"]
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
            if c not in self.cfg["access"]["allowed"]:
                self.running.addItem(access.label(c) + (f"  ({why})" if why else ""), c)
        self.running.setCurrentIndex(0 if self.running.count() and "(" in self.running.itemText(0) else -1)
        self.running.lineEdit().setPlaceholderText(tr("Choose or type an app", "Wybierz lub wpisz aplikację"))

    def _add_app(self) -> None:
        at = self.running.findText(self.running.currentText().strip(), Qt.MatchFlag.MatchFixedString)
        c = self.running.itemData(at) if at >= 0 else None
        if c and c not in self.cfg["access"]["allowed"]:
            self._set("allowed", [*self.cfg["access"]["allowed"], c])
            self._refresh_apps()

    def _remove_app(self) -> None:
        gone = {it.data(Qt.ItemDataRole.UserRole) for it in self.allowed.selectedItems()}
        if gone:
            self._set("allowed", [x for x in self.cfg["access"]["allowed"] if x not in gone])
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
        schedule.store(items)

    def _remove_plan(self) -> None:
        it = self.plan.currentItem()
        if it:
            schedule.store([s for s in schedule.load() if s["id"] != it.data(Qt.ItemDataRole.UserRole)])
            self._fill_schedule()

    def _add_plan(self) -> None:
        days = [i for i, c in enumerate(self.days) if c.isChecked()]
        if days and self.macro.currentText():
            schedule.store([*schedule.load(), schedule.new(self.macro.currentText(), self.time.time().toString("HH:mm"), days)])
            self._fill_schedule()
