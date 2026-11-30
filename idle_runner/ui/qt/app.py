"""`python -m idle_runner` (or `gui`, or the exe): the window."""
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from idle_runner import NAME
from idle_runner.control import BotControl
from idle_runner.ui.i18n import set_language
from idle_runner.ui.qt.window import MainWindow

ICON = Path(__file__).parents[1] / "assets" / "icon.png"


def main(config_path: Path) -> int:
    """Open the window and return when it closes."""
    control = BotControl(config_path)
    set_language("auto" if control.load_error else control.settings.language)  # before any text is set
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(NAME)
    app.setWindowIcon(QIcon(str(ICON)))
    window = MainWindow(control)
    window.show()
    app.exec()
    return 0
