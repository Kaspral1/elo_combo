"""Pictures of one window, also when another window covers it or is in front.

KWin lets only programs with a matching desktop entry take them, so install.sh makes a small copy of the Python
interpreter for this and nothing else. Without it the app falls back to spectacle, which sees the active window only.
"""
from __future__ import annotations

import json
import os
import sys

EXE = os.path.expanduser("~/.local/share/elo_combo/bin/elo_combo-capture")
FILE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "elo_combo", "window.raw")


def available() -> bool:
    return os.access(EXE, os.X_OK) and not _state["off"]


_state = {"off": False, "helper": None}


def grab(window_id: str):
    """QImage of the window's content at the screen's scale, or None."""
    from PyQt6.QtGui import QImage

    from .a11y import Helper, HelperDied
    if not available():
        return None
    if _state["helper"] is None:
        _state["helper"] = Helper("elo_combo.capture", EXE)
    h = _state["helper"]
    with h.busy:  # the picture is read from a file that the next call overwrites
        try:
            r = h.call(op="window", id=window_id)
        except HelperDied:
            return None
        if "error" in r:
            if "NoAuthorized" in r["error"] or "not authorized" in r["error"].lower():
                _state["off"] = True
            print("CAPTURE", r["error"][:200], file=sys.stderr, flush=True)
            return None
        with open(FILE, "rb") as f:
            data = f.read()
        os.unlink(FILE)
        img = QImage(data, r["width"], r["height"], r["stride"], QImage.Format(r["format"])).copy()
    return None if img.isNull() else img


def close() -> None:
    if _state["helper"]:
        _state["helper"].close()


# ---- the helper process ----
def main() -> None:
    out = os.fdopen(os.dup(1), "w")
    os.dup2(2, 1)
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    for line in sys.stdin:
        r = json.loads(line)
        rd, wr = os.pipe()
        try:
            fds = Gio.UnixFDList.new()
            i = fds.append(wr)
            os.close(wr)
            wr = -1
            opts = {"include-decoration": GLib.Variant("b", False), "include-shadow": GLib.Variant("b", False),
                    "include-cursor": GLib.Variant("b", False), "native-resolution": GLib.Variant("b", True)}
            res, _ = bus.call_with_unix_fd_list_sync(
                "org.kde.KWin", "/org/kde/KWin/ScreenShot2", "org.kde.KWin.ScreenShot2", "CaptureWindow",
                GLib.Variant("(sa{sv}h)", (r["id"], opts, i)), GLib.VariantType("(a{sv})"),
                Gio.DBusCallFlags.NONE, 4000, fds, None)
            del fds
            meta = res.unpack()[0]
            with os.fdopen(rd, "rb") as f:
                rd = -1
                data = f.read()
            with open(os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                f.write(data)
            answer = {k: int(meta[k]) for k in ("width", "height", "stride", "format")}
        except Exception as e:
            answer = {"error": str(e)}
        finally:
            for fd in (rd, wr):
                if fd >= 0:
                    os.close(fd)
        out.write(json.dumps(answer) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
