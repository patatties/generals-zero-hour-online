"""Paints the M997 ambulance atlas (pure numpy) in the shared Generals-like style (style.py: canvas with bold lines,
value blocking onto the originals' top / side tones, US desert tan, decals) with the HMMWV's own detail:

  * hood with its raised centre section, latches, the vertical grille slots, crew door outlines and hinges;
  * the patient box: riveted aluminium panels (rivet rows along the seams, corners and the bottom edge), the
    stowage locker, the roof's heater / air-conditioner grille;
  * red crosses on white squares on both box sides, the rear door, the roof and the front of the box overhang
    (the Geneva emblem), as decals that keep the light of the surface;
  * decals at the originals' density: the USA emblem (style.emblem) on the crew doors, bumper and box codes,
    "LITTER 4", "NO STEP" on the roof and fenders, hazard stripes on the rear step, bumperettes and tow eyes;
  * tyres with a chevron tread and the rims' lug nuts.
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11))   # desert earth
from style import Canvas, _aa, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (m997.py)
OBJ_CHASSIS, OBJ_TURRET, OBJ_TURRETEL, OBJ_DOOR, OBJ_HC, OBJ_TIRE01 = 0, 1, 2, 3, 4, 5
WHITE = style.WHITE
RED = style.RED


# ------------------------------------------------------------------------------------------- markings
def _square_cross(u, v, cu, cv, half, aw, al, where, px):
    du, dv = np.abs(u - cu), np.abs(v - cv)
    white = _aa(np.maximum(du, dv), half, px) * where
    dc = np.minimum(np.maximum(du - al, dv - aw), np.maximum(du - aw, dv - al))
    red = _aa(dc, 0.0, px) * where
    return white, red


def markings(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sq = [  # (u, v, centre u, centre v, half, arm half-width, arm half-length, where)
        (x, z, -0.80, 1.78, 0.44, 0.115, 0.35, ch & c.side(0.85) & (ay > g["box_w"] - 0.005)),                  # sides
        (y, z, 0.0, 1.55, 0.44, 0.11, 0.35, c.cov & (c.paint == BODY) & (c.obj == OBJ_DOOR) & c.rear(0.8)),       # door
        (x, y, -0.75, 0.0, 0.70, 0.18, 0.56, ch & c.top(0.9) & (z > g["roof"] - 0.02) & (x > -1.6) & (x < 0.2)),   # roof
        (y, z, 0.0, 2.14, 0.18, 0.045, 0.14, ch & c.front(0.8) & (x > 0.9) & (z > 1.92)),                        # front
    ]
    for u, v, cu, cv, half, aw, al, where in sq:
        w, r = _square_cross(u, v, cu, cv, half, aw, al, where, c.px)
        c.decal(w, WHITE)
        c.decal(r, RED)
        # a thin dark rim, so the white square stands off the cream roof and the light sides
        du, dv = np.abs(u - cu), np.abs(v - cv)
        c.decal(_aa(np.abs(np.maximum(du, dv) - half), max(0.012, 0.8 * c.px), c.px) * where, style.BLACK_INK)


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    bw = g["box_w"]

    # ---- hood: centre section, the hood's rear edge at the cowl and its sides over the fenders, latches
    hood = ch & c.top(0.8) & (x > 1.50) & (x < 2.66) & (z > 1.0) & (z < 1.32)
    c.seam(_nearest(ay, [0.44]) * sy, hood & (x > 1.55) & (x < 2.55))
    c.seam(x - 1.53, hood & (ay < 1.04), w=0.012)
    c.seam(_nearest(ay, [1.02]) * sy, hood, w=0.010, k=0.55)
    c.bolts(_periodic(x, 0.18, 0.0), (ay - 0.50), hood & (np.abs(ay - 0.50) < 0.03) & (x > 1.6) & (x < 2.5), r=0.012)
    # fender sides: the arch's edge line and the cowl seam down the side
    fs = ch & c.side(0.85) & (ay > 1.04) & (ay < 1.07) & (x > 1.40)
    c.seam(x - 1.48, fs & (z > 0.62), w=0.010)
    # grille: vertical slots
    gr = c.cov & (c.paint == GRILLE) & (c.obj == OBJ_CHASSIS) & (x > 2.5)
    slot = (np.abs(_periodic(y, 0.064, 0.0)) < 0.019) & (z > 0.88) & (z < 1.06) & (np.abs(np.abs(y) - 0.62) > 0.13)
    c.fill(gr & slot, "dark", 0.92)
    c.fill(gr & (np.abs(_periodic(y, 0.064, 0.0) - 0.025) < 0.006) & (z > 0.88) & (z < 1.06), "lite", 0.22)
    # roof heater / air-conditioner grille: slats across
    eg = c.cov & (c.paint == GRILLE) & (x < -1.0) & c.top(0.8)
    c.fill(eg & (np.abs(_periodic(x, 0.045)) < 0.012), "dark", 0.9)

    # ---- crew doors: outline, hinge line, window frame
    dside = ch & c.side(0.8) & (ay > 1.01) & (ay < 1.09) & (x > 0.58) & (x < 1.42) & (z > 0.60) & (z < 1.85)
    c.rect(x, z, 1.00, 1.22, 0.36, 0.585, dside, w=0.012)
    c.seam(z - 1.215, dside & (x > 0.64) & (x < 1.36), w=0.008, k=0.5)
    c.bolts(x - 1.33, _periodic(z, 0.06, 0.0), dside & (np.abs(x - 1.33) < 0.02) & (z > 0.90) & (z < 1.06), r=0.010)

    # ---- the box: riveted aluminium
    bs = ch & c.side(0.85) & (ay > bw - 0.005) & (x < 0.99) & (z > 0.64)
    seams_x = [-1.45, -0.15, 0.62]
    c.seam(_nearest(x, seams_x), bs & (z > 1.12), w=0.008, k=0.45)
    rv = 0.11
    for sx in seams_x + [0.95, g["box_rear"] + 0.03]:
        c.bolts(x - sx, _periodic(z, rv, 0.0), bs & (np.abs(x - sx) < 0.025), r=0.011, k=0.5, hi=0.25)
    for sz in (0.70, 2.30):
        c.bolts(_periodic(x, rv, 0.0), z - sz, bs & (np.abs(z - sz) < 0.025), r=0.011, k=0.5, hi=0.25)
    c.bolts(_periodic(x, rv, 0.0), z - 1.16, bs & (np.abs(z - 1.16) < 0.025) & ((x < g["xr"] - 0.7) | (x > g["xr"] + 0.7)),
            r=0.011, k=0.5, hi=0.25)
    # locker door on the side, latches
    lk = ch & c.side(0.85) & (ay > bw + 0.01) & (np.abs(x + 0.30) < 0.42) & (np.abs(z - 0.91) < 0.22)
    c.rect(x, z, -0.30, 0.91, 0.37, 0.17, lk, w=0.010)
    for lx in (-0.55, -0.05):
        c.fill(lk & (np.abs(x - lx) < 0.035) & (np.abs(z - 1.04) < 0.02), "dark", 0.8)
    # box rear wall and the box front: rivets round the edges
    br = ch & c.rear(0.8) & (x < g["box_rear"] + 0.01) & (z > 0.66)
    c.bolts(_periodic(y, rv, 0.0), z - 2.50, br & (np.abs(z - 2.50) < 0.025), r=0.011, k=0.5)
    c.bolts(ay - 1.03, _periodic(z, rv, 0.0), br & (np.abs(ay - 1.03) < 0.025), r=0.011, k=0.5)
    bf = ch & c.front(0.8) & (x > 0.9) & (z > 1.9)
    c.bolts(ay - 1.03, _periodic(z, rv, 0.0), bf & (np.abs(ay - 1.03) < 0.025), r=0.011, k=0.5)
    # roof: panel seams along, rivets on them
    rf = ch & c.top(0.9) & (z > g["roof"] - 0.02)
    c.seam(_nearest(ay, [0.36]) * sy, rf & (x < 0.95), w=0.007, k=0.40)
    c.bolts(_periodic(x, 0.14, 0.0), ay - 1.02, rf & (np.abs(ay - 1.02) < 0.025), r=0.011, k=0.5)
    # rear door: panel outline and rivets
    dr = c.cov & (c.paint == BODY) & (c.obj == OBJ_DOOR) & c.rear(0.8)
    c.rect(y, z, 0.0, 1.55, 0.55, 0.70, dr, w=0.010, k=0.5)

    # ---- decals (vanilla Generals density: a few, bold)
    fb = body & np.isin(c.obj, [OBJ_CHASSIS, OBJ_HC]) & c.front(0.7) & (x > 2.88)
    style.text(c, -y, z, "C-12", 0.30, 0.57, 0.08, fb)
    style.text(c, -y, z, "A2", -0.80, 0.57, 0.08, fb)
    sideu = -x * sy                                          # reads left to right seen from outside
    bsd = ch & c.side(0.85) & (ay > bw - 0.005)
    style.text(c, sideu, z, "A-12", np.where(sy > 0, 1.80, -2.17), 1.40, 0.12, bsd)
    style.text(c, sideu, z, "LITTER 4", np.where(sy > 0, -0.52, 0.04), 1.40, 0.07, bsd)
    rf2 = ch & c.top(0.9) & (z > g["roof"] - 0.02)
    style.no_step(c, -y, x, np.where(y > 0, -0.98, 0.56), 0.40, 0.065, rf2)
    hd = ch & c.top(0.8) & (x > 1.5) & (x < 2.66) & (ay > 0.55) & (ay < 1.0)
    style.no_step(c, -y, x, -0.96, 2.28, 0.055, hd)
    style.text(c, -y, x, "C12", 0.62, 2.28, 0.08, hd)
    # the USA emblem on the crew doors' lower panels
    dv = ch & c.side(0.8) & (ay > 1.05) & (x > 0.66) & (x < 1.34) & (z > 0.66) & (z < 1.20)
    style.emblem(c, (x - 1.00) * -sy, z - 0.93, 0.20, dv)
    # hazard stripes on the rear step, the bumperettes and the front tow eyes
    hz = c.cov & (c.paint == METAL) & (c.obj == OBJ_CHASSIS) & (((x < g["box_rear"] - 0.02) & (z < 0.70)) | (x > 2.90))
    style.hazard(c, y, z, 9.0, 9.0, hz, width=0.07)

    # ---- tyres and rims
    for k, (cx, cy) in enumerate(g["wheels"]):
        on = c.cov & (c.obj == OBJ_TIRE01 + k)
        dx, dz = x - cx, z - g["wz"]
        r = np.hypot(dx, dz)
        ang = np.arctan2(dz, dx)
        dy = (y * g.get("ys", 1.0) - cy) * np.sign(cy) / g.get("tws", 1.0)   # + = outboard (tyres are not widened)
        rub = on & (c.paint == RUBBER)
        tread = rub & (r > g["tr"] - 0.035) & (np.abs(dy) < 0.13)
        chev = _periodic(ang * g["tr"] + 0.55 * np.abs(dy), 0.105)
        c.fill(tread & (np.abs(chev) < 0.022) & (np.abs(dy) > 0.018), "dark", 0.85)
        c.fill(tread & (np.abs(chev - 0.03) < 0.008), "lite", 0.18)
        wall = rub & (np.abs(dy) > 0.13)
        c.fill(wall & (np.abs(r - 0.47) < 0.006), "lite", 0.12)
        c.fill(wall & (np.abs(r - 0.335) < 0.008), "dark", 0.5)
        rim = on & (c.paint == BODY) & (dy > 0.10)
        c.seam(r - 0.285, rim & (r < 0.31), w=0.010, k=0.7)
        c.seam(r - 0.215, rim & (r < 0.24), w=0.008, k=0.5)
        a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * 0.175
        c.bolts(a8, r - 0.175, rim & (np.abs(r - 0.175) < 0.03), r=0.016, k=0.7)


# ------------------------------------------------------------------------------------------- compose
def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (the HOUSECOLOR meshes' texture)."""
    c = Canvas(maps, geo)
    # the body is built in real metres and widened by ys for the model: draw in the real metres
    c.y = c.y / geo.get("ys", 1.0)
    detail(c)
    markings(c)
    return style.compose(c, variant, layers=[("us_tan", None)], weather=WEATHER)


if __name__ == "__main__":
    # python m997_paint.py <bake.npz> <outdir> [variants]: paints from saved bakes (for tuning, needs Pillow)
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
