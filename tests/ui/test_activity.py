"""The activity feed's texts (idle_runner/ui/activity.py)."""
import json
from pathlib import Path

import pytest

from idle_runner.activity import Session, apply
from idle_runner.ui.activity import describe, doing_text

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "events" / "2026-10-26.jsonl"
# Three real runs of the bot on 2026-10-26: lines 0-11 (02:03, one ascension, stopped), 12-23 (02:10, tree
# buys, stopped) and 24-42 (18:44, an ascension with a jewel offer, a bonus stage, still running).
RECORDS = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]


def test_texts() -> None:
    session = Session(last_bonus=10.1)
    for record, expected in [
        ({"event": "AutoUpgrade Done", "upgrades": 12, "equipment": 4}, ("buy", "Bought 12 upgrades and 4 equipment")),
        ({"event": "AutoUpgrade Done", "upgrades": 1, "equipment": 0}, ("buy", "Bought 1 upgrade")),
        ({"event": "AutoUpgrade Done", "upgrades": 0, "equipment": 9}, ("buy", "Bought 9 equipment")),
        ({"event": "Ascended"}, ("ascend", "Ascended (+10.1% bonus)")),
        ({"event": "Tree node bought", "node": "Legendary Belt"}, ("tree", "Tree: bought Legendary Belt")),
        ({"event": "Ascend bonus", "percent": 4.2}, ("ascend", "Bonus: +4.2%")),
        ({"event": "Paused: game not focused"}, ("state", "Paused: game not focused")),
        ({"event": "Resumed"}, ("state", "Resumed")),
        ({"event": "Bot started"}, ("state", "Bot started")),
        ({"event": "Bot stopped"}, ("state", "Bot stopped")),
        ({"event": "Start of BonusStage"}, ("minigame", "Bonus Stage started")),
        ({"event": "Chesthunt Started"}, ("minigame", "Chest Hunt started")),
        ({"event": "Silver Box Collected"}, ("box", "Silver Box collected")),
        ({"event": "Quest Claimed"}, ("quest", "Quest claimed")),
        ({"event": "Extra daily quests taken"}, ("quest", "Took 2 extra daily quests")),
        ({"event": "Minion claimed"}, ("buy", "A minion came back from its mission")),
        ({"event": "Minion sent", "cost": 150}, ("buy", "Sent a minion (150 SP)")),
        ({"event": "Minions daily bonus taken"}, ("buy", "Took the minions' Daily Bonus: 3 hours off every mission")),
        ({"event": "Minions daily bonus click had no effect"}, ("problem", "Minions daily bonus click had no effect")),
        ({"event": "Tree stopped", "node": "Map", "reason": "layout not found"},
         ("tree", "Tree stopped at Map: layout not found")),
        ({"event": "Minions SP not readable"}, ("problem", "Minions SP not readable")),
        ({"event": "Game setting wrong", "setting": "Rounded bulk buy", "should_be": "on"},
         ("problem", "Game setting wrong: Rounded bulk buy")),
        ({"event": "Sync timeout", "where": "BonusStage2-s1", "timeout_ms": 15000},
         ("problem", "Sync timeout: BonusStage2-s1")),
        ({"event": "Tree node not bought", "node": "Village Key"}, ("problem", "Tree node not bought: Village Key")),
        ({"event": "Ascend skipped", "reason": "ascend button not found"},
         ("problem", "Ascend skipped: ascend button not found")),
        ({"event": "Shop click retried", "target": "shop"}, ("problem", "Shop click retried")),
    ]:
        assert describe(record, session) == expected, record


def test_ascended_without_a_bonus_reading_is_plain() -> None:
    assert describe({"event": "Ascended"}) == ("ascend", "Ascended")
    assert describe({"event": "Ascended"}, Session()) == ("ascend", "Ascended")


@pytest.mark.parametrize("record", [
    {"event": "routine_start", "name": "auto_upgrade"}, {"event": "routine_end", "name": "auto_upgrade", "ms": 5},
    {"event": "routine_abort", "name": "auto_upgrade", "ms": 5}, {"event": "frame", "label": "x", "path": "p"},
    {"event": "MegaHorde Rage"}, {"event": "AutoUpgrade Active"}, {"event": "Claiming quest"},
    {"event": "AutoUpgrade Done", "upgrades": 0, "equipment": 0, "rounds": 0},
    {"event": "Something new"},
])
def test_noise_is_not_described(record: dict) -> None:
    assert describe(record) is None


def test_the_whole_fixture_is_described_without_errors() -> None:
    session = Session()
    texts = []
    for record in RECORDS:
        shown = describe(record, session)
        apply(session, record)
        if shown:
            texts.append(shown[1])
    assert "Ascended (+21.5% bonus)" in texts and "Bought 6 equipment" in texts
    assert sum(t.startswith("Tree: bought") for t in texts) == 4


def test_results_of_the_start_checks() -> None:
    for record, expected in [
        ({"event": "Game settings checked", "wrong": [], "missing": []}, ("state", "Game settings OK")),
        ({"event": "Game settings check skipped", "reason": "checked today"},
         ("state", "Game settings: already checked today")),
        ({"event": "Tree stopped", "node": "Safety First", "reason": "not enough SP"},
         ("tree", "Tree: next is Safety First, not enough SP")),
        ({"event": "Tree stopped", "node": "Safety First", "reason": "no modal"},
         ("tree", "Tree stopped at Safety First: no modal")),
        ({"event": "Minion not sent", "reason": "not enough SP", "cost": 150, "available": 20},
         ("buy", "Minions: not enough SP to send one (150 SP)")),
    ]:
        assert describe(record) == expected, record
    # A wrong or missing setting already shows as a problem of its own.
    assert describe({"event": "Game settings checked", "wrong": ["Rounded bulk buy"], "missing": []}) is None


@pytest.mark.parametrize(("routine", "doing"), [
    ("check_game_settings", "Checking the game's settings"), ("buy_tree", "Checking the Ascension Tree"),
    ("send_minions", "Checking the minions"), ("auto_upgrade", "Buying upgrades and equipment"), ("claim_quests", "Claiming quests"),
    ("ascend_bonus_sample", "Reading the ascension bonus"), ("auto_ascend", "Ascending"),
    ("circle_portals", "Taking a portal"), ("bonus_stage", "Playing Bonus Stage"),
    ("chest_hunt", "Playing Chest Hunt"), ("boss_knight", "Playing Knight boss fight"),
    ("boss_victor", "Playing Victor boss fight"), ("ascending_heights", "Playing Ascending Heights"),
    ("rage_when_horde", ""),  # 11 ms, ~45 times in 2 s at a Megahorde: it would only flicker
])
def test_the_dashboard_words_the_routine_running(routine: str, doing: str) -> None:
    assert doing_text(routine) == doing


def test_every_minigame_has_a_name() -> None:
    from idle_runner.activity import MINIGAMES
    from idle_runner.ui.activity import MINIGAME_NAMES

    assert sorted(set(MINIGAMES.values()) - set(MINIGAME_NAMES)) == []
