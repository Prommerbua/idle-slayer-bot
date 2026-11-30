"""The run's texts: `describe` words one event of the run (idle_runner/activity.py) in the window's language for
the activity feed, `doing_text` the routine running now. No UI toolkit here, so every window can use it.
"""
from idle_runner.activity import ANOMALIES, DETAIL_FIELDS, MINIGAMES, Session
from idle_runner.ui.i18n import node_name, t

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
    """What the bot is doing while `routine` (Session.doing) runs, in the window's language; "" for none."""
    return t(DOING[routine]) if routine in DOING else ""


def describe(record: dict, session: Session | None = None) -> tuple[str, str] | None:
    """(kind, text) for the activity feed, in the window's language, or None for events that are only noise. kind
    is one of buy, ascend, tree, minigame, box, quest, problem, state. `session` supplies the last "Ascend bonus"."""
    name = record.get("event", "")
    if name in ANOMALIES:
        shown = {"reason": t, "setting": t, "node": node_name}
        details = [shown.get(key, str)(str(record[key])) for key in DETAIL_FIELDS if key in record]
        return "problem", f"{t(name)}: {', '.join(details)}" if details else t(name)
    if name == "AutoUpgrade Done":
        upgrades, equipment = record.get("upgrades", 0), record.get("equipment", 0)
        parts = []
        if upgrades:
            parts.append(t("{count} upgrade" if upgrades == 1 else "{count} upgrades", count=upgrades))
        if equipment:
            parts.append(t("{count} equipment", count=equipment))
        if len(parts) == 2:
            return "buy", t("Bought {first} and {second}", first=parts[0], second=parts[1])
        return ("buy", t("Bought {first}", first=parts[0])) if parts else None
    if name == "Ascended":
        bonus = session.last_bonus if session else None
        return "ascend", t("Ascended") if bonus is None else t("Ascended (+{bonus}% bonus)", bonus=bonus)
    if name == "Ascend bonus":
        return "ascend", t("Bonus: +{percent}%", percent=record.get("percent"))
    if name == "Tree node bought":
        return "tree", t("Tree: bought {node}", node=node_name(str(record.get("node"))))
    if name in MINIGAMES:
        return "minigame", t("{minigame} started", minigame=t(MINIGAME_NAMES[MINIGAMES[name]]))
    if name == "Silver Box Collected":
        return "box", t("Silver Box collected")
    if name == "Quest Claimed":
        return "quest", t("Quest claimed")
    if name == "Extra daily quests taken":
        return "quest", t("Took 2 extra daily quests")
    if name == "Minion claimed":
        return "buy", t("A minion came back from its mission")
    if name == "Minions daily bonus taken":
        return "buy", t("Took the minions' Daily Bonus: 3 hours off every mission")
    if name == "Minion sent":
        return "buy", t("Sent a minion ({cost} SP)", cost=record.get("cost"))
    if name == "Minion not sent" and record.get("reason") == "not enough SP":
        return "buy", t("Minions: not enough SP to send one ({cost} SP)", cost=record.get("cost"))
    if name == "Game settings checked":  # a wrong or missing one is a problem of its own
        return None if record.get("wrong") or record.get("missing") else ("state", t("Game settings OK"))
    if name == "Game settings check skipped":
        return "state", t("Game settings: already checked today")
    if name == "Tree stopped":
        if record.get("reason") == "not enough SP":
            return "tree", t("Tree: next is {node}, not enough SP", node=node_name(str(record.get("node"))))
        return "tree", t("Tree stopped at {node}: {reason}", node=node_name(str(record.get("node"))),
                         reason=t(str(record.get("reason"))))
    if name in ("Bot started", "Bot stopped", "Resumed", "Game window found"):
        return "state", t(name)
    if name.startswith("Paused: "):
        return "state", t("Paused: {reason}", reason=t(name.removeprefix("Paused: ")))
    if name == "Game unavailable":
        return "state", t("Game unavailable: {reason}", reason=t(record.get("reason", "")))
    return None
