"""The window's look: Catppuccin (https://catppuccin.com), Mocha when the system is dark and Latte when it is light
(ui/qt/window.py asks Qt which, and follows changes). No UI toolkit here: ui/qt/style.py turns the palette into the
window's style sheet.

Each Palette names colours by what they do, not by Catppuccin's names. Latte's yellow, peach and green are too pale
for small text on Latte's background (under 3:1), so in Latte the numbers use the text colour and the warning a
darker peach; tests/ui/test_theme.py keeps every text pair readable.

The app's icon and logo (packaging/mark.svg, drawn by packaging/make_icons.py) use Mocha's colours too.
"""
from dataclasses import dataclass
from pathlib import Path

ASSETS = Path(__file__).parent / "assets"


@dataclass(frozen=True)
class Palette:
    dark: bool
    bg: str  # the window and the page rail
    surface: str  # cards
    raised: str  # fields, buttons, the selected page
    hover: str  # a button under the mouse
    line: str  # card borders and row dividers
    text: str
    muted: str  # help texts, labels under numbers
    faint: str  # a count that is still 0
    accent: str  # the selected page, focus, links, the ascension bar, bonuses
    on_accent: str  # text on an accent button
    number: str  # this run's numbers
    ok: str  # Start
    on_ok: str
    danger: str  # Stop, problems, errors
    danger_bg: str  # behind danger text: the Problems tile, the Stop button
    warning: str
    light: str  # the "game found" light
    buy: str  # feed lines: purchases and quests
    support: str  # the support heart


def mix(fg: str, bg: str, amount: float) -> str:
    """`amount` of `fg` over `bg` (#RRGGBB)."""
    channels = (round(int(fg[i:i + 2], 16) * amount + int(bg[i:i + 2], 16) * (1 - amount)) for i in (1, 3, 5))
    return "#" + "".join(f"{c:02X}" for c in channels)


# Catppuccin Mocha: base 1E1E2E, mantle 181825, surface0 313244, surface1 45475A, overlay1 7F849C,
# subtext0 A6ADC8, text CDD6F4, mauve CBA6F7, yellow F9E2AF, green A6E3A1, red F38BA8, peach FAB387, crust 11111B.
MOCHA = Palette(
    dark=True, bg="#181825", surface="#1E1E2E", raised="#313244", hover="#45475A", line="#313244",
    text="#CDD6F4", muted="#A6ADC8", faint="#7F849C", accent="#CBA6F7", on_accent="#11111B", number="#F9E2AF",
    ok="#A6E3A1", on_ok="#11111B", danger="#F38BA8", danger_bg=mix("#F38BA8", "#1E1E2E", 0.12),
    warning="#FAB387", light="#A6E3A1", buy="#F9E2AF", support="#F9E2AF")

# Catppuccin Latte: base EFF1F5, cards between base and white (Latte's mauve and red need it), crust DCE0E8, surface0 CCD0DA, subtext1 5C5F77, text 4C4F69,
# mauve 8839EF, green 40A02B, red D20F39; warning: Latte's peach FE640B darkened to read on base.
LATTE = Palette(
    dark=False, bg="#EFF1F5", surface="#F7F8FA", raised="#DCE0E8", hover="#CCD0DA", line="#CCD0DA",
    text="#4C4F69", muted="#5C5F77", faint="#5C5F77", accent="#8839EF", on_accent="#EFF1F5", number="#4C4F69",
    ok="#40A02B", on_ok="#FFFFFF", danger="#D20F39", danger_bg=mix("#D20F39", "#F7F8FA", 0.06),
    warning="#B4470A", light="#40A02B", buy="#4C4F69", support="#DF8E1D")


_current = MOCHA


def palette() -> Palette:
    """The palette the window uses now."""
    return _current


def use(dark: bool) -> Palette:
    """Switch to Mocha (dark) or Latte (light); returns the palette."""
    global _current
    _current = MOCHA if dark else LATTE
    return _current


def contrast(fg: str, bg: str) -> float:
    """WCAG contrast ratio of two #RRGGBB colours (4.5 and up reads well)."""
    def luminance(colour: str) -> float:
        channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    light, dark = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (light + 0.05) / (dark + 0.05)
