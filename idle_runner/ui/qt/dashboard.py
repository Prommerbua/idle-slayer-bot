"""The Dashboard page: start/stop and the bot's status (running or paused, the game window, the ascension
estimate)."""
from collections.abc import Callable

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from idle_runner.control import BotControl, Status
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.page import Page
from idle_runner.ui.status import game_text, state_text

GAME_LIGHTS = {"ok": "#2FD158", "warning": "#F5A623", "off": "#E5484D"}


class DashboardPage(Page):
    name = "Dashboard"

    def __init__(self, control: BotControl, changed: Callable[[], None]) -> None:
        """`changed`: the bot was started or stopped (the window refreshes every page)."""
        super().__init__()
        self.control, self.changed = control, changed
        self.state_label = QLabel(t("Stopped"))
        font = self.state_label.font()
        font.setPointSizeF(font.pointSizeF() * 1.8)
        font.setBold(True)
        self.state_label.setFont(font)
        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        self.start_button = QPushButton(t("Start"))
        self.start_button.setMinimumWidth(120)
        self.start_button.clicked.connect(self.start_or_stop)
        self.game_light = QLabel("●")
        self.game_label = QLabel(t("Looking for Idle Slayer…"))
        # The bot's "Ascension estimate" line, as it logs it (in English, like the logs).
        self.estimate_label = QLabel()

        head = QHBoxLayout()
        text = QVBoxLayout()
        text.addWidget(self.state_label)
        text.addWidget(self.detail_label)
        head.addLayout(text, 1)
        head.addWidget(self.start_button)
        game = QHBoxLayout()
        game.addWidget(self.game_light)
        game.addWidget(self.game_label, 1)
        layout = QVBoxLayout(self)
        layout.addLayout(head)
        layout.addLayout(game)
        layout.addWidget(self.estimate_label)
        layout.addStretch(1)

    def start_or_stop(self) -> None:
        if self.control.status().running:
            self.control.stop()
        else:
            self.control.start()
        self.changed()

    def refresh(self, status: Status) -> None:
        title, detail = state_text(status)
        self.state_label.setText(title)
        self.detail_label.setText(detail)
        self.start_button.setText(t("Stop") if status.running else t("Start"))
        level, text = game_text(status.game)
        self.game_light.setStyleSheet(f"color: {GAME_LIGHTS[level]}")
        self.game_label.setText(text)
        self.estimate_label.setText(status.run.estimate)
