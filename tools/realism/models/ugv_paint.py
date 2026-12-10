"""Paints the UGV atlas (ugv.py) in the realism mod's shared style 2 (style.py: the Zero Hour originals' stylised,
comic-like look; pure numpy, no Blender).

The light, tone targets, US desert tan scheme, bold outlines, damage and the team-colour texture are style.py's;
this file only draws the UGV's own detail: deck seams and bolt rows, the track side plates' bolted frames, grille
slats, the mission module's roof and rear plate seams, the radar's array grid, road wheel rims and bolt circles, and
the decals in the originals' density: the faction emblem on the module sides, big unit numbers on the track side
plates, bumper codes front and rear, a coalition chevron and a small star on the module front, "NO STEP" on the
module roof, hazard stripes at the tow points, arrows at the lifting eyes.

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from ugv.py.
Output: HxWx3 float images, top row first.
    python ugv_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11))   # desert earth
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (ugv.py)
(OBJ_CHASSIS, OBJ_WHEELS_L, OBJ_WHEELS_R, OBJ_TURRET, OBJ_GUN, OBJ_RADAR, OBJ_HC01, OBJ_HC02, OBJ_HC03,
 OBJ_HC04) = range(10)
# the paint's "height above ground" is measured from this (m): the UGV is low, so the ground is put a little lower
# than it is, or the height fade (darker lower panels) would leave the whole vehicle dark
GROUND = -0.35
SCHEME = "us_tan"
UNIT_NO = "07"
EMBLEM_R = 0.16          # the module side is 0.45 m high


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    deck_z = g["deck"]
    tx, ty = g["turret"]
    t_z1 = g["t_z1"]

    # ---- deck: plate seams across and along, bolt rows along the edges
    deck = hull & c.top(0.9) & (np.abs(z - deck_z) < 0.03)
    c.seam(_nearest(x, [0.20, -0.70]), deck & (ay < 0.78))
    c.seam(_nearest(ay, [0.45]) * sy, deck & (x > -1.05) & (x < 0.40))
    c.bolts(_periodic(x, 0.22, 0.0), ay - 0.74, deck & (np.abs(ay - 0.74) < 0.04) & (x < 0.40), r=0.022)
    # glacis and nose: bolts along the top edge, bumper codes front and rear, hazard stripes at the tow points
    gla = hull & (c.nx > 0.4) & (x > 1.15)
    c.bolts(_periodic(ay, 0.18, 0.09), z - 0.80, gla & (np.abs(z - 0.80) < 0.03), r=0.02)
    # (seen from the front the vehicle's left is to the right: u = y; from the rear u = -y)
    fr = hull & c.front(0.6) & (x > 1.30) & (z < 0.62)
    style.text(c, y, z, "U-" + UNIT_NO, 0.0, 0.40, 0.10, fr & (z > 0.36), align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.36, z - 0.46, 0.09, 0.07, hull & c.front(0.6) & (x > 1.38))
    rr = hull & c.rear(0.7) & (x < -1.15)
    style.text(c, -y, z, "U-" + UNIT_NO, 0.0, 0.67, 0.07, rr, align="center")
    style.hazard(c, -y, z - 0.36, 0.16, 0.05, rr & (z < 0.43))

    # ---- track side plates: bolted lower edge, the big unit number under the team-colour stripe, an arrow
    so = hull & c.side(0.8) & (ay > 1.19)
    c.bolts(_periodic(x, 0.20, 0.0), z - 0.47, so & (np.abs(z - 0.47) < 0.03) & (x > -0.66) & (x < 0.94), r=0.02)
    c.seam(_nearest(x, [-0.25]), so & (z > 0.46) & (z < 0.62))
    # (seen from the left the front is to the right: u = -x; on the right u = x)
    style.text(c, -x, z, UNIT_NO, -0.25, 0.485, 0.10, so & (y > 0), align="center")
    style.text(c, x, z, UNIT_NO, 0.25, 0.485, 0.10, so & (y < 0), align="center")
    style.arrow(c, -(x - 0.75) * sy, z - 0.54, 0.10, so & (np.abs(x - 0.75) < 0.1))

    # ---- grilles: slats
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    c.fill(tg & (np.abs(_periodic(y, 0.07)) < 0.018), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(y, 0.07) - 0.03) < 0.007), "lite", 0.30)
    vg = gr & ~c.top(0.8) & (c.obj != OBJ_RADAR)
    c.fill(vg & (np.abs(_periodic(z, 0.05)) < 0.014), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.05) - 0.022) < 0.006), "lite", 0.25)
    # radar arrays: a grid of radiating elements
    rg = gr & (c.obj == OBJ_RADAR)
    rx, ry = g["radar"]
    grid = np.minimum(np.abs(_periodic(np.hypot(x - rx, y - ry), 0.10)), np.abs(_periodic(z, 0.09, 0.30)))
    c.fill(rg & (grid < 0.008), "dark", 0.75)

    # ---- mission module: roof seams and bolts, NO STEP, side bolt rows, the emblem, the front chevron and star
    roof = tur & c.top(0.9) & (z > t_z1 - 0.01)
    c.seam(_nearest(x, [tx - 0.55, tx + 0.18]), roof)
    c.bolts(_periodic(y - ty, 0.18, 0.09), x - (tx - 1.10), roof & (np.abs(x - (tx - 1.10)) < 0.03), r=0.02)
    c.rect(x, y, tx - 0.20, ty - 0.20, 0.20, 0.16, tur & c.top(0.9) & (z > t_z1 + 0.005), w=0.010)
    # (seen from above, front up: u = -y, v = x)
    style.no_step(c, -y, x, -(ty + 0.16), tx - 0.48, 0.06, roof & (x > tx - 0.55) & (x < tx - 0.30))
    tside = tur & (np.abs(c.ny) > 0.7) & (z > 0.97) & (z < t_z1)
    c.bolts(_periodic(x, 0.18, 0.0), z - 1.35, tside & (np.abs(z - 1.35) < 0.03), r=0.018)
    style.emblem(c, -(x - (tx - 0.80)) * sy, z - 1.17, EMBLEM_R, tside & (x < tx - 0.58))
    tfront = tur & (c.nx > 0.5) & (z < t_z1)
    style.chevron(c, y - ty, z - 1.12, 0.16, tfront & (np.abs(y - ty) < 0.25))
    style.small_star(c, y - ty - 0.40, z - 1.17, 0.06, tfront & (y > ty + 0.28))
    trear = tur & c.rear(0.7) & (x < tx - 1.25)
    c.rect(y, z, ty, 1.17, 0.38, 0.16, trear, w=0.010)
    for s in (1, -1):
        style.arrow(c, x - (tx - 0.90), (y - ty - s * 0.47) * s, 0.10,
                    roof & (np.abs(y - ty - s * 0.47) < 0.07) & (np.abs(x - (tx - 0.90)) < 0.07))

    # ---- gun: receiver line
    gun = body & (c.obj == OBJ_GUN)
    c.seam(_nearest(z, [g["gun_z"] + 0.08]), gun & c.side(0.8), w=0.008, k=0.5)

    # ---- road wheels and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], g["wheel_r"]) for wx in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.15) & np.isin(c.obj, [OBJ_WHEELS_L, OBJ_WHEELS_R])
    best = np.full(x.shape, 9.0, np.float32)
    rad = np.full(x.shape, 1.0, np.float32)
    ux = np.zeros_like(x); uz = np.zeros_like(x)
    for wx, wz, wr in wheels:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best); rad = np.where(sel, wr, rad)
        ux = np.where(sel, x - wx, ux); uz = np.where(sel, z - wz, uz)
    disc = wo & (best < rad - 0.03) & (c.paint == BODY)
    c.seam(best - (rad - 0.055), disc, w=0.010, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = rad * 0.45
    a6 = ((ang / (2 * math.pi) * 6) % 1.0 - 0.5) * (2 * math.pi / 6) * rb
    c.bolts(a6, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.014)

    # ---- team-colour parts: straps over the roof stripe
    hc = c.cov & (c.obj >= OBJ_HC01)
    panel = hc & (c.paint == TARP) & c.top(0.8)
    c.fill(panel & (np.abs(_periodic(y, 0.35)) < 0.012), "dark", 0.30)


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
