"""Bonus Stage 1, ported from the AutoIt bot's `#Region BonusStage1` (porting plan, section 1).

Each section is a table of timed presses counted from its sync: the section's first pit reaching the right
screen edge. Every press is timed against that one sync, so the error of one wait doesn't carry over to the next.
"""
from dataclasses import dataclass

from idle_runner.game import Game
from idle_runner.log import event

Presses = tuple[tuple[int, int], ...]  # (at: ms after the sync, hold: ms)


@dataclass(frozen=True)
class TimedSection:
    """A section played blind from its sync: Up held `hold` ms at `sync + at + PRESS_OFFSET_MS`."""
    presses: Presses


# The pit: dark in both rows at the right screen edge. The lower row stays above the in-game FPS counter (a black box
# from y ~740).
PIT_ROWS = ((1280, 678, 1284, 684), (1280, 720, 1284, 726))
PIT_DARK = 0x101820
PIT_TOLERANCE = 32
# Real pits stay at the edge longer than 170 ms; dark water edges flash there for up to ~66 ms.
CONFIRM_MS = 100
SYNC_TIMEOUT_MS = 30_000
SYNC_POLL_MS = 5
# Measured from a flawless reference run (porting plan, section 1); the AutoIt run was ~30-45 ms early with -25.
PRESS_OFFSET_MS = 15
# Between sections, the next sync is looked for from this long after the last press of the one before.
SECTION_GAP_MS = 1200
# The last stretch before a press is a busy wait: a sleep can overshoot by a timer tick (~15 ms on Windows).
BUSY_WAIT_MS = 20

BS1_SECTIONS = (
    TimedSection(tuple((at, 160) for at in (
        2067, 3867, 4934, 6867, 9700, 11467, 12534, 14367, 17267, 19034, 20134, 22034))),
)


def pit_at_edge(game: Game) -> bool:
    return all(game.pixel_search(*row, PIT_DARK, variation=PIT_TOLERANCE, quiet=True) for row in PIT_ROWS)


def wait_for_sync(game: Game, label: str, timeout_ms: float = SYNC_TIMEOUT_MS) -> float | None:
    """The time the section's first pit reached the right edge (its first look, once a look CONFIRM_MS later still
    shows it); None after `timeout_ms`."""
    deadline = game.now() + timeout_ms
    while game.now() < deadline:
        if pit_at_edge(game):
            seen = game.now()
            game.sleep(CONFIRM_MS)
            if pit_at_edge(game):
                return seen
        else:
            game.sleep(SYNC_POLL_MS)
    event("Sync timeout", where=label, timeout_ms=timeout_ms)
    game.save_frame(f"sync-{label}")
    return None


def wait_until(game: Game, due: float) -> None:
    """Sleep until BUSY_WAIT_MS before `due`, then spin on the clock."""
    if (left := due - game.now()) > BUSY_WAIT_MS:
        game.sleep(left - BUSY_WAIT_MS)
    while game.now() < due:
        pass


def play_presses(game: Game, sync: float, presses: Presses) -> None:
    """Hold Up for each press at `sync + at + PRESS_OFFSET_MS`; every press is timed from `sync` alone."""
    for at, hold in presses:
        wait_until(game, sync + at + PRESS_OFFSET_MS)
        game.hold(hold)


def run_bs1(game: Game, sections: tuple[TimedSection, ...] = BS1_SECTIONS) -> None:
    """Play the sections of the table one after another; the first sync is looked for right after the swipe. Stops
    at a sync that never comes (a failed section: the caller closes the fail screen)."""
    tag = "BonusStage1"
    event(tag, sections=len(sections))
    for number, section in enumerate(sections, start=1):
        if number > 1:
            game.sleep(SECTION_GAP_MS)
        sync = wait_for_sync(game, f"{tag}-s{number}")
        if sync is None:
            return
        play_presses(game, sync, section.presses)
        event(f"{tag} Section {number} Complete")
