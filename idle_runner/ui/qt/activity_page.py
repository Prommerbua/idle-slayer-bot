"""The Activity page: what the bot did, as the feed's lines (ui/feed.py), or its console output; the bot's
statistics and the logs folder."""
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QPushButton, QVBoxLayout

from idle_runner.control import BotControl, Status
from idle_runner.ui.activity import FILTERS
from idle_runner.ui.feed import Feed
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.feed_view import FeedView
from idle_runner.ui.qt.page import Page

SHOWN = 500  # lines drawn at most


def open_folder(path: Path) -> None:
    """Show `path` in the file manager (created first, so there is something to show)."""
    path.mkdir(parents=True, exist_ok=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class ActivityPage(Page):
    name = "Activity"

    def __init__(self, control: BotControl, feed: Feed) -> None:
        super().__init__()
        self.control, self.feed = control, feed
        self.drawn = -1  # feed.added when last drawn
        self.filter = QComboBox()
        for name in FILTERS:
            self.filter.addItem(t(name), name)
        self.filter.currentIndexChanged.connect(self.render)
        self.raw = QCheckBox(t("Bot output"))
        self.raw.toggled.connect(self.render)
        self.view = FeedView()
        # Below the feed: the filters fill the top row (longer in Spanish).
        self.stats_button = QPushButton(t("Statistics"))
        self.stats_button.clicked.connect(self.show_statistics)
        self.logs_button = QPushButton(t("Open logs folder"))
        self.logs_button.clicked.connect(lambda: open_folder(self.control.log_dir))
        bar = QHBoxLayout()
        bar.addWidget(self.filter)
        bar.addWidget(self.raw)
        bar.addStretch(1)
        tools = QHBoxLayout()
        tools.addStretch(1)
        tools.addWidget(self.logs_button)
        tools.addWidget(self.stats_button)
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.view, 1)
        layout.addLayout(tools)
        self.render()

    def refresh(self, status: Status) -> None:
        if self.drawn != self.feed.added:
            self.render()

    def render(self) -> None:
        self.drawn = self.feed.added
        kinds = FILTERS[self.filter.currentData()]
        raw = self.raw.isChecked()
        lines = [line for line in self.feed.lines
                 if (line[1] == "raw") == raw and (raw or kinds is None or line[1] in kinds)][-SHOWN:]
        self.view.show_lines(lines, t("Nothing yet. Press Start on the Dashboard."), follow=True)

    def show_statistics(self) -> None:
        """The bot's statistics (`stats`, from the events file), shown with the bot's output."""
        for line in self.control.statistics():
            self.feed.add("raw", line)
        self.raw.setChecked(True)
        self.render()
