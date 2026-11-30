"""The Activity page: what the bot did, as the feed's lines (ui/activity.describe), or its console output."""
import time
from collections import deque

from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from idle_runner.control import Update
from idle_runner.ui.activity import FILTERS, describe
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.page import Page

SHOWN = 500  # lines drawn at most


class ActivityPage(Page):
    name = "Activity"

    def __init__(self) -> None:
        super().__init__()
        self.feed: deque[tuple[float, str, str]] = deque(maxlen=2000)  # (time, kind, text); kind "raw": output
        self.filter = QComboBox()
        for name in FILTERS:
            self.filter.addItem(t(name), name)
        self.filter.currentIndexChanged.connect(self.render)
        self.raw = QCheckBox(t("Bot output"))
        self.raw.toggled.connect(self.render)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        bar = QHBoxLayout()
        bar.addWidget(self.filter)
        bar.addWidget(self.raw)
        bar.addStretch(1)
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.view, 1)
        self.render()

    def take(self, update: Update) -> None:
        changed = bool(update.output)
        for line in update.output:
            self.feed.append((time.time(), "raw", line))
        for event in update.events:
            described = describe(event.record, event.run)
            if described:
                self.feed.append((event.record.get("ts", time.time()), *described))
                changed = True
        if changed:
            self.render()

    def render(self) -> None:
        kinds = FILTERS[self.filter.currentData()]
        raw = self.raw.isChecked()
        items = [(ts, text) for ts, kind, text in self.feed
                 if (kind == "raw") == raw and (raw or kinds is None or kind in kinds)][-SHOWN:]
        if items:
            text = "\n".join(time.strftime("%H:%M  ", time.localtime(ts)) + line for ts, line in items)
        else:
            text = t("Nothing yet. Press Start on the Dashboard.")
        self.view.setPlainText(text)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
