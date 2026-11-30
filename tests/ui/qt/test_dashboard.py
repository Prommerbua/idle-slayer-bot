"""The Dashboard page of the PySide6 window (headless: see conftest.py)."""
import os

from PySide6.QtCore import Qt


def test_the_dashboard_counts_this_run(window, fake_bot, bot_events) -> None:
    main = window()
    assert main.dashboard.stat_values["Running for"].text() == "–"
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"},
               {"ts": 2.0, "event": "AutoUpgrade Done", "upgrades": 3, "equipment": 2},
               {"ts": 3.0, "event": "Ascend bonus", "percent": 5.1},
               {"ts": 4.0, "event": "Sync timeout", "where": "BonusStage2-s1"})

    main.poll()

    stats = {name: label.text() for name, label in main.dashboard.stat_values.items()}
    assert (stats["Upgrades"], stats["Equipment"], stats["Last bonus"], stats["Problems"]) == ("3", "2", "+5.1%", "1")
    assert stats["Running for"].endswith("m")


def latest(main) -> list[str]:
    return [line[7:] for line in main.dashboard.latest.toPlainText().splitlines()]


def test_latest_shows_the_last_lines_of_the_feed(window, fake_bot, bot_events) -> None:
    main = window()
    assert main.dashboard.latest.toPlainText() == "Nothing yet."
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"}, *[{"ts": 2.0 + i, "event": "AutoUpgrade Done", "upgrades": i + 2}
                                                     for i in range(9)])

    main.poll()

    assert latest(main) == [f"Bought {i} upgrades" for i in range(3, 11)]  # the last 8


def test_buy_now_asks_the_running_bot(window, fake_bot, qtbot) -> None:
    main = window()
    main.dashboard.start_or_stop()

    qtbot.mouseClick(main.dashboard.buy_button, Qt.MouseButton.LeftButton)

    assert fake_bot.last.stdin.getvalue() == "buy-now\n"
    assert latest(main)[-1] == "The bot buys at its next check, in a few seconds."


def test_buy_now_with_the_bot_stopped_says_so(window, qtbot) -> None:
    main = window()

    qtbot.mouseClick(main.dashboard.buy_button, Qt.MouseButton.LeftButton)

    assert latest(main)[-1] == "Start the bot first: it buys while it runs."
    assert main.activity.view.toPlainText().endswith("Start the bot first: it buys while it runs.")


def test_mark_problem_keeps_the_recording_with_the_note(window, tmp_path, qtbot) -> None:
    main = window()
    qtbot.keyClicks(main.dashboard.note, "magnet bought")

    qtbot.mouseClick(main.dashboard.mark_button, Qt.MouseButton.LeftButton)

    folder = next((tmp_path / "logs" / "marks").iterdir())
    assert (folder / "note.txt").read_text(encoding="utf-8") == "magnet bought\n"
    assert latest(main)[-1] == f"Marked: magnet bought (saved in {folder.relative_to(tmp_path)})"  # logs/ is relative
    assert main.dashboard.note.text() == ""


def test_return_in_the_note_marks_it_too(window, qtbot) -> None:
    main = window()

    qtbot.keyClick(main.dashboard.note, Qt.Key.Key_Return)

    assert latest(main)[-1].startswith("Marked: (no description)")


def test_settings_saved_while_running_offer_a_restart(window, fake_bot, qtbot) -> None:
    main = window()
    main.dashboard.start_or_stop()
    assert main.dashboard.restart_bar.isHidden()
    main.settings_page.inputs["skip_bonus_stage"].setChecked(True)
    main.settings_page.save()

    main.poll()

    assert not main.dashboard.restart_bar.isHidden()
    qtbot.mouseClick(main.dashboard.restart_button, Qt.MouseButton.LeftButton)
    assert len(fake_bot.started) == 2
    assert main.control.status().running
    assert main.dashboard.restart_bar.isHidden()


def test_start_saves_a_pending_setting_first(window, fake_bot, tmp_path, qtbot) -> None:
    main = window()
    main.settings_page.inputs["skip_bonus_stage"].setChecked(True)
    assert main.settings_page.pending

    qtbot.mouseClick(main.dashboard.start_button, Qt.MouseButton.LeftButton)

    assert not main.settings_page.pending
    assert "skip_bonus_stage = true" in (tmp_path / "config.toml").read_text(encoding="utf-8")
    assert len(fake_bot.started) == 1 and not main.control.status().settings_changed


def test_start_waits_while_a_setting_can_t_be_saved(window, fake_bot, tmp_path, qtbot) -> None:
    main = window()
    config = tmp_path / "config.toml"
    config.write_text("[general]\njump_interval_ms = 50\n", encoding="utf-8")
    os.utime(config, (1, 1))  # changed outside the window
    main.confirm = lambda question: False  # keep the outside change
    main.settings_page.inputs["skip_bonus_stage"].setChecked(True)

    qtbot.mouseClick(main.dashboard.start_button, Qt.MouseButton.LeftButton)

    assert fake_bot.started == []
    assert main.current_page() == "Settings"
