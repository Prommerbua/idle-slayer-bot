"""The run's texts: `describe` words one event of the run (idle_runner/activity.py) for
the activity feed, `doing_text` the routine running now. No UI toolkit here, so every window can use it.
"""
from idle_runner.activity import ANOMALIES, DETAIL_FIELDS, MINIGAMES, Session

# The activity feed's filters: the kinds of `describe` each one shows (None: all of them).
FILTERS = {"Everything": None, "Purchases": {"buy", "quest", "tree"}, "Ascensions": {"ascend"},
           "Minigames": {"minigame", "box"}, "Problems": {"problem"}}
# Each minigame's name, by the routine that plays it (activity.MINIGAMES), in English: shown through t.
MINIGAME_NAMES = {
    "bonus_stage": "Bonus Stage",
    "chest_hunt": "Chest Hunt",
    "boss_knight": "Knight boss fight",
    "boss_victor": "Victor boss fight",
    "ascending_heights": "Ascending Heights",
}
# What the dashboard says the bot is doing while one of its routines runs (Game.routine's names), in English: shown
# through t. The Megahorde's rage has none: it lasts 11 ms and fires ~45 times in 2 s at a Megahorde.
DOING = {
    "check_game_settings": "Checking the game's settings",
    "buy_tree": "Checking the Ascension Tree",
    "send_minions": "Checking the minions",
    "auto_upgrade": "Buying upgrades and equipment",
    "claim_quests": "Claiming quests",
    "ascend_bonus_sample": "Reading the ascension bonus",
    "auto_ascend": "Ascending",
    "circle_portals": "Taking a portal",
} | {routine: f"Playing {name}" for routine, name in MINIGAME_NAMES.items()}


def doing_text(routine: str) -> str:
    """What the bot is doing while `routine` (Session.doing) runs, "" for none."""
    return DOING[routine] if routine in DOING else ""


def describe(record: dict, session: Session | None = None) -> tuple[str, str] | None:
    """(kind, text) for the activity feed, or None for events that are only noise. kind
    is one of buy, ascend, tree, minigame, box, quest, problem, state. `session` supplies the last "Ascend bonus"."""
    name = record.get("event", "")
    if name in ANOMALIES:
        details = [str(record[key]) for key in DETAIL_FIELDS if key in record]
        return "problem", f"{name}: {', '.join(details)}" if details else name
    if name == "AutoUpgrade Done":
        upgrades, equipment = record.get("upgrades", 0), record.get("equipment", 0)
        parts = []
        if upgrades:
            parts.append(("{count} upgrade" if upgrades == 1 else "{count} upgrades").format(count=upgrades))
        if equipment:
            parts.append("{count} equipment".format(count=equipment))
        if len(parts) == 2:
            return "buy", "Bought {first} and {second}".format(first=parts[0], second=parts[1])
        return ("buy", "Bought {first}".format(first=parts[0])) if parts else None
    if name == "Ascended":
        bonus = session.last_bonus if session else None
        return "ascend", "Ascended" if bonus is None else "Ascended (+{bonus}% bonus)".format(bonus=bonus)
    if name == "Ascend bonus":
        return "ascend", "Bonus: +{percent}%".format(percent=record.get("percent"))
    if name == "Tree node bought":
        return "tree", "Tree: bought {node}".format(node=str(record.get("node")))
    if name in MINIGAMES:
        return "minigame", "{minigame} started".format(minigame=MINIGAME_NAMES[MINIGAMES[name]])
    if name == "Silver Box Collected":
        return "box", "Silver Box collected"
    if name == "Quest Claimed":
        return "quest", "Quest claimed"
    if name == "Extra daily quests taken":
        return "quest", "Took 2 extra daily quests"
    if name == "Minion claimed":
        return "buy", "A minion came back from its mission"
    if name == "Minions daily bonus taken":
        return "buy", "Took the minions' Daily Bonus: 3 hours off every mission"
    if name == "Minion sent":
        return "buy", "Sent a minion ({cost} SP)".format(cost=record.get("cost"))
    if name == "Minion not sent" and record.get("reason") == "not enough SP":
        return "buy", "Minions: not enough SP to send one ({cost} SP)".format(cost=record.get("cost"))
    if name == "Game settings checked":  # a wrong or missing one is a problem of its own
        return None if record.get("wrong") or record.get("missing") else ("state", "Game settings OK")
    if name == "Game settings check skipped":
        return "state", "Game settings: already checked today"
    if name == "Tree stopped":
        if record.get("reason") == "not enough SP":
            return "tree", "Tree: next is {node}, not enough SP".format(node=str(record.get("node")))
        return "tree", "Tree stopped at {node}: {reason}".format(node=str(record.get("node")), reason=str(record.get("reason")))
    if name in ("Bot started", "Bot stopped", "Resumed", "Game window found"):
        return "state", name
    if name.startswith("Paused: "):
        return "state", "Paused: {reason}".format(reason=name.removeprefix("Paused: "))
    if name == "Game unavailable":
        return "state", "Game unavailable: {reason}".format(reason=record.get("reason", ""))
    return None
