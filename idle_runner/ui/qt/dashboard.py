"""The Dashboard page: start/stop and the bot's status (running or paused, the game window), this run's numbers
and the ascension estimate."""
import time
from collections.abc import Callable

from PySide6.QtWidgets import QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from idle_runner.control import BotControl, Status
from idle_runner.ui.feed import Feed
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.feed_view import FeedView
from idle_runner.ui.qt.page import Page
from idle_runner.ui.status import estimate_text, game_text, state_text
from idle_runner.ui.theme import PALETTE

GAME_LIGHTS = {"ok": "#2FD158", "warning": PALETTE.warning, "off": PALETTE.danger_text}
STATS = ("Running for", "Upgrades", "Equipment", "Ascensions", "Last bonus", "Tree nodes", "Minigames", "Silver boxes",
         "Problems")
STATS_PER_ROW = 5
LATEST = 8  # feed lines shown under Latest


class DashboardPage(Page):
    name = "Dashboard"

    def __init__(self, control: BotControl, feed: Feed, changed: Callable[[], None],
                 ready_to_start: Callable[[], bool] = lambda: True) -> None:
        """`changed`: the bot or the feed changed (the window refreshes every page). `ready_to_start()`: called
        before the bot starts; False keeps it from starting (settings that could not be saved)."""
        super().__init__()
        self.control, self.feed, self.changed, self.ready_to_start = control, feed, changed, ready_to_start
        self.drawn = -1  # feed.added when Latest was last drawn
        self.state_label = QLabel(t("Stopped"))
        self.state_label.setObjectName("title")
        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        self.start_button = QPushButton(t("Start"))
        self.start_button.setMinimumWidth(120)
        self.start_button.clicked.connect(self.start_or_stop)
        self.buy_button = QPushButton(t("Buy now"))  # a shop visit at the bot's next check
        self.buy_button.clicked.connect(self.buy_now)
        self.restart_bar = QWidget()
        self.restart_button = QPushButton(t("Restart"))
        self.restart_button.clicked.connect(self.restart)
        restart = QHBoxLayout(self.restart_bar)
        restart.setContentsMargins(0, 0, 0, 0)
        warning = QLabel(t("Settings changed. Restart the bot to use them."))
        warning.setObjectName("warning")
        restart.addWidget(warning)
        restart.addWidget(self.restart_button)
        restart.addStretch(1)
        self.restart_bar.hide()
        self.game_light = QLabel("●")
        self.game_label = QLabel(t("Looking for Idle Slayer…"))

        stats = QGroupBox(t("This run"))
        grid = QGridLayout()
        self.stat_values: dict[str, QLabel] = {}
        for i, name in enumerate(STATS):
            value = QLabel("–")
            value.setObjectName("stat")
            self.stat_values[name] = value
            cell = QVBoxLayout()
            cell.addWidget(value)
            cell.addWidget(QLabel(t(name)))
            grid.addLayout(cell, i // STATS_PER_ROW, i % STATS_PER_ROW)
        # The latest ascension estimate, in words (status.estimate_text).
        self.estimate_label = QLabel()
        stats_layout = QVBoxLayout(stats)
        stats_layout.addLayout(grid)
        stats_layout.addWidget(self.estimate_label)

        head = QHBoxLayout()
        text = QVBoxLayout()
        text.addWidget(self.state_label)
        text.addWidget(self.detail_label)
        head.addLayout(text, 1)
        actions = QVBoxLayout()  # Buy now under Start: beside the status text it was squeezed (2026-11-29)
        actions.addWidget(self.start_button)
        actions.addWidget(self.buy_button)
        actions.addStretch(1)
        head.addLayout(actions)
        game = QHBoxLayout()
        game.addWidget(self.game_light)
        game.addWidget(self.game_label, 1)
        layout = QVBoxLayout(self)
        layout.addLayout(head)
        layout.addWidget(self.restart_bar)
        layout.addLayout(game)
        layout.addWidget(stats)
        recent = QGroupBox(t("Latest"))
        self.latest = FeedView()
        QVBoxLayout(recent).addWidget(self.latest)
        layout.addWidget(recent, 1)

        self.note = QLineEdit()
        self.note.returnPressed.connect(self.mark_problem)
        self.mark_button = QPushButton(t("Mark problem"))
        self.mark_button.clicked.connect(self.mark_problem)
        note = QHBoxLayout()
        note.addWidget(QLabel(t("Something went wrong?")))
        note.addWidget(self.note, 1)
        note.addWidget(self.mark_button)
        layout.addLayout(note)

    def start_or_stop(self) -> None:
        if self.control.status().running:
            self.control.stop()
        elif self.ready_to_start():
            self.control.start()
        self.changed()

    def restart(self) -> None:
        """Stop the bot and start it again with the saved settings."""
        if self.ready_to_start():
            self.control.restart()
        self.changed()

    def buy_now(self) -> None:
        """Ask the running bot to visit the shop at its next slow check, as its timer would."""
        if self.control.buy_now():
            self.feed.add("state", t("The bot buys at its next check, in a few seconds."))
        else:
            self.feed.add("state", t("Start the bot first: it buys while it runs."))
        self.changed()

    def mark_problem(self) -> None:
        """Keep the black box's last minutes with the user's note (logs/marks/)."""
        text = self.note.text().strip() or t("(no description)")
        folder = self.control.mark_problem(text)
        self.note.clear()
        self.feed.add("state", t("Marked: {text} (saved in {folder})", text=text, folder=folder))
        self.changed()

    def refresh(self, status: Status) -> None:
        title, detail = state_text(status)
        self.state_label.setText(title)
        self.detail_label.setText(detail)
        self.start_button.setText(t("Stop") if status.running else t("Start"))
        self.start_button.setObjectName("stop" if status.running else "start")
        self.start_button.style().unpolish(self.start_button)  # the style sheet picks the new name up
        self.start_button.style().polish(self.start_button)
        self.restart_bar.setHidden(not status.settings_changed)
        level, text = game_text(status.game)
        self.game_light.setStyleSheet(f"color: {GAME_LIGHTS[level]}")
        self.game_label.setText(text)
        for name, value in stat_texts(status).items():
            self.stat_values[name].setText(value)
        self.estimate_label.setText(estimate_text(status.run.estimate))
        if self.drawn != self.feed.added:
            self.drawn = self.feed.added
            self.latest.show_lines([line for line in self.feed.lines if line[1] != "raw"][-LATEST:], t("Nothing yet."))


def stat_texts(status: Status) -> dict[str, str]:
    """This run's numbers as the dashboard shows them."""
    s = status.run
    minutes = int((time.time() - s.started_ts) // 60) if status.running and s.started_ts else None
    return {"Running for": "–" if minutes is None else f"{minutes // 60}h {minutes % 60:02d}m",
            "Upgrades": str(s.upgrades), "Equipment": str(s.equipment), "Ascensions": str(s.ascensions),
            "Last bonus": "–" if s.last_bonus is None else f"+{s.last_bonus}%", "Tree nodes": str(s.tree_nodes),
            "Minigames": str(s.minigames), "Silver boxes": str(s.boxes), "Problems": str(s.problems)}
