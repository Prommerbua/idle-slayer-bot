"""Souls multiplier detection on synthetic frames: orange text drawn as glyph blocks of the measured widths."""
from idle_runner.souls_multiplier import souls_multiplier_active
from tests.fakes import FakeBackend

ORANGE = 0xFFA700
OUTLINE = 0x1A0E05
# Glyph widths in px, measured on "13x Souls 00:27" (porting plan, section 2); glyphs 2 px apart, words 8 px.
SOULS = [6, 7, 7, 2, 6]
CPS = [6, 6, 6]
TIMER = [6, 6, 2, 6, 6]
MULT = [4, 6, 6]  # "13x"


def draw_line(fake: FakeBackend, words: list[list[int]], top: int, centre: int = 648, height: int = 11,
              color: int = ORANGE) -> None:
    """One line of text at AutoIt `top`, centred on AutoIt x `centre`, with a dark outline around it."""
    width = sum(sum(w) + 2 * (len(w) - 1) for w in words) + 8 * (len(words) - 1)
    x = centre - width // 2
    fake.paint(x - 2, top - 2, OUTLINE, width + 4, height + 4)
    for word in words:
        for w in word:
            fake.paint(x, top, color, w, height)
            x += w + 2
        x += 6


def test_a_souls_line_is_a_souls_multiplier(game, fake) -> None:
    draw_line(fake, [MULT, SOULS, TIMER], top=150)

    assert souls_multiplier_active(game)


def test_a_cps_multiplier_alone_is_not_a_souls_multiplier(game, fake) -> None:
    draw_line(fake, [MULT, CPS, TIMER], top=150)

    assert not souls_multiplier_active(game)


def test_a_timer_alone_is_not_a_souls_multiplier(game, fake) -> None:
    draw_line(fake, [TIMER], top=150)

    assert not souls_multiplier_active(game)


def test_a_frame_without_orange_text_has_no_souls_multiplier(game, fake) -> None:
    draw_line(fake, [MULT, SOULS, TIMER], top=150, color=0xFFFFFF)

    assert not souls_multiplier_active(game)


def test_souls_is_found_on_either_line(game, fake) -> None:
    draw_line(fake, [MULT, CPS, TIMER], top=140)
    draw_line(fake, [MULT, SOULS, TIMER], top=170)

    assert souls_multiplier_active(game)


def test_souls_shaped_orange_off_centre_or_too_tall_is_not_text(game, fake) -> None:
    draw_line(fake, [SOULS], top=150, centre=520)
    draw_line(fake, [SOULS], top=200, height=20)

    assert not souls_multiplier_active(game)
