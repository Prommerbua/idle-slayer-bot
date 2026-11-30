import sys

from idle_runner.game import Pause
from idle_runner.hotkey import KeyWatcher, watch_home


def test_each_press_of_the_key_fires_once_however_long_it_is_held() -> None:
    states = iter([False, True, True, True, False, False, True, False])
    presses = []
    watcher = KeyWatcher(lambda: next(states), lambda: presses.append(1))
    for _ in range(8):
        watcher.poll()

    assert len(presses) == 2


def test_a_key_already_down_at_start_is_not_a_press() -> None:
    presses = []
    watcher = KeyWatcher(lambda: True, lambda: presses.append(1))
    watcher.poll()
    watcher.poll()

    assert presses == []


def test_home_toggles_the_pause() -> None:
    pause = Pause()
    down = [False]
    watcher = watch_home(pause, is_down=lambda: down[0], start=False)
    watcher.poll()
    down[0] = True
    watcher.poll()
    assert pause.paused

    down[0] = False
    watcher.poll()
    down[0] = True
    watcher.poll()
    assert not pause.paused


def test_the_watcher_thread_polls_until_stopped() -> None:
    pause = Pause()
    states = iter([False] + [True] * 10_000)
    watcher = watch_home(pause, is_down=lambda: next(states), interval_s=0.001)
    for _ in range(500):
        if pause.paused:
            break
        watcher.stopped.wait(0.01)
    watcher.stop()

    assert pause.paused and not watcher.thread.is_alive()


def test_without_a_key_reader_there_is_no_hotkey(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    assert watch_home(Pause()) is None
