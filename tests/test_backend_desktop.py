"""The platform backend against a real window with real input: a Qt window stands in for the game.

Opt-in (`pytest -m desktop`): it moves the mouse and presses keys on this desktop. CI runs it on Windows,
the only place the Win32 backend can run; on Linux run it only when nothing else needs the keyboard.
"""
import sys
import time

import pytest

from idle_runner.game import open_backend

pytestmark = pytest.mark.desktop
TITLE = "Idle Slayer Bot backend test"  # never the game's title: no input can reach the game


@pytest.fixture
def app(monkeypatch):
    """A QApplication on the real screen (the window tests' offscreen platform shows nothing to grab)."""
    from PySide6.QtWidgets import QApplication

    if QApplication.instance() is not None:
        if QApplication.platformName() == "offscreen":
            pytest.skip("Qt already runs offscreen in this session: run `pytest -m desktop` on its own")
        return QApplication.instance()
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.setenv("QT_ENABLE_HIGHDPI_SCALING", "0")  # sizes in screen pixels, as the backend measures them
    return QApplication(sys.argv[:1])


def pump(app, until, seconds: float = 2) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.processEvents()
        if until():
            return True
        time.sleep(0.02)
    return False


def test_the_backend_finds_reads_and_drives_a_window(app) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPainter
    from PySide6.QtWidgets import QWidget

    seen: list[str] = []

    class Target(QWidget):
        """Purple left half, green right half; records clicks, Up and the wheel."""

        def paintEvent(self, event) -> None:  # noqa: N802 (Qt's name)
            painter = QPainter(self)
            painter.fillRect(0, 0, 200, 300, QColor("#830399"))
            painter.fillRect(200, 0, 200, 300, QColor("#11A622"))

        def mousePressEvent(self, event) -> None:  # noqa: N802
            if event.button() == Qt.MouseButton.LeftButton:
                seen.append("click")

        def keyPressEvent(self, event) -> None:  # noqa: N802
            if event.key() == Qt.Key.Key_Up:
                seen.append("Up")

        def wheelEvent(self, event) -> None:  # noqa: N802
            seen.append("wheel")

    window = Target()
    window.setWindowTitle(TITLE)
    window.setFixedSize(400, 300)
    window.move(100, 100)  # CI screens are 1024x768
    window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
    try:
        window.show()
        window.raise_()
        window.activateWindow()
        pump(app, window.isVisible, 2)
        backend = open_backend(TITLE)

        assert backend.size() == (400, 300)
        assert pump(app, backend.is_active), "the test window never became the foreground window"
        # Foreground isn't on screen yet (Windows fades new windows in), and grab reads the screen.
        def pixel(x: int, y: int) -> list[int]:
            return backend.grab(x, y, 1, 1)[0, 0].tolist()

        assert pump(app, lambda: pixel(10, 10) == [0x83, 0x03, 0x99]), pixel(10, 10)
        assert pixel(300, 10) == [0x11, 0xA6, 0x22]

        backend.move(50, 50)
        backend.button(1, True)
        backend.button(1, False)
        backend.key("Up", True)
        backend.key("Up", False)
        backend.button(4, True)
        backend.button(4, False)

        assert pump(app, lambda: {"click", "Up", "wheel"} <= set(seen)), seen
    finally:
        window.close()
