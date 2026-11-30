"""The activity feed's texts: `describe` words one event of the run (idle_runner/activity.py) in the window's
language. No UI toolkit here, so every window can use it.
"""
from idle_runner.activity import ANOMALIES, DETAIL_FIELDS, MINIGAMES, Session
from idle_runner.ui.i18n import node_name, t

# The activity feed's filters: the kinds of `describe` each one shows (None: all of them).
FILTERS = {"Everything": None, "Purchases": {"buy", "quest", "tree"}, "Ascensions": {"ascend"},
           "Minigames": {"minigame", "box"}, "Problems": {"problem"}}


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
        return "minigame", t("{minigame} started", minigame=t(MINIGAMES[name]))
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
