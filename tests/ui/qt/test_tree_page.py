"""The Tree order page of the PySide6 window (headless: see conftest.py): which Ascension Tree nodes the bot
buys, in what order, saved to config.toml as `tree_order`."""
import os
from dataclasses import replace
from pathlib import Path

from idle_runner.config import load_settings
from idle_runner.tree_nodes import NODES, RECOMMENDED_ORDER

CONFIG = '[tree]\ntree_order = ["Portals", "Green Ore", "Pink Ore"]\n'


def rows(view) -> list[str]:
    return [view.topLevelItem(i).data(0, view.NAME_ROLE) for i in range(view.topLevelItemCount())]


def row(view, name: str) -> tuple[str, ...]:
    for i in range(view.topLevelItemCount()):
        item = view.topLevelItem(i)
        if item.data(0, view.NAME_ROLE) == name:
            return tuple(item.text(c) for c in range(view.columnCount()))
    raise KeyError(name)


def select(view, name: str) -> None:
    view.clearSelection()
    for i in range(view.topLevelItemCount()):
        item = view.topLevelItem(i)
        if item.data(0, view.NAME_ROLE) == name:
            view.setCurrentItem(item)


def saved_order(main) -> tuple[str, ...]:
    return load_settings(Path(main.control.config_path)).tree_order


def test_the_page_lists_the_order_with_costs_and_the_rest_below(window) -> None:
    page = window(CONFIG).tree

    assert rows(page.order_view) == ["Portals", "Green Ore", "Pink Ore"]
    assert row(page.order_view, "Green Ore") == ("2", "Green Ore", "35", "")
    assert rows(page.rest_view) == [n for n in NODES if n not in ("Portals", "Green Ore", "Pink Ore")]


def test_a_change_is_saved_where_the_bot_reads_it(window) -> None:
    main = window(CONFIG)
    main.tree.drop("Pink Ore", "Portals")

    assert rows(main.tree.order_view) == ["Pink Ore", "Portals", "Green Ore"]
    assert saved_order(main) == ("Pink Ore", "Portals", "Green Ore")
    assert main.control.settings.tree_order == ("Pink Ore", "Portals", "Green Ore")


def test_nodes_bought_this_run_are_marked(window, fake_bot, bot_events) -> None:
    main = window(CONFIG)
    main.dashboard.start_or_stop()
    bot_events({"ts": 1.0, "event": "Bot started"}, {"ts": 2.0, "event": "Tree node bought", "node": "Green Ore"})
    main.poll()

    assert row(main.tree.order_view, "Green Ore")[3] == "bought this run"
    assert row(main.tree.order_view, "Portals")[3] == ""


def test_the_arrow_buttons_move_the_selection(window) -> None:
    main = window(CONFIG)
    page = main.tree
    select(page.order_view, "Portals")
    page.nudge(+1)
    assert saved_order(main) == ("Green Ore", "Portals", "Pink Ore")
    page.nudge(-1)
    page.nudge(-1)  # already first: nothing changes
    assert saved_order(main) == ("Portals", "Green Ore", "Pink Ore")
    assert page.order_view.selected() == "Portals"


def test_add_and_remove_move_nodes_between_the_lists(window) -> None:
    main = window(CONFIG)
    page = main.tree
    select(page.rest_view, "Soul Gem")
    page.add()
    assert saved_order(main) == ("Portals", "Green Ore", "Pink Ore", "Soul Gem")
    assert "Soul Gem" not in rows(page.rest_view)

    select(page.order_view, "Green Ore")
    page.remove()
    assert saved_order(main) == ("Portals", "Pink Ore", "Soul Gem")
    assert "Green Ore" in rows(page.rest_view)


def test_search_filters_both_lists_and_keeps_the_real_position(window) -> None:
    page = window(CONFIG).tree
    page.search.setText("ore")

    assert rows(page.order_view) == ["Green Ore", "Pink Ore"]
    assert row(page.order_view, "Pink Ore")[0] == "3"
    assert all("ore" in n.lower() for n in rows(page.rest_view)) and rows(page.rest_view)


def test_moving_while_filtered_swaps_with_the_visible_neighbour(window) -> None:
    main = window('[tree]\ntree_order = ["Portals", "Green Ore", "Soul Gem", "Pink Ore"]\n')
    main.tree.search.setText("ore")
    select(main.tree.order_view, "Green Ore")
    main.tree.nudge(+1)  # the next visible row is Pink Ore, past Soul Gem

    assert saved_order(main) == ("Portals", "Soul Gem", "Pink Ore", "Green Ore")


def test_reset_restores_the_recommended_order(window) -> None:
    main = window(CONFIG)
    main.tree.reset()

    assert saved_order(main) == RECOMMENDED_ORDER and rows(main.tree.order_view) == list(RECOMMENDED_ORDER)
    assert rows(main.tree.rest_view) == []  # the wiki's order places every node (2026-11-19)


def test_an_order_saved_elsewhere_is_shown_without_saving_again(window) -> None:
    main = window(CONFIG)
    main.control.save_settings(replace(main.control.settings, tree_order=("Soul Gem",)))  # e.g. the Settings page
    saved = main.control.config_path.stat().st_mtime_ns
    main.refresh()

    assert rows(main.tree.order_view) == ["Soul Gem"]
    assert main.control.config_path.stat().st_mtime_ns == saved


def test_a_config_changed_outside_is_kept_if_the_user_says_so(window) -> None:
    main = window(CONFIG)
    outside = '[tree]\ntree_order = ["Soul Gem"]\n'
    main.control.config_path.write_text(outside, encoding="utf-8")
    os.utime(main.control.config_path, (1, 1))  # a different mtime, however fast the test runs
    asked = []
    main.confirm = lambda question: asked.append(question) or False

    main.tree.drop("Pink Ore", "Portals")
    main.refresh()

    assert len(asked) == 1 and main.control.config_path.read_text(encoding="utf-8") == outside
    assert rows(main.tree.order_view) == ["Pink Ore", "Portals", "Green Ore"]  # still what the user made


def test_the_page_uses_the_game_s_spanish_node_names(window) -> None:
    from idle_runner.ui.i18n import set_language
    set_language("es")
    try:
        page = window('[tree]\ntree_order = ["Village Key", "Portals"]\n').tree
        assert row(page.order_view, "Village Key")[1] == "Llave de la Aldea"
        page.search.setText("aldea")
        assert rows(page.order_view) == ["Village Key"]
    finally:
        set_language("en")
