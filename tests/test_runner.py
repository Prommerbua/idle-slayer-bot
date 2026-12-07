import re
import signal
import time
from pathlib import Path
from dataclasses import replace
from datetime import date

import numpy as np
import pytest

import idle_runner.runner as runner_module
from idle_runner.config import Settings
from idle_runner.game import Game
from idle_runner.log import log
from idle_runner.minions import Visit
from idle_runner.state import load_state, update_state
from idle_runner.runner import (BOX_RETRY_MS, MAX_CONSECUTIVE_CRASHES, QUESTS_HOLDOFF_MS, RAGE_HOLDOFF_MS, SIX_COIN_TIMEOUT_MS,
                                 WINDOW_RETRY_MS, Runner, install_stop_signals, megahorde_shown)
from idle_runner.game import GameUnavailable, WindowGone
from tests.fakes import OFFSET, FakeBackend, read_png

MEGAHORDE = Path(__file__).parent / "fixtures" / "megahorde"


def show(fake: FakeBackend, name: str) -> None:
    """A recorded frame's middle (tests/fixtures/megahorde: client x 360-919, y 190-309)."""
    fake.frame[190:310, 360:920] = read_png(MEGAHORDE / f"{name}.png")


def test_silver_box_is_collected(game, fake, jumper, event_names) -> None:
    fake.paint(650, 36, 0xCA9700)
    Runner(game, Settings(), jumper).tick()

    assert (644, 49) in fake.clicks()
    assert "Silver Box Collected" in event_names()


def test_silver_box_matches_its_pulsing_button(game, fake, jumper) -> None:
    runner = Runner(game, Settings(), jumper)
    # Measured 2026-10-28 over 1,086 frames: the button pulses B78800 -> F8BB00 about once a second, about
    # 107 shades; the exact CA9700 of the original was 0.46% of them and never matched in 14 minutes.
    for color, expected in ((0xB78800, False), (0xC29100, True), (0xD9A400, True), (0xF8BB00, False)):
        fake.paint(650, 36, color)
        fake.actions.clear()
        runner.tick()
        assert ((644, 49) in fake.clicks()) is expected, hex(color)


def test_unfocused_game_gets_no_input_and_pause_is_logged_once(game, fake, jumper, event_names) -> None:
    fake.paint(650, 36, 0xCA9700)
    fake.active = False
    runner = Runner(game, Settings(), jumper)
    runner.tick()
    runner.tick()

    assert fake.clicks() == []
    assert event_names().count("Paused: game not focused") == 1


def test_megahorde_with_soul_bonus_crafts_and_rages(game, fake, jumper, event_names) -> None:
    show(fake, "horde")
    fake.paint(627, 150, 0xA86D0A)  # soul bonus
    Runner(game, replace(Settings(), craft_rage_pill=True), jumper).tick()

    assert (160, 100) in fake.clicks()  # crafting menu opened
    assert "r" in fake.taps()
    assert jumper.pauses >= 1
    names = event_names()
    assert "MegaHorde Rage with SoulBonus" in names and "MegaHorde Rage" in names


def test_no_rage_without_soul_bonus_when_disabled(game, fake, jumper) -> None:
    show(fake, "horde")
    Runner(game, replace(Settings(), disable_rage_without_soul_bonus=True), jumper).tick()

    assert "r" not in fake.taps()


@pytest.mark.parametrize("name", ["horde", "horde-low"])
def test_megahorde_is_seen_on_a_recorded_horde(game, fake, name) -> None:
    show(fake, name)  # "horde-low": the text 13 px lower, it bobs
    assert megahorde_shown(game)


@pytest.mark.parametrize("name", ["ascension-panel", "minions-panel-closing", "coin-banner"])
def test_panels_and_other_banners_are_not_a_megahorde(game, fake, name) -> None:
    """All three have the original's 140C1C at (385, 280): 232 of 395 rages on Linux (10-29/30) came from a panel."""
    show(fake, name)
    assert game.pixel_is(385, 280, 0x140C1C)
    assert not megahorde_shown(game)


def test_rage_once_per_megahorde(game, fake, jumper, event_names) -> None:
    show(fake, "horde")
    runner = Runner(game, Settings(), jumper)
    for _ in range(20):  # the text shows about 1 s: ~20 loops
        runner.tick()
    assert fake.taps().count("r") == 1 and event_names().count("MegaHorde Rage") == 1

    fake.t += RAGE_HOLDOFF_MS
    runner.tick()
    assert fake.taps().count("r") == 2


def test_a_horde_right_after_a_panel_still_rages(game, fake, jumper) -> None:
    runner = Runner(game, Settings(), jumper)
    show(fake, "ascension-panel")
    runner.tick()
    show(fake, "horde")
    runner.tick()
    assert fake.taps().count("r") == 1


def test_dimensional_staff_is_crafted_once_per_run(game, fake, jumper, event_names) -> None:
    show(fake, "horde")
    runner = Runner(game, replace(Settings(), craft_dimensional_staff=True), jumper)
    runner.tick()
    runner.tick()

    assert event_names().count("Trying to CraftingTemp Item") == 1


def test_auto_buy_runs_on_the_slow_tick_after_its_interval(game, fake, jumper, event_names) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=0.1), jumper)
    fake.t += 7_000
    runner.tick()

    assert "AutoUpgrade Active" in event_names()


def test_auto_ascend_runs_on_the_slow_tick_after_its_interval(game, fake, jumper, event_names) -> None:
    runner = Runner(game, replace(Settings(), auto_ascend=True, auto_ascend_minutes=0.1), jumper)
    fake.t += 7_000
    runner.tick()

    assert "Ascend skipped" in event_names()  # the fake screen has no ascend button


def test_ascend_bonus_is_sampled_on_the_slow_tick_after_its_interval(game, fake, jumper, event_names) -> None:
    runner = Runner(game, replace(Settings(), ascend_bonus_sample_minutes=0.1), jumper)
    runner.tick()
    assert "Ascend bonus not shown" not in event_names()  # not due yet

    fake.t += 7_000
    runner.tick()

    assert "Ascend bonus not shown" in event_names()  # the fake screen has no ascension panel



def test_the_ascend_bonus_is_sampled_right_after_a_start(game, fake, jumper, monkeypatch) -> None:
    # 2026-11-19: restarted three times in 75 minutes, each start put the sample off 3 minutes; at 15:52 the panel
    # showed +50.3 % (the threshold is 5 %) while the bot went shopping.
    runner = Runner(game, replace(Settings(), ascend_bonus_sample_minutes=3), jumper)
    sampled = []
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", lambda keep_open_at=None: sampled.append(fake.t))
    fake.t += 6_000
    runner.tick()

    assert sampled


def test_a_sample_cut_short_is_taken_again_on_the_next_slow_check(game, fake, jumper, monkeypatch) -> None:
    # 15:51:50: the sample lost the focus; the next one would have waited 3 minutes.
    runner = Runner(game, replace(Settings(), ascend_bonus_sample_minutes=3), jumper)
    sampled = []

    def sample(keep_open_at=None):
        sampled.append(fake.t)
        if len(sampled) == 1:
            raise GameUnavailable("the game window is not focused")

    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", sample)
    fake.t += 6_000
    with pytest.raises(GameUnavailable):
        runner.tick()
    fake.t += 6_000
    runner.tick()

    assert len(sampled) == 2

@pytest.mark.parametrize(("bonus", "ascends"), [(12.0, True), (10.0, True), (8.0, False), (None, False)])
def test_auto_ascend_when_the_sampled_bonus_reaches_its_percent(game, fake, jumper, monkeypatch,
                                                                bonus: float | None, ascends: bool) -> None:
    settings = replace(Settings(), auto_ascend=True, auto_ascend_minutes=60, auto_ascend_percent=10,
                       ascend_bonus_sample_minutes=0.1)
    runner = Runner(game, settings, jumper)
    ascended = []
    asked = []
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", lambda keep_open_at=None: asked.append(keep_open_at)
                        or bonus)
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: ascended.append(fake.t) is None)
    fake.t += 7_000
    runner.tick()  # the 60-minute timer isn't due

    assert bool(ascended) is ascends
    assert asked == [10]  # the panel stays open when the bonus reaches 10 %, for the ascension


def show_souls_multiplier(fake: FakeBackend) -> None:
    """"13x Souls 00:27" as orange glyph blocks at the top centre (see tests/test_souls_multiplier.py)."""
    x = 610
    for w in (4, 6, 6, 0, 6, 7, 7, 2, 6, 0, 6, 6, 2, 6, 6):  # 0: the gap between words
        if w:
            fake.paint(x, 150, 0xFFA700, w, 11)
        x += w + (6 if not w else 2)


def postponed(events) -> dict:
    return next((e for e in events() if e["event"] == "Ascend postponed"), {})


def test_auto_ascend_by_timer_waits_while_a_souls_multiplier_is_active(game, fake, jumper, monkeypatch,
                                                                      events) -> None:
    runner = Runner(game, replace(Settings(), auto_ascend=True, auto_ascend_minutes=0.1), jumper)
    ascended = []
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: ascended.append(fake.t) is None)
    show_souls_multiplier(fake)
    fake.t += 7_000
    runner.tick()

    assert not ascended
    assert {"event": "Ascend postponed", "reason": "Souls multiplier"}.items() <= postponed(events).items()

    fake.frame[:] = 0  # the multiplier ran out
    fake.t += 6_000
    runner.tick()  # the next slow check

    assert ascended


def test_auto_ascend_by_bonus_waits_while_a_souls_multiplier_is_active(game, fake, jumper, monkeypatch,
                                                                      events) -> None:
    settings = replace(Settings(), auto_ascend=True, auto_ascend_minutes=60, auto_ascend_percent=10,
                       ascend_bonus_sample_minutes=0.1)
    runner = Runner(game, settings, jumper)
    ascended = []
    asked = []
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", lambda keep_open_at=None: asked.append(keep_open_at)
                        or 12.0)
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: ascended.append(fake.t) is None)
    show_souls_multiplier(fake)
    fake.t += 7_000
    runner.tick()

    assert not ascended
    assert asked == [None]  # the sample closes the panel again: no ascension follows it
    assert postponed(events).get("reason") == "Souls multiplier"

    fake.frame[:] = 0
    fake.t += 7_000
    runner.tick()  # the next sample

    assert asked == [None, 10]
    assert ascended


def test_focus_loss_mid_routine_aborts_without_more_input(game, fake, jumper, event_names) -> None:
    def lose_focus(action: tuple) -> None:
        if action[0] == "click":
            fake.active = False

    fake.on_action = lose_focus
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000  # the first slow check reads the game settings: its first click opens the shop
    with pytest.raises(GameUnavailable):
        runner.tick()

    assert fake.clicks() == [(1163, 655)]
    assert "routine_abort" in event_names()


def test_run_warns_on_wrong_window_size_and_releases_keys_on_ctrl_c(jumper, event_names) -> None:
    fake = FakeBackend(width=1600, height=900)
    fake.stop_at = 1_000  # Ctrl+C after one virtual second
    Runner(Game(fake, offset=OFFSET), Settings(), jumper).run()

    names = event_names()
    assert "Window size mismatch" in names and "Bot stopped" in names
    assert ("key", "Up", False) in fake.actions and ("button", 1, False) in fake.actions
    assert jumper.running and jumper.stopped


def test_circle_portals_rotate_destinations(game, fake, jumper, monkeypatch) -> None:
    taken = []
    monkeypatch.setattr(runner_module, "portal_ready", lambda g: True)
    monkeypatch.setattr(runner_module, "take_portal", lambda g, count: taken.append(count))
    runner = Runner(game, replace(Settings(), circle_portals=True, circle_portals_count=9), jumper)
    fake.t += 6_000
    runner.tick()
    fake.t += 6_000
    runner.tick()

    assert taken == [9, 1]


def test_chest_hunt_is_dispatched(game, fake, jumper, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(runner_module, "chest_hunt", lambda g, *flags: calls.append(flags))
    fake.paint(187, 296, 0xFFBB31)
    fake.paint(187, 303, 0xF68F37)
    fake.paint(180, 296, 0x151515)
    Runner(game, Settings(), jumper).tick()

    assert calls == [(True, False, False)]


def test_a_coin_on_the_chest_hunt_pixels_is_not_a_chest_hunt(game, fake, jumper, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(runner_module, "chest_hunt", lambda g, *flags: calls.append(flags))
    # 2026-10-28 14:19: every coin has FFBB31 with F68F37 7 px below it, and one crossed (187, 296).
    fake.paint(187, 296, 0xFFBB31)
    fake.paint(187, 303, 0xF68F37)
    fake.paint(180, 296, 0x81E1FF)  # sky
    Runner(game, Settings(), jumper).tick()

    assert calls == []


def test_bonus_stage_is_dispatched_on_the_slow_tick(game, fake, jumper, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(runner_module, "bonus_stage", lambda g, skip: calls.append(skip))
    fake.paint(660, 254, 0xFFE737)
    fake.paint(638, 236, 0xFFBB31)
    runner = Runner(game, replace(Settings(), skip_bonus_stage=True), jumper)
    fake.t += 6_000
    runner.tick()

    assert calls == [True]


def test_boss_fight_picks_knight_or_victor(game, fake, jumper, monkeypatch) -> None:
    fought = []
    monkeypatch.setattr(runner_module, "boss_fight_victor", lambda g: fought.append("victor"))
    monkeypatch.setattr(runner_module, "boss_fight_knight", lambda g: fought.append("knight"))
    for x, color in ((639, 0xFF878A), (634, 0xF263BD), (644, 0xFFF38F)):
        fake.paint(x, 224, color)
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000
    runner.tick()
    fake.paint(30, 690, 0x0B0303)  # Knight's arena
    fake.t += 6_000
    runner.tick()

    assert fought == ["victor", "knight"]


def test_ascending_heights_is_dispatched(game, fake, jumper, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(runner_module, "ascending_heights", lambda g: calls.append(True))
    fake.paint(671, 213, 0xC2F4F9)
    fake.paint(637, 300, 0xFFCC66)
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000
    runner.tick()

    assert calls == [True]


def test_post_ascend_ramp_buys_soon_then_backs_off(game, fake, jumper, monkeypatch) -> None:
    settings = replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=10,
                       auto_ascend=True, auto_ascend_minutes=1, post_ascend_first_buy_seconds=15)
    runner = Runner(game, settings, jumper)
    buys = []
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: True)
    monkeypatch.setattr(runner.shop, "auto_upgrade", lambda: buys.append(fake.t))

    fake.t += 61_000
    runner.tick()  # ascends; the 10-minute buy timer isn't due
    assert buys == [] and runner.buy_minutes == 0.25

    fake.t += 16_000
    runner.tick()  # 15 s after ascending: first fast buy
    assert len(buys) == 1 and runner.buy_minutes == 0.5


def test_post_ascend_ramp_can_be_disabled(game, fake, jumper, monkeypatch) -> None:
    settings = replace(Settings(), auto_buy_upgrades=True, auto_ascend=True, auto_ascend_minutes=1,
                       post_ascend_first_buy_seconds=0)
    runner = Runner(game, settings, jumper)
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: True)
    fake.t += 61_000
    runner.tick()

    assert runner.buy_minutes == settings.auto_buy_minutes


def test_wrong_window_size_pauses_input_and_warns(jumper, event_names, logs) -> None:
    fake = FakeBackend(width=1600, height=900)
    fake.paint(650, 36, 0xCA9700)
    Runner(Game(fake, offset=OFFSET), Settings(), jumper).tick()
    for handler in log.handlers:
        handler.flush()

    assert fake.clicks() == []
    assert "Paused: window is 1600x900, expected 1280x720" in event_names()
    assert "WARNING" in (logs / "idle_runner.log").read_text(encoding="utf-8")


def test_window_resized_mid_run_pauses_the_bot(game, fake, jumper, event_names) -> None:
    runner = Runner(game, Settings(), jumper)
    fake.frame = np.zeros((900, 1600, 3), dtype=np.uint8)  # e.g. the user maximized the window
    fake.paint(650, 36, 0xCA9700)
    runner.tick()

    assert fake.clicks() == []
    assert "Paused: window is 1600x900, expected 1280x720" in event_names()


def test_run_survives_an_unexpected_error_in_a_tick(game, fake, jumper, event_names, monkeypatch) -> None:
    runner = Runner(game, Settings(), jumper)
    real_tick = runner.tick
    calls = []

    def flaky_tick() -> None:
        calls.append(1)
        if len(calls) == 1:
            raise IndexError("bad grab")
        if len(calls) == 3:
            raise KeyboardInterrupt
        real_tick()

    monkeypatch.setattr(runner, "tick", flaky_tick)
    runner.run()

    assert len(calls) == 3
    assert "tick_crash" in event_names() and "Bot stopped" in event_names()


def test_run_gives_up_after_repeated_errors_and_still_releases_keys(game, fake, jumper, event_names,
                                                                    monkeypatch) -> None:
    runner = Runner(game, Settings(), jumper)

    def broken_tick() -> None:
        raise IndexError("always")

    monkeypatch.setattr(runner, "tick", broken_tick)
    with pytest.raises(IndexError):
        runner.run()

    assert event_names().count("tick_crash") == MAX_CONSECUTIVE_CRASHES
    assert ("key", "Up", False) in fake.actions


def test_run_releases_keys_even_if_stopping_the_jumper_is_interrupted(game, fake, jumper) -> None:
    def interrupted_stop() -> None:
        raise KeyboardInterrupt  # a second Ctrl+C during shutdown

    jumper.stop = interrupted_stop
    fake.stop_at = 100
    with pytest.raises(KeyboardInterrupt):
        Runner(game, Settings(), jumper).run()

    assert ("key", "Up", False) in fake.actions


def test_stop_signals_raise_keyboard_interrupt() -> None:
    signals = [s for s in (signal.SIGTERM, getattr(signal, "SIGHUP", None), getattr(signal, "SIGBREAK", None)) if s]
    previous = {s: signal.getsignal(s) for s in signals}
    try:
        install_stop_signals()
        with pytest.raises(KeyboardInterrupt):
            signal.raise_signal(signal.SIGTERM)  # os.kill(own pid, SIGTERM) on Windows ends pytest at once
            time.sleep(1)  # the handler runs between bytecodes
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def test_game_unavailable_is_logged_once_and_resumed_when_it_clears(game, fake, jumper, event_names) -> None:
    real_grab = fake.grab

    def grab_fails_for_3_seconds(x: int, y: int, w: int, h: int) -> np.ndarray:
        if fake.t < 3_000:
            raise GameUnavailable("cannot capture the game window (BadMatch)")
        return real_grab(x, y, w, h)

    fake.grab = grab_fails_for_3_seconds
    fake.stop_at = 5_000
    Runner(game, Settings(), jumper).run()

    names = event_names()
    assert names.count("Game unavailable") == 1
    assert names.count("Resumed") == 1 and names.index("Resumed") > names.index("Game unavailable")


def test_pause_after_game_unavailable_is_not_reported_as_resumed(game, fake, jumper, event_names) -> None:
    # The first slow check (5 s in) reads the game settings: its first click opens the shop.
    def lose_focus(action: tuple) -> None:
        if action[0] == "click":
            fake.active = False

    fake.on_action = lose_focus
    fake.stop_at = 8_000
    Runner(game, Settings(), jumper).run()

    names = event_names()
    assert names.count("Game unavailable") == 1 and "Paused: game not focused" in names
    assert "Resumed" not in names  # the game is still unfocused


def test_bot_started_logs_the_effective_settings(game, fake, jumper, events) -> None:
    fake.stop_at = 100
    Runner(game, replace(Settings(), jump_interval_ms=90), jumper).run()

    started = next(r for r in events() if r["event"] == "Bot started")
    assert started["jump_interval_ms"] == 90 and started["window_name"] == "Idle Slayer"


def test_restarted_game_window_is_found_again(game, fake, jumper, event_names) -> None:
    real_size = fake.size
    lookups = []

    def window_gone() -> tuple[int, int]:
        raise WindowGone("the game window is gone (BadDrawable)")

    def find_window() -> None:
        lookups.append(fake.t)
        if len(lookups) < 3:
            raise GameUnavailable("no X11 window named 'Idle Slayer'; is the game running?")
        fake.size = real_size  # the relaunched game's window

    fake.size = window_gone
    fake.find_window = find_window
    fake.paint(650, 36, 0xCA9700)  # silver box: proves ticks run again afterwards
    fake.stop_at = 20_000
    Runner(game, Settings(), jumper).run()

    names = event_names()
    assert names.count("Game window lost") == 1 and names.count("Game window found") == 1
    assert "Game unavailable" not in names
    assert len(lookups) == 3 and lookups[1] - lookups[0] >= WINDOW_RETRY_MS
    assert (644, 49) in fake.clicks()


def test_claim_trigger_matches_the_pulsing_shop_button_near_its_peak(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, Settings(), jumper)
    claims = []
    monkeypatch.setattr(runner.shop, "claim_quests", lambda: claims.append(fake.t) or True)
    # Measured 2026-10-22 at 144 FPS: the button glows smoothly from 989898 to CFCF46 and back,
    # so the exact CBCB4C of the original lasts one frame (~7 ms) and the 40 ms loop rarely sees it.
    for color, expected in ((0x989898, 0), (0xBCBC63, 0), (0xC3C35A, 1), (0xCFCF46, 2)):
        fake.paint(1130, 610, color)
        runner.tick()
        assert len(claims) == expected, hex(color)


def test_a_glow_with_nothing_to_claim_holds_the_claims_off(game, fake, jumper, monkeypatch) -> None:
    # 2026-11-12 22:06-23:01: the shop button glowed for the "⋮" tab, not for quests, and the bot opened
    # and closed the shop every 2 s for 55 minutes (1.3 s each: 65% of the run).
    runner = Runner(game, Settings(), jumper)
    claims = []
    monkeypatch.setattr(runner.shop, "claim_quests", lambda: claims.append(fake.t) and False)
    fake.paint(1130, 610, 0xCFCF46)
    runner.tick()
    fake.t += QUESTS_HOLDOFF_MS - 100
    runner.tick()
    assert len(claims) == 1

    fake.t += 100
    runner.tick()
    assert len(claims) == 2


def run_ticks_reading(runner: Runner, fake: FakeBackend, monkeypatch, readings: list) -> None:
    values = iter(readings)
    monkeypatch.setattr(runner_module, "read_coins", lambda g: next(values))
    for _ in readings:
        runner.tick()
        fake.t += 1_000


def test_buys_as_soon_as_coins_reach_six_after_an_ascension(game, fake, jumper, event_names, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True), jumper)
    buys = []
    monkeypatch.setattr(runner.shop, "auto_upgrade", lambda: buys.append(fake.t))
    run_ticks_reading(runner, fake, monkeypatch, [None, 0.0, 3.0, None, 7.5, 11.3])

    assert len(buys) == 1 and "Coins reached 6" in event_names()
    assert runner.buy_minutes == 0.25  # then the post-ascension ramp, from this buy


def test_the_first_buy_after_an_ascension_by_hand_includes_equipment(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True), jumper)
    runner.shop.equipment_due = False
    due = []
    monkeypatch.setattr(runner.shop, "auto_upgrade", lambda: due.append(runner.shop.equipment_due) or True)
    run_ticks_reading(runner, fake, monkeypatch, [0.0, 7.5])

    assert due == [True]


def test_the_shop_gets_the_equipment_setting(game, jumper) -> None:
    assert Runner(game, replace(Settings(), equipment_every_visits=3), jumper).shop.equipment_every_visits == 3


def test_the_bot_ascending_makes_equipment_due(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_ascend=True, auto_ascend_minutes=1), jumper)
    runner.shop.equipment_due = False
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: True)
    fake.t += 61_000
    runner.tick()

    assert runner.shop.equipment_due


def test_tree_is_bought_at_start_and_after_each_ascension(game, fake, jumper, monkeypatch) -> None:
    settings = replace(Settings(), auto_buy_tree=True, auto_ascend=True, auto_ascend_minutes=1)
    runner = Runner(game, settings, jumper)
    runs = []
    monkeypatch.setattr(runner.tree, "buy", lambda: runs.append(fake.t))
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: True)
    fake.t += 6_000
    runner.tick()  # first slow tick: the user may have ascended by hand before the bot started
    fake.t += 6_000
    runner.tick()
    assert len(runs) == 1

    fake.t += 61_000
    runner.tick()  # ascends, then buys
    assert len(runs) == 2


def test_tree_is_bought_after_an_ascension_by_hand(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True, auto_buy_tree=True), jumper)
    runner.tree_due = False
    monkeypatch.setattr(runner.shop, "auto_upgrade", lambda: True)
    run_ticks_reading(runner, fake, monkeypatch, [0.0, 7.5])  # the counter starts again from 0

    assert runner.tree_due


def test_tree_is_not_bought_unless_enabled(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, Settings(), jumper)
    runs = []
    monkeypatch.setattr(runner.tree, "buy", lambda: runs.append(fake.t))
    fake.t += 6_000
    runner.tick()

    assert runs == []


def test_no_six_coin_buy_without_a_low_reading_first(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True), jumper)
    buys = []
    monkeypatch.setattr(runner.shop, "auto_upgrade", lambda: buys.append(fake.t))
    run_ticks_reading(runner, fake, monkeypatch, [7.5, 11.3, 15.0])

    assert buys == []


def test_six_coin_buy_falls_back_after_two_minutes_of_unreadable_counter(game, fake, jumper, event_names,
                                                                        monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=60), jumper)
    buys = []
    monkeypatch.setattr(runner.shop, "auto_upgrade", lambda: buys.append(fake.t))
    run_ticks_reading(runner, fake, monkeypatch, [0.0] + [None] * 130)

    assert event_names().count("Coins reading timed out") == 1
    assert buys and SIX_COIN_TIMEOUT_MS <= buys[0] < SIX_COIN_TIMEOUT_MS + 5_000  # later buys: the ramp


def test_shop_not_open_retries_in_15_s(game, fake, jumper, event_names) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=10), jumper)

    runner.buy()  # nothing is painted: the shop never opens

    assert "AutoUpgrade shop not open" in event_names()
    assert runner.retry_buy_at is not None and runner.retry_buy_at <= fake.t + BOX_RETRY_MS


def test_shop_not_open_is_retried_only_once(game, fake, jumper, event_names) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=10), jumper)
    runner.buy()  # nothing is painted: the shop never opens
    fake.t = runner.retry_buy_at

    runner.buy()  # the retry, as tick() runs it: the shop still doesn't open

    assert event_names().count("AutoUpgrade shop not open") == 2
    assert runner.retry_buy_at is None  # back to the normal timer (a stuck panel once lasted 55 minutes)


def test_a_box_during_the_retry_is_retried_again(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=10), jumper)

    def stopped_by_a_box() -> bool:
        runner.shop.opened = True
        return False

    monkeypatch.setattr(runner.shop, "auto_upgrade", stopped_by_a_box)
    runner.buy()
    first_retry = runner.retry_buy_at
    fake.t = first_retry

    runner.buy()

    assert runner.retry_buy_at is not None and runner.retry_buy_at > first_retry


def test_buying_resumes_soon_after_a_box_interrupts_it(game, fake, jumper, event_names, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=10), jumper)
    results = iter([False, True])
    buys = []

    def auto_upgrade() -> bool:
        buys.append(fake.t)
        return next(results)

    monkeypatch.setattr(runner.shop, "auto_upgrade", auto_upgrade)
    fake.t += 601_000
    runner.tick()  # the timed buy, interrupted by a box
    for _ in range(4):
        fake.t += 6_000
        runner.tick()

    assert len(buys) == 2 and buys[1] - buys[0] <= BOX_RETRY_MS + 10_000


def test_the_main_loop_never_clicks_second_wind(game, fake, jumper) -> None:
    # The same green is the Ascend dialog's "Yes" (client 493-624 x 525-578).
    runner = Runner(game, Settings(), jumper)
    fake.paint(615, 590, 0x00A400)
    fake.paint(716, 590, 0xAF0000)
    runner.tick()

    assert (560, 600) not in fake.clicks()


def test_minions_are_visited_at_start_after_each_tree_run_and_hourly_while_no_return_is_known(
        game, fake, jumper, monkeypatch) -> None:
    visits: list[float] = []
    monkeypatch.setattr(runner_module, "send_minions", lambda g: visits.append(fake.t) or Visit([], False))
    runner = Runner(game, replace(Settings(), auto_buy_tree=False), jumper)
    fake.t += 6_000
    runner.tick()  # the first slow check: the node may have been bought by hand
    fake.t += 6_000
    runner.tick()
    assert len(visits) == 1

    runner.tree_due = True
    runner.s = replace(runner.s, auto_buy_tree=True)
    monkeypatch.setattr(runner.tree, "buy", lambda: None)
    fake.t += 6_000
    runner.tick()  # the tree may have just bought a minion
    assert len(visits) == 2

    fake.t += 60 * 60_000
    runner.tick()  # nothing sent, so no return is known: an hourly look
    assert len(visits) == 3


def test_minions_are_visited_again_when_their_mission_ends(game, fake, jumper, monkeypatch) -> None:
    sends = iter([Visit([10], False), Visit([], False), Visit([], False)])
    visits: list[float] = []
    monkeypatch.setattr(runner_module, "send_minions", lambda g: visits.append(fake.t) or next(sends))
    runner = Runner(game, replace(Settings(), work_benefits=True), jumper)  # 3 h x 0.85 = 153 min
    fake.t += 6_000
    runner.tick()  # sends the White Knight
    fake.t += 153 * 60_000
    runner.tick()  # not back yet, and no hourly look while a return is known
    assert len(visits) == 1

    fake.t += 2 * 60_000
    runner.tick()  # back (a minute's margin)
    assert len(visits) == 2


def test_the_daily_bonus_brings_the_missions_back_3_hours_sooner(game, fake, jumper, monkeypatch) -> None:
    # It's taken after the sends: the Dark Wizard sent in the same visit is back 3 hours sooner too, and the
    # next tick looks again (missions it ended wait to be claimed).
    sends = iter([Visit([150], True), Visit([], False), Visit([], False)])
    visits: list[float] = []
    monkeypatch.setattr(runner_module, "send_minions", lambda g: visits.append(fake.t) or next(sends))
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000
    runner.tick()  # sends the Dark Wizard (6 h 30), then takes the bonus
    fake.t += 6_000
    runner.tick()  # at once: the claims the bonus made
    assert len(visits) == 2
    assert runner.minions_back == [pytest.approx(visits[0] + (390 - 180 + 1) * 60_000)]


def test_sent_missions_are_reported_kept_and_their_portraits_saved(game, fake, jumper, monkeypatch, events,
                                                                   tmp_path) -> None:
    import time

    import numpy as np

    from idle_runner.png import read_png
    from idle_runner.state import load_state
    knight = np.full((99, 100, 3), 0x45, dtype=np.uint8)
    monkeypatch.setattr(runner_module, "send_minions", lambda g: Visit([10], False, portraits={10: knight}))
    state = tmp_path / "state.json"
    runner = Runner(game, Settings(), jumper, state)
    fake.t += 6_000

    runner.tick()

    reported = [r for r in events() if r["event"] == "Minion missions"][-1]["missions"]
    assert [(m["minion"], m["cost"]) for m in reported] == [("White Knight", 10)]
    assert reported[0]["ends_ts"] == pytest.approx(time.time() + 180 * 60, abs=5)
    assert load_state(state)["minion_missions"] == {"10": reported[0]["ends_ts"]}
    assert (read_png(tmp_path / "minions" / "10.png") == knight).all()


def test_a_restart_remembers_when_the_missions_end(game, fake, jumper, tmp_path) -> None:
    import time

    from idle_runner.state import update_state
    state = tmp_path / "state.json"
    update_state(state, minion_missions={"150": time.time() + 3600, "10": time.time() - 60})

    runner = Runner(game, Settings(), jumper, state)

    assert runner.missions == {150: pytest.approx(time.time() + 3600, abs=5), 10: pytest.approx(time.time() - 60,
                                                                                                abs=5)}
    assert sorted(runner.minions_back) == [pytest.approx(fake.t + 60_000, abs=100),  # over: looked at soon
                                           pytest.approx(fake.t + 61 * 60_000, abs=5_000)]


def test_the_daily_bonus_moves_the_reported_ends_too(game, fake, jumper, monkeypatch, events) -> None:
    import time
    monkeypatch.setattr(runner_module, "send_minions", lambda g: Visit([150], True))
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000

    runner.tick()

    reported = [r for r in events() if r["event"] == "Minion missions"][-1]["missions"]
    assert reported[0]["ends_ts"] == pytest.approx(time.time() + (390 - 180) * 60, abs=5)


def test_the_ascension_button_glow_starts_no_minion_routine(game, fake, jumper, monkeypatch) -> None:
    # The original's "minions are back" (99, 113) is the Ascension button's glow on this version: it glows
    # while ascending is "Recommended" and fired with no minions at all (2026-10-28 00:15:03).
    sent: list[float] = []
    monkeypatch.setattr(runner_module, "send_minions", lambda g: sent.append(fake.t) or Visit([], False))
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000
    runner.tick()
    fake.paint(99, 113, 0xFFFF7A)
    for _ in range(3):
        fake.t += 1_000
        runner.tick()

    assert len(sent) == 1


BOXES = Path(__file__).parent / "fixtures" / "boxes"


def test_panels_wait_while_a_random_box_is_on_screen(game, fake, jumper, monkeypatch, events) -> None:
    # Live 2026-11-12 00:36: right after two Silver Boxes the settings check and two minion visits kept panels over
    # the run for 29 s. The jumper waits during a routine, and a Random Box went by unclaimed.
    opened: list[str] = []
    monkeypatch.setattr(runner_module, "send_minions", lambda g: opened.append("minions") or Visit([], False))
    monkeypatch.setattr(runner_module, "check_game_settings", lambda g, shop: opened.append("settings") is None)
    settings = replace(Settings(), auto_ascend=True, auto_ascend_minutes=0.1, auto_ascend_percent=0,
                       ascend_bonus_sample_minutes=0.1, auto_buy_tree=True)
    runner = Runner(game, settings, jumper)
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", lambda keep_open_at=None: opened.append("sample"))
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: opened.append("ascend") is None)
    monkeypatch.setattr(runner.tree, "buy", lambda: opened.append("tree"))
    fake.frame[100:480, 0:790] = read_png(BOXES / "silver-box.png")
    fake.t += 7_000
    runner.tick()

    assert opened == []
    postponed = [r for r in events() if r["event"] == "Panel postponed"]
    assert postponed and all(r["reason"] == "Random Box" for r in postponed)

    fake.frame[100:480, 0:790] = 0  # the jumper got it
    fake.t += 6_000
    runner.tick()

    assert sorted(opened) == ["ascend", "minions", "sample", "settings", "tree"]


def test_missions_read_from_the_screen_are_reported(game, fake, jumper, monkeypatch, events) -> None:
    import time
    # The Dark Wizard was away when the bot started: the visit read 1 hour left on it.
    monkeypatch.setattr(runner_module, "send_minions", lambda g: Visit([], False, away={150: 3_600}))
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000

    runner.tick()

    reported = [r for r in events() if r["event"] == "Minion missions"][-1]["missions"]
    assert [(m["minion"], m["cost"]) for m in reported] == [("Dark Wizard", 150)]
    assert reported[0]["ends_ts"] == pytest.approx(time.time() + 3_600, abs=5)
    assert runner.minions_back == [pytest.approx(fake.t + 61 * 60_000)]  # it looks again once he's back


def test_a_mission_the_bot_worked_out_stays_when_the_screen_agrees(game, fake, jumper, monkeypatch) -> None:
    # The screen shows whole minutes: the White Knight sent a minute ago shows "2h 59m" (no speed-up Divinities).
    visits = iter([Visit([10], False), Visit([], False, away={10: 179 * 60 + 5})])
    monkeypatch.setattr(runner_module, "send_minions", lambda g: next(visits))
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000
    runner.tick()
    ends = runner.missions[10]
    runner.minions_due = True
    fake.t += 6_000

    runner.tick()

    assert runner.missions[10] == ends
    assert len(runner.minions_back) == 1


def test_a_mission_that_ended_is_kept_until_a_whole_visit(game, fake, jumper, monkeypatch, events) -> None:
    # Live 2026-12-05 14:29: the Skeleton was back, a Chest Hunt kept the panel shut, and his mission was taken as
    # claimed; the next visit was two hours off. Now the mission stays and the bot looks again a minute later.
    import time
    visits = iter([Visit([], False, failed=True), Visit([], False)])
    times: list[float] = []
    monkeypatch.setattr(runner_module, "send_minions", lambda g: times.append(fake.t) or next(visits))
    runner = Runner(game, Settings(), jumper)
    runner.missions = {1_000: time.time() - 120}
    fake.t += 6_000
    runner.tick()

    assert runner.missions.keys() == {1_000}
    assert runner.minions_back == [pytest.approx(times[0] + runner_module.MINIONS_RETRY_MS)]

    fake.t += runner_module.MINIONS_RETRY_MS
    runner.tick()

    assert len(times) == 2
    assert runner.missions == {}  # the whole list was seen: it was claimed


def test_a_minions_visit_cut_short_by_a_box_is_made_again(game, fake, jumper, monkeypatch) -> None:
    sends = iter([Visit([10], bonus=False, box=True), Visit([], bonus=False)])
    visits: list[float] = []
    monkeypatch.setattr(runner_module, "send_minions", lambda g: visits.append(fake.t) or next(sends))
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000
    runner.tick()  # sends the White Knight, then a box comes
    fake.t += 6_000
    runner.tick()  # the box is gone: the rest of the list

    assert len(visits) == 2
    assert runner.minions_back == [pytest.approx(visits[0] + 181 * 60_000)]  # the White Knight still counts


def test_the_game_settings_are_checked_once_at_start(game, fake, jumper, monkeypatch) -> None:
    checks: list[float] = []
    monkeypatch.setattr(runner_module, "check_game_settings", lambda g, shop: checks.append(fake.t))
    monkeypatch.setattr(runner_module, "send_minions", lambda g: Visit([], False))
    runner = Runner(game, Settings(), jumper)
    for _ in range(3):
        fake.t += 6_000
        runner.tick()

    assert len(checks) == 1


def settings_checks(fake, monkeypatch, result: bool) -> list[float]:
    checks: list[float] = []
    monkeypatch.setattr(runner_module, "check_game_settings", lambda g, shop: checks.append(fake.t) is None and result)
    monkeypatch.setattr(runner_module, "send_minions", lambda g: Visit([], False))
    return checks


def test_game_settings_found_right_are_not_checked_again_the_same_day(game, fake, jumper, monkeypatch, tmp_path,
                                                                      event_names) -> None:
    state = tmp_path / "state.json"
    checks = settings_checks(fake, monkeypatch, result=True)
    runner = Runner(game, Settings(), jumper, state)
    fake.t += 6_000
    runner.tick()
    assert len(checks) == 1 and load_state(state)["settings_ok_date"] == date.today().isoformat()

    runner = Runner(game, Settings(), jumper, state)  # the bot started again
    fake.t += 6_000
    runner.tick()

    assert len(checks) == 1
    assert "Game settings check skipped" in event_names()


def test_game_settings_are_checked_again_until_they_are_right(game, fake, jumper, monkeypatch, tmp_path) -> None:
    state = tmp_path / "state.json"
    update_state(state, settings_ok_date=date.today().isoformat())
    checks = settings_checks(fake, monkeypatch, result=False)
    runner = Runner(game, Settings(), jumper, state)
    runner.settings_request.set()  # the window's "Check game settings now"
    fake.t += 6_000
    runner.tick()
    assert len(checks) == 1 and load_state(state)["settings_ok_date"] is None  # something was wrong

    runner = Runner(game, Settings(), jumper, state)  # the next Start checks again
    fake.t += 6_000
    runner.tick()
    assert len(checks) == 2


def test_check_game_settings_now_while_the_bot_runs(game, fake, jumper, monkeypatch) -> None:
    checks = settings_checks(fake, monkeypatch, result=True)
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000
    runner.tick()
    runner.last_slow = fake.t  # the start's checks (settings, bonus sample, minions) take seconds of the clock
    runner.settings_request.set()
    fake.t += 1_000
    runner.tick()  # only at the slow check
    assert len(checks) == 1

    fake.t += 5_000
    runner.tick()
    assert len(checks) == 2 and not runner.settings_request.is_set()


def test_buy_now_runs_auto_upgrade_at_the_next_slow_check(game, fake, jumper, monkeypatch) -> None:
    """The window's "Buy now" (Heldof, 2026-10-29): a buy at the next slow check, then the timer counts from it."""
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=False), jumper)  # no timed buys
    buys = []
    monkeypatch.setattr(runner, "buy", lambda: buys.append(fake.t))
    fake.t += 6_000
    runner.tick()
    runner.last_slow = fake.t  # the start's checks (settings, minions) take seconds of the clock
    runner.buy_request.set()
    fake.t += 1_000
    runner.tick()  # only at the slow check
    assert buys == []

    fake.t += 5_000
    runner.tick()
    assert len(buys) == 1 and not runner.buy_request.is_set() and runner.timer_buy == buys[0]


def test_buy_now_works_with_auto_buy_off(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, replace(Settings(), auto_buy_upgrades=False), jumper)
    buys = []
    monkeypatch.setattr(runner, "buy", lambda: buys.append(fake.t))
    runner.buy_request.set()
    fake.t += 6_000
    runner.tick()
    assert len(buys) == 1


def test_buy_now_waits_for_a_minigame(game, fake, jumper, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(runner_module, "bonus_stage", lambda g, skip: calls.append("bonus stage"))
    fake.paint(660, 254, 0xFFE737)
    fake.paint(638, 236, 0xFFBB31)
    runner = Runner(game, Settings(), jumper)
    monkeypatch.setattr(runner, "buy", lambda: calls.append("buy"))
    runner.buy_request.set()
    fake.t += 6_000
    runner.tick()
    assert calls == ["bonus stage", "buy"]


def test_ascend_now_ascends_at_the_next_slow_check(game, fake, jumper, monkeypatch) -> None:
    """The window's "Ascend now": one ascension at the next slow check, even with auto_ascend off."""
    runner = Runner(game, replace(Settings(), auto_ascend=False), jumper)
    ascents = []
    monkeypatch.setattr(runner, "auto_ascend", lambda reached: ascents.append(reached))
    fake.t += 6_000
    runner.tick()
    runner.last_slow = fake.t
    runner.ascend_request.set()
    fake.t += 1_000
    runner.tick()  # only at the slow check
    assert ascents == []

    fake.t += 5_000
    runner.tick()
    assert ascents == [None] and not runner.ascend_request.is_set()

    fake.t += 5_000
    runner.tick()
    assert ascents == [None]  # once


def test_ascend_now_waits_for_a_random_box(game, fake, jumper, monkeypatch, event_names) -> None:
    runner = Runner(game, replace(Settings(), auto_ascend=False), jumper)
    ascents = []
    monkeypatch.setattr(runner, "auto_ascend", lambda reached: ascents.append(reached))
    monkeypatch.setattr(runner_module, "box_on_screen", lambda g: True)
    runner.ascend_request.set()
    fake.t += 6_000
    runner.tick()

    assert ascents == [] and runner.ascend_request.is_set()
    assert "Panel postponed" in event_names()


def test_the_home_pause_stops_input_and_is_logged_until_resumed(game, fake, jumper, event_names) -> None:
    fake.paint(650, 36, 0xCA9700)  # a Silver Box the bot would click
    runner = Runner(game, Settings(), jumper)
    game.pause.toggle()
    runner.tick()
    runner.tick()

    assert fake.clicks() == []
    assert event_names().count("Paused: paused with Home") == 1

    game.pause.toggle()
    runner.tick()

    assert (644, 49) in fake.clicks()
    assert event_names()[-2:] == ["Resumed", "Silver Box Collected"]


def test_pausing_mid_routine_aborts_it_before_its_next_input(game, fake, jumper, event_names) -> None:
    def pause_on_click(action: tuple) -> None:
        if action[0] == "click" and not game.pause.paused:
            game.pause.toggle()

    fake.on_action = pause_on_click
    runner = Runner(game, Settings(), jumper)
    fake.t += 6_000  # the first slow check reads the game settings: its first click opens the shop
    with pytest.raises(GameUnavailable, match="paused"):
        runner.tick()

    assert fake.clicks() == [(1163, 655)]
    assert "routine_abort" in event_names()


@pytest.mark.parametrize("resumed", [False, True])
def test_a_pause_while_reading_the_ascend_bonus_never_ends_in_an_ascension(game, fake, jumper, monkeypatch,
                                                                         event_names, resumed: bool) -> None:
    settings = replace(Settings(), auto_ascend=True, auto_ascend_minutes=60, auto_ascend_percent=10,
                       ascend_bonus_sample_minutes=0.1)
    runner = Runner(game, settings, jumper)
    monkeypatch.setattr(runner_module, "check_game_settings", lambda g, shop: True)
    monkeypatch.setattr(runner_module, "send_minions", lambda g: Visit([], False))
    inputs_before: list[int] = []

    def read_while_paused(keep_open_at: float | None = None) -> float:
        game.pause.toggle()  # Home, while the bonus is being read
        if resumed:
            game.pause.toggle()  # and Home again before the next input
        inputs_before.append(len(fake.actions))
        return 12.0  # over auto_ascend_percent: the bot would ascend now

    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", read_while_paused)
    fake.t += 7_000
    with pytest.raises(GameUnavailable, match="paused"):
        runner.tick()

    assert inputs_before and len(fake.actions) == inputs_before[0]  # nothing sent after the pause
    assert "Ascended" not in event_names()


def test_each_ascend_bonus_reading_logs_the_ascension_estimate(game, fake, jumper, events, monkeypatch) -> None:
    settings = replace(Settings(), auto_ascend=True, auto_ascend_minutes=600, auto_ascend_percent=10,
                       ascend_bonus_sample_minutes=1)
    runner = Runner(game, settings, jumper)
    readings = iter([4.6, 6.4])
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", lambda keep_open_at=None: next(readings))
    fake.t += 7_000
    runner.tick()
    fake.t += 10 * 60_000  # the next reading ~10 minutes later (the start's other checks take some fake time)
    runner.tick()

    first, second = [record for record in events() if record["event"] == "Ascension estimate"]
    assert (first["percent"], first["target"], first["rate"], first["minutes"], first["eta"]) == (
        4.6, 10, None, None, None)
    assert (second["percent"], second["target"]) == (6.4, 10)
    assert second["rate"] == pytest.approx(0.18, abs=0.005)
    assert second["minutes"] == pytest.approx(20, abs=0.5)
    assert re.fullmatch(r"\d\d:\d\d", second["eta"])  # the clock time it is reached at, as the window shows it
    assert "text" not in second  # the window words it (ADR 0001)


def test_the_ascension_estimate_uses_the_current_target(game, fake, jumper, events, monkeypatch) -> None:
    settings = replace(Settings(), auto_ascend=True, auto_ascend_minutes=600, auto_ascend_percent=10,
                       ascend_bonus_sample_minutes=1)
    runner = Runner(game, settings, jumper)
    readings = iter([4.6, 5.0, 5.4])
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", lambda keep_open_at=None: next(readings))
    fake.t += 7_000
    runner.tick()
    runner.s = replace(settings, auto_ascend_percent=30)
    fake.t += 2 * 60_000
    runner.tick()
    runner.s = replace(settings, auto_ascend=False)
    fake.t += 2 * 60_000
    runner.tick()

    targets = [record["target"] for record in events() if record["event"] == "Ascension estimate"]
    assert targets == [10, 30, None]


def test_the_ascension_estimate_starts_over_after_the_bot_ascends(game, fake, jumper, events, monkeypatch) -> None:
    settings = replace(Settings(), auto_ascend=True, auto_ascend_minutes=600, auto_ascend_percent=10,
                       ascend_bonus_sample_minutes=1, post_ascend_first_buy_seconds=0)
    runner = Runner(game, settings, jumper)
    readings = iter([9.0, 10.0, 10.2])  # no drop after the ascension: only the ascension starts it over
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", lambda keep_open_at=None: next(readings))
    monkeypatch.setattr(runner.shop, "auto_ascend", lambda: True)
    for _ in range(3):
        fake.t += 2 * 60_000
        runner.tick()

    last = [record for record in events() if record["event"] == "Ascension estimate"][-1]
    assert (last["percent"], last["rate"]) == (10.2, None)  # too few readings since the ascension


def two_jumps(g: Game) -> list[float]:
    """Hold Up 100 ms then wait 400 ms, then hold it 80 ms; (first held ms, press to press ms, last held ms)."""
    times: list[float] = []
    g.backend.on_action = lambda a: times.append(g.backend.t) if a[0] == "key" else None
    g.hold(100, 400)
    g.hold(80, 0)
    g.backend.on_action = None
    return [times[1] - times[0], times[2] - times[0], times[3] - times[2]]


@pytest.mark.parametrize("minigame", ["bonus_stage", "ascending_heights"])
def test_minigame_jumps_are_held_longer_by_the_setting(game, fake, jumper, monkeypatch, minigame: str) -> None:
    jumps: list[list[float]] = []
    monkeypatch.setattr(runner_module, minigame, lambda g, *_: jumps.append(two_jumps(g)))
    if minigame == "bonus_stage":
        fake.paint(660, 254, 0xFFE737)
        fake.paint(638, 236, 0xFFBB31)
    else:
        fake.paint(671, 213, 0xC2F4F9)
        fake.paint(637, 300, 0xFFCC66)
    runner = Runner(game, replace(Settings(), extra_hold_ms=20), jumper)
    fake.t += 6_000
    runner.tick()
    after = two_jumps(game)  # outside the minigame

    (held, press_to_press, last), = jumps
    assert 120 <= held < 125 and 500 <= press_to_press < 505 and 100 <= last < 105
    held, press_to_press, last = after
    assert 100 <= held < 105 and 500 <= press_to_press < 505 and 80 <= last < 85


# --- #13: keep jumping during auto upgrade and the ascension bonus check ---

def jumper_paused_during(runner, jumper, monkeypatch) -> dict[str, bool]:
    """Which shop step ran while the jumper was paused."""
    seen: dict[str, bool] = {}

    def record(name, result):
        def fn(*args, **kwargs):
            seen[name] = jumper.holding > 0
            return result
        return fn

    monkeypatch.setattr(runner.shop, "auto_upgrade", record("auto_upgrade", True))
    monkeypatch.setattr(runner.shop, "sample_ascend_bonus", record("ascend_bonus_sample", 12.0))
    monkeypatch.setattr(runner.shop, "auto_ascend", record("auto_ascend", True))
    monkeypatch.setattr(runner_module, "souls_multiplier_active", lambda g: False)
    return seen


def menu_settings(**changes) -> Settings:
    return replace(Settings(), auto_buy_upgrades=True, auto_buy_minutes=0.1, auto_ascend=True,
                   auto_ascend_minutes=600, auto_ascend_percent=10, ascend_bonus_sample_minutes=0.1, **changes)


def test_by_default_the_jumper_pauses_for_the_shop_and_the_bonus_check(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, menu_settings(), jumper)
    seen = jumper_paused_during(runner, jumper, monkeypatch)
    fake.t += 7_000
    runner.tick()

    assert seen == {"auto_upgrade": True, "ascend_bonus_sample": True, "auto_ascend": True}


def test_keep_jumping_in_menus_pauses_the_jumper_only_to_ascend(game, fake, jumper, monkeypatch) -> None:
    runner = Runner(game, menu_settings(keep_jumping_in_menus=True), jumper)
    seen = jumper_paused_during(runner, jumper, monkeypatch)
    fake.t += 7_000
    runner.tick()

    assert seen == {"auto_upgrade": False, "ascend_bonus_sample": False, "auto_ascend": True}
