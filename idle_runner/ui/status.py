"""The dashboard's status in words, for every window: what the bot is doing and whether the game was found. No UI
toolkit here."""
from idle_runner.control import GameWindow, Status
from idle_runner.ui.i18n import t


def state_text(status: Status) -> tuple[str, str]:
    """(title, detail): "Running", "Paused", ... and what it means for the user."""
    run = status.run
    if status.running and status.paused_with_home:
        return t("Paused"), t("Paused with Home. Press Home to resume.")
    if status.running and run.state == "paused":
        return t("Paused"), t("{reason}. Click the game to resume.", reason=t(run.detail).capitalize())
    if status.running and run.state == "game lost":
        return t("Waiting for the game"), t("Its window closed. The bot looks for it every 2 seconds.")
    if status.running and run.doing:  # the window polls every 250 ms: a shorter routine may not show
        return t("Running"), f"{t(run.doing)}…"
    if status.running:
        return t("Running"), t("Playing while the game is in front. Click another window to pause it.")
    if status.exit_code not in (None, 0):
        return t("Stopped"), status.last_output or t("The bot stopped (exit code {code}).", code=status.exit_code)
    return t("Stopped"), t("Press Start, then click the game.")


def game_text(game: GameWindow) -> tuple[str, str]:
    """("ok" | "warning" | "off", text) for the dashboard's game light."""
    if game.state == "looking":
        return "off", t("Looking for Idle Slayer…")
    if game.state == "missing" or game.size is None:
        return "off", t("Idle Slayer isn't running")
    if not game.ok:
        width, height = game.size
        return "warning", t("Idle Slayer's window is {width}×{height}: set it to 1280×720, windowed",
                            width=width, height=height)
    return "ok", t("Idle Slayer found, 1280×720")
