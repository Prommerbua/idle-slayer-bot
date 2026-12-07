"""The PySide6 Settings page, driven through its widgets as a user would (headless: see conftest.py)."""
import os

import pytest

from idle_runner.config import load_settings
from idle_runner.ui.fields import FIELDS
from idle_runner.ui.i18n import set_language, t


@pytest.fixture
def spanish():
    set_language("es")
    yield
    set_language("en")


def test_the_page_shows_every_setting_as_saved(window) -> None:
    main = window('[general]\njump_interval_ms = 120\ncircle_portals = true\ncircle_portals_count = 3\n'
                  'auto_buy_minutes = 2.5\nlanguage = "es"\n[debug]\nlog_level = "DEBUG"\n'
                  '[game]\nwindow_name = "Idle Slayer 2"\n')
    page = main.settings_page

    assert set(page.inputs) == set(FIELDS)
    assert page.inputs["jump_interval_ms"].value() == 120
    assert page.inputs["circle_portals"].isChecked()
    assert page.inputs["circle_portals_count"].currentText() == "Jungle"
    assert page.inputs["auto_buy_minutes"].value() == 2.5
    assert page.inputs["language"].currentText() == "Español"
    assert page.inputs["log_level"].currentText() == "DEBUG"
    assert page.inputs["window_name"].text() == "Idle Slayer 2"
    assert page.inputs["color_tolerance"].value() == 0


def test_edits_are_saved_to_the_config_the_bot_reads(window, tmp_path, qtbot) -> None:
    main = window()
    page = main.settings_page

    page.inputs["jump_interval_ms"].setValue(200)
    page.inputs["circle_portals"].setChecked(True)
    page.inputs["circle_portals_count"].setCurrentText("Castle")
    page.inputs["auto_buy_minutes"].setValue(7.5)
    page.inputs["language"].setCurrentText("English")
    page.inputs["window_name"].setText("  Idle Slayer 2 ")
    assert page.pending

    qtbot.waitUntil(lambda: not page.pending, timeout=2000)

    saved = load_settings(tmp_path / "config.toml")
    assert (saved.jump_interval_ms, saved.circle_portals, saved.circle_portals_count, saved.auto_buy_minutes,
            saved.language, saved.window_name) == (200, True, 9, 7.5, "en", "Idle Slayer 2")
    assert main.control.settings == saved


def test_a_running_bot_is_told_its_settings_changed(window, fake_bot) -> None:
    main = window()
    main.dashboard.start_or_stop()
    main.settings_page.inputs["skip_bonus_stage"].setChecked(True)

    main.settings_page.save()

    assert main.control.status().settings_changed


def test_values_beyond_a_field_s_limits_are_held_at_the_limit(window) -> None:
    page = window().settings_page

    page.inputs["color_tolerance"].setValue(999)
    page.inputs["jump_interval_ms"].setValue(137)  # the slider moves in steps of 10

    assert page.read().color_tolerance == 255
    assert page.read().jump_interval_ms == 140


def test_a_broken_config_opens_the_page_with_the_problem(window, tmp_path) -> None:
    main = window("[general]\njump_interval_ms = 999\n")

    assert main.current_page() == "Settings"
    assert main.settings_page.message.text() == ("“Time between jumps” must be 0-300. These are the defaults; "
                                                 "changing a setting saves them over config.toml.")

    main.settings_page.inputs["skip_bonus_stage"].setChecked(True)
    assert main.settings_page.save()

    assert main.settings_page.message.text() == ""
    assert load_settings(tmp_path / "config.toml").jump_interval_ms == 150


def test_a_setting_that_needs_a_toggle_is_greyed_out_while_it_is_off(window) -> None:
    page = window("[general]\ncircle_portals = false\n").settings_page

    assert not page.inputs["circle_portals_count"].isEnabled()
    page.inputs["circle_portals"].setChecked(True)
    assert page.inputs["circle_portals_count"].isEnabled()


def test_outside_changes_are_replaced_only_if_the_user_says_so(window, tmp_path) -> None:
    main = window()
    config = tmp_path / "config.toml"
    config.write_text("[general]\njump_interval_ms = 50\n", encoding="utf-8")
    os.utime(config, (1, 1))
    asked = []
    main.confirm = lambda question: asked.append(question) or False
    main.settings_page.inputs["skip_bonus_stage"].setChecked(True)

    assert not main.settings_page.save()

    assert len(asked) == 1
    assert "jump_interval_ms = 50" in config.read_text(encoding="utf-8")


def test_closing_the_window_saves_a_pending_change(window, tmp_path) -> None:
    main = window()
    main.settings_page.inputs["skip_bonus_stage"].setChecked(True)

    main.close()

    assert load_settings(tmp_path / "config.toml").skip_bonus_stage


def test_the_page_speaks_spanish_when_the_window_does(window, spanish) -> None:
    main = window()
    page = main.settings_page

    assert main.nav_buttons["Settings"].toolTip() == "Configuración"
    assert page.inputs["language"].itemText(0) == t("System language") != "System language"
    assert page.headings["Window"].text() == t("Window") != "Window"


def test_search_shows_only_the_matching_settings(window) -> None:
    page = window().settings_page

    page.search.setText("minigames longer")

    assert [key for key, row in page.rows.items() if not row.isHidden()] == ["extra_hold_ms"]
    assert page.cards["Shopping"].isHidden() and not page.cards["Minigames"].isHidden()
    page.search.setText("nothing like this")
    assert not page.no_match.isHidden()
    page.search.clear()
    assert not any(row.isHidden() for row in page.rows.values())
