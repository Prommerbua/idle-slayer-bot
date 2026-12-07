"""The Help page: how to set up the game, what the bot never does, and links."""
import webbrowser

from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout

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

The bot only plays while the game window is in front. Click another window to pause it (on Windows it keeps
jumping there, see Settings), click the game to resume. On Windows, Home pauses and resumes it from any window."""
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
        links, links_layout = self.card(layout, t("Links"))
        self.links: dict[str, QPushButton] = {}  # by their English text
        for text, url in link_list():
            button = QPushButton(t(text))
            button.setObjectName("link")
            button.clicked.connect(lambda _=False, u=url: webbrowser.open(u))
            links_layout.addWidget(button)
            self.links[text] = button
        layout.addStretch(1)

    @staticmethod
    def card(layout: QVBoxLayout, title: str) -> tuple[QFrame, QVBoxLayout]:
        """A card headed `title`, added to `layout`."""
        box = QFrame()
        box.setObjectName("card")
        inner = QVBoxLayout(box)
        inner.setContentsMargins(18, 12, 18, 14)
        heading = QLabel(title)
        heading.setObjectName("heading")
        inner.addWidget(heading)
        layout.addWidget(box)
        return box, inner

    @classmethod
    def panel(cls, layout: QVBoxLayout, title: str, text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        cls.card(layout, title)[1].addWidget(label)
        return label


def link_list() -> list[tuple[str, str]]:
    """(English text, URL) of the Help page's links."""
    links = [("Project page on GitHub", f"https://github.com/{REPO}"),
             ("Report a problem", f"https://github.com/{REPO}/issues/new/choose"),
             ("All versions", f"https://github.com/{REPO}/releases")]
    if DONATE_URL:
        links.append(("Support Idle Slayer Bot", DONATE_URL))
    return links
