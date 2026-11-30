"""Editing a tree order (`Settings.tree_order`) without any UI toolkit: shared by the tkinter and Qt pages."""


def move(order: tuple[str, ...], name: str, to: int) -> tuple[str, ...]:
    """`name` at index `to` (clamped to the list) with the others in their order."""
    if name not in order:
        return order
    rest = [n for n in order if n != name]
    rest.insert(max(0, min(to, len(rest))), name)
    return tuple(rest)


def include(order: tuple[str, ...], name: str) -> tuple[str, ...]:
    return order if name in order else (*order, name)


def exclude(order: tuple[str, ...], name: str) -> tuple[str, ...]:
    return tuple(n for n in order if n != name)
