"""Paints the ZBD-04A flamethrower atlas (dragon.py) in the realism mod's shared style 2 (style.py: the Zero Hour
originals' stylised, comic-like look; pure numpy, no Blender), plain PLA olive (pla_green) like EA's China vehicles.

This file only draws the vehicle's own detail: roof and glacis seams and bolt rows, the side armour panels' bolted
frames, grille slats, hatch rims, the turret's seams, road wheel rims and bolt circles, and the decals: a red star with
a cream rim on the trim vane (hull front), on the turret sides and on the middle side armour panels; the white
tactical number "317" on the turret sides and the rear door; bumper codes "2-14" front and rear; red-white stripes on
the trim vane ends; red bands and yellow/black hazard bands on the fuel tanks and the pressure bottles, "FUEL"
stencils on the tanks; red forward chevrons on the projector cradle; hazard stripes at the tow points.

Input: the baked maps and GEO from dragon.py. Output: HxWx3 float images, top row first.
    python dragon_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (dragon.py)
(OBJ_CHASSIS, OBJ_WHEELS_L, OBJ_WHEELS_R, OBJ_FUEL, OBJ_TURRET, OBJ_GUN, OBJ_HC01, OBJ_HC02, OBJ_HC03) = range(9)
GROUND = 0.0
SCHEME = "pla_ea"               # china_style (compose sets it)
NUMBER = "317"
CODE = "2-14"
G_VANE, G_BOTTLES = 9, 23


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    gun = body & (c.obj == OBJ_GUN)
    fuel = body & (c.obj == OBJ_FUEL)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    roof = g["roof"]
    tx, ty = g["turret"]
    t_z0, t_z1 = g["t_z0"], g["t_z1"]
    hw = g["hw"]
    red, white, cream = style.RED, style.WHITE, style.CREAM

    # ---- roof: seams across and along, bolt rows along the edges, hatch rims
    top = hull & c.top(0.9) & (np.abs(z - roof) < 0.03)
    c.seam(_nearest(x, [-1.55, 0.0 + tx - 1.15, g["x_glacis"]]), top & (ay < 1.40))
    c.seam(_nearest(ay, [1.05]) * sy, top & ((x < tx - 1.1) | (x > tx + 1.1)))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.36, top & (np.abs(ay - 1.36) < 0.04), r=0.022)
    for hy in (0.58, -0.58):
        d = np.hypot(x + 1.15, y - hy)
        c.seam(d - 0.30, hull & c.top(0.8) & (d < 0.40), w=0.012)
    # ---- glacis: bolt row along its top edge, plate seam, grille slats
    gla = hull & c.top(0.6) & ~c.top(0.97) & (x > g["x_glacis"]) & (c.paint == BODY)
    c.bolts(_periodic(y, 0.22, 0.11), x - (g["x_glacis"] + 0.10), gla & (np.abs(x - g["x_glacis"] - 0.10) < 0.04),
            r=0.022)
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.6)
    c.fill(tg & (np.abs(_periodic(y, 0.08)) < 0.02), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(y, 0.08) - 0.035) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.6)
    c.fill(vg & (np.abs(_periodic(z, 0.06)) < 0.016), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.06) - 0.026) < 0.006), "lite", 0.25)

    # ---- trim vane (hull front): the big red star with a cream rim, red-white ends (seen from the front: u = y; the
    # star's point towards the turret: v = -(x - xc))
    vane = hull & (c.group == G_VANE) & c.top(0.6)
    style.small_star(c, y, -(x - 3.40), 0.29, vane & (ay < 0.60), colour=red, ring=cream)
    style.hazard(c, ay - 1.20, x - 3.40, 0.20, 0.40, vane, width=0.10, colours=(red, white))
    # bumper codes on the lower glacis and the rear, hazard stripes at the tow points
    lg = hull & (c.nx > 0.3) & (c.nz < 0.1) & (x > 2.7) & (z < 1.0)
    style.text(c, y, z, CODE, 0.62, 0.62, 0.11, lg & (y > 0.2), colour=white, align="center")
    style.text(c, y, z, "PLA", -0.62, 0.62, 0.11, lg & (y < -0.2), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.80, z - 0.58, 0.12, 0.09, body & c.front(0.5) & (x > 3.55))
        style.hazard(c, -y + s * 0.80, z - 0.58, 0.12, 0.09, body & c.rear(0.5) & (x < -3.40))
    rr = hull & c.rear(0.7) & (x < -3.38)
    style.text(c, -y, z, NUMBER, 0.0, 1.24, 0.26, rr & (ay < 0.43), colour=white, align="center")
    style.text(c, -y, z, CODE, 1.10, 1.32, 0.10, rr & (ay > 0.5), colour=white, align="center")
    style.text(c, -y, z, CODE, -1.10, 1.32, 0.10, rr & (ay > 0.5), colour=white, align="center")

    # ---- side armour panels: bolted frames, the red star on the middle panel; skirt bolt rows
    side = hull & c.side(0.8) & (ay > hw + 0.05) & (z > 1.08)
    c.bolts(_periodic(x, 0.22, 0.0), z - 1.66, side & (np.abs(z - 1.66) < 0.03), r=0.02)
    c.bolts(_periodic(x, 0.22, 0.0), z - 1.18, side & (np.abs(z - 1.18) < 0.03), r=0.02)
    style.small_star(c, -(x - 0.08) * sy, z - 1.42, 0.21, side & (x > -0.75) & (x < 0.90), colour=red, ring=cream)
    style.arrow(c, -(x - 2.35) * sy, z - 1.42, 0.22, side & (np.abs(x - 2.35) < 0.2) & (y > 0))
    sk = hull & c.side(0.8) & (ay > g["skirt_y"] + 0.03) & (z < 1.0)
    c.bolts(_periodic(x, 0.25, 0.1), z - 0.55, sk & (np.abs(z - 0.55) < 0.03), r=0.02)

    # ---- turret: roof seams and bolts, the red star and the number on the sides, rear plate seams
    troof = tur & c.top(0.9) & (z > t_z1 - 0.02)
    c.seam(_nearest(x, [tx - 0.10]), troof & (ay > 0.45))
    c.bolts(_periodic(y - ty, 0.20, 0.10), x - (tx + 0.62), troof & (np.abs(x - (tx + 0.62)) < 0.03), r=0.02)
    tside = tur & (np.abs(c.ny) > 0.85) & (z > t_z0 + 0.36) & (z < t_z1 - 0.02) & (ay > 0.92)
    style.small_star(c, -(x - (tx + 0.45)) * sy, z - (t_z0 + 0.52), 0.13, tside & (x > tx + 0.18),
                     colour=red, ring=cream)
    # the number: u = -x on the left, x on the right, centred at x = tx - 0.30
    for s in (1, -1):
        sel = tside & (x < tx + 0.12) & (sy == s)
        style.text(c, -x * s, z, NUMBER, -(tx - 0.35) * s, t_z0 + 0.41, 0.19, sel, colour=white, align="center")
    trear = tur & c.rear(0.7)
    c.seam(_nearest(z, [t_z0 + 0.20]), trear & (z > t_z0 + 0.05), w=0.012)

    # ---- pressure bottles (turret rear) and the fuel tanks: red bands, hazard bands, FUEL stencils
    bott = tur & (c.group == G_BOTTLES)
    for s in (1, -1):
        c.decal(bott & (np.abs(y - ty - s * 0.40) < 0.05), red)
    style.hazard(c, y - ty, z * 2.0, 0.14, 99.0, bott, width=0.10)
    ta = np.zeros_like(x)
    tr = np.full(x.shape, 9.0, np.float32)
    for ty_, tz_ in g["tanks"]:
        d = np.hypot(y - ty_, z - tz_)
        sel = d < tr
        tr = np.where(sel, d, tr)
        ta = np.where(sel, np.arctan2(z - tz_, y - ty_), ta)
    tank = fuel & (tr < g["tank_r"] + 0.03)
    tx0, tx1 = g["tank_x"]
    for xb in (tx0 + 0.24, tx1 - 0.24):
        c.decal(tank & (np.abs(x - xb) < 0.06), red)
    xm = (tx0 + tx1) / 2
    style.hazard(c, ta * g["tank_r"], x - xm, 9.0, 0.10, tank & (np.abs(x - xm) < 0.11), width=0.10)
    # FUEL on the outer flanks of the lower tanks (seen from the side: u = -x on the left, x on the right)
    flank = tank & (np.abs(c.ny) > 0.75) & (ay > 0.6)
    for s in (1, -1):
        style.text(c, -x * s, z, "FUEL", -(xm + 0.36) * s, roof + 0.26, 0.11, flank & (sy == s), colour=white,
                   align="center")
        style.text(c, -x * s, z, "FUEL", -(xm - 0.36) * s, roof + 0.26, 0.11, flank & (sy == s), colour=white,
                   align="center")

    # ---- projector: red forward chevrons on the cradle sides, a seam round the front plate
    el = g["el"]
    cside = gun & c.side(0.8) & (np.abs(z - el[2]) < 0.20)
    for k in range(2):
        style.chevron(c, z - el[2], x - (el[0] + 0.05 + 0.20 * k), 0.16, cside & (x > el[0] - 0.40) & (x < el[0] + 0.60),
                      colour=red)
    c.seam(_nearest(x, [el[0] + 0.63]), gun & (np.abs(z - el[2]) < 0.24) & (x < el[0] + 0.66), w=0.010)

    # ---- road wheels, sprocket hub and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], g["wheel_r"]) for wx in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.48) & np.isin(c.obj, [OBJ_WHEELS_L, OBJ_WHEELS_R])
    best = np.full(x.shape, 9.0, np.float32)
    rad = np.full(x.shape, 1.0, np.float32)
    ux = np.zeros_like(x); uz = np.zeros_like(x)
    for wx, wz, wr in wheels:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best); rad = np.where(sel, wr, rad)
        ux = np.where(sel, x - wx, ux); uz = np.where(sel, z - wz, uz)
    disc = wo & (best < rad - 0.04) & (c.paint == BODY)
    china_style.wheels(c, disc, best, rad)
    c.seam(best - (rad - 0.075), disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = rad * 0.42
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team-colour parts: straps over the roof panels, a lip line on the boards
    hc = c.cov & (c.obj >= OBJ_HC01)
    panel = hc & (c.paint == TARP) & c.top(0.8)
    c.fill(panel & (np.abs(_periodic(x, 0.55)) < 0.014), "dark", 0.30)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, weather=WEATHER, grey=(c.obj == OBJ_GUN))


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
