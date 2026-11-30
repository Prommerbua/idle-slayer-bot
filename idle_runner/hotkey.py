"""The Home hotkey that pauses and resumes the bot (Windows only; on Linux the bot runs without it).

The key's state is polled with GetAsyncKeyState rather than taken with RegisterHotKey: a registered hotkey would
swallow Home in every other window (an editor, a browser) for as long as the bot runs.
"""
import sys
import threading
from collections.abc import Callable

from idle_runner.game import Pause
from idle_runner.log import log

VK_HOME = 0x24
POLL_S = 0.05


class KeyWatcher:
    """Calls `on_press` once for each press of a key, read with `is_down` every `poll()`."""

    def __init__(self, is_down: Callable[[], bool], on_press: Callable[[], None]) -> None:
        self.is_down = is_down
        self.on_press = on_press
        self._was_down: bool | None = None  # unknown until the first poll: a key held at start is no press
        self.stopped = threading.Event()
        self.thread: threading.Thread | None = None

    def poll(self) -> None:
        down = self.is_down()
        if down and self._was_down is False:
            self.on_press()
        self._was_down = down

    def start(self, interval_s: float = POLL_S) -> None:
        self.thread = threading.Thread(target=self._loop, args=(interval_s,), name="hotkey", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stopped.set()
        if self.thread:
            self.thread.join(timeout=2)

    def _loop(self, interval_s: float) -> None:
        while not self.stopped.wait(interval_s):
            try:
                self.poll()
            except Exception:
                log.exception("hotkey watcher failed")


def home_is_down() -> bool:
    """Whether Home is held now, whichever window has the focus."""
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(VK_HOME) & 0x8000)


def watch_home(pause: Pause, is_down: Callable[[], bool] | None = None, start: bool = True,
               interval_s: float = POLL_S) -> KeyWatcher | None:
    """Toggle `pause` on every press of Home. None where there is no way to read the key (Linux)."""
    if is_down is None:
        if sys.platform != "win32":
            return None
        is_down = home_is_down

    def toggle() -> None:
        log.info("Home pressed: %s", "pausing" if pause.toggle() else "resuming")

    watcher = KeyWatcher(is_down, toggle)
    if start:
        watcher.start(interval_s)
    return watcher
