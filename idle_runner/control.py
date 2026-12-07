"""The bot<->UI interface (ADR 0001): the one place a window reaches the bot through. No UI toolkit here.

A window makes one `BotControl` for its config file and drives it from its own timer:

    control = BotControl(Path("config.toml"))
    control.start()                       # start / stop / restart / stop_and_wait
    every ~250 ms:
        update = control.poll()           # what happened since the last poll
        for line in update.output: ...    # the bot's console lines ("Bot output")
        for event in update.events: ...   # event.record: one line of events.jsonl, event.run: the run after it
        status = control.status()         # what to show now
    control.buy_now()                     # commands to the running bot
    control.save_settings(new_settings)   # settings: control.settings, control.load_error

The pieces:
- Start/stop: the bot runs as a child process (`run --stop-on-stdin-eof`). Closing its stdin stops it like
  Ctrl+C; it also stops if the window dies.
- Commands: lines on the bot's stdin (process.stop_on_stdin_eof): "buy-now", "ascend-now", "check-settings".
- Events: the bot's `logs/events.jsonl` (log.event), read from where it ended when this window opened, and its
  console output.
- Status: `Status`, a snapshot. What the run is doing comes from the events, folded into `Session` by
  `activity.apply`. A new thing the bot reports (pause state, ascension estimate, ...) is
  an event plus a `Session` field and a branch in `apply`; it then reaches every window through `Status.run`
  and `Event.run`.
- Settings: `config.toml`, validated as the bot validates it, saved only when changed. For `tree_order`: every
  Ascension Tree node (`NODES`, name -> node with its cost) and the bot's default order (`RECOMMENDED_ORDER`).

Texts for people are the window's job: this module returns states and records, not sentences.
"""
import copy
import os
import queue
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from idle_runner.blackbox import mark
from idle_runner.config import Settings, check_ranges, dump_settings, load_settings
from idle_runner.game import PAUSED_REASON, open_backend
from idle_runner.log import setup_logging
from idle_runner.process import self_command
from idle_runner.state import minion_portraits, state_path, update_state
from idle_runner.stats import summarize
from idle_runner.activity import EventTail, Session, apply
from idle_runner.tree_nodes import NODES, RECOMMENDED_ORDER  # noqa: F401 (part of the interface: tree_order)

GAME_SIZE = (1280, 720)  # the only window size the bot plays at
PROBE_SECONDS = 2  # how often `poll` looks for the game window while the bot is stopped


@dataclass(frozen=True)
class GameWindow:
    """The game's window as last seen. "looking": not looked for yet; "missing": Idle Slayer isn't running."""
    state: Literal["looking", "missing", "found"]
    size: tuple[int, int] | None = None  # (width, height) when found

    @property
    def ok(self) -> bool:
        """Found at the size the bot plays at."""
        return self.state == "found" and self.size == GAME_SIZE


@dataclass(frozen=True)
class Status:
    """What a window shows of the bot, as of the last `poll`."""
    running: bool  # the bot process is alive (it may be paused: see run.state)
    exit_code: int | None  # how the last bot process ended; None while running or before the first start
    last_output: str  # the bot's last non-empty console line: why it stopped, when exit_code isn't 0
    run: Session  # the run as its events tell it: state ("running", "paused", ...), what it is doing, counters
    settings_changed: bool  # saved settings differ from those the running bot started with: restart to use them
    game: GameWindow

    @property
    def paused_with_home(self) -> bool:
        """Paused by the Home hotkey (Home resumes it), not by the game losing focus (clicking it resumes it)."""
        return self.run.state == "paused" and self.run.detail == PAUSED_REASON


@dataclass(frozen=True)
class Event:
    """One record from events.jsonl ({"ts", "event", ...}), with the run as it stood right after it."""
    record: dict
    run: Session


@dataclass(frozen=True)
class Update:
    """What happened since the last `poll`, oldest first."""
    output: list[str] = field(default_factory=list)  # the bot's console lines
    events: list[Event] = field(default_factory=list)


class BotControl:
    """The bot, its settings and its events, for one config file. Call it from one thread (the UI's)."""

    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path
        self.settings = Settings()  # as saved; the defaults when the file is missing or broken
        self.load_error = ""  # why config.toml couldn't be read (the defaults are used then); "" when it could
        try:
            if config_path.exists():
                self.settings = load_settings(config_path)
        except ValueError as exc:  # also covers a TOML syntax error
            self.load_error = str(exc)
        self._saved_mtime = _mtime(config_path)
        self._bot = _BotProcess()
        self._started_settings: Settings | None = None
        self._last_output = ""
        self._run = Session()
        self._tail = EventTail(Path())
        self._follow_log_dir()
        self._probe = _GameProbe()
        self._game = GameWindow("looking")
        self._last_probe: float | None = None

    # --- start/stop ---
    def start(self) -> None:
        """Start the bot with the saved settings (save the form first)."""
        self._started_settings = self.settings
        self._last_output = ""
        self._bot.start(self.config_path)

    def stop(self) -> None:
        """Ask the bot to stop; it releases every held key first. `status().running` turns False once it has."""
        self._bot.stop()

    def stop_and_wait(self, seconds: float = 5) -> None:
        """Stop the bot and wait for it, killing it after `seconds`."""
        self._bot.stop_and_wait(seconds)

    def restart(self) -> None:
        """Stop the bot and start it again, with the settings saved since."""
        self.stop_and_wait()
        self.start()

    # --- commands to the running bot ---
    def buy_now(self) -> bool:
        """Visit the shop at the bot's next slow check, as its timer would. False: no bot is running."""
        return self._bot.send("buy-now")

    def ascend_now(self) -> bool:
        """Ascend at the bot's next slow check, even with auto ascend off (the window asks the user first).
        False: no bot is running."""
        return self._bot.send("ascend-now")

    def check_game_settings(self) -> Literal["now", "at next start"]:
        """Check the game's own settings again (the bot does it once a day): now if the bot runs, else at the
        next start."""
        if self._bot.send("check-settings"):
            return "now"
        update_state(state_path(self.config_path), settings_ok_date=None)
        return "at next start"

    # --- events and status ---
    def poll(self) -> Update:
        """Read what the bot printed and logged since the last call, and update `status()`."""
        update = Update()
        while not self._bot.lines.empty():
            line = self._bot.lines.get()
            self._last_output = line or self._last_output
            update.output.append(line)
        for record in self._tail.read_new():
            apply(self._run, record)
            update.events.append(Event(record, copy.deepcopy(self._run)))
        if not self._bot.running() and (self._last_probe is None
                                        or time.monotonic() - self._last_probe > PROBE_SECONDS):
            self._last_probe = time.monotonic()
            self._game = self._probe.look(self.settings.window_name)
        return update

    def status(self) -> Status:
        running = self._bot.running()
        game = GameWindow("found", GAME_SIZE) if running and self._run.state == "running" else self._game
        return Status(running=running, exit_code=self._bot.exit_code(), last_output=self._last_output,
                      run=copy.deepcopy(self._run),
                      settings_changed=running and self._started_settings not in (None, self.settings), game=game)

    # --- settings ---
    def save_settings(self, settings: Settings, replace_outside_changes: Callable[[], bool] = lambda: True
                      ) -> Literal["saved", "unchanged", "kept"]:
        """Write config.toml if `settings` differ from it. Raises ValueError for an invalid value. If the file
        changed outside this window since, it is replaced only if `replace_outside_changes()` says so ("kept")."""
        check_ranges(self.config_path, settings)
        if settings == self.settings and self.config_path.exists() and not self.load_error:
            return "unchanged"
        if _mtime(self.config_path) != self._saved_mtime and not replace_outside_changes():
            return "kept"
        self.config_path.write_text(dump_settings(settings), encoding="utf-8")
        self._saved_mtime, self.settings, self.load_error = _mtime(self.config_path), settings, ""
        self._follow_log_dir()
        return "saved"

    # --- logs ---
    @property
    def log_dir(self) -> Path:
        return Path(self.settings.log_dir)

    def mark_problem(self, text: str) -> Path:
        """The user saw a problem: keep the black box's last minutes and log the note. Returns the folder."""
        setup_logging(self.log_dir)
        return mark(self.log_dir, text)

    def minion_portrait(self, cost: int) -> Path | None:
        """The portrait of the minion whose mission costs `cost` SP, as the bot cut it from the game window when it
        sent that minion (the row's grey around it); None until then."""
        folder = minion_portraits(state_path(self.config_path))
        path = folder / f"{cost}.png" if folder else None
        return path if path is not None and path.exists() else None

    def statistics(self) -> list[str]:
        """A summary of every run in the events file, one line each."""
        return summarize(self.log_dir / "events.jsonl")

    def _follow_log_dir(self) -> None:
        path = self.log_dir / "events.jsonl"
        if path != self._tail.path:
            self._tail = EventTail(path)
            self._tail.offset = path.stat().st_size if path.exists() else 0  # this window's runs only


def _mtime(path: Path) -> float | None:
    return path.stat().st_mtime if path.exists() else None


class _BotProcess:
    """The bot as a child process, with its console output collected by a reader thread."""

    def __init__(self) -> None:
        self.process: subprocess.Popen[str] | None = None
        self.lines: queue.Queue[str] = queue.Queue()

    def start(self, config: Path) -> None:
        self.process = subprocess.Popen(
            self_command("run", "--config", str(config), "--stop-on-stdin-eof"),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # no console window on Windows
        threading.Thread(target=self._read, args=(self.process,), daemon=True).start()

    def _read(self, process: subprocess.Popen[str]) -> None:
        assert process.stdout is not None
        for line in process.stdout:
            self.lines.put(line.rstrip("\n"))

    def running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def exit_code(self) -> int | None:
        return None if self.process is None else self.process.poll()

    def send(self, command: str) -> bool:
        """Send the running bot a command line (process.stop_on_stdin_eof). False if there's no bot to hear it."""
        if not self.running() or not self.process or not self.process.stdin or self.process.stdin.closed:
            return False
        try:
            self.process.stdin.write(command + "\n")
            self.process.stdin.flush()
        except OSError:  # it has just stopped
            return False
        return True

    def stop(self) -> None:
        if self.running() and self.process and self.process.stdin and not self.process.stdin.closed:
            self.process.stdin.close()

    def stop_and_wait(self, seconds: float = 5) -> None:
        self.stop()
        if self.process is not None:
            try:
                self.process.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                self.process.kill()


class _GameProbe:
    """A read-only look at the game window: never sends input."""

    def __init__(self) -> None:
        self.backend = None

    def look(self, window_name: str) -> GameWindow:
        """Never raises."""
        try:
            if self.backend is None:
                self.backend = open_backend(window_name)
            else:
                self.backend.find_window()
            width, height = self.backend.size()
        except Exception:
            self.backend = None
            return GameWindow("missing")
        return GameWindow("found", (width, height))
