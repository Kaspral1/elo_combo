"""Notices when the user touches the real mouse, touchpad or keyboard, so that the agent can keep its hands off.

The agent's own input comes from ydotool's virtual device, which is skipped here (evdev; needs the `input` group).
"""
from __future__ import annotations

import selectors
import threading
import time

import evdev
from evdev import ecodes as e

from .ctrl_tap import SKIP


def _devices() -> list[evdev.InputDevice]:
    out = []
    for path in evdev.list_devices():
        try:
            d = evdev.InputDevice(path)
        except OSError:
            continue
        caps = d.capabilities()
        keys = caps.get(e.EV_KEY, [])
        used = e.EV_REL in caps or e.BTN_TOUCH in keys or e.KEY_A in keys
        if used and not any(s in (d.name or "").lower() for s in SKIP):
            out.append(d)
        else:
            d.close()
    return out


def touched(events) -> bool:
    """Real use, not the one-unit jitter of a mouse lying on the desk."""
    moved = 0
    for ev in events:
        if ev.type == e.EV_KEY and ev.value == 1 or ev.type == e.EV_ABS:
            return True
        if ev.type == e.EV_REL:
            if ev.code not in (e.REL_X, e.REL_Y):
                return True
            moved += abs(ev.value)
    return moved >= 4


class Watch:
    """Runs only during a desktop task."""

    def __init__(self, on_touch):
        self.last = 0.0
        self._on_touch = on_touch  # called for every batch of input, from this thread
        self._end = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def idle(self) -> float:
        return time.monotonic() - self.last

    def forgive(self) -> None:
        """The last input was a click on our own button, no reason to wait."""
        self.last = 0.0

    def stop(self) -> None:
        self._end.set()

    def _loop(self) -> None:
        sel = selectors.DefaultSelector()
        devs = _devices()
        for d in devs:
            sel.register(d, selectors.EVENT_READ)
        while devs and not self._end.is_set():
            batch = []
            for key, _ in sel.select(timeout=0.3):
                try:
                    batch += key.fileobj.read()
                except BlockingIOError:
                    pass
                except OSError:  # unplugged or asleep
                    sel.unregister(key.fileobj)
                    devs.remove(key.fileobj)
            if touched(batch):
                self.last = time.monotonic()
                self._on_touch()
            if batch:
                time.sleep(0.05)  # a mouse sends up to 1000 events a second
        for d in devs:
            d.close()
