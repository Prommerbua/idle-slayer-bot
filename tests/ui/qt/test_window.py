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
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "Ascension estimate", "percent": 6.4, "target": 10, "rate": 0.18, "minutes": 20.6, "eta": "15:25"},
               {"ts": 3.0, "event": "Paused: paused with Home"})

    main.poll()

    assert main.dashboard.state_label.text() == "Paused"
    assert main.dashboard.detail_label.text() == "Paused with Home. Press Home to resume."
    assert main.dashboard.estimate_label.text() == "Ascension: 6.4% now -> 10% in ~21 min (~15:25), +0.18%/min"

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
    monkeypatch.setattr("idle_runner.ui.qt.window.latest_tag", lambda: None)  # no network in tests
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


def test_a_newer_release_is_offered_in_the_sidebar(window, monkeypatch, qtbot) -> None:
    import webbrowser

    import idle_runner.ui.qt.window as window_module
    monkeypatch.setattr(window_module, "latest_tag", lambda: "v99.0.0")
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    main = window()

    qtbot.waitUntil(lambda: not main.update_button.isHidden(), timeout=2000)

    assert main.update_button.text() == "Version 99.0.0 is available"
    qtbot.mouseClick(main.update_button, Qt.MouseButton.LeftButton)
    assert opened == ["https://github.com/Prommerbua/idle-slayer-bot/releases"]


def test_no_update_is_offered_when_there_is_none(window, qtbot) -> None:
    main = window()  # conftest: no release found
    main.poll()

    assert main.update_button.isHidden()
    assert main.version_label.text().startswith("Version ")


def test_the_support_button_opens_the_donation_page(window, monkeypatch, qtbot) -> None:
    import webbrowser

    import idle_runner.ui.qt.window as window_module
    monkeypatch.setattr(window_module, "DONATE_URL", "https://buymeacoffee.com/example")
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    main = window()

    qtbot.mouseClick(main.support_button, Qt.MouseButton.LeftButton)

    assert opened == ["https://buymeacoffee.com/example"]


def test_no_support_button_without_a_donation_page(window, monkeypatch) -> None:
    import idle_runner.ui.qt.window as window_module
    monkeypatch.setattr(window_module, "DONATE_URL", "")

    assert window().support_button is None


def test_the_help_page_explains_the_setup_and_links_the_project(window, monkeypatch, qtbot) -> None:
    import webbrowser
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    main = window()

    main.show_page("Help")

    assert "1280×720" in main.help.setup.text()
    assert "Ultra Ascend" in main.help.safety.text()
    qtbot.mouseClick(main.help.links["Report a problem"], Qt.MouseButton.LeftButton)
    assert opened == ["https://github.com/Prommerbua/idle-slayer-bot/issues/new/choose"]


def test_the_window_follows_the_system_s_light_or_dark_mode(window, monkeypatch) -> None:
    import idle_runner.ui.qt.window as window_module
    from idle_runner.ui.theme import LATTE, MOCHA, use
    main = window()
    assert MOCHA.bg in main.styleSheet()  # dark when the system doesn't say (offscreen)

    monkeypatch.setattr(window_module, "system_is_dark", lambda: False)
    try:
        main.apply_theme()
        assert LATTE.bg in main.styleSheet() and MOCHA.bg not in main.styleSheet()
    finally:
        use(dark=True)


def test_compact_mode_swaps_windows_and_back(window, fake_bot, qtbot) -> None:
    main = window()
    main.show()

    qtbot.mouseClick(main.compact_button, Qt.MouseButton.LeftButton)

    assert main.isHidden() and main.compact.isVisible()
    qtbot.mouseClick(main.compact.start_button, Qt.MouseButton.LeftButton)
    assert len(fake_bot.started) == 1
    main.poll()
    assert main.compact.start_button.text() == "Stop"

    qtbot.mouseClick(main.compact.full_button, Qt.MouseButton.LeftButton)

    assert main.isVisible() and not main.compact.isVisible()
    main.control.stop_and_wait()


def test_the_rail_names_every_page_in_spanish(window, monkeypatch) -> None:
    from idle_runner.ui.i18n import set_language
    set_language("es")
    try:
        main = window()
    finally:
        set_language("en")

    assert [button.toolTip() for button in main.nav_buttons.values()] == [
        "Panel", "Configuración", "Orden del árbol", "Actividad", "Ayuda"]
