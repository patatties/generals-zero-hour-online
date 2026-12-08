"""Overview grid of stillshots.ps1 shots: one row per view, columns original / new at RTS distance and zoomed in.

    python overview.py <shot dir> <label> <out.png> [--name "F-16"] [--views front,front34,side,rear34,rear]
                       [--zooms rts,close] [--crop 0.12] [--width 560]

Reads <shot dir>/original_<zoom>_<view>.png and <label>_<zoom>_<view>.png. --crop cuts that fraction off the bottom
(the control bar) before scaling. Needs Pillow.
"""
import argparse, os
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("label")
ap.add_argument("out")
ap.add_argument("--name", default=None)
ap.add_argument("--views", default="front,front34,side,rear34,rear")
ap.add_argument("--zooms", default="rts,close")
ap.add_argument("--crop", type=float, default=0.0)
ap.add_argument("--width", type=int, default=560)
a = ap.parse_args()

VIEW_NAMES = {"front": "front", "front34": "front 3/4", "side": "side", "rear34": "rear 3/4", "rear": "rear"}
ZOOM_NAMES = {"rts": "RTS distance", "close": "zoomed"}
name = a.name or a.label
views = a.views.split(",")
zooms = a.zooms.split(",")
cols = [(z, who) for z in zooms for who in ("original", a.label)]


def font(size):
    for f in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


tiles = {}
th = None
for v in views:
    for z, who in cols:
        p = os.path.join(a.dir, f"{who}_{z}_{v}.png")
        im = Image.open(p).convert("RGB")
        if a.crop:
            im = im.crop((0, 0, im.width, int(im.height * (1 - a.crop))))
        im = im.resize((a.width, int(im.height * a.width / im.width)), Image.LANCZOS)
        th = im.height
        tiles[(v, z, who)] = im
gap, head = 6, 44
W = len(cols) * a.width + (len(cols) + 1) * gap
H = head + len(views) * (th + gap) + gap
sheet = Image.new("RGB", (W, H), (28, 28, 30))
d = ImageDraw.Draw(sheet)
fh, fl = font(22), font(17)
for i, (z, who) in enumerate(cols):
    x = gap + i * (a.width + gap)
    d.text((x + 8, 10), f"{'original' if who == 'original' else name}, {ZOOM_NAMES.get(z, z)}", fill=(235, 235, 235), font=fh)
for r, v in enumerate(views):
    y = head + r * (th + gap)
    for i, (z, who) in enumerate(cols):
        x = gap + i * (a.width + gap)
        sheet.paste(tiles[(v, z, who)], (x, y))
        t = VIEW_NAMES.get(v, v)
        tw = d.textlength(t, font=fl)
        d.rectangle((x + 4, y + 4, x + 14 + tw, y + 28), fill=(0, 0, 0))
        d.text((x + 9, y + 5), t, fill=(255, 255, 255), font=fl)
sheet.save(a.out)
print("overview", a.out, sheet.size)
