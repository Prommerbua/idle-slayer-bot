"""The bot<->UI interface (idle_runner/control.py): no window, no display."""
import ast
import json
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

import idle_runner.control as control_module
from idle_runner.activity import AscensionEstimate
from idle_runner.control import BotControl


def test_the_settings_load_from_the_config(tmp_path) -> None:
    config = tmp_path / "config.toml"
    config.write_text("[general]\nauto_buy_minutes = 4\n", encoding="utf-8")

    control = BotControl(config)

    assert control.settings.auto_buy_minutes == 4
    assert control.load_error == ""


def test_a_bad_config_gives_the_defaults_and_the_problem(tmp_path) -> None:
    config = tmp_path / "config.toml"
    config.write_text('[tree]\ntree_order = ["Moon Boots"]\n', encoding="utf-8")

    control = BotControl(config)

    assert control.settings.tree_order[0] == "Permanent Slayer"
    assert "Moon Boots" in control.load_error


def test_the_interface_loads_no_ui_toolkit() -> None:
    code = "import sys, idle_runner.control; print(sorted({'tkinter', 'PySide6'} & set(sys.modules)))"

    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout

    assert out.strip() == "[]"


PACKAGE = Path(control_module.__file__).parent
UI = PACKAGE / "ui"


def imports(path: Path) -> set[str]:
    """The modules a source file imports."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return found


def test_the_window_reaches_the_bot_only_through_the_interface() -> None:
    # Besides the interface, the window may use the package's names, the run model the interface reports with
    # (activity.py, toolkit-free) and its own modules, in every toolkit. Game data (the tree's nodes) comes
    # through the interface too.
    allowed = {"idle_runner", "idle_runner.control", "idle_runner.activity"}
    used = {(path.relative_to(UI).as_posix(), module) for path in UI.rglob("*.py") for module in imports(path)
            if module.startswith("idle_runner")}

    assert {(name, module) for name, module in used
            if module not in allowed and not module.startswith("idle_runner.ui")} == set()


def test_only_the_window_imports_pyside6() -> None:
    outside = [path for path in PACKAGE.rglob("*.py") if UI not in path.parents]

    assert [path.name for path in outside if any(module.split(".")[0] == "PySide6" for module in imports(path))] == []


def control_with(tmp_path, config_text: str = "") -> BotControl:
    config = tmp_path / "config.toml"
    config.write_text(config_text, encoding="utf-8")
    return BotControl(config)


def test_saving_settings_writes_the_config(tmp_path) -> None:
    control = control_with(tmp_path)

    assert control.save_settings(replace(control.settings, auto_buy_minutes=4.0)) == "saved"

    assert "auto_buy_minutes = 4.0" in control.config_path.read_text(encoding="utf-8")
    assert control.settings.auto_buy_minutes == 4.0


def test_saving_the_same_settings_leaves_the_file_alone(tmp_path) -> None:
    control = control_with(tmp_path)
    control.save_settings(control.settings)

    assert control.save_settings(control.settings) == "unchanged"


def test_invalid_settings_are_refused_and_not_written(tmp_path) -> None:
    control = control_with(tmp_path)

    with pytest.raises(ValueError, match="jump_interval_ms must be 0-300"):
        control.save_settings(replace(control.settings, jump_interval_ms=999))

    assert control.config_path.read_text(encoding="utf-8") == ""


def test_a_config_changed_outside_is_replaced_only_when_confirmed(tmp_path) -> None:
    control = control_with(tmp_path)
    control.config_path.write_text("[general]\nauto_buy_minutes = 2\n", encoding="utf-8")
    os.utime(control.config_path, (1, 1))  # another mtime than when it was loaded
    new = replace(control.settings, auto_buy_minutes=4.0)

    assert control.save_settings(new, replace_outside_changes=lambda: False) == "kept"
    assert "auto_buy_minutes = 2" in control.config_path.read_text(encoding="utf-8")
    assert control.save_settings(new, replace_outside_changes=lambda: True) == "saved"



def test_start_runs_the_bot_until_stop(tmp_path, fake_bot) -> None:
    control = control_with(tmp_path)
    assert not control.status().running

    control.start()

    args, kwargs = fake_bot.started[0]
    assert args[-4:] == ["run", "--config", str(control.config_path), "--stop-on-stdin-eof"]
    assert kwargs["stdin"] == subprocess.PIPE
    assert control.status().running

    control.stop()

    assert not control.status().running
    assert control.status().exit_code == 0


def write_events(path, *records) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.writelines(json.dumps(record) + "\n" for record in records)


def poll_until_output(control: BotControl, lines: int) -> control_module.Update:
    """The output arrives through a reader thread: poll until `lines` of it have."""
    output, events = [], []
    deadline = time.monotonic() + 5
    while len(output) < lines and time.monotonic() < deadline:
        update = control.poll()
        output += update.output
        events += update.events
    return control_module.Update(output, events)


def test_poll_brings_the_bot_s_output_and_events(tmp_path, fake_bot, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    events = tmp_path / "logs" / "events.jsonl"
    write_events(events, {"ts": 0.5, "event": "AutoUpgrade Done", "upgrades": 9})  # an earlier window's run
    control = control_with(tmp_path)
    fake_bot.output = ["Bot started\n", "\n"]
    control.start()
    write_events(events, {"ts": 1.0, "event": "Bot started"},
                 {"ts": 2.0, "event": "AutoUpgrade Done", "upgrades": 3, "equipment": 1},
                 {"ts": 3.0, "event": "Ascend bonus", "percent": 5.1}, {"ts": 4.0, "event": "Ascended"},
                 {"ts": 5.0, "event": "Ascend bonus", "percent": 0.2})

    update = poll_until_output(control, lines=2)

    assert update.output == ["Bot started", ""]
    assert [event.record["ts"] for event in update.events] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert update.events[3].run.last_bonus == 5.1  # the run as it stood after that event
    status = control.status()
    assert (status.run.state, status.run.upgrades, status.run.equipment) == ("running", 3, 1)
    assert status.run.last_bonus == 0.2
    assert status.last_output == "Bot started"  # an empty line keeps the last one


@pytest.mark.parametrize(("record", "with_home"), [
    ({"event": "Paused: paused with Home"}, True), ({"event": "Game unavailable", "reason": "paused with Home"}, True),
    ({"event": "Paused: game not focused"}, False)])
def test_the_status_tells_a_home_pause_from_other_pauses(tmp_path, fake_bot, monkeypatch, record, with_home) -> None:
    monkeypatch.chdir(tmp_path)
    control = control_with(tmp_path)
    control.start()
    write_events(tmp_path / "logs" / "events.jsonl", {"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, **record})

    control.poll()

    assert control.status().run.state == "paused"
    assert control.status().paused_with_home is with_home


def test_the_status_carries_the_ascension_estimate(tmp_path, fake_bot, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    control = control_with(tmp_path)
    control.start()
    write_events(tmp_path / "logs" / "events.jsonl", {"ts": 1.0, "event": "Bot started"},
                 {"ts": 2.0, "event": "Ascension estimate", "percent": 6.4, "target": 10, "rate": 0.18, "minutes": 20.6, "eta": "15:25"})

    control.poll()

    assert control.status().run.estimate == AscensionEstimate(6.4, 10, 0.18, 20.6, "15:25")


def test_settings_saved_while_running_wait_for_a_restart(tmp_path, fake_bot) -> None:
    control = control_with(tmp_path)
    control.start()
    assert not control.status().settings_changed

    control.save_settings(replace(control.settings, auto_buy_minutes=4.0))
    assert control.status().settings_changed

    control.restart()

    assert control.status().running and not control.status().settings_changed
    assert len(fake_bot.started) == 2


class FakeWindow:
    def __init__(self, name: str, size=(1280, 720)) -> None:
        self.name, self.size_ = name, size

    def find_window(self) -> None:
        pass

    def size(self) -> tuple[int, int]:
        return self.size_


def test_the_game_window_is_looked_for_while_the_bot_is_stopped(tmp_path, monkeypatch) -> None:
    control = control_with(tmp_path)
    assert control.status().game == control_module.GameWindow("looking")
    monkeypatch.setattr(control_module, "open_backend", lambda name: FakeWindow(name, (1024, 768)))

    control.poll()

    assert control.status().game == control_module.GameWindow("found", (1024, 768))
    assert not control.status().game.ok


def test_looking_for_the_game_window_never_raises(tmp_path, monkeypatch) -> None:
    def broken(name: str):
        raise RuntimeError("no display")

    monkeypatch.setattr(control_module, "open_backend", broken)
    control = control_with(tmp_path)

    control.poll()

    assert control.status().game == control_module.GameWindow("missing")


def test_a_running_bot_that_plays_has_found_the_game(tmp_path, fake_bot, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    control = control_with(tmp_path)
    control.start()
    write_events(tmp_path / "logs" / "events.jsonl", {"ts": 1.0, "event": "Bot started"})

    control.poll()

    assert control.status().game.ok


def test_events_follow_a_new_log_folder(tmp_path, fake_bot) -> None:
    control = control_with(tmp_path)
    control.start()
    moved = tmp_path / "elsewhere"
    control.save_settings(replace(control.settings, log_dir=str(moved)))
    write_events(moved / "events.jsonl", {"ts": 1.0, "event": "Bot started"})

    events = control.poll().events

    assert [event.record["event"] for event in events] == ["Bot started"]
    assert control.log_dir == moved


def test_a_marked_problem_is_kept_and_logged(tmp_path, fake_bot) -> None:
    control = control_with(tmp_path, f'[debug]\nlog_dir = "{(tmp_path / "logs").as_posix()}"\n')
    control.start()

    folder = control.mark_problem("magnet bought")

    assert tmp_path / "logs" in folder.parents
    assert [(e.record["event"], e.record["text"]) for e in control.poll().events] == [("User note", "magnet bought")]


def test_statistics_summarize_the_events(tmp_path) -> None:
    control = control_with(tmp_path, f'[debug]\nlog_dir = "{(tmp_path / "none").as_posix()}"\n')

    assert control.statistics() == [f"no events yet ({tmp_path / 'none' / 'events.jsonl'} not found)"]


def test_buy_now_asks_the_running_bot(tmp_path, fake_bot) -> None:
    control = control_with(tmp_path)
    assert not control.buy_now()  # no bot to ask

    control.start()

    assert control.buy_now()
    assert fake_bot.last.stdin.getvalue() == "buy-now\n"


def test_ascend_now_asks_the_running_bot(tmp_path, fake_bot) -> None:
    control = control_with(tmp_path)
    assert not control.ascend_now()  # no bot to ask

    control.start()

    assert control.ascend_now()
    assert fake_bot.last.stdin.getvalue() == "ascend-now\n"




def test_a_minion_s_portrait_is_found_beside_the_state(tmp_path) -> None:
    control = control_with(tmp_path)
    assert control.minion_portrait(10) is None

    (tmp_path / "minions").mkdir()
    (tmp_path / "minions" / "10.png").write_bytes(b"png")

    assert control.minion_portrait(10) == tmp_path / "minions" / "10.png"
def test_check_game_settings_asks_the_running_bot(tmp_path, fake_bot) -> None:
    control = control_with(tmp_path)
    control.start()

    assert control.check_game_settings() == "now"
    assert fake_bot.last.stdin.getvalue() == "check-settings\n"


def test_check_game_settings_with_the_bot_stopped_forgets_today_s_check(tmp_path) -> None:
    from idle_runner.state import load_state, update_state
    update_state(tmp_path / "state.json", settings_ok_date="2026-10-28", tree_bought=["Village Key"])
    control = control_with(tmp_path)

    assert control.check_game_settings() == "at next start"
    assert load_state(tmp_path / "state.json") == {"settings_ok_date": None, "tree_bought": ["Village Key"]}
