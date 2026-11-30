from pathlib import Path

import pytest

from idle_runner.minigames import bonus_stage1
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


def test_section_2_presses_at_its_table_times_and_holds() -> None:
    assert BS1_SECTIONS[1].presses == tuple(zip(
        (1600, 2933, 3867, 4800, 5367, 7667, 9067, 9867, 10867, 11367, 13667, 15067, 16000, 16900, 17400, 19667,
         21067, 21867),
        (160, 95, 72, 62, 237, 160, 38, 72, 32, 237, 160, 160, 43, 30, 237, 160, 40, 160)))
    assert len(BS1_SECTIONS[1].presses) == 18


def test_section_3_presses_at_its_table_times_and_holds() -> None:
    assert BS1_SECTIONS[2].presses == tuple(zip(
        (1333, 1867, 3033, 3767, 4500, 5000, 6933, 8000, 8567, 9667, 10400, 11200, 11633, 13567, 14633, 15200,
         16267, 16967, 17800, 18300, 20167, 21200, 21767, 22900, 23633),
        (47, 37, 67, 44, 30, 237, 160, 46, 46, 33, 44, 33, 237, 160, 63, 104, 32, 30, 44, 137, 160, 49, 170, 30,
         73)))
    assert len(BS1_SECTIONS[2].presses) == 25


def test_section_4_presses_at_its_table_times_and_holds_with_its_short_hops() -> None:
    assert BS1_SECTIONS[3].presses == tuple(zip(
        (1100, 1600, 2433, 3433, 4033, 5300, 5866, 6700, 7700, 8300, 9600, 10133, 10966, 12000, 12566, 13800,
         14333, 15166, 16233, 16800, 18133, 18700, 19500, 20900, 21500, 22766, 23300),
        (30, 37, 30, 30, 160, 45, 30, 30, 46, 160, 45, 30, 30, 30, 160, 46, 38, 30, 30, 160, 47, 37, 30, 30, 160,
         30, 204)))
    assert len(BS1_SECTIONS[3].presses) == 27
    hops = dict(BS1_SECTIONS[3].presses)
    assert [hops[at] for at in (2433, 6700, 10966, 15166, 19500)] == [30] * 5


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


SECOND_WIND, CLOSE = (560, 600), (716, 600)


class Course:
    """Bonus Stage 1 on screen, from the start screen on. After the swipe each section's first pit reaches the edge
    (for 400 ms) 3.5 s after the last press of the section before (section 1: 3 s after the swipe), and the run's
    shop button is back 14 s after the last press of section 4.

    `falls` lists the sections (1-4) the character falls in, once per fall, 5 s after their sync: the fail screen
    shows, with Second Wind the first time. Second Wind replays the section (its pit 4 s after the click); Close ends
    the stage (the run is back)."""

    def __init__(self, fake, falls: tuple[int, ...] = ()) -> None:
        self.fake = fake
        self.falls = list(falls)
        self.syncs: list[tuple[int, float]] = []  # (section, time of its first pit at the edge)
        self.fail_at = self.back = float("inf")
        self.fell: list[float] = []  # when each fail screen showed
        self.second_wind = True
        fake.frame[:] = read_png(FIXTURES / "start-bs1.png")
        fake.tick_ms = 0.01
        self.swiped = False
        self.grab = fake.grab
        fake.on_action = self.on_action
        fake.grab = self.grab_at

    def start(self, section: int, sync: float) -> None:
        self.syncs.append((section, sync))
        if section in self.falls:
            self.falls.remove(section)
            self.fail_at = sync + 5000
            self.fell.append(self.fail_at)
        elif section < len(BS1_SECTIONS):
            self.start(section + 1, sync + BS1_SECTIONS[section - 1].presses[-1][0] + 3500)
        else:
            self.back = sync + BS1_SECTIONS[-1].presses[-1][0] + 14_000

    def on_action(self, action: tuple) -> None:
        if action[0] != "click":
            return
        clicked, t = (action[1] + 8, action[2] + 31), self.fake.t
        if not self.swiped:
            self.swiped = True
            self.start(1, t + 3000)
        elif t >= self.fail_at and clicked == SECOND_WIND and self.second_wind:
            self.second_wind, self.fail_at = False, float("inf")
            self.start(self.syncs[-1][0], t + 4000)
        elif t >= self.fail_at and clicked == CLOSE:
            self.fail_at, self.back = float("inf"), t

    def grab_at(self, x: int, y: int, w: int, h: int):
        if self.swiped:
            t = self.fake.t
            self.fake.frame.fill(0x60)
            if t >= self.back:
                self.fake.paint(1130, 604, 0x989898)  # the run's shop button
            elif t >= self.fail_at:
                if self.second_wind:
                    self.fake.paint(615, 590, 0x00A400)  # Second Wind
                self.fake.paint(716, 590, 0xAF0000)  # Close
            elif any(sync <= t < sync + 400 for _, sync in self.syncs):
                show_pit(self.fake)
        return self.grab(x, y, w, h)

    def due(self, sync: float, section: int) -> list[float]:
        return [sync + at + PRESS_OFFSET_MS for at, _ in BS1_SECTIONS[section - 1].presses]


def test_bonus_stage_1_plays_all_four_sections_from_their_syncs(game, fake, event_names) -> None:
    course = Course(fake)

    assert bonus_stage(game, skip=False) == 1

    wanted = [due for section, sync in course.syncs for due in course.due(sync, section)]
    downs = key_downs(fake)
    assert len(downs) == 12 + 18 + 25 + 27
    for down, due in zip(downs, wanted):
        assert down == pytest.approx(due, abs=10)
    names = event_names()
    assert all(f"BonusStage1 Section {n} Complete" in names for n in (1, 2, 3, 4))
    assert "BonusStage1 Failed" not in names


def test_after_the_last_section_nothing_is_pressed_until_the_run_is_back(game, fake) -> None:
    course = Course(fake)

    bonus_stage(game, skip=False)

    last_press = key_downs(fake)[-1]
    assert [action for t, action in fake.timed_actions if t > last_press and action[:3] != ("key", "Up", False)] == []
    assert fake.t >= course.back  # the jumper resumes once bonus_stage returns: not before the run is back
    assert fake.t < course.back + 1000


@pytest.mark.parametrize("section", [1, 2, 4])
def test_a_failed_section_takes_second_wind_and_is_played_again(game, fake, event_names, section: int) -> None:
    course = Course(fake, falls=(section,))

    bonus_stage(game, skip=False)

    assert [s for s, _ in course.syncs] == [*range(1, section + 1), *range(section, 5)]
    replay = course.syncs[section][1]
    replayed = [down for down in key_downs(fake) if replay <= down < replay + 25_000]
    for down, due in zip(replayed, course.due(replay, section)):
        assert down == pytest.approx(due, abs=10)
    assert len(replayed) == len(BS1_SECTIONS[section - 1].presses)
    assert fake.clicks().count(SECOND_WIND) == 1
    names = event_names()
    assert "BonusStage1 Retry" in names and "BonusStage1 Failed" not in names
    assert "BonusStage1 Section 4 Complete" in names
    assert course.back <= fake.t < course.back + 1000


def test_no_key_goes_to_the_fail_screen(game, fake) -> None:
    course = Course(fake, falls=(2,))

    bonus_stage(game, skip=False)

    fell = course.fell[0]
    retried = next(t for t, action in fake.timed_actions if action[0] == "click" and t > fell)
    assert [down for down in key_downs(fake) if fell + 500 <= down < retried] == []
    assert retried < course.syncs[1][1] + 25_000  # the fail screen is answered within its section's time


def test_a_second_failure_closes_the_fail_screen(game, fake, event_names) -> None:
    course = Course(fake, falls=(2, 2))

    bonus_stage(game, skip=False)

    assert fake.clicks().count(SECOND_WIND) == 1 and fake.clicks().count(CLOSE) == 1
    assert "BonusStage1 Failed" in event_names()
    assert [s for s, _ in course.syncs] == [1, 2, 2]
    assert course.back <= fake.t < course.back + 1000


def test_a_fail_screen_gone_before_it_is_closed_still_ends_the_stage_in_the_log(game, fake, events,
                                                                                monkeypatch) -> None:
    course = Course(fake, falls=(2, 2))
    real_stage_fail = bonus_stage1.stage_fail

    def gone_first(g, n: int) -> bool:  # the stage's timer ran out just as the bot went to close it
        course.fail_at, course.back = float("inf"), fake.t
        return real_stage_fail(g, n)

    monkeypatch.setattr(bonus_stage1, "stage_fail", gone_first)

    bonus_stage(game, skip=False)

    ends = [record for record in events() if record["event"] in ("BonusStage1 Over", "BonusStage1 Failed")]
    assert ends == [{"ts": ends[0]["ts"], "event": "BonusStage1 Over", "section": 2}]


def test_bonus_stage_1_is_still_skipped_with_the_setting_on(game, fake, event_names) -> None:
    Course(fake, falls=(1,))

    assert bonus_stage(game, skip=True) == 1

    assert key_downs(fake) == []
    assert "BonusStage1 Failed" in event_names()
