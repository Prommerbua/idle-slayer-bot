"""The PySide6 main window, driven through its widgets as a user would (headless: see conftest.py)."""
from PySide6.QtCore import Qt


def test_start_and_stop_drive_the_bot(window, fake_bot, qtbot) -> None:
    main = window()
    dashboard = main.dashboard
    assert dashboard.state_label.text() == "Stopped"
    assert dashboard.start_button.text() == "Start"

    qtbot.mouseClick(dashboard.start_button, Qt.MouseButton.LeftButton)

    assert len(fake_bot.started) == 1
    assert dashboard.state_label.text() == "Running"
    assert dashboard.start_button.text() == "Stop"

    qtbot.mouseClick(dashboard.start_button, Qt.MouseButton.LeftButton)
    main.poll()

    assert dashboard.state_label.text() == "Stopped"
    assert dashboard.start_button.text() == "Start"


def test_the_dashboard_follows_pauses_and_the_ascension_estimate(window, fake_bot, bot_events) -> None:
    main = window()
    main.dashboard.start_or_stop()
    estimate = "Ascension: 6.4% now -> 10% in ~21 min (~15:25), +0.18%/min"
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "Ascension estimate", "text": estimate},
               {"ts": 3.0, "event": "Paused: paused with Home"})

    main.poll()

    assert main.dashboard.state_label.text() == "Paused"
    assert main.dashboard.detail_label.text() == "Paused with Home. Press Home to resume."
    assert main.dashboard.estimate_label.text() == estimate

    bot_events({"ts": 4.0, "event": "Resumed"})
    main.poll()

    assert main.dashboard.state_label.text() == "Running"
    assert main.dashboard.game_label.text() == "Idle Slayer found, 1280×720"


def test_the_window_polls_the_bot_by_itself(window, fake_bot, bot_events, qtbot) -> None:
    main = window()
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "Paused: game not focused"})

    qtbot.waitUntil(lambda: main.dashboard.state_label.text() == "Paused", timeout=2000)


def test_closing_with_the_bot_running_asks_and_stops_it(window, fake_bot) -> None:
    main = window()
    main.dashboard.start_or_stop()
    answers = [False, True]
    asked = []
    main.confirm = lambda question: asked.append(question) or answers.pop(0)

    assert not main.close()
    assert main.control.status().running

    assert main.close()
    assert not main.control.status().running
    assert asked == ["Stop the bot and quit?"] * 2


def test_main_opens_the_window_until_it_is_closed(tmp_path, monkeypatch, qapp) -> None:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    import idle_runner.control as control_module
    from idle_runner.ui.qt import app
    from idle_runner.ui.qt.window import MainWindow
    from tests.ui.qt.conftest import no_game

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(control_module, "open_backend", no_game)
    seen = []

    def close() -> None:
        windows = [w for w in QApplication.topLevelWidgets() if isinstance(w, MainWindow) and w.isVisible()]
        seen.extend(windows)
        for w in windows:
            w.close()

    QTimer.singleShot(100, close)

    assert app.main(tmp_path / "config.toml") == 0
    assert len(seen) == 1


def test_the_dashboard_says_the_game_isn_t_running(window) -> None:
    main = window()

    main.poll()

    assert main.dashboard.game_label.text() == "Idle Slayer isn't running"
