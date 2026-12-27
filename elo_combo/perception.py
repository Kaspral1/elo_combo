"""What the model sees: the active window's controls (AT-SPI) and, on request, a screenshot."""
from __future__ import annotations

import base64
import os
import re
import subprocess
import time
from dataclasses import dataclass, field, replace

from PyQt6.QtCore import QBuffer, QIODevice, Qt
from PyQt6.QtGui import QImage, QImageReader, QPainter

from . import a11y, capture, kwin, ocr
from .a11y import _clean

SHOT_MAX_W = 1568  # `look screenshot full`
SHOT_SMALL_W = 1120  # about half the tokens; the element list carries the text
OCR_BELOW = 8     # read the window's text when AT-SPI lists fewer controls than this
MAX_OCR = 160
BRIEF_MAX = 5     # shortened lists in a row, then a whole one again
_LINE = re.compile(r"#(\d+) (.*?)(?: @(-?\d+),(-?\d+))((?: \(.*\))*)$")


@dataclass
class Element:
    id: int
    acc: object  # where the helper finds it: (generation, id); None for text read by OCR
    role: str
    name: str
    cx: int  # centre in canvas pixels (screenshot space)
    cy: int
    gx: int  # centre in global screen coordinates (None if unknown)
    gy: int
    actions: list = field(default_factory=list)
    editable: bool = False


@dataclass
class Observation:
    text: str
    elements: dict
    window: dict | None
    scale: float
    image_jpeg: bytes | None = None
    thumb: bytes | None = None  # small grey picture, to notice changes without the model
    ids: dict = field(default_factory=dict)  # number in this look -> number the model knows, where `brief` changed them


class Told:
    """What the model has in this conversation, so that the next list can leave out what is the same."""

    def __init__(self):
        self.key, self.lines, self.others, self.runs, self.top = None, {}, "", 0, 0

    def brief(self, obs: Observation) -> str:
        """The text for the model. Elements that did not change keep their numbers and are left out."""
        rows = obs.text.split("\n")
        others = next((r for r in rows if r.startswith("other windows: ")), "")
        if others and others == self.others:
            rows.remove(others)
        self.others = others
        found = {int(m[1]): m for r in rows if (m := _LINE.match(r))}
        key = ((obs.window or {}).get("id"), round(obs.scale, 4))
        whole = len(found) != sum(r.startswith("#") for r in rows)  # a line this does not understand
        old: dict[tuple, list] = {}
        for n, m in self.lines.items():
            old.setdefault((m[2], m[5]), []).append((n, int(m[3]), int(m[4])))
        ids, new = {}, []
        for n, m in found.items():
            same = [o for o in old.get((m[2], m[5]), ()) if abs(o[1] - int(m[3])) <= 3 and abs(o[2] - int(m[4])) <= 3]
            if same:
                ids[n] = same[0][0]
                old[(m[2], m[5])].remove(same[0])
            else:
                new.append(n)
        if whole or key != self.key or len(ids) < 8 or len(ids) < 0.6 * len(found) or self.runs >= BRIEF_MAX:
            self.key, self.lines, self.runs, self.top = key, found, 0, max(found, default=0)
            return "\n".join(rows)
        gone = sorted(set(self.lines) - set(ids.values()))
        for n in new:
            self.top += 1
            ids[n] = self.top
        self.lines = {ids[n]: m for n, m in found.items()}
        self.runs += 1
        obs.ids = ids
        renumber(obs, ids)
        first = next(i for i, r in enumerate(rows) if _LINE.match(r))
        head = [r for r in rows[:first] if r != "elements:"]
        tail = [r for r in rows[first:] if not r.startswith("#") and not r.startswith("(`ocr` elements are text")]
        fresh = [f"#{ids[n]} " + found[n][0].split(" ", 1)[1] for n in new]
        note = "elements: the same as in the previous <screen>, with the same ids" + (", except:" if fresh or gone else "")
        return "\n".join([*head, note, *fresh, *(["gone: " + " ".join(f"#{n}" for n in gone)] if gone else []), *tail])


def renumber(obs: Observation, ids: dict) -> None:
    obs.elements = {ids.get(n, n): replace(el, id=ids.get(n, n)) for n, el in obs.elements.items()}


def observe(target: dict | None = None, screenshot: bool = False, note: str = "", use_ocr: bool = True, visible=None,
            full: bool = True, behind: dict | None = None, small_w: int = SHOT_SMALL_W) -> Observation:
    """behind: look at this window although another one is in front. Pictures of it need capture.py.
    visible(cls) -> bool: apps it refuses are named, but their contents and titles are left out."""
    st = kwin.state()
    win = behind or st.get("active")
    if behind and not capture.available():
        screenshot = use_ocr = False
    shown = bool(win) and (visible is None or visible(win["cls"]))
    if target and (not win or win.get("id") != target.get("id")):
        # the target lost focus (e.g. the user clicked the bar); use whatever is active now
        pass
    elements: dict[int, Element] = {}
    lines = []
    client = (win or {}).get("client") or {"x": 0, "y": 0, "w": 0, "h": 0}
    # the same numbers with and without a screenshot, so that an unchanged list can be recognised
    wide = SHOT_MAX_W if full and screenshot or not (use_ocr and ocr.languages()) and screenshot else small_w
    scale = min(1.0, wide / max(1, client["w"]))
    image = raw = None
    if screenshot and shown:
        raw = capture.grab(win["id"]) if behind else _grab(win, visible)
        image, drawn = _encode(raw, client, wide)
        scale = drawn if image else scale
    if shown:
        found, lines, gen = a11y.helper.tree(win, client, scale)
        for i, *rest in found:
            elements[i] = Element(i, (gen, i), *rest)
    read = 0
    if shown and use_ocr and len(elements) < OCR_BELOW and ocr.languages():
        raw = raw if raw is not None else capture.grab(win["id"]) if behind else _grab(win, visible)
        if raw is not None:
            read = _add_ocr(raw, elements, lines, client, scale)
    now = time.strftime("%H:%M:%S")
    cur = st.get("cursor", {})
    cx = round((cur.get("x", 0) - client["x"]) * scale)
    cy = round((cur.get("y", 0) - client["y"]) * scale)
    head = [f'<screen time="{now}">']
    if win:
        head.append(f'app: {_clean(win.get("cls"), 40)}  window: "{_clean(win.get("caption"), 90) if shown else "(hidden)"}"')
        head.append(f'canvas: {round(client["w"] * scale)}x{round(client["h"] * scale)}  cursor: {cx},{cy}')
    else:
        head.append("app: (none — no active window)")
    if note:
        head.append(note)
    if win and not shown:
        head.append("The user has not allowed elo_combo to see or use this app. Do the task in another app if that makes "
                    "sense, otherwise tell the user with `say` and finish. Do not try to get around it.")
    elif lines:
        head.append("elements:")
        head.extend(lines)
        if read:
            head.append("(`ocr` elements are text read from the window's picture: clickable, but the wording may have "
                        "mistakes, and icons or empty fields are missing. `look screenshot` shows the rest)")
    else:
        head.append("elements: (none exposed — use `look screenshot` and coordinates)")
    others = [w for w in st.get("windows", []) if not win or w["id"] != win["id"]]
    others = [w for w in others if not kwin.is_bar(w)]
    if others:
        head.append("other windows: " + "; ".join(_clean(w["cls"], 25) + (f' "{_clean(w["caption"], 40)}"' if visible is None or visible(w["cls"]) else "") for w in others[:12]))
    if image:
        head.append("(screenshot attached, same pixel space as canvas)")
    head.append("</screen>")
    return Observation("\n".join(head), elements, win, scale, image, thumb(raw))


def _remove(path: str) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def _grab(win: dict | None = None, visible=None) -> QImage | None:
    """The active window without its frame, at the window's buffer scale."""
    path = os.path.join(kwin.RUNTIME_DIR, "shot.png")
    try:
        _remove(path)  # or a failed shot would show the previous window
        subprocess.run(["spectacle", "-b", "-n", "-a", "-e", "-S", "-o", path], capture_output=True, timeout=10)
        img = QImage(path)
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        _remove(path)  # it may show a window that is not allowed
    if visible is not None and (kwin.state().get("active") or {}).get("id") != (win or {}).get("id"):
        return None  # another window came to the front, so the picture may show one that is not allowed
    return None if img.isNull() else img


def _encode(img: QImage | None, client, max_w: int = SHOT_MAX_W) -> tuple[bytes | None, float]:
    if img is None:
        return None, 1.0
    scale = 1.0
    if img.width() > max_w:
        scale = max_w / max(1, client["w"])
        img = img.scaledToWidth(max_w, Qt.TransformationMode.SmoothTransformation)
    elif client["w"] and img.width() != client["w"]:
        scale = img.width() / client["w"]
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "JPEG", 80)
    return bytes(buf.data()), scale


def _add_ocr(img: QImage, elements: dict, lines: list, client, scale: float) -> int:
    ratio = client["w"] / img.width() if client["w"] else 1.0
    found = ocr.read(img)[:MAX_OCR]
    for t in found:
        x, y = (t["x"] + t["w"] / 2) * ratio, (t["y"] + t["h"] / 2) * ratio  # inside the window
        n = len(elements) + 1
        elements[n] = Element(n, None, "ocr", t["text"], round(x * scale), round(y * scale),
                              round(client["x"] + x), round(client["y"] + y))
        lines.append(f'#{n} ocr "{_clean(t["text"])}" @{round(x * scale)},{round(y * scale)}')
    return len(found)


def file_image(path: str) -> tuple[bytes, str]:
    """A picture from disk, reduced like a screenshot: (JPEG, its size in words)"""
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    img = reader.read()
    if img.isNull():
        raise ValueError("cannot open this picture: " + reader.errorString())
    size = f"{img.width()}x{img.height()}"
    if max(img.width(), img.height()) > 1120:
        img = img.scaled(1120, 1120, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    flat = QImage(img.size(), QImage.Format.Format_RGB32)
    flat.fill(Qt.GlobalColor.white)  # transparent parts would turn black
    p = QPainter(flat)
    p.drawImage(0, 0, img)
    p.end()
    buf = QBuffer()
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    flat.save(buf, "JPEG", 85)
    return bytes(buf.data()), size


def jpeg_b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


THUMB = (320, 180)


def thumb(img: QImage | None) -> bytes | None:
    if img is None or img.isNull():
        return None
    small = img.scaled(*THUMB, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    small = small.convertToFormat(QImage.Format.Format_Grayscale8)
    data, line = bytes(small.constBits().asarray(small.sizeInBytes())), small.bytesPerLine()
    return b"".join(data[y * line:y * line + THUMB[0]] for y in range(THUMB[1]))


CALM_MIN_S = 0.4    # see Calm
CALM_SHARE = 0.4
CALM_PIXELS = 12    # a blinking text cursor is about 4


def changed_pixels(a: bytes | None, b: bytes | None) -> int:
    if a is None or b is None:
        return THUMB[0] * THUMB[1]
    return 0 if a == b else sum(abs(x - y) > 16 for x, y in zip(a, b))


def settled(frames: list[bytes]) -> bool:
    """No progress in these frames: all alike, or going back and forth between two states (a blinking cursor).
    A counter or progress bar keeps producing states not seen before."""
    states: list[bytes] = []
    order = []
    for f in frames:
        k = next((i for i, s in enumerate(states) if changed_pixels(s, f) < 2), len(states))
        if k == len(states):
            states.append(f)
        order.append(k)
    switches = sum(x != y for x, y in zip(order, order[1:]))
    return len(states) == 1 or len(states) == 2 and switches >= 2


class Calm:
    """Tells when a plain `wait` can end early: the window changed during the wait and has then been still for a while.
    Without a change it never says so, because the page may not have started to react yet."""

    def __init__(self, wanted: float):
        self.still = max(CALM_MIN_S, wanted * CALM_SHARE)  # a longer wait was asked for something slower
        self.last: bytes | None = None
        self.since: float | None = None  # time of the last change

    def add(self, now: float, frame: bytes | None) -> bool:
        if frame is None:  # the window cannot be seen: wait the full time
            self.last = self.since = None
            return False
        if self.last is not None and changed_pixels(self.last, frame) >= CALM_PIXELS:
            self.since = now
        self.last = frame
        return self.since is not None and now - self.since >= self.still


def listed(obs: Observation) -> list[str]:
    """The element lines without plain text, which may tick (a clock, a percentage) while the controls stay the same, and
    without the keyboard focus, which moves when the window comes to the front."""
    return [re.sub(r",? ?focused(?=[,)])", "", line).replace(" ()", "") for line in obs.text.split("\n") if re.match(r"#\d+ (?!text )", line)]


def quick_snapshot(win: dict) -> bytes | None:
    """The thumbnail of `win` from KWin itself, many times faster than spectacle. None if capture.py does not work here.
    The picture shows only this window, so the caller has to check just the permission for `win`."""
    return thumb(capture.grab(win["id"])) if win.get("id") else None


def snapshot(win: dict, visible) -> bytes | None:
    """The thumbnail of `win`; None if it is not in front and capture.py does not work here."""
    act = kwin.state().get("active") or {}
    if win.get("id") and act.get("id") != win["id"]:
        return thumb(capture.grab(win["id"])) if visible is None or visible(win["cls"]) else None
    return thumb(_grab(win, visible)) if act.get("id") == win.get("id") else None
