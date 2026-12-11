"""Paints the PLZ-05 atlas (inferno.py) in the realism mod's shared style 2 (style.py): PLA olive (pla_green) with soft
sand and brown blotches (pla_sand, pla_brown), the artillery's camouflage.

This file only draws the howitzer's own detail: deck and turret seams and bolt rows, grille slats, skirt bolts, road
wheel rims and bolt circles, the bins' lids, and the decals: a red star with a cream rim on the upper glacis, on the
front skirt panels and on the turret sides; the white unit number "528" on the turret bins and the rear door; bumper
codes "3-07" on the rear plate; red bands either side of the fume extractor and red forward chevrons on the gun; red
and white stripes on the front mud guards; hazard stripes on the travel lock and at the tow hooks; a vent on the turret
rear.

Input: the baked maps and GEO from inferno.py. Output: HxWx3 float images, top row first.
    python inferno_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (inferno.py)
(OBJ_CHASSIS, OBJ_WHEELS, OBJ_TURRET, OBJ_CRADLE, OBJ_BARREL, OBJ_HC01, OBJ_HC02) = range(7)
GROUND = 0.0
NUMBER = "528"
CODE = "3-07"
G_SKIRT_L, G_SKIRT_R = (10, 11, 12, 13), (20, 21, 22, 23)
G_BOX_L, G_BOX_R = 30, 31
G_LOCK = 45
BLOTCH = 0.22                  # share of darker green blotches (china_style; EA's China units have no sand/brown)


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    deck, tx, t_z0, t_z1, gz = g["deck"], g["tx"], g["t_z0"], g["t_z1"], g["gz"]
    nose, rear = g["nose"], g["rear"]
    red, white, cream = style.RED, style.WHITE, style.CREAM

    # ---- deck: plate seams, bolt rows along the edges
    top = hull & c.top(0.9) & (np.abs(z - deck) < 0.03)
    c.seam(_nearest(x, [0.55, -2.70]), top & (ay < 1.45))
    c.seam(_nearest(ay, [1.30]) * sy, top & (x > 0.6))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.48, top & (np.abs(ay - 1.48) < 0.04) & (x > 0.5), r=0.022)
    # upper glacis: weld line at its top, a bolt row along the nose, the red star on the left (u = y seen from the
    # front, v towards the turret)
    gla = hull & c.top(0.6) & ~c.top(0.97) & (x > g["x_glacis"]) & (z > g["z_nose"] - 0.02)
    c.seam(_nearest(x, [g["x_glacis"] + 0.03]), gla)
    c.bolts(_periodic(y, 0.22, 0.11), x - (nose - 0.12), gla & (np.abs(x - (nose - 0.12)) < 0.04), r=0.022)
    style.small_star(c, y - 1.02, -(x - 3.02), 0.27, gla & (y > 0.60), colour=red, ring=cream)
    # travel lock: hazard stripes; tow hooks front and rear: hazard patches
    lock = body & (c.group == G_LOCK)
    style.hazard(c, x + y, z, 0.6, 9.0, lock, width=0.10)
    for s in (1, -1):
        style.hazard(c, y - s * 0.72, z - 0.92, 0.14, 0.10, body & c.front(0.5) & (x > nose - 0.05) & (z < 1.05))
        style.hazard(c, -y + s * 0.80, z - 0.80, 0.14, 0.10, body & c.rear(0.5) & (x < rear - 0.10) & (z < 0.95))
    # front mud guards: red / white stripes on their front edges
    mg = hull & c.front(0.6) & (x > 3.68) & (ay > 1.14) & (z > 1.02) & (z < 1.10)
    style.hazard(c, y, z - 1.06, 2.0, 0.05, mg, width=0.10, colours=(red, white))
    # grilles: slats
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.5)
    c.fill(tg & (np.abs(_periodic(y, 0.08)) < 0.02), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(y, 0.08) - 0.035) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.5)
    c.fill(vg & (np.abs(_periodic(z, 0.06)) < 0.016), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.06) - 0.026) < 0.006), "lite", 0.25)
    # upper hull sides: a bolt row under the deck edge
    side = hull & c.side(0.85) & (ay > g["hw"] - 0.02) & (ay < g["hw"] + 0.03) & (z > 1.32)
    c.bolts(_periodic(x, 0.30, 0.0), z - 1.74, side & (np.abs(z - 1.74) < 0.03), r=0.02)
    # a red pinstripe along the upper hull sides (the Battlemaster's), clear of the exhaust louvre on the right
    style.stripe(c, side & (np.abs(z - 1.58) < 0.035) & (x > g["rear"] + 0.15) & (x < g["x_glacis"] + 0.6)
                 & ((y > 0) | (x < 1.22)), red)

    # ---- rear plate: number on the door, bumper code, door frame
    rr = hull & c.rear(0.7) & (x < rear + 0.02)
    door = rr & (ay < 0.48) & (x < rear - 0.04)
    style.text(c, -y, z, NUMBER, 0.0, 1.14, 0.22, door, colour=white, align="center")
    style.text(c, -y, z, CODE, 1.10, 1.40, 0.12, rr & (y < -0.70), colour=white, align="center")

    # ---- skirts: bolts along the top, the red star on the front panels
    sk = hull & c.side(0.8) & (ay > g["sk_y"] - 0.005)
    c.bolts(_periodic(x, 0.22, 0.05), z - 1.24, sk & (np.abs(z - 1.24) < 0.03), r=0.02)
    fs = sk & np.isin(c.group, [G_SKIRT_L[0], G_SKIRT_R[0]])
    style.small_star(c, (x - 2.30) * sy, z - 1.02, 0.20, fs, colour=red, ring=cream)

    # ---- turret: roof seams and bolts, side weld line, the red stars, the bins' numbers, the rear vent
    roof = tur & c.top(0.9) & (z > t_z1 - 0.02)
    c.seam(_nearest(x, [-0.30, -2.05]), roof & (ay < 1.40))
    c.seam(_nearest(ay, [1.15]) * sy, roof & (x > -2.0) & (x < -0.35))
    c.bolts(_periodic(y, 0.20, 0.10), x - (g["t_front"] - 0.28), roof & (np.abs(x - (g["t_front"] - 0.28)) < 0.03),
            r=0.02)
    tside = tur & c.side(0.75) & (ay > 1.40) & (z > t_z0) & (z < t_z1 - 0.02)
    c.seam(_nearest(z, [t_z1 - 0.10]), tside)
    style.small_star(c, (x + 0.72) * sy, z - 2.84, 0.25, tside & (x > -1.62) & (x < 0.10), colour=red, ring=cream)
    bx0, bx1 = g["box_x"]
    bz0, bz1 = g["box_z"]
    bins = tur & c.side(0.8) & (ay > 1.94) & (x > bx0) & (x < bx1)
    style.text(c, (x - (bx0 + bx1) / 2) * (-sy), z, NUMBER, 0.0, (bz0 + bz1) / 2 - 0.15, 0.30, bins,
               colour=white, align="center")
    c.seam(_nearest(z, [bz1 - 0.08]), bins, w=0.012)
    # turret front: bolted frame around the gun opening
    tf = tur & c.front(0.6) & (ay > 0.58) & (z < t_z1 - 0.02)
    c.bolts(_periodic(z, 0.18, 0.0), ay - 0.70, tf & (np.abs(ay - 0.70) < 0.03), r=0.02)
    trear = tur & c.rear(0.7) & (x < g["t_rear"] + 0.12)
    style.vent(c, y - 0.42, z - 2.45, 0.28, 0.22, trear & (y > 0.0) & (y < 0.82) & (z < 2.80), n=5)

    # ---- gun: red bands either side of the fume extractor, two red forward chevrons on the tube's top
    gun = body & (c.obj == OBJ_BARREL)
    fe0, fe1 = g["fe"]
    style.stripe(c, gun & ((np.abs(x - (fe0 - 0.10)) < 0.05) | (np.abs(x - (fe1 + 0.10)) < 0.05)), red)
    gtop = gun & (c.nz > 0.3)
    for k in range(2):
        xc = fe1 + 0.55 + 0.28 * k
        style.chevron(c, y, x - xc, 0.15, gtop & (np.abs(x - xc) < 0.20), colour=red)
    # cradle: a red band on the mantlet's front plate edge
    cr = body & (c.obj == OBJ_CRADLE)
    c.seam(_nearest(x, [g["el_x"] + 0.30]), cr & c.side(0.7), w=0.012)

    # ---- road wheels and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], g["wheel_r"]) for wx in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.56) & (c.obj == OBJ_WHEELS)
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
    disc = wo & (best < rad - 0.06) & (c.paint == BODY)
    china_style.wheels(c, disc, best, rad)
    c.seam(best - (rad - 0.10), disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = rad * 0.45
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team colour: straps over the roof panel
    hc = c.cov & np.isin(c.obj, [OBJ_HC01, OBJ_HC02])
    panel = hc & (c.paint == TARP) & c.top(0.8)
    c.fill(panel & (np.abs(_periodic(y, 0.45)) < 0.015), "dark", 0.30)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, blotch=BLOTCH, weather=WEATHER, grey=(c.obj == OBJ_BARREL))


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
