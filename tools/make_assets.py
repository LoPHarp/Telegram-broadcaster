"""Generates the app icon (png/ico) and the noise texture. Run once; outputs are committed."""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "rassylka" / "assets"
OUT.mkdir(parents=True, exist_ok=True)


def icon(size=512):
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.22), fill=(23, 23, 26, 255))
    # brushed steel rim
    for i in range(6):
        c = 200 - i * 14
        d.rounded_rectangle([i, i, s - 1 - i, s - 1 - i], radius=int(s * 0.22) - i, outline=(c, c + 3, c + 8, 255))
    # paper plane: red wing + silver wing
    p = lambda x, y: (int(x * s), int(y * s))  # noqa: E731
    d.polygon([p(.18, .50), p(.82, .22), p(.46, .60)], fill=(230, 57, 70, 255))
    d.polygon([p(.46, .60), p(.82, .22), p(.62, .80)], fill=(201, 204, 209, 255))
    d.polygon([p(.46, .60), p(.62, .80), p(.48, .78)], fill=(138, 141, 147, 255))
    return img


ic = icon()
ic.save(OUT / "icon.png")
ic.save(OUT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

rnd = random.Random(1)
n = Image.new("L", (256, 256))
n.putdata([rnd.randint(0, 255) for _ in range(256 * 256)])
Image.merge("RGBA", (n, n, n, Image.new("L", (256, 256), 255))).save(OUT / "noise.png")
print("ok", OUT)
