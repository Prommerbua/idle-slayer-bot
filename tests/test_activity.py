"""The run as its events tell it (idle_runner/activity.py): no window."""
import json
from pathlib import Path

import pytest

from idle_runner.activity import AscensionEstimate, EventTail, Session, apply

FIXTURE = Path(__file__).resolve().parents[0] / "fixtures" / "events" / "2026-10-26.jsonl"
# Three real runs of the bot on 2026-10-26: lines 0-11 (02:03, one ascension, stopped), 12-23 (02:10, tree
# buys, stopped) and 24-42 (18:44, an ascension with a jewel offer, a bonus stage, still running).
RECORDS = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]


def replay(records: list[dict]) -> Session:
    session = Session()
    for record in records:
        apply(session, record)
    return session


def counters(s: Session) -> tuple:
    return (s.upgrades, s.equipment, s.ascensions, s.last_bonus, s.tree_nodes, s.minigames, s.boxes, s.quests,
            s.problems)


def test_first_run_of_the_fixture() -> None:
    s = replay(RECORDS[:12])
    # problems: "AutoUpgrade shop not open"
    assert counters(s) == (1, 5, 1, 10.2, 0, 0, 0, 0, 1)
    assert s.state == "stopped" and s.started_ts == RECORDS[0]["ts"]


def test_second_run_buys_tree_nodes() -> None:
    s = replay(RECORDS[12:24])
    # problems: "Tree node not bought"
    assert counters(s) == (7, 22, 0, 1.9, 4, 0, 0, 0, 1)
    assert s.nodes_bought == {"Idle Earrings I", "Idle Earrings II", "Blessing of Cronus", "Portals"}


def test_whole_fixture_is_the_last_run_because_bot_started_resets() -> None:
    s = replay(RECORDS)
    # problems: "Shop tab not shown", two "Sync timeout" and the jewel offer (an anomaly since B2)
    assert counters(s) == (0, 6, 1, 21.5, 0, 1, 1, 1, 4)
    assert (s.state, s.detail, s.nodes_bought) == ("running", "", set())


def test_state_changes() -> None:
    s = Session()
    for record, state, detail in [
        ({"event": "Bot started", "ts": 5.0}, "running", ""),
        ({"event": "Paused: game not focused"}, "paused", "game not focused"),
        ({"event": "Resumed"}, "running", ""),
        ({"event": "Game unavailable", "reason": "the game window is not focused"}, "paused",
         "the game window is not focused"),
        ({"event": "Resumed"}, "running", ""),
        ({"event": "Game window lost"}, "game lost", ""),
        ({"event": "Game window found"}, "running", ""),
        ({"event": "Bot stopped after repeated errors"}, "stopped", ""),
    ]:
        apply(s, record)
        assert (s.state, s.detail) == (state, detail), record
    assert s.problems == 2  # "Game window lost" and "Bot stopped after repeated errors"


def test_the_ascension_estimate_is_kept_until_the_next_ascension() -> None:
    s = Session()
    apply(s, {"event": "Ascension estimate", "percent": 6.4, "target": 10, "rate": 0.18, "minutes": 20.6,
              "eta": "15:25"})
    assert s.estimate == AscensionEstimate(percent=6.4, target=10, rate=0.18, minutes=20.6, eta="15:25")

    apply(s, {"event": "Ascended"})
    assert s.estimate is None


def test_an_ascension_estimate_without_numbers_yet_keeps_them_empty() -> None:
    s = Session()
    apply(s, {"event": "Ascension estimate", "percent": 4.6, "target": None, "rate": None, "minutes": None,
              "eta": None})
    assert s.estimate == AscensionEstimate(percent=4.6, target=None, rate=None, minutes=None, eta=None)


def test_every_minigame_start_counts() -> None:
    s = Session()
    for name in ["Start of BonusStage", "Chesthunt Started", "Start of BossFight Victor",
                 "Start of Ascending Heights", "Start of BossFight Knight"]:
        apply(s, {"event": name})
    assert s.minigames == 5




def test_the_missions_out_are_the_last_reported_list() -> None:
    from idle_runner.activity import MinionMission
    session = Session()
    apply(session, {"event": "Minion missions", "missions": [{"minion": "White Knight", "cost": 10, "ends_ts": 100.0},
                                                              {"minion": "Dark Wizard", "cost": 150, "ends_ts": 200.0}]})
    assert session.missions == [MinionMission("White Knight", 10, 100.0), MinionMission("Dark Wizard", 150, 200.0)]

    apply(session, {"event": "Minion missions", "missions": []})
    assert session.missions == []
def test_tail_reads_only_new_lines(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    tail = EventTail(path)
    assert tail.read_new() == []  # no file yet
    path.write_text('{"event": "a"}\n', encoding="utf-8")
    assert tail.read_new() == [{"event": "a"}]
    assert tail.read_new() == []
    with path.open("a", encoding="utf-8") as f:
        f.write('{"event": "b"}\n{"event": "c"}\n')
    assert [r["event"] for r in tail.read_new()] == ["b", "c"]


def test_tail_waits_for_the_end_of_a_partial_line(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    tail = EventTail(path)
    with path.open("a", encoding="utf-8") as f:
        f.write('{"event": "a"}\n{"event": "b')
    assert [r["event"] for r in tail.read_new()] == ["a"]
    with path.open("a", encoding="utf-8") as f:
        f.write('"}\n')
    assert tail.read_new() == [{"event": "b"}]
    assert tail.read_new() == []


def test_tail_starts_over_after_truncation(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text('{"event": "old one"}\n{"event": "old two"}\n', encoding="utf-8")
    tail = EventTail(path)
    tail.read_new()
    path.write_text('{"event": "new"}\n', encoding="utf-8")
    assert tail.read_new() == [{"event": "new"}]


def test_tail_skips_lines_that_are_not_json_objects(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text('{"event": "a"}\nnot json\n[1, 2]\n\n{"event": "b"}\n', encoding="utf-8")
    assert [r["event"] for r in EventTail(path).read_new()] == ["a", "b"]


def test_the_routine_running_is_what_the_bot_is_doing() -> None:
    s = Session()
    apply(s, {"event": "routine_start", "name": "buy_tree"})
    assert s.doing == "buy_tree"  # Game.routine's name: the window words it


@pytest.mark.parametrize("end", [{"event": "routine_end", "name": "buy_tree", "ms": 5},
                                 {"event": "routine_abort", "name": "buy_tree", "ms": 5},
                                 {"event": "tick_crash", "in_a_row": 1}, {"event": "Bot stopped"},
                                 {"event": "Bot started"}])
def test_the_bot_is_doing_nothing_once_the_routine_ends(end: dict) -> None:
    s = Session()
    apply(s, {"event": "routine_start", "name": "buy_tree"})
    apply(s, end)
    assert s.doing == ""