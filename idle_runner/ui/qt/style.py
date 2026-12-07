"""The window's style sheet, from the Catppuccin palette in use (ui/theme.py). Widgets pick their look by object
name: rail, nav, card, tile, chip, start / stop (the big button), accent, link, title, stat, muted, faint, warning,
error, banner, gamechip, toc; a tile, stat or chip with the property alert=true is drawn as a problem."""
from idle_runner.ui.theme import Palette, palette


def style_sheet(p: Palette | None = None) -> str:
    p = p or palette()
    return f"""
QMainWindow, QWidget {{ background: {p.bg}; color: {p.text}; font-size: 10pt; }}
QLabel, QCheckBox, QWidget#row, QWidget#cards {{ background: transparent; }}
QToolTip {{ background: {p.raised}; color: {p.text}; border: 1px solid {p.line}; padding: 4px 6px; }}
QWidget#rail {{ border-right: 1px solid {p.line}; }}
QToolButton#nav {{ background: transparent; border: 1px solid transparent; border-radius: 10px; padding: 0; }}
QToolButton#nav:hover {{ background: {p.surface}; }}
QToolButton#nav:checked {{ background: {p.raised}; border-color: {p.accent}; }}
QToolButton#nav:focus {{ border-color: {p.accent}; }}
QLabel#version {{ color: {p.muted}; font-size: 8pt; }}
QFrame#card, QFrame#tile {{ background: {p.surface}; border: 1px solid {p.line}; border-radius: 12px; }}
QFrame#tile[alert="true"] {{ background: {p.danger_bg}; border-color: {p.danger}; }}
QFrame#banner {{ background: {p.raised}; border: 1px solid {p.accent}; border-radius: 10px; }}
QFrame#gamechip {{ background: {p.bg}; border-radius: 12px; }}
QPushButton, QToolButton {{ background: {p.raised}; color: {p.text}; border: 1px solid {p.raised};
    border-radius: 8px; padding: 6px 14px; }}
QPushButton:hover, QToolButton:hover {{ background: {p.hover}; }}
QToolButton:checked {{ background: {p.raised}; border-color: {p.accent}; }}
QPushButton:pressed {{ background: {p.bg}; }}
QPushButton:focus {{ border-color: {p.accent}; }}
QPushButton:disabled {{ color: {p.faint}; }}
QPushButton#start, QPushButton#stop {{ font-size: 12pt; font-weight: bold; padding: 8px 20px; border-radius: 10px; }}
QPushButton#start {{ background: {p.ok}; color: {p.on_ok}; border-color: {p.ok}; }}
QPushButton#stop {{ background: {p.danger_bg}; color: {p.danger}; border-color: {p.danger}; }}
QPushButton#start:focus, QPushButton#stop:focus {{ border: 2px solid {p.text}; }}
QPushButton#accent {{ background: transparent; color: {p.accent}; border-color: {p.accent}; font-weight: bold; }}
QPushButton#accent:hover {{ background: {p.raised}; }}
QPushButton#primary {{ background: {p.accent}; color: {p.on_accent}; border-color: {p.accent}; font-weight: bold; }}
QPushButton#chip {{ background: transparent; color: {p.muted}; border: 1px solid {p.line}; border-radius: 11px;
    padding: 3px 12px; font-size: 9pt; }}
QPushButton#chip:checked {{ background: {p.raised}; color: {p.text}; border-color: {p.accent}; }}
QPushButton#link {{ background: transparent; border: none; color: {p.accent}; padding: 2px 0; text-align: left; }}
QPushButton#link:hover {{ text-decoration: underline; }}
QLabel#title {{ font-size: 18pt; font-weight: 600; }}
QLabel#heading {{ font-size: 11pt; font-weight: 600; }}
QLabel#stat {{ color: {p.number}; font-size: 18pt; font-weight: 600; }}
QLabel#stat[alert="true"] {{ color: {p.danger}; }}
QLabel#countdown {{ color: {p.number}; font-size: 12pt; font-weight: 600; }}
QLabel#countdown[back="true"] {{ color: {p.accent}; }}
QLabel#percent {{ color: {p.number}; font-size: 14pt; font-weight: 600; }}
QLabel#muted {{ color: {p.muted}; }}
QLabel#faint {{ color: {p.faint}; }}
QLabel#warning {{ color: {p.warning}; }}
QLabel#error {{ color: {p.danger}; }}
QListWidget#toc {{ background: transparent; border: none; outline: none; }}
QListWidget#toc::item {{ color: {p.muted}; padding: 6px 10px; border-radius: 8px; }}
QListWidget#toc::item:hover {{ background: {p.surface}; color: {p.text}; }}
QListWidget#toc::item:selected {{ background: {p.raised}; color: {p.text}; font-weight: bold; }}
QGroupBox {{ background: {p.surface}; border: 1px solid {p.line}; border-radius: 12px; margin-top: 1.6em;
    padding: 14px 12px 8px 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {p.text}; font-weight: bold;
    font-size: 11pt; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTreeWidget {{
    background: {p.raised}; color: {p.text}; border: 1px solid {p.raised}; border-radius: 8px; padding: 4px 6px;
    selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {p.accent}; }}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{ color: {p.faint}; }}
QTextEdit {{ background: transparent; border: none; selection-background-color: {p.accent};
    selection-color: {p.on_accent}; }}
QComboBox QAbstractItemView {{ background: {p.raised}; color: {p.text}; selection-background-color: {p.accent};
    selection-color: {p.on_accent}; }}
QTreeWidget {{ background: {p.surface}; alternate-background-color: {p.surface}; border: 1px solid {p.line}; }}
QTreeWidget::item:selected {{ background: {p.raised}; color: {p.text}; }}
QHeaderView::section {{ background: {p.surface}; color: {p.muted}; border: none; border-bottom: 1px solid {p.line};
    padding: 4px; font-weight: bold; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; }}
QCheckBox::indicator:checked {{ background: {p.accent}; border: 1px solid {p.accent}; }}
QCheckBox::indicator:unchecked {{ background: {p.raised}; border: 1px solid {p.hover}; }}
QSlider::groove:horizontal {{ background: {p.raised}; height: 6px; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {p.accent}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {p.text}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QProgressBar {{ background: {p.bg}; border: none; border-radius: 5px; max-height: 10px; min-height: 10px;
    text-align: center; }}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 5px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle {{ background: {p.raised}; border-radius: 5px; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {p.hover}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollArea {{ border: none; background: transparent; }}
QMessageBox QLabel {{ background: transparent; }}
"""
