"""The dashboard's status texts (idle_runner/ui/status.py)."""
import pytest

from idle_runner.activity import AscensionEstimate
from idle_runner.ui.i18n import set_language
from idle_runner.ui.status import estimate_text


@pytest.mark.parametrize(("estimate", "text"), [
    (AscensionEstimate(6.4, 10, 0.18, 20.4, "15:24"), "Ascension: 6.4% now -> 10% in ~20 min (~15:24), +0.18%/min"),
    (AscensionEstimate(6.4, 10, None, None, None), "Ascension: 6.4% now -> 10%, too few readings for an estimate"),
    (AscensionEstimate(6.4, 10, 0.0, None, None), "Ascension: 6.4% now -> 10%, not growing, +0.00%/min"),
    (AscensionEstimate(4.6, None, None, None, None), "Ascension: 4.6% now, too few readings for an estimate"),
    (AscensionEstimate(6.4, None, 0.18, None, None), "Ascension: 6.4% now, +0.18%/min"),
    (None, ""),  # none since the last ascension
])
def test_the_ascension_estimate_in_words(estimate: AscensionEstimate | None, text: str) -> None:
    assert estimate_text(estimate) == text


def test_the_ascension_estimate_in_spanish() -> None:
    set_language("es")
    try:
        text = estimate_text(AscensionEstimate(6.4, 10, 0.18, 20.4, "15:24"))
    finally:
        set_language("en")

    assert text == "Ascensión: 6.4% ahora -> 10% en ~20 min (~15:24), +0.18%/min"


def test_a_minion_s_time_left_and_when_it_is_back() -> None:
    import time

    from idle_runner.activity import MinionMission
    from idle_runner.ui.status import mission_text
    ends = 1_000_000.0
    knight = MinionMission("White Knight", 10, ends)
    back_at = time.strftime("%H:%M", time.localtime(ends))

    assert mission_text(knight, ends - 125 * 60) == ("2h 05m", f"back at {back_at}")
    assert mission_text(knight, ends - 30) == ("1m", f"back at {back_at}")
    assert mission_text(knight, ends + 5) == ("Back", "claimed at the next visit")
