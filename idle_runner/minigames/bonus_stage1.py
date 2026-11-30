"""Bonus Stage 1, ported from the AutoIt bot's `#Region BonusStage1` (porting plan, section 1).

Each section is a table of timed presses counted from its sync: the section's first pit reaching the right
screen edge. Every press is timed against that one sync, so the error of one wait doesn't carry over to the next.
"""
from dataclasses import dataclass

from idle_runner.game import Game
from idle_runner.log import event
from idle_runner.minigames.fail_screen import RUN_SHOP, fail_dialog_showing, stage_fail, take_second_wind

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
# The reward run, "Bonus Stage Completed!" and the fade outlast the last section by about 14 s.
REWARD_RUN_MS = 30_000
REWARD_POLL_MS = 200

BS1_SECTIONS = (
    TimedSection(tuple((at, 160) for at in (
        2067, 3867, 4934, 6867, 9700, 11467, 12534, 14367, 17267, 19034, 20134, 22034))),
    # Holds of 237 ms are ceiling jumps: at the ceiling the hold sets how long the character stays up.
    TimedSection((
        (1600, 160), (2933, 95), (3867, 72), (4800, 62), (5367, 237), (7667, 160), (9067, 38), (9867, 72),
        (10867, 32), (11367, 237), (13667, 160), (15067, 160), (16000, 43), (16900, 30), (17400, 237), (19667, 160),
        (21067, 40), (21867, 160))),
    TimedSection((
        (1333, 47), (1867, 37), (3033, 67), (3767, 44), (4500, 30), (5000, 237), (6933, 160), (8000, 46), (8567, 46),
        (9667, 33), (10400, 44), (11200, 33), (11633, 237), (13567, 160), (14633, 63), (15200, 104), (16267, 32),
        (16967, 30), (17800, 44), (18300, 137), (20167, 160), (21200, 49), (21767, 170), (22900, 30), (23633, 73))),
    # The 30 ms hops at 2433, 6700, 10966, 15166 and 19500 are real (a hanging block passing the measuring column
    # hid them at first). This section's ceiling jumps need the short hold.
    TimedSection((
        (1100, 30), (1600, 37), (2433, 30), (3433, 30), (4033, 160), (5300, 45), (5866, 30), (6700, 30), (7700, 46),
        (8300, 160), (9600, 45), (10133, 30), (10966, 30), (12000, 30), (12566, 160), (13800, 46), (14333, 38),
        (15166, 30), (16233, 30), (16800, 160), (18133, 47), (18700, 37), (19500, 30), (20900, 30), (21500, 160),
        (22766, 30), (23300, 204))),
)


def pit_at_edge(game: Game) -> bool:
    return all(game.pixel_search(*row, PIT_DARK, variation=PIT_TOLERANCE, quiet=True) for row in PIT_ROWS)


def stage_interrupted(game: Game) -> bool:
    """The fail screen is up, or the run is back (a section that runs out of time after Second Wind shows none)."""
    return fail_dialog_showing(game) or game.pixel_is(*RUN_SHOP, quiet=True)


def wait_for_sync(game: Game, label: str, timeout_ms: float = SYNC_TIMEOUT_MS) -> float | None:
    """The time the section's first pit reached the right edge (its first look, once a look CONFIRM_MS later still
    shows it); None after `timeout_ms`, or as soon as the stage is interrupted (the section before failed)."""
    deadline = game.now() + timeout_ms
    while game.now() < deadline:
        if pit_at_edge(game):
            seen = game.now()
            game.sleep(CONFIRM_MS)
            if pit_at_edge(game):
                return seen
        elif stage_interrupted(game):
            return None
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


def play_presses(game: Game, sync: float, presses: Presses) -> bool:
    """Hold Up for each press at `sync + at + PRESS_OFFSET_MS`; every press is timed from `sync` alone. False as soon
    as the fail screen shows after a press: no key goes to it."""
    for at, hold in presses:
        wait_until(game, sync + at + PRESS_OFFSET_MS)
        game.hold(hold)
        if fail_dialog_showing(game):  # the presses are at least 400 ms apart: this look doesn't delay the next
            return False
    return True


def wait_for_reward_run(game: Game) -> bool:
    """After the last section: press nothing (the jumper stays paused; it would hop over the Soul Goblins) until the
    run is back; False if the last section's fail screen shows instead."""
    deadline = game.now() + REWARD_RUN_MS
    while game.now() < deadline:
        if fail_dialog_showing(game):
            return False
        if game.pixel_is(*RUN_SHOP, quiet=True):
            return True
        game.sleep(REWARD_POLL_MS)
    return True  # bonus_stage waits for the run once more


def run_bs1(game: Game, sections: tuple[TimedSection, ...] = BS1_SECTIONS) -> bool:
    """Play the sections of the table one after another, then leave the reward run alone. The first sync is looked
    for right after the swipe, each later one SECTION_GAP_MS after the last press of the section before.

    A failed section is handled as in Bonus Stage 2: the free Second Wind once, which replays it from its sync;
    after that the fail screen is closed. False if a sync never came with no fail screen (the caller lets the stage
    run out)."""
    tag = "BonusStage1"
    event(tag, sections=len(sections))
    number, retried, gap = 1, False, False
    while True:
        if number > len(sections):
            if wait_for_reward_run(game):
                event(f"{tag} Over")
                return True
            failed = len(sections)
        else:
            if gap:
                game.sleep(SECTION_GAP_MS)
            sync = wait_for_sync(game, f"{tag}-s{number}")
            if sync is not None and play_presses(game, sync, sections[number - 1].presses):
                event(f"{tag} Section {number} Complete")
                number, gap = number + 1, True
                continue
            if sync is None and not stage_interrupted(game):
                return False
            # The fail screen while waiting for a sync belongs to the section before (no section fails before its
            # first pit).
            failed = number if sync is not None else max(1, number - 1)
        if not fail_dialog_showing(game):
            event(f"{tag} Over", section=failed)  # it ended with no fail screen
            return True
        if retried or not take_second_wind(game, tag):
            if not stage_fail(game, 1):
                event(f"{tag} Over", section=failed)  # the fail screen went before it was closed
            return True
        retried, number, gap = True, failed, False
