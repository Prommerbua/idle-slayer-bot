"""The bonus stages' fail screen ("Second Wind" / "Close") and the run coming back after a stage."""
from idle_runner.game import Game
from idle_runner.log import event

# The run's shop button: the stage is over (bonus_stage waits for it at the end too). A section that runs out of time
# after Second Wind ends the stage with no fail screen (live 2026-11-02 15:46).
RUN_SHOP = (1130, 604, 0x989898)
# The fail dialog's red Close button (next to "Second Wind"). A single pixel (716, 600) AF0000 missed it: in a recorded
# run the button measured B30000 (porting plan, section 3), so its area is searched with a tolerance.
FAIL_CLOSE_AREA = (700, 575, 740, 598)
FAIL_CLOSE_RED = 0xAF0000
FAIL_CLOSE_TOLERANCE = 20


def take_second_wind(game: Game, tag: str) -> bool:
    """BonusStageRetry: click "Second Wind" (a free retry of the section) when the fail screen offers it."""
    if game.pixel_is(615, 590, 0x00A400):
        game.click(560, 600)
        event(f"{tag} Retry")
        game.sleep(1000)
        return True
    return False


def fail_dialog_showing(game: Game) -> bool:
    """The fail dialog ("Second Wind" / "Close") is up."""
    return game.pixel_search(*FAIL_CLOSE_AREA, FAIL_CLOSE_RED, variation=FAIL_CLOSE_TOLERANCE) is not None


def stage_fail(game: Game, n: int) -> bool:
    """BonusStageFail: the fail screen is up; close it."""
    if fail_dialog_showing(game):
        game.click(716, 600)
        event(f"BonusStage{n} Failed")
        return True
    return False
