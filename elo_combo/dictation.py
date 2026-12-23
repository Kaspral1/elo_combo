"""How long the user has been silent in a recording that is still being written."""
from __future__ import annotations

from array import array

RATE = 16000
BLOCK = RATE // 4   # samples in a quarter of a second


class Level:
    """Reads the growing 16-bit mono WAV of pw-record. Everything is judged again on each look, because what counts as
    loud is only known after some speech and some background noise."""

    def __init__(self, path: str):
        self.path = path
        self.at = 44  # after the WAV header
        self.blocks: list[int] = []

    def read(self) -> None:
        try:
            with open(self.path, "rb") as f:
                f.seek(self.at)
                raw = f.read()
        except OSError:
            return
        size = BLOCK * 2
        for i in range(0, len(raw) - size + 1, size):
            b = array("h", raw[i:i + size])[::4]
            self.blocks.append(int((sum(x * x for x in b) / len(b)) ** 0.5))
            self.at += size

    def _loud(self) -> int:
        """The level above which a block counts as speech."""
        heard = sorted(b for b in self.blocks if b)
        if not heard:
            return 250
        noise, top = heard[len(heard) // 20], heard[-1]
        if top < 12 * noise:  # nothing stands out: only noise so far
            return max(250, 4 * noise)
        return int(max(250, 0.05 * top, min(4 * noise, 0.1 * top)))

    def silent_for(self) -> tuple[float, bool]:
        """(seconds since the last speech or since the start, whether there was any speech)"""
        limit = self._loud()
        loud = [b > limit for b in self.blocks]
        for i in range(len(loud) - 1, -1, -1):
            if loud[i] and sum(loud[max(0, i - 7):i + 1]) >= 3:  # one knock is not speech
                return (len(loud) - 1 - i) / 4, True
        return len(loud) / 4, False
