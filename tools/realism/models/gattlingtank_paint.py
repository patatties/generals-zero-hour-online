"""Paints the PGZ-09 atlas (gattlingtank.py) in the realism mod's shared style 2 (style.py: the Zero Hour originals'
stylised, comic-like look; pure numpy, no Blender), plain PLA olive (pla_green) like EA's China vehicles.

This file only draws the vehicle's own detail: roof, glacis and turret seams and bolt rows, the skirts' bolt rows,
grille slats, hatch rims, pannier lids, road wheel rims and bolt circles, and the decals: a red star with a cream rim
on the glacis and on both ammunition panniers; the white tactical number "524" on the panniers; bumper codes "3-07"
front and rear; red-white stripes on the nose corners; red muzzle brakes with a white ring and a red band round the
breech drum (EA's red marks on the China guns); hazard stripes at the tow points; red forward chevrons on the cradle
top; a white arrow on the right front skirt.

Input: the baked maps and GEO from gattlingtank.py. Output: HxWx3 float images, top row first.
    python gattlingtank_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (gattlingtank.py)
(OBJ_CHASSIS, OBJ_WHEELS_L, OBJ_WHEELS_R, OBJ_TURRET, OBJ_CRADLE, OBJ_GUNS, OBJ_HC01, OBJ_HC02, OBJ_HC03) = range(9)
GROUND = 0.0
SCHEME = "pla_ea"               # china_style (compose sets it)
NUMBER = "524"
CODE = "3-07"
G_BRAKE = 40


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    crd = body & (c.obj == OBJ_CRADLE)
    gun = c.cov & (c.obj == OBJ_GUNS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    roof = g["roof"]
    tx, ty = g["turret"]
    t_z0, t_z1 = g["t_z0"], g["t_z1"]
    ex, ey, ez = g["el"]
    red, white, cream = style.RED, style.WHITE, style.CREAM

    # ---- hull roof: seams, bolt rows along the edges
    top = hull & c.top(0.9) & (np.abs(z - roof) < 0.03)
    c.seam(_nearest(x, [-2.75, 0.45, g["x_glacis"] - 0.05]), top & (ay < 1.40))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.36, top & (np.abs(ay - 1.36) < 0.04), r=0.022)
    c.seam(np.maximum(np.abs(x - 1.20) - 0.35, np.abs(y - 0.75) - 0.25),
           hull & c.top(0.8) & (np.abs(x - 1.20) < 0.45) & (np.abs(y - 0.75) < 0.35), w=0.012)
    # ---- glacis: bolt row at its top edge, the big red star, red-white nose corners
    gla = hull & (c.nz > 0.75) & (c.nx > 0.3)
    c.bolts(_periodic(y, 0.22, 0.11), x - (g["x_glacis"] + 0.10), gla & (np.abs(x - g["x_glacis"] - 0.10) < 0.04),
            r=0.022)
    style.small_star(c, y, -(x - 3.08), 0.24, gla & (ay < 0.40), colour=red, ring=cream)
    style.hazard(c, ay - 1.30, x - 3.58, 0.22, 0.10, gla, width=0.10, colours=(red, white))
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.5)
    c.fill(tg & (np.abs(_periodic(y, 0.08)) < 0.02), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(y, 0.08) - 0.035) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.5)
    c.fill(vg & (np.abs(_periodic(z, 0.06)) < 0.016), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.06) - 0.026) < 0.006), "lite", 0.25)
    # bumper codes on the lower glacis and the rear plate, hazard stripes at the tow points
    lg = hull & (c.nx > 0.3) & (c.nz < 0.3) & (x > 3.0) & (z < 1.08)
    style.text(c, y, z, CODE, 0.62, 0.80, 0.11, lg & (y > 0.2), colour=white, align="center")
    style.text(c, y, z, "PLA", -0.62, 0.80, 0.11, lg & (y < -0.2), colour=white, align="center")
    rr = hull & c.rear(0.7) & (x < g["x_rear"] + 0.05)
    style.text(c, -y, z, CODE, 0.0, 0.86, 0.11, rr & (ay < 0.5), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.78, z - 0.62, 0.12, 0.09, body & c.front(0.5) & (x > 3.6))
        style.hazard(c, -y + s * 0.78, z - 0.66, 0.12, 0.09, body & c.rear(0.5) & (x < -3.5))

    # ---- skirts: bolt rows, a white arrow on the right front panel
    sk = hull & c.side(0.8) & (ay > g["skirt_y"] + 0.03) & (z < 1.03)
    c.bolts(_periodic(x, 0.25, 0.1), z - 0.57, sk & (np.abs(z - 0.57) < 0.03), r=0.02)
    hs = hull & c.side(0.8) & (ay > g["hw"] + 0.05) & (z > 1.1)
    for zb in (1.20, 1.74):
        c.bolts(_periodic(x, 0.22, 0.0), z - zb, hs & (np.abs(z - zb) < 0.03), r=0.02)
    style.arrow(c, z - 1.47, x - 2.70, 0.30, hs & (np.abs(x - 2.70) < 0.2) & (y < 0), colour=white)

    # ---- turret: roof seams and bolts, front plate bolts, rear seam
    troof = tur & c.top(0.9) & (z > t_z1 - 0.02)
    c.seam(_nearest(x, [tx - 0.20]), troof & (ay > 0.70))
    c.bolts(_periodic(y - ty, 0.20, 0.10), x - (tx + 1.20), troof & (np.abs(x - (tx + 1.20)) < 0.03), r=0.02)
    tside = tur & c.side(0.85) & (ay > 1.0)
    c.seam(_nearest(z, [t_z0 + 0.18]), tside & (z < t_z0 + 0.25), w=0.012)
    tfront = tur & (c.nx > 0.7) & (z < 3.30)
    c.bolts(_periodic(y, 0.20, 0.10), z - 3.20, tfront & (np.abs(z - 3.20) < 0.03) & (ay > 0.55), r=0.02)
    # ---- panniers: lid seam and bolts, the red star (front) and the number (rear) on the outer faces
    x0, x1, pz0, pz1, yo = g["pan"]
    pan = tur & c.side(0.85) & (ay > yo - 0.03)
    c.seam(_nearest(z, [pz1 - 0.08]), pan, w=0.012)
    c.bolts(_periodic(x, 0.22, 0.0), z - (pz0 + 0.06), pan & (np.abs(z - (pz0 + 0.06)) < 0.03), r=0.02)
    zc = (pz0 + pz1) / 2 - 0.04
    style.small_star(c, -(x - (tx + 0.52)) * sy, z - zc, 0.19, pan & (x > tx + 0.15), colour=red, ring=cream)
    for s in (1, -1):
        sel = pan & (x < tx + 0.12) & (sy == s)
        style.text(c, -x * s, z, NUMBER, -(tx - 0.50) * s, zc - 0.15, 0.30, sel, colour=white, align="center")

    # ---- cradle: red forward chevrons on its top plate, a seam round the front
    ctop = c.cov & (c.obj == OBJ_CRADLE) & c.top(0.8) & (z > ez + 0.30)
    for k in range(2):
        style.chevron(c, y, x - (ex + 0.55 + 0.24 * k), 0.20, ctop & (np.abs(x - ex - 0.65) < 0.45) &
                      (np.abs(y) < 0.30), colour=red)
    c.seam(_nearest(x, [ex + 1.10]), crd & c.side(0.8), w=0.010)

    # ---- guns: red muzzle brakes with a white ring, a red band round the drum
    mx = g["muzzle_x"]
    brake = gun & (c.group == G_BRAKE) & (c.paint == BODY)
    c.decal(brake, red)
    c.decal(brake & (np.abs(x - (mx - 0.14)) < 0.035), white)
    d0, d1, dr = g["drum"]
    drum = gun & (c.paint == BODY) & (x > d0) & (x < d1) & (np.hypot(y - ey, z - ez) > dr - 0.03)
    c.decal(drum & (np.abs(x - (d0 + d1) / 2) < 0.06), red)

    # ---- road wheels, sprocket hub and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], g["wheel_r"]) for wx in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.50) & np.isin(c.obj, [OBJ_WHEELS_L, OBJ_WHEELS_R])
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

    # ---- team-colour parts: a lip line on the boards
    hc = c.cov & (c.obj >= OBJ_HC01)
    c.fill(hc & (c.paint == TARP) & c.top(0.8) & (np.abs(_periodic(x, 0.40)) < 0.012), "dark", 0.30)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, weather=WEATHER, grey=(c.obj == OBJ_GUNS))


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
