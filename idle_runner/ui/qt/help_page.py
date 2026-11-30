"""The Help page: how to set up the game, what the bot never does, and links."""
import webbrowser

from PySide6.QtWidgets import QGroupBox, QLabel, QPushButton, QVBoxLayout

from idle_runner import DONATE_URL, REPO
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.page import Page

SETUP = """Before you start, in Idle Slayer:
•  Windowed, 1280×720, in English or Spanish.
•  Keys: jump = Up arrow, boost = Right arrow.
•  Custom cursor off, portal dialogue off, scientific notation off.
•  Rounded bulk on, hide locked quest rewards on.
•  Don't buy the Vertical Magnet.
At the first Start of each day the bot reads these settings (then presses Cancel) and lists any wrong
one under Problems. Settings, "Check game settings now" reads them again.

The bot only plays while the game window is in front. Click another window to pause it, click the game to
resume. On Windows, Home pauses and resumes it from any window."""
SAFETY = """What the bot will never do:
•  Read or change the game's memory, files or network. It only looks at the window and presses keys.
•  Spend jewels. It presses Buy in the tree only when the game shows enough Slayer Points.
•  Ultra Ascend.
Tree buying stays off until you turn it on. Ascending is on: at a +20% CpS bonus, at the latest every
30 minutes (Settings, Ascension)."""


class HelpPage(Page):
    name = "Help"

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.setup = self.panel(layout, t("Set up the game"), t(SETUP))
        self.safety = self.panel(layout, t("Safety"), t(SAFETY))
        links = QGroupBox(t("Links"))
        links_layout = QVBoxLayout(links)
        self.links: dict[str, QPushButton] = {}  # by their English text
        for text, url in link_list():
            button = QPushButton(t(text))
            button.setObjectName("link")
            button.clicked.connect(lambda _=False, u=url: webbrowser.open(u))
            links_layout.addWidget(button)
            self.links[text] = button
        layout.addWidget(links)
        layout.addStretch(1)

    @staticmethod
    def panel(layout: QVBoxLayout, title: str, text: str) -> QLabel:
        box = QGroupBox(title)
        label = QLabel(text)
        label.setWordWrap(True)
        QVBoxLayout(box).addWidget(label)
        layout.addWidget(box)
        return label


def link_list() -> list[tuple[str, str]]:
    """(English text, URL) of the Help page's links."""
    links = [("Project page on GitHub", f"https://github.com/{REPO}"),
             ("Report a problem", f"https://github.com/{REPO}/issues/new/choose"),
             ("All versions", f"https://github.com/{REPO}/releases")]
    if DONATE_URL:
        links.append(("Support Idle Slayer Bot", DONATE_URL))
    return links
