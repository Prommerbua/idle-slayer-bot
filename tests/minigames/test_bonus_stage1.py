from pathlib import Path

import pytest

from idle_runner.minigames.bonus_stage import bonus_stage

from idle_runner.minigames.bonus_stage1 import (BS1_SECTIONS, PIT_ROWS, PRESS_OFFSET_MS, SYNC_TIMEOUT_MS, play_presses,
                                                wait_for_sync)
from tests.fakes import read_png

PIT = 0x101820
FIXTURES = Path(__file__).parents[1] / "fixtures" / "bonus_stage"


def show_pit(fake, rows=PIT_ROWS) -> None:
    for left, top, right, bottom in rows:
        fake.paint(left, top, PIT, right - left + 1, bottom - top + 1)


def scene(fake, *spans: tuple[float, float], rows=PIT_ROWS) -> None:
    """The pit shows at the right edge while fake.t is inside one of the (from, to) spans."""
    grab = fake.grab

    def grab_at(x: int, y: int, w: int, h: int):
        fake.frame.fill(0x60)
        if any(start <= fake.t < end for start, end in spans):
            show_pit(fake, rows)
        return grab(x, y, w, h)

    fake.grab = grab_at


def test_the_sync_is_the_first_look_at_a_pit_that_holds(game, fake) -> None:
    scene(fake, (500, 900))

    assert wait_for_sync(game, "s1") == pytest.approx(500, abs=10)


def test_a_dark_flash_of_66_ms_is_not_a_pit(game, fake) -> None:
    # Dark water edges flash at the right edge for up to ~66 ms; real pits stay longer than 170 ms.
    scene(fake, (300, 366), (1000, 1200))

    assert wait_for_sync(game, "s1") == pytest.approx(1000, abs=10)


def test_the_pit_must_be_dark_in_both_rows(game, fake, event_names) -> None:
    scene(fake, (0, 60_000), rows=PIT_ROWS[:1])

    assert wait_for_sync(game, "s1") is None
    assert fake.t >= SYNC_TIMEOUT_MS
    assert "Sync timeout" in event_names()


def key_downs(fake) -> list[float]:
    return [t for t, action in fake.timed_actions if action[:3] == ("key", "Up", True)]


def late_sleeps(fake, late_ms: float) -> None:
    """Every sleep overshoots by `late_ms`, like Sleep on Windows; reading the clock costs a little."""
    sleep = fake.sleep_ms
    fake.sleep_ms = lambda ms: sleep(ms + late_ms if ms > 0 else 0)
    fake.tick_ms = 0.01


def test_section_1_presses_at_its_table_times() -> None:
    assert BS1_SECTIONS[0].presses == tuple((at, 160) for at in (
        2067, 3867, 4934, 6867, 9700, 11467, 12534, 14367, 17267, 19034, 20134, 22034))


@pytest.mark.parametrize("late_ms", [0, 4, 12])
def test_every_press_goes_at_sync_plus_at_plus_offset_without_drift(game, fake, late_ms: float) -> None:
    late_sleeps(fake, late_ms)
    fake.t = 1000.0
    play_presses(game, 1000.0, BS1_SECTIONS[0].presses)

    downs = key_downs(fake)
    wanted = [1000.0 + at + PRESS_OFFSET_MS for at, _ in BS1_SECTIONS[0].presses]
    assert len(downs) == len(wanted)
    for down, due in zip(downs, wanted):
        assert due <= down <= due + 2


def test_presses_hold_up_for_their_hold_plus_the_extra_hold(game, fake) -> None:
    late_sleeps(fake, 0)
    with game.longer_holds(15):
        play_presses(game, 0.0, ((100, 160), (1000, 30)))

    ups = [t for t, action in fake.timed_actions if action[:3] == ("key", "Up", False)]
    held = [up - down for down, up in zip(key_downs(fake), ups)]
    assert held == [pytest.approx(175, abs=2), pytest.approx(45, abs=2)]


def stage_1(fake) -> dict[str, float]:
    """Stage 1's start screen; after the swipe, section 1's first pit reaches the edge 3 s in and stays 400 ms, and
    section 2 fails 30 s later (left to run out): the fail screen, then the run once it is closed."""
    fake.frame[:] = read_png(FIXTURES / "start-bs1.png")
    fake.tick_ms = 0.01
    times: dict[str, float] = {}
    grab = fake.grab

    def on_action(action: tuple) -> None:
        if action[0] == "click" and "swipe" not in times:
            times["swipe"] = fake.t
        elif action[0] == "click" and action[1:] == (716 - 8, 600 - 31):
            times["closed"] = fake.t

    def grab_at(x: int, y: int, w: int, h: int):
        if "swipe" in times:
            since = fake.t - times["swipe"]
            fake.frame.fill(0x60)
            if "closed" in times:
                fake.paint(1130, 604, 0x989898)  # the run's shop button
            elif since >= 33_000:
                fake.paint(615, 590, 0x00A400)  # Second Wind
                fake.paint(716, 590, 0xAF0000)  # Close
            elif 3000 <= since < 3400:
                show_pit(fake)
        return grab(x, y, w, h)

    fake.on_action = on_action
    fake.grab = grab_at
    return times


def test_bonus_stage_1_plays_section_1_then_lets_the_stage_run_out(game, fake, event_names) -> None:
    times = stage_1(fake)

    assert bonus_stage(game, skip=False) == 1

    sync = times["swipe"] + 3000
    downs = key_downs(fake)
    assert len(downs) == 12
    for down, (at, _) in zip(downs, BS1_SECTIONS[0].presses):
        assert down == pytest.approx(sync + at + PRESS_OFFSET_MS, abs=10)
    names = event_names()
    assert "BonusStage1 Section 1 Complete" in names and "BonusStage1 Failed" in names
    assert (560, 600) not in fake.clicks()  # Second Wind declined: sections 2-4 aren't played yet


def test_bonus_stage_1_is_still_skipped_with_the_setting_on(game, fake, event_names) -> None:
    stage_1(fake)

    assert bonus_stage(game, skip=True) == 1

    assert key_downs(fake) == []
    assert "BonusStage1 Failed" in event_names()
