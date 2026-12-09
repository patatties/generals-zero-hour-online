"""Paints the Abrams atlas (abrams.py, version 4) in the realism mod's shared style 2 (style.py), in a clean light
desert sand ("us_sand", defined here): almost cream on the tops, warm tan on the sides, not grey and hardly dirty.

What this file draws: deck, glacis, skirt and turret seams and bolt rows, grille slats, road wheel bolt circles; the
decals of the owner's reference photo: a big bold dark "L4" stencil on the rear half of each side skirt and a big
dark corner-bracket square on each turret side (both left out with --hc brackets, where they are team-coloured
boards), small bumper codes front and rear; and the colours of the crew (olive uniforms, CVC helmets, faces) and of
the stowage (olive tarp roll, khaki and green packs and bags), which are face groups of the turret mesh.

Input: the baked maps and GEO from abrams.py. Output: HxWx3 float images, top row first.
    python abrams_sand_paint.py <bake.npz> <outdir> [variants]   paints from saved bakes (needs Pillow)
"""
import numpy as np

import style
import weather
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
G_UNIFORM, G_SKIN, G_HELMET, G_TARP, G_KHAKI, G_GREEN = 40, 41, 42, 43, 44, 45

# light, clean desert sand: the hue runs from a warm brown shadow to cream; values a little lighter on the sides
# than the Paladin's khaki (the photo's tank is light all over) but with the same light tops, so it sits with the
# other USA units
SCHEME = style.scheme(
    "us_sand",
    [(0.20, 0.14, 0.08), (0.38, 0.28, 0.17), (0.55, 0.43, 0.28), (0.70, 0.58, 0.41), (0.83, 0.72, 0.54),
     (0.93, 0.85, 0.69), (0.98, 0.94, 0.84)],
    top_q=[0.50, 0.68, 0.80, 0.86, 0.90], side_q=[0.25, 0.35, 0.45, 0.53, 0.61])
# crew and stowage colours (multiplied with the light like the other paint classes)
GROUP_RGB = {G_UNIFORM: (0.36, 0.37, 0.25), G_SKIN: (0.78, 0.58, 0.44), G_HELMET: (0.30, 0.32, 0.22),
             G_TARP: (0.40, 0.39, 0.25), G_KHAKI: (0.58, 0.51, 0.35), G_GREEN: (0.33, 0.37, 0.23)}
# the weathering standard (weather.py), with desert dirt: dust and dried earth a warm brown, darker than the paint
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11), fade=0.5)
CODE = "1-35AR"
NUMBER = "A12"


def bracket_mask(u, v, h, arm, lw):
    """Four corner brackets of a square (half size h) centred at (0, 0): arms 'arm' long, lines 'lw' wide."""
    du, dv = np.abs(u), np.abs(v)
    inside = (du <= h) & (dv <= h)
    a = (du >= h - lw) & (dv >= h - arm)
    b = (dv >= h - lw) & (du >= h - arm)
    return inside & (a | b)


def detail(c: Canvas):
    g = c.geo
    ids = g["obj_ids"]
    body = c.cov & (c.paint == BODY)
    chassis = body & (c.obj == ids["CHASSIS"])
    hull = chassis & (c.group == 0)
    skirt = chassis & (c.group > 0) & (c.group < 40)
    tur = body & np.isin(c.obj, [ids["TURRET"], ids["LASER"]]) & (c.group < 40)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    t_z1 = g["t_z1"]
    brackets_hc = g["hc_option"] == "brackets"

    # ---- hull deck and glacis
    deck = hull & c.top(0.9) & (z > -0.35)
    c.seam(_nearest(x, [1.95, -1.18, -2.33]), deck & (ay < 1.70))
    c.seam(_nearest(ay, [1.06]) * sy, deck & (x < 1.9) & (x > -3.9))
    c.bolts(_periodic(x, 0.30, 0.0), (ay - 1.12), deck & (np.abs(ay - 1.12) < 0.05) & (x > -2.3) & (x < 1.9), r=0.02)
    gla = deck & (x > 1.95)
    c.seam(_nearest(x, [3.15]), gla & (ay < 1.70))
    c.seam(_nearest(ay, [0.62]) * sy, gla)
    c.bolts(_periodic(ay, 0.26, 0.13), x - 2.01, deck & (np.abs(x - 2.01) < 0.05) & (ay < 1.66), r=0.02)
    r = np.hypot(x - 2.55, y)
    c.seam(r - 0.34, hull & (r < 0.42) & (z > -0.15))
    # engine access panels: hinge lines
    acc = hull & c.top(0.9) & (x < -1.2) & (x > -2.2)
    c.seam(_nearest(ay, [0.32, 1.38]) * sy, acc)
    # grilles: deck grille slats across, rear exhaust grille slats horizontal
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    c.fill(tg & (np.abs(_periodic(x, 0.09)) < 0.022), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(x, 0.09) - 0.035) < 0.008), "lite", 0.30)
    rg = gr & ~c.top(0.8)
    c.fill(rg & (np.abs(_periodic(z, 0.06)) < 0.017), "dark", 0.95)
    c.fill(rg & (np.abs(_periodic(z, 0.06) - 0.028) < 0.007), "lite", 0.22)
    # bumper codes, front and rear (small, dark)
    fr = hull & c.front(0.7) & (x > 3.8)
    style.text(c, -y, z, CODE, 0.80, -0.56, 0.10, fr & (y > 0))
    style.text(c, -y, z, NUMBER, -0.80, -0.56, 0.10, fr & (y < 0), align="right")
    rr = (hull | skirt) & c.rear(0.7) & (x < -3.8)
    style.text(c, y, z, NUMBER, 0.95, -0.14, 0.10, rr & (y < 0))

    # ---- side skirts: bolt rows along top and bottom, vertical panel seams, the heavy section's armour seam;
    # the big "L4" on the rear half
    so = skirt & c.side(0.8) & (ay > 1.76)
    c.bolts(_periodic(x, 0.30, 0.05), z - (-0.14), so & (np.abs(z + 0.14) < 0.05), r=0.022)
    c.bolts(_periodic(x, 0.30, 0.05), z - (-0.89), so & (np.abs(z + 0.89) < 0.05), r=0.022)
    c.seam(_nearest(x, [3.30, 2.68, 2.05, 0.75, -0.55, -3.10]), so & (z < -0.16) & (z > -0.87), w=0.014)
    if not brackets_hc:
        xc, z0, h = g["l4"]
        # bold, without the sprayed-stencil bridges (they break up at RTS distance)
        u0 = -xc * sy - style.text_width("L4", h) / 2
        c.decal(so & style.text_mask(-x * sy, z, "L4", u0, z0, h, stencil=False), style.BLACK_INK)

    # ---- turret
    tside = tur & c.side(0.6) & (z > 0.18) & (z < t_z1 - 0.01) & (ay > 1.55) & (ay < 1.86)
    c.bolts(_periodic(x, 0.30, 0.0), z - 0.29, tside & (np.abs(z - 0.29) < 0.04) & (x < 0.40) & (x > -1.9), r=0.02)
    c.seam(_nearest(x, [-1.10]), tside & (z > 0.22))
    if not brackets_hc:
        bx, bz, bh = g["bracket"]
        c.decal(tside & bracket_mask(x - bx, z - bz, bh, g["bracket_arm"], g["bracket_lw"]), style.BLACK_INK)
    # front cheeks: a bolted armour plate outline, a horizontal joint
    cheek = tur & (c.nx > 0.35) & (ay > 0.45) & (z > 0.05) & (z < t_z1 - 0.01)
    c.seam(z - 0.55, cheek, w=0.012)
    c.bolts(_periodic(ay, 0.24, 0.0) * sy, z - 0.80, cheek & (np.abs(z - 0.80) < 0.04), r=0.02)
    # roof: seam behind the cheeks, centre weld, the two ammunition blow-off panels on the bustle
    roof = tur & c.top(0.9) & (z > t_z1 - 0.02)
    c.seam(x - 1.20, roof & (x > 1.0) & (ay < 1.5))
    c.seam(y, roof & (x > -1.4) & (x < 1.2), w=0.008, k=0.45)
    for cy in (0.70, -0.70):
        inside = c.rect(x, y, -2.15, cy, 0.48, 0.48, roof)
        on = roof & (np.abs(inside + 0.06) < 0.04)
        c.bolts(np.where(np.abs(np.abs(x + 2.15) - 0.42) < 0.04, _periodic(y, 0.21, cy), _periodic(x, 0.21, -2.15)),
                np.where(np.abs(np.abs(x + 2.15) - 0.42) < 0.04, x - (-2.15 + 0.42 * np.sign(x + 2.15)),
                         y - (cy + 0.42 * np.sign(y - cy))), on, r=0.02)
    # bustle rear plate: bolts
    brear = tur & c.rear(0.7) & (x < -2.8)
    c.bolts(_periodic(y, 0.30, 0.0), z - 0.70, brear & (np.abs(z - 0.70) < 0.05), r=0.02)

    # ---- stowage: webbing straps over the packs and bags
    pk = c.cov & np.isin(c.group, [G_KHAKI, G_GREEN])
    c.fill(pk & (np.abs(_periodic(y, 0.25, 0.0)) < 0.025) & (x < -2.9), "strap", 1.0)
    c.fill(pk & (np.abs(_periodic(x, 0.17, 0.0)) < 0.022) & (x > -2.0), "strap", 1.0)
    roll = c.cov & (c.group == G_TARP)
    c.fill(roll & (np.abs(_periodic(y, 0.62, 0.0)) < 0.012), "dark", 0.35)

    # ---- gun: thermal sleeve straps
    gun = body & (c.obj == ids["BARREL01"])
    c.seam(_periodic(x, 0.40, 0.10), gun & (x > 3.05) & (x < 5.55), w=0.012, k=0.45)

    # ---- road wheels and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], 0.25) for wx in g["road_x"]] + [(g["idler"][0], g["idler"][1], g["idler"][2] - 0.06)]
    wo = c.cov & c.side(0.8) & (ay > 1.60) & (c.obj == ids["CHASSIS"])
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx, wz, wr in wheels:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wz, uz)
    disc = wo & (best < 0.25) & (c.paint == BODY)
    c.seam(best - 0.205, disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    a10 = ((ang / (2 * np.pi) * 10) % 1.0 - 0.5) * (2 * np.pi / 10) * 0.15
    c.bolts(a10, best - 0.15, disc & (np.abs(best - 0.15) < 0.035), r=0.018)


def _extra(c, col, s):
    """The crew and stowage colours, with the surface's light."""
    sh = np.clip(s, 0, 1.6)[..., None]
    for grp, rgb in GROUP_RGB.items():
        m = (c.cov & (c.group == grp))[..., None]
        col = np.where(m, np.array(rgb, np.float32) * (0.40 + 0.85 * sh), col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    return style.compose(c, variant, layers=[(SCHEME, None)], body_paints=(BODY,), extra=_extra, weather=WEATHER)


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    z = np.load(sys.argv[1])
    maps = {k: z[k] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
