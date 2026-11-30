from datetime import datetime

from pytest import approx

from idle_runner.ascension_estimate import AscensionEstimator

MIN = 60_000  # ms
CLOCK = datetime(2026, 11, 30, 15, 4)  # when the newest reading was taken


def test_two_readings_give_a_rate_and_an_eta() -> None:
    estimator = AscensionEstimator()
    estimator.add(0, 4.6, target=10)
    estimate = estimator.add(10 * MIN, 6.4, target=10)

    assert estimate.rate == approx(0.18)
    assert estimate.minutes == approx(20)
    assert estimate.eta(CLOCK) == datetime(2026, 11, 30, 15, 24)


def test_one_reading_is_too_few_for_an_estimate() -> None:
    estimate = AscensionEstimator().add(0, 6.4, target=10)

    assert estimate.minutes is None
    assert (estimate.rate, estimate.eta(CLOCK)) == (None, None)


def test_no_growth_gives_no_eta() -> None:
    estimator = AscensionEstimator()
    estimator.add(0, 6.4, target=10)
    estimate = estimator.add(5 * MIN, 6.4, target=10)

    assert estimate.minutes is None
    assert estimate.rate == 0


def test_the_rate_uses_only_the_last_six_readings() -> None:
    estimator = AscensionEstimator()
    estimator.add(0, 0.0, target=10)  # slow at first: dropped once six newer readings are in
    for minute, percent in ((10, 1.0), (12, 1.4), (14, 1.8), (16, 2.2), (18, 2.6), (20, 3.0)):
        estimate = estimator.add(minute * MIN, percent, target=10)

    assert estimate.rate == approx(0.2)  # (3.0 - 1.0) / 10 min, not 3.0 / 20 min
    assert estimate.minutes == approx(35)


def test_a_drop_of_more_than_half_a_percent_starts_over() -> None:
    estimator = AscensionEstimator()
    estimator.add(0, 8.0, target=10)
    estimator.add(5 * MIN, 9.0, target=10)
    estimate = estimator.add(10 * MIN, 0.4, target=10)  # ascended by hand

    assert estimate.rate is None
    estimate = estimator.add(15 * MIN, 0.9, target=10)
    assert estimate.rate == approx(0.1)


def test_a_drop_of_half_a_percent_or_less_is_kept() -> None:
    estimator = AscensionEstimator()
    estimator.add(0, 6.0, target=10)
    estimate = estimator.add(5 * MIN, 5.5, target=10)  # a misread or jitter, not an ascension

    assert estimate.rate == approx(-0.1)
    assert estimate.minutes is None


def test_reset_after_an_ascension_starts_over() -> None:
    estimator = AscensionEstimator()
    estimator.add(0, 8.0, target=10)
    estimator.add(5 * MIN, 9.0, target=10)
    estimator.reset()

    assert estimator.add(10 * MIN, 9.5, target=10).rate is None


def test_two_readings_at_the_same_time_give_no_rate_yet() -> None:
    estimator = AscensionEstimator()
    estimator.add(5 * MIN, 6.0, target=10)
    estimate = estimator.add(5 * MIN, 6.2, target=10)

    assert (estimate.rate, estimate.minutes) == (None, None)
    assert estimator.add(10 * MIN, 7.0, target=10).rate == approx(0.2)


def test_each_reading_uses_the_target_it_is_given() -> None:
    estimator = AscensionEstimator()
    estimator.add(0, 4.6, target=10)
    estimate = estimator.add(10 * MIN, 6.4, target=8)

    assert estimate.target == 8
    assert estimate.minutes == approx(1.6 / 0.18)


def test_without_a_target_only_the_rate_is_shown() -> None:
    estimator = AscensionEstimator()
    assert estimator.add(0, 4.6, target=None).rate is None
    estimate = estimator.add(10 * MIN, 6.4, target=None)

    assert estimate.minutes is None
    assert estimate.rate == approx(0.18)
