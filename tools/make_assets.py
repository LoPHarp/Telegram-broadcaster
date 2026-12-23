"""Generates the app icon (png / ico, from rassylka/assets/icon.svg) and the noise texture. Outputs are committed.

    QT_QPA_PLATFORM=offscreen python tools/make_assets.py
"""
import io
import random
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

OUT = Path(__file__).resolve().parents[1] / "rassylka" / "assets"
app = QGuiApplication([])


def icon(size: int) -> Image.Image:
    im = QImage(size, size, QImage.Format.Format_ARGB32)
    im.fill(Qt.GlobalColor.transparent)
    p = QPainter(im)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(str(OUT / "icon.svg")).render(p, QRectF(0, 0, size, size))
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    im.save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data())))


icon(512).save(OUT / "icon.png")
SIZES = (16, 24, 32, 48, 64, 128, 256)
icon(256).save(OUT / "icon.ico", sizes=[(s, s) for s in SIZES], append_images=[icon(s) for s in SIZES[:-1]])

rnd = random.Random(1)
n = Image.new("L", (256, 256))
n.putdata([rnd.randint(0, 255) for _ in range(256 * 256)])
Image.merge("RGBA", (n, n, n, Image.new("L", (256, 256), 255))).save(OUT / "noise.png")
print("ok", OUT)
