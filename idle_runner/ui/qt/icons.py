"""The window's line icons (24×24 stroke paths), drawn in any colour so they follow the theme."""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "dashboard": '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/>'
                 '<rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
    "settings": '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12"/><circle cx="16" cy="6" r="2"/>'
                '<circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    "tree": '<circle cx="12" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="19" r="2"/>'
            '<path d="M12 7v5M12 12l-6 5M12 12l6 5"/>',
    "activity": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 0 1 4.8 1c0 1.7-2.3 2-2.3 3.5M12 17.5v.01"/>',
    "compact": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
    "expand": '<path d="M15 3h6v6M21 3l-8 8M19 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h5"/>',
    "coffee": '<path d="M4 9h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 10h1.5a2.5 2.5 0 0 1 0 5H17M8 3v3M12 3v3"/>',
    "update": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "minion": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    "blackout": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/>'
                '<path d="M14.5 7a3.2 3.2 0 1 0 2.2 5.2A2.8 2.8 0 0 1 14.5 7z"/>',
    "pin": '<path d="M9 4h6l-1 6 4 3H6l4-3zM12 13v7"/>',
    "play": '<path d="M7 4l13 8-13 8z" fill="currentColor"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5"/>',
}


def svg(name: str, colour: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{colour}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" color="{colour}">'
            f'{PATHS[name].replace("currentColor", colour)}</svg>')


def icon(name: str, colour: str, size: int = 40) -> QIcon:
    """The icon `name` in `colour` (#RRGGBB), drawn at `size` px (Qt scales it down)."""
    renderer = QSvgRenderer(QByteArray(svg(name, colour).encode()))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return QIcon(pixmap)
