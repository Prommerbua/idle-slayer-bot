"""What every page of the main window implements."""
from PySide6.QtWidgets import QWidget

from idle_runner.control import Status


class Page(QWidget):
    """One page of the main window, listed in its sidebar under `name` (English, shown through i18n.t)."""

    name = ""

    def refresh(self, status: Status) -> None:
        """The bot's status now: called after every poll and after the user starts or stops the bot. What the bot printed and
        logged is in the window's feed (ui/feed.py), handed to the pages that show it."""

    def retheme(self) -> None:
        """The system switched between light and dark: redraw what doesn't come from the style sheet."""

    def closing(self) -> None:
        """The window is closing: finish what can't wait (a change not saved yet)."""
