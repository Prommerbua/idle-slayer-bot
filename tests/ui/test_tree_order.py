"""Editing a tree order (ui/tree_order.py); the page itself: qt/test_tree_page.py."""
from idle_runner.ui.tree_order import exclude, include, move


def test_move_puts_the_node_at_the_given_place() -> None:
    assert move(("a", "b", "c"), "c", 0) == ("c", "a", "b")
    assert move(("a", "b", "c"), "a", 1) == ("b", "a", "c")
    assert move(("a", "b", "c"), "b", 1) == ("a", "b", "c")


def test_move_clamps_an_index_out_of_range() -> None:
    assert move(("a", "b", "c"), "b", 99) == ("a", "c", "b")
    assert move(("a", "b", "c"), "b", -5) == ("b", "a", "c")


def test_move_ignores_a_node_that_is_not_listed() -> None:
    assert move(("a", "b"), "z", 0) == ("a", "b")


def test_exclude_then_include_puts_the_node_last() -> None:
    order = exclude(("a", "b", "c"), "a")
    assert order == ("b", "c")
    assert include(order, "a") == ("b", "c", "a")


def test_include_and_exclude_are_idempotent() -> None:
    assert include(("a", "b"), "a") == ("a", "b")
    assert exclude(("a", "b"), "z") == ("a", "b")
