"""The Tree order page: which Ascension Tree nodes the bot buys, and in what order (`Settings.tree_order`), saved to
config.toml after every change."""
from collections.abc import Callable, Collection, Sequence
from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)

from idle_runner.control import NODES, RECOMMENDED_ORDER, BotControl, Status
from idle_runner.ui.i18n import node_name, t
from idle_runner.ui.qt.page import Page
from idle_runner.ui.tree_order import exclude, include, move

ORDER_COLUMNS = ("#", "Node", "Cost (SP)", "Status")
REST_COLUMNS = ("Node", "Cost (SP)")
RIGHT = ("#", "Cost (SP)")


class NodeList(QTreeWidget):
    """A table of nodes, one per row; each row carries its node's English name under NAME_ROLE.
    `on_drop(dragged, onto)`: a row was dragged onto another (only where given)."""

    NAME_ROLE = Qt.ItemDataRole.UserRole

    def __init__(self, columns: Sequence[str], on_drop: Callable[[str, str], None] | None = None) -> None:
        super().__init__()
        self.columns = tuple(columns)
        self.on_drop = on_drop
        self.setColumnCount(len(columns))
        self.setHeaderLabels([t(c) for c in columns])
        self.setRootIsDecorated(False)
        header = self.header()
        header.setStretchLastSection(False)
        for column, title in enumerate(self.columns):  # the names get the room, the rest what they need
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch if title == "Node"
                                        else QHeaderView.ResizeMode.ResizeToContents)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        if on_drop:
            self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)

    def show_rows(self, rows: Sequence[tuple[str, tuple[str, ...]]]) -> None:
        """Replace the rows with (name, texts) pairs, keeping the selected node selected if it is still listed."""
        selected = self.selected()
        self.clear()
        for name, texts in rows:
            item = QTreeWidgetItem(list(texts))
            item.setData(0, self.NAME_ROLE, name)
            for column, title in enumerate(self.columns):
                if title in RIGHT:
                    item.setTextAlignment(column, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.addTopLevelItem(item)
            if name == selected:
                self.setCurrentItem(item)

    def names(self) -> list[str]:
        return [self.topLevelItem(i).data(0, self.NAME_ROLE) for i in range(self.topLevelItemCount())]

    def selected(self) -> str:
        items = self.selectedItems()
        return items[0].data(0, self.NAME_ROLE) if items else ""

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 (Qt's name)
        """The page reorders; Qt's own move of the row is not used."""
        target = self.itemAt(event.position().toPoint())
        dragged = self.selected()
        event.ignore()
        if self.on_drop and target is not None and dragged:
            onto = target.data(0, self.NAME_ROLE)
            if onto != dragged:
                self.on_drop(dragged, onto)


class TreePage(Page):
    """Two lists: the nodes the bot buys, top to bottom (drag a row or use the arrows), and the rest.
    `confirm(question)`: whether to replace a config.toml changed outside this window."""

    name = "Tree order"

    def __init__(self, control: BotControl, confirm: Callable[[str], bool]) -> None:
        super().__init__()
        self.control = control
        self.confirm = confirm
        self.order = control.settings.tree_order
        self.seen = self.order  # the saved order last shown: a different one was saved elsewhere
        self.bought: Collection[str] = frozenset()

        self.search = QLineEdit()
        self.search.textChanged.connect(self.render)
        reset = QPushButton(t("Reset to recommended"))
        reset.clicked.connect(self.reset)
        bar = QHBoxLayout()
        bar.addWidget(QLabel(t("Search")))
        bar.addWidget(self.search, 1)
        bar.addWidget(reset)

        self.order_view = NodeList(ORDER_COLUMNS, self.drop)
        self.rest_view = NodeList(REST_COLUMNS)
        self.rest_view.itemDoubleClicked.connect(lambda *_: self.add())
        buttons = QHBoxLayout()
        for text, action in (("↑", lambda: self.nudge(-1)), ("↓", lambda: self.nudge(+1)), (t("Remove"), self.remove)):
            button = QPushButton(text)
            button.clicked.connect(action)
            buttons.addWidget(button)
        buttons.addStretch(1)
        add = QPushButton(t("Add"))
        add.clicked.connect(self.add)

        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(QLabel(t("Bought by the bot, in this order")))
        layout.addWidget(self.order_view, 2)
        layout.addLayout(buttons)
        layout.addWidget(QLabel(t("Not bought by the bot")))
        layout.addWidget(self.rest_view, 1)
        layout.addWidget(add, 0, Qt.AlignmentFlag.AlignLeft)
        self.render()

    def render(self) -> None:
        """Redraw both lists for the current order, bought set and search text."""
        wanted = self.search.text().strip().lower()
        self.order_view.show_rows([
            (name, (str(place), node_name(name), f"{NODES[name].cost:,}", t("bought this run") if name in self.bought
                    else ""))
            for place, name in enumerate(self.order, 1) if matches(name, wanted)])
        self.rest_view.show_rows([(name, (node_name(name), f"{node.cost:,}")) for name, node in NODES.items()
                                  if name not in self.order and matches(name, wanted)])

    def refresh(self, status: Status) -> None:
        """Mark the nodes bought this run, and show an order saved elsewhere (e.g. by the Settings page)."""
        saved = self.control.settings.tree_order
        if saved != self.seen:
            self.seen = self.order = saved
            self.render()
        if set(self.bought) != status.run.nodes_bought:
            self.bought = frozenset(status.run.nodes_bought)
            self.render()

    def _change(self, order: tuple[str, ...]) -> None:
        if order == self.order:
            return
        self.order = order
        self.render()
        question = t("{file} changed outside this window. Replace those changes with the settings shown here?\n\n"
                     "(No: close the window and open it again to see them.)", file=self.control.config_path.name)
        result = self.control.save_settings(replace(self.control.settings, tree_order=order),
                                            lambda: self.confirm(question))
        if result != "kept":
            self.seen = order

    def drop(self, name: str, onto: str) -> None:
        """Dragging `name` onto the row `onto` puts it at that row's place."""
        if onto in self.order:
            self._change(move(self.order, name, self.order.index(onto)))

    def nudge(self, step: int) -> None:
        """Move the selected node past the visible row above (-1) or below (+1) it."""
        selected = self.order_view.selected()
        if not selected:
            return
        rows = self.order_view.names()
        i = rows.index(selected) + step
        if 0 <= i < len(rows):
            self.drop(selected, rows[i])

    def add(self) -> None:
        if name := self.rest_view.selected():
            self._change(include(self.order, name))

    def remove(self) -> None:
        if name := self.order_view.selected():
            self._change(exclude(self.order, name))

    def reset(self) -> None:
        self._change(RECOMMENDED_ORDER)


def matches(name: str, wanted: str) -> bool:
    """The search box finds a node by its English name or by the name shown."""
    return wanted in name.lower() or wanted in node_name(name).lower()
