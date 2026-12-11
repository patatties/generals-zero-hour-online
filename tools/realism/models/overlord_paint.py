"""Paints the Type 99A (overlord.py) in the realism mod's shared style (style.py: the Zero Hour originals' stylised,
comic-like look; pure numpy, no Blender): plain PLA olive (scheme pla_green), as EA's China tanks.

Two atlases: the tank (paint_tank) and the three add-ons (paint_addons: gattling station, propaganda tower, battle
bunker). This file draws only the unit's own detail: ERA block seams, deck grilles, skirt panel seams and bolts, the
decals (red stars with a cream ring on the hull front, turret and add-ons; white three-digit tactical numbers; bumper
codes; red "<" chevrons and a red band on the barrels like EA's Overlord; red/white bands on the tower mast; hazard
stripes on the tow hooks and the gattling mount). Team colour is geometry (HOUSECOLOR* meshes), not paint.

    python overlord_paint.py <bake_tank.npz|bake_addons.npz> <outdir> [variants]   (tuning; needs Pillow)
"""
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# bake object order (overlord.py)
T_CHASSIS, T_TURRET, T_GUN, T_RADAR, T_HC02, T_HC03, T_HCGUN = range(7)
A_GATBASE, A_GATTUR, A_GATEL, A_GATBAR, A_SPEAKER, A_BUNKER, A_HCRING, A_HCSIDE, A_HCSPK, A_HCBUNK = range(10)
SCHEME = "pla_ea"               # china_style (compose sets it)
UNIT_NO = "317"


def star(c, u, v, R, where):
    style.small_star(c, u, v, R, where, colour=style.RED, ring=style.CREAM)


def detail_tank(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    x, y, z = c.x, c.y, c.z
    ay, sy = np.abs(y), np.sign(y)
    hull = body & (c.obj == T_CHASSIS)
    tur = body & (c.obj == T_TURRET)
    gun = c.cov & (c.obj == T_GUN)
    roof = g["roof"]

    # ---- hull: roof seams and bolts, glacis ERA block outlines, deck grille slats
    deck = hull & c.top(0.9) & (np.abs(z - roof) < 0.03)
    c.seam(_nearest(x, [1.45, -1.40, -3.05]), deck & (ay < 1.65))
    c.seam(_nearest(ay, [1.05]) * sy, deck & (x < 2.1))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.60, deck & (np.abs(ay - 1.60) < 0.03), r=0.022)
    gla = hull & (c.nz > 0.2) & (c.nz < 0.9) & (x > 2.2)
    c.seam(_periodic(y, 0.68, -1.36 + 0.34), gla, w=0.016)
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    c.fill(tg & (np.abs(_periodic(x, 0.09)) < 0.022), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(x, 0.09) - 0.035) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.8)
    c.fill(vg & (np.abs(_periodic(z, 0.07)) < 0.018), "dark", 0.95)
    # lower front plate: the red star and bumper codes; hazard stripes on the tow hooks
    fr = hull & c.front(0.6) & (x > g["hull_f"] - 0.50) & (z < 1.12)
    star(c, y, z - 0.80, 0.20, fr & (ay < 0.34))
    style.text(c, y, z, "2-14", 0.78, 0.86, 0.11, fr & (y > 0.4), align="center")
    style.text(c, y, z, "2-14", -0.78, 0.86, 0.11, fr & (y < -0.4), align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.62, z - 0.78, 0.12, 0.10, hull & c.front(0.5) & (x > g["hull_f"] - 0.45))
        style.hazard(c, -y + s * 0.62, z - 0.86, 0.10, 0.10, hull & c.rear(0.6) & (x < g["hull_r"] - 0.12))
    rr = hull & c.rear(0.6) & (x < g["hull_r"] + 0.02) & (z > 1.45)
    style.text(c, -y, z, "2-14", 0.0, 1.50, 0.11, rr & (ay < 0.6), align="center")
    # fuel drums: two red bands each
    drum = hull & (x < g["hull_r"] - 0.05) & (z > 1.0) & (z < 1.64) & (ay > 0.10)
    style.stripe(c, drum & (np.abs(_nearest(ay, [0.45, 1.20])) < 0.035), style.RED)

    # ---- skirts: panel seams, bolt rows, the big tactical number on the rear panels, a red arrow at the front
    s0, z0, z1 = g["skirt"]
    sk = hull & c.side(0.8) & (ay > s0 - 0.01) & (z > z0) & (z < z1)
    c.seam(_periodic(x, 1.0, 3.45 - 0.985), sk, w=0.012)
    c.bolts(_periodic(x, 0.24, 0.0), z - (z0 + 0.06), sk & (np.abs(z - (z0 + 0.06)) < 0.03), r=0.02)
    num = sk & (x < 0.45) & (x > -2.6)
    style.text(c, -x, z, UNIT_NO, 1.15, 0.78, 0.30, num & (y > 0), colour=style.WHITE, align="center")
    style.text(c, x, z, UNIT_NO, -1.15, 0.78, 0.30, num & (y < 0), colour=style.WHITE, align="center")

    # ---- turret: roof seams and bolts, red star and the number on the side armour boxes, bustle vents
    troof = tur & c.top(0.9) & (z > g["t_z1"] - 0.02)
    c.seam(_nearest(x, [0.35, -1.10]), troof)
    c.bolts(_periodic(y, 0.22, 0.11), x - 1.05, troof & (np.abs(x - 1.05) < 0.03), r=0.02)
    tside = tur & c.side(0.8) & (ay > 1.90) & (z > 1.95) & (z < 2.38)
    star(c, -(x + 0.42) * sy, z - 2.17, 0.17, tside & (np.abs(x + 0.42) < 0.26))
    style.text(c, -x, z, UNIT_NO, 1.12, 2.06, 0.20, tside & (y > 0) & (x < -0.72),
               colour=style.WHITE, align="center")
    style.text(c, x, z, UNIT_NO, -1.12, 2.06, 0.20, tside & (y < 0) & (x < -0.72), colour=style.WHITE,
               align="center")
    bin_ = tur & c.side(0.8) & (ay > 1.72) & (x < -1.62) & (z < 2.30)
    style.vent(c, x + 2.6, z - 2.20, 0.55, 0.06, bin_, n=8)
    # arrowhead: bolts round its edge, a red chevron on each face pointing ahead
    arr = tur & (x > 1.15) & (c.nx > 0.3) & ~c.top(0.85)
    c.bolts(_periodic(z, 0.20, 0.0), _nearest(ay, [0.0]), arr & (ay < 0.03), r=0.018)
    # ---- guns: a red band behind the fume extractor, red "<" chevrons on top ahead of it (EA's barrel marks)
    style.stripe(c, gun & (c.paint == BODY) & (np.abs(x - 2.36) < 0.05), style.RED)
    gtop = gun & (c.nz > 0.25) & (c.paint == BODY)
    gy = y - np.where(y > 0, g["gun_y"], -g["gun_y"])
    style.chevron(c, gy, x - 4.55, 0.20, gtop & (np.abs(x - 4.55) < 0.25), colour=style.RED, up=False, lw=0.05)
    style.chevron(c, gy, x - 4.30, 0.20, gtop & (np.abs(x - 4.30) < 0.25), colour=style.RED, up=False, lw=0.05)
    # ---- sensor head: array grid
    rg = gr & (c.obj == T_RADAR)
    c.fill(rg & (np.minimum(np.abs(_periodic(y, 0.10)), np.abs(_periodic(z, 0.08))) < 0.010), "dark", 0.8)


def detail_addons(c: Canvas):
    g = c.geo
    fx, fz = g["fp"][0], g["fp"][2]
    body = c.cov & (c.paint == BODY)
    x, y, z = c.x - fx, c.y, c.z - fz           # add-on local metres
    ay, sy = np.abs(y), np.sign(y)

    # ---- gattling: hazard stripes round the mount plate, stars on the receivers, ammo box seams
    base = body & (c.obj == A_GATBASE) & ~c.top(0.9)
    band = ((x + y + 2 * z) / 0.14) % 2.0 < 1.0
    c.decal(base & band, style.YELLOW)
    c.decal(base & ~band, style.BLACK_INK)
    rec = body & (c.obj == A_GATEL) & c.side(0.8) & (ay > 0.75)
    b1 = g["g_b1"]
    star(c, -(x - b1[0] + 0.12) * sy, z - b1[2], 0.10, rec)
    box = body & (c.obj == A_GATTUR) & c.side(0.8) & (ay > 0.69)
    c.seam(_nearest(z, [0.62]), box)
    gt = body & (c.obj == A_GATTUR) & c.front(0.7) & (ay > 0.30)
    style.arrow(c, y - sy * 0.50, z - 0.70, 0.18, gt & (np.abs(z - 0.70) < 0.12))

    # ---- tower: red / white bands up the mast, a star on the amplifier front, the number on its sides
    mx = g["red_l"][0]
    spk = body & (c.obj == A_SPEAKER)
    mast = spk & (np.hypot(x - mx, y) < 0.17) & (z > 0.62) & (z < 3.30)
    band = ((z - 0.62) / 0.28) % 2.0 < 1.0
    c.decal(mast & band, style.RED)
    c.decal(mast & ~band, style.WHITE)
    sfr = spk & c.front(0.5) & (x > 0.45) & (z < 0.52)
    star(c, y, z - 0.25, 0.17, sfr & (ay < 0.30))
    sside = spk & c.side(0.7) & (z < 0.50) & (z > 0.25) & (np.abs(x) < 0.6)
    style.text(c, -x, z, UNIT_NO, 0.0, 0.30, 0.14, sside & (y > 0), colour=style.WHITE, align="center")
    style.text(c, x, z, UNIT_NO, 0.0, 0.30, 0.14, sside & (y < 0), colour=style.WHITE, align="center")
    horn = c.cov & (c.obj == A_SPEAKER) & (z > 2.3) & (c.paint == BODY) & (np.hypot(x - mx, y) > 0.3)
    c.fill(horn & (np.abs(_periodic(np.hypot(x - mx, y), 0.12)) < 0.012), "dark", 0.5)

    # ---- bunker: star on the front, the number on both sides, plate seams, dark port surrounds
    bk = body & (c.obj == A_BUNKER)
    bfr = bk & c.front(0.4) & (x > 1.0) & (z < 0.92)
    star(c, y, z - 0.50, 0.22, bfr & (ay < 0.40))
    bs = bk & c.side(0.6) & (z < 0.90) & (z > 0.50)
    style.text(c, -x, z, UNIT_NO, 0.15, 0.58, 0.22, bs & (y > 0), colour=style.WHITE, align="center")
    style.text(c, x, z, UNIT_NO, -0.15, 0.58, 0.22, bs & (y < 0), colour=style.WHITE, align="center")
    broof = bk & c.top(0.9) & (z > 0.90)
    c.seam(_nearest(x, [-0.40, 0.55]), broof & (np.hypot(x - 0.05, y) > 0.45))
    c.bolts(_periodic(x, 0.22, 0.0), ay - 1.17, broof & (np.abs(ay - 1.17) < 0.03), r=0.02)
    # hazard stripes round the hatch rims
    hat = bk & c.top(0.9) & (z > 0.95) & (np.abs(np.hypot(x + 0.75, ay - 0.62) - 0.24) < 0.03)
    c.decal(hat & (((x + y) / 0.08) % 2.0 < 1.0), style.YELLOW)


def paint_tank(maps, geo, variant="new"):
    c = Canvas(maps, geo)
    detail_tank(c)
    return china_style.compose(c, variant, weather=WEATHER, grey=(c.obj == T_GUN))


def paint_addons(maps, geo, variant="new"):
    c = Canvas(maps, geo)
    detail_addons(c)
    return china_style.compose(c, variant, weather=WEATHER)


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    zf = np.load(sys.argv[1])
    maps = {k: zf[k] for k in zf.files if k != "geo"}
    geo = json.loads(str(zf["geo"]))
    fn = paint_addons if "addons" in os.path.basename(sys.argv[1]) else paint_tank
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = fn(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
