"""The Dashboard page: the bot's status (running or paused, the game window) with Buy now and Start/Stop, the
ascension estimate with its progress bar and Ascend now, this run's numbers, the activity feed with filters and the
minions out on missions (minions_card.py)."""
import time
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

from idle_runner.activity import AscensionEstimate
from idle_runner.control import BotControl, Status
from idle_runner.ui.activity import FILTERS
from idle_runner.ui.feed import Feed
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.feed_view import FeedView
from idle_runner.ui.qt.icons import icon
from idle_runner.ui.qt.minions_card import MinionsCard
from idle_runner.ui.qt.page import Page
from idle_runner.ui.status import estimate_text, game_text, state_text
from idle_runner.ui.theme import palette

STATS = ("Running for", "Upgrades", "Equipment", "Last bonus", "Problems",  # the tiles
         "Minigames", "Ascensions", "Tree nodes", "Silver boxes")  # the line under them
TILES = 5
LATEST = 200  # feed lines drawn at most
PROGRESS_STEPS = 1000


def game_light(level: str) -> str:
    """The game light's colour for game_text's level."""
    p = palette()
    return {"ok": p.light, "warning": p.warning, "off": p.danger}[level]


def restyle(widget: QWidget, name: str | None = None, **properties: object) -> None:
    """Change a widget's object name or style properties and let the style sheet pick them up."""
    if name is not None:
        widget.setObjectName(name)
    for key, value in properties.items():
        widget.setProperty(key, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def card(name: str = "card") -> QFrame:
    frame = QFrame()
    frame.setObjectName(name)
    return frame


class DashboardPage(Page):
    name = "Dashboard"

    def __init__(self, control: BotControl, feed: Feed, changed: Callable[[], None],
                 ready_to_start: Callable[[], bool] = lambda: True,
                 confirm: Callable[[str], bool] = lambda question: True) -> None:
        """`changed`: the bot or the feed changed (the window refreshes every page). `ready_to_start()`: called
        before the bot starts; False keeps it from starting (settings that could not be saved). `confirm(question)`:
        ask the user yes or no (before Ascend now)."""
        super().__init__()
        self.control, self.feed, self.changed = control, feed, changed
        self.ready_to_start, self.confirm = ready_to_start, confirm
        self.drawn = -1  # feed.added when the feed was last drawn
        self.running = False

        # --- status: what the bot does, the game light, Buy now and Start/Stop ---
        self.state_label = QLabel(t("Stopped"))
        self.state_label.setObjectName("title")
        self.detail_label = QLabel()
        self.detail_label.setObjectName("muted")
        self.detail_label.setWordWrap(True)
        self.game_light = QLabel("●")
        self.game_label = QLabel(t("Looking for Idle Slayer…"))
        self.game_label.setObjectName("muted")
        chip = card("gamechip")
        chip_layout = QHBoxLayout(chip)
        chip_layout.setContentsMargins(10, 2, 10, 2)
        chip_layout.setSpacing(6)
        chip_layout.addWidget(self.game_light)
        chip_layout.addWidget(self.game_label)
        self.buy_button = QPushButton(t("Buy now"))  # a shop visit at the bot's next check
        self.buy_button.clicked.connect(self.buy_now)
        self.start_button = QPushButton(t("Start"))
        self.start_button.setObjectName("start")
        self.start_button.setMinimumWidth(130)
        self.start_button.clicked.connect(self.start_or_stop)

        self.restart_bar = card("banner")
        self.restart_button = QPushButton(t("Restart"))
        self.restart_button.setObjectName("primary")
        self.restart_button.clicked.connect(self.restart)
        restart = QHBoxLayout(self.restart_bar)
        restart.setContentsMargins(14, 6, 6, 6)
        warning = QLabel(t("Settings changed. Restart the bot to use them."))
        restart.addWidget(warning, 1)
        restart.addWidget(self.restart_button)
        self.restart_bar.hide()

        # --- the ascension estimate ---
        self.estimate_label = QLabel()  # status.estimate_text
        self.estimate_label.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setRange(0, PROGRESS_STEPS)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.ascend_button = QPushButton(t("Ascend now"))
        self.ascend_button.setObjectName("accent")
        self.ascend_button.clicked.connect(self.ascend_now)

        status = card()
        top = QHBoxLayout()
        words = QVBoxLayout()
        title = QHBoxLayout()
        title.addWidget(self.state_label)
        title.addSpacing(6)
        title.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
        title.addStretch(1)
        words.addLayout(title)
        words.addWidget(self.detail_label)
        top.addLayout(words, 1)
        top.addWidget(self.buy_button, 0, Qt.AlignmentFlag.AlignTop)
        top.addWidget(self.start_button, 0, Qt.AlignmentFlag.AlignTop)
        ascension = QHBoxLayout()
        ascension.addWidget(self.estimate_label, 1)
        ascension.addWidget(self.ascend_button)
        status_layout = QVBoxLayout(status)
        status_layout.setContentsMargins(18, 14, 18, 16)
        status_layout.setSpacing(10)
        status_layout.addLayout(top)
        status_layout.addWidget(self.restart_bar)
        status_layout.addLayout(ascension)
        status_layout.addWidget(self.progress)

        # --- this run's numbers: tiles, then the smaller counts in one line ---
        self.stat_values: dict[str, QLabel] = {}
        self.tiles: dict[str, QFrame] = {}
        tiles = QGridLayout()
        tiles.setSpacing(10)
        for i, name in enumerate(STATS[:TILES]):
            tile = card("tile")
            value = QLabel("–")
            value.setObjectName("stat")
            label = QLabel(t(name))
            label.setObjectName("muted")
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(14, 10, 14, 10)
            tile_layout.setSpacing(0)
            tile_layout.addWidget(value)
            tile_layout.addWidget(label)
            tiles.addWidget(tile, 0, i)
            self.stat_values[name], self.tiles[name] = value, tile
        minor = QHBoxLayout()
        minor.setContentsMargins(6, 0, 6, 0)
        minor.setSpacing(18)
        self.minor_labels: dict[str, QLabel] = {}
        for name in STATS[TILES:]:
            value = QLabel("0")
            label = QLabel(t(name))
            pair = QHBoxLayout()
            pair.setSpacing(5)
            pair.addWidget(label)
            pair.addWidget(value)
            minor.addLayout(pair)
            self.stat_values[name], self.minor_labels[name] = value, label
        minor.addStretch(1)

        # --- the feed, with filters, and the problem note under it ---
        self.filters = QButtonGroup(self)
        self.filters.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}
        header = QHBoxLayout()
        heading = QLabel(t("Activity"))
        heading.setObjectName("heading")
        header.addWidget(heading)
        header.addSpacing(8)
        for name in FILTERS:
            chip_button = QPushButton(t(name))
            chip_button.setObjectName("chip")
            chip_button.setCheckable(True)
            chip_button.setChecked(name == next(iter(FILTERS)))
            self.filters.addButton(chip_button)
            self.filter_buttons[name] = chip_button
            header.addWidget(chip_button)
        header.addStretch(1)
        self.filters.buttonToggled.connect(lambda *_: self.draw_feed())
        self.latest = FeedView()
        self.note = QLineEdit()
        self.note.setPlaceholderText(t("What happened (optional)"))
        self.note.returnPressed.connect(self.mark_problem)
        self.mark_button = QPushButton(t("Mark problem"))
        self.mark_button.clicked.connect(self.mark_problem)
        note = QHBoxLayout()
        asked = QLabel(t("Something went wrong?"))
        asked.setObjectName("muted")
        note.addWidget(asked)
        note.addWidget(self.note, 1)
        note.addWidget(self.mark_button)
        activity = card()
        activity_layout = QVBoxLayout(activity)
        activity_layout.setContentsMargins(16, 12, 16, 12)
        activity_layout.addLayout(header)
        activity_layout.addWidget(self.latest, 1)
        activity_layout.addLayout(note)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        layout.addWidget(status)
        layout.addLayout(tiles)
        layout.addLayout(minor)
        self.minions = MinionsCard(control.minion_portrait)
        self.minions.setFixedWidth(290)
        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        bottom.addWidget(activity, 1)
        bottom.addWidget(self.minions)
        layout.addLayout(bottom, 1)
        self.retheme()

    # --- actions ---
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

    def ascend_now(self) -> None:
        """Ask first (an ascension can't be undone), then have the running bot ascend at its next slow check."""
        if not self.control.status().running:
            self.feed.add("state", t("Start the bot first: it ascends while it runs."))
        elif self.confirm(t("Ascend now? This resets your run and can't be undone. The bot never Ultra Ascends.")):
            if self.control.ascend_now():
                self.feed.add("ascend", t("The bot ascends at its next check, in a few seconds."))
            else:  # it stopped meanwhile
                self.feed.add("state", t("Start the bot first: it ascends while it runs."))
        self.changed()

    def mark_problem(self) -> None:
        """Keep the black box's last minutes with the user's note (logs/marks/)."""
        text = self.note.text().strip() or t("(no description)")
        folder = self.control.mark_problem(text)
        self.note.clear()
        self.feed.add("state", t("Marked: {text} (saved in {folder})", text=text, folder=folder))
        self.changed()

    # --- showing ---
    def refresh(self, status: Status) -> None:
        title, detail = state_text(status)
        self.state_label.setText(title)
        self.detail_label.setText(detail)
        if status.running != self.running or self.drawn == -1:
            self.running = status.running
            self.start_button.setText(t("Stop") if status.running else t("Start"))
            restyle(self.start_button, "stop" if status.running else "start")
            self.retheme_buttons()
        self.restart_bar.setHidden(not status.settings_changed)
        self.game_level, text = game_text(status.game)
        self.game_light.setStyleSheet(f"color: {game_light(self.game_level)}")
        self.game_label.setText(text)
        for name, value in stat_texts(status).items():
            self.stat_values[name].setText(value)
        problems = status.run.problems > 0
        if self.tiles["Problems"].property("alert") != problems:
            restyle(self.tiles["Problems"], alert=problems)
            restyle(self.stat_values["Problems"], alert=problems)
        for name, label in self.minor_labels.items():
            shade = "faint" if self.stat_values[name].text() == "0" else "muted"
            if label.objectName() != shade:
                restyle(label, shade)
                restyle(self.stat_values[name], shade)
        self.show_estimate(status.run.estimate)
        self.minions.show_missions(status.run.missions)
        if self.drawn != self.feed.added:
            self.draw_feed()

    def show_estimate(self, estimate: AscensionEstimate | None) -> None:
        self.estimate_label.setText(estimate_text(estimate) or t("Ascension: no reading yet"))
        shade = "" if estimate else "muted"
        if self.estimate_label.objectName() != shade:
            restyle(self.estimate_label, shade)
        if estimate is None or not estimate.target:
            self.progress.hide()
            return
        self.progress.setValue(round(min(estimate.percent / estimate.target, 1) * PROGRESS_STEPS))
        self.progress.show()

    def draw_feed(self) -> None:
        self.drawn = self.feed.added
        chosen = next((name for name, button in self.filter_buttons.items() if button.isChecked()), None)
        kinds = FILTERS.get(chosen) if chosen else None
        lines = [line for line in self.feed.lines if line[1] != "raw" and (kinds is None or line[1] in kinds)]
        self.latest.show_lines(lines[-LATEST:], t("Nothing yet."), follow=True)

    def retheme_buttons(self) -> None:
        p = palette()
        running = self.start_button.objectName() == "stop"
        self.start_button.setIcon(icon("stop" if running else "play", p.danger if running else p.on_ok))
        self.ascend_button.setIcon(icon("up", p.accent))

    def retheme(self) -> None:
        self.retheme_buttons()
        self.minions.retheme()
        if hasattr(self, "game_level"):
            self.game_light.setStyleSheet(f"color: {game_light(self.game_level)}")
        self.draw_feed()


def stat_texts(status: Status) -> dict[str, str]:
    """This run's numbers as the dashboard shows them."""
    s = status.run
    minutes = int((time.time() - s.started_ts) // 60) if status.running and s.started_ts else None
    return {"Running for": "–" if minutes is None else f"{minutes // 60}h {minutes % 60:02d}m",
            "Upgrades": str(s.upgrades), "Equipment": str(s.equipment), "Ascensions": str(s.ascensions),
            "Last bonus": "–" if s.last_bonus is None else f"+{s.last_bonus}%", "Tree nodes": str(s.tree_nodes),
            "Minigames": str(s.minigames), "Silver boxes": str(s.boxes), "Problems": str(s.problems)}
