"""The PySide6 window (ADR 0001), opened with `python -m idle_runner gui --qt` while it replaces the tkinter one.

- app.py: `main`, the QApplication.
- window.py: `MainWindow`, a sidebar of pages and the timer that polls the bot (control.BotControl) every 250 ms.
- page.py: `Page`, what each page implements: `take` (what the bot printed and logged since the last poll) and
  `refresh` (the bot's status now). A new page is a `Page` subclass handed to `MainWindow.add_page`.
- dashboard.py, activity_page.py: the pages.

Only this package imports PySide6. The wording is shared with the tkinter window and stays toolkit-free:
ui/i18n.py (texts), ui/status.py (the status in words), ui/activity.py (the feed's lines).
"""
