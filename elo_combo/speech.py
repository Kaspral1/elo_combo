"""Reads the agent's replies aloud, on this computer and without a language model: Piper (a small neural voice) when it is
installed, otherwise the system's speech-dispatcher (`spd-say`)."""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
import threading

from .lang import LANG, tr

MAX_CHARS = 600
HOME = os.path.expanduser("~/.local/share/piper-tts")
PIPER = os.path.join(HOME, "venv/bin/piper")
VOICES = os.path.join(HOME, "voices")
SYSTEM = "system"
NAMES = {"gosia": tr("Gosia (woman)", "Gosia (kobieta)"), "darkman": tr("Darkman (man)", "Darkman (mężczyzna)"), "zenski_wg_glos": tr("Female voice 2", "Głos żeński 2"),
         "meski_wg_glos": tr("Male voice 2", "Głos męski 2"), "mc_speech": tr("MC Speech (man)", "MC Speech (mężczyzna)"), "justyna_wg_glos": tr("Justyna (woman)", "Justyna (kobieta)"),
         "jarvis_wg_glos": tr("Jarvis (man)", "Jarvis (mężczyzna)")}
_lock = threading.Lock()
_now: list[subprocess.Popen] = []
on_change = None  # called from any thread when speech starts or ends; ask speaking() for the state


def speaking() -> bool:
    return any(p.poll() is None for p in list(_now))


def _changed() -> None:
    if on_change:
        on_change()


def _watch(player: subprocess.Popen) -> None:
    """Tell when speech starts and when it ends, by itself or silenced."""
    _changed()
    player.wait()
    _changed()


def voices() -> list[tuple[str, str]]:
    """(id, name) of the voices that can be used, the system one last."""
    found = []
    if os.access(PIPER, os.X_OK):
        for path in glob.glob(os.path.join(VOICES, LANG + "_*.onnx")):
            stem = os.path.basename(path)[:-5]
            name = stem.split("-")[1] if stem.count("-") == 2 else stem
            found.append((stem, NAMES.get(name, name)))
    order = list(NAMES.values())
    found.sort(key=lambda v: order.index(v[1]) if v[1] in order else len(order))
    return [*found, (SYSTEM, tr("System voice (robotic)", "Systemowy (mechaniczny)"))]


def pick(voice: str) -> str:
    """The chosen voice, or the best one there is."""
    ids = [v for v, _ in voices()]
    return voice if voice in ids else ids[0]


def plain(text: str) -> str:
    """Without addresses and formatting marks; a long reply is cut at the end of a sentence."""
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*_`#|>•]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MAX_CHARS:
        cut = text[:MAX_CHARS]
        end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        text = cut[:end + 1] if end > 100 else cut.rsplit(" ", 1)[0]
    return text


def say(text: str, voice: str = "") -> None:
    text = plain(text)
    with _lock:
        _end()  # in the same step, or two replies could speak at once
        if not text:
            return
        voice = pick(voice)
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if voice == SYSTEM:
            _now.append(subprocess.Popen(["spd-say", "-w", "-l", LANG, "--", text], **quiet))
            threading.Thread(target=_watch, args=(_now[-1],), daemon=True).start()
            return
        model = os.path.join(VOICES, voice + ".onnx")
        with open(model + ".json") as f:
            rate = json.load(f)["audio"]["sample_rate"]
        # sound goes straight to the player, so a long reply starts before all of it is ready
        make = subprocess.Popen([PIPER, "-m", model, "--output-raw"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
        play = subprocess.Popen(["pw-cat", "-p", "--raw", "--rate", str(rate), "--channels", "1", "--format", "s16", "-"],
                                stdin=make.stdout, **quiet)
        make.stdout.close()
        _now.extend((make, play))
        threading.Thread(target=_watch, args=(play,), daemon=True).start()
        try:
            make.stdin.write(text.encode() + b"\n")
            make.stdin.close()
        except BrokenPipeError:
            pass


def stop() -> None:
    with _lock:
        _end()


def _end() -> None:
    running = [p for p in _now if p.poll() is None]
    if any(p.args[0] == "spd-say" for p in running):  # only our own speech: a screen reader may use the same service
        subprocess.run(["spd-say", "-C"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
    for p in running:
        p.terminate()
    for p in _now:
        try:
            p.wait(2)
        except subprocess.TimeoutExpired:
            p.kill()
    _now.clear()
