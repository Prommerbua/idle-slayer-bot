"""The window (PySide6, ADR 0001), opened by `python -m idle_runner`, `python -m idle_runner gui` or the exe.

- app.py: `main`, the QApplication.
- window.py: `MainWindow`, a rail of page icons (with compact mode, an available update, the support button and the
  version), the feed (ui/feed.py), the timer that polls the bot (control.BotControl) every 250 ms, and the theme:
  it follows the system's light or dark mode.
- page.py: `Page`, what each page implements: `refresh` (the bot's status now), `retheme` and `closing`. A new
  page is a `Page` subclass handed to `MainWindow.add_page`.
- dashboard.py, settings_page.py, tree_page.py, activity_page.py, help_page.py: the pages.
- compact.py: `CompactWindow`, compact mode: a small window to keep beside the game.
- feed_view.py: the feed's lines in their colours (Dashboard, Activity, compact mode).
- icons.py: the line icons, drawn in the theme's colours.
- style.py: the style sheet, from the Catppuccin palette in use (ui/theme.py).

Only this package imports PySide6. What has no widgets stays toolkit-free next to it: ui/i18n.py (texts),
ui/status.py (the status in words), ui/activity.py and ui/feed.py (the feed's lines), ui/fields.py (the settings),
ui/tree_order.py, ui/updates.py, ui/theme.py.
"""
