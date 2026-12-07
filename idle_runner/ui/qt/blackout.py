"""Black screen: every monitor goes black while the game and the bot carry on underneath (Windows only).

The user's monitors drop out of Windows when switched off, which moves the game, and Windows never puts them to
sleep while the bot keeps the PC busy (2026-12-05). So the window covers each screen with a black window instead:
- always on top, never activated and see-through for the mouse, so the game stays the foreground window and the
  bot's keys and clicks still reach it; WindowFromPoint skips it too (it's disabled), so the bot's "covered" check
  still finds the game;
- left out of screen captures (SetWindowDisplayAffinity WDA_EXCLUDEFROMCAPTURE, Windows 10 2004 and later), so the
  bot, which reads the game from the screen, sees through it.
Measured on the user's PC (2026-12-05, two monitors): a capture under the covers matched one taken before them, and
WindowFromPoint returned the window below.

The game is brought to the front when the screens go black (the window's button leaves the bot's own window in
front, and the bot pauses while the game isn't). End or Escape turns the black screen off from anywhere, and End
turns it on while the game is in front (only then: End in other programs does nothing). The keys are polled with
GetAsyncKeyState, like the Home hotkey, so no program loses them (Escape reaches the game too). For the first HINT_MS
each screen says so.
"""
import sys
from collections.abc import Callable

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from idle_runner.ui.i18n import t

WDA_EXCLUDEFROMCAPTURE = 0x11
VK_END = 0x23
VK_ESCAPE = 0x1B
POLL_MS = 50
HINT_MS = 6000


class WindowsApi:
    """The few Windows calls the black screen needs (tests use a stand-in)."""

    def __init__(self) -> None:
        import ctypes
        self.ctypes = ctypes
        self.user32 = ctypes.windll.user32

    def exclude_from_capture(self, hwnd: int) -> bool:
        """Leave the window out of screen captures; False where Windows can't (before Windows 10 2004)."""
        handle = self.ctypes.c_void_p(hwnd)
        if not self.user32.SetWindowDisplayAffinity(handle, WDA_EXCLUDEFROMCAPTURE):
            return False
        self.user32.EnableWindow(handle, False)  # WindowFromPoint never returns a disabled window
        return True

    def key_down(self, vk: int) -> bool:
        return bool(self.user32.GetAsyncKeyState(vk) & 0x8000)

    def find(self, title: str) -> int:
        return self.user32.FindWindowW(None, title) or 0

    def foreground(self) -> int:
        return self.user32.GetForegroundWindow() or 0

    def activate(self, hwnd: int) -> None:
        self.user32.SetForegroundWindow(self.ctypes.c_void_p(hwnd))


class Cover(QWidget):
    """One screen's black window."""

    def __init__(self, geometry: QRect) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setWindowTitle(t("Black screen"))
        self.setGeometry(geometry)
        self.hint = True

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 (Qt's name)
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#000000"))
        if self.hint:
            font = QFont()
            font.setPixelSize(22)
            p.setFont(font)
            p.setPen(QColor("#7F849C"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       t("The game and the bot keep running.\nPress End or Esc to turn the screens back on."))
        p.end()


class Blackout:
    """The black windows over every screen, and the keys that turn them on (End) and off (End or Escape)."""

    def __init__(self, game_title: Callable[[], str], api: WindowsApi | None = None) -> None:
        self.game_title = game_title
        self._api = api
        self.covers: list[Cover] = []
        self.timer = QTimer()
        self.timer.timeout.connect(self.poll)
        self.hint_timer = QTimer()
        self.hint_timer.setSingleShot(True)
        self.hint_timer.timeout.connect(self.hide_hint)
        self._was_down: dict[int, bool] = {}  # unknown until the first poll: a key held at start is no press

    @property
    def api(self) -> WindowsApi:
        if self._api is None:
            self._api = WindowsApi()
        return self._api

    @property
    def active(self) -> bool:
        return bool(self.covers)

    def watch(self) -> None:
        """Start listening for End and Escape (Windows only)."""
        if sys.platform == "win32" or self._api is not None:
            self.timer.start(POLL_MS)

    def show(self) -> bool:
        """Black out every screen and bring the game to the front; False (nothing shown) if Windows can't leave the
        covers out of the bot's view."""
        if self.covers:
            return True
        for screen in QGuiApplication.screens():
            cover = Cover(screen.geometry())
            cover.show()
            self.covers.append(cover)
            if not self.api.exclude_from_capture(int(cover.winId())):
                self.hide()
                return False
        game = self.api.find(self.game_title())
        if game:
            self.api.activate(game)
        self.hint_timer.start(HINT_MS)
        return True

    def hide(self) -> None:
        self.hint_timer.stop()
        for cover in self.covers:
            cover.close()
            cover.deleteLater()
        self.covers = []

    def hide_hint(self) -> None:
        for cover in self.covers:
            cover.hint = False
            cover.update()

    def pressed(self, vk: int) -> bool:
        down = self.api.key_down(vk)
        was = self._was_down.get(vk)
        self._was_down[vk] = down
        return down and was is False

    def poll(self) -> None:
        end, escape = self.pressed(VK_END), self.pressed(VK_ESCAPE)
        if self.active:
            if end or escape:
                self.hide()
        elif end:
            game = self.api.find(self.game_title())
            if game and self.api.foreground() == game:
                self.show()

    def stop(self) -> None:
        self.timer.stop()
        self.hide()
