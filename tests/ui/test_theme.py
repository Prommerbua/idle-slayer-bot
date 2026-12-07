import pytest

from idle_runner.ui.theme import LATTE, MOCHA, Palette, contrast, mix, palette, use

PALETTES = pytest.mark.parametrize("p", [MOCHA, LATTE], ids=["mocha", "latte"])


@PALETTES
def test_small_text_is_readable(p: Palette) -> None:
    pairs = [(p.text, p.bg), (p.text, p.surface), (p.text, p.raised), (p.muted, p.bg), (p.muted, p.surface),
             (p.muted, p.raised), (p.faint, p.bg), (p.accent, p.surface), (p.accent, p.bg), (p.danger, p.surface),
             (p.danger, p.danger_bg), (p.warning, p.surface), (p.buy, p.surface), (p.on_accent, p.accent)]
    assert [pair for pair in pairs if contrast(*pair) < 4.5] == []


@PALETTES
def test_large_text_is_readable(p: Palette) -> None:
    # 3:1 for large text: the numbers (18pt) and the bold Start button.
    assert contrast(p.number, p.surface) >= 3 and contrast(p.on_ok, p.ok) >= 3


def test_the_window_follows_the_system_scheme() -> None:
    try:
        assert use(dark=False) is LATTE and palette() is LATTE
        assert use(dark=True) is MOCHA and palette() is MOCHA
    finally:
        use(dark=True)


def test_mix_blends_two_colours() -> None:
    assert mix("#FFFFFF", "#000000", 0.5) == "#808080"


def test_contrast_of_black_on_white_is_21() -> None:
    assert round(contrast("#000000", "#FFFFFF"), 1) == 21.0
