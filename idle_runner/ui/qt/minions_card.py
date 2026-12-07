"""The Dashboard's Minions card: each minion out on a mission, soonest back first, with its portrait (cut from the game
window when the bot sent it or saw it away: control.minion_portrait), the time left and when it's back."""
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from idle_runner.activity import MinionMission
from idle_runner.ui.i18n import t
from idle_runner.ui.qt.icons import icon
from idle_runner.ui.status import mission_text
from idle_runner.ui.theme import palette

PORTRAIT = 50  # px on screen: half the 100 px cut, so the pixel art stays even
ROW_GREY = 0x454545  # the game's row behind the portrait: drawn see-through


def portrait_pixmap(path: Path, size: int = PORTRAIT) -> QPixmap:
    """The portrait without the game's grey around it, scaled in whole pixels (it's pixel art)."""
    image = QImage(str(path)).convertToFormat(QImage.Format.Format_ARGB32)
    grey = QColor(ROW_GREY).rgb()
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixel(x, y) == grey:
                image.setPixel(x, y, 0)
    return QPixmap.fromImage(image).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.FastTransformation)


class MinionRow(QWidget):
    def __init__(self, mission: MinionMission, portrait: QPixmap | None) -> None:
        super().__init__()
        self.setObjectName("row")
        self.mission = mission
        self.picture = QLabel()
        self.picture.setFixedSize(PORTRAIT, PORTRAIT)
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.portrait = portrait
        self.name = QLabel(mission.minion)
        font = self.name.font()
        font.setBold(True)
        self.name.setFont(font)
        self.detail = QLabel()
        self.detail.setObjectName("muted")
        self.left = QLabel()
        self.left.setObjectName("countdown")
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(self.name)
        words.addWidget(self.detail)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(10)
        layout.addWidget(self.picture)
        layout.addLayout(words, 1)
        layout.addWidget(self.left)
        self.retheme()
        self.tick()

    def tick(self) -> None:
        left, detail = mission_text(self.mission)
        self.left.setText(left)
        self.detail.setText(detail)
        back = self.mission.ends_ts <= time.time()
        if self.left.property("back") != back:
            self.left.setProperty("back", back)
            self.left.style().unpolish(self.left)
            self.left.style().polish(self.left)

    def retheme(self) -> None:
        if self.portrait is not None:
            self.picture.setPixmap(self.portrait)
        else:
            self.picture.setPixmap(icon("minion", palette().muted, 64).pixmap(28, 28))


class MinionsCard(QFrame):
    def __init__(self, portrait_path: Callable[[int], Path | None]) -> None:
        """`portrait_path(cost)`: the saved portrait of the minion whose mission costs that, or None."""
        super().__init__()
        self.setObjectName("card")
        self.portrait_path = portrait_path
        self.shown: tuple = ()  # the missions the rows show
        self.portraits: dict[int, tuple[float, QPixmap]] = {}  # by cost: (file time, pixmap)
        self.rows: list[MinionRow] = []
        heading = QLabel(t("Minions"))
        heading.setObjectName("heading")
        self.empty = QLabel(t("No minion on a mission. The bot looks at the Minions tab when it starts and "
                              "whenever a mission ends."))
        self.empty.setObjectName("muted")
        self.empty.setWordWrap(True)
        self.list = QVBoxLayout()
        self.list.setSpacing(2)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.addWidget(heading)
        layout.addWidget(self.empty)
        layout.addLayout(self.list)
        layout.addStretch(1)

    def show_missions(self, missions: Sequence[MinionMission]) -> None:
        """Rebuild the rows when the missions change; else only their times."""
        key = tuple(missions)
        if key != self.shown:
            self.shown = key
            for row in self.rows:
                row.deleteLater()
            self.rows = [MinionRow(mission, self.portrait(mission.cost)) for mission in missions]
            for row in self.rows:
                self.list.addWidget(row)
            self.empty.setVisible(not self.rows)
        for row in self.rows:
            row.tick()

    def portrait(self, cost: int) -> QPixmap | None:
        path = self.portrait_path(cost)
        if path is None:
            return None
        stamp = path.stat().st_mtime
        if cost not in self.portraits or self.portraits[cost][0] != stamp:
            self.portraits[cost] = (stamp, portrait_pixmap(path))
        return self.portraits[cost][1]

    def retheme(self) -> None:
        for row in self.rows:
            row.retheme()
