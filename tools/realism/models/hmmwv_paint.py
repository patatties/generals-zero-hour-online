"""Paints the HMMWV M1151 atlas (hmmwv.py) in the style of Zero Hour's own USA vehicles (pure numpy).

The shared style (style.py, "style 2": the originals' comic-like value blocking, US desert tan, its decals and
damage); only the painted detail is the HMMWV's own: hood and grille, door outlines with the armoured windows' bolted frames,
rocker and bed bolts, tread-plate bed floor, bumper codes, the O-GPK's plate seams, the ITAS, the tyres' tread
blocks and sidewalls and the rims' beadlock bolts (painted, so the spinning tyres show it), and its decals: the
USA shield emblem on the front doors, big unit numbers on the rear doors, bumper codes, NO STEP and arrows on the
fenders, a star on the hood, hazard stripes on the bumper ends, a chevron on the tailgate, can stencils, TOW.
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11))   # desert earth
from style import Canvas, _aa, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_CHASSIS, OBJ_TURRET, OBJ_TURRETUP, OBJ_T1, OBJ_T2, OBJ_T3, OBJ_T4, OBJ_HC1, OBJ_HC2, OBJ_HC3 = range(10)


def detail(c: Canvas):
    g = c.geo
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    cw, bw = g["cw"], g["bw"]

    # ---- hood: the panel's outline, the fender seams, latches' bolts and the cowl's bolt row
    hood = ch & c.top(0.8) & (x > 1.22) & (z > 1.12) & (z < 1.40)
    c.seam(_nearest(ay, [0.80]) * np.sign(y), hood & (x < 2.68))
    c.seam(x - 1.27, hood, w=0.012)
    c.bolts(_periodic(y, 0.16, 0.08), x - 1.31, hood & (np.abs(x - 1.31) < 0.04), r=0.022)
    c.rect(x, y, 1.98, 0.0, 0.58, 0.46, hood, w=0.010, k=0.45)
    # grille: vertical slots between the lamps, and the bumper codes
    gr = ch & c.front(0.6) & (x > 2.66) & (z > 0.66) & (z < 1.10)
    slots = (np.abs(_periodic(y, 0.075)) < 0.016) & (ay < 0.40) & (z > 0.72) & (z < 1.05)
    c.fill(gr & slots, "dark", 0.92)
    c.fill(gr & (np.abs(_periodic(y, 0.075) - 0.026) < 0.006) & (ay < 0.40) & (z > 0.72) & (z < 1.05), "lite", 0.25)
    bump = ch & c.front(0.7) & (x > g["front"] - 0.02)
    style.text(c, y, z, "3-7C", -0.95, 0.61, 0.10, bump)
    style.text(c, y, z, "B12", 0.45, 0.61, 0.10, bump)
    c.bolts(_periodic(y, 0.30, 0.15), z - 0.74, bump & (np.abs(z - 0.74) < 0.03), r=0.02)

    # ---- doors: outline of each door, the windows' bolted armour frames, a seam at the belt line
    dside = ch & c.side(0.8) & (ay > cw + 0.02)
    for x0, x1 in ((0.10, 1.16), (-0.98, 0.06)):
        on = dside & (x > x0 - 0.02) & (x < x1 + 0.02)
        c.seam(z - 1.33, on & (x > x0 + 0.03) & (x < x1 - 0.03), w=0.012)
    for cx, hx in ((0.47, 0.26), (-0.46, 0.36)):
        fr = dside & (np.abs(x - cx) < hx + 0.07) & (np.abs(z - 1.61) < 0.25)
        c.rect(x, z, cx, 1.61, hx + 0.03, 0.21, fr, w=0.012, k=0.6)
        c.bolts(_periodic(x, 0.11, cx), z - 1.36, fr & (np.abs(z - 1.36) < 0.025), r=0.016)
        c.bolts(_periodic(x, 0.11, cx), z - 1.86, fr & (np.abs(z - 1.86) < 0.025), r=0.016)
    # the emblem on the front doors (u runs to the viewer's right on each side)
    u_side = np.where(y > 0, -x, x)
    fd = dside & (x > 0.12) & (x < 1.14)
    style.emblem(c, u_side - np.where(y > 0, -0.62, 0.62), z - 1.15, 0.19, fd)
    # rocker armour bolts, cab side seam behind the doors
    rock = ch & c.side(0.8) & (z < 0.62) & (ay > cw)
    c.bolts(_periodic(x, 0.20, 0.0), z - 0.56, rock & (np.abs(z - 0.56) < 0.03), r=0.018)

    # ---- roof: seams, bolts around the ring adapter
    roof = ch & c.top(0.9) & (z > 1.92) & (z < 1.96)
    c.seam(_nearest(x, [0.55, -0.80]), roof, w=0.012)
    rr = np.hypot(x - g["tx"], y)
    ang = np.arctan2(y, x - g["tx"])
    a = ((ang / (2 * math.pi) * 24) % 1.0 - 0.5) * (2 * math.pi / 24) * 0.70
    c.bolts(a, rr - 0.70, roof & (np.abs(rr - 0.70) < 0.03), r=0.02)

    # ---- bed: tread plate floor, wall seams and bolts, tailgate code
    floor_ = ch & c.top(0.9) & (x < -1.04) & (np.abs(z - 1.10) < 0.02) & (ay < 0.70)
    d1 = np.abs(_periodic(x + y, 0.07)) < 0.006
    d2 = np.abs(_periodic(x - y, 0.07)) < 0.006
    c.fill(floor_ & (d1 | d2), "lite", 0.10)
    walls = ch & c.side(0.8) & (x < -1.02) & (z > 1.12)
    c.bolts(_periodic(x, 0.17, 0.0), z - 1.44, walls & (np.abs(z - 1.44) < 0.03), r=0.017)
    tg = ch & c.rear(0.7) & (x < g["rear"] + 0.03)
    style.text(c, -y, z, "B12", -0.55, 1.24, 0.10, tg)
    c.seam(z - 1.13, tg & (z > 1.0), w=0.012)

    # ---- turrets: plate seams and bolt rows, the ITAS tube's bands
    tur = body & np.isin(c.obj, [OBJ_TURRET, OBJ_TURRETUP])
    tz = g["tz"]
    c.bolts(_periodic(x + y, 0.14), z - (tz + 0.50), tur & (np.abs(z - (tz + 0.50)) < 0.025) & (c.nz < 0.5), r=0.017)
    c.seam(z - (tz + 0.20), tur & (c.nz < 0.5) & (z > tz), w=0.010, k=0.5)
    wb = g["weaponb"]
    tube = tur & (np.hypot(y - wb[1], z - wb[2]) < 0.125) & (x < wb[0] - 0.05)
    c.seam(_nearest(x, [wb[0] - 0.95, wb[0] - 0.35]), tube, w=0.012)

    # ---- tyres: tread blocks, the centre groove, sidewall rings; rims: beadlock bolt ring and hub bolts
    for k, (wx, wy, wz) in enumerate(g["wheels"]):
        t = c.cov & (c.obj == OBJ_T1 + k)
        r = np.hypot(x - wx, z - wz)
        ang = np.arctan2(z - wz, x - wx)
        lat = y - wy
        rub = t & (c.paint == RUBBER)
        tread = rub & (r > 0.49) & (np.abs(c.ny) < 0.6)
        stag = np.where(lat > 0, 0.0, 0.5)
        blk = _periodic(ang / (2 * math.pi) * 24 + stag, 1.0)
        c.fill(tread & (np.abs(blk) < 0.16), "dark", 0.85)
        c.fill(tread & (np.abs(lat) < 0.014), "dark", 0.8)
        c.fill(tread & (np.abs(blk - 0.22) < 0.05), "lite", 0.12)
        sw = rub & (np.abs(c.ny) > 0.5)
        c.seam(r - 0.46, sw, w=0.006, k=0.5)
        c.fill(sw & (np.abs(r - 0.40) < 0.012) & (np.abs(_periodic(ang * 0.40, 0.035)) < 0.010), "lite", 0.12)
        rim = t & (c.paint == BODY) & (np.abs(c.ny) > 0.5)
        a16 = ((ang / (2 * math.pi) * 16) % 1.0 - 0.5) * (2 * math.pi / 16) * 0.215
        c.bolts(a16, r - 0.215, rim & (np.abs(r - 0.215) < 0.03), r=0.014)
        c.seam(r - 0.16, rim, w=0.008, k=0.6)
        hub = t & (c.paint == METAL)
        a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * 0.10
        c.bolts(a8, r - 0.10, hub & (np.abs(r - 0.10) < 0.025), r=0.014)

    # ---- decals (vanilla-Generals density): unit numbers, stencils, hazard stripes, chevrons, a small star
    rd = dside & (x < 0.0) & (x > -0.95)
    style.text(c, u_side, z, "21", np.where(y > 0, 0.47, -0.47), 0.98, 0.22, rd, colour=style.WHITE, align="center")
    style.text(c, u_side, z, "B12", np.where(y > 0, -1.04, 0.30), 0.98, 0.08, fd, colour=style.BLACK_INK)
    hz = ch & c.top(0.8) & (x > 1.5) & (z > 1.1)
    for sgn in (1, -1):
        e = hz & (sgn * y > 0.64) & (sgn * y < 1.15)
        style.no_step(c, x if sgn > 0 else -x, sgn * y, 1.75 if sgn > 0 else -2.45, 0.82, 0.07, e)
        style.arrow(c, x - 2.25, sgn * y - 1.02, 0.14, e)
    style.small_star(c, -y, x - 2.03, 0.15, hz & (np.abs(y) < 0.26), colour=style.WHITE)
    style.hazard(c, y - np.sign(y) * 0.95, z - 0.66, 0.16, 0.14, bump & (ay > 0.78))
    rb = c.cov & (c.paint == METAL) & c.rear(0.6) & (x < g["rear"] + 0.01)
    style.hazard(c, y - np.sign(y) * 0.85, z - 0.66, 0.14, 0.06, rb)
    style.chevron(c, -y, z - 1.28, 0.14, tg & (np.abs(y) < 0.2) & (z > 1.15))
    cans = body & (c.group == 50) & (c.nx > 0.7)
    style.text(c, y, z, "FUEL", 0.62, 1.38, 0.045, cans & (y > 0.5), align="center")
    style.text(c, y, z, "H2O", -0.62, 1.38, 0.05, cans & (y < -0.5), align="center")
    style.text(c, x, -(y - wb[1]), "TOW", wb[0] - 0.62, -0.035, 0.07, tube & (c.nz > 0.5))

    # ---- team-colour parts: straps over the load, tie-down cords on the hood panel, board outlines
    hc = c.cov & np.isin(c.obj, [OBJ_HC1, OBJ_HC2, OBJ_HC3])
    load = hc & (c.obj == OBJ_HC1) & (x < -1.0)
    c.fill(load & (np.abs(_nearest(x, [-1.25, -1.60])) < 0.025) & (z > 1.15), "strap", 1.0)
    panel = hc & (c.obj == OBJ_HC1) & (x > 1.5)
    c.fill(panel & ((np.abs(np.abs(y) - 0.47) < 0.012) | (np.abs(np.abs(x - 2.02) - 0.37) < 0.012)), "dark", 0.35)
    boards = hc & c.side(0.8)
    c.fill(boards & (np.minimum(np.abs(z - 1.19), np.abs(z - 1.41)) < 0.012), "dark", 0.5)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged': the shared style (style.py), US desert tan."""
    c = Canvas(maps, geo)
    detail(c)
    return style.compose(c, variant, layers=[("us_tan", None)], weather=WEATHER)


if __name__ == "__main__":
    # python hmmwv_paint.py <bake.npz> <outdir>: paints the variants from saved bakes (for tuning, needs Pillow)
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
