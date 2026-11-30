"""The ascension estimate: when the ascension bonus will reach the set target. Ported from the AutoIt bot
(docs/porting-plan.md, section 5). Pure logic: the caller gives each reading's time and the clock time to show.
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
    rate: float | None  # % per minute, None with fewer than 2 readings
    minutes: float | None  # until the target, None without a target or growth

    def line(self, now: datetime) -> str:
        """e.g. "Ascension: 6.4% now -> 10% in ~21 min (~15:25), +0.18%/min"; `now` is when the newest reading
        was taken."""
        head = f"Ascension: {self.percent:g}% now"
        if self.target is not None:
            head += f" -> {self.target:g}%"
        if self.rate is None:
            return f"{head}, too few readings for an estimate"
        if self.target is None:
            return f"{head}, {self.rate:+.2f}%/min"
        if self.minutes is None:
            return f"{head}, not growing, {self.rate:+.2f}%/min"
        eta = now + timedelta(minutes=self.minutes)
        return (f"{head} in ~{round(self.minutes)} min "
                f"(~{eta:%H:%M}), {self.rate:+.2f}%/min")


class AscensionEstimator:
    def __init__(self, target: float | None) -> None:
        self.target = target
        self.readings: deque[tuple[float, float]] = deque(maxlen=WINDOW)  # (ms, %)

    def reset(self) -> None:
        """Start over: after an ascension the bonus grows from 0 again."""
        self.readings.clear()

    def add(self, ms: float, percent: float) -> Estimate:
        """Take one reading of the ascension bonus (`ms` from any steady clock) and estimate from the last
        WINDOW readings. A drop of more than DROP is an ascension by hand: it starts over."""
        if self.readings and self.readings[-1][1] - percent > DROP:
            self.reset()
        self.readings.append((ms, percent))
        if len(self.readings) < 2:
            return Estimate(percent, self.target, None, None)
        (t0, p0), (t1, p1) = self.readings[0], self.readings[-1]
        rate = (p1 - p0) / ((t1 - t0) / 60_000)
        minutes = (self.target - percent) / rate if self.target is not None and rate > 0 else None
        return Estimate(percent, self.target, rate, minutes)
