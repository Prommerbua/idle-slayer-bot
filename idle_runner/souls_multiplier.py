"""Whether a Souls multiplier is active, so auto ascension can wait for it to end. From the AutoIt bot's
`SoulsBuffActive()` / `ReadDigits.ps1 -SoulsBuff` (porting plan, section 2).

Active multipliers show as orange text (0xFFA700, dark outline) at the top centre, e.g. "13x Souls 00:27" and
"9x CpS 00:15", one per line, in any order. Only "Souls" is looked for: a word of 5 glyphs whose 4th (the "l")
is narrow (measured widths 6, 7, 7, 2, 6). A timer like "00:27" also has 5 glyphs, but its narrow one is the 3rd.
"""
import numpy as np

from idle_runner.game import Game

ORANGE = 0xFFA700
AREA = (487, 110, 807, 260)  # AutoIt coordinates
LINE_HEIGHT = (8, 14)  # px, a text line's row run
CENTRE_X, CENTRE_SLACK = 648, 80  # AutoIt x a text line is centred near
WORD_GAP = 5  # px: glyphs are 2-3 px apart, words 8-9 px
NARROW = 3  # px: the "l" of "Souls" is at most this wide, its other glyphs wider


def souls_multiplier_active(game: Game) -> bool:
    if game.pixel_search(*AREA, ORANGE, variation=25, quiet=True) is None:
        return False
    pixels = game.grab(*AREA).astype(np.int16)
    mask = (pixels[..., 0] >= 225) & (np.abs(pixels[..., 1] - 0xA7) <= 30) & (pixels[..., 2] <= 50)
    for top, bottom in _runs(mask.any(axis=1)):
        if not LINE_HEIGHT[0] <= bottom - top <= LINE_HEIGHT[1]:
            continue
        glyphs = _runs(mask[top:bottom].any(axis=0))
        centre = AREA[0] + (glyphs[0][0] + glyphs[-1][1] - 1) / 2
        if abs(centre - CENTRE_X) > CENTRE_SLACK:
            continue
        if any(_is_souls(word) for word in _words(glyphs)):
            return True
    return False


def _runs(flags: np.ndarray) -> list[tuple[int, int]]:
    """(start, end) of each run of True, end exclusive."""
    edges = np.diff(np.concatenate(([0], flags.astype(np.int8), [0])))
    return list(zip(np.flatnonzero(edges == 1).tolist(), np.flatnonzero(edges == -1).tolist()))


def _words(glyphs: list[tuple[int, int]]) -> list[list[int]]:
    """The glyph widths of each word."""
    words = [[glyphs[0][1] - glyphs[0][0]]]
    for (_, end), (start, stop) in zip(glyphs, glyphs[1:]):
        if start - end > WORD_GAP:
            words.append([])
        words[-1].append(stop - start)
    return words


def _is_souls(widths: list[int]) -> bool:
    return len(widths) == 5 and all((w <= NARROW) is (i == 3) for i, w in enumerate(widths))
