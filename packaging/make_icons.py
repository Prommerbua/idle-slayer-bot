"""Draw every Idle Slayer Bot image from one source (run it again after changing any of them):

    uv run python packaging/make_icons.py

The mark is packaging/mark.svg, the Loop Blade (2026-12-05): a sword through a looping arrow, the slayer that keeps
going on its own, in the window's Catppuccin Mocha colours. The wordmark is "Idle Slayer Bot" with "Bot" in mauve, set
in Bahnschrift (Windows' own; another bold sans where it's missing). Written:
- idle_runner/ui/assets/: icon.png (the window's icon), icon.ico (the Windows exe's, drawn at each size) and
  logo.png (the mark with the wordmark);
- docs/images/: banner.png (the README's, English) and es/banner.png, social-preview.png (the page's share image
  and GitHub's social preview) and es/social-preview.png, favicon-32.png and icon-192.png (the page's icons).
"""
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QPainter, QPainterPath
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from idle_runner.ui.theme import MOCHA  # noqa: E402

ASSETS = ROOT / "idle_runner" / "ui" / "assets"
IMAGES = ROOT / "docs" / "images"
MARK = Path(__file__).with_name("mark.svg")
FONTS = ("Bahnschrift", "Segoe UI", "Inter", "DejaVu Sans")
GROUND = "#11111B"  # Mocha crust: the banners' ground strip


def image(width: int, height: int, colour: str | None = None) -> QImage:
    img = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(colour) if colour else Qt.GlobalColor.transparent)
    return img


def painter(img: QImage) -> QPainter:
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                     | QPainter.RenderHint.SmoothPixmapTransform)
    return p


def draw_mark(p: QPainter, x: float, y: float, size: float) -> None:
    QSvgRenderer(str(MARK)).render(p, QRectF(x, y, size, size))


def mark(size: int) -> QImage:
    """The mark alone at `size` px, see-through around its rounded tile; drawn at that size, never scaled."""
    img = image(size, size)
    p = painter(img)
    draw_mark(p, 0, 0, size)
    p.end()
    return img


def font(px: float, weight: QFont.Weight = QFont.Weight.Bold) -> QFont:
    f = QFont()
    f.setFamilies(list(FONTS))
    f.setPixelSize(round(px))
    f.setWeight(weight)
    return f


def wordmark(p: QPainter, x: float, baseline: float, px: float) -> float:
    """ "Idle Slayer Bot" with "Bot" in mauve, from `x` on `baseline`; returns its width."""
    f = font(px)
    p.setFont(f)
    metrics = QFontMetricsF(f)
    first = "Idle Slayer "
    p.setPen(QColor(MOCHA.text))
    p.drawText(QRectF(x, baseline - metrics.ascent(), 4000, metrics.height()), first)
    p.setPen(QColor(MOCHA.accent))
    p.drawText(QRectF(x + metrics.horizontalAdvance(first), baseline - metrics.ascent(), 4000, metrics.height()), "Bot")
    return metrics.horizontalAdvance(first + "Bot")


def logo() -> QImage:
    """The mark at 64 px with the wordmark beside it, on the window's background."""
    px = 30
    width = 64 + 16 + QFontMetricsF(font(px)).horizontalAdvance("Idle Slayer Bot") + 8
    img = image(round(width), 64, MOCHA.bg)
    p = painter(img)
    draw_mark(p, 0, 0, 64)
    metrics = QFontMetricsF(font(px))
    wordmark(p, 80, 32 + (metrics.ascent() - metrics.descent()) / 2, px)
    p.end()
    return img


def chip(p: QPainter, label: str, x: float, y: float, px: float) -> float:
    """A platform label on a rounded surface0 chip; returns its width."""
    f = font(px, QFont.Weight.DemiBold)
    metrics = QFontMetricsF(f)
    pad_x, pad_y = px * 0.9, px * 0.45
    w, h = metrics.horizontalAdvance(label) + 2 * pad_x, metrics.height() + 2 * pad_y
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), h / 2, h / 2)
    p.fillPath(path, QColor(MOCHA.raised))
    p.setFont(f)
    p.setPen(QColor(MOCHA.number))
    p.drawText(QRectF(x, y, w, h), Qt.AlignmentFlag.AlignCenter, label)
    return w


def banner(width: int, height: int, tagline: str, mark_size: int, title_px: int, tag_px: int) -> QImage:
    """The mark on the left, the wordmark and a tagline beside it, and the two platforms, on Mocha's background
    over a ground strip."""
    img = image(width, height, MOCHA.surface)
    ground = height // 8
    p = painter(img)
    p.fillRect(0, height - ground, width, ground, QColor(GROUND))
    p.fillRect(0, height - ground, width, 3, QColor(MOCHA.raised))
    title, tag = QFontMetricsF(font(title_px)), QFontMetricsF(font(tag_px, QFont.Weight.Normal))
    chip_h = QFontMetricsF(font(tag_px * 0.85, QFont.Weight.DemiBold)).height() + tag_px * 0.85 * 0.9
    gap_title, gap_chips = tag_px * 0.6, tag_px * 1.4
    block_h = title.ascent() + title.descent() + gap_title + tag.height() + gap_chips + chip_h
    gap = mark_size / 6
    block_w = mark_size + gap + max(title.horizontalAdvance("Idle Slayer Bot"), tag.horizontalAdvance(tagline))
    sky = height - ground
    x0, y0 = (width - block_w) / 2, (sky - block_h) / 2
    draw_mark(p, x0, (sky - mark_size) / 2, mark_size)
    x = x0 + mark_size + gap
    wordmark(p, x, y0 + title.ascent(), title_px)
    y = y0 + title.ascent() + title.descent() + gap_title
    p.setFont(font(tag_px, QFont.Weight.Normal))
    p.setPen(QColor(MOCHA.muted))
    p.drawText(QRectF(x, y, width, tag.height()), tagline)
    y += tag.height() + gap_chips
    for label in ("Windows", "Linux"):
        x += chip(p, label, x, y, tag_px * 0.85) + tag_px * 0.6
    p.end()
    return img


def save(img: QImage, path: Path) -> None:
    if not img.save(str(path), "PNG"):
        raise OSError(f"could not write {path}")


def write_ico(path: Path, images: list[QImage]) -> None:
    """A .ico holding each image as a PNG (Windows Vista and later read those at every size)."""
    pngs = []
    for img in images:
        tmp = path.with_suffix(f".{img.width()}.png")
        save(img, tmp)
        pngs.append((img.width(), tmp.read_bytes()))
        tmp.unlink()
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = len(header) + 16 * len(pngs)
    entries, data = b"", b""
    for size, png in pngs:
        side = 0 if size >= 256 else size  # 0 means 256
        entries += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    path.write_bytes(header + entries + data)


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # fonts need one  # noqa: F841
    ASSETS.mkdir(parents=True, exist_ok=True)
    (IMAGES / "es").mkdir(parents=True, exist_ok=True)
    save(mark(256), ASSETS / "icon.png")
    write_ico(ASSETS / "icon.ico", [mark(s) for s in (16, 24, 32, 48, 64, 128, 256)])
    save(logo(), ASSETS / "logo.png")
    save(mark(32), IMAGES / "favicon-32.png")
    save(mark(192), IMAGES / "icon-192.png")
    english, spanish = "Plays Idle Slayer for you, by reading the screen.", "Juega Idle Slayer por ti, mirando la pantalla."
    save(banner(1280, 320, english, 192, 64, 26), IMAGES / "banner.png")
    save(banner(1280, 320, spanish, 192, 64, 26), IMAGES / "es" / "banner.png")
    save(banner(1280, 640, english, 256, 80, 30), IMAGES / "social-preview.png")
    save(banner(1280, 640, spanish, 256, 80, 30), IMAGES / "es" / "social-preview.png")


if __name__ == "__main__":
    main()
