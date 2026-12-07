"""Compact mode: a small window to keep beside the game, optionally on top of it, with the status, Start/Stop, the
ascension estimate, four of this run's numbers and the latest lines. "Full window" (or closing it) goes back."""
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QToolButton,
                               QVBoxLayout, QWidget)

from idle_runner import NAME
from idle_runner.control import Status
from idle_runner.ui.feed import Feed
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.dashboard import PROGRESS_STEPS, game_light, restyle, stat_texts
from idle_runner.ui.qt.feed_view import FeedView
from idle_runner.ui.qt.icons import icon
from idle_runner.ui.qt.style import style_sheet
from idle_runner.ui.status import estimate_text, game_text, state_text
from idle_runner.ui.theme import palette

STATS = ("Running for", "Last bonus", "Equipment", "Problems")
LATEST = 6


class CompactWindow(QWidget):
    def __init__(self, feed: Feed, start_or_stop: Callable[[], None], back: Callable[[], None]) -> None:
        """`start_or_stop()`: the dashboard's Start/Stop. `back()`: show the full window again."""
        super().__init__(None, Qt.WindowType.Window)
        self.feed, self.back = feed, back
        self.drawn = -1
        self.game_level = "off"
        self.setWindowTitle(NAME)
        self.resize(360, 560)
        self.setMinimumSize(320, 440)

        self.state_label = QLabel(t("Stopped"))
        self.state_label.setObjectName("heading")
        self.game_light = QLabel("●")
        self.game_label = QLabel()
        self.game_label.setObjectName("muted")
        self.pin_button = QToolButton()
        self.pin_button.setCheckable(True)
        self.pin_button.setToolTip(t("Keep on top"))
        self.pin_button.setAccessibleName(t("Keep on top"))
        self.pin_button.toggled.connect(self.keep_on_top)
        self.start_button = QPushButton(t("Start"))
        self.start_button.setObjectName("start")
        self.start_button.clicked.connect(start_or_stop)
        head = QHBoxLayout()
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(self.state_label)
        game = QHBoxLayout()
        game.setSpacing(5)
        game.addWidget(self.game_light)
        game.addWidget(self.game_label, 1)
        words.addLayout(game)
        head.addLayout(words, 1)
        head.addWidget(self.start_button)

        self.estimate_label = QLabel()
        self.estimate_label.setObjectName("muted")
        self.estimate_label.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setRange(0, PROGRESS_STEPS)
        self.progress.setTextVisible(False)
        ascension = QFrame()
        ascension.setObjectName("card")
        ascension_layout = QVBoxLayout(ascension)
        ascension_layout.setContentsMargins(12, 10, 12, 12)
        ascension_layout.addWidget(self.estimate_label)
        ascension_layout.addWidget(self.progress)

        self.stat_values: dict[str, QLabel] = {}
        self.tiles: dict[str, QFrame] = {}
        tiles = QGridLayout()
        tiles.setSpacing(8)
        for i, name in enumerate(STATS):
            tile = QFrame()
            tile.setObjectName("tile")
            value = QLabel("–")
            value.setObjectName("stat")
            label = QLabel(t(name))
            label.setObjectName("muted")
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(12, 6, 12, 6)
            tile_layout.setSpacing(0)
            tile_layout.addWidget(value)
            tile_layout.addWidget(label)
            tiles.addWidget(tile, i // 2, i % 2)
            self.stat_values[name], self.tiles[name] = value, tile

        self.latest = FeedView()
        feed_card = QFrame()
        feed_card.setObjectName("card")
        QVBoxLayout(feed_card).addWidget(self.latest)

        self.full_button = QPushButton(t("Full window"))
        self.full_button.setObjectName("link")
        self.full_button.clicked.connect(self.close)
        hint = QLabel(t("Home pauses"))
        hint.setObjectName("muted")
        foot = QHBoxLayout()
        foot.addWidget(self.full_button)
        foot.addStretch(1)
        foot.addWidget(hint)
        foot.addWidget(self.pin_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 10)
        layout.setSpacing(10)
        layout.addLayout(head)
        layout.addWidget(ascension)
        layout.addLayout(tiles)
        layout.addWidget(feed_card, 1)
        layout.addLayout(foot)
        self.retheme()

    def keep_on_top(self, on: bool) -> None:
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        self.show()  # changing a flag hides the window

    def refresh(self, status: Status) -> None:
        title, detail = state_text(status)
        self.state_label.setText(title)
        self.state_label.setToolTip(detail)
        running = self.start_button.objectName() == "stop"
        if status.running != running:
            self.start_button.setText(t("Stop") if status.running else t("Start"))
            restyle(self.start_button, "stop" if status.running else "start")
            self.retheme_buttons()
        self.game_level, text = game_text(status.game)
        self.game_light.setStyleSheet(f"color: {game_light(self.game_level)}")
        self.game_label.setText(text)
        numbers = stat_texts(status)
        for name in STATS:
            self.stat_values[name].setText(numbers[name])
        problems = status.run.problems > 0
        if self.tiles["Problems"].property("alert") != problems:
            restyle(self.tiles["Problems"], alert=problems)
            restyle(self.stat_values["Problems"], alert=problems)
        estimate = status.run.estimate
        self.estimate_label.setText(estimate_text(estimate) or t("Ascension: no reading yet"))
        self.progress.setVisible(bool(estimate and estimate.target))
        if estimate and estimate.target:
            self.progress.setValue(round(min(estimate.percent / estimate.target, 1) * PROGRESS_STEPS))
        if self.drawn != self.feed.added:
            self.draw_feed()

    def draw_feed(self) -> None:
        self.drawn = self.feed.added
        lines = [line for line in self.feed.lines if line[1] != "raw"][-LATEST:]
        self.latest.show_lines(lines, t("Nothing yet."), follow=True)

    def retheme_buttons(self) -> None:
        p = palette()
        running = self.start_button.objectName() == "stop"
        self.start_button.setIcon(icon("stop" if running else "play", p.danger if running else p.on_ok))
        self.pin_button.setIcon(icon("pin", p.accent))
        self.full_button.setIcon(icon("expand", p.accent))

    def retheme(self) -> None:
        self.setStyleSheet(style_sheet())
        self.retheme_buttons()
        self.game_light.setStyleSheet(f"color: {game_light(self.game_level)}")
        self.draw_feed()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt's name)
        event.accept()
        self.back()
