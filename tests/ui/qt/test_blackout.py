"""The black screen, with a stand-in for the Windows calls (headless: see ../conftest.py)."""
from PySide6.QtGui import QGuiApplication

from idle_runner.ui.qt.blackout import VK_END, VK_ESCAPE, Blackout

GAME = 4242


class FakeApi:
    def __init__(self, excludes: bool = True) -> None:
        self.excludes = excludes
        self.excluded: list[int] = []
        self.activated: list[int] = []
        self.down: set[int] = set()
        self.front = GAME
        self.titles: list[str] = []

    def exclude_from_capture(self, hwnd: int) -> bool:
        self.excluded.append(hwnd)
        return self.excludes

    def key_down(self, vk: int) -> bool:
        return vk in self.down

    def find(self, title: str) -> int:
        self.titles.append(title)
        return GAME if title == "Idle Slayer" else 0

    def foreground(self) -> int:
        return self.front

    def activate(self, hwnd: int) -> None:
        self.activated.append(hwnd)


def blackout(api: FakeApi, title: str = "Idle Slayer") -> Blackout:
    return Blackout(lambda: title, api)


def press(b: Blackout, api: FakeApi, vk: int = VK_END) -> None:
    api.down = set()
    b.poll()
    api.down = {vk}
    b.poll()
    api.down = set()
    b.poll()


def test_show_covers_every_screen_and_brings_the_game_forward(qtbot) -> None:
    api = FakeApi()
    b = blackout(api)

    assert b.show()

    assert len(b.covers) == len(QGuiApplication.screens())
    assert api.excluded == [int(c.winId()) for c in b.covers]
    assert api.activated == [GAME]
    assert b.hint_timer.isActive()
    b.stop()


def test_show_leaves_no_covers_where_windows_cannot_hide_them_from_the_bot(qtbot) -> None:
    api = FakeApi(excludes=False)
    b = blackout(api)

    assert not b.show()

    assert not b.active
    assert api.activated == []


def test_end_turns_the_black_screen_off(qtbot) -> None:
    api = FakeApi()
    b = blackout(api)
    b.show()

    press(b, api)

    assert not b.active


def test_escape_turns_the_black_screen_off_but_never_on(qtbot) -> None:
    api = FakeApi()
    b = blackout(api)

    press(b, api, VK_ESCAPE)
    assert not b.active

    b.show()
    press(b, api, VK_ESCAPE)
    assert not b.active


def test_end_turns_it_on_only_while_the_game_is_in_front(qtbot) -> None:
    api = FakeApi()
    api.front = 7
    b = blackout(api)

    press(b, api)
    assert not b.active

    api.front = GAME
    press(b, api)
    assert b.active
    b.stop()


def test_end_held_when_watching_starts_is_no_press(qtbot) -> None:
    api = FakeApi()
    api.down = {VK_END, VK_ESCAPE}
    b = blackout(api)

    b.poll()

    assert not b.active


def test_the_hint_goes_after_a_while(qtbot) -> None:
    api = FakeApi()
    b = blackout(api)
    b.show()
    assert all(c.hint for c in b.covers)

    b.hide_hint()

    assert not any(c.hint for c in b.covers)
    b.stop()


def test_the_game_is_found_by_the_configured_window_name(qtbot) -> None:
    api = FakeApi()
    b = blackout(api, "Some other title")

    assert b.show()

    assert api.titles == ["Some other title"]
    assert api.activated == []
    b.stop()
