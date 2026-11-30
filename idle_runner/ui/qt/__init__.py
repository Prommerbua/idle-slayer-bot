"""The window (PySide6, ADR 0001), opened by `python -m idle_runner`, `python -m idle_runner gui` or the exe.

- app.py: `main`, the QApplication.
- window.py: `MainWindow`, a sidebar of pages (with the version, an available update and the support button), the
  feed (ui/feed.py) and the timer that polls the bot (control.BotControl) every 250 ms.
- page.py: `Page`, what each page implements: `refresh` (the bot's status now) and `closing`. A new page is a `Page`
  subclass handed to `MainWindow.add_page`.
- dashboard.py, settings_page.py, tree_page.py, activity_page.py, help_page.py: the pages.
- feed_view.py: the feed's lines in their colours (Dashboard "Latest", Activity).
- style.py: the style sheet, from the game's colours (ui/theme.py).

Only this package imports PySide6. What has no widgets stays toolkit-free next to it: ui/i18n.py (texts),
ui/status.py (the status in words), ui/activity.py and ui/feed.py (the feed's lines), ui/fields.py (the settings),
ui/tree_order.py, ui/updates.py, ui/theme.py.
"""
