"""The Settings page: an index of the cards (ui/fields.py) with a search box on the left, the cards on the right,
saved to config.toml a moment after each change. Problems show at the top, named by their labels; nothing pops up
but the question about outside changes."""
from collections.abc import Callable

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget)

from idle_runner.control import BotControl, Settings
from idle_runner.ui.fields import CARDS, FIELDS, Field, friendly
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.page import Page
from idle_runner.ui.theme import palette

SAVE_DELAY_MS = 600
UNBOUNDED = 10_000  # a spin box's limit where the field has none
INDENT = 22  # a setting that needs a toggle sits this far in under it


class Switch(QCheckBox):
    """An on/off switch: a QCheckBox drawn as a pill, in the palette's colours."""

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt's name)
        return QSize(44, 26)

    def hitButton(self, pos) -> bool:  # noqa: N802 (Qt's name): the whole pill toggles
        return self.rect().contains(pos)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 (Qt's name)
        p = palette()
        on = self.isChecked()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.45)
        track = QRectF(1, 2, 40, 22)
        painter.setPen(QColor(p.accent if on or self.hasFocus() else p.hover))
        painter.setBrush(QColor(p.accent if on else p.raised))
        painter.drawRoundedRect(track, 11, 11)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(p.on_accent if on else p.muted))
        painter.drawEllipse(QRectF(22 if on else 5, 6, 14, 14))
        painter.end()


class SettingsPage(Page):
    name = "Settings"

    def __init__(self, control: BotControl, confirm: Callable[[str], bool]) -> None:
        """`confirm(question)`: ask the user yes or no (whether to replace changes made outside the window)."""
        super().__init__()
        self.control, self.confirm = control, confirm
        self.inputs: dict[str, QWidget] = {}  # each setting's input: Switch, QSpinBox, QComboBox, ...
        self.rows: dict[str, QWidget] = {}
        self.search_texts: dict[str, str] = {}  # what the search box looks in, per setting
        self.cards: dict[str, QFrame] = {}
        self.headings: dict[str, QLabel] = {}
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(SAVE_DELAY_MS)
        self.save_timer.timeout.connect(self.save)

        # --- left: title, search, the index of cards, the game settings check ---
        title = QLabel(t("Settings"))
        title.setObjectName("title")
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("Search settings"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_rows)
        self.toc = QListWidget()
        self.toc.setObjectName("toc")
        self.toc.addItems([t(card) for card in CARDS])
        self.toc.itemClicked.connect(lambda item: self.show_card(CARDS[self.toc.row(item)]))
        self.check_button = QPushButton(t("Check game settings now"))
        self.check_button.setToolTip(t("The bot checks Idle Slayer's own settings at the first Start of each day."))
        self.check_button.clicked.connect(self.check_game_settings)
        side = QVBoxLayout()
        side.setSpacing(8)
        side.addWidget(title)
        side.addWidget(self.search)
        side.addWidget(self.toc, 1)
        side.addWidget(self.check_button)
        side_box = QWidget()
        side_box.setFixedWidth(210)
        side_box.setLayout(side)

        # --- right: messages, then the cards ---
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.no_match = QLabel(t("No setting matches."))
        self.no_match.setObjectName("muted")
        self.no_match.hide()
        cards = QWidget()
        cards.setObjectName("cards")
        cards_layout = QVBoxLayout(cards)
        cards_layout.setContentsMargins(0, 0, 8, 0)
        cards_layout.setSpacing(12)
        cards_layout.addWidget(self.no_match)
        for card in CARDS:
            frame = QFrame()
            frame.setObjectName("card")
            rows = QVBoxLayout(frame)
            rows.setContentsMargins(18, 12, 18, 8)
            rows.setSpacing(0)
            heading = QLabel(t(card))
            heading.setObjectName("heading")
            rows.addWidget(heading)
            for key, field in FIELDS.items():
                if field.card == card:
                    rows.addWidget(self.row(key, field, getattr(control.settings, key)))
            cards_layout.addWidget(frame)
            self.cards[card], self.headings[card] = frame, heading
        cards_layout.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(cards)
        self.scroll.verticalScrollBar().valueChanged.connect(self.follow_scroll)
        main = QVBoxLayout()
        main.addWidget(self.message)
        main.addWidget(self.scroll, 1)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 18, 12, 18)
        layout.setSpacing(16)
        layout.addWidget(side_box)
        layout.addLayout(main, 1)
        self.toc.setCurrentRow(0)
        self.load_error = ""
        if control.load_error:
            self.load_error = t("{problem}. These are the defaults; changing a setting saves them over {file}.",
                                problem=friendly(control.load_error), file=control.config_path.name)
        self.show_message(self.load_error, "error")
        self.update_dependents()

    # --- building ---
    def row(self, key: str, field: Field, value: object) -> QWidget:
        """The setting's label, help and warning on the left; its input and unit on the right."""
        box = QWidget()
        box.setObjectName("row")
        layout = QHBoxLayout(box)
        layout.setContentsMargins(INDENT if field.depends_on else 0, 9, 0, 9)
        layout.setSpacing(14)
        words = QVBoxLayout()
        words.setSpacing(2)
        label = QLabel(t(field.label))
        font = label.font()
        font.setBold(True)
        label.setFont(font)
        label.setWordWrap(True)
        words.addWidget(label)
        for text, name in ((field.help, "muted"), (field.warning, "warning")):
            if text:
                note = QLabel(t(text))
                note.setObjectName(name)
                note.setWordWrap(True)
                words.addWidget(note)
        layout.addLayout(words, 1)
        widget = self.input(field, value)
        self.inputs[key] = widget
        label.setBuddy(widget)
        if field.kind == "slider":
            shown = QLabel(str(value))
            shown.setMinimumWidth(32)
            shown.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            widget.valueChanged.connect(lambda v: shown.setText(str(v)))
            layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
            layout.addWidget(shown, 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        if field.unit:
            unit = QLabel(t(field.unit))
            unit.setObjectName("muted")
            unit.setMinimumWidth(52)
            layout.addWidget(unit, 0, Qt.AlignmentFlag.AlignVCenter)
        elif field.kind not in ("toggle", "text", "choice"):
            layout.addSpacing(52 + 14)
        self.rows[key] = box
        self.search_texts[key] = " ".join(t(text) for text in (field.label, field.help, field.warning) if text).lower()
        return box

    def input(self, field: Field, value: object) -> QWidget:
        """The widget that edits a setting, showing `value`; any change saves a moment later."""
        low = field.minimum if field.minimum is not None else -UNBOUNDED
        high = field.maximum if field.maximum is not None else UNBOUNDED
        if field.kind == "toggle":
            switch = Switch()
            switch.setChecked(bool(value))
            switch.setAccessibleName(t(field.label))
            switch.toggled.connect(self.changed)
            return switch
        if field.kind == "slider":
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(int(low), int(high))
            slider.setSingleStep(int(field.step))
            slider.setPageStep(int(field.step))
            slider.setMinimumWidth(200)
            slider.setValue(int(value))
            slider.valueChanged.connect(lambda v: self.snap(slider, field))
            return slider
        if field.kind == "choice":
            combo = QComboBox()
            combo.addItems([t(choice) for choice in field.choices])
            combo.setCurrentIndex(value - 1 if isinstance(value, int) else (field.values or field.choices).index(value))
            combo.setMinimumWidth(170)
            combo.currentIndexChanged.connect(self.changed)
            return combo
        if field.kind == "text":
            entry = QLineEdit(str(value))
            entry.setMinimumWidth(220)
            entry.textChanged.connect(self.changed)
            return entry
        spin: QSpinBox | QDoubleSpinBox
        if field.kind == "int":
            spin = QSpinBox()
            spin.setRange(int(low), int(high))
            spin.setSingleStep(int(field.step))
        else:
            spin = QDoubleSpinBox()
            spin.setDecimals(2)
            spin.setRange(low, high)
            spin.setSingleStep(field.step)
        spin.setValue(value)  # type: ignore[arg-type]
        spin.setMinimumWidth(90)
        spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        spin.valueChanged.connect(self.changed)
        return spin

    def snap(self, slider: QSlider, field: Field) -> None:
        """Keep a slider on its steps (dragging can stop anywhere)."""
        snapped = int(round(slider.value() / field.step) * field.step)
        if snapped != slider.value():
            slider.setValue(snapped)  # comes back here, then saves
            return
        self.changed()

    # --- finding a setting ---
    def show_card(self, card: str) -> None:
        """Scroll the card to the top."""
        self.scroll.verticalScrollBar().setValue(self.cards[card].y())

    def follow_scroll(self, top: int) -> None:
        """Mark the card at the top of the view in the index."""
        shown = [card for card in CARDS if not self.cards[card].isHidden()]
        current = next((card for card in reversed(shown) if self.cards[card].y() <= top + 24), shown[0] if shown else "")
        if current:
            self.toc.blockSignals(True)
            self.toc.setCurrentRow(CARDS.index(current))
            self.toc.blockSignals(False)

    def filter_rows(self, text: str) -> None:
        """Show only the settings whose label, help or warning holds every word typed; cards without one hide."""
        words = text.lower().split()
        for key, row in self.rows.items():
            row.setHidden(not all(word in self.search_texts[key] for word in words))
        any_shown = False
        for i, card in enumerate(CARDS):
            shown = any(not self.rows[key].isHidden() for key, field in FIELDS.items() if field.card == card)
            self.cards[card].setHidden(not shown)
            self.toc.item(i).setHidden(not shown)
            any_shown = any_shown or shown
        self.no_match.setVisible(not any_shown)

    # --- reading and saving ---
    def value(self, key: str) -> object:
        """A setting's value as the page shows it, of the type Settings has."""
        field, widget = FIELDS[key], self.inputs[key]
        if isinstance(widget, QCheckBox):
            return widget.isChecked()
        if isinstance(widget, QComboBox):
            index = widget.currentIndex()
            return index + 1 if isinstance(getattr(Settings(), key), int) else (field.values or field.choices)[index]
        if isinstance(widget, QLineEdit):
            return widget.text().strip()
        if isinstance(widget, QDoubleSpinBox):
            return float(widget.value())
        return int(widget.value())  # QSpinBox, QSlider

    def read(self) -> Settings:
        """The settings as the page shows them. The tree order is the saved one: the Tree order page edits it."""
        return Settings(**{key: self.value(key) for key in FIELDS}, tree_order=self.control.settings.tree_order)

    def changed(self) -> None:
        self.update_dependents()
        self.save_timer.start()  # restarts it: one save once the changes stop

    @property
    def pending(self) -> bool:
        """A change waits to be saved."""
        return self.save_timer.isActive()

    def save(self) -> bool:
        """Write config.toml if the page is valid and differs from the file. False if it wasn't saved."""
        self.save_timer.stop()
        question = t("{file} changed outside this window. Replace those changes with the settings shown here?\n\n"
                     "(No: close the window and open it again to see them.)", file=self.control.config_path.name)
        try:
            result = self.control.save_settings(self.read(), lambda: self.confirm(question))
        except ValueError as exc:
            self.show_message(friendly(str(exc)), "error")
            return False
        if result == "kept":
            return False
        self.load_error = ""
        self.show_message("")
        return True

    def closing(self) -> None:
        if self.pending:
            self.save()

    # --- the rest ---
    def update_dependents(self) -> None:
        """A field that only matters while a toggle is on is greyed out while it is off."""
        for key, field in FIELDS.items():
            if field.depends_on:
                self.inputs[key].setEnabled(self.inputs[field.depends_on].isChecked())

    def check_game_settings(self) -> None:
        """The game's settings are checked once a day: check them again, now or at the next Start."""
        if self.control.check_game_settings() == "now":
            self.show_message(t("The bot checks the game's settings in a few seconds, while the game is in front."))
        else:
            self.show_message(t("The bot checks the game's settings at the next Start."))

    def show_message(self, text: str, kind: str = "") -> None:
        """`kind`: "error" for a problem, "" for news."""
        self.message.setText(text)
        self.message.setObjectName(kind)
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
        self.message.setVisible(bool(text))

    def retheme(self) -> None:
        for widget in self.inputs.values():
            if isinstance(widget, Switch):
                widget.update()
