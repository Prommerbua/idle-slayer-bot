"""The window's tests run headless: Qt's offscreen platform draws nothing on screen, so no window takes the game's
focus, and needs no display on Linux."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # before pytest-qt makes the QApplication
