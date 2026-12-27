"""elo_combo (KDE Plasma, Wayland): tray app + command bar + agent."""
from __future__ import annotations

import faulthandler
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtDBus import QDBusConnection
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .lang import tr
from . import a11y, access, actuation, apikey, browser, capture, ctrl_tap, desktop, dictation, history, kwin, limits, macros, notes, phrases, providers, schedule, speech, workspace
from .agent import Agent, WebAgent
from .desktop import ACTION_ID, COMPONENT, PAUSE_ID, VOICE_ID
from .settings import SettingsWindow
from .ui import Bar

CONFIG_DIR = os.path.expanduser("~/.config/elo_combo")
CONFIG = os.path.join(CONFIG_DIR, "config.json")
DEFAULTS = {"model": "sonnet", "effort": "low", "custom_instructions": "", "shortcut": "Ctrl+Alt+H",
            "voice_shortcut": "", "voice_double_ctrl": True, "double_esc": True, "instant_commands": True, "ocr": True, "compact_tokens": 40000,
            "check_s": 2, "max_steps": 80, "bar_pos": None, "screenshots": "auto", "shot_width": 1120, "commands": [], "speak": False, "voice": "", "claude_shortcut": "Ctrl+Alt+M",
            "pause_on_input": True, "quiet_s": 3, "pause_shortcut": "Ctrl+Alt+P", "dictation_mode": "record",
            "transcribe_command": "handy --transcribe-file", "dictation_command": "handy --toggle-transcription",
            "dictation_cancel": "handy --cancel", "dictation_silence_s": 120, "dictation_max_s": 600, "files_dir": "", "language": "auto",
            "bar_opacity": 95, "on_top": True, "claude_login": "account"}


SEAL = os.path.expanduser("~/.local/share/elo_combo/access.json")  # permissions as last set by the user in the app
load_notes: list[str] = []


def _write(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def _set_aside(why: Exception) -> None:
    """Keep a settings file that cannot be read: the defaults are about to be saved in its place."""
    kept = CONFIG + time.strftime(".damaged-%Y%m%d-%H%M%S")
    os.rename(CONFIG, kept)  # if even this fails, do not start: saving would destroy the file
    print(f"{CONFIG}: {why}; kept as {kept}", file=sys.stderr)
    load_notes.append(tr(f"The settings file could not be read, so the defaults are in use and app permissions were reset. Your file was kept as {kept}",
                         f"Nie udało się odczytać pliku ustawień, więc działają domyślne, a zgody na aplikacje są wyzerowane. Twój plik został zachowany jako {kept}"))


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG) as f:
            found = json.load(f)
        if not isinstance(found, dict):
            raise ValueError("not a JSON object")
        cfg.update(found)
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        _set_aside(e)
    found = cfg.get("access")
    cfg["access"] = {**access.DEFAULT, **(found if isinstance(found, dict) else {})}
    for k in ("allowed", "asked"):
        found = cfg["access"][k]
        cfg["access"][k] = [c for c in found if isinstance(c, str)] if isinstance(found, list) else []
    try:
        with open(SEAL) as f:
            kept = access.narrowed(cfg["access"], json.load(f))
    except FileNotFoundError:
        kept = cfg["access"]  # the first start with this check
    except (OSError, ValueError, TypeError, AttributeError):
        kept = access.narrowed(cfg["access"], {})
    if kept != cfg["access"]:
        load_notes.append(tr("Permissions were added in the settings file, so they were not accepted. Grant them in the settings: App access.",
                             "Ktoś dopisał uprawnienia w pliku ustawień, więc ich nie przyjąłem. Nadasz je w ustawieniach: Dostęp do aplikacji."))
        cfg["access"] = kept
    if cfg["model"] == "opus":  # older configs: this alias meant Opus 5.5
        cfg["model"] = "claude-opus-5-5"
    return cfg


def save_config(cfg: dict) -> None:
    _write(SEAL, cfg["access"])
    _write(CONFIG, cfg)


class Main(QObject):
    _show_sig = pyqtSignal(object)
    _info_sig = pyqtSignal(str, str)
    _voice_sig = pyqtSignal()
    _voice_stop_sig = pyqtSignal()
    _focus_sig = pyqtSignal()
    _db_text_sig = pyqtSignal(str)
    _voice_fail_sig = pyqtSignal(str)
    _models_sig = pyqtSignal(list)
    _quiet_sig = pyqtSignal(object)
    _note_sig = pyqtSignal(str, str)
    _moved_sig = pyqtSignal(object)
    _claude_sig = pyqtSignal()
    _speech_sig = pyqtSignal()
    _limits_sig = pyqtSignal(str, object)

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.cfg = load_config()
        save_config(self.cfg)
        apikey.in_use = self.cfg["claude_login"] == "key"
        self.target: dict | None = None
        self.agent = Agent(self.cfg)
        self.web = WebAgent(self.cfg)  # works in its own browser, at the same time as self.agent
        self.settings: SettingsWindow | None = None
        self._claude_since = 0.0  # when dictation in the Claude app was last switched, 0: not in use
        self._claude_timer = QTimer(self)
        self._claude_timer.timeout.connect(self._claude_watch)
        self._claude_sig.connect(self._release_voice)
        self._voice_held: list[Agent] = []  # paused only for a dictation
        self._asks: list[tuple] = []   # (agent, question, kind); the first one is on the bar
        self._last_done: dict | None = None
        self.notes: notes.NotesWindow | None = None
        self.history: history.HistoryWindow | None = None
        self._unseen = False  # a reply or error arrived while the bar was hidden
        self.bar = Bar(self.cfg["model"], check_s=self.cfg["check_s"], opacity=self.cfg["bar_opacity"])
        self._limits: dict[str, tuple[float, dict]] = {}  # provider: (when read, limits.read)
        self._limits_busy: set[str] = set()
        self._check_timer = QTimer(self)
        self._check_timer.setSingleShot(True)
        self._check_timer.timeout.connect(self._check_saved)
        self._rec_timer = QTimer(self)
        self._rec_timer.timeout.connect(self._watch_recording)
        self._wire()
        self._tray()
        self._show_sig.connect(self._show_bar)
        _quiet(lambda: workspace.prepare(self.cfg))  # the user needs a place to drop files before the first task
        self._voice_no = 0  # grows when a dictation is cancelled, so that its late text is ignored
        self._clock = QTimer(self)
        self._clock.timeout.connect(self._tick)
        self._clock.start(15000)
        self._models_sig.connect(self.bar.set_models)
        self._limits_sig.connect(self._limits_read)
        self._read_limits()
        self._quiet_sig.connect(self._show_quiet)
        self._note_sig.connect(self._note_done)
        self._info_sig.connect(self.bar.show_message)
        self._info_sig.connect(self._on_message)  # brings a hidden bar back
        self._moved_sig.connect(self._bar_moved)
        self._voice_sig.connect(self.voice)
        self._voice_stop_sig.connect(self._voice_stop)
        self._focus_sig.connect(self.bar.focus_input)
        self._db_text_sig.connect(self.bar.submit_voice_text)
        self._voice_fail_sig.connect(self._voice_failed)
        for note in load_notes:
            QTimer.singleShot(1500, lambda t=note: self._info_sig.emit("error", t))
        load_notes.clear()
        self._offer_resume()
        left = self._resumable()
        if left and time.time() - left.unfinished["time"] < 3600:  # stopped in the middle: say so without being asked
            QTimer.singleShot(3000, self._return_bar)
        threading.Thread(target=self._startup_checks, daemon=True).start()

    def _wire(self) -> None:
        b = self.bar
        for a in (self.agent, self.web):
            pre = tr("In background: ", "W tle: ") if a.WEB else ""
            a.status.connect(lambda t, pre=pre: b.set_status(pre + t))
            a.message.connect(b.show_message)
            a.message.connect(self._on_message)
            a.ask.connect(lambda q, kind, a=a, pre=pre: self._on_ask(a, pre + q, kind))
            a.ask_closed.connect(lambda a=a: self._drop_asks(a))
            a.busy_changed.connect(lambda busy, a=a: self._on_busy(a, busy))
            a.usage_changed.connect(b.show_usage)
            a.waiting_changed.connect(lambda _: b.set_waiting(self.agent.waiting or self.web.waiting))
            a.access_changed.connect(self._allow_app)
            a.access_asked.connect(self._asked_app)
        b.submitted.connect(self._on_submitted)
        b.submitted.connect(self._release_voice)  # second, so that the agent already has the text when it goes on
        b.voice_lost.connect(self._release_voice)
        b.copy_requested.connect(lambda t: self._bg(lambda: subprocess.run(["wl-copy", "--", t], timeout=3)))
        b.stop_clicked.connect(self.stop_all)
        b.pause_clicked.connect(self.toggle_pause)
        b.quiet_clicked.connect(lambda: self._bg(speech.stop))
        self._speech_sig.connect(lambda: b.set_speaking(speech.speaking()))
        speech.on_change = self._speech_sig.emit
        b.answered.connect(self._on_answer)
        b.model_changed.connect(self._set_model)
        b.all_history.connect(self.open_history)
        b.settings_clicked.connect(self.open_settings)
        b.drag_started.connect(lambda: threading.Thread(target=self._follow_drag, daemon=True).start())
        b.place_chosen.connect(self._bar_to)
        self._grow_timer = QTimer(self)  # a bar near the bottom has to grow upwards
        self._grow_timer.setSingleShot(True)
        self._grow_timer.timeout.connect(lambda: self._place_bar(stay=True))
        b.resized.connect(self._bar_resized)
        b.ready_clicked.connect(self._end_wait)
        b.resume_clicked.connect(self._on_resume)
        b.check_changed.connect(self._set_check)
        b.limits_clicked.connect(lambda: self._read_limits(10))
        b.voice_cancel.connect(self._on_voice_cancel)

    def _tray(self) -> None:
        self.tray = QSystemTrayIcon(QIcon.fromTheme("input-mouse", QIcon.fromTheme("preferences-desktop-mouse")))
        self.tray.setToolTip(f"elo_combo ({self.cfg['shortcut']})")
        m = QMenu()
        for label, fn in ((tr("Show the bar", "Pokaż pasek"), self.toggle), (tr("Pause / continue", "Pauza / dalej"), self.toggle_pause), (tr("Stop the task", "Zatrzymaj zadanie"), self.stop_all),
                          (tr("New conversation", "Nowa rozmowa"), self._new_conversation), (tr("History", "Historia rozmów"), self.open_history), (tr("Agent's files", "Pliki agenta"), self.open_files), (tr("Notes",
                                                                                                                                                   "Notatki"), self.open_notes), (tr("Macros",
                                                                                                                                                                                 "Makra"), self._list_macros), (tr("Task browser: show and sign in",
                                                                                                                                                                                                               "Przeglądarka zadań: pokaż i zaloguj"), self._show_browser),
                          (tr("Settings", "Ustawienia"), self.open_settings), (tr("Agent's permissions", "Uprawnienia agenta"), lambda: self.open_settings(2)),
                          (tr("Quit", "Zakończ"), self.app.quit)):
            act = QAction(label, m)
            act.triggered.connect(fn)
            m.addAction(act)
        self.full_act = QAction(tr("Full access to apps", "Pełny dostęp do aplikacji"), m)
        self.full_act.setCheckable(True)
        self.full_act.setChecked(self.cfg["access"]["mode"] == "full")
        self.full_act.triggered.connect(self._set_full)
        m.insertAction(m.actions()[-1], self.full_act)
        self.input_act = QAction(tr("Pause when I move the mouse or type", "Wstrzymuj, gdy ruszam myszką lub piszę"), m)
        self.input_act.setCheckable(True)
        self.input_act.setChecked(bool(self.cfg["pause_on_input"]))
        self.input_act.triggered.connect(self._set_pause_on_input)
        m.insertAction(m.actions()[-1], self.input_act)
        self.speak_act = QAction(tr("Read replies aloud", "Czytaj odpowiedzi na głos"), m)
        self.speak_act.setCheckable(True)
        self.speak_act.setChecked(bool(self.cfg["speak"]))
        self.speak_act.triggered.connect(self._set_speak)
        m.insertAction(m.actions()[-1], self.speak_act)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: self.toggle() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self._menu = m
        self.tray.show()

    # ---- the place of the bar ----
    def _place_bar(self, stay: bool = False) -> None:
        if not self.bar._dragging:
            self._bg(lambda: kwin.place_bar(self.cfg["bar_pos"], stay, self.cfg["on_top"]))

    def _bar_resized(self) -> None:
        if self.bar.isVisible() and (self.cfg["bar_pos"] or {}).get("edge") == "bottom":
            self._grow_timer.start(40)

    def _follow_drag(self) -> None:
        """KWin moves the window and does not tell us when the user lets go."""
        pos, end = None, time.monotonic() + 60
        try:
            time.sleep(0.3)
            while time.monotonic() < end:
                w = kwin.where_is_bar()
                pos = w["pos"] if w else None
                if not w or not w["moving"]:
                    break
                time.sleep(0.25)
        except Exception as e:
            vlog("drag: kwin %s" % e)
        self._moved_sig.emit(pos)

    def _bar_moved(self, pos) -> None:
        if pos:
            self.cfg["bar_pos"] = pos
            save_config(self.cfg)
        self.bar.end_drag()

    def _bar_to(self, pos: dict) -> None:
        self.cfg["bar_pos"] = pos
        save_config(self.cfg)
        self._place_bar(stay=True)

    def _open_config(self) -> None:
        subprocess.Popen(["xdg-open", CONFIG], start_new_session=True)

    def _set_model(self, model: str) -> None:
        self.cfg["model"] = model
        save_config(self.cfg)
        self.agent.reconfigure(self.cfg)
        self.web.reconfigure(self.cfg)
        self._show_limits()
        self._read_limits()

    # ---- limits of the plan ----
    def _read_limits(self, older_than: float = 60) -> None:
        """Ask again for the plan of the chosen model, unless it was read a moment ago."""
        key = self.cfg["model"]
        who = limits.provider(key)
        if who == "ollama" or who in self._limits_busy or time.monotonic() - self._limits.get(who, (-1e9,))[0] < older_than:
            return
        self._limits_busy.add(who)

        def work():
            found = None
            try:
                found = limits.read(key)
            except Exception as e:
                print("limits:", e, file=sys.stderr)
            self._limits_sig.emit(who, found)
        threading.Thread(target=work, daemon=True).start()

    def _limits_read(self, who: str, found) -> None:
        self._limits_busy.discard(who)
        # after a failure the old numbers stay, and the next try waits like after a success
        self._limits[who] = (time.monotonic(), found or self._limits.get(who, (0, None))[1])
        self._show_limits()

    def _show_limits(self) -> None:
        key = self.cfg["model"]
        self.bar.set_limits(self._limits.get(limits.provider(key), (0, None))[1], key)

    def _resumable(self):
        """The agent with an unfinished task; the later one when both have it."""
        left = [a for a in (self.agent, self.web) if a.unfinished and not a.busy]
        return max(left, key=lambda a: a.unfinished["time"], default=None)

    def _offer_resume(self) -> None:
        a = None if getattr(self, "_working", None) else self._resumable()
        self.bar.offer_resume(a.unfinished["instruction"] if a else "")

    def _on_resume(self, yes: bool = True) -> None:
        a = self._resumable()
        if a and yes:
            a.resume(self.target)
        elif a:
            a.discard()
            self._offer_resume()

    def _set_check(self, seconds: int) -> None:
        self.cfg["check_s"] = seconds  # both agents read this dict, so a wait in progress notices it
        self._check_timer.start(700)

    def _check_saved(self) -> None:
        if self.bar.check.isSliderDown():
            return self._check_timer.start(700)
        save_config(self.cfg)
        if self.agent.busy and self.bar.isActiveWindow() and not self.bar.input.text():
            self._bg(self.agent._focus_target)  # the click took the focus; the screen can only be watched in front

    def _startup_checks(self) -> None:
        try:
            problem = actuation.setup_pointer()
        except (OSError, subprocess.SubprocessError) as e:  # the keyboard listener and the models must still start
            problem = tr("The mouse could not be set up: ", "Nie udało się przygotować myszy: ") + str(e)
        if problem:
            self._info_sig.emit("error", problem)
        ctrl, esc = self.cfg.get("voice_double_ctrl"), self.cfg.get("double_esc")
        if ctrl or esc:
            problem = ctrl_tap.start(self._voice_sig.emit if ctrl else None,
                                     lambda: self.bar.voice_state == "listening", self._voice_stop_sig.emit,
                                     self._double_esc if esc else None, self._enter_pressed)
            if problem:
                self._info_sig.emit("error", problem)
        self._models_sig.emit(providers.discover())

    def _double_esc(self) -> None:  # keyboard thread
        if self.agent.busy or self.web.busy:
            vlog("double esc: stopping the task")
            self.stop_all()

    def _set_pause_on_input(self, on: bool) -> None:  # from the next task on
        self.cfg["pause_on_input"] = on
        save_config(self.cfg)
        if self.settings is not None:
            self.settings.reload()

    def _set_speak(self, on: bool) -> None:
        self.cfg["speak"] = on
        save_config(self.cfg)
        if not on:
            self._bg(speech.stop)
        if self.settings is not None:
            self.settings.reload()

    def _prefs_saved(self) -> None:  # the agents read the same dict
        save_config(self.cfg)
        login = self.cfg["claude_login"] == "key"
        if login != apikey.in_use:
            apikey.in_use = login
            self._limits.pop("claude", None)  # an API key has no plan
            self._show_limits()
            self._read_limits()
        if self.cfg["model"] != self.bar.model.current:
            self.bar.model.current = self.cfg["model"]
            self.bar.model.fill(self.bar.model._models)
            self._show_limits()  # a running task keeps its model, the next one gets a new conversation
            self._read_limits()
        self.input_act.setChecked(bool(self.cfg["pause_on_input"]))
        self.speak_act.setChecked(bool(self.cfg["speak"]))
        self.bar.set_opacity(self.cfg["bar_opacity"])
        if self.bar.isVisible():
            self._place_bar(stay=True)  # also makes it an ordinary window or one above the others

    def toggle_pause(self, on: bool | None = None) -> None:
        busy = [a for a in (self.agent, self.web) if a.busy]
        if not busy:
            return
        on = not any(a.paused for a in busy) if not isinstance(on, bool) else on
        self._claude_since = 0.0
        self._voice_held.clear()  # the user decided, so the end of a dictation changes nothing
        for a in busy:
            a.pause(on)
        self.bar.set_paused(on)

    def _hold_for_voice(self) -> None:
        """The user starts to speak: hold the tasks until the text is there. A pause made by hand is left alone."""
        self._bg(speech.stop)  # the microphone would hear it
        for a in (self.agent, self.web):
            if a.busy and not a.paused:
                a.pause(True, tr("Listening, the task is waiting…", "Słucham Cię, zadanie czeka…"))
                self._voice_held.append(a)
        if self._voice_held:
            self.bar.set_paused(True)

    def _release_voice(self, _text: str = "") -> None:
        self._claude_since = 0.0
        if self.bar.voice_state or not self._voice_held:  # something typed while the microphone is on
            return
        for a in self._voice_held:
            a.pause(False)
        self._voice_held.clear()
        self.bar.set_paused(any(a.busy and a.paused for a in (self.agent, self.web)))

    # ---- dictation in the Claude app ----
    def dictate_in_claude(self) -> None:
        """Go to the Claude window and press its own dictation key there. The desktop task waits until the message has
        been sent with Enter or the user has left that window."""
        if not self._claude_since:
            self._hold_for_voice()
        self._claude_since = time.monotonic()

        def work():
            if not kwin.activate_top("com.anthropic.claude"):
                self._info_sig.emit("error", tr("No open Claude window was found.", "Nie widzę otwartego okna Claude."))
                return self._claude_sig.emit()
            time.sleep(0.15)
            if not ctrl_tap.released():
                self._info_sig.emit("error", tr("Release the shortcut keys and try again.", "Puść klawisze skrótu i spróbuj jeszcze raz."))
                return self._claude_sig.emit()
            if ((kwin.state().get("active") or {}).get("cls") or "").lower().startswith("com.anthropic.claude"):
                actuation.press("ctrl+d")
        self._bg(work)
        self._claude_timer.start(1000)

    def _claude_watch(self) -> None:
        if not self._claude_since:
            return self._claude_timer.stop()
        if time.monotonic() - self._claude_since < 2:
            return

        def work():
            cls = ((kwin.state().get("active") or {}).get("cls") or "").lower()
            if not cls.startswith("com.anthropic.claude"):
                self._claude_sig.emit()
        self._bg(work)

    def _enter_pressed(self) -> None:  # from the keyboard thread
        if self._claude_since:
            self._claude_sig.emit()

    def _end_wait(self) -> None:
        for a in (self.agent, self.web):
            a.end_wait()

    def stop_all(self) -> None:
        self._bg(speech.stop)
        for a in (self.agent, self.web):
            if a.busy:
                a.stop()

    # ---- permissions ----
    def _access_saved(self) -> None:
        """After any change: save it and drop permissions given for a running task."""
        save_config(self.cfg)
        self.agent.revoke()
        self.full_act.setChecked(self.cfg["access"]["mode"] == "full")
        if self.settings is not None and self.settings.isVisible():
            self.settings.reload()

    def _by_user(self) -> bool:
        """The agent must not widen its own permissions, not even by clicking our menu or bar."""
        if not actuation.agent_just_acted():
            return True
        vlog("permission change ignored: it came together with the agent's own input")
        self.bar.show_message("error", tr("The agent clicked at the same moment, so the permissions were not changed. Click again.",
                                          "W tej samej chwili klikał agent, więc nie zmieniłem uprawnień. Kliknij jeszcze raz."))
        return False

    def _asked_app(self, cls: str) -> None:
        a = self.cfg["access"]
        a["asked"] = [cls, *(c for c in a["asked"] if c != cls)][:30]
        save_config(self.cfg)

    def _set_full(self, on: bool) -> None:
        if on and not self._by_user():
            return self.full_act.setChecked(self.cfg["access"]["mode"] == "full")
        self.cfg["access"]["mode"] = "full" if on else "ask"
        self._access_saved()

    def _allow_app(self, cls: str) -> None:
        if cls not in self.cfg["access"]["allowed"]:
            self.cfg["access"]["allowed"].append(cls)
            save_config(self.cfg)

    def open_settings(self, tab: int = 0) -> None:
        if self.settings is None:
            self.settings = SettingsWindow(self.cfg, self._by_user)
            self.settings.changed.connect(self._access_saved)
            self.settings.prefs_changed.connect(self._prefs_saved)
            self.settings.open_file.connect(self._open_config)
            self.settings.opacity_preview.connect(self.bar.set_opacity)
        self.settings.open(tab if isinstance(tab, int) and not isinstance(tab, bool) else 0)

    def _show_browser(self) -> None:
        if self.web.busy:
            return self.bar.show_message("error", tr("The task browser is working now. Stop the task or wait.",
                                                     "Przeglądarka zadań właśnie pracuje. Zatrzymaj zadanie albo poczekaj."))

        def work():
            try:
                self.web.browser.show()
            except (browser.BrowserError, OSError) as e:
                self._info_sig.emit("error", str(e))
        self._bg(work)

    # ---- schedule ----
    def _tick(self) -> None:
        import datetime as dt
        import time
        b = self.web.browser
        if b.alive() and not self.web.busy and time.monotonic() - b.last_used > 600:
            self._bg(b.close)
        if self.bar.isVisible():
            self._read_limits(300)
        now = dt.datetime.now()
        for s in schedule.load():
            if not schedule.due(s, now):
                continue
            m = macros.get(s["macro"])
            if m is None:
                schedule.mark(s["id"], now)
                self.bar.show_message("error", tr(f"Schedule: there is no macro “{s['macro']}” any more.",
                                                  f"Harmonogram: nie ma już makra „{s['macro']}”."))
                self._on_message("error", "")
                continue
            a = self.web if m.get("web") else self.agent
            if a.busy or (not m.get("web") and _screen_locked()):
                continue  # try again until it is more than 30 minutes late
            schedule.mark(s["id"], now)
            vlog("schedule: running %r" % m["name"])
            self.bar.add_history("user", tr(f"(schedule) {m['name']}", f"(harmonogram) {m['name']}"))
            a.submit(m["instruction"], None, m, delay=10)
            if not self.bar.isVisible():
                self._return_bar()

    def _schedule(self, what: str, name: str = "", at=None, days=()) -> None:
        say = self.bar.show_message
        if what == "schedule_show":
            return self.open_settings(3)
        items = schedule.load()
        if what == "schedule_del":
            left = [s for s in items if phrases.fold(s["macro"]) != phrases.fold(name)]
            schedule.store(left)
            return say("say", tr(f"Macro “{name}” will no longer run at a set time.", f"Makro „{name}” nie będzie już uruchamiane o stałej porze.") if len(left) < len(items)
                       else tr(f"Macro “{name}” is not in the schedule.", f"Makra „{name}” nie ma w harmonogramie."))
        m = macros.get(name)
        if m is None:
            return say("error", tr(f"There is no macro “{name}”. Do the task first, then say: save macro {name or 'name'}.",
                                   f"Nie ma makra „{name}”. Najpierw wykonaj zadanie i powiedz: zapisz makro {name or 'nazwa'}."))
        if not at:
            return say("error", tr("Give a time, for example: every day at 8:00.", "Podaj godzinę, na przykład: codziennie o 8:00."))
        s = schedule.new(m["name"], at, list(days))
        schedule.store([*items, s])
        say("say", tr("Added to the schedule: ", "Dodałem do harmonogramu: ") + schedule.describe(s) + ".")

    @staticmethod
    def _bg(fn) -> None:
        threading.Thread(target=lambda: _quiet(fn), daemon=True).start()

    def _new_conversation(self) -> None:
        self.agent.reset()
        self.web.reset()
        self.bar.clear_history()
        self._offer_resume()

    # ---- requests: notes and macros here, the rest goes to the agent ----
    def _on_submitted(self, text: str) -> None:
        if self.agent.busy or self.web.busy:
            f = phrases.bare(text)
            if (self.agent.waiting or self.web.waiting) and f in ("gotowe", "juz gotowe", "juz", "juz jest", "juz jest gotowe",
                                                                 "ready", "ready now", "done", "it's ready", "it is ready"):
                return self._end_wait()
            if f in ("pauza", "spauzuj", "zrob pauze", "wstrzymaj", "wstrzymaj sie", "poczekaj", "zaczekaj", "pause", "pause task", "wait", "hold on"):
                return self.toggle_pause(True)
            if (self.agent.paused or self.web.paused) and \
                    f in ("dalej", "dzialaj dalej", "odpauzuj", "koniec pauzy", "wznow", "kontynuuj", "resume", "continue", "go on", "carry on"):
                return self.toggle_pause(False)
        own = next((c["do"] for c in self.cfg["commands"] if phrases.fold(c["say"]) == phrases.fold(text)), None)
        if own:
            vlog("own command %r" % text[:60])
            text = own
        r = phrases.route(text, [m["name"] for m in macros.load_all()])
        if r is None:
            (self.web if self.bar.web_btn.isChecked() else self.agent).submit(text, self.target)
        elif r[0] == "web":
            self.web.submit(r[1], None)
        elif r[0] == "web_show":
            self._show_browser()
        elif r[0] == "access_open":  # granting takes a click in the settings
            self.open_settings(2)
        elif r[0] == "settings":
            self.open_settings()
        elif r[0] == "history":
            self.open_history()
        elif r[0] == "files":
            self.open_files()
        elif r[0] == "resume":
            if self._resumable():
                self._on_resume()
            else:  # the last task ended normally: the model gets its record and goes on from there
                (self.web if self.bar.web_btn.isChecked() else self.agent).submit(text, self.target)
        elif r[0] == "check":
            self.bar.set_check(r[1])
            self.bar.show_message("say", tr("Longest wait between looks at the screen: ", "Sprawdzam ekran co: ") + self.bar.check_label.text() + ".")
        elif r[0] == "access_revoke":
            self._set_full(False)
            self.bar.show_message("say", tr("Full access is off. You will be asked about every app.",
                                            "Odwołałem pełny dostęp. Będę pytać o każdą aplikację."))
        elif r[0].startswith("schedule_"):
            self._schedule(*r)
        elif r[0].startswith("note_"):
            self._note(r)
        else:
            self._macro(*r)

    def _macro(self, what: str, name: str = "") -> None:
        say = self.bar.show_message
        if what == "macro_list":
            return self._list_macros()
        if what == "macro_delete":
            return say("say", tr(f"Deleted the macro “{name}”.", f"Usunąłem makro „{name}”.") if macros.delete(name) else tr(f"There is no macro “{name}”.", f"Nie ma makra „{name}”."))
        if what == "macro_save":
            if self.agent.busy or self.web.busy:
                return say("error", tr("The task is still running. Save the macro when it ends.",
                                       "Zadanie jeszcze trwa. Zapisz makro, gdy się skończy."))
            if not name:
                return say("error", tr("Give a name, for example: save macro morning mail.", "Podaj nazwę, na przykład: zapisz makro poranna poczta."))
            if not self._last_done:
                return say("error", tr("There is no finished task to save yet.", "Nie ma jeszcze ukończonego zadania do zapisania."))
            m = macros.save(name, self._last_done)
            how = (tr("The recorded steps will be repeated without the model.", "Powtórzę zapisane kroki bez modelu.") if m["mode"] == "steps" else
                   tr("This task ends with an answer, so the model will do it each time.",
                      "To zadanie kończy się odpowiedzią, więc za każdym razem wykona je model."))
            return say("say", tr(f"Saved the macro “{name}”: {m['instruction'][:120]}\n{how} To run it, say: {name}.",
                                 f"Zapisałem makro „{name}”: {m['instruction'][:120]}\n{how} Uruchomisz je, mówiąc: {name}."))
        m = macros.get(name)
        if not m:
            return say("error", tr(f"There is no macro “{name}”.", f"Nie ma makra „{name}”."))
        a = self.web if m.get("web") else self.agent
        if a.busy:
            return say("error", tr("Another task is still running.", "Inne zadanie jeszcze trwa."))
        a.submit(m["instruction"], self.target, m)

    def _list_macros(self) -> None:
        all_ = macros.load_all()
        if not self.bar.isVisible():
            self._show_bar()
        self.bar.show_message("say", tr("Macros:\n", "Makra:\n") + "\n".join(f"• {m['name']}: {m['instruction'][:80]}" for m in all_) if all_
                              else tr("You have no macros yet. After a task that went well, say: save macro and a name.",
                                      "Nie masz jeszcze makr. Po udanym zadaniu powiedz: zapisz makro i nazwę."))

    def open_history(self) -> None:
        if self.history is None:
            self.history = history.HistoryWindow()
        self.history.open()

    def open_files(self) -> None:
        workspace.prepare(self.cfg)
        subprocess.Popen(["xdg-open", workspace.root(self.cfg)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)

    def open_notes(self) -> None:
        if self.notes is None:
            self.notes = notes.NotesWindow()
        self.notes.open()

    def _note(self, r: tuple) -> None:
        kind, arg = r[0], (r[1] if len(r) > 1 else "")
        if kind == "note_show":
            return self.open_notes()
        app = (self.target or {}).get("caption", "")
        if kind == "note_screen":
            self.bar.hide()  # keep the bar out of the picture

        def work():
            import time
            try:
                if kind == "note_text":
                    notes.save(arg, app=app)
                    msg = tr("Saved the note: ", "Zapisałem notatkę: ") + arg[:120]
                elif kind == "note_screen":
                    time.sleep(0.35)
                    notes.save(arg, notes.screenshot(), app)
                    msg = tr("Saved the screenshot", "Zapisałem zrzut ekranu") + (f": {arg[:120]}" if arg else ".")
                elif kind == "note_copy":
                    latest = next(iter(notes.load_all()), None)
                    if not latest:
                        raise notes.NoteError(tr("You have no notes yet.", "Nie masz jeszcze notatek."))
                    notes.copy(latest)
                    msg = tr("Copied the last note.", "Skopiowałem ostatnią notatkę.")
                else:
                    text, img = notes.from_clipboard(kind == "note_selection")
                    notes.save(text, img, app)
                    msg = tr("Saved the note: ", "Zapisałem notatkę: ") + (text[:120] or tr("picture from the clipboard", "obraz ze schowka"))
                self._note_sig.emit("say", msg)
            except Exception as e:
                vlog("note failed: %r" % e)
                self._note_sig.emit("error", str(e) if isinstance(e, notes.NoteError) else tr(f"The note was not saved: {e}",
                                                                                              f"Nie zapisałem notatki: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _note_done(self, kind: str, msg: str) -> None:
        self.bar.show_message(kind, msg)
        if not self.bar.isVisible():
            self._return_bar()
        if self.notes is not None and self.notes.isVisible():
            self.notes.reload()

    # ---- a hidden bar comes back with the answer, without taking the keyboard ----
    def _on_message(self, kind: str, text: str) -> None:
        if kind == "say" and self.cfg["speak"] and not self.bar.voice_state:
            self._bg(lambda: speech.say(text, self.cfg["voice"]))
        if kind in ("say", "error") and not self.bar.isVisible():
            self._unseen = True
            if not (self.agent.busy or self.web.busy):
                self._return_bar()
        elif kind in ("say", "error") and not self.cfg["on_top"]:
            self._bg(lambda: kwin.call_bar(False))  # it may be covered

    def _return_bar(self) -> None:
        self._unseen = False

        def work():
            active = None
            try:
                active = kwin.state().get("active")
            except Exception as e:
                vlog("return: kwin %s" % e)
            self._quiet_sig.emit(active)
        threading.Thread(target=work, daemon=True).start()

    def _show_quiet(self, active) -> None:
        if self.bar.isVisible():
            return
        self.bar.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.bar.show()
        self.bar.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        self.bar.adjustSize()

        def settle():
            if not self.bar._dragging:
                kwin.place_bar(self.cfg["bar_pos"], on_top=self.cfg["on_top"])
            if active and active.get("id") and kwin.bar_active():
                kwin.activate(active["id"])
        for ms in (60, 350):
            QTimer.singleShot(ms, lambda: self._bg(settle))

    # ---- shortcut / D-Bus commands ----
    def register_shortcut(self) -> None:
        base = ["busctl", "--user", "call", "org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel"]
        for aid, spec in ((ACTION_ID, self.cfg.get("shortcut", "Ctrl+Alt+H")),
                          (VOICE_ID, self.cfg.get("voice_shortcut", "Ctrl+Alt+J")),
                          (PAUSE_ID, self.cfg.get("pause_shortcut", "Ctrl+Alt+P")),
                          (desktop.CLAUDE_ID, self.cfg["claude_shortcut"])):
            subprocess.run(base + ["doRegister", "as", "4", *aid], capture_output=True)
            if not spec:  # no key of ours; one that the user chose in System Settings stays (SetPresent)
                subprocess.run(base + ["setShortcut", "asaiu", "4", *aid, "0", "2"], capture_output=True)
                continue
            key = desktop.qt_key(spec)
            # IsDefault, then SetPresent (keeps a shortcut the user changed in System Settings)
            subprocess.run(base + ["setShortcut", "asaiu", "4", *aid, "1", str(key), "1"], capture_output=True)
            subprocess.run(base + ["setShortcut", "asaiu", "4", *aid, "1", str(key), "2"], capture_output=True)
        QDBusConnection.sessionBus().connect("org.kde.kglobalaccel", "/component/elo_combo",
                                             "org.kde.kglobalaccel.Component", "globalShortcutPressed",
                                             self._on_shortcut)

    @pyqtSlot(str, str, "qlonglong")
    def _on_shortcut(self, component: str, action: str, _ts) -> None:
        if component == COMPONENT and action == "toggle":
            self.toggle()
        elif component == COMPONENT and action == "voice":
            self.voice()
        elif component == COMPONENT and action == "pause":
            self.toggle_pause()
        elif component == COMPONENT and action == "claude":
            self.dictate_in_claude()

    def command(self, name: str) -> None:
        if name == "toggle":
            self.toggle()
        elif name == "show":
            self.toggle(force_show=True)
        elif name == "voice":
            self.voice()
        elif name == "stop":
            self.stop_all()
        elif name == "pause":
            self.toggle_pause()
        elif name == "quiet":
            self._bg(speech.stop)
        elif name == "settings":
            self.open_settings()
        elif name == "history":
            self.open_history()
        elif name == "files":
            self.open_files()
        elif name == "notes":
            self.open_notes()
        elif name == "quit":
            self.app.quit()

    # ---- bar ----
    def toggle(self, force_show: bool = False) -> None:
        if self.bar.isVisible() and not force_show:
            if self.bar.isActiveWindow():
                self.bar.hide()
                if self.target:
                    threading.Thread(target=lambda: kwin.activate(self.target["id"]), daemon=True).start()
                return
        threading.Thread(target=self._capture_target_then_show, daemon=True).start()

    # ---- dictation: one shortcut starts Handy with the bar focused, again stops it ----
    def voice(self) -> None:
        vlog("voice() state=%r visible=%s busy=%s" % (self.bar.voice_state, self.bar.isVisible(), self.agent.busy))
        if self.cfg.get("dictation_mode", "record") == "record":
            return self._voice_record()
        if self.bar.voice_state == "listening":
            self.bar.stop_voice()
            last_id = _handy_last()[0]
            self._focus_bar_then_run(self.cfg["dictation_command"])  # Handy pastes into the focused window
            threading.Thread(target=self._guard_transcription, args=(last_id,), daemon=True).start()
            return
        if self.bar.voice_state == "transcribing":
            return
        self._voice_pending = True
        self._hold_for_voice()
        threading.Thread(target=self._capture_target_then_show, daemon=True).start()

    # ---- "record" mode: record the mic ourselves, transcribe with Handy's model, no pasting ----
    def _voice_stop(self) -> None:
        if self.bar.voice_state == "listening":  # never start a recording from a single tap
            self.voice()

    def _voice_record(self) -> None:
        st = self.bar.voice_state
        if st == "transcribing":
            return
        if st == "listening":
            self.bar.stop_voice()
            rec, self._rec = getattr(self, "_rec", None), None
            threading.Thread(target=self._finish_recording, args=(rec, self._voice_no), daemon=True).start()
            return
        self._voice_pending = True
        self._hold_for_voice()
        threading.Thread(target=self._capture_target_then_show, daemon=True).start()

    def _start_recording(self) -> None:
        self._cancel_recording()  # never two microphones writing to one file
        path = os.path.join(kwin.RUNTIME_DIR, "voice.wav")
        with open(path, "wb"):
            pass  # the old recording must not be measured or transcribed again
        dev = self.cfg.get("record_device") or ""
        # pw-record, not parecord: parecord started without a terminal writes an empty WAV
        # setpriv: the recorder ends together with the app, even after a crash
        missing = next((x for x in ("setpriv", "pw-record") if not shutil.which(x)), "")
        if missing:
            return self._voice_failed(tr(f"Dictation needs the program {missing}, which is not installed.", f"Dyktowanie wymaga programu {missing}, a nie ma go w systemie."))
        self._rec = subprocess.Popen(["setpriv", "--pdeathsig", "INT", "pw-record", "--rate", "16000", "--channels", "1", "--format", "s16"]
                                     + (["--target", dev] if dev else []) + [path], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        vlog("recording started")
        self._level = dictation.Level(path)
        self._rec_since = time.monotonic()
        self._rec_timer.start(1000)

    def _watch_recording(self) -> None:
        """End a dictation that was left on: after a long silence, or at the longest allowed length."""
        rec = getattr(self, "_rec", None)
        if rec is None or self.bar.voice_state != "listening":
            return self._rec_timer.stop()
        length = time.monotonic() - self._rec_since
        self._level.read()
        silent, spoke = self._level.silent_for()
        quiet_left = float(self.cfg.get("dictation_silence_s", 120)) - silent
        left = min(quiet_left, float(self.cfg.get("dictation_max_s", 600)) - length)
        self.bar.voice_left(left if left <= 20 else None, quiet_left <= left)
        if left > 0 and rec.poll() is None:
            return
        self._rec_timer.stop()
        vlog("recording ended by itself after %.0fs, silent for %.0fs, speech=%s, recorder exit=%s"
             % (length, silent, spoke, rec.poll()))
        why = tr("The microphone stopped recording.", "Mikrofon przestał nagrywać.") if rec.poll() is not None else tr("The microphone was turned off after a silence.",
                                                                              "Wyłączyłem mikrofon, bo była cisza.") \
            if quiet_left <= 0 else tr("The microphone was turned off: this is the longest recording allowed.",
                                       "Wyłączyłem mikrofon, bo to najdłuższe możliwe nagranie.")
        if spoke:
            self.bar.hold_voice(why)  # the text stays in the bar: nobody may be there to see it sent
            self._voice_record()
        else:
            self._cancel_recording()
            self._voice_failed(why)

    def _stop_recording(self, rec) -> None:
        if rec and rec.poll() is None:
            rec.send_signal(signal.SIGINT)  # pw-record finalises the WAV header on SIGINT
            try:
                rec.wait(2)
            except subprocess.TimeoutExpired:
                rec.kill()

    def _finish_recording(self, rec, no: int) -> None:
        import time
        self._stop_recording(rec)
        path = os.path.join(kwin.RUNTIME_DIR, "voice.wav")
        t0 = time.monotonic()
        text, heard = "", None
        cmd = self.cfg.get("transcribe_command", "handy --transcribe-file").split() + [path, "--json"]
        for attempt in range(3):  # Handy sometimes quits before its model has loaded; the recording is fine
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                heard = next((json.loads(l) for l in reversed(r.stdout.splitlines()) if l.strip().startswith("{")), None)
                if heard is not None and "text" in heard:
                    text = (heard["text"] or "").strip()
                    break
                vlog("transcribe attempt %d: exit %s, %r" % (attempt + 1, r.returncode, (r.stderr or r.stdout)[-300:]))
            except Exception as e:
                vlog("transcribe attempt %d: %r" % (attempt + 1, e))
            heard = None
            time.sleep(1.5)
            if no != self._voice_no:
                break
        vlog("transcribed in %.1fs: %r" % (time.monotonic() - t0, text[:60]))
        if no != self._voice_no:  # cancelled meanwhile; another recording may be on
            return
        if text:
            self._db_text_sig.emit(text)
        else:
            self._voice_fail_sig.emit(tr("Nothing was heard.", "Nic nie usłyszałem.") if heard is not None else
                                      tr("Handy did not transcribe the recording in three attempts. Please say it again.",
                                         "Handy nie przepisał nagrania mimo trzech prób. Powiedz to jeszcze raz."))

    def _cancel_recording(self) -> None:
        rec, self._rec = getattr(self, "_rec", None), None
        if rec and rec.poll() is None:
            rec.kill()
            rec.wait()

    def _guard_transcription(self, last_id: int) -> None:
        """Until the transcript arrives: keep the bar focused so Handy pastes into it.
        If the paste still goes elsewhere, take the text from Handy's history database."""
        import time
        end = time.monotonic() + 25
        seen_at = None
        time.sleep(0.25)
        while time.monotonic() < end and self.bar.voice_state == "transcribing":
            t0 = time.monotonic()
            try:
                if not kwin.bar_active(0.8):
                    vlog("guard: focus moved, taking it back")
                    kwin.activate_bar(0.8)
                    self._focus_sig.emit()
            except Exception as e:
                vlog("guard: kwin %s after %.2fs" % (type(e).__name__, time.monotonic() - t0))
            new_id, text = _handy_last()
            if new_id > last_id:
                if seen_at is None:
                    seen_at = time.monotonic()
                elif time.monotonic() - seen_at > 1.6 and self.bar.voice_state == "transcribing":
                    vlog("guard: no paste arrived, using Handy history #%d" % new_id)
                    self._db_text_sig.emit(text)
                    return
            time.sleep(0.1)

    def _focus_bar_then_run(self, command: str, wait: float = 0.0) -> None:
        def work():
            import time
            time.sleep(wait)
            ok = False
            for _ in range(3):
                _quiet(lambda: kwin.activate_bar())
                time.sleep(0.12)
                st = None
                try:
                    st = kwin.state().get("active") or {}
                except Exception:
                    pass
                if kwin.is_bar(st):
                    ok = True
                    break
            self._focus_sig.emit()
            time.sleep(0.05)
            vlog("focus bar ok=%s, running %r" % (ok, command))
            subprocess.Popen(command, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        threading.Thread(target=work, daemon=True).start()

    def _run_dictation(self, command: str, delay: int = 150) -> None:
        QTimer.singleShot(delay, lambda: subprocess.Popen(command, shell=True, stdout=subprocess.DEVNULL,
                                                          stderr=subprocess.DEVNULL, start_new_session=True))

    def _capture_target_then_show(self) -> None:
        try:
            st = kwin.state()
            act = st.get("active")
            if act and not kwin.is_bar(act):
                self.target = act
        except Exception as e:
            print("kwin:", e, file=sys.stderr)
        self._show_sig.emit(None)

    def _show_bar(self, _=None) -> None:
        self._unseen = False
        self.bar.show()
        self.bar.adjustSize()
        self.bar.focus_input()
        self._place_bar()
        QTimer.singleShot(350, self._place_bar)  # the first call can run before KWin has mapped the window
        QTimer.singleShot(150, self.bar.focus_input)
        if not self.cfg["on_top"]:  # it may be covered or minimized
            QTimer.singleShot(150, lambda: self._bg(kwin.activate_bar))
        self._read_limits()
        if getattr(self, "_voice_pending", False):
            self._voice_pending = False
            own = self.cfg.get("dictation_mode", "record") == "record"
            self.bar.start_voice(0 if own else 120)  # our own recording is watched by _watch_recording
            if self.cfg.get("dictation_mode", "record") == "record":
                self._start_recording()
            else:
                self._focus_bar_then_run(self.cfg["dictation_command"], wait=0.3)

    def _on_voice_cancel(self) -> None:
        self._voice_no += 1
        if self.cfg.get("dictation_mode", "record") == "record":
            self._cancel_recording()
        else:
            self._run_dictation(self.cfg["dictation_cancel"], delay=0)
        self._release_voice()

    def _voice_failed(self, msg: str) -> None:
        self.bar.end_voice()
        self.bar.show_message("error", msg)
        self._release_voice()

    # ---- questions: one at a time on the bar, though two agents may be asking ----
    def _on_ask(self, agent, question: str, kind: str) -> None:
        self._asks.append((agent, question, kind))
        if len(self._asks) == 1:
            self._next_ask()

    def _next_ask(self) -> None:
        if self._asks:
            if not self.bar.isVisible():
                self._show_bar()
            elif not self.cfg["on_top"]:
                self._bg(lambda: kwin.call_bar(True))
            self.bar.ask(*self._asks[0][1:])

    def _on_answer(self, what: str) -> None:
        if self._asks:
            if what != "no" and actuation.agent_just_acted():  # with two tasks one could click for the other
                vlog("answer ignored: it came together with the agent's own input")
                return self._next_ask()
            self._asks.pop(0)[0].answer(what)
            self._next_ask()

    def _drop_asks(self, agent) -> None:
        shown = self._asks[0] if self._asks else None
        self._asks = [q for q in self._asks if q[0] is not agent]
        if shown is not None and shown[0] is agent:
            self.bar.close_ask()
            self._next_ask()

    def _on_busy(self, agent, busy: bool) -> None:
        if not busy:
            self._read_limits()
            self._drop_asks(agent)
            if agent.last_task:
                self._last_done, agent.last_task = agent.last_task, None
        # the thread that reports "not busy" is still ending, so go by the signals
        self._working = getattr(self, "_working", set()) - {agent.WEB} | ({agent.WEB} if busy else set())
        busy = bool(self._working)
        self.bar.set_busy(busy)
        self._offer_resume()
        if self.history is not None and self.history.isVisible():
            self.history.reload()
        self.tray.setToolTip(tr("elo_combo: working…", "elo_combo: pracuję…") if busy else f"elo_combo ({self.cfg['shortcut']})")
        if self._unseen and not self.bar.isVisible() and (not busy or agent.WEB):
            self._return_bar()


def _screen_locked() -> bool:
    out = subprocess.run(["busctl", "--user", "call", "org.freedesktop.ScreenSaver", "/ScreenSaver",
                          "org.freedesktop.ScreenSaver", "GetActive"], capture_output=True, text=True, timeout=3).stdout
    return out.strip() == "b true"


HANDY_DB = os.path.expanduser("~/.local/share/com.pais.handy/history.db")


def _handy_last() -> tuple[int, str]:
    """Newest Handy transcript (id, text), read-only."""
    import sqlite3
    try:
        c = sqlite3.connect(f"file:{HANDY_DB}?mode=ro", uri=True, timeout=0.5)
        try:
            row = c.execute("select id, coalesce(post_processed_text, transcription_text) from transcription_history "
                            "order by id desc limit 1").fetchone()
        finally:
            c.close()
        return (int(row[0]), row[1] or "") if row else (0, "")
    except Exception:
        return (0, "")


def vlog(msg: str) -> None:
    import time
    print(time.strftime("%H:%M:%S"), "VOICE", msg, file=sys.stderr, flush=True)


def _quiet(fn):
    try:
        fn()
    except Exception as e:
        print("kwin:", e, file=sys.stderr)


def send_command(name: str) -> bool:
    r = subprocess.run(["busctl", "--user", "call", kwin.SERVICE, kwin.PATH, kwin.IFACE, "command", "s", name],
                       capture_output=True)
    return r.returncode == 0


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "run"
    if cmd in ("toggle", "show", "voice", "stop", "pause", "quiet", "history", "files", "notes", "settings", "quit"):
        if send_command(cmd):
            return 0
        if cmd in ("quit", "stop", "pause", "quiet"):
            return 0
        cmd = "run-show"
    faulthandler.enable()  # a crash in a library leaves the place in the log
    os.environ.setdefault("QT_LINUX_ACCESSIBILITY_ALWAYS_ON", "0")
    app = QApplication(argv[:1])
    app.setApplicationName("elo_combo")
    app.setDesktopFileName("elo_combo")
    app.setQuitOnLastWindowClosed(False)
    holder: dict = {}
    if not kwin.register_service(lambda n: holder["main"].command(n)):
        print(tr("elo_combo is already running.", "elo_combo już działa."), file=sys.stderr)
        send_command("show")
        return 0
    if not kwin.quit_old():
        print(tr("The old version (hyperglide-linux) is still running. Close it and try again.",
                 "Działa jeszcze stara wersja (hyperglide-linux). Zamknij ją i spróbuj ponownie."), file=sys.stderr)
        return 1
    sys.excepthook = lambda *e: traceback.print_exception(*e)  # with the default one PyQt ends the app on any error in a slot
    main_obj = Main(app)
    holder["main"] = main_obj
    main_obj.register_shortcut()
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    timer = QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)  # let Python handle Ctrl+C
    if cmd == "run-show" or "--show" in argv:
        QTimer.singleShot(300, lambda: main_obj.toggle(force_show=True))
    code = app.exec()
    main_obj._cancel_recording()
    _quiet(speech.stop)
    main_obj.agent.close()  # not reset(): the saved task must survive
    main_obj.web.close()
    main_obj.web.browser.close()
    a11y.helper.close()
    capture.close()
    return code
