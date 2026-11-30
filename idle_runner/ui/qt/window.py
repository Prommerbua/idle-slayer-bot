"""The main window: a sidebar of pages (with the version, an available update and the support button), and a timer
that polls the bot and hands what it finds to every page."""
import threading
import webbrowser
from collections.abc import Callable

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from idle_runner import DONATE_URL, NAME, REPO, __version__
from idle_runner.control import BotControl
from idle_runner.ui.feed import Feed
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.activity_page import ActivityPage
from idle_runner.ui.qt.dashboard import DashboardPage
from idle_runner.ui.qt.help_page import HelpPage
from idle_runner.ui.qt.page import Page
from idle_runner.ui.qt.settings_page import SettingsPage
from idle_runner.ui.qt.style import style_sheet
from idle_runner.ui.qt.tree_page import TreePage
from idle_runner.ui.theme import ASSETS
from idle_runner.ui.updates import latest_tag, newer

POLL_MS = 250


class MainWindow(QMainWindow):
    def __init__(self, control: BotControl, confirm: Callable[[str], bool] | None = None) -> None:
        """`confirm(question)`: ask the user yes or no (a message box unless given)."""
        super().__init__()
        self.control = control
        self.confirm = confirm or self.ask
        self.update_tag: str | None = None  # set by the update check's thread, shown by poll()
        self.setWindowTitle(NAME)
        self.setStyleSheet(style_sheet())
        self.resize(1060, 700)
        self.setMinimumSize(900, 600)
        self.nav = QListWidget()
        self.stack = QStackedWidget()
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        body = QWidget()
        layout = QHBoxLayout(body)
        layout.addWidget(self.sidebar())
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(body)
        self.pages: dict[str, Page] = {}
        self.feed = Feed()

        self.dashboard = self.add_page(DashboardPage(control, self.feed, self.refresh, self.ready_to_start))
        self.settings_page = self.add_page(SettingsPage(control, lambda question: self.confirm(question)))
        self.tree = self.add_page(TreePage(control, lambda question: self.confirm(question)))
        self.activity = self.add_page(ActivityPage(control, self.feed))
        self.help = self.add_page(HelpPage())
        threading.Thread(target=self.check_for_update, daemon=True).start()
        self.show_page(SettingsPage.name if control.load_error else DashboardPage.name)
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)

    def sidebar(self) -> QWidget:
        """The logo, the pages, and at the bottom the support button, an available update and the version."""
        side = QWidget()
        side.setFixedWidth(220)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(0, 8, 0, 8)
        logo = QLabel()
        pixmap = QPixmap(str(ASSETS / "logo.png"))
        if pixmap.isNull():
            logo.setText(NAME)
        else:
            logo.setPixmap(pixmap.scaledToWidth(200))
        layout.addWidget(logo)
        layout.addWidget(self.nav, 1)
        self.support_button: QPushButton | None = None
        if DONATE_URL:
            self.support_button = QPushButton(t("Support Idle Slayer Bot"))
            self.support_button.setObjectName("support")
            self.support_button.clicked.connect(lambda: webbrowser.open(DONATE_URL))
            layout.addWidget(self.support_button)
        self.update_button = QPushButton()
        self.update_button.setObjectName("link")
        self.update_button.clicked.connect(lambda: webbrowser.open(f"https://github.com/{REPO}/releases"))
        self.update_button.hide()
        layout.addWidget(self.update_button)
        self.version_label = QLabel(t("Version {version}", version=__version__))
        self.version_label.setObjectName("muted")
        layout.addWidget(self.version_label)
        return side

    def check_for_update(self) -> None:
        """In a thread: no Qt calls here (widgets belong to the main thread); poll() shows what it finds."""
        tag = latest_tag()
        if tag and newer(__version__, tag):
            self.update_tag = tag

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
        """What the bot did since the last poll: into the feed, then every page refreshes."""
        self.feed.take(self.control.poll())
        if self.update_tag and self.update_button.isHidden():
            self.update_button.setText(t("Version {version} is available", version=self.update_tag.lstrip("v")))
            self.update_button.show()
        self.refresh()

    def refresh(self) -> None:
        status = self.control.status()
        for page in self.pages.values():
            page.refresh(status)

    def ready_to_start(self) -> bool:
        """A setting still waiting to be saved is saved first: the bot starts with what the Settings page shows.
        If it can't be saved, the Settings page says why and the bot waits."""
        if self.settings_page.pending and not self.settings_page.save():
            self.show_page(SettingsPage.name)
            return False
        return True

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
