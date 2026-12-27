"""The agent loop: observe -> ask the model -> run its commands as they stream in -> repeat."""
from __future__ import annotations

import itertools
import queue
import sys
import threading
import time
import traceback

from PyQt6.QtCore import QObject, pyqtSignal

from .lang import tr
from . import access, activity, actuation, apikey, browser, capture, history, kwin, macros, perception, phrases, prompt, providers, tasks, usage, workspace
from .model import ModelError
from .browser import Browser, BrowserError
from .parser import FILES, QUERIES, TARGET, Command, ParseError, body_start, parse

MAX_STEPS = 80             # "max_steps"; 0: no limit
MAX_FAILS = 5              # replies in a row of which nothing could be run
COMPACT_AT = 40000        # context tokens after which the conversation is shortened ("compact_tokens")
KEEP_SESSION_S = 50 * 60  # the provider's cache lives about an hour; later the whole context is paid for again
SETTLED_FRAMES = 6         # about one a second
SHORTEN_MS = 800           # a plain wait at least this long ends early when the screen has changed and is still
QUIET_S = 3                # the user must leave mouse and keyboard alone this long ("quiet_s")
CHANGED_PIXELS = 12        # of a 320x180 thumbnail; a text cursor is about 4


def log(*a) -> None:
    print(time.strftime("%H:%M:%S"), *a, file=sys.stderr, flush=True)


class Stopped(Exception):
    pass


class Declined(RuntimeError):
    pass


class _Look(Exception):
    def __init__(self, screenshot: str):
        self.screenshot = screenshot


class Agent(QObject):
    WEB = False
    status = pyqtSignal(str)            # short "what I'm doing" line
    message = pyqtSignal(str, str)      # kind (say|error|info), text
    ask = pyqtSignal(str, str)          # question, kind: "confirm" | "access" | "access_once"
    waiting_changed = pyqtSignal(bool)  # waiting for something slow; the user can end it
    ask_closed = pyqtSignal()           # the question no longer needs an answer
    busy_changed = pyqtSignal(bool)
    access_asked = pyqtSignal(str)      # this window class needed the user's permission
    access_changed = pyqtSignal(str)    # the user chose "always" for this window class
    usage_changed = pyqtSignal(dict)    # tokens used by the current task

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.session = None
        self._steers: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._answer_ev = threading.Event()
        self._answer = "no"
        self._granted: set[str] = set()  # apps allowed for this task only
        self._refused: set[str] = set()  # apps refused during this task: don't ask again
        self._unattended = False         # started by the schedule: nobody may be there to answer
        self._thread: threading.Thread | None = None
        self.target: dict | None = None
        self.last_obs = None
        self.task_usage = usage.empty()
        self.last_task: dict | None = None  # last finished model task, for "zapisz makro"
        self._rec: dict | None = None
        self._made_with: tuple = ()      # effort and instructions the session was started with
        self._told = perception.Told()   # the screen as the model knows it
        self._place: dict = {}           # the window the agent is working in, after its last look or action
        self._acted = (0.0, "")          # when and what it did last
        self._context = 0                # tokens in the conversation after the last reply
        self._last_reply = 0.0
        self._pause = threading.Event()
        self._pause_why = ""
        self.waiting = False
        self._ready_now = threading.Event()  # the user ended the wait
        self._told_ready = False             # the model has not heard about it yet
        self._watch: activity.Watch | None = None
        self._front: dict | None = None  # the window in front when the user took over; {} if unknown
        # how the window looked in the last <screen>: a picture, or its element lines; None after an action
        self._base: bytes | list | None = None
        self._entry: history.Entry | None = None
        self._replaying = False
        self._long: int | None = None    # the slider's value when the model chose its own, longer wait
        self._plain_wait = 0.0           # seconds of `wait N` in this reply
        self.files = workspace.Workspace(config)
        self._picture: str | None = None  # a picture file the model asked for, for the next message
        self._forget = False  # a new conversation was started while this task was still ending
        self._store = "web" if self.WEB else "desktop"
        # short records of the last tasks, and the one that can be resumed; both survive a restart
        self.memory, self.unfinished = tasks.load(self._store)

    # ---- called from the UI thread ----
    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def submit(self, text: str, target: dict | None, macro: dict | None = None,
               delay: int = 0, resume: dict | None = None) -> None:
        """delay: seconds of warning before a scheduled run. resume: an unfinished task to go on with."""
        if self.busy:
            self._steers.put(text)
            self.message.emit("info", tr("Added to the task: ", "Dodano do zadania: ") + text)
            return
        self.target = target
        self._stop.clear()
        self._forget = False
        self._pause.clear()
        self._told_ready = False
        self._front = None
        self._place = {}
        self._thread = threading.Thread(target=self._run, args=(text, macro, delay, resume), daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._answer = "no"
        self._answer_ev.set()
        session = self.session  # the worker may drop it meanwhile
        if session:
            session.stop()  # kills the generation; context starts fresh next time

    def resume(self, target: dict | None) -> None:
        if self.unfinished and not self.busy:
            self.submit(self.unfinished["instruction"], target, resume=self.unfinished)

    def discard(self) -> None:
        self.unfinished = None
        self._save()

    def _save(self, running: bool = False) -> None:
        tasks.save(self._store, self.memory, self._record() if running else None, self.unfinished)

    def _record(self) -> dict:
        """The running task in a form that is enough to go on with it later."""
        r, win = self._rec, self.target or {}
        return {"instruction": r["instruction"], "steps": self._step_list(40), "replies": r["replies"][-5:],
                "files": r["files"], "notes": r["notes"], "end": r["end"], "time": time.time(),
                "window": {"cls": win.get("cls", ""), "caption": win.get("caption", "")},
                "url": (self._start_place() if self.WEB else "") or r["url"]}

    def _return_to_place(self, task: dict) -> None:
        """Find the window the unfinished task was working in."""
        want = task["window"]
        same = [w for w in kwin.state().get("windows", []) if want["cls"] and w["cls"] == want["cls"]]
        if same:
            self.target = next((w for w in same if w["caption"] == want["caption"]), same[0])

    def answer(self, what: str) -> None:
        """'no' | 'yes' | 'once' | 'always'"""
        if self._watch:
            self._watch.forgive()
        self._answer = what
        self._answer_ev.set()

    def end_wait(self) -> None:
        """What the agent is waiting for is ready, says the user."""
        if self.waiting:
            if self._watch:
                self._watch.forgive()
            self._ready_now.set()

    def revoke(self) -> None:
        """Forget permissions given for the running task."""
        self._granted.clear()

    def reset(self) -> None:
        """A new conversation: forget everything, also a task that is still running."""
        if self.busy:
            self._forget = True
            self.stop()
        self._drop_session()
        self.memory = []
        self.discard()

    def close(self) -> None:
        """The app is closing. A running task stays on disk and can be resumed after the next start."""
        if self._thread and self.busy:
            self.stop()
            self._thread.join(3)
        self._drop_session()

    def _drop_session(self) -> None:
        session, self.session = self.session, None
        if session:
            session.stop()
        self._told = perception.Told()
        self._context = 0

    def reconfigure(self, config: dict) -> None:
        self.config = config
        self.files = workspace.Workspace(config)
        self._drop_session()

    # ---- worker thread ----
    def _session_setup(self) -> tuple:
        return self.config.get("model"), self.config.get("effort", "low"), self.config.get("custom_instructions", ""), self.config.get("claude_login"), apikey.version

    def _session(self):
        if self.session is None:
            self._made_with = self._session_setup()
            self.session = providers.create(self.config.get("model", "sonnet"), self.config.get("effort", "low"),
                                            prompt.build(self.config.get("custom_instructions", ""), web=self.WEB))
            model = self.session.model
            self.session.on_usage = lambda u: self._on_usage(model, u)
        return self.session

    def _on_usage(self, model: str, u: dict) -> None:
        self.task_usage = usage.add(self.task_usage, u)
        self._context = u["input"] + u["cache_read"] + u["output"]
        self._last_reply = time.monotonic()
        log("USAGE", model, u)
        try:
            usage.record(model, u)
        except OSError as e:
            log("USAGE could not be saved:", e)
        self.usage_changed.emit(self.task_usage)

    @property
    def paused(self) -> bool:
        return self._pause.is_set()

    def pause(self, on: bool, why: str = tr("Paused. Click Continue when you are done.", "Pauza. Kliknij Dalej, gdy skończysz.")) -> None:
        """Hold the next step. The model's process and conversation stay as they are."""
        if on and self.busy:
            self._pause_why = why
            self._pause.set()
        elif not on:
            if self._watch:
                self._watch.forgive()
            self._pause.clear()

    def _check(self) -> None:
        if self._pause.is_set() and not self._stop.is_set():
            log("PAUSE")
            self._front = self._front or {}
            self.status.emit(self._pause_why)
            while self._pause.is_set() and not self._stop.is_set():
                time.sleep(0.05)
            log("PAUSE end")
            self.status.emit(tr("Going on…", "Działam dalej…"))
        if self._stop.is_set():
            raise Stopped()

    # ---- sharing the mouse with the user ----
    def _on_touch(self) -> None:
        """The user moved the mouse or pressed a key. Remember the window they interrupted."""
        if self._front is None:
            self._front = {}
            try:
                win = kwin.state().get("active") or {}
                own = not win or access.kind(win["cls"]) == "own"
                if not own and self._place and win["id"] != self._place["id"] and self._acted[1] != "open":
                    win = self._place  # the user is already in another window
                self._front = self.target or {} if own else win
            except Exception:
                pass

    def _yield(self) -> bool:
        """Wait until the user is done, then bring the task window back. False: nobody interrupted."""
        self._check()
        if self._front is None:
            return False
        quiet = float(self.config.get("quiet_s", QUIET_S))
        if self._watch and self._watch.idle() < quiet:
            log("HOLD: the user is using the mouse or keyboard")
            self.status.emit(tr("Waiting until you are done (mouse or keyboard)…", "Czekam, aż skończysz (myszka lub klawiatura)…"))
            while self._watch.idle() < quiet:
                self._check()
                time.sleep(0.05)
            log("HOLD end")
            self.status.emit(tr("Going on…", "Działam dalej…"))
        if self._front.get("id"):
            self.target = self._front
        self._focus_target()
        time.sleep(0.25)
        self._front = None
        return True

    def _ready(self) -> None:
        """Before an action. If the user changed the window meanwhile, the planned action may hit something else:
        then let the model look again, in the same conversation."""
        before = self._base
        if before is None and self._front is not None:
            before = self._snapshot()
            if before is None and self._front.get("id"):
                # Nothing to compare with later, so a new look is needed anyway: have the model think now, not after the wait
                log("the user is elsewhere, looking again meanwhile")
                raise _Look("")
        yielded = self._yield()
        if not self._steers.empty():
            raise _Look("")  # the user said something during the break: the model must hear it before this action
        if yielded and self._moved_on(before):
            log("the window changed during the break, looking again")
            raise _Look("small")

    def _moved_on(self, before: bytes | None) -> bool:
        seen = (self.last_obs.window if self.last_obs else None) or {}
        act = kwin.state().get("active") or {}
        if isinstance(before, list) and act.get("id") == seen.get("id") and self._decide(act.get("cls") or "") == "yes":
            obs = perception.observe(use_ocr=False, small_w=round(seen["client"]["w"] * self.last_obs.scale),
                                     visible=lambda cls: self._decide(cls) == "yes")
            if act.get("client") != seen.get("client") or perception.listed(obs) != before:
                return True
            if self.last_obs.ids:
                obs.ids = self.last_obs.ids
                perception.renumber(obs, obs.ids)
            self.last_obs = obs  # the same list with the same numbers, but the old references are gone
            return False
        if isinstance(before, list):
            return True
        now = self._snapshot()
        return before is None or now is None or act.get("client") != seen.get("client") or \
            perception.changed_pixels(before, now) > 600

    def _peek(self, screenshot: str | bool):
        """Look at the task window while the user is busy, without touching anything. None: not possible now."""
        front = self._front or {}
        st = kwin.state()
        win = next((w for w in st.get("windows", []) if w["id"] == front.get("id") and not w["minimized"]), None)
        if win is None or self._decide(win["cls"]) != "yes":
            return None
        behind = (st.get("active") or {}).get("id") != win["id"]
        if behind and screenshot and not capture.available():
            return None  # spectacle photographs only the window in front
        obs = perception.observe(screenshot=screenshot, use_ocr=self.config.get("ocr", True), full=screenshot == "full",
                                 small_w=int(self.config.get("shot_width", perception.SHOT_SMALL_W)),
                                 visible=lambda cls: self._decide(cls) == "yes", behind=win if behind else None)
        if (obs.window or {}).get("id") != win["id"] or behind and (
                screenshot and not obs.image_jpeg or not obs.thumb and len(obs.elements) < perception.OCR_BELOW):
            return None
        return obs

    def _look_meanwhile(self, screenshot: str | bool):
        """The user has the mouse: keep the hands off, but let the model see the window and think."""
        quiet = float(self.config.get("quiet_s", QUIET_S))
        while self._watch and self._front and self._front.get("id") and self._watch.idle() < quiet:
            self._check()
            obs = self._peek(screenshot)
            if obs:
                log("PEEK while the user is busy", "img" if obs.image_jpeg else "")
                return obs
            self.status.emit(tr("Waiting to look until you leave the task window…", "Czekam z patrzeniem, aż zwolnisz okno zadania…"))
            for _ in range(20):
                if self._watch.idle() >= quiet or self._stop.is_set():
                    break
                time.sleep(0.1)
        return None

    def _focus_target(self) -> None:
        if self.target and self.target.get("id"):
            try:
                kwin.activate(self.target["id"])
                time.sleep(0.12)
            except Exception:
                pass

    def _run(self, instruction: str, macro: dict | None = None, delay: int = 0,
             resume: dict | None = None) -> None:
        log("RESUME" if resume else "TASK", repr(instruction), "target:", (self.target or {}).get("caption"))
        self.task_usage = usage.empty()
        self.busy_changed.emit(True)
        self._granted.clear()
        self._refused.clear()
        self._unattended = delay > 0
        started = time.monotonic()
        self._rec = None
        if not self.WEB and self.config.get("pause_on_input", True):
            self._watch = activity.Watch(self._on_touch)
        try:
            for left in range(delay, 0, -1):
                self.status.emit(tr(f"Macro “{macro['name']}” in {left} s (Esc twice cancels)",
                                    f"Makro „{macro['name']}” za {left} s (2× Esc anuluje)"))
                for _ in range(10):
                    self._check()
                    time.sleep(0.1)
            started = time.monotonic()
            if delay and not self.WEB:
                self.target = kwin.state().get("active")
            self._entry = history.Entry(instruction, self.WEB, self._start_place())
            if macro is None and resume is None and self._instant(instruction):
                self._entry.finish("done")
                self.status.emit(tr("Done without the model (%.1f s)", "Gotowe bez modelu (%.1f s)") % (time.monotonic() - started))
                return
            self._rec = {"instruction": instruction, "app": self._start_place(), "web": self.WEB, "steps": [], "said": False,
                         "replies": [], "end": "not finished", "notes": "", "earlier": [], "url": "", "files": []}
            if resume:  # "said": a macro of half a task would be useless, so save it as a request
                self._rec.update(files=list(resume.get("files", [])), url=resume["url"], replies=list(resume["replies"]), notes=resume["notes"], earlier=list(resume["steps"]), said=True)
                self._return_to_place(resume)
            if self.session and not (macro is None and resume is None and phrases.follows_up(instruction)
                                     and time.monotonic() - self._last_reply < KEEP_SESSION_S
                                     and self._made_with == self._session_setup()):  # changed in the settings
                self._drop_session()
            clean = self.session is None
            text = image = None
            if macro and macro["mode"] == "steps":
                text = self._replay(macro)
                if text is None:
                    self._rec["end"] = "done"
                    self.status.emit(tr("Macro “%s” done without the model (%.1f s)", "Makro „%s” gotowe bez modelu (%.1f s)") % (macro["name"], time.monotonic() - started))
                    return
            if text is None:
                self.status.emit(tr("Looking at the screen…", "Patrzę na ekran…"))
                self._focus_target()
                obs = self._observe(False)
                image = perception.jpeg_b64(obs.image_jpeg) if obs.image_jpeg else None
                seen = self._brief(obs)
                text = prompt.resumed(instruction, resume["notes"], resume["steps"], seen, resume["replies"], self._rec["files"]) if resume \
                    else prompt.task(instruction, seen)
            if clean:
                win = self.target or {}
                about = self.files.overview(" ".join((instruction, win.get("caption", ""), win.get("cls", ""), self._start_place())))
                text = about + "\n\n" + text if about else text
                text = prompt.with_history(text, [m for m in self.memory if not resume or m["instruction"] != instruction])
            else:
                text = "\n\n".join(x for x in (self.files.inbox(news=True), text) if x)
            acted = 0
            fails = 0
            for turn in itertools.count():
                self._check()
                if steer := self._take_steers():  # said while the message below was being prepared
                    self._add_steer(steer)
                    text = prompt.steer(steer, text)
                self.status.emit(tr("Still thinking, without touching the mouse…", "Myślę dalej, ale nie ruszam myszki…") if self._held() else
                                 tr("Thinking…", "Myślę…") if turn == 0 else tr(f"Step {turn + 1}…", f"Krok {turn + 1}…"))
                outcome = self._turn(text, image)
                self._check()
                if outcome["done"] and self._steers.empty():
                    self._rec["end"] = "done"
                    if macro is None:
                        self.last_task = self._rec
                    break
                self._rec["steps"].append({"verb": "look"})
                acted += not outcome["idle"]  # waiting for a slow page does not use up the steps
                limit = int(self.config.get("max_steps", MAX_STEPS))  # read each time: it can be changed during a task
                if limit and acted >= limit:
                    self.message.emit("error", tr("Stopped after %d steps. Resume goes on from here, and the limit can be changed in the settings (⚙).",
                                                  "Zatrzymałem się po %d krokach. Wznów rusza dalej od tego miejsca, a limit "
                                               "zmienisz w ustawieniach (⚙).") % acted)
                    break
                if limit and turn + 1 >= limit * 5:
                    self.message.emit("error", tr("Stopped: waited too long for the screen to change.",
                                                  "Przerwałem: za długo czekam na zmianę na ekranie."))
                    break
                fails = fails + 1 if not outcome["ran"] and (outcome["error"] or outcome["format_problems"]) else 0
                if fails >= MAX_FAILS:  # without a step limit this could go on and use tokens for ever
                    self.message.emit("error", tr("Stopped: nothing worked %d times in a row.", "Przerwałem: %d razy z rzędu nic się nie udało.") % fails)
                    break
                # pick up steering instructions
                steer = self._take_steers()
                if outcome["only_waited"]:  # looking again at the same screen would tell the model nothing
                    self._wait_change(45, self._plain_wait)
                answers = "\n\n".join(outcome["answers"])
                compact = self._context > self.config.get("compact_tokens", COMPACT_AT)
                if answers and outcome["blind"] and not compact and not outcome["error"]:
                    # nothing was done on the screen since the last look, so a new one would only cost tokens
                    image, self._picture = self._picture, None
                    text = prompt.answered(answers)
                    if steer:
                        self._add_steer(steer)
                        text = "\n\n".join(x for x in (self.files.inbox(news=True), prompt.steer(steer, text)) if x)
                    continue
                notes = self._notes() if compact else ""
                self.status.emit(tr("Looking at the screen…", "Patrzę na ekran…"))
                obs = self._observe(outcome["screenshot"])
                image = perception.jpeg_b64(obs.image_jpeg) if obs.image_jpeg else None
                if compact:
                    log("COMPACT at", self._context, "tokens; notes:", notes[:300].replace("\n", " "))
                    self._drop_session()
                seen = self._brief(obs)
                if steer:
                    self._add_steer(steer)
                    text = prompt.steer(steer, seen)
                elif outcome["format_problems"] and not outcome["ran"]:
                    text = prompt.format_reminder(seen, outcome["format_problems"])
                else:
                    text = prompt.continuation(seen, outcome["error"])
                if compact:
                    self._rec["notes"] = notes or self._rec["notes"]
                    text = prompt.resumed(self._rec["instruction"], notes, self._step_list(40), seen, files=self._rec["files"])
                    text = "\n\n".join(x for x in (self.files.inbox(), text) if x)
                    if outcome["error"]:
                        text += f"\nThe last command failed: {outcome['error']}."
                if self._told_ready:
                    text += "\n\nThe user ended the wait: what you were waiting for is ready. Go on without waiting for it again."
                    self._told_ready = False
                if answers:
                    text = prompt.answered(answers, text)
                    image, self._picture = self._picture or image, None
                if steer:
                    text = "\n\n".join(x for x in (self.files.inbox(news=True), text) if x)
            self.status.emit((tr("Done (%.0f s)", "Gotowe (%.0f s)") if self._rec["end"] == "done" else tr("Stopped (%.0f s)", "Przerwano (%.0f s)")) % (time.monotonic() - started))
        except Stopped:
            self._drop_session()  # its process was killed; the record below carries the context over
            self.status.emit(tr("Stopped", "Zatrzymano"))
        except Declined:
            if self._rec:
                self._rec["end"] = "declined by the user"
            self._drop_session()  # the rest of its reply was not read
            self.status.emit(tr("Cancelled", "Anulowano"))
        except (ModelError, BrowserError) as e:
            if self._stop.is_set():  # stopping kills the model process, which looks like a failure
                self._drop_session()
                self.status.emit(tr("Stopped", "Zatrzymano"))
                return
            if self._entry:
                self._entry.add("error", str(e))
            self.message.emit("error", str(e))
            self.status.emit(tr("Error", "Błąd"))
        except Exception as e:  # keep the app alive
            traceback.print_exc()
            log("ERROR", e)
            if self._entry:  # not there yet when a scheduled run fails at its start
                self._entry.add("error", f"{type(e).__name__}: {e}")
            self.message.emit("error", f"{type(e).__name__}: {e}")
            self.status.emit(tr("Error", "Błąd"))
        finally:
            if self._watch:
                self._watch.stop()
                self._watch = None
            self._pause.clear()
            if self.WEB:
                self.browser.halt.clear()  # notes and the next task use it again
            if self._entry and self._rec:
                self._entry.finish(self._rec["end"])
            self._entry = None
            if self._forget:
                self.memory, self.unfinished = [], None
            elif self._rec and (self._rec["steps"] or self._rec["replies"] or self._rec["files"] or resume):
                r = self._record()
                self.memory = [*[m for m in self.memory if not resume or m["instruction"] != instruction], tasks.brief(r)][-3:]
                if r["end"] == "not finished":
                    self.unfinished = r
                elif resume or r["end"] == "done" and phrases.follows_up(instruction):
                    self.unfinished = None
            if self._rec:
                self._save()  # always: the copy of the running task on the disk must not outlive it
            while not self._steers.empty():
                self._steers.get()
            self.busy_changed.emit(False)

    def _take_steers(self) -> str:
        said = []
        while not self._steers.empty():
            said.append(self._steers.get())
        return "\n".join(said)

    def _add_steer(self, steer: str) -> None:
        self._rec["instruction"] += "\n" + steer
        self._entry.add("user", steer)

    # ---- the agent's own folder: nothing here needs the screen, the mouse or the user's permission ----
    def _file_command(self, c: Command) -> str | None:
        """Runs write, append, read, files, run, keep and history. Returns the answer for the model, if there is one."""
        v, a, ws = c.verb, [str(x) for x in c.args], self.files
        self._rec["said"] = True  # recorded steps would repeat old contents: a macro of this task asks the model
        if v in ("write", "append", "keep"):
            if v == "keep":
                if not self.WEB:
                    raise RuntimeError("keep works only in the background browser")
                a = [a[0], self.browser.page_text()]
            self._wrote(ws.write(a[0], a[1], append=v == "append"), v, len(a[1]))
            return None
        try:
            if v == "history":
                self.status.emit(tr("Searching the history…", "Szukam w historii…"))
                found = history.for_model(" ".join(a), self._entry.path)
            elif v == "files":
                self.status.emit(tr("Searching my files…", "Szukam w swoich plikach…"))
                found = ws.files(" ".join(a))
            elif v == "read":
                self.status.emit(tr("Reading the file ", "Czytam plik ") + a[0])
                if ws.is_image(a[0]):
                    data, size = perception.file_image(ws.image(a[0]))
                    self._picture = perception.jpeg_b64(data)
                    found = f"the attached picture, {size} (not the screen)"
                else:
                    found = ws.read(a[0], int(a[1]) if len(a) > 1 and a[1].isdigit() else 1)
            else:
                self.status.emit(tr("Running the script ", "Uruchamiam skrypt ") + a[0])
                out = a[a.index(">") + 1] if ">" in a[:-1] else ""
                found = ws.run(a[0], a[1:a.index(">")] if ">" in a else a[1:], out, self._stop.is_set)
                if out and "bytes saved in" in found.split("\n")[0]:
                    self._wrote(out, "run", 0)
        except (workspace.FileError, OSError, ValueError) as e:
            found = f"error: {e}"
        self._entry.add("step", c.raw[:200])
        return f"{c.raw[:200]}\n{found}"

    def _wrote(self, name: str, verb: str, n: int) -> None:
        self._entry.add("step", f"{verb} {name}" + (f" ({n} characters)" if n else ""))
        self._rec["files"] = [*[f for f in self._rec["files"] if f != name], name][-30:]
        self.message.emit("info", tr("Saved the file ", "Zapisałem plik ") + name)

    # ---- saving tokens ----
    def _brief(self, obs) -> str:
        """The look as text for the model, without what it already has in this conversation."""
        text = self._told.brief(obs)
        if len(text) < len(obs.text):
            log("BRIEF %d of %d characters" % (len(text), len(obs.text)))
        return text

    def _step_list(self, n: int) -> list[str]:
        """The last steps in words: `click button "Nowy"` instead of an id that means nothing later."""
        out = list(self._rec["earlier"])
        for s in self._rec["steps"]:
            if s["verb"] in ("look", "wait"):
                continue
            out.append(_in_words(s, 120))
        return out[-n:]

    def _notes(self) -> str:
        """Ask for notes before the conversation is dropped. Without them the step list has to do."""
        self.status.emit(tr("Shortening the conversation…", "Skracam rozmowę…"))
        try:
            out = "".join(self._session().send(prompt.NOTES))
        except ModelError as e:
            log("NOTES failed:", e)
            out = ""
        self._check()
        return out.strip()[:2000]

    def _snapshot(self) -> bytes | None:
        win = self.target or {}
        if self._decide(win.get("cls") or "") != "yes":
            return None
        return perception.snapshot(win, lambda cls: self._decide(cls) == "yes")

    def _quick_snapshot(self) -> bytes | None:
        """For short waits: _snapshot can take half a second, which would make them longer instead of shorter."""
        win = self.target or {}
        return perception.quick_snapshot(win) if self._decide(win.get("cls") or "") == "yes" else None

    def _in_front(self) -> bool:
        return (kwin.state().get("active") or {}).get("id") == (self.target or {}).get("id")

    def _check_every(self) -> int:
        """Seconds from the slider in the bar, read again on every step so that moving it works at once.
        0: automatic, the model's own limits. Recorded macros keep their own waits."""
        slider = int(self.config.get("check_s", 2))
        if self._long is not None and slider != self._long:
            self._long = None  # moved during a long wait: the user's word goes first
        return 0 if self._replaying or self._long is not None else slider

    def _waits(self, on: bool) -> None:
        self._ready_now.clear()
        self.waiting = on
        self.waiting_changed.emit(on)

    def _ended_by_user(self) -> bool:
        if self._ready_now.is_set() and not self._told_ready:
            log("WAIT ended by the user")
            self._told_ready = True
        return self._ready_now.is_set()

    def _wait_change(self, limit: float, spent: float = 0) -> bool:
        self._waits(True)
        try:
            return self._watch_screen(limit, spent)
        finally:
            self._waits(False)

    def _watch_screen(self, limit: float, spent: float) -> bool:
        """Watch the screen without the model until it differs from what the model saw last and is still again,
        at most `limit` seconds, or as long as the slider says. Returns False when the time ran out."""
        started = time.monotonic()
        before = (self.last_obs.thumb if self.last_obs else None) or self._snapshot()
        frames, changed, calm, away, need = [], False, False, 0, SETTLED_FRAMES
        while self._steers.empty() and not self._ended_by_user():  # a new remark ends the wait
            for _ in range(10):
                every = self._check_every()
                left = (every - spent if every else limit) - (time.monotonic() - started)
                if left <= 0 or self._ready_now.is_set():
                    break
                self._check()
                time.sleep(min(0.1, left))
            if left <= 0 or self._ended_by_user():
                break
            self.status.emit((tr("This will take a while, so I will look in %s at the latest", "To potrwa, więc sprawdzę najpóźniej za %s") if self._long is not None else
                              tr("Waiting for the screen to change, I will look in %s at the latest",
                                 "Czekam na zmianę na ekranie, sprawdzę najpóźniej za %s")) % _span(left))
            now = self._snapshot()
            if not self._in_front():
                away += 1
                if away % 15 == 0 and self._front is None:  # the result cannot be seen from here; the task needs its window anyway
                    self._focus_target()
                    need = 3  # it had plenty of time; look briefly, someone is using the computer
            if now is None:
                frames = []
                continue
            before = before or now
            frames = [*frames, now][-SETTLED_FRAMES:]
            changed = perception.changed_pixels(before, now) >= CHANGED_PIXELS
            quick = 3 if 0 < every <= 10 else need
            calm = changed and len(frames) >= quick and perception.settled(frames[-quick:] if quick < need else frames)
            if calm:
                break
        log("WAIT %.0fs" % (time.monotonic() - started), "changed" if changed else "no change", "every=%s" % self._check_every(),
            f"(another window in front {away}x)" if away else "")
        if away and self._front is None:  # else the next step waits for the user first
            self._focus_target()
        return calm

    def _start_place(self) -> str:
        return (self.target or {}).get("cls", "")

    # ---- permissions ----
    def _ask_user(self, question: str, kind: str) -> str:
        self._answer_ev.clear()
        self._answer = "no"
        self.status.emit(tr("Waiting for your decision", "Czekam na Twoją decyzję"))
        self.ask.emit(question, kind)
        if not self._answer_ev.wait(300 if self._unattended else None):
            self.ask_closed.emit()
            self.message.emit("error", tr("Nobody answered for 5 minutes, so I skipped: ", "Nikt nie odpowiedział przez 5 minut, więc pominąłem: ") + question)
        if self._entry:
            self._entry.add("confirm", question)
            self._entry.add("answer", {"no": tr("no", "nie"), "yes": tr("yes", "tak"), "once": tr("this time", "tym razem"), "always": tr("always", "zawsze")}[self._answer])
        self._check()
        return self._answer

    def _decide(self, cls: str) -> str:
        if cls.lower() in self._refused:
            return "no"
        return access.decide(cls, self.config.setdefault("access", dict(access.DEFAULT)), self._granted)

    def _may_use(self, cls: str) -> bool:
        """Ask when needed. False: the app stays closed to the agent."""
        d = self._decide(cls)
        if d == "ask":
            name = access.label(cls)
            keep = access.can_remember(cls)
            a = self._ask_user(tr(f"May elo_combo see and operate the app “{name}”?", f"Czy elo_combo może widzieć i obsługiwać aplikację „{name}”?"),
                               "access" if keep else "access_once")
            log("ACCESS", cls, a)
            if keep:
                self.access_asked.emit(cls.lower())
            if a == "always" and keep:
                self.access_changed.emit(cls.lower())
                self._granted.add(cls.lower())  # the settings are saved on the UI thread
            elif a in ("once", "always"):
                self._granted.add(cls.lower())
            else:
                self._refused.add(cls.lower())
                return False
            self._focus_target()
            return True
        return d == "yes"

    def _guard(self, win: dict | None) -> None:
        cls = (win or {}).get("cls") or ""
        if not self._may_use(cls):
            raise RuntimeError(f"the user has not allowed using {access.label(cls) if cls else 'this window'}")

    def _guard_active(self) -> dict | None:
        """Before keys: they go to whatever window has the focus right now. Returns that window."""
        win = kwin.state().get("active")
        if win and access.kind(win["cls"]) == "own":  # the user clicked our bar meanwhile
            self._focus_target()
            win = kwin.state().get("active")
        self._guard(win)
        return win

    def _guard_point(self, x: int, y: int) -> None:
        win = kwin.window_at(x, y)
        seen = self.last_obs.window if self.last_obs else None
        if win and seen and not win["normal"] and win["pid"] == seen["pid"] and access.kind(win["cls"]) == "app":
            win = seen  # a menu or tooltip can have another class than its app ("kwrite" for "org.kde.kwrite")
        self._guard(win)

    def _held(self) -> bool:
        return bool(self._watch and self._front is not None and self._watch.idle() < float(self.config.get("quiet_s", QUIET_S)))

    def _shot(self, wanted: str | bool) -> tuple[str | bool, int, str]:
        """What the settings make of a wish for a screenshot: (which one, its width, a note for the model)"""
        mode, width = self.config.get("screenshots", "auto"), int(self.config.get("shot_width", perception.SHOT_SMALL_W))
        if mode == "never":
            return False, width, "(the user has turned screenshots off: work from the list and the keyboard)" if wanted else ""
        if mode == "always" and not self._replaying:
            wanted = wanted or "small"
        return wanted, width, ""

    def _observe(self, screenshot: str | bool):
        self._check()
        screenshot, width, note = self._shot(screenshot)
        obs = self._look_meanwhile(screenshot)
        if obs:
            log("OBS", obs.text.replace("\n", " | ")[:600], "img" if obs.image_jpeg else "")
            self.last_obs, self.target = obs, obs.window
            self._base = obs.thumb or perception.listed(obs)
            return obs
        self._yield()
        win = kwin.state().get("active")
        if win and access.kind(win["cls"]) == "own":
            self._focus_target()
            win = kwin.state().get("active")
        if win:
            if access.kind(win["cls"]) not in ("own", "secret"):
                self.target = win  # focus returns here after a question
            self._may_use(win["cls"])
        obs = perception.observe(self.target, screenshot=screenshot, small_w=width, note=note, use_ocr=self.config.get("ocr", True),
                                 visible=lambda cls: self._decide(cls) == "yes", full=screenshot == "full")
        log("OBS", obs.text.replace("\n", " | ")[:600], "img" if obs.image_jpeg else "")
        self.last_obs = obs
        self._base = obs.thumb or perception.listed(obs) or None
        if obs.window and not kwin.is_bar(obs.window):
            self.target = self._place = obs.window
        return obs

    def _turn(self, text: str, image_b64: str | None) -> dict:
        out = {"done": False, "screenshot": "", "error": "", "format_problems": [], "ran": 0, "only_waited": False, "answers": [], "blind": False}
        verbs: list[str] = []
        self._plain_wait = 0.0
        buf = ""
        failed = False
        stop_running = False

        text_of: list | None = None  # [command line, end marker, lines] while the text of a file is coming in

        def handle(line: str):
            nonlocal text_of
            if text_of is None:
                start = body_start(line)
                if start is None:
                    return execute(line)
                text_of = [*start, []]
            elif line.strip() == text_of[1]:
                head, _, lines = text_of
                text_of = None
                execute(head, "\n".join(lines) + "\n")
            else:
                text_of[2].append(line.rstrip("\r"))

        def execute(line: str, body: str | None = None):
            nonlocal failed, stop_running
            if failed or stop_running:
                return
            self._check()
            if not self._steers.empty():  # planned before the user's remark
                stop_running = True
                return
            try:
                cmd = parse(line, body)
            except ParseError as e:
                out["format_problems"].append(str(e))
                if line.lstrip("` ").lower().startswith(("write", "append")):  # what follows may be text, not commands
                    failed = True
                    out["error"] = str(e)
                return
            if cmd is None:
                return
            log("CMD", cmd.raw)
            try:
                if cmd.verb in FILES or cmd.verb == "history":
                    self._check()
                    answer = self._file_command(cmd)
                    if answer is not None:
                        out["answers"].append(answer)
                    out["ran"] += 1
                    verbs.append(cmd.verb)
                    self._save(running=True)
                    return
                if out["answers"]:  # written before the answer was known
                    stop_running = True
                    return
                step = self._describe_step(cmd)
                self._exec(cmd)
                out["ran"] += 1
                verbs.append("wait change" if cmd.args[:1] in (["change"], ["long"]) else cmd.verb)
                self._rec["said"] |= cmd.verb in ("say", "note")
                if cmd.verb == "say":
                    self._rec["replies"].append(cmd.args[0])
                    self._entry.add("say", cmd.args[0])
                if step and cmd.verb not in ("wait", "confirm"):
                    self._entry.add("step", _in_words(step))
                if step:
                    self._rec["steps"].append(step)
                self._save(running=True)
            except _Look as lk:
                out["screenshot"] = lk.screenshot
                if cmd.verb == "wait" and step:
                    self._rec["steps"].append(step)  # a macro needs the wait
                stop_running = True
            except _Done:
                out["done"] = True
                stop_running = True
            except Stopped:
                raise
            except Declined as e:
                time.sleep(0.3)  # an answer typed instead of a click arrives right after the "no"
                if self._steers.empty():
                    raise
                failed = True
                out["error"] = str(e)
            except Exception as e:
                failed = True
                out["error"] = f"`{cmd.raw[:80]}`: {e}"
                log("FAIL", out["error"])
                self.message.emit("info", tr("Did not work: ", "Nie wyszło: ") + cmd.raw[:80])

        for delta in self._session().send(text, image_b64):
            self._check()
            buf += delta
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                handle(line)
        if buf.strip():
            handle(buf)
        if text_of is not None and not failed and not stop_running:
            failed = True
            out["error"] = f"`{text_of[0][:80]}`: no line with only {text_of[1]}, so nothing was saved"
        out["blind"] = set(verbs) <= FILES | {"history", "say"}
        if failed:
            out["done"] = False
        elif not out["done"] and not stop_running and out["ran"] == 0 and not out["format_problems"]:
            out["format_problems"].append("empty reply")
        out["idle"] = not (set(verbs) - {"wait", "wait change"} or out["error"] or out["format_problems"])
        out["only_waited"] = bool(verbs) and set(verbs) == {"wait"} and not out["done"]
        return out

    # ---- without the model ----
    def _instant(self, instruction: str) -> bool:
        acts = phrases.instant(instruction, self.target) if self.config.get("instant_commands", True) else None
        if not acts:
            return False
        log("INSTANT", acts)
        for kind, *a in acts:
            if kind == "app":
                self.status.emit(tr("Opening ", "Otwieram ") + a[0])
                if not actuation.open_app_exact(a[0]):
                    return False  # nothing has run yet: the model takes over
            elif kind == "url":
                self.status.emit(tr("Opening ", "Otwieram ") + a[0])
                actuation.open_target(a[0], None)
            else:
                self._focus_target()
                if kind == "key":
                    actuation.press(a[0])
                else:
                    self._scroll_target(*a)
        return True

    def _scroll_target(self, direction: str, amount: int) -> None:
        st = kwin.state()
        c = (st.get("active") or {}).get("client")
        if c and not (c["x"] <= st["cursor"]["x"] < c["x"] + c["w"] and c["y"] + 160 <= st["cursor"]["y"] < c["y"] + c["h"]):
            actuation.move_to(c["x"] + c["w"] // 2, c["y"] + c["h"] // 2)
        actuation.scroll(direction, amount)

    def _describe_step(self, c: Command) -> dict | None:
        """The command as saved in a macro, with its targets described so they can be found again."""
        if c.verb in ("done", "look", "say", "note", "arrow", "highlight", "box", "circle", "draw", "clear"):
            return None
        step = {"verb": c.verb, "args": list(c.args), "raw": c.raw, "targets": {}}
        if c.verb in ("click", "move", "drag", "set", "scroll") and self.last_obs:
            for i, arg in enumerate(c.args[:2]):
                if TARGET.match(str(arg)) and not (c.verb == "set" and i == 1):
                    try:
                        step["targets"][str(i)] = macros.describe_target(arg, self.last_obs)
                    except (KeyError, TypeError):
                        pass  # _exec reports the bad target
        return step

    def _go_to_start(self, macro: dict) -> None:
        steps = macro["steps"]
        if macro["app"] and (not steps or steps[0]["verb"] != "open") and (self.target or {}).get("cls") != macro["app"]:
            actuation.open_target(macro["app"], self.target)
            self.target = None

    def _replay(self, macro: dict) -> str | None:
        """Run the recorded steps. Returns None when all ran, else the prompt for the model to finish."""
        steps, ran = macro["steps"], []
        self._replaying = True
        self._focus_target()
        try:
            self._go_to_start(macro)
            obs = self._observe(False)
            for step in steps:
                self._check()
                if step["verb"] == "look":
                    time.sleep(0.4)
                    obs = self._observe(False)
                    continue
                try:
                    self._ready()
                except _Look:
                    self._observe(False)
                args = list(step["args"])
                for i, d in step["targets"].items():
                    end = time.monotonic() + 5
                    while (found := macros.find_target(d, self.last_obs)) is None:
                        self._check()
                        if time.monotonic() > end:
                            raise RuntimeError("cannot find " + str(d.get("name") or "the recorded point"))
                        time.sleep(0.5)
                        self._observe(False)
                    args[int(i)] = found
                log("MACRO", step["raw"], "->", args)
                self._exec(Command(step["verb"], args, step["raw"]))
                ran.append(step["raw"])
            return None
        except (Stopped, Declined):
            raise
        except Exception as e:
            log("MACRO FAIL", e)
            self.message.emit("info", tr("The macro got stuck, the model will finish it.", "Makro utknęło, kończy je model."))
            return prompt.after_macro(macro["instruction"], self._observe(False).text, ran, str(e))
        finally:
            self._replaying = False

    # ---- commands ----
    def _point(self, target: str):
        """Resolve a target to (element or None, global x, global y)."""
        obs = self.last_obs
        if target.startswith("#"):
            el = obs.elements.get(int(target[1:])) if obs else None
            if el is None:
                raise RuntimeError(f"{target} is not in the latest <screen>")
            return el, el.gx, el.gy
        x, y = (float(v) for v in target.split(","))
        client = (obs.window or {}).get("client") if obs and obs.window else None
        if not client:
            raise RuntimeError("no active window to click in")
        return None, round(client["x"] + x / obs.scale), round(client["y"] + y / obs.scale)

    def _exec(self, c: Command) -> None:
        self._check()
        v, a = c.verb, c.args
        win = self.last_obs.window if self.last_obs else None
        if v == "done":
            raise _Done()
        if v == "look":
            words = [str(x).lower() for x in a]
            raise _Look("" if not words or not words[0].startswith("screen") else "full" if "full" in words else "small")
        if v == "say":
            self.message.emit("say", a[0])
            return
        if v in ("arrow", "highlight", "box", "circle", "note", "draw", "clear"):
            if v == "note" and a:
                self.message.emit("say", a[0])
            elif len(a) > 1 and v != "draw":
                self.message.emit("say", a[1])
            return  # no on-screen drawing on Wayland in this port
        if v == "wait" and a[0] in ("change", "long"):
            started = time.monotonic()
            self._long = int(self.config.get("check_s", 2)) if a[0] == "long" else None
            try:
                calm = self._wait_change(a[1])
            finally:
                self._long = None
            if not calm and time.monotonic() - started < a[1] - 1 and not self._replaying:
                raise _Look("small")  # the slider ended it early: look before doing anything else
            return
        if v == "wait":
            started = time.monotonic()
            if a[0] >= 3000:  # no button for a blink
                self._waits(True)
            calm = perception.Calm(a[0] / 1000) if a[0] >= SHORTEN_MS and not self._replaying and self._front is None else None
            try:
                while (gone := time.monotonic() - started) < a[0] / 1000:
                    self._check()
                    if self._ended_by_user():
                        if self._replaying:
                            return
                        raise _Look("small")
                    if 0 < self._check_every() <= gone:
                        self._plain_wait += gone
                        raise _Look("small")
                    if calm and calm.add(time.monotonic(), self._quick_snapshot()):
                        log("WAIT %.1fs of %.1fs, the screen is still" % (time.monotonic() - started, a[0] / 1000))
                        break
                    time.sleep(0.1 if calm else 0.05)
            finally:
                if self.waiting:
                    self._waits(False)
            self._plain_wait += time.monotonic() - started
            return
        if v == "confirm":
            if self._ask_user(a[0], "confirm") != "yes":
                raise Declined("the user declined: " + a[0])
            self._focus_target()
            return
        self._ready()
        self.status.emit(_describe(c, self.last_obs))
        try:
            self._keep_place()
            self._act(v, a, win)
        finally:
            self._base = None
            self._acted = (time.monotonic(), v)
            if self._watch:
                now = kwin.state().get("active") or {}
                if now and access.kind(now["cls"]) != "own" and self._watch.last < self._acted[0] - 0.5:
                    self._place = now  # its own step may have opened another window

    def _keep_place(self) -> None:
        """The user may have gone to another window since the last step: keys and clicks must not land there."""
        if not self._watch or not self._place or self._watch.last <= self._acted[0]:
            return
        now = kwin.state().get("active") or {}
        if now and now["id"] != self._place["id"] and access.kind(now["cls"]) != "own":
            log("the user is in another window, going back to the task")
            if not kwin.activate(self._place["id"]):
                raise _Look("")
            self.target = self._place
            time.sleep(0.2)

    def _act(self, v: str, a: list, win: dict | None) -> None:
        if v == "key":
            for chord in a:
                self._guard_active()  # a shortcut may have switched windows
                actuation.press(chord)
        elif v == "type":
            win = self._guard_active()
            actuation.type_text(a[0], win)
        elif v == "open":
            if "://" in a[0] or "/" in a[0]:
                win = kwin.state().get("active")  # an earlier command of this reply may have switched windows
                self._guard_browser(win)
            r = actuation.open_target(a[0], win)
            self.message.emit("info", f"open: {r}")
        elif v == "click":
            el, x, y = self._point(a[0])
            opts = [o.lower() for o in a[1:]]
            mods = [o for o in opts if o in ("ctrl", "shift", "alt", "meta", "cmd", "super")]
            mods = ["ctrl" if m == "cmd" else ("meta" if m == "super" else m) for m in mods]
            button = "right" if "right" in opts else ("middle" if "middle" in opts else "left")
            count = 2 if "double" in opts else 1
            if el is not None:
                self._guard(win)
            if el is not None and button == "left" and count == 1 and not mods and actuation.atspi_click(el):
                time.sleep(0.15)
                return
            self._clear_bar(x, y)
            self._guard_point(x, y)
            actuation.pointer_click(x, y, button, count, mods)
            time.sleep(0.12)
        elif v == "move":
            _, x, y = self._point(a[0])
            actuation.move_to(x, y)
        elif v == "drag":
            _, x1, y1 = self._point(a[0])
            _, x2, y2 = self._point(a[1])
            self._guard_point(x1, y1)
            self._guard_point(x2, y2)
            actuation.drag(x1, y1, x2, y2)
        elif v == "scroll":
            rest = list(a)
            if rest and (rest[0].startswith("#") or "," in rest[0]):
                _, x, y = self._point(rest.pop(0))
                actuation.move_to(x, y)
            direction, amount = _scroll_args(rest)
            cur = kwin.state()["cursor"]
            self._guard_point(cur["x"], cur["y"])
            actuation.scroll(direction, amount)
        elif v == "set":
            el, x, y = self._point(a[0])
            self._guard(win)
            if el is not None and actuation.atspi_set_text(el, a[1]):
                return
            if el is None or not actuation.atspi_focus(el):
                self._clear_bar(x, y)
                self._guard_point(x, y)
                actuation.pointer_click(x, y)
            time.sleep(0.08)
            win = self._guard_active()
            actuation.press("ctrl+a")
            if a[1]:
                actuation.type_text(a[1], win)
            else:
                actuation.press("backspace")

    def _guard_browser(self, win: dict | None) -> None:
        cls = (win or {}).get("cls") or ""
        self._guard(win if any(b in cls.lower() for b in actuation.BROWSERS) else {"cls": actuation.default_browser()})

    def _clear_bar(self, x: int, y: int) -> None:
        """Our bar stays on top; if a pointer click would land on it, move it to the other edge."""
        try:
            kwin.run_script(kwin.BAR_JS + """
var ws=workspace.windowList();
for (var i=0;i<ws.length;i++){ var w=ws[i]; if(!isBar(w)) continue; var f=w.frameGeometry;
  if(%d>=f.x && %d<f.x+f.width && %d>=f.y && %d<f.y+f.height){
    var s=null; for (var j=0;j<workspace.screens.length;j++){ var g=workspace.screens[j].geometry;
      if(f.x>=g.x && f.x<g.x+g.width && f.y>=g.y && f.y<g.y+g.height) s=g; }
    if(s){ var top = f.y < s.y + s.height/2;
      w.frameGeometry={x:f.x, y: top ? s.y+s.height-f.height-60 : s.y+12, width:f.width, height:f.height}; } } }
reply(true);
""" % (x, x, y, y))
        except Exception:
            pass


class WebAgent(Agent):
    """The same loop on a separate background browser. It never touches the mouse, keyboard or windows."""
    WEB = True

    def _return_to_place(self, task: dict) -> None:
        if not task["url"].startswith("http"):
            return
        for left in (3, 2, 1, 0):  # after a crash the old browser needs a moment to let go of the profile
            try:
                return self.browser.open(task["url"])
            except BrowserError:
                self._check()
                if not left:
                    raise
                time.sleep(1.5)

    def __init__(self, config: dict):
        super().__init__(config)
        self.browser = Browser()

    def submit(self, *a, **k) -> None:
        if not self.busy:
            self.browser.halt.clear()
        super().submit(*a, **k)

    def stop(self) -> None:
        self.browser.halt.set()  # do not wait for a page that is still loading
        super().stop()

    def _instant(self, instruction: str) -> bool:
        return False

    def _brief(self, obs) -> str:
        return obs.text  # the page finds elements by their number in the last list, so it cannot be changed

    def _focus_target(self) -> None:
        pass

    def _start_place(self) -> str:
        return self.browser.url

    def _snapshot(self) -> bytes | None:
        return self.browser.snapshot()

    _quick_snapshot = _snapshot

    def _in_front(self) -> bool:
        return True

    def _yield(self) -> bool:  # its own browser: the user's mouse does not matter, only the pause button
        self._check()
        self._front = None
        return False

    def _go_to_start(self, macro: dict) -> None:
        steps = macro["steps"]
        if macro["app"].startswith("http") and (not steps or steps[0]["verb"] != "open"):
            self.browser.open(macro["app"])

    def _observe(self, screenshot: str | bool):
        screenshot, width, note = self._shot(screenshot)
        obs = self.last_obs = self.browser.observe(bool(screenshot), screenshot == "full", width / browser.W * 960 / 1120, note)
        log("WEB OBS", obs.text.replace("\n", " | ")[:300], "img" if obs.image_jpeg else "")
        return obs

    def _act(self, v: str, a: list, win: dict | None) -> None:
        b = self.browser
        if v == "key":
            for chord in a:
                b.key(chord)
        elif v == "type":
            b.type(a[0])
        elif v == "open":
            b.open(a[0])
        elif v == "set":
            b.set(a[0], a[1])
        elif v == "move":
            b.move(a[0])
        elif v == "drag":
            b.drag(a[0], a[1])
        elif v == "scroll":
            rest = list(a)
            at = rest.pop(0) if rest and (rest[0].startswith("#") or "," in rest[0]) else None
            b.scroll(*_scroll_args(rest), at)
        elif v == "click":
            opts = [o.lower() for o in a[1:]]
            b.click(a[0], "right" if "right" in opts else "middle" if "middle" in opts else "left",
                    2 if "double" in opts else 1, sum({browser.MODS[o] for o in opts if o in browser.MODS}))


def _in_words(step: dict, n: int = 400) -> str:
    """`click button "Nowy"` instead of an id that means nothing later."""
    line = step["raw"][:n]
    for i, d in step["targets"].items():
        if d.get("name"):
            line = line.replace(str(step["args"][int(i)]), f'{d["role"]} "{d["name"][:50]}"', 1)
    return line


def _span(seconds: float) -> str:
    s = max(1, round(seconds))
    return f"{s} s" if s < 120 else f"{round(s / 60)} min"


class _Done(Exception):
    pass


def _scroll_args(rest: list) -> tuple[str, int]:
    return (rest[0].lower() if rest else "down"), (int(rest[1]) if len(rest) > 1 and rest[1].isdigit() else 3)


def _describe(c: Command, obs) -> str:
    v, a = c.verb, c.args
    if v in ("click", "set", "move") and a and a[0].startswith("#") and obs:
        el = obs.elements.get(int(a[0][1:]))
        if el:
            verb = {"click": tr("Clicking", "Klikam"), "set": tr("Typing in", "Wpisuję w"), "move": tr("Hovering over", "Najeżdżam na")}[v]
            return tr(f"{verb} “{el.name[:40] or el.role}”", f"{verb} „{el.name[:40] or el.role}”")
    return {"click": tr("Clicking", "Klikam"), "type": tr("Typing…", "Piszę…"), "key": tr("Pressing ", "Naciskam ") + " ".join(a),
            "open": tr(f"Opening {a[0] if a else ''}", f"Otwieram {a[0] if a else ''}"), "scroll": tr("Scrolling", "Przewijam"), "drag": tr("Dragging", "Przeciągam"),
            "set": tr("Typing", "Wpisuję"), "move": tr("Moving the pointer", "Przesuwam kursor")}.get(v, v)
