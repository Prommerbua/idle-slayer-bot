"""The window's style sheet, from the game's colours (ui/theme.py). Widgets pick their look by object name:
start / stop (the big button), support, link, title, stat, muted, warning."""
from idle_runner.ui.theme import PALETTE, Palette


def style_sheet(p: Palette = PALETTE) -> str:
    return f"""
QMainWindow, QWidget {{ background: {p.bg}; color: {p.text}; font-size: 10pt; }}
QListWidget {{ background: {p.bg}; border: none; outline: none; }}
QListWidget::item {{ color: {p.muted}; padding: 9px 18px; }}
QListWidget::item:hover {{ background: {p.surface}; color: {p.text}; }}
QListWidget::item:selected {{ background: {p.raised}; color: {p.text}; font-weight: bold; }}
QGroupBox {{ background: {p.surface}; border: 2px solid {p.frame}; margin-top: 1.4em; padding: 12px 10px 8px 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; color: {p.text}; font-weight: bold; }}
QGroupBox QWidget {{ background: {p.surface}; }}
QPushButton {{ background: {p.raised}; color: {p.text}; border: 1px solid {p.raised}; padding: 5px 12px; }}
QPushButton:hover {{ background: #3F3048; }}
QPushButton:pressed {{ background: {p.bg}; }}
QPushButton:focus {{ border-color: {p.frame}; }}
QPushButton:disabled {{ color: {p.muted}; }}
QPushButton#start, QPushButton#stop {{ color: #FFFFFF; font-size: 15pt; font-weight: bold; padding: 10px 28px; }}
QPushButton#start {{ background: {p.ok}; }}
QPushButton#start:hover {{ background: #0E8E2E; }}
QPushButton#stop {{ background: {p.danger}; }}
QPushButton#stop:hover {{ background: #C41010; }}
QPushButton#support {{ background: {p.gold}; color: {p.on_gold}; font-weight: bold; padding: 7px 12px; }}
QPushButton#support:hover {{ background: #F7D27A; }}
QPushButton#link {{ background: transparent; border: none; color: {p.accent}; padding: 2px 0; text-align: left; }}
QPushButton#link:hover {{ text-decoration: underline; }}
QLabel#title {{ font-size: 17pt; font-weight: bold; }}
QLabel#stat {{ color: {p.gold}; font-size: 20pt; font-weight: bold; }}
QLabel#muted {{ color: {p.muted}; }}
QLabel#warning {{ color: {p.warning}; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit, QTreeWidget {{
    background: {p.raised}; color: {p.text}; border: 1px solid {p.raised}; padding: 4px;
    selection-background-color: {p.accent}; selection-color: #FFFFFF; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {p.frame}; }}
QTextEdit {{ background: {p.surface}; border: none; }}
QComboBox QAbstractItemView {{ background: {p.raised}; color: {p.text}; selection-background-color: {p.accent}; }}
QTreeWidget {{ background: {p.surface}; alternate-background-color: {p.surface}; }}
QTreeWidget::item:selected {{ background: {p.raised}; color: {p.text}; }}
QHeaderView::section {{ background: {p.raised}; color: {p.muted}; border: none; padding: 4px; font-weight: bold; }}
QCheckBox::indicator:checked {{ background: {p.ok}; border: 1px solid {p.frame}; }}
QCheckBox::indicator:unchecked {{ background: {p.raised}; border: 1px solid {p.frame}; }}
QSlider::groove:horizontal {{ background: {p.raised}; height: 6px; }}
QSlider::handle:horizontal {{ background: {p.frame}; width: 12px; margin: -5px 0; }}
QScrollBar {{ background: {p.bg}; }}
QScrollBar::handle {{ background: {p.raised}; min-height: 20px; min-width: 20px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollArea {{ border: none; }}
"""
