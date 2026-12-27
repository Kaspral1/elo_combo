"""Doing things: AT-SPI actions first, ydotool (uinput) for pointer and keyboard."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import webbrowser

from .lang import tr
from . import a11y, keys, kwin

TERMINALS = ("konsole", "yakuake", "kitty", "alacritty", "gnome-terminal", "wezterm", "foot", "xterm",
             "tilix", "terminator", "ghostty", "org.kde.konsole")
BROWSERS = ("brave", "firefox", "chrom", "vivaldi", "opera", "librewolf", "zen", "edge")
CLICK_ACTIONS = ("click", "press", "activate", "jump", "toggle", "open", "select", "invoke")


class ActionError(Exception):
    pass


_last_input = -1e9


def _mark() -> None:
    global _last_input
    _last_input = time.monotonic()


def agent_just_acted(within: float = 0.7) -> bool:
    """The agent's own click or key may be what pressed a button of ours. Permissions must come from the user."""
    return time.monotonic() - _last_input < within


def _ydo(*args: str) -> None:
    _mark()
    r = subprocess.run(["ydotool", *args], capture_output=True, text=True, timeout=10)
    _mark()
    if r.returncode != 0:
        raise ActionError("ydotool failed: " + (r.stderr or r.stdout).strip()[:200])


def setup_pointer() -> str:
    """Make the ydotool virtual mouse move 1:1 (flat profile, no acceleration). Returns a problem or ''."""
    if not shutil.which("ydotool"):
        return tr("ydotool is missing (sudo apt install ydotool).", "Brak ydotool (sudo apt install ydotool).")
    if subprocess.run(["pgrep", "-x", "ydotoold"], capture_output=True).returncode != 0:
        subprocess.run(["systemctl", "--user", "start", "ydotool"], capture_output=True)
        time.sleep(0.5)
    out = subprocess.run([kwin.QDBUS, "org.kde.KWin", "/org/kde/KWin/InputDevice",
                          "org.kde.KWin.InputDeviceManager.devicesSysNames"], capture_output=True, text=True).stdout
    for dev in out.split():
        p = f"/org/kde/KWin/InputDevice/{dev}"
        name = subprocess.run(["busctl", "--user", "get-property", "org.kde.KWin", p, "org.kde.KWin.InputDevice", "name"],
                              capture_output=True, text=True).stdout
        if "ydotoold" in name:
            subprocess.run(["busctl", "--user", "set-property", "org.kde.KWin", p, "org.kde.KWin.InputDevice",
                            "pointerAccelerationProfileFlat", "b", "true"], capture_output=True)
            subprocess.run(["busctl", "--user", "set-property", "org.kde.KWin", p, "org.kde.KWin.InputDevice",
                            "pointerAcceleration", "d", "0"], capture_output=True)
            return ""
    return tr("The virtual mouse of ydotoold was not found (is the ydotool service running?).",
              "Nie znalazłem wirtualnej myszy ydotoold (czy usługa ydotool działa?).")


def move_to(x: int, y: int) -> None:
    for _ in range(4):
        cur = kwin.state()["cursor"]
        dx, dy = x - cur["x"], y - cur["y"]
        if abs(dx) <= 1 and abs(dy) <= 1:
            return
        # vertical first, then horizontal, so we don't get stuck on monitor edges
        if dy:
            _ydo("mousemove", "-x", "0", "-y", str(dy))
        if dx:
            _ydo("mousemove", "-x", str(dx), "-y", "0")
        time.sleep(0.04)
    cur = kwin.state()["cursor"]
    if abs(cur["x"] - x) > 4 or abs(cur["y"] - y) > 4:
        raise ActionError(f"could not move the pointer to {x},{y} (it is at {cur['x']},{cur['y']})")


def pointer_click(x: int, y: int, button: str = "left", count: int = 1, mods: list[str] | None = None) -> None:
    move_to(x, y)
    code = {"left": "0xC0", "right": "0xC1", "middle": "0xC2"}[button]
    down = [f"{keys.MODS[m]}:1" for m in mods or []]
    if down:
        _ydo("key", *down)
    try:
        _ydo("click", "-r", str(count), "-D", "60", code)
    finally:
        if down:
            _ydo("key", *[f"{keys.MODS[m]}:0" for m in reversed(mods or [])])


def drag(x1, y1, x2, y2) -> None:
    move_to(x1, y1)
    _ydo("click", "0x40")  # left down
    time.sleep(0.08)
    try:
        move_to(x2, y2)
        time.sleep(0.08)
    finally:
        _ydo("click", "0x80")  # left up


def scroll(direction: str, amount: int) -> None:
    amount = max(1, min(amount, 50))
    if direction in ("up", "down"):
        _ydo("mousemove", "-w", "-x", "0", "-y", str(-amount if direction == "up" else amount))
    else:
        _ydo("mousemove", "-w", "-x", str(-amount if direction == "left" else amount), "-y", "0")


def press(spec: str) -> None:
    for token in spec.split():
        rep = 1
        if "*" in token:
            token, n = token.rsplit("*", 1)
            rep = max(1, min(int(n), 50))
        try:
            ev = keys.parse_chord(token)
        except ValueError as e:
            raise ActionError(str(e))
        for _ in range(rep):
            _ydo("key", "-d", "8", *ev)


def type_text(text: str, window: dict | None) -> None:
    if not text:
        return
    if all(32 <= ord(c) < 127 or c in "\n\t" for c in text):
        # ydotool types US keycodes; that matches the Polish (programmer's) layout for ASCII
        parts = text.split("\n")
        for i, part in enumerate(parts):
            if part:
                _ydo("type", "-d", "4", "-H", "4", "--", part)
            if i < len(parts) - 1:
                press("enter")
        return
    _paste(text, window)


def _paste(text: str, window: dict | None) -> None:
    old = subprocess.run(["wl-paste", "-n"], capture_output=True, timeout=3).stdout
    subprocess.run(["wl-copy", "--", text], timeout=3)
    time.sleep(0.08)
    cls = ((window or {}).get("cls", "") + " " + (window or {}).get("name", "")).lower()
    press("ctrl+shift+v" if any(t in cls for t in TERMINALS) else "ctrl+v")
    time.sleep(0.25)
    if old:
        subprocess.run(["wl-copy"], input=old, timeout=3)
    else:
        subprocess.run(["wl-copy", "--clear"], timeout=3)


def atspi_click(elem) -> bool:
    _mark()
    acts = elem.actions or []
    for wanted in CLICK_ACTIONS:
        for i, name in enumerate(acts):
            if (name == wanted or name.startswith(wanted)) and a11y.helper.act("do", elem.acc, i):
                return True
    return False


def atspi_set_text(elem, text: str) -> bool:
    return a11y.helper.act("set", elem.acc, text)


def atspi_focus(elem) -> bool:
    return a11y.helper.act("focus", elem.acc)


def open_target(what: str, window: dict | None) -> str:
    """Open a URL (in the current browser tab when a browser is active) or launch/switch to an app."""
    w = what.strip()
    if any(ord(ch) < 32 for ch in w):  # a line break would act as Enter
        raise ActionError("an address or app name is one line of plain text")
    if w.startswith(("http://", "https://", "file://")) or (" " not in w and "." in w and "/" in w):
        cls = ((window or {}).get("cls", "")).lower()
        if any(b in cls for b in BROWSERS):
            press("ctrl+l")
            time.sleep(0.05)
            type_text(w, window)
            press("enter")
            return "loaded in the current tab"
        webbrowser.open(w)
        time.sleep(1.0)
        return "opened in the default browser"
    hit = kwin.activate_matching(w)
    if hit:
        time.sleep(0.25)
        return f'switched to "{hit.get("caption", "")}"'
    desktop = _find_desktop(w)
    if not desktop:
        raise ActionError(f'no app called "{w}" is installed or running')
    subprocess.Popen(["gtk-launch", desktop], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    for _ in range(30):  # wait up to ~6 s for its window
        time.sleep(0.2)
        st = kwin.state()
        a = st.get("active") or {}
        if a and a.get("id") != (window or {}).get("id"):
            time.sleep(0.4)
            return f'launched {desktop}'
    return f"launched {desktop} (no window yet)"


def _desktop_files():
    """(stem, content) of every visible desktop entry, the user's own first."""
    dirs = [os.path.expanduser("~/.local/share/applications"), "/usr/share/applications",
            "/var/lib/flatpak/exports/share/applications",
            os.path.expanduser("~/.local/share/flatpak/exports/share/applications"), "/var/lib/snapd/desktop/applications"]
    seen = set()
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".desktop") or f in seen:
                continue
            seen.add(f)
            try:
                txt = open(os.path.join(d, f), encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            if "NoDisplay=true" not in txt:
                yield f[:-8], txt.split("\n[Desktop Action", 1)[0]  # actions have names of their own


def _find_desktop(name: str) -> str | None:
    q = name.lower()
    exact, partial = None, None
    for stem, txt in _desktop_files():
        names = [l.split("=", 1)[1].strip().lower() for l in txt.splitlines()
                 if l.startswith(("Name=", "Name[pl]=", "GenericName=", "GenericName[pl]="))]
        low = stem.lower()
        if q in names or q == low or low.endswith("." + q):
            exact = exact or stem
        elif any(q in n for n in names) or q in low:
            partial = partial or stem
    return exact or partial


def open_app_exact(name: str) -> str:
    """Switch to or launch an app whose name is exactly `name` (or its unambiguous first words).
    Returns '' when unsure; used by instant commands, where a wrong guess has no model to fix it."""
    q = name.strip().lower()
    exact, prefix = {}, {}
    for stem, txt in _desktop_files():
        names = [l.split("=", 1)[1].strip().lower() for l in txt.splitlines() if l.startswith(("Name=", "Name[pl]="))]
        wm = next((l.split("=", 1)[1].strip().lower() for l in txt.splitlines() if l.startswith("StartupWMClass=")), "")
        if q in names or q == stem.lower() or stem.lower().endswith("." + q):
            exact.setdefault(stem, wm)
        elif names and names[0].startswith(q + " "):
            prefix.setdefault(names[0], (stem, wm))
    if exact:
        stem, wm = next(iter(exact.items()))
    elif len(prefix) == 1:
        stem, wm = next(iter(prefix.values()))
    else:
        return ""
    st = kwin.state()
    for w in st.get("windows", []):
        if w["cls"].lower() in {stem.lower(), wm, q} - {""}:
            kwin.activate(w["id"])
            return w["caption"] or name
    before = (st.get("active") or {}).get("id")
    subprocess.Popen(["gtk-launch", stem], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(20):
        time.sleep(0.2)
        a = kwin.state().get("active") or {}
        if a and a.get("id") != before and not kwin.is_bar(a):
            break
    return name


def default_browser() -> str:
    """Window class of the browser that opens links, as far as its desktop entry tells."""
    out = subprocess.run(["xdg-settings", "get", "default-web-browser"], capture_output=True, text=True).stdout.strip()
    stem = out.removesuffix(".desktop")
    txt = next((t for s, t in _desktop_files() if s == stem), "")
    return next((l.split("=", 1)[1].strip() for l in txt.splitlines() if l.startswith("StartupWMClass=")), stem)
