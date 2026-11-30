from datetime import datetime

from pytest import approx

from idle_runner.ascension_estimate import AscensionEstimator

MIN = 60_000  # ms
CLOCK = datetime(2026, 11, 30, 15, 4)  # when the newest reading was taken


def test_two_readings_give_a_rate_and_an_eta() -> None:
    estimator = AscensionEstimator(target=10)
    estimator.add(0, 4.6)
    estimate = estimator.add(10 * MIN, 6.4)

    assert estimate.rate == approx(0.18)
    assert estimate.minutes == approx(20)
    assert estimate.line(CLOCK) == "Ascension: 6.4% now -> 10% in ~20 min (~15:24), +0.18%/min"


def test_one_reading_is_too_few_for_an_estimate() -> None:
    estimate = AscensionEstimator(target=10).add(0, 6.4)

    assert estimate.minutes is None
    assert estimate.line(CLOCK) == "Ascension: 6.4% now -> 10%, too few readings for an estimate"


def test_no_growth_gives_no_eta() -> None:
    estimator = AscensionEstimator(target=10)
    estimator.add(0, 6.4)
    estimate = estimator.add(5 * MIN, 6.4)

    assert estimate.minutes is None
    assert estimate.line(CLOCK) == "Ascension: 6.4% now -> 10%, not growing, +0.00%/min"


def test_the_rate_uses_only_the_last_six_readings() -> None:
    estimator = AscensionEstimator(target=10)
    estimator.add(0, 0.0)  # slow at first: dropped once six newer readings are in
    for minute, percent in ((10, 1.0), (12, 1.4), (14, 1.8), (16, 2.2), (18, 2.6), (20, 3.0)):
        estimate = estimator.add(minute * MIN, percent)

    assert estimate.rate == approx(0.2)  # (3.0 - 1.0) / 10 min, not 3.0 / 20 min
    assert estimate.minutes == approx(35)


def test_a_drop_of_more_than_half_a_percent_starts_over() -> None:
    estimator = AscensionEstimator(target=10)
    estimator.add(0, 8.0)
    estimator.add(5 * MIN, 9.0)
    estimate = estimator.add(10 * MIN, 0.4)  # ascended by hand

    assert estimate.rate is None
    estimate = estimator.add(15 * MIN, 0.9)
    assert estimate.rate == approx(0.1)


def test_a_drop_of_half_a_percent_or_less_is_kept() -> None:
    estimator = AscensionEstimator(target=10)
    estimator.add(0, 6.0)
    estimate = estimator.add(5 * MIN, 5.5)  # a misread or jitter, not an ascension

    assert estimate.rate == approx(-0.1)
    assert estimate.minutes is None


def test_reset_after_an_ascension_starts_over() -> None:
    estimator = AscensionEstimator(target=10)
    estimator.add(0, 8.0)
    estimator.add(5 * MIN, 9.0)
    estimator.reset()

    assert estimator.add(10 * MIN, 9.5).rate is None


def test_without_a_target_only_the_rate_is_shown() -> None:
    estimator = AscensionEstimator(target=None)
    assert estimator.add(0, 4.6).line(CLOCK) == "Ascension: 4.6% now, too few readings for an estimate"
    estimate = estimator.add(10 * MIN, 6.4)

    assert estimate.minutes is None
    assert estimate.line(CLOCK) == "Ascension: 6.4% now, +0.18%/min"
