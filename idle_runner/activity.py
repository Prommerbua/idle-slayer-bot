"""The bot's run as its events tell it, read from `logs/events.jsonl`. No UI toolkit and no texts for people here:
the bot<->UI interface (control.py) reports with it, and each window words it (ui/activity.describe).

`apply` folds one event into a `Session` (the run's state and counters); `EventTail` reads the lines the bot
appended since the last call.
"""
import json
from dataclasses import dataclass, field, fields
from pathlib import Path

from idle_runner.blackbox import ANOMALIES

# The events that start a minigame (grep 'event("Start' idle_runner/minigames), and the name shown for each.
MINIGAMES = {
    "Start of BonusStage": "Bonus Stage",
    "Chesthunt Started": "Chest Hunt",
    "Start of BossFight Knight": "Knight boss fight",
    "Start of BossFight Victor": "Victor boss fight",
    "Start of Ascending Heights": "Ascending Heights",
}
# What the dashboard says the bot is doing while one of its routines runs (Game.routine's names), in English: the
# window shows it through i18n.t. The
# Megahorde's rage has none: it lasts 11 ms and fires ~45 times in 2 s at a Megahorde.
DOING = {
    "check_game_settings": "Checking the game's settings",
    "buy_tree": "Checking the Ascension Tree",
    "send_minions": "Checking the minions",
    "auto_upgrade": "Buying upgrades and equipment",
    "claim_quests": "Claiming quests",
    "ascend_bonus_sample": "Reading the ascension bonus",
    "auto_ascend": "Ascending",
    "circle_portals": "Taking a portal",
    "bonus_stage": f"Playing {MINIGAMES['Start of BonusStage']}",
    "chest_hunt": f"Playing {MINIGAMES['Chesthunt Started']}",
    "boss_knight": f"Playing {MINIGAMES['Start of BossFight Knight']}",
    "boss_victor": f"Playing {MINIGAMES['Start of BossFight Victor']}",
    "ascending_heights": f"Playing {MINIGAMES['Start of Ascending Heights']}",
}
# Shown as problems when they carry one of these fields: "Sync timeout: BonusStage2-s1".
DETAIL_FIELDS = ("where", "node", "reason", "setting")


@dataclass
class Session:
    state: str = "stopped"  # "stopped" | "running" | "paused" | "game lost"
    detail: str = ""  # why it is paused
    doing: str = ""  # the routine running now, as DOING names it
    started_ts: float | None = None
    upgrades: int = 0
    equipment: int = 0
    ascensions: int = 0
    last_bonus: float | None = None
    estimate: str = ""  # the latest "Ascension estimate" line, until the next ascension
    tree_nodes: int = 0
    minigames: int = 0
    boxes: int = 0
    quests: int = 0
    problems: int = 0
    nodes_bought: set[str] = field(default_factory=set)  # the names behind `tree_nodes`


def apply(session: Session, record: dict) -> None:
    """Fold one event into the session."""
    name = record.get("event", "")
    if name == "Bot started":
        fresh = Session()  # a new run: counters start again
        for f in fields(Session):
            setattr(session, f.name, getattr(fresh, f.name))
        session.state, session.started_ts = "running", record.get("ts")
    elif name.startswith("Paused: "):
        session.state, session.detail = "paused", name.removeprefix("Paused: ")
    elif name == "Game unavailable":
        session.state, session.detail = "paused", record.get("reason", "")
    elif name in ("Resumed", "Game window found"):
        session.state, session.detail = "running", ""
    elif name == "Game window lost":
        session.state, session.detail = "game lost", ""
    elif name in ("Bot stopped", "Bot stopped after repeated errors"):
        session.state, session.detail, session.doing = "stopped", "", ""
    elif name == "routine_start":
        session.doing = DOING.get(record.get("name", ""), "")
    elif name in ("routine_end", "routine_abort", "tick_crash"):  # a routine that crashes logs no end
        session.doing = ""
    elif name == "AutoUpgrade Done":
        session.upgrades += record.get("upgrades", 0)
        session.equipment += record.get("equipment", 0)
    elif name == "Ascended":
        session.ascensions += 1
        session.estimate = ""
    elif name == "Ascension estimate":
        session.estimate = record.get("text", "")
    elif name == "Ascend bonus":
        session.last_bonus = record.get("percent")
    elif name == "Tree node bought":
        session.tree_nodes += 1
        session.nodes_bought.add(record.get("node", ""))
    elif name in MINIGAMES:
        session.minigames += 1
    elif name == "Silver Box Collected":
        session.boxes += 1
    elif name == "Quest Claimed":
        session.quests += 1
    if name in ANOMALIES:
        session.problems += 1


class EventTail:
    """The records appended to the events file since the last `read_new` call."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.offset = 0  # bytes already consumed: always the end of a complete line

    def read_new(self) -> list[dict]:
        try:
            with self.path.open("rb") as f:
                if f.seek(0, 2) < self.offset:  # the file shrank: it was replaced, start over
                    self.offset = 0
                f.seek(self.offset)
                data = f.read()
        except FileNotFoundError:
            return []
        end = data.rfind(b"\n") + 1  # a partial last line waits for the next call
        self.offset += end
        records = []
        for line in data[:end].splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                records.append(record)
        return records
