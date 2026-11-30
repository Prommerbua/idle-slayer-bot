"""The Settings page: one group per card (ui/fields.py), saved to config.toml a moment after each change.
Problems show at the top, named by their labels; nothing pops up but the question about outside changes."""
from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget)

from idle_runner.control import BotControl, Settings
from idle_runner.ui.fields import CARDS, FIELDS, Field, friendly
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.page import Page
from idle_runner.ui.theme import PALETTE

SAVE_DELAY_MS = 600
UNBOUNDED = 10_000  # a spin box's limit where the field has none
WARNING_COLOUR = PALETTE.warning
ERROR_COLOUR = PALETTE.danger_text


class SettingsPage(Page):
    name = "Settings"

    def __init__(self, control: BotControl, confirm: Callable[[str], bool]) -> None:
        """`confirm(question)`: ask the user yes or no (whether to replace changes made outside the window)."""
        super().__init__()
        self.control, self.confirm = control, confirm
        self.inputs: dict[str, QWidget] = {}  # each setting's input: QCheckBox, QSpinBox, QComboBox, ...
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(SAVE_DELAY_MS)
        self.save_timer.timeout.connect(self.save)

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.check_button = QPushButton(t("Check game settings now"))
        self.check_button.clicked.connect(self.check_game_settings)
        game = QHBoxLayout()
        game.addWidget(QLabel(t("The bot checks Idle Slayer's own settings at the first Start of each day.")), 1)
        game.addWidget(self.check_button)

        cards = QWidget()
        cards_layout = QVBoxLayout(cards)
        for card in CARDS:
            group = QGroupBox(t(card))
            rows = QVBoxLayout(group)
            for key, field in FIELDS.items():
                if field.card == card:
                    rows.addWidget(self.row(key, field, getattr(control.settings, key)))
            cards_layout.addWidget(group)
        cards_layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(cards)

        layout = QVBoxLayout(self)
        layout.addWidget(self.message)
        layout.addLayout(game)
        layout.addWidget(scroll, 1)
        self.load_error = ""
        if control.load_error:
            self.load_error = t("{problem}. These are the defaults; changing a setting saves them over {file}.",
                                problem=friendly(control.load_error), file=control.config_path.name)
        self.show_message(self.load_error, ERROR_COLOUR)
        self.update_dependents()

    # --- building ---
    def row(self, key: str, field: Field, value: object) -> QWidget:
        """The setting's label, input, unit, help and warning."""
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 4, 0, 4)
        line = QHBoxLayout()
        label = QLabel(t(field.label))
        font = label.font()
        font.setBold(True)
        label.setFont(font)
        widget = self.input(field, value)
        self.inputs[key] = widget
        if field.kind == "toggle":
            line.addWidget(widget)
            line.addWidget(label, 1)
        else:
            label.setMinimumWidth(250)
            line.addWidget(label)
            line.addWidget(widget)
            if field.kind == "slider":
                shown = QLabel(str(value))
                shown.setMinimumWidth(32)
                widget.valueChanged.connect(lambda v: shown.setText(str(v)))
                line.addWidget(shown)
            if field.unit:
                line.addWidget(QLabel(t(field.unit)))
            line.addStretch(1)
        layout.addLayout(line)
        for text, style in ((field.help, f"color: {PALETTE.muted}"),
                            (field.warning, f"color: {WARNING_COLOUR}")):
            if text:
                note = QLabel(t(text))
                note.setWordWrap(True)
                note.setStyleSheet(style)
                layout.addWidget(note)
        return box

    def input(self, field: Field, value: object) -> QWidget:
        """The widget that edits a setting, showing `value`; any change saves a moment later."""
        low = field.minimum if field.minimum is not None else -UNBOUNDED
        high = field.maximum if field.maximum is not None else UNBOUNDED
        if field.kind == "toggle":
            box = QCheckBox()
            box.setChecked(bool(value))
            box.toggled.connect(self.changed)
            return box
        if field.kind == "slider":
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(int(low), int(high))
            slider.setSingleStep(int(field.step))
            slider.setPageStep(int(field.step))
            slider.setMinimumWidth(220)
            slider.setValue(int(value))
            slider.valueChanged.connect(lambda v: self.snap(slider, field))
            return slider
        if field.kind == "choice":
            combo = QComboBox()
            combo.addItems([t(choice) for choice in field.choices])
            combo.setCurrentIndex(value - 1 if isinstance(value, int) else (field.values or field.choices).index(value))
            combo.currentIndexChanged.connect(self.changed)
            return combo
        if field.kind == "text":
            entry = QLineEdit(str(value))
            entry.setMinimumWidth(200)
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
        spin.valueChanged.connect(self.changed)
        return spin

    def snap(self, slider: QSlider, field: Field) -> None:
        """Keep a slider on its steps (dragging can stop anywhere)."""
        snapped = int(round(slider.value() / field.step) * field.step)
        if snapped != slider.value():
            slider.setValue(snapped)  # comes back here, then saves
            return
        self.changed()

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
            self.show_message(friendly(str(exc)), ERROR_COLOUR)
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

    def show_message(self, text: str, colour: str = "") -> None:
        self.message.setText(text)
        self.message.setStyleSheet(f"color: {colour}" if colour else "")
        self.message.setVisible(bool(text))
