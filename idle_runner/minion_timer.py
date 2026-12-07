"""Read how long a minion on a mission is still away, and which minion it is, from its row in the Minions tab.
Not in the original. Lets the window show missions the bot didn't send: sent by hand, or before a restart.

The reward bar left of an "On a Mission..." button ends in the time left, right-aligned in white: "2h 41m",
"48m 38s", "43m" (fixtures/minions, 2026-12-05). The font is smooth, not pixel art, and the game sizes it to the
bar (11-13 px tall), so glyphs are compared scaled to one size, as for the Ascend bonus. A send button's bar shows
the whole mission ("3h 00m"), so only away rows are read.
"""
import re

import numpy as np

from idle_runner.game import Game
from idle_runner.timer_glyphs import GLYPHS

H, W = 14, 10  # every glyph is compared at this size
# Leave-one-out on the 2026-12-05 fixtures (each shape read using only the others): the digits, "h" and "m" with
# more than one sample read right, scoring >= 0.56 and beating the next by >= 0.089. Alone, "7" and "s" read as
# nothing and "6" as "h", which the time's format then turns down: no digit is read as another, which would give a
# wrong time (tests/test_minion_timer.py).
MIN_SCORE = 0.55
MIN_MARGIN = 0.03
BRIGHT = 170  # the text's smallest channel, its anti-aliased edges included; the bar's fill A675FE is 0x75
# The bar's text around the bottom edge of the button (exclusive, AutoIt y): rows -13..-2 without a Prestige box,
# -12..-2 with one. Its x: client 138-397, from the bar's left end to just left of its 2 px light mark (399-400).
TEXT_ABOVE, TEXT_BELOW = 16, 3
TEXT_LEFT, TEXT_RIGHT = 146, 405
WORD_GAP = 15  # px between the time's words: 9-11; the reward's SP icon is 20 or more left of the time
MARK_ROWS = 4  # brighter bits fewer rows tall than this aren't text: the bar's end mark

# A portrait tells its minion in any language, by the share of its non-grey pixels in a colour (fixtures, all five
# minions in three layouts, some dimmed by the Daily Bonus banner): Goo Mutant green 0.60-0.62 (0 elsewhere), Dark
# Wizard red 0.22-0.23 (0.03 at most elsewhere), Skeleton bone 0.33-0.34 (0.18 at most elsewhere), White Knight white
# 0.29-0.32 with red eyes 0.03, Stone Golem white 0.18-0.19 and no red. Blue-grey 415D66 shades all of them.
GOO, WIZARD, SKELETON, KNIGHT_WHITE, KNIGHT_EYES = 0.3, 0.1, 0.25, 0.24, 0.015


def _scaled(glyph: np.ndarray) -> np.ndarray:
    """Area-average onto an H x W grid, zero mean, unit length: a dot product is then a correlation."""
    big = np.kron(glyph.astype(float), np.ones((H, W)))
    v = big.reshape(H, glyph.shape[0], W, glyph.shape[1]).mean(axis=(1, 3))
    v -= v.mean()
    return v / (np.linalg.norm(v) or 1)


TEMPLATES = [(label, len(rows[0]) / len(rows), _scaled(np.array([[c == "#" for c in row] for row in rows])))
             for label, variants in GLYPHS.items() for rows in variants]


def classify(glyph: np.ndarray, templates: list = TEMPLATES) -> str | None:
    aspect, v = glyph.shape[1] / glyph.shape[0], _scaled(glyph)
    best: dict[str, float] = {}
    for label, template_aspect, template in templates:
        if 0.75 < aspect / template_aspect < 1.33:  # keeps "1" apart from the wide characters
            best[label] = max(best.get(label, -1.0), float((v * template).sum()))
    ranked = sorted(best.items(), key=lambda kv: -kv[1]) + [("", -1.0)] * 2
    (label, score), (_, second) = ranked[:2]
    return label if score >= MIN_SCORE and score - second >= MIN_MARGIN else None


def glyphs(band: np.ndarray) -> list[np.ndarray]:
    """The time's glyphs in a grab of the bar's text, left to right, each as tall as the whole time (so "m" and "s"
    keep their place below the digits' tops)."""
    mask = band.min(axis=2) > BRIGHT
    columns = np.concatenate(([0], mask.any(axis=0).astype(int), [0]))
    edges = np.flatnonzero(np.diff(columns))
    found: list[tuple[int, int]] = []
    for start, end in reversed(list(zip(edges[::2], edges[1::2]))):
        rows = np.flatnonzero(mask[:, start:end].any(axis=1))
        if rows[-1] - rows[0] < MARK_ROWS:
            continue
        if found and found[-1][0] - end >= WORD_GAP:
            break
        found.append((start, end))
    if not found:
        return []
    found.reverse()
    rows = np.flatnonzero(mask[:, found[0][0]:found[-1][1]].any(axis=1))
    return [mask[rows[0]:rows[-1] + 1, start:end] for start, end in found]


def seconds(text: str) -> int | None:
    """ "2h 41m" read as "2h41m" -> 9660; None for anything that isn't a time."""
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", text)
    if not text or match is None:
        return None
    hours, minutes, secs = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + secs


def time_left(game: Game, top: int, height: int) -> int | None:
    """Seconds left on the mission of the away minion whose button's top edge is at `top` (AutoIt y), `height` px of
    colour tall; None if the bar can't be read."""
    bottom = top + height
    labels = [classify(glyph) for glyph in glyphs(game.grab(TEXT_LEFT, bottom - TEXT_ABOVE, TEXT_RIGHT,
                                                            bottom + TEXT_BELOW))]
    return None if None in labels else seconds("".join(labels))


def identify(portrait: np.ndarray, grey: tuple[int, int, int]) -> int | None:
    """The mission cost (it names the minion) of the minion in `portrait`, by its colours; None if unsure."""
    pixels = portrait.reshape(-1, 3).astype(int)
    pixels = pixels[~(pixels == grey).all(axis=1)]
    if len(pixels) < 1000:
        return None
    r, g, b = pixels.T
    green = ((g > r + 40) & (g > b + 40)).mean()
    red = ((r > g + 60) & (r > b + 60)).mean()
    bone = ((r > 150) & (r - b > 30) & (g > b) & (r - g < 60)).mean()
    white = ((r > 190) & (abs(r - g) < 10) & (abs(g - b) < 10)).mean()
    if green >= GOO:
        return 1_500  # Goo Mutant
    if red >= WIZARD:
        return 150  # Dark Wizard
    if bone >= SKELETON:
        return 1_000  # Skeleton
    if white >= KNIGHT_WHITE and red >= KNIGHT_EYES:
        return 10  # White Knight
    if 0.1 <= white < KNIGHT_WHITE and red < KNIGHT_EYES / 3:
        return 3_000  # Stone Golem
    return None
