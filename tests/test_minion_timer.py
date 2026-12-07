from pathlib import Path

import numpy as np
import pytest

from idle_runner import minion_timer, minions
from idle_runner.minion_timer import GLYPHS, classify, identify, seconds, time_left
from tests.fakes import read_png

FIXTURES = Path(__file__).parent / "fixtures" / "minions"
# Every whole "On a Mission..." row in the fixtures: (fixture, AutoIt y of the button's top edge, minion's cost,
# the time its bar shows), read off the screenshots.
AWAY_ROWS = [
    ("away-1676", 151, 10, "2h 41m"), ("away-1676", 301, 150, "3h 11m"),
    ("claim-bottom-765038", 222, 1_500, "3h 18m"), ("claim-bottom-765038", 522, 3_000, "3h 22m"),
    ("claim-cut-765038", 151, 1_000, "2h 08m"), ("claim-cut-765038", 301, 10, "2h 30m"),
    ("claim-cut-765038", 451, 1_500, "3h 38m"),
    ("daily-bonus", 253, 1_000, "43m"), ("daily-bonus", 403, 10, "1h 04m"),
    ("es-away-96954", 151, 1_000, "1h 35m"), ("es-away-96954", 301, 10, "48m 38s"),
    ("es-away-96954", 451, 150, "4h 18m"), ("es-send-149022", 301, 10, "22m 44s"),
    ("prestige-away", 277, 1_500, "1h 34m"), ("prestige-away", 427, 150, "6h 29m"),
    ("prestige-away", 577, 3_000, "9h 57m"),
    ("prestige-send-150", 277, 1_500, "1h 35m"), ("prestige-send-150", 577, 3_000, "9h 58m"),
]


def show_panel(fake, name: str) -> None:
    fake.frame[:, :640] = read_png(FIXTURES / f"{name}.png")


def height(game, top: int) -> int:
    return dict(minions.buttons(game, minions.AWAY))[top]


@pytest.mark.parametrize(("name", "top", "cost", "shown"), AWAY_ROWS)
def test_reads_an_away_minion_s_time_left(game, fake, name: str, top: int, cost: int, shown: str) -> None:
    show_panel(fake, name)

    assert time_left(game, top, height(game, top)) == seconds(shown.replace(" ", ""))


@pytest.mark.parametrize(("name", "top", "cost", "shown"), AWAY_ROWS)
def test_tells_the_minion_by_its_portrait(game, fake, name: str, top: int, cost: int, shown: str) -> None:
    show_panel(fake, name)

    assert identify(minions.portrait(game, top, height(game, top)), minions.ROW_GREY) == cost


@pytest.mark.parametrize(("name", "costs"), [("send-526", [10, 150]), ("es-send-149022", [1_000, 1_500]),
                                             ("prestige-send-150", [150])])
def test_tells_minions_ready_to_send_too(game, fake, name: str, costs: list[int]) -> None:
    show_panel(fake, name)

    assert [identify(minions.portrait(game, top, h), minions.ROW_GREY)
            for top, h in minions.buttons(game)] == costs


def test_an_empty_row_is_no_minion() -> None:
    assert identify(np.full((99, 100, 3), 0x45, dtype=np.uint8), minions.ROW_GREY) is None


def test_no_bar_reads_no_time(game) -> None:
    assert time_left(game, 151, 122) is None


@pytest.mark.parametrize(("text", "expected"), [("2h41m", 9_660), ("48m38s", 2_918), ("43m", 2_580), ("5s", 5),
                                                ("", None), ("2h4", None), ("m2h", None)])
def test_seconds(text: str, expected: int | None) -> None:
    assert seconds(text) == expected


def test_no_digit_is_read_as_another_without_its_own_sample() -> None:
    # Leave-one-out: each shape read with only the other shapes. A digit taken for another would give a wrong time;
    # a digit taken for "h", "m" or "s" breaks the time's format, so the time isn't read at all.
    shapes = [(label, rows) for label, variants in GLYPHS.items() for rows in variants]
    for i, (label, rows) in enumerate(shapes):
        others = [t for j, t in enumerate(minion_timer.TEMPLATES) if j != i]
        read = classify(np.array([[c == "#" for c in row] for row in rows]), others)
        alone = sum(1 for other, _ in shapes if other == label) == 1
        assert read == label or (alone and (read is None or not read.isdigit())), (label, read)


def test_a_digit_taken_for_a_letter_is_no_time() -> None:
    assert seconds("hh29m") is None and seconds("1hm") is None
