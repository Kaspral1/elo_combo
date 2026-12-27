"""A separate Chromium browser driven over the DevTools pipe: no real mouse, keyboard or focus is used.

It has its own profile, so it is signed in only where the user signed it in. The pipe (not a
port) keeps other programs on this computer from controlling it.
"""
from __future__ import annotations

import base64
import json
import os
import queue
import shutil
import subprocess
import threading
import time

from PyQt6.QtGui import QImage

from .lang import tr
from .perception import Element, Observation, _clean, thumb

PROFILE = os.path.expanduser("~/.local/share/elo_combo/browser")
BINARIES = ("brave-browser", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")
CLS = "elo_combo-browser"
W, H = 1280, 900
SMALL = 0.75  # screenshot scale unless `look screenshot full`: about half the tokens

MODS = {"alt": 1, "ctrl": 2, "control": 2, "meta": 4, "super": 4, "cmd": 2, "shift": 8}
KEYS = {"enter": ("Enter", "Enter", 13, "\r"), "return": ("Enter", "Enter", 13, "\r"), "tab": ("Tab", "Tab", 9, ""),
        "esc": ("Escape", "Escape", 27, ""), "escape": ("Escape", "Escape", 27, ""), "space": (" ", "Space", 32, " "),
        "backspace": ("Backspace", "Backspace", 8, ""), "delete": ("Delete", "Delete", 46, ""), "del": ("Delete", "Delete", 46, ""),
        "up": ("ArrowUp", "ArrowUp", 38, ""), "down": ("ArrowDown", "ArrowDown", 40, ""),
        "left": ("ArrowLeft", "ArrowLeft", 37, ""), "right": ("ArrowRight", "ArrowRight", 39, ""),
        "home": ("Home", "Home", 36, ""), "end": ("End", "End", 35, ""),
        "pageup": ("PageUp", "PageUp", 33, ""), "pgup": ("PageUp", "PageUp", 33, ""),
        "pagedown": ("PageDown", "PageDown", 34, ""), "pgdn": ("PageDown", "PageDown", 34, "")}
EDIT = {"a": "selectAll", "c": "copy", "v": "paste", "x": "cut", "z": "undo"}

# Runs in an isolated world: the page cannot see or change it.
_COLLECT = r"""(() => {
  const els = [], out = [], H = innerHeight, W = innerWidth; let text = 0;
  const vis = (e, r) => r.width > 1 && r.height > 1 && getComputedStyle(e).visibility !== 'hidden' && e.checkVisibility();
  const short = (s, n) => (s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const name = e => { const by = e.getAttribute('aria-labelledby');
    return short(e.getAttribute('aria-label') || (by && by.split(' ').map(i => (e.getRootNode().getElementById?.(i) || {}).textContent || '').join(' ')) ||
      (e.labels && e.labels[0] && e.labels[0].innerText) || (/^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) ? e.placeholder || e.title || (/submit|button/.test(e.type) ? e.value : '') || e.name
        : e.innerText || e.title || e.alt || (e.querySelector('img[alt]') || {}).alt), 90); };
  const role = e => { const t = e.tagName, r = e.getAttribute('role');
    if (t === 'INPUT') return ({checkbox: 'checkbox', radio: 'radio', submit: 'button', button: 'button', reset: 'button', image: 'button',
      range: 'slider', password: 'password', hidden: '', file: 'file'})[e.type] ?? 'field';
    if (t === 'TEXTAREA' || e.isContentEditable && !(e.parentElement && e.parentElement.isContentEditable)) return 'field';
    if (t === 'SELECT') return 'combobox'; if (t === 'BUTTON' || t === 'SUMMARY') return 'button'; if (t === 'A' && e.href) return 'link';
    return ({button: 'button', link: 'link', tab: 'tab', checkbox: 'checkbox', radio: 'radio', switch: 'switch', menuitem: 'menuitem',
      option: 'item', combobox: 'combobox', textbox: 'field', searchbox: 'field'})[r] || (e.onclick ? 'button' : ''); };
  const add = (e, r, kind, label, value, flags) => { els.push(e);
    out.push({role: kind, name: label, value, flags, x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2)}); };
  const walk = root => { for (const e of root.children || []) {
    if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|SVG)$/i.test(e.tagName)) continue;
    const r = e.getBoundingClientRect(), near = r.bottom > -20 && r.top < H * 1.6;
    const k = role(e);
    if (k && near && vis(e, r)) { const f = [];
      if (e.disabled || e.getAttribute('aria-disabled') === 'true') f.push('disabled'); if (e === document.activeElement) f.push('focused');
      if (e.checked || e.getAttribute('aria-checked') === 'true') f.push('checked'); if (e.getAttribute('aria-selected') === 'true') f.push('selected');
      if (r.top > H || r.bottom < 0) f.push('below the visible part');
      let v = ''; if (k === 'field') v = short(e.value ?? e.innerText, 80);
      if (e.tagName === 'SELECT') v = short((e.selectedOptions[0] || {}).text, 40) + ' | options: ' + short([...e.options].map(o => o.text).join('; '), 200);
      add(e, r, k, name(e), v, f); if (k !== 'field') continue; }
    else if (near && text < 9000 && !k) { let own = ''; for (const n of e.childNodes) if (n.nodeType === 3) own += n.textContent;
      if (own.trim().length > 1 && vis(e, r)) { const t = short(e.children.length && !e.querySelector('a,button,input,select,textarea') ? e.innerText : own, 400);
        text += t.length; add(e, r, /^H[1-6]$/.test(e.tagName) ? 'heading' : 'text', t, '', []);
        if (!e.querySelector('a,button,input,select,textarea,p,div,li')) continue; } }
    if (e.shadowRoot) walk(e.shadowRoot); walk(e); } };
  walk(document.body || document.documentElement); globalThis.__els = els;
  return {url: location.href, title: document.title, y: Math.round(scrollY), max: Math.round(document.documentElement.scrollHeight - H), els: out};
})()"""
_POINT = """(i => { const e = (globalThis.__els || [])[i]; if (!e || !e.isConnected) return null;
  const at = () => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; };
  let p = at(); if (p[0] < 0 || p[1] < 0 || p[0] >= innerWidth || p[1] >= innerHeight) { e.scrollIntoView({block: 'center', behavior: 'instant'}); p = at(); }
  return p; })(%d)"""
_ACTIVE = """(() => { let e = document.activeElement; while (e && e.shadowRoot && e.shadowRoot.activeElement) e = e.shadowRoot.activeElement;
  return e ? (e.type === 'password' ? 'password' : /^(INPUT|TEXTAREA)$/.test(e.tagName) || e.isContentEditable ? 'text' : e.tagName) : ''; })()"""
_SET = """((i, v) => { const e = (globalThis.__els || [])[i]; if (!e || !e.isConnected) return 'gone'; if (e.type === 'password') return 'password';
  if (e.tagName === 'SELECT') { const w = v.trim().toLowerCase(), o = [...e.options];
    const m = o.find(x => x.text.trim().toLowerCase() === w) || o.find(x => x.text.toLowerCase().includes(w)); if (!m) return 'no such option';
    e.value = m.value; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); return 'done'; }
  if (!/^(INPUT|TEXTAREA)$/.test(e.tagName) && !e.isContentEditable) return 'not a text field';
  e.focus(); if (e.select) e.select(); else getSelection().selectAllChildren(e); return 'focused'; })(%d, %s)"""


class BrowserError(Exception):
    pass


PASSWORD_MSG = "password fields are filled in by the user only; tell them to sign in through the tray menu"


def binary() -> str:
    path = os.path.expanduser("~/.local/bin") + ":" + os.environ.get("PATH", "/usr/bin")
    return next((p for b in BINARIES if (p := shutil.which(b, path=path))), "")


class Browser:
    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.visible: subprocess.Popen | None = None  # opened by the user to sign in
        self.url = ""
        self.last_used = 0.0
        self.halt = threading.Event()  # set by Stop: calls end at once instead of waiting for the page
        self.scale = 1.0  # canvas pixels per page pixel in the latest <screen>
        self._notes: list[str] = []

    # ---- process ----
    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _args(self) -> list[str]:
        exe = binary()
        if not exe:
            raise BrowserError(tr("Brave, Chrome or Chromium was not found.", "Nie znalazłem przeglądarki Brave, Chrome ani Chromium."))
        os.makedirs(PROFILE, mode=0o700, exist_ok=True)
        return [exe, "--user-data-dir=" + PROFILE, "--no-first-run", "--no-default-browser-check", "--password-store=basic",
                f"--window-size={W},{H}"]

    def show(self) -> None:
        """Open the same profile in a normal window, for signing in or looking around."""
        if self.visible and self.visible.poll() is None:
            return
        self.close()
        url = self.url if self.url.startswith("http") else "about:blank"
        self.visible = subprocess.Popen([*self._args(), url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        start_new_session=True)

    def start(self) -> None:
        if self.alive():
            return
        if self.visible and self.visible.poll() is None:
            raise BrowserError(tr("First close the task browser window that you opened from the menu.",
                                  "Zamknij najpierw okno przeglądarki zadań, które otworzyłeś z menu."))
        r1, w1 = os.pipe()
        r2, w2 = os.pipe()
        self.proc = subprocess.Popen(
            ["bash", "-c", f'exec "$@" 3<&{r1} 4>&{w2}', "elo_combo-browser", *self._args(), "--headless=new",
             "--remote-debugging-pipe", "about:blank"], pass_fds=(r1, w2), stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        os.close(r1)
        os.close(w2)
        self._w, self._id, self._wait = w1, 0, {}
        self._lock = threading.Lock()
        self._opened: queue.Queue = queue.Queue()
        self._closed: set[str] = set()
        self._session = self._target = ""
        threading.Thread(target=self._read, args=(r2, self._wait), daemon=True).start()
        try:
            self._call("Target.setDiscoverTargets", {"discover": True}, root=True)
            self._call("Browser.setDownloadBehavior", {"behavior": "deny"}, root=True)
            pages = [t for t in self._call("Target.getTargets", root=True)["targetInfos"] if t["type"] == "page"]
            self._attach(pages[0]["targetId"] if pages else
                         self._call("Target.createTarget", {"url": "about:blank"}, root=True)["targetId"])
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        proc, self.proc = self.proc, None
        if proc and proc.poll() is None:
            try:
                self._send("Browser.close", {}, "")
                proc.wait(4)
            except (OSError, subprocess.TimeoutExpired):
                proc.terminate()
        if proc:
            try:
                os.close(self._w)
            except OSError:
                pass

    # ---- protocol ----
    def _read(self, fd: int, waiting: dict) -> None:
        buf = b""
        try:
            with os.fdopen(fd, "rb", buffering=0) as f:
                while chunk := f.read(1 << 16):
                    buf += chunk
                    while b"\0" in buf:
                        raw, buf = buf.split(b"\0", 1)
                        m = json.loads(raw)
                        if "id" in m:
                            if q := waiting.pop(m["id"], None):
                                q.put(m)
                        else:
                            self._event(m)
        except OSError:  # closed while a dialog was being answered
            pass
        finally:
            for q in list(waiting.values()):
                q.put({"error": {"message": "the browser closed"}})

    def _event(self, m: dict) -> None:  # reader thread: never wait for a reply here
        p, name = m.get("params", {}), m.get("method")
        if name == "Target.targetCreated" and p["targetInfo"]["type"] == "page" and p["targetInfo"].get("openerId"):
            self._opened.put(p["targetInfo"]["targetId"])
        elif name == "Target.targetDestroyed":
            self._closed.add(p["targetId"])
        elif name == "Page.javascriptDialogOpening":
            ok = p.get("type") in ("alert", "beforeunload")
            self._notes.append(f'The page showed a dialog "{_clean(p.get("message"), 200)}"; it was {"accepted" if ok else "cancelled"}.')
            self._send("Page.handleJavaScriptDialog", {"accept": ok}, m.get("sessionId", ""))

    def _send(self, method: str, params: dict, session: str, q=None) -> None:
        with self._lock:
            self._id += 1
            msg = {"id": self._id, "method": method, "params": params}
            if session:
                msg["sessionId"] = session
            if q is not None:
                self._wait[self._id] = q
            data = json.dumps(msg).encode() + b"\0"
            while data:
                data = data[os.write(self._w, data):]

    def _halted(self) -> None:
        if self.halt.is_set():
            raise BrowserError(tr("the task was stopped", "zadanie zostało zatrzymane"))

    def _call(self, method: str, params: dict | None = None, root: bool = False, timeout: float = 20) -> dict:
        q: queue.Queue = queue.Queue()
        end = time.monotonic() + timeout
        try:
            self._send(method, params or {}, "" if root else self._session, q)
            while True:
                self._halted()
                try:
                    m = q.get(timeout=max(0.01, min(0.2, end - time.monotonic())))
                    break
                except queue.Empty:
                    if time.monotonic() >= end:
                        raise
        except OSError:
            raise BrowserError(tr("the task browser closed", "przeglądarka zadań się zamknęła"))
        except queue.Empty:
            raise BrowserError(tr(f"the task browser does not respond ({method})", f"przeglądarka zadań nie odpowiada ({method})"))
        if "error" in m:
            raise BrowserError(m["error"].get("message", "error"))
        return m.get("result", {})

    def _attach(self, target: str) -> None:
        self._target = target
        self._session = self._call("Target.attachToTarget", {"targetId": target, "flatten": True}, root=True)["sessionId"]
        self._call("Page.enable")
        self._call("Emulation.setDeviceMetricsOverride", {"width": W, "height": H, "deviceScaleFactor": 1, "mobile": False})

    def _follow_tabs(self) -> None:
        """Switch to a tab the page opened; go back when the current one closes."""
        latest = ""
        while not self._opened.empty():
            latest = self._opened.get()
        if latest and latest not in self._closed:
            self._attach(latest)
        elif self._target in self._closed:
            pages = [t for t in self._call("Target.getTargets", root=True)["targetInfos"] if t["type"] == "page"]
            self._attach(pages[-1]["targetId"] if pages else
                         self._call("Target.createTarget", {"url": "about:blank"}, root=True)["targetId"])

    def _eval(self, js: str, fresh: bool = False):
        if fresh:
            frame = self._call("Page.getFrameTree")["frameTree"]["frame"]["id"]
            self._ctx = self._call("Page.createIsolatedWorld", {"frameId": frame, "worldName": "elo_combo"})["executionContextId"]
        r = self._call("Runtime.evaluate", {"expression": js, "contextId": self._ctx, "returnByValue": True})
        if "exceptionDetails" in r:
            raise BrowserError("page script failed: " + str(r["exceptionDetails"].get("text", ""))[:100])
        return r.get("result", {}).get("value")

    def settle(self, limit: float = 8.0) -> None:
        end = time.monotonic() + limit
        time.sleep(0.25)
        while time.monotonic() < end:
            try:
                self._follow_tabs()
                if self._eval("document.readyState", fresh=True) == "complete":
                    time.sleep(0.25)
                    return
            except BrowserError:
                if not self.alive() or self.halt.is_set():
                    raise
            time.sleep(0.15)

    # ---- what the model sees ----
    def page_text(self) -> str:
        """The whole page as text, for a file; the model does not have to read it."""
        self.start()
        self.settle()
        d = self._eval("({t: document.title, u: location.href, b: document.body ? document.body.innerText : ''})", fresh=True)
        if not d or not d["b"].strip():
            raise BrowserError("the page has no text")
        return f"# {d['t']}\n{d['u']}\n{time.strftime('%Y-%m-%d %H:%M')}\n\n{d['b'].strip()}\n"

    def observe(self, screenshot: bool = False, full: bool = False, small: float = SMALL, note: str = "") -> Observation:
        self.start()
        self.last_used = time.monotonic()
        self.settle()
        d = self._eval(_COLLECT, fresh=True) or {"url": "", "title": "", "y": 0, "max": 0, "els": []}
        self.url = d["url"]
        k = self.scale = min(1.0, small) if screenshot and not full else 1.0
        elements, lines = {}, []
        for i, e in enumerate(d["els"][:260]):
            elements[i + 1] = Element(i + 1, None, e["role"], e["name"], e["x"], e["y"], e["x"], e["y"])
            n = 400 if e["role"] == "text" else 90
            lines.append(f'#{i + 1} {e["role"]} "{_clean(e["name"], n)}"' + (f' value="{_clean(e["value"], 260)}"' if e["value"] else "")
                         + f' @{round(e["x"] * k)},{round(e["y"] * k)}' + (f' ({", ".join(e["flags"])})' if e["flags"] else ""))
        image = None
        if screenshot:
            image = base64.b64decode(self._shot(k))
        head = [f'<screen time="{time.strftime("%H:%M:%S")}">', f'app: background browser  page: "{_clean(d["title"], 90)}"',
                f'url: {_clean(d["url"], 200)}', f'canvas: {round(W * k)}x{round(H * k)}  scrolled {d["y"]} of {max(0, d["max"])} px']
        head += [*self._notes, note] if note else self._notes
        self._notes = []
        head += ["elements:", *lines] if lines else ["elements: (none; `open \"https://…\"` loads a page)"]
        if image:
            head.append("(screenshot attached, same pixel space as canvas)")
        head.append("</screen>")
        win = {"cls": CLS, "caption": d["title"], "client": {"x": 0, "y": 0, "w": W, "h": H}}
        return Observation("\n".join(head), elements, win, k, image, self.snapshot())

    def _shot(self, scale: float, kind: dict = {"format": "jpeg", "quality": 75}) -> str:
        """Base64 picture of the visible part of the page."""
        at = self._call("Page.getLayoutMetrics")["cssVisualViewport"]
        clip = {"x": at["pageX"], "y": at["pageY"], "width": W, "height": H, "scale": scale}
        return self._call("Page.captureScreenshot", {**kind, "clip": clip})["data"]

    def snapshot(self) -> bytes | None:
        return thumb(QImage.fromData(base64.b64decode(self._shot(0.25, {"format": "png"}))))

    # ---- actions ----
    def open(self, url: str) -> None:
        self.start()
        u = url.strip()
        if "://" not in u and not u.startswith("about:"):
            u = "https://" + u
        if not u.startswith(("https://", "http://")):
            raise BrowserError("only http and https pages can be opened here")
        r = self._call("Page.navigate", {"url": u}, timeout=30)
        if r.get("errorText") and r["errorText"] != "net::ERR_ABORTED":
            raise BrowserError("the page did not load: " + r["errorText"])
        self.settle(15)

    def point(self, target: str) -> tuple[float, float]:
        if not target.startswith("#"):
            x, y = target.split(",")
            return float(x) / self.scale, float(y) / self.scale
        p = self._eval(_POINT % (int(target[1:]) - 1))
        if not p:
            raise BrowserError(f"{target} is no longer on the page")
        return p[0], p[1]

    def _mouse(self, kind: str, x: float, y: float, **kw) -> None:
        self._call("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **kw})

    def click(self, target: str, button: str = "left", count: int = 1, mods: int = 0) -> None:
        x, y = self.point(target)
        self._mouse("mouseMoved", x, y)
        for n in range(1, count + 1):
            self._mouse("mousePressed", x, y, button=button, clickCount=n, modifiers=mods)
            self._mouse("mouseReleased", x, y, button=button, clickCount=n, modifiers=mods)

    def move(self, target: str) -> None:
        self._mouse("mouseMoved", *self.point(target))

    def drag(self, a: str, b: str) -> None:
        (x1, y1), (x2, y2) = self.point(a), self.point(b)
        self._mouse("mouseMoved", x1, y1)
        self._mouse("mousePressed", x1, y1, button="left", clickCount=1)
        for i in range(1, 9):
            self._mouse("mouseMoved", x1 + (x2 - x1) * i / 8, y1 + (y2 - y1) * i / 8, button="left", buttons=1)
        self._mouse("mouseReleased", x2, y2, button="left", clickCount=1)

    def scroll(self, direction: str, amount: int, target: str | None = None) -> None:
        x, y = self.point(target) if target else (W / 2, H / 2)
        d = 110 * max(1, min(amount, 50))
        dx, dy = {"up": (0, -d), "down": (0, d), "left": (-d, 0), "right": (d, 0)}.get(direction, (0, d))
        self._mouse("mouseWheel", x, y, deltaX=dx, deltaY=dy)
        time.sleep(0.3)

    def type(self, text: str) -> None:
        if self._eval(_ACTIVE, fresh=False) == "password":
            raise BrowserError(PASSWORD_MSG)
        part = ""
        for ch in text + "\0":
            if ch in "\n\t\0":
                if part:
                    self._call("Input.insertText", {"text": part})
                part = ""
                if ch != "\0":
                    self.key("enter" if ch == "\n" else "tab")
            else:
                part += ch

    def set(self, target: str, text: str) -> None:
        if not target.startswith("#"):
            self.click(target)
            self.key("ctrl+a")
            return self.type(text) if text else self.key("backspace")
        r = self._eval(_SET % (int(target[1:]) - 1, json.dumps(text)))
        if r == "focused":
            self._call("Input.insertText", {"text": text}) if text else self.key("backspace")
        elif r != "done":
            raise BrowserError({"password": PASSWORD_MSG, "gone": f"{target} is no longer on the page"}.get(r, f"{target}: {r}"))

    def key(self, chord: str) -> None:
        chord, _, rep = chord.partition("*")
        parts = [p for p in chord.lower().split("+") if p]
        mods = sum({MODS[p] for p in parts if p in MODS})
        keys = [p for p in parts if p not in MODS]
        if len(keys) != 1:
            raise BrowserError(f"unknown key '{chord}'")
        k = keys[0]
        if k == "f5" or (k == "r" and mods == 2):
            self._call("Page.reload")
            return self.settle()
        if mods == 1 and k in ("left", "right"):
            h = self._call("Page.getNavigationHistory")
            i = h["currentIndex"] + (1 if k == "right" else -1)
            if 0 <= i < len(h["entries"]):
                self._call("Page.navigateToHistoryEntry", {"entryId": h["entries"][i]["id"]})
                self.settle()
            return
        if mods & 2 and k in ("t", "l", "w", "n", "s", "p", "f"):
            raise BrowserError(f"{chord} does nothing here; use open \"https://…\" and the element list")
        if k in KEYS:
            key, code, vk, text = KEYS[k]
        elif len(k) == 1:
            key, code, vk, text = k, ("Key" + k.upper() if k.isalpha() else ""), ord(k.upper()), k
            if mods & 8:
                key = text = k.upper()
        else:
            raise BrowserError(f"unknown key '{k}'")
        if text and not mods & 7 and k != "enter" and k != "return" and self._eval(_ACTIVE) == "password":
            raise BrowserError(PASSWORD_MSG)
        p = {"key": key, "code": code, "windowsVirtualKeyCode": vk, "modifiers": mods}
        for _ in range(max(1, min(int(rep), 50)) if rep.isdigit() else 1):
            down = dict(p, type="keyDown" if text and not mods & 7 else "rawKeyDown")
            if text and not mods & 7:
                down["text"] = text
            if mods == 2 and k in EDIT:
                down["commands"] = [EDIT[k]]
            self._call("Input.dispatchKeyEvent", down)
            self._call("Input.dispatchKeyEvent", dict(p, type="keyUp"))
