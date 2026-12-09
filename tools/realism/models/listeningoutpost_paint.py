"""Paints the ZBL-08 radar reconnaissance vehicle's atlas (listeningoutpost.py) in the realism mod's shared style 2
(style.py): PLA olive (pla_green) with soft sand and brown blotches (pla_sand, pla_brown), the recon units' camouflage.

This file only draws the vehicle's own detail: deck, module and panel seams and bolt rows, grille slats, the radar's
array grid, wheel rims and bolt circles, and the decals: a red star with a cream rim on the trim vane, on both module
sides and on the radar face; the white number "415" on the module sides and the ramp, bumper codes "4-15" front and
rear; red chevrons and red / white corner stripes on the radar's back, a red pinstripe along the module sides; hazard
stripes on the outrigger beams, the jack feet and the tow eyes; vents on the module rear.

The radar module's parts were baked MAST_OFF metres to the left of the vehicle (no shadow of the raised radar on the
roof): detail() moves them back before drawing, so every coordinate below is the model's (deployed pose).

Input: the baked maps and GEO from listeningoutpost.py. Output: HxWx3 float images, top row first.
    python listeningoutpost_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (needs Pillow)
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

MAST_OFF = 8.0
BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
(OBJ_CHASSIS, OBJ_T1, OBJ_T2, OBJ_T3, OBJ_T4, OBJ_HC02, OBJ_TURRET, OBJ_LINE, OBJ_PANEL, OBJ_HC03, OBJ_ARM05,
 OBJ_ARM06, OBJ_HC04, OBJ_HC05, OBJ_HEAD, OBJ_HC01) = range(16)
MAST = list(range(OBJ_TURRET, 16))
NUMBER = "415"
CODE = "4-15"
BLOTCH = 0.22                  # share of darker green blotches (china_style; EA's China units have no sand/brown)
G_VANE, G_BEAM, G_FOOT, G_FACE = 20, 42, 44, 45


def detail(c: Canvas):
    g = c.geo
    mast = np.isin(c.obj, MAST)
    c.y = np.where(mast, c.y - g["mast_off"], c.y)
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    red, white, cream = style.RED, style.WHITE, style.CREAM
    roof, mod_z, spon = g["roof"], g["mod_z"], g["spon"]
    xr, xg, xn = g["x_rear"], g["x_glacis"], g["x_nose"]
    mx0, mx1b, mx1t = g["mod_x"]

    # ---- front deck and glacis: plate seams, bolt rows, the red star on the trim vane
    deck = hull & c.top(0.9) & (np.abs(z - roof) < 0.03)
    c.seam(_nearest(x, [mx1b + 0.35, 3.05]), deck & (ay < 1.30))
    c.seam(_nearest(ay, [1.22]) * sy, deck & (x > mx1b))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.30, deck & (np.abs(ay - 1.30) < 0.04) & (x > mx1b), r=0.022)
    vane = body & (c.group == G_VANE) & (c.nz > 0.5)
    c.seam(_nearest(x, [3.52, 4.08]), vane, w=0.012)
    style.small_star(c, y - 0.62, -(x - 3.80), 0.20, vane & (y > 0.3), colour=red, ring=cream)
    gla = hull & (c.nz > 0.5) & ~c.top(0.97) & (x > xg)
    c.bolts(_periodic(y, 0.22, 0.11), x - (xn - 0.08), gla & (np.abs(x - (xn - 0.08)) < 0.04), r=0.02)
    # nose face: bumper code; tow eyes: hazard patches
    nose = hull & c.front(0.6) & (x > xn - 0.6)
    style.text(c, y, z, CODE, 0.0, 0.96, 0.10, nose & (z < 1.13), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.55, z - 0.92, 0.10, 0.09, body & c.front(0.5) & (x > xn - 0.30) & (z < 1.05))

    # ---- hull sides: bolt rows along the sponson and under the roof edge, a seam per bin
    side = hull & c.side(0.8) & (z > spon) & (z < roof - 0.10) & (ay > g["hw_top"] - 0.02) & (ay < g["hw"] + 0.03)
    c.bolts(_periodic(x, 0.30, 0.0), z - 1.30, side & (np.abs(z - 1.30) < 0.03), r=0.02)
    c.seam(_nearest(x, [-1.95, 1.95]), side & (z < 1.75))
    bins = hull & c.side(0.8) & (ay > g["hw_top"] + 0.15) & (z > 1.76) & (z < 2.08)
    c.seam(_nearest(z, [1.96]), bins, w=0.010)
    vg = c.cov & (c.paint == GRILLE)
    c.fill(vg & ~c.top(0.5) & (np.abs(_periodic(z, 0.05)) < 0.013), "dark", 0.95)
    tg = vg & c.top(0.5) & (c.obj == OBJ_CHASSIS)
    c.fill(tg & (np.abs(_periodic(y, 0.08)) < 0.02), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(y, 0.08) - 0.035) < 0.008), "lite", 0.30)

    # ---- mission module: seams, the star and number on both sides, a red pinstripe, roof bolts, rear vents
    mside = hull & c.side(0.8) & (z > roof + 0.02) & (z < mod_z - 0.02) & (x > mx0 + 0.05) & (x < mx1t)
    c.seam(_nearest(x, [-2.95, -1.20]), mside & (z < 2.45))
    c.bolts(_periodic(x, 0.25, 0.1), z - 2.70, mside & (np.abs(z - 2.71) < 0.025), r=0.018)
    style.stripe(c, mside & (np.abs(z - 2.135) < 0.02), red)
    style.small_star(c, (x - 0.30) * (-sy), z - 2.28, 0.14, mside & (x > -0.10) & (x < 0.70), colour=red,
                     ring=cream)
    style.text(c, (x + 2.10) * (-sy), z, NUMBER, 0.0, 2.175, 0.235, mside & (x > -2.9) & (x < -1.25), colour=white,
               align="center")
    mroof = hull & c.top(0.9) & (np.abs(z - mod_z) < 0.03)
    c.seam(_nearest(x, [-1.20, 0.05]), mroof & (ay < 1.10))
    c.bolts(_periodic(x, 0.30, 0.0), ay - 1.12, mroof & (np.abs(ay - 1.12) < 0.03), r=0.018)
    mrear = hull & c.rear(0.7) & (x < mx0 + 0.02) & (z > roof + 0.05)
    style.vent(c, y + 0.55, z - 2.42, 0.30, 0.18, mrear & (y < -0.1), n=6)
    style.vent(c, y - 0.55, z - 2.42, 0.30, 0.18, mrear & (y > 0.1), n=6)

    # ---- rear: number on the ramp door, bumper code, hazard on the tow hooks
    rr = hull & c.rear(0.7) & (x < xr + 0.03) & (z < roof)
    style.text(c, -y, z, NUMBER, -0.30, 1.56, 0.16, rr & (np.abs(y - 0.30) < 0.20), colour=white, align="center")
    style.text(c, -y, z, CODE, -0.98, 1.12, 0.10, rr & (y > 0.72), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, -y + s * 1.18, z - 0.98, 0.10, 0.09, body & c.rear(0.5) & (x < xr - 0.10) & (z < 1.10))

    # ---- radar panel: array grid on the face, the red star, top-corner stripes and chevrons on the back
    hx, hy, hz = g["hinge"]
    px, py, pz = (np.array(g[k], np.float32) for k in ("px", "py", "pz"))
    X, Y, Z = x - hx, y - hy, z - hz
    pu = X * px[0] + Y * px[1] + Z * px[2]
    pv = X * py[0] + Y * py[1] + Z * py[2]
    pw = X * pz[0] + Y * pz[1] + Z * pz[2]
    (v0, v1), (w0, w1) = g["panel_v"], g["panel_w"]
    face = c.cov & (c.obj == OBJ_PANEL) & (c.group == G_FACE) & (pw > w1)
    c.fill(face & (np.abs(_periodic(pu, 0.145)) < 0.012), "dark", 0.85)
    c.fill(face & (np.abs(_periodic(pv, 0.145)) < 0.012), "dark", 0.85)
    style.small_star(c, pu, pv - 1.20, 0.34, face, colour=red, ring=cream)
    pan = c.cov & (c.obj == OBJ_PANEL) & (c.paint == BODY)
    back = pan & (pw < w0 + 0.005)
    # the back seen from behind: u to the viewer's right is -pu
    for k in range(2):
        vc = v1 - 0.65 - 0.30 * k
        style.chevron(c, -pu, pv - vc, 0.32, back & (np.abs(pu) < 0.45) & (np.abs(pv - vc) < 0.15), colour=red)
    for s in (1, -1):
        style.hazard(c, -pu + s * 1.20, pv - (v1 - 0.12), 0.22, 0.10, back, width=0.09, colours=(red, white))
    style.text(c, -pu, pv, "RADAR", 0.0, 0.42, 0.10, back & (np.abs(pu) < 0.6) & (pv < 0.70), colour=white,
               align="center")
    rim = pan & (pw > w0 + 0.01) & (pw < w1 - 0.01)
    c.bolts(_periodic(np.where(np.abs(pu) > 1.40, pv, pu), 0.25, 0.0), np.zeros_like(pu),
            rim & (np.abs((pw - (w0 + w1) / 2)) < 0.035), r=0.018)
    # electronics cabinet on the turntable: a vent; the turntable rim bolts
    tt = body & (c.obj == OBJ_TURRET)
    tx, ty, tz = g["tt"]
    c.bolts(_periodic(np.arctan2(y - ty, x - tx) * 0.6, 0.12, 0.0), np.zeros_like(x),
            tt & (np.abs(z - 2.93) < 0.025) & c.side(0.0), r=0.016)

    # ---- outriggers: hazard stripes along the beams and on the feet; jack housings with a seam
    beam = body & np.isin(c.obj, [OBJ_ARM05, OBJ_ARM06]) & (c.group == G_BEAM)
    style.hazard(c, x + y, z, 9.0, 9.0, beam & ~c.top(0.6), width=0.14)
    foot = c.cov & (c.group == G_FOOT)
    style.hazard(c, x + y, z, 9.0, 9.0, foot & c.side(0.0) & (c.nz < 0.5), width=0.08)

    # ---- sensor head: a seam round the window frame
    head = body & (c.obj == OBJ_HEAD)
    c.seam(_nearest(z - g["sd"][2], [0.20, 0.44]), head & c.side(0.6), w=0.010)

    # ---- wheels: rim lip and bolt circles
    centres = [(wx, g["wheel_z"]) for wx in g["axles"]]
    wo = c.cov & c.side(0.8) & (ay > g["wheel_y"] + 0.10) & np.isin(c.obj, [OBJ_CHASSIS, OBJ_T1, OBJ_T2, OBJ_T3, OBJ_T4])
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx, wz in centres:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wz, uz)
    disc = wo & (best < 0.33) & (c.paint == BODY)
    china_style.wheels(c, disc, best, 0.33)
    c.seam(best - 0.28, disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = 0.21
    a8 = ((ang / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team colour parts: straps over the roof stripe, the jacks' ram rings
    hc = c.cov & np.isin(c.obj, [OBJ_HC02, OBJ_HC03, OBJ_HC01])
    c.fill(hc & (c.paint == TARP) & c.top(0.8) & (np.abs(_periodic(y, 0.50)) < 0.015), "dark", 0.30)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, blotch=BLOTCH, weather=WEATHER)


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    zf = np.load(sys.argv[1])
    maps = {k: zf[k] for k in zf.files if k != "geo"}
    geo = json.loads(str(zf["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
