"""The main window: a sidebar of pages, and a timer that polls the bot and hands what it finds to every page."""
from collections.abc import Callable

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QMainWindow, QMessageBox, QStackedWidget, QWidget

from idle_runner import NAME
from idle_runner.control import BotControl
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.activity_page import ActivityPage
from idle_runner.ui.qt.dashboard import DashboardPage
from idle_runner.ui.qt.page import Page
from idle_runner.ui.qt.settings_page import SettingsPage
from idle_runner.ui.qt.tree_page import TreePage

POLL_MS = 250


class MainWindow(QMainWindow):
    def __init__(self, control: BotControl, confirm: Callable[[str], bool] | None = None) -> None:
        """`confirm(question)`: ask the user yes or no (a message box unless given)."""
        super().__init__()
        self.control = control
        self.confirm = confirm or self.ask
        self.setWindowTitle(NAME)
        self.resize(1060, 700)
        self.nav = QListWidget()
        self.nav.setFixedWidth(200)
        self.stack = QStackedWidget()
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        body = QWidget()
        layout = QHBoxLayout(body)
        layout.addWidget(self.nav)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(body)
        self.pages: dict[str, Page] = {}

        self.dashboard = self.add_page(DashboardPage(control, self.refresh))
        self.tree = self.add_page(TreePage(control, lambda question: self.confirm(question)))
        self.activity = self.add_page(ActivityPage())
        self.settings_page = self.add_page(SettingsPage(control, lambda question: self.confirm(question)))
        self.show_page(SettingsPage.name if control.load_error else DashboardPage.name)
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)

    def add_page[P: Page](self, page: P) -> P:
        """List `page` in the sidebar, after the pages added before it."""
        self.pages[page.name] = page
        self.nav.addItem(t(page.name))
        self.stack.addWidget(page)
        return page

    def show_page(self, name: str) -> None:
        self.nav.setCurrentRow(list(self.pages).index(name))

    def current_page(self) -> str:
        return list(self.pages)[self.stack.currentIndex()]

    def poll(self) -> None:
        """What the bot did since the last poll, to every page."""
        update = self.control.poll()
        for page in self.pages.values():
            page.take(update)
        self.refresh()

    def refresh(self) -> None:
        status = self.control.status()
        for page in self.pages.values():
            page.refresh(status)

    def ask(self, question: str) -> bool:
        return QMessageBox.question(self, NAME, question) == QMessageBox.StandardButton.Yes

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt's name)
        if self.control.status().running:
            if not self.confirm(t("Stop the bot and quit?")):
                event.ignore()
                return
            self.control.stop_and_wait()
        self.timer.stop()
        for page in self.pages.values():
            page.closing()
        event.accept()
