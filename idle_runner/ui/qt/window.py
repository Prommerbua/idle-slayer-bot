"""The main window: a rail of page icons (with compact mode, an available update, the support button and the
version), the pages, and a timer that polls the bot and hands what it finds to every page. Its colours follow the
system's light or dark mode (Catppuccin Latte or Mocha, ui/theme.py), also when that changes while it is open."""
import sys
import threading
import webbrowser
from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QGuiApplication, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from idle_runner import DONATE_URL, NAME, REPO, __version__
from idle_runner.control import BotControl
from idle_runner.ui.feed import Feed
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.activity_page import ActivityPage
from idle_runner.ui.qt.blackout import Blackout
from idle_runner.ui.qt.compact import CompactWindow
from idle_runner.ui.qt.dashboard import DashboardPage
from idle_runner.ui.qt.help_page import HelpPage
from idle_runner.ui.qt.icons import icon
from idle_runner.ui.qt.page import Page
from idle_runner.ui.qt.settings_page import SettingsPage
from idle_runner.ui.qt.style import style_sheet
from idle_runner.ui.qt.tree_page import TreePage
from idle_runner.ui.theme import ASSETS, palette, use
from idle_runner.ui.updates import latest_tag, newer

POLL_MS = 250
ICONS = {"Dashboard": "dashboard", "Settings": "settings", "Tree order": "tree", "Activity": "activity",
         "Help": "help"}
TITLED = ("Tree order", "Activity", "Help")  # pages that get a title above them (the others have their own)


def system_is_dark() -> bool:
    """Whether the system asks for dark mode; dark when it doesn't say."""
    app = QGuiApplication.instance()
    if app is None:
        return True
    return app.styleHints().colorScheme() != Qt.ColorScheme.Light


class MainWindow(QMainWindow):
    def __init__(self, control: BotControl, confirm: Callable[[str], bool] | None = None) -> None:
        """`confirm(question)`: ask the user yes or no (a message box unless given)."""
        super().__init__()
        self.control = control
        self.confirm = confirm or self.ask
        self.update_tag: str | None = None  # set by the update check's thread, shown by poll()
        self.compact: CompactWindow | None = None
        self.blackout = Blackout(lambda: self.control.settings.window_name)
        self.blackout.watch()
        self.setWindowTitle(NAME)
        self.resize(1080, 720)
        self.setMinimumSize(900, 600)
        self.stack = QStackedWidget()
        self.nav = QButtonGroup(self)
        self.nav.setExclusive(True)
        self.nav_buttons: dict[str, QToolButton] = {}
        self.pages_box = QVBoxLayout()
        body = QWidget()
        layout = QHBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.rail())
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(body)
        self.pages: dict[str, Page] = {}
        self.feed = Feed()

        self.dashboard = self.add_page(DashboardPage(control, self.feed, self.refresh, self.ready_to_start,
                                                     lambda question: self.confirm(question)))
        self.settings_page = self.add_page(SettingsPage(control, lambda question: self.confirm(question)))
        self.tree = self.add_page(TreePage(control, lambda question: self.confirm(question)))
        self.activity = self.add_page(ActivityPage(control, self.feed))
        self.help = self.add_page(HelpPage())
        self.rail_layout.insertStretch(len(self.pages) + 2, 1)  # after the logo, its spacing and the pages
        self.apply_theme()
        app = QGuiApplication.instance()
        if app is not None:
            app.styleHints().colorSchemeChanged.connect(lambda *_: self.apply_theme())
        threading.Thread(target=self.check_for_update, daemon=True).start()
        self.show_page(SettingsPage.name if control.load_error else DashboardPage.name)
        self.refresh()
        self.setFocus()  # no focus ring on a rail button until the keyboard moves there
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)

    # --- building ---
    def rail(self) -> QWidget:
        """The app icon, the pages (added by add_page), then compact mode, an available update, the support button
        and the version at the bottom."""
        rail = QWidget()
        rail.setObjectName("rail")
        rail.setFixedWidth(68)
        self.rail_layout = QVBoxLayout(rail)
        self.rail_layout.setContentsMargins(12, 14, 12, 10)
        self.rail_layout.setSpacing(6)
        logo = QLabel()
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(str(ASSETS / "icon.png"))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio,
                                         Qt.TransformationMode.SmoothTransformation))
        logo.setToolTip(NAME)
        self.rail_layout.addWidget(logo)
        self.rail_layout.addSpacing(8)
        self.compact_button = self.rail_button(t("Compact mode"), self.show_compact)
        self.blackout_button: QToolButton | None = None
        if sys.platform == "win32":  # it needs Windows to leave a window out of screen captures
            self.blackout_button = self.rail_button(t("Black screen (End or Esc turns it off)"), self.show_blackout)
        self.update_button = self.rail_button("", lambda: webbrowser.open(f"https://github.com/{REPO}/releases"))
        self.update_button.hide()
        self.support_button: QToolButton | None = None
        if DONATE_URL:
            self.support_button = self.rail_button(t("Buy me a coffee"), lambda: webbrowser.open(DONATE_URL))
        self.version_label = QLabel(t("Version {version}", version=__version__))
        self.version_label.setObjectName("version")
        self.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.version_label.setWordWrap(True)
        self.rail_layout.addWidget(self.version_label)
        return rail

    def rail_button(self, text: str, action: Callable[[], object] | None = None) -> QToolButton:
        """A 44 px icon button in the rail: `text` is its tooltip and its name for screen readers."""
        button = QToolButton()
        button.setObjectName("nav")
        button.setText(text)
        button.setToolTip(text)
        button.setAccessibleName(text)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.setFixedSize(44, 44)
        button.setIconSize(QSize(22, 22))
        if action:
            button.clicked.connect(action)
        self.rail_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
        return button

    def check_for_update(self) -> None:
        """In a thread: no Qt calls here (widgets belong to the main thread); poll() shows what it finds."""
        tag = latest_tag()
        if tag and newer(__version__, tag):
            self.update_tag = tag

    def add_page[P: Page](self, page: P) -> P:
        """Give `page` a button in the rail, after the pages added before it."""
        name = page.name
        self.pages[name] = page
        button = QToolButton()
        button.setObjectName("nav")
        button.setCheckable(True)
        button.setText(t(name))
        button.setToolTip(t(name))
        button.setAccessibleName(t(name))
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.setFixedSize(44, 44)
        button.setIconSize(QSize(22, 22))
        button.clicked.connect(lambda: self.show_page(name))
        self.nav.addButton(button)
        self.nav_buttons[name] = button
        self.rail_layout.insertWidget(len(self.pages) + 1, button, 0, Qt.AlignmentFlag.AlignHCenter)
        holder: QWidget = page
        if name in TITLED:
            holder = QWidget()
            box = QVBoxLayout(holder)
            box.setContentsMargins(20, 18, 20, 0)
            title = QLabel(t(name))
            title.setObjectName("title")
            box.addWidget(title)
            if page.layout() is not None:
                page.layout().setContentsMargins(0, 8, 0, 18)
            box.addWidget(page, 1)
        self.stack.addWidget(holder)
        return page

    # --- pages ---
    def show_page(self, name: str) -> None:
        self.nav_buttons[name].setChecked(True)
        self.stack.setCurrentIndex(list(self.pages).index(name))
        self.paint_rail()

    def current_page(self) -> str:
        return list(self.pages)[self.stack.currentIndex()]

    # --- the theme ---
    def apply_theme(self) -> None:
        """Catppuccin Mocha or Latte, as the system is now; every page and the compact window redraw."""
        use(system_is_dark())
        self.setStyleSheet(style_sheet())
        self.paint_rail()
        for page in self.pages.values():
            page.retheme()
        if self.compact is not None:
            self.compact.retheme()

    def paint_rail(self) -> None:
        p = palette()
        for name, button in self.nav_buttons.items():
            button.setIcon(icon(ICONS[name], p.accent if button.isChecked() else p.muted))
        self.compact_button.setIcon(icon("compact", p.muted))
        if self.blackout_button is not None:
            self.blackout_button.setIcon(icon("blackout", p.muted))
        self.update_button.setIcon(icon("update", p.ok if p.dark else p.accent))
        if self.support_button is not None:
            self.support_button.setIcon(icon("coffee", p.support))

    # --- compact mode ---
    def show_compact(self) -> None:
        """Swap this window for the small one."""
        if self.compact is None:
            self.compact = CompactWindow(self.feed, self.dashboard.start_or_stop, self.leave_compact)
        self.compact.refresh(self.control.status())
        self.compact.show()
        self.hide()

    # --- black screen ---
    def show_blackout(self) -> None:
        """Every screen black, the game and the bot running underneath; End or Escape brings them back."""
        if not self.blackout.show():
            QMessageBox.warning(self, NAME, t("Black screen needs Windows 10 version 2004 or later."))

    def leave_compact(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    # --- polling ---
    def poll(self) -> None:
        """What the bot did since the last poll: into the feed, then every page refreshes."""
        self.feed.take(self.control.poll())
        if self.update_tag and self.update_button.isHidden():
            text = t("Version {version} is available", version=self.update_tag.lstrip("v"))
            self.update_button.setText(text)
            self.update_button.setToolTip(text)
            self.update_button.setAccessibleName(text)
            self.update_button.show()
        self.refresh()

    def refresh(self) -> None:
        status = self.control.status()
        for page in self.pages.values():
            page.refresh(status)
        if self.compact is not None and self.compact.isVisible():
            self.compact.refresh(status)

    def ready_to_start(self) -> bool:
        """A setting still waiting to be saved is saved first: the bot starts with what the Settings page shows.
        If it can't be saved, the Settings page says why and the bot waits."""
        if self.settings_page.pending and not self.settings_page.save():
            self.leave_compact()
            self.show_page(SettingsPage.name)
            return False
        return True

    def ask(self, question: str) -> bool:
        parent = self.compact if self.compact is not None and self.compact.isVisible() else self
        return QMessageBox.question(parent, NAME, question) == QMessageBox.StandardButton.Yes

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt's name)
        if self.control.status().running:
            if not self.confirm(t("Stop the bot and quit?")):
                event.ignore()
                return
            self.control.stop_and_wait()
        self.timer.stop()
        for page in self.pages.values():
            page.closing()
        if self.compact is not None:
            self.compact.hide()
        self.blackout.stop()
        event.accept()
