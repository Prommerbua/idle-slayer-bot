"""The Dashboard page of the PySide6 window (headless: see conftest.py)."""
import os

import pytest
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


def test_the_feed_shows_what_the_bot_did(window, fake_bot, bot_events) -> None:
    main = window()
    assert main.dashboard.latest.toPlainText() == "Nothing yet."
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"}, *[{"ts": 2.0 + i, "event": "AutoUpgrade Done", "upgrades": i + 2}
                                                     for i in range(3)])

    main.poll()

    assert latest(main) == ["Bot started", "Bought 2 upgrades", "Bought 3 upgrades", "Bought 4 upgrades"]


def test_a_filter_chip_shows_one_kind_of_line(window, fake_bot, bot_events, qtbot) -> None:
    main = window()
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "AutoUpgrade Done", "upgrades": 2},
               {"ts": 3.0, "event": "Sync timeout", "where": "BonusStage2-s1"})
    main.poll()

    qtbot.mouseClick(main.dashboard.filter_buttons["Problems"], Qt.MouseButton.LeftButton)

    assert latest(main) == ["Sync timeout: BonusStage2-s1"]
    qtbot.mouseClick(main.dashboard.filter_buttons["Everything"], Qt.MouseButton.LeftButton)
    assert len(latest(main)) == 3


def test_problems_turn_their_tile_red_and_zeros_fade(window, fake_bot, bot_events) -> None:
    main = window()
    main.dashboard.start_or_stop()
    assert not main.dashboard.tiles["Problems"].property("alert")
    assert main.dashboard.minor_labels["Minigames"].objectName() == "faint"
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "Sync timeout", "where": "x"},
               {"ts": 3.0, "event": "Chesthunt Started"})

    main.poll()

    assert main.dashboard.tiles["Problems"].property("alert") is True
    assert main.dashboard.minor_labels["Minigames"].objectName() == "muted"


def test_ascend_now_asks_first_then_tells_the_running_bot(window, fake_bot, qtbot) -> None:
    main = window()
    main.dashboard.start_or_stop()
    asked = []
    main.confirm = lambda question: asked.append(question) or len(asked) > 1  # no, then yes

    qtbot.mouseClick(main.dashboard.ascend_button, Qt.MouseButton.LeftButton)
    assert fake_bot.last.stdin.getvalue() == ""  # said no

    qtbot.mouseClick(main.dashboard.ascend_button, Qt.MouseButton.LeftButton)
    assert fake_bot.last.stdin.getvalue() == "ascend-now\n"
    assert len(asked) == 2 and "can't be undone" in asked[0]
    assert latest(main)[-1] == "The bot ascends at its next check, in a few seconds."
    main.control.stop_and_wait()


def test_ascend_now_with_the_bot_stopped_says_so_without_asking(window, qtbot) -> None:
    main = window()
    main.confirm = lambda question: pytest.fail("asked")

    qtbot.mouseClick(main.dashboard.ascend_button, Qt.MouseButton.LeftButton)

    assert latest(main)[-1] == "Start the bot first: it ascends while it runs."


def test_the_estimate_fills_the_ascension_bar(window, fake_bot, bot_events) -> None:
    main = window()
    assert main.dashboard.estimate_label.text() == "Ascension: no reading yet"
    assert main.dashboard.progress.isHidden()
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "Ascension estimate", "percent": 6.4,
                                                     "target": 10, "rate": 0.18, "minutes": 20.6, "eta": "15:25"})

    main.poll()

    assert not main.dashboard.progress.isHidden()
    assert main.dashboard.progress.value() == 640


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


def test_the_minions_card_lists_the_missions_with_their_portraits(window, fake_bot, bot_events, tmp_path) -> None:
    import time

    import numpy as np

    from idle_runner.png import write_png
    knight = np.full((99, 100, 3), 0x45, dtype=np.uint8)
    knight[30:70, 30:70] = 255
    (tmp_path / "minions").mkdir()
    write_png(tmp_path / "minions" / "10.png", knight)
    main = window()
    card = main.dashboard.minions
    assert card.rows == [] and not card.empty.isHidden()
    main.dashboard.start_or_stop()
    now = time.time()
    bot_events({"ts": now, "event": "Bot started"},
               {"ts": now, "event": "Minion missions", "missions": [
                   {"minion": "White Knight", "cost": 10, "ends_ts": now - 10},
                   {"minion": "Dark Wizard", "cost": 150, "ends_ts": now + 2 * 3600 + 300}]})

    main.poll()

    assert [(row.name.text(), row.left.text()) for row in card.rows] == [("White Knight", "Back"),
                                                                         ("Dark Wizard", "2h 05m")]
    assert card.empty.isHidden()
    image = card.rows[0].picture.pixmap().toImage()
    assert image.pixelColor(0, 0).alpha() == 0  # the game's grey left out
    assert image.pixelColor(25, 25).name() == "#ffffff"
    assert card.rows[1].portrait is None  # never sent by the bot yet: a placeholder
