"""A read-only list of feed lines (ui/feed.py): the time in grey, then the text in its kind's colour."""
import time
from collections.abc import Sequence

from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QFrame, QTextEdit

from idle_runner.ui.feed import Line
from idle_runner.ui.theme import PALETTE

KIND_COLOURS = {"buy": PALETTE.gold, "ascend": PALETTE.accent, "tree": PALETTE.accent, "minigame": PALETTE.text,
                "box": PALETTE.text, "quest": PALETTE.gold, "problem": PALETTE.danger_text, "state": PALETTE.muted,
                "raw": PALETTE.muted}


def colour(hex_colour: str) -> QTextCharFormat:
    form = QTextCharFormat()
    form.setForeground(QColor(hex_colour))
    return form


class FeedView(QTextEdit):
    def __init__(self) -> None:
        super().__init__()
        self.setReadOnly(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def show_lines(self, lines: Sequence[Line], empty: str, follow: bool = False) -> None:
        """Show `lines`, oldest first, or `empty` when there are none; `follow`: scroll to the newest."""
        self.clear()
        cursor = QTextCursor(self.document())
        if not lines:
            cursor.insertText(empty, colour(PALETTE.muted))
        for i, (ts, kind, text) in enumerate(lines):
            if i:
                cursor.insertBlock()
            cursor.insertText(time.strftime("%H:%M  ", time.localtime(ts)), colour(PALETTE.muted))
            cursor.insertText(text, colour(KIND_COLOURS.get(kind, PALETTE.text)))
        if follow:
            self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())
