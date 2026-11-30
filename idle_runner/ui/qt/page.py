"""What every page of the main window implements."""
from PySide6.QtWidgets import QWidget

from idle_runner.control import Status, Update


class Page(QWidget):
    """One page of the main window, listed in its sidebar under `name` (English, shown through i18n.t)."""

    name = ""

    def take(self, update: Update) -> None:
        """What the bot printed and logged since the last poll, oldest first."""

    def refresh(self, status: Status) -> None:
        """The bot's status now: called after every poll and after the user starts or stops the bot."""

    def closing(self) -> None:
        """The window is closing: finish what can't wait (a change not saved yet)."""
