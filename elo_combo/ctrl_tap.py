"""Double-tap Ctrl detector (evdev; needs the `input` group).

Fires after exactly two clean, quick taps of either Ctrl. It waits one gap after the second
tap so that a third tap (e.g. a separate 3x Ctrl shortcut for Handy) does not trigger it.
While dictation is being recorded, a single clean tap ends it at once.
Two quick presses of Esc in any window stop the running task (ydotool's own keys are not seen here).
"""
from __future__ import annotations

import selectors
import threading
import time
import traceback

import evdev
from evdev import ecodes as e

from .lang import tr

CTRLS = (e.KEY_LEFTCTRL, e.KEY_RIGHTCTRL)
TAP_MAX_HOLD = 0.40
TAP_MAX_GAP = 0.50
COOLDOWN = 0.6
ESC_GAP = 1.0
RESCAN = 5.0
SKIP = ("ydotool", "handy-triple", "dyktowanie", "virtual")


def _keyboards() -> list[evdev.InputDevice]:
    out = []
    for path in evdev.list_devices():
        try:
            d = evdev.InputDevice(path)
        except OSError:
            continue
        caps = d.capabilities().get(e.EV_KEY, [])
        if any(s in (d.name or "").lower() for s in SKIP) or e.KEY_LEFTCTRL not in caps or e.KEY_A not in caps:
            d.close()
            continue
        out.append(d)
    return out


def released(timeout: float = 2.0) -> bool:
    """Wait until no modifier is held down: keys sent now would be combined with it."""
    held = {*CTRLS, e.KEY_LEFTALT, e.KEY_RIGHTALT, e.KEY_LEFTSHIFT, e.KEY_RIGHTSHIFT, e.KEY_LEFTMETA, e.KEY_RIGHTMETA}
    boards, end = _keyboards(), time.monotonic() + timeout
    try:
        while any(held & set(d.active_keys()) for d in boards):
            if time.monotonic() > end:
                return False
            time.sleep(0.02)
        return True
    except OSError:
        return False
    finally:
        for d in boards:
            d.close()


def start(on_double_tap, is_recording, on_stop_tap, on_double_esc=None, on_enter=None) -> str:
    """Start the listener thread. Returns '' or a problem description. on_double_tap=None turns Ctrl off."""
    if not _keyboards():
        return tr("No access to the keyboard for double Ctrl and double Esc (are you in the input group?).",
                  "Brak dostępu do klawiatury dla 2× Ctrl i 2× Esc (czy jesteś w grupie input?).")
    threading.Thread(target=_loop, args=(on_double_tap, is_recording, on_stop_tap, on_double_esc, on_enter), daemon=True).start()
    return ""


def _safely(fn) -> None:
    """An error in the app must not end the listener: double Esc has to work until the end."""
    try:
        fn()
    except Exception:
        traceback.print_exc()


def _loop(fire, is_recording, stop, double_esc=None, enter=None) -> None:
    sel = selectors.DefaultSelector()
    devs: dict[str, evdev.InputDevice] = {}

    def refresh():
        seen = set()
        for d in _keyboards():
            seen.add(d.path)
            if d.path in devs:
                d.close()
                continue
            sel.register(d, selectors.EVENT_READ)
            devs[d.path] = d
        for p in list(devs):
            if p not in seen:
                d = devs.pop(p)
                try:
                    sel.unregister(d)
                    d.close()
                except Exception:
                    pass

    refresh()
    last_rescan = time.monotonic()
    down_at = None
    dirty = False
    taps = 0
    last_tap = 0.0
    last_fire = 0.0
    last_esc = 0.0
    while True:
        now = time.monotonic()
        if now - last_rescan > RESCAN:
            refresh()
            last_rescan = now
        # two taps and the gap for a third has passed -> fire
        if taps == 2 and now - last_tap > TAP_MAX_GAP:
            taps = 0
            if now - last_fire > COOLDOWN:
                last_fire = now
                import sys
                print(time.strftime("%H:%M:%S"), "VOICE double ctrl", file=sys.stderr, flush=True)
                _safely(fire)
        elif taps and now - last_tap > TAP_MAX_GAP:
            taps = 0
        for key, _ in sel.select(timeout=0.05):
            try:
                events = key.fileobj.read()
            except BlockingIOError:
                continue
            except OSError:  # unplugged or asleep; refresh() finds it again
                sel.unregister(key.fileobj)
                devs.pop(key.fileobj.path, None)
                key.fileobj.close()
                continue
            for ev in events:
                if ev.type != e.EV_KEY or ev.value == 2:
                    continue
                t = time.monotonic()
                if ev.value == 1:
                    if enter and ev.code in (e.KEY_ENTER, e.KEY_KPENTER):
                        _safely(enter)
                    if ev.code != e.KEY_ESC:
                        last_esc = 0.0
                    elif last_esc and t - last_esc <= ESC_GAP:
                        last_esc = 0.0
                        if double_esc:
                            _safely(double_esc)
                    else:
                        last_esc = t
                if ev.code in CTRLS and fire:
                    if ev.value == 1:
                        down_at, dirty = t, False
                    elif down_at is not None:
                        clean = not dirty and t - down_at <= TAP_MAX_HOLD
                        down_at = None
                        if not clean:
                            taps = 0
                        elif is_recording():
                            taps = 0
                            last_fire = t  # a habitual second tap must not start a new recording
                            _safely(stop)
                        else:
                            taps = taps + 1 if taps and t - last_tap <= TAP_MAX_GAP else 1
                            last_tap = t
                elif ev.value == 1:
                    dirty = True  # Ctrl+something, or another key between taps
                    taps = 0
