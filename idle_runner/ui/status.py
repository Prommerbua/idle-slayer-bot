"""The dashboard's status in words, for every window: what the bot is doing, whether the game was found and the
ascension estimate. No UI toolkit here."""
import math
import time

from idle_runner.activity import AscensionEstimate, MinionMission
from idle_runner.control import GameWindow, Status
from idle_runner.ui.activity import doing_text
from idle_runner.ui.i18n import t


def state_text(status: Status) -> tuple[str, str]:
    """(title, detail): "Running", "Paused", ... and what it means for the user."""
    run = status.run
    doing = doing_text(run.doing)
    if status.running and status.paused_with_home:
        return t("Paused"), t("Paused with Home. Press Home to resume.")
    if status.running and run.state == "paused":
        return t("Paused"), t("{reason}. Click the game to resume.", reason=t(run.detail).capitalize())
    if status.running and run.state == "game lost":
        return t("Waiting for the game"), t("Its window closed. The bot looks for it every 2 seconds.")
    if status.running and doing:  # the window polls every 250 ms: a shorter routine may not show
        return t("Running"), f"{doing}…"
    if status.running:
        return t("Running"), t("Playing while the game is in front. Click another window to pause it.")
    if status.exit_code not in (None, 0):
        return t("Stopped"), status.last_output or t("The bot stopped (exit code {code}).", code=status.exit_code)
    return t("Stopped"), t("Press Start, then click the game.")


def estimate_text(estimate: AscensionEstimate | None) -> str:
    """e.g. "Ascension: 6.4% now -> 10% in ~21 min (~15:25), +0.18%/min"; "" before the first one since the last
    ascension."""
    if estimate is None:
        return ""
    percent = f"{estimate.percent:g}"
    rate = "" if estimate.rate is None else f"{estimate.rate:+.2f}"
    if estimate.target is None:
        if estimate.rate is None:
            return t("Ascension: {percent}% now, too few readings for an estimate", percent=percent)
        return t("Ascension: {percent}% now, {rate}%/min", percent=percent, rate=rate)
    target = f"{estimate.target:g}"
    if estimate.rate is None:
        return t("Ascension: {percent}% now -> {target}%, too few readings for an estimate",
                 percent=percent, target=target)
    if estimate.minutes is None or estimate.eta is None:
        return t("Ascension: {percent}% now -> {target}%, not growing, {rate}%/min",
                 percent=percent, target=target, rate=rate)
    return t("Ascension: {percent}% now -> {target}% in ~{minutes} min (~{eta}), {rate}%/min",
             percent=percent, target=target, minutes=round(estimate.minutes), eta=estimate.eta, rate=rate)


def mission_text(mission: MinionMission, now: float | None = None) -> tuple[str, str]:
    """(time left, detail) for a minion on the Dashboard: ("2h 05m", "back at 15:25"), or ("Back", "claimed at the
    next visit") once its mission is over."""
    now = time.time() if now is None else now
    left = mission.ends_ts - now
    if left <= 0:
        return t("Back"), t("claimed at the next visit")
    minutes = math.ceil(left / 60)
    shown = f"{minutes // 60}h {minutes % 60:02d}m" if minutes >= 60 else f"{minutes}m"
    return shown, t("back at {time}", time=time.strftime("%H:%M", time.localtime(mission.ends_ts)))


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
