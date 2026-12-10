"""Paints the GCZ-110-style engineering vehicle's atlas (chinadozer.py) in the realism mod's shared style 2 (style.py:
the Zero Hour originals' stylised, comic-like look; pure numpy, no Blender), plain PLA olive (pla_green) like EA's
China vehicles.

This file only draws the vehicle's own detail: deck and glacis seams and bolt rows, grille slats, skirt bolt rows,
the cab's seams and door outline, road wheel rims and bolt circles, and the decals: a big red star with a cream rim in
the middle of the blade, yellow/black hazard stripes on the blade's ends, bumper codes "2-14" / "PLA" on the blade
and "2-14" on the rear plate; a red star with a cream rim and the white number "605" on both cab sides, "605" on the
cab rear; red forward chevrons and a red-white band on the excavator boom, hazard stripes on the excavator bucket,
red bands on the fuel drums, hazard stripes at the tow points.

Side text reads left to right seen from outside on both sides (u = -x on the left side (+y), +x on the right side);
front u = +y, rear u = -y.

Input: the baked maps and GEO from chinadozer.py. Output: HxWx3 float images, top row first.
    python chinadozer_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (chinadozer.py)
OBJ_CHASSIS, OBJ_WHEELS_L, OBJ_WHEELS_R, OBJ_EXCAV, OBJ_ARMS, OBJ_BLADE, OBJ_HC01, OBJ_HC02 = range(8)
SCHEME = "pla_green"
NUMBER = "605"
CODE = "2-14"
G_DRUM_L, G_DRUM_R, G_XBUCKET = 10, 11, 14


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    exc = body & (c.obj == OBJ_EXCAV)
    bl = body & (c.obj == OBJ_BLADE)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    deck, hw = g["deck"], g["hw"]
    cx0, cx0t, cx1, cyr, cyl, cz1 = g["cab"]
    bxc, bzb, bh, bhalf, wing_y = g["blade"]
    red, white, cream = style.RED, style.WHITE, style.CREAM

    # ---- deck: seams across, bolt rows along the edges; glacis bolt row; grille slats
    top = ch & c.top(0.9) & (np.abs(z - deck) < 0.03)
    c.seam(_nearest(x, [-2.45, 0.45]), top & ((y < cyr - 0.05) | (y > cyl + 0.02) | (x < cx1 - 0.05)))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.60, top & (np.abs(ay - 1.60) < 0.035), r=0.022)
    gla = ch & c.top(0.6) & ~c.top(0.97) & (x > g["x_glacis"])
    c.bolts(_periodic(y, 0.22, 0.11), x - (g["x_glacis"] + 0.08), gla & (np.abs(x - g["x_glacis"] - 0.08) < 0.04),
            r=0.022)
    gr = c.cov & (c.paint == GRILLE)
    c.fill(gr & (np.abs(_periodic(y, 0.08)) < 0.02), "dark", 0.92)
    c.fill(gr & (np.abs(_periodic(y, 0.08) - 0.035) < 0.008), "lite", 0.30)

    # ---- sponson sides and skirts: bolt rows
    sp = ch & c.side(0.8) & (ay > hw - 0.02) & (ay < hw + 0.02) & (z > 1.10)
    c.bolts(_periodic(x, 0.30, 0.0), z - 1.50, sp & (np.abs(z - 1.50) < 0.03), r=0.02)
    sk = ch & c.side(0.8) & (ay > g["skirt_y"] + 0.03) & (z < 1.10)
    c.bolts(_periodic(x, 0.25, 0.1), z - 1.02, sk & (np.abs(z - 1.02) < 0.03), r=0.02)
    c.bolts(_periodic(x, 0.25, 0.1), z - 0.62, sk & (np.abs(z - 0.62) < 0.03), r=0.02)

    # ---- cab: seams, the red star and the number on both sides, the number on the rear
    incab = (x > cx1 - 0.02) & (x < cx0 + 0.02) & (z > deck + 0.40) & (z < cz1 - 0.02)
    left = ch & (c.ny > 0.85) & (y > cyl - 0.12) & (y < cyl + 0.02) & incab
    right = ch & (c.ny < -0.85) & (y > cyr - 0.02) & (y < cyr + 0.12) & incab
    for s, sel, star_x in ((1, left, -0.45), (-1, right, -0.72)):
        style.small_star(c, -(x - star_x) * s, z - 2.33, 0.22, sel & (np.abs(x - star_x) < 0.32), colour=red,
                         ring=cream)
        style.text(c, -x * s, z, NUMBER, 1.55 * s, 2.19, 0.28, sel & (x < -1.10), colour=white, align="center")
        c.seam(_nearest(x, [-1.95]), sel & (z > 2.55), w=0.012)
    croof = ch & c.top(0.9) & (np.abs(z - cz1 - 0.05) < 0.02)
    c.bolts(_periodic(x, 0.22, 0.0), (y - cyl) + 0.06, croof & (np.abs(y - cyl + 0.06) < 0.03), r=0.02)
    c.bolts(_periodic(x, 0.22, 0.0), (y - cyr) - 0.06, croof & (np.abs(y - cyr - 0.06) < 0.03), r=0.02)
    crear = ch & c.rear(0.7) & (np.abs(x - cx1) < 0.08) & (z > deck + 0.05)
    style.text(c, -y, z, NUMBER, -0.25, 2.50, 0.22, crear & (y < 0.56) & (y > -0.08), colour=white, align="center")
    door = np.maximum(np.abs(y - 0.95) - 0.33, np.abs(z - 2.30) - 0.53)
    c.seam(door, ch & c.rear(0.7) & (x < cx1) & (np.abs(door) < 0.05), w=0.012)

    # ---- blade front: the big red star, hazard ends, bumper codes; cutting edge bolts
    face = bl & (c.nx > 0.3)
    zc = bzb + 0.66
    style.small_star(c, y, z - zc, 0.32, face & (ay < 0.44), colour=red, ring=cream)
    style.hazard(c, ay - 1.52, z - (bzb + 0.66), 0.36, 0.60, face, width=0.18)
    style.text(c, y, z, CODE, 0.72, bzb + 0.30, 0.12, face & (y > 0.45) & (y < 1.0), colour=white, align="center")
    style.text(c, y, z, "PLA", -0.72, bzb + 0.30, 0.12, face & (y < -0.45) & (y > -1.0), colour=white,
               align="center")
    edge = c.cov & (c.obj == OBJ_BLADE) & (c.paint == METAL) & (c.nx > 0.3)
    c.bolts(_periodic(y, 0.30, 0.15), z - (bzb + 0.05), edge & (np.abs(z - bzb - 0.05) < 0.03), r=0.02)

    # ---- rear plate: bumper code, hazard stripes at the tow points; fuel drums: red bands
    rr = ch & c.rear(0.7) & (x < g["x_rear"] + 0.02)
    style.text(c, -y, z, CODE, 0.0, 0.74, 0.12, rr & (ay < 0.40) & (z < 1.02), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, -y + s * 0.75, z - 0.70, 0.16, 0.10, body & c.rear(0.5) & (x < g["x_rear"] + 0.01))
        style.hazard(c, y - s * 0.45, z - 0.98, 0.14, 0.10, body & c.front(0.5) & (x > g["x_nose"] - 0.01))
    drum = ch & np.isin(c.group, [G_DRUM_L, G_DRUM_R])
    c.decal(drum & (np.abs(ay - 0.76) < 0.07), red)

    # ---- excavator: red forward chevrons on the boom sides, a red-white band, hazard stripes on the bucket
    (kx, kz), (ex_, ez) = g["boom"][1], g["boom"][2]
    zl = kz + (kx - x) / (kx - ex_) * (ez - kz)
    boom = exc & (x < kx - 0.15) & (x > ex_ + 0.15) & (np.abs(z - zl) < 0.20)
    for k, xc in enumerate((-0.40, -0.68)):
        style.chevron(c, z - zl, x - xc, 0.17, boom & c.side(0.8) & (np.abs(x - xc) < 0.16), colour=red)
    c.decal(boom & (np.abs(x + 1.45) < 0.11), red)
    c.decal(boom & (np.abs(np.abs(x + 1.45) - 0.14) < 0.025), white)
    bk = exc & (c.group == G_XBUCKET) & c.side(0.8)
    bx, bz = g["stick"][1]
    style.hazard(c, x - bx, z - bz, 0.60, 0.60, bk, width=0.12)

    # ---- road wheels and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], g["wheel_r"]) for wx in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.62) & np.isin(c.obj, [OBJ_WHEELS_L, OBJ_WHEELS_R])
    best = np.full(x.shape, 9.0, np.float32)
    rad = np.full(x.shape, 1.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx, wz, wr in wheels:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best)
        rad = np.where(sel, wr, rad)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wz, uz)
    disc = wo & (best < rad - 0.04) & (c.paint == BODY)
    c.seam(best - (rad - 0.075), disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = rad * 0.42
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team-colour parts: straps over the roof panel and the blade's spill plate
    hc = c.cov & (c.obj >= OBJ_HC01)
    panel = hc & (c.paint == TARP) & c.top(0.8)
    c.fill(panel & (np.abs(_periodic(x + y, 0.45)) < 0.014), "dark", 0.30)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return style.compose(c, variant, layers=[(SCHEME, None)], weather=WEATHER)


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
