"""Text on a window image through Tesseract, for apps that expose no controls over AT-SPI.

The image is cut into overlapping strips read in parallel: about 1 s for a 1920x1080 window
instead of 4 to 6 s in one piece.
"""
from __future__ import annotations

import functools
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QImage

from .lang import LANG

OVERLAP = 28
MIN_CONF = 50


@functools.lru_cache(1)
def languages() -> str:
    """'' when Tesseract is missing."""
    if not shutil.which("tesseract"):
        return ""
    out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()
    return next((l for l in (("pol", "eng") if LANG == "pl" else ("eng", "pol")) if l in out), "")


def _strip(img: QImage, y0: int, y1: int, lang: str) -> list[dict]:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.copy(0, y0, img.width(), y1 - y0).save(buf, "PGM")
    r = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11", "-l", lang, "tsv"], input=bytes(buf.data()),
                       capture_output=True, timeout=15, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    lines: dict = {}
    for row in r.stdout.decode("utf-8", "replace").splitlines()[1:]:
        c = row.split("\t")
        if len(c) != 12 or c[0] != "5" or float(c[10]) < MIN_CONF or not any(ch.isalnum() for ch in c[11]):
            continue
        x, y, w, h = (int(v) for v in c[6:10])
        lines.setdefault(tuple(c[2:5]), []).append({"x": x, "y": y + y0, "w": w, "h": h, "text": c[11]})
    out = []
    for words in lines.values():
        words.sort(key=lambda a: a["x"])
        cur = None
        for wd in words:
            # a wide gap separates neighbouring buttons or columns
            if cur and wd["x"] - (cur["x"] + cur["w"]) <= 1.6 * max(cur["h"], wd["h"]):
                top, bottom = min(cur["y"], wd["y"]), max(cur["y"] + cur["h"], wd["y"] + wd["h"])
                cur.update(w=wd["x"] + wd["w"] - cur["x"], y=top, h=bottom - top, text=cur["text"] + " " + wd["text"])
            else:
                cur = dict(wd)
                out.append(cur)
    return out


def read(img: QImage) -> list[dict]:
    """[{x, y, w, h, text}] in image pixels, top to bottom."""
    lang = languages()
    if not lang or img.isNull():
        return []
    img = img.convertToFormat(QImage.Format.Format_Grayscale8)
    small = img.scaled(32, 32)
    if sum(small.pixelColor(x, y).lightness() for x in range(32) for y in range(32)) < 1024 * 110:
        img.invertPixels()  # Tesseract reads dark text on light much better
    n = max(1, min(8, os.cpu_count() or 4, img.height() // 90))
    step = img.height() / n
    spans = [(max(0, int(i * step) - OVERLAP), min(img.height(), int((i + 1) * step) + OVERLAP), int(i * step), int((i + 1) * step))
             for i in range(n)]
    with ThreadPoolExecutor(n) as ex:
        parts = list(ex.map(lambda s: _strip(img, s[0], s[1], lang), spans))
    out = []
    for (_, _, lo, hi), items in zip(spans, parts):
        # each line belongs to the strip that holds its centre, so overlaps give no duplicates
        out += [it for it in items if lo <= it["y"] + it["h"] / 2 < hi and it["h"] < 200 and len(it["text"]) > 1]
    out.sort(key=lambda a: (a["y"] // 12, a["x"]))
    return out
