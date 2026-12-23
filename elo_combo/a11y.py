"""Reading and pressing controls through AT-SPI, in a process of its own.

libatspi is not safe to share between threads, and it aborts the whole program when the accessibility bus is gone.
Here that ends only this helper: the app reads the window with OCR instead and starts a new helper next time.
"""
from __future__ import annotations

import json
import os
import selectors
import subprocess
import sys
import threading
import time

REPLY_S = 8.0


class HelperDied(RuntimeError):
    pass


class Helper:
    """The app's side."""

    def __init__(self, module: str = "elo_combo.a11y", exe: str = ""):
        self._module, self._exe = module, exe or sys.executable
        self._lock = threading.Lock()
        self.busy = threading.Lock()  # for callers that need more than one call in a row
        self._proc: subprocess.Popen | None = None
        self.generation = 0  # controls of an older helper or an older <screen> no longer exist

    def _start(self) -> subprocess.Popen:
        if self._proc is None or self._proc.poll() is not None:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            path = os.pathsep.join(p for p in (root, os.environ.get("PYTHONPATH", "")) if p)
            self._proc = subprocess.Popen([self._exe, "-P", "-m", self._module], stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, env={**os.environ, "PYTHONPATH": path})
        return self._proc

    def call(self, **req):
        with self._lock:
            try:
                p = self._start()
                p.stdin.write(json.dumps(req).encode() + b"\n")
                p.stdin.flush()
                buf, end = b"", time.monotonic() + REPLY_S
                with selectors.DefaultSelector() as sel:
                    sel.register(p.stdout, selectors.EVENT_READ)
                    while not buf.endswith(b"\n"):
                        if not sel.select(max(0, end - time.monotonic())):
                            raise HelperDied("reading the controls took too long")
                        part = os.read(p.stdout.fileno(), 1 << 16)
                        if not part:
                            raise HelperDied("the accessibility helper stopped")
                        buf += part
                return json.loads(buf)
            except (OSError, ValueError, HelperDied) as e:
                self.close()
                print(time.strftime("%H:%M:%S"), "HELPER", self._module, req.get("op"), repr(e), file=sys.stderr, flush=True)
                raise HelperDied(str(e)) from e

    def close(self) -> None:
        p, self._proc = self._proc, None
        if p:
            p.kill()
            p.wait()
            p.stdin.close()
            p.stdout.close()

    def tree(self, win: dict, client: dict, scale: float) -> tuple[list, list, int]:
        """(elements, lines, generation); empty when AT-SPI does not work."""
        self.generation += 1
        try:
            r = self.call(op="tree", gen=self.generation, win=win, client=client, scale=scale)
            return r["elements"], r["lines"], self.generation
        except HelperDied:
            return [], [], self.generation

    def act(self, op: str, ref, *args) -> bool:
        """Raises HelperDied when it is unknown whether the action happened, so that it is not simply repeated."""
        if ref is None:
            return False
        return bool(self.call(op=op, gen=ref[0], id=ref[1], args=args))


helper = Helper()

INTERACTIVE = {
    "push button": "button", "button": "button", "toggle button": "toggle", "push button menu": "button",
    "check box": "checkbox", "radio button": "radio", "menu item": "menuitem", "check menu item": "menuitem",
    "radio menu item": "menuitem", "menu": "menu", "link": "link", "entry": "field", "password text": "password",
    "combo box": "combobox", "page tab": "tab", "list item": "item", "tree item": "item", "slider": "slider",
    "spin button": "spinner", "switch": "switch", "search box": "field", "terminal": "terminal",
}
CONTEXT = {"heading": "heading", "label": "text", "static": "text", "alert": "alert", "dialog": "dialog",
           "notification": "notification"}
MAX_ELEMENTS = 220
MENUS = ("menu", "menu item", "check menu item", "radio menu item", "popup menu")
# Text of a web page that belongs to no control. A section holds text only sometimes.
WEB_TEXT = ("paragraph", "section", "static", "table cell", "list item", "caption", "block quote", "text", "panel")
MAX_WEB_TEXT = 3500    # characters in one list
MAX_IMAGES = 40
WALK_BUDGET_S = 2.5


def _clean(s: str | None, n: int = 70) -> str:
    s = (s or "").replace("\n", " ").replace("<", "‹").replace(">", "›").replace('"', "'").strip()
    return s[:n] + ("…" if len(s) > n else "")


# ---- the helper process ----
def main() -> None:
    global Atspi, S
    out = os.fdopen(os.dup(1), "w")
    os.dup2(2, 1)  # libraries must not write into the answers
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    S = Atspi.StateType
    nodes, gen = {}, 0
    for line in sys.stdin:
        r = json.loads(line)
        if r["op"] == "tree":
            nodes, gen = {}, r["gen"]
            answer = _tree(r["win"], r["client"], r["scale"], nodes)
        else:
            node = nodes.get(r["id"]) if r["gen"] == gen else None
            answer = node is not None and bool(_safe(lambda: ACTIONS[r["op"]](node, *r["args"])))
        out.write(json.dumps(answer) + "\n")
        out.flush()


def _tree(win: dict, client: dict, scale: float, nodes: dict) -> dict:
    elements, lines = {}, []
    _app, frame = _find_frame(win)
    if frame is not None:
        fe = _safe(lambda: frame.get_extents(Atspi.CoordType.SCREEN))
        _walk(frame, elements, nodes, lines, client["x"] - (fe.x if fe else 0), client["y"] - (fe.y if fe else 0), client, scale)
    return {"elements": list(elements.values()), "lines": lines}


def _set_text(node, text: str) -> bool:
    tag = (_safe(lambda: node.get_attributes()) or {}).get("tag", "input")
    if tag not in ("input", "textarea"):
        return False  # an editor made of page elements may not notice a change that was not typed
    if node.get_editable_text_iface() is None or not Atspi.EditableText.set_text_contents(node, text):
        return False
    return Atspi.Text.get_text(node, 0, Atspi.Text.get_character_count(node)) == text


ACTIONS = {"do": lambda node, i: node.do_action(i), "focus": lambda node: node.grab_focus(), "set": _set_text}


def _find_frame(win: dict):
    desk = Atspi.get_desktop(0)
    apps = []
    for i in range(desk.get_child_count()):
        a = desk.get_child_at_index(i)
        if a is not None:
            apps.append(a)
    pid = win.get("pid")
    cand = [a for a in apps if _safe(lambda: a.get_process_id()) == pid]
    if not cand:  # sandboxed apps report another pid: match by name
        keys = {str(win.get("cls", "")).lower(), str(win.get("name", "")).lower()}
        cand = [a for a in apps if (_safe(lambda: a.get_name()) or "").lower() in keys]
    # KWin replaces special spaces in titles, so "Google Flow\u00a0- ..." would not match and another window would be read
    caption = " ".join((win.get("caption") or "").split())
    best = None
    for a in cand:
        for j in range(_safe(lambda: a.get_child_count()) or 0):
            f = a.get_child_at_index(j)
            if f is None:
                continue
            name = " ".join((_safe(lambda: f.get_name()) or "").split())
            if name and (name == caption or caption.startswith(name) or name.startswith(caption)):
                return a, f
            st = _safe(lambda: f.get_state_set())
            if best is None and st is not None and st.contains(S.ACTIVE):
                best = (a, f)
    if best:
        return best
    for a in cand:
        if (_safe(lambda: a.get_child_count()) or 0) > 0:
            return a, a.get_child_at_index(0)
    return (cand[0] if cand else None), None


def _safe(fn):
    try:
        return fn()
    except Exception:
        return None


def _walk(root, elements, nodes, lines, off_x, off_y, client, scale):
    deadline = time.monotonic() + WALK_BUDGET_S
    # (node, where, clip, in_control). clip: the visible part of the web page around the node, None outside a page
    stack = [(root, "", None, False)]
    ctx_budget, text_budget, images = 60, MAX_WEB_TEXT, 0
    while stack and len(elements) < MAX_ELEMENTS and time.monotonic() < deadline:
        node, where, clip, in_control = stack.pop()
        role = _safe(lambda: node.get_role_name()) or ""
        states = _safe(lambda: node.get_state_set())
        if states is None:
            continue
        showing = states.contains(S.SHOWING)
        if role in MENUS and not states.contains(S.VISIBLE):
            continue  # Firefox keeps the items of a closed menu "showing" at their last place
        if node is not root and not showing and role != "menu" and (clip is None or not states.contains(S.VISIBLE)):
            continue
        box = None
        if clip is not None or role == "document web":
            # Firefox often leaves "showing" out for parts of a page that can be seen. Then the place decides.
            box = _safe(lambda: node.get_extents(Atspi.CoordType.SCREEN))
            if box is None or box.width <= 0 or box.height <= 0:
                if not showing:
                    continue
            else:
                mid_x, mid_y = box.x + box.width // 2, box.y + box.height // 2
                if clip is not None and not showing and not (clip[0] <= mid_x < clip[2] and clip[1] <= mid_y < clip[3]):
                    continue
                own = (box.x, box.y, box.x + box.width, box.y + box.height)
                if clip is None:
                    clip = own
                elif own[0] < clip[2] and own[2] > clip[0] and own[1] < clip[3] and own[3] > clip[1]:
                    clip = (max(clip[0], own[0]), max(clip[1], own[1]), min(clip[2], own[2]), min(clip[3], own[3]))
        sub = where
        if role in ("dialog", "alert", "file chooser"):
            sub = " (in dialog)"
        elif role in ("popup menu", "menu bar") and states.contains(S.SHOWING):
            sub = " (in menu)" if role == "popup menu" else where
        kind = INTERACTIVE.get(role)
        editable = states.contains(S.EDITABLE)
        if not kind and role == "text" and editable:
            kind = "field"
        name = _safe(lambda: node.get_name()) or ""
        if box is not None and not kind and not in_control:
            if role == "image" and images < MAX_IMAGES and box.width >= 40 and box.height >= 40 and (name or box.width >= 100):
                kind, images = "image", images + 1
            elif role in WEB_TEXT and text_budget > 0:
                text = " ".join((_text_of(node) or "").replace("\ufffc", " ").replace("\ufeff", "").split())
                if len(text) > 1:
                    kind, name = "text", text
                    text_budget -= min(len(text), 170)
        if kind or (role in CONTEXT and name and ctx_budget > 0):
            e = _safe(lambda: node.get_extents(Atspi.CoordType.SCREEN))
            if e and e.width > 0 and e.height > 0:
                gx = e.x + off_x + e.width // 2
                gy = e.y + off_y + e.height // 2
                inside = client["x"] <= gx < client["x"] + client["w"] and client["y"] <= gy < client["y"] + client["h"]
                if inside:
                    if not kind:
                        ctx_budget -= 1
                    elem_id = len(elements) + 1
                    label = kind or CONTEXT[role]
                    if not name:
                        name = _safe(lambda: node.get_description()) or ""
                    flags = []
                    if not states.contains(S.ENABLED) and not states.contains(S.SENSITIVE):
                        flags.append("disabled")
                    if states.contains(S.FOCUSED):
                        flags.append("focused")
                    if states.contains(S.CHECKED) or states.contains(S.PRESSED):
                        flags.append("checked")
                    if states.contains(S.SELECTED) and kind in ("tab", "item"):
                        flags.append("selected")
                    if states.contains(S.EXPANDED):
                        flags.append("expanded")
                    value = ""
                    if kind in ("field", "combobox", "spinner") and role != "password text":
                        value = _text_of(node)
                    ccx = round((gx - client["x"]) * scale)
                    ccy = round((gy - client["y"]) * scale)
                    actions = []
                    ai = _safe(lambda: node.get_action_iface())
                    if ai is not None:
                        n = _safe(lambda: node.get_n_actions()) or 0
                        actions = [(_safe(lambda: Atspi.Action.get_action_name(node, k)) or "").lower() for k in range(n)]
                    nodes[elem_id] = node
                    elements[elem_id] = (elem_id, label, name, ccx, ccy, gx, gy, actions,
                                                editable or kind in ("field", "password"))
                    line = f'#{elem_id} {label} "{_clean(name, 170 if kind == "text" else 70)}"'
                    if value:
                        line += f' value="{_clean(value, 60)}"'
                    line += f" @{ccx},{ccy}"
                    if flags:
                        line += " (" + ", ".join(flags) + ")"
                    lines.append(line + sub)
        if kind in ("terminal", "field") and role != "entry":
            continue  # don't descend into text widgets
        n = _safe(lambda: node.get_child_count()) or 0
        kids = []
        for k in range(min(n, 400)):
            c = _safe(lambda: node.get_child_at_index(k))
            if c is not None:
                kids.append((c, sub, clip, in_control or role in ("heading", "label") or kind not in (None, "text", "item", "menu", "image")))
        stack.extend(reversed(kids))


def _text_of(node) -> str:
    t = _safe(lambda: node.get_text_iface())
    if t is None:
        return ""
    n = _safe(lambda: node.get_character_count()) or 0
    text = _safe(lambda: Atspi.Text.get_text(node, 0, min(n, 200))) or ""
    return "" if not text.strip("\ufffc\ufeff \n") else text


if __name__ == "__main__":
    main()
