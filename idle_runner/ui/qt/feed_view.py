"""A read-only list of feed lines (ui/feed.py): the time in grey, then the text in its kind's colour (from the
palette in use, so a redraw follows the theme)."""
import time
from collections.abc import Sequence

from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QFrame, QTextEdit

from idle_runner.ui.feed import Line
from idle_runner.ui.theme import Palette, palette

# Each kind's colour, by the Palette field that holds it.
KIND_COLOURS = {"buy": "buy", "ascend": "accent", "tree": "accent", "minigame": "text", "box": "text",
                "quest": "buy", "problem": "danger", "state": "muted", "raw": "muted"}


def kind_colour(kind: str, p: Palette | None = None) -> str:
    return getattr(p or palette(), KIND_COLOURS.get(kind, "text"))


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
        p = palette()
        self.clear()
        cursor = QTextCursor(self.document())
        if not lines:
            cursor.insertText(empty, colour(p.muted))
        for i, (ts, kind, text) in enumerate(lines):
            if i:
                cursor.insertBlock()
            cursor.insertText(time.strftime("%H:%M  ", time.localtime(ts)), colour(p.muted))
            cursor.insertText(text, colour(kind_colour(kind, p)))
        if follow:
            self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())
