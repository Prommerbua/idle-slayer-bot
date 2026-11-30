"""The Activity page of the PySide6 window (headless: see conftest.py)."""
import time


def shown(main) -> str:
    return main.activity.view.toPlainText()


def test_the_activity_shows_what_the_bot_did_as_it_happens(window, fake_bot, bot_events) -> None:
    main = window()
    assert shown(main) == "Nothing yet. Press Start on the Dashboard."
    main.dashboard.start_or_stop()
    ts = time.mktime((2026, 11, 30, 14, 5, 0, 0, 0, -1))
    bot_events({"ts": ts, "event": "Bot started"},
               {"ts": ts, "event": "AutoUpgrade Done", "upgrades": 3, "equipment": 0},
               {"ts": ts, "event": "routine_start", "name": "auto_upgrade"},  # noise: not in the feed
               {"ts": ts, "event": "Sync timeout", "where": "BonusStage2-s1"})

    main.poll()

    assert shown(main).splitlines() == ["14:05  Bot started", "14:05  Bought 3 upgrades",
                                        "14:05  Sync timeout: BonusStage2-s1"]


def test_a_filter_shows_one_kind_of_line(window, fake_bot, bot_events) -> None:
    main = window()
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "AutoUpgrade Done", "upgrades": 3},
               {"ts": 3.0, "event": "Sync timeout", "where": "BonusStage2-s1"})
    main.poll()

    main.activity.filter.setCurrentIndex(main.activity.filter.findData("Problems"))

    assert [line[7:] for line in shown(main).splitlines()] == ["Sync timeout: BonusStage2-s1"]


def test_bot_output_shows_the_bot_s_console_lines(window, fake_bot, qtbot) -> None:
    main = window()
    fake_bot.output = ["Bot started\n", "INFO jumper on\n"]
    main.dashboard.start_or_stop()

    main.activity.raw.setChecked(True)
    qtbot.waitUntil(lambda: shown(main).endswith("INFO jumper on"), timeout=3000)

    assert [line[7:] for line in shown(main).splitlines()] == ["Bot started", "INFO jumper on"]
