"""The short moving picture for the README out of the film: the best scenes, a little faster.

    python tools/film_preview.py media/ru/demo.mp4 media/ru/demo.webp        # needs ffmpeg

The usual encoders blend a frame with the one before it and leave smudges after a camera move. Here every frame
repaints the rectangle that has changed, opaque, so nothing of the previous one shines through.
"""
import io
import struct
import subprocess
import sys

from PIL import Image, ImageChops

CUTS = ((0.2, 7.6), (18.0, 23.5), (30.0, 43.8), (52.4, 61.8), (62.4, 68.3), (74.0, 80.6))    # seconds of the film
W, H, FPS, SPEED, QUALITY = 1200, 675, 12, 1.15, 55
NOISE = 7               # differences up to this come from the video's compression, not from the picture


def frames(src):
    pick = "+".join(f"between(t,{a},{b})" for a, b in CUTS)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf",
                           f"select='{pick}',setpts=N/30/TB/{SPEED},fps={FPS},scale={W}:{H}:flags=lanczos",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    while len(raw := ff.stdout.read(W * H * 3)) == W * H * 3:
        yield Image.frombytes("RGB", (W, H), raw)


def chunk(name, data):
    return name + struct.pack("<I", len(data)) + data + b"\0" * (len(data) % 2)


def u24(n):
    return struct.pack("<I", n)[:3]


def still(img):
    """The picture as a bare VP8 chunk."""
    out = io.BytesIO()
    img.save(out, "WEBP", quality=QUALITY, method=6)
    data = out.getvalue()
    at = data.index(b"VP8 ")
    return data[at:at + 8 + struct.unpack("<I", data[at + 4:at + 8])[0] + struct.unpack("<I", data[at + 4:at + 8])[0] % 2]


def main(src, out):
    parts, shown, tick = [], None, round(1000 / FPS)       # parts: [x, y, w, h, ms, picture]
    for img in frames(src):
        if shown is None:
            box = (0, 0, W, H)
        else:
            diff = ImageChops.difference(img, shown).split()
            peak = ImageChops.lighter(ImageChops.lighter(diff[0], diff[1]), diff[2])
            box = peak.point(lambda v: 255 if v > NOISE else 0).getbbox()
            if box is None:                                 # nothing moved: the last picture stays longer
                parts[-1][4] += tick
                continue
            box = (box[0] & ~1, box[1] & ~1, box[2], box[3])    # the format counts offsets in twos
        part = img.crop(box)
        parts.append([box[0], box[1], *part.size, tick, still(part)])
        shown = shown or img.copy()
        shown.paste(part, box[:2])
    body = b"WEBP" + chunk(b"VP8X", b"\x02\0\0\0" + u24(W - 1) + u24(H - 1)) + chunk(b"ANIM", b"\0\0\0\xff\0\0")
    for x, y, w, h, ms, data in parts:
        body += chunk(b"ANMF", u24(x // 2) + u24(y // 2) + u24(w - 1) + u24(h - 1) + u24(ms) + b"\x02" + data)
    with open(out, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", len(body)) + body)
    print(f"{out}: {len(parts)} pictures, {sum(p[4] for p in parts) / 1000:.0f} s, {(len(body) + 8) / 1e6:.1f} MB")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
