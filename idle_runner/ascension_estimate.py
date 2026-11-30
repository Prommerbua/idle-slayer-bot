"""The ascension estimate: when the ascension bonus will reach the set target. Ported from the AutoIt bot
(docs/porting-plan.md, section 5). Pure logic: the caller gives each reading's time and the clock time to show;
the window words it (ui/status.estimate_text).
"""
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta

WINDOW = 6  # readings the rate is taken over: ~15 min at the default 2.5-minute sample interval
DROP = 0.5  # a bonus falling by more than this (in %) was an ascension by hand


@dataclass(frozen=True)
class Estimate:
    percent: float  # the newest reading
    target: float | None
    rate: float | None  # % per minute, None until two readings at different times
    minutes: float | None  # until the target, None without a target or growth

    def eta(self, now: datetime) -> datetime | None:
        """When the target is reached, `now` being when the newest reading was taken; None without `minutes`."""
        return None if self.minutes is None else now + timedelta(minutes=self.minutes)


class AscensionEstimator:
    def __init__(self) -> None:
        self.readings: deque[tuple[float, float]] = deque(maxlen=WINDOW)  # (ms, %)

    def reset(self) -> None:
        """Start over: after an ascension the bonus grows from 0 again."""
        self.readings.clear()

    def add(self, ms: float, percent: float, target: float | None) -> Estimate:
        """Take one reading of the ascension bonus (`ms` from any steady clock) and estimate from the last
        WINDOW readings when it reaches `target` (None: no target, only the rate). A drop of more than DROP is an
        ascension by hand: it starts over. Readings that all share one time give no rate yet."""
        if self.readings and self.readings[-1][1] - percent > DROP:
            self.reset()
        self.readings.append((ms, percent))
        (t0, p0), (t1, p1) = self.readings[0], self.readings[-1]
        if t1 <= t0:
            return Estimate(percent, target, None, None)
        rate = (p1 - p0) / ((t1 - t0) / 60_000)
        minutes = (target - percent) / rate if target is not None and rate > 0 else None
        return Estimate(percent, target, rate, minutes)
