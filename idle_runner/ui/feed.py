"""The feed: the lines the window shows of what the bot did (Dashboard "Latest", the Activity page). No UI toolkit
here."""
import time
from collections import deque

from idle_runner.control import Update
from idle_runner.ui.activity import describe

Line = tuple[float, str, str]  # (time, kind, text); kind "raw": a line the bot printed


class Feed:
    def __init__(self, size: int = 2000) -> None:
        self.lines: deque[Line] = deque(maxlen=size)
        self.added = 0  # lines ever added: a page redraws when it grows

    def take(self, update: Update) -> None:
        """What the bot printed and logged since the last poll, as feed lines."""
        for line in update.output:
            self.add("raw", line)
        for event in update.events:
            described = describe(event.record, event.run)
            if described:
                self.add(*described, ts=event.record.get("ts"))

    def add(self, kind: str, text: str, ts: float | None = None) -> None:
        self.lines.append((time.time() if ts is None else ts, kind, text))
        self.added += 1
