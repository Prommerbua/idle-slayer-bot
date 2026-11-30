"""The window's look, taken from Idle Slayer's own UI: dark plum panels in copper frames with square studs at
the corners (the game's dialogs), Slayer Points purple, coin gold, and the game's green Buy and red Close
for Start and Stop. No UI toolkit here: ui/qt/style.py turns the palette into the window's style sheet, and
packaging/make_icons.py draws the icon and logo in assets/ with it.
"""
from dataclasses import dataclass
from pathlib import Path

ASSETS = Path(__file__).parent / "assets"


@dataclass(frozen=True)
class Palette:
    bg: str = "#17121C"  # night: the window and the sidebar
    surface: str = "#231A29"  # panels
    raised: str = "#33263B"  # fields, the selected page, buttons
    frame: str = "#B9805A"  # copper, the game's dialog frames
    stud: str = "#E2B48C"  # the frame's corner studs
    text: str = "#F3EDF7"
    muted: str = "#B9AEC4"
    accent: str = "#A87CFF"  # Slayer Points
    gold: str = "#F2C14E"  # coins
    on_gold: str = "#2A1A05"  # text on a gold button
    ok: str = "#0C7A27"  # the game's green buttons, dark enough for white text
    danger: str = "#AF0000"  # the game's red Close
    danger_text: str = "#FF7A7A"  # errors written on a panel
    warning: str = "#F0A030"


PALETTE = Palette()


def contrast(fg: str, bg: str) -> float:
    """WCAG contrast ratio of two #RRGGBB colours (4.5 and up reads well)."""
    def luminance(colour: str) -> float:
        channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    light, dark = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (light + 0.05) / (dark + 0.05)
