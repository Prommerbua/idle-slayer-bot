"""The PySide6 window, headless: Qt's offscreen platform draws nothing on screen, so no window takes the game's
focus, and needs no display on Linux."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # before pytest-qt makes the QApplication

import pytest

import idle_runner.control as control_module
from idle_runner.control import BotControl


def no_game(name: str):
    raise RuntimeError("Idle Slayer isn't running")


@pytest.fixture
def window(tmp_path, monkeypatch, qtbot):
    """Build the main window on a config in tmp_path (events go to tmp_path/logs), with no game running."""
    from idle_runner.ui.qt.window import MainWindow

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(control_module, "open_backend", no_game)

    def build(config_text: str = "") -> MainWindow:
        config = tmp_path / "config.toml"
        config.write_text(config_text, encoding="utf-8")
        main = MainWindow(BotControl(config), confirm=lambda question: True)
        qtbot.addWidget(main)
        return main

    return build


@pytest.fixture
def bot_events(tmp_path):
    """Append records to the events file the window follows, as the bot would."""
    path = tmp_path / "logs" / "events.jsonl"

    def write(*records: dict) -> None:
        path.parent.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.writelines(json.dumps(record) + "\n" for record in records)

    return write
