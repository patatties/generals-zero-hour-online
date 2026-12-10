"""Paints the ZBD-04 EW atlas (ecm.py) in the realism mod's shared style 2 (style.py: the Zero Hour originals'
stylised, comic-like look; pure numpy, no Blender), plain PLA olive (pla_green) like EA's China vehicles and like the
ZBD-04A on the Dragon (dragon_paint.py: the same hull detail, so the two read as one family).

This file only draws the vehicle's own detail: roof and glacis seams and bolt rows, the side armour panels' bolted
frames, grille slats, hatch rims, the turret's seams, road wheel rims and bolt circles, and the decals: a red star with
a cream rim on the trim vane (hull front), on the turret sides and on the middle side armour panels; the white
tactical number "506" on the turret sides and the rear door; bumper codes "2-31" front and rear; red-white stripes on
the trim vane ends; the jammer array's light radome face with a dark element grid and red-white RF hazard bars on its
frame; red bands on the yoke bearings; the small dish's light face; "RF" stencils and red-white hazard on the turret
rear cases; hazard stripes at the tow points.

Input: the baked maps and GEO from ecm.py. Output: HxWx3 float images, top row first.
    python ecm_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)

Text direction (render.py's side view, azimuth 90, looks at the model's +y side, the vehicle's LEFT, with the front
to the image's left): on the left side text runs along -x, on the right side along +x (u = -x * sign(y)); seen from
the front it runs along +y, from the rear along -y.
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (ecm.py)
(OBJ_CHASSIS, OBJ_WHEELS_L, OBJ_WHEELS_R, OBJ_BEACONS, OBJ_TURRET, OBJ_ARRAY, OBJ_HC06, OBJ_HC07) = range(8)
GROUND = 0.0
SCHEME = "pla_ea"               # china_style (compose sets it)
NUMBER = "506"
CODE = "2-31"
G_VANE, G_DISH, G_FACE = 9, 11, 20
RADOME = (0.80, 0.80, 0.74)


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    arr = c.cov & (c.obj == OBJ_ARRAY)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    roof = g["roof"]
    xo = g["xo"]
    tx, ty = g["turret"]
    t_z0, t_z1 = g["t_z0"], g["t_z1"]
    hw = g["hw"]
    xr = g["x_rear"]
    red, white, cream = style.RED, style.WHITE, style.CREAM

    # ---- roof: seams across and along, bolt rows along the edges, the cupola rim
    top = hull & c.top(0.9) & (np.abs(z - roof) < 0.03)
    c.seam(_nearest(x, [-1.55 + xo, tx + 1.15, g["x_glacis"]]), top & (ay < 1.40))
    c.seam(_nearest(ay, [1.05]) * sy, top & ((x < tx - 1.1) | (x > tx + 1.1)))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.36, top & (np.abs(ay - 1.36) < 0.04), r=0.022)
    d = np.hypot(x - 0.95, y - 0.62)
    c.seam(d - 0.27, hull & c.top(0.8) & (d < 0.34) & (z > roof + 0.2), w=0.012)
    # ---- glacis: bolt row along its top edge, grille slats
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

    # ---- trim vane (hull front): the big red star with a cream rim, red-white ends
    xv = 3.40 + xo
    vane = hull & (c.group == G_VANE) & c.top(0.6)
    style.small_star(c, y, -(x - xv), 0.29, vane & (ay < 0.60), colour=red, ring=cream)
    style.hazard(c, ay - 1.20, x - xv, 0.20, 0.40, vane, width=0.10, colours=(red, white))
    # bumper codes on the lower glacis and the rear, hazard stripes at the tow points
    lg = hull & (c.nx > 0.3) & (c.nz < 0.1) & (x > 2.7 + xo) & (z < 1.0)
    style.text(c, y, z, CODE, 0.62, 0.62, 0.11, lg & (y > 0.2), colour=white, align="center")
    style.text(c, y, z, "PLA", -0.62, 0.62, 0.11, lg & (y < -0.2), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.80, z - 0.58, 0.12, 0.09, body & c.front(0.5) & (x > 3.55 + xo))
        style.hazard(c, -y + s * 0.80, z - 0.58, 0.12, 0.09, body & c.rear(0.5) & (x < xr))
    rr = hull & c.rear(0.7) & (x < xr + 0.02)
    style.text(c, -y, z, NUMBER, 0.0, 1.24, 0.26, rr & (ay < 0.43), colour=white, align="center")
    style.text(c, -y, z, CODE, 1.10, 1.32, 0.10, rr & (ay > 0.5), colour=white, align="center")
    style.text(c, -y, z, CODE, -1.10, 1.32, 0.10, rr & (ay > 0.5), colour=white, align="center")
    # power unit: vent outline, a red band on its exhaust side; rear stowage boxes: red-white tips
    pu = hull & (np.abs(x - 0.80) < 0.48) & (np.abs(y + 0.68) < 0.41) & c.side(0.8) & (z > roof + 0.05)
    style.vent(c, x - 0.80, z - (roof + 0.20), 0.30, 0.10, pu & (y < -1.0), n=5)
    bx0, bx1 = g["box_x"]
    bxs = hull & (x > bx0 - 0.01) & (x < bx1 + 0.01) & (ay > 0.93) & (ay < 1.51) & (z > roof) & c.rear(0.7)
    style.hazard(c, -y, z - (roof + 0.15), 9.0, 0.12, bxs, width=0.12, colours=(red, white))

    # ---- side armour panels: bolted frames, the red star on the middle panel; skirt bolt rows
    side = hull & c.side(0.8) & (ay > hw + 0.05) & (z > 1.08)
    c.bolts(_periodic(x, 0.22, 0.0), z - 1.66, side & (np.abs(z - 1.66) < 0.03), r=0.02)
    c.bolts(_periodic(x, 0.22, 0.0), z - 1.18, side & (np.abs(z - 1.18) < 0.03), r=0.02)
    xm = 0.08 + xo
    style.small_star(c, -(x - xm) * sy, z - 1.42, 0.21, side & (x > xm - 0.83) & (x < xm + 0.82), colour=red,
                     ring=cream)
    style.arrow(c, -(x - (2.35 + xo)) * sy, z - 1.42, 0.22, side & (np.abs(x - (2.35 + xo)) < 0.2) & (y > 0))
    sk = hull & c.side(0.8) & (ay > g["skirt_y"] + 0.03) & (z < 1.0)
    c.bolts(_periodic(x, 0.25, 0.1), z - 0.55, sk & (np.abs(z - 0.55) < 0.03), r=0.02)

    # ---- turret: roof seams and bolts, the red star and the number on the sides (above the team-colour band)
    troof = tur & c.top(0.9) & (z > t_z1 - 0.02)
    c.seam(_nearest(x, [tx - 0.45]), troof & (ay > 0.30))
    c.bolts(_periodic(y - ty, 0.20, 0.10), x - (g["t_front"] - 0.40), troof & (np.abs(x - (g["t_front"] - 0.40)) < 0.03),
            r=0.02)
    tside = tur & (np.abs(c.ny) > 0.85) & (z > t_z0 + 0.31) & (z < t_z1 - 0.02) & (ay > 0.92)
    style.small_star(c, -(x - (tx + 0.28)) * sy, z - (t_z0 + 0.46), 0.11, tside & (x > tx - 0.05) & (x < tx + 0.62),
                     colour=red, ring=cream)
    for s in (1, -1):
        sel = tside & (x < tx - 0.08) & (sy == s)
        style.text(c, -x * s, z, NUMBER, -(g["t_rear"] + 0.40) * s, t_z0 + 0.33, 0.18, sel, colour=white, align="center")
    tfront = tur & c.front(0.7) & (z < t_z1 - 0.03)
    c.seam(_nearest(z, [t_z0 + 0.25]), tfront, w=0.012)
    # rear equipment cases: red-white band across the top, "RF" on each
    case = c.cov & (c.obj == OBJ_TURRET) & (x < g["t_rear"] + 0.01) & (z < t_z0 + 0.51) & (z > t_z0 + 0.09)
    cb = case & c.rear(0.7)
    style.hazard(c, -y, z - (t_z0 + 0.45), 9.0, 0.04, cb, width=0.10, colours=(red, white))
    for s in (1, -1):
        style.text(c, -y, z, "RF", -s * 0.48, t_z0 + 0.16, 0.14, cb & (sy == s), colour=white, align="center")

    # ---- the jammer array: light radome face with a dark grid, red-white RF hazard on the top and bottom bars
    tilt = g["tilt"]
    wa = g["wa"]
    nrm = np.array([math.cos(tilt), 0.0, math.sin(tilt)], np.float32)
    up = np.array([-math.sin(tilt), 0.0, math.cos(tilt)], np.float32)
    rx, rz = x - wa[0], z - wa[2]
    av = rx * up[0] + rz * up[2]                      # along the face, up
    an = rx * nrm[0] + rz * nrm[2]                    # out of the face
    facing = (c.nx * nrm[0] + c.nz * nrm[2]) > 0.9
    aw, ah, at = g["arr"]
    face = arr & (c.group == G_FACE) & facing & (c.paint == BODY) & (np.abs(an) < 0.03)
    style.stripe(c, face, RADOME)
    c.seam(_nearest(av, [-0.56, -0.28, 0.0, 0.28, 0.56]), face, w=0.008, k=0.5)
    c.seam(_nearest(y, [-0.93 + 0.31 * i - 0.155 for i in range(8)]), face, w=0.008, k=0.5)
    elem = arr & facing & (c.paint == METAL) & (an > 0.04)
    style.stripe(c, elem, (0.60, 0.62, 0.60))
    bars = arr & (c.paint == METAL) & (np.abs(np.abs(av) - (ah / 2 - 0.04)) < 0.06) & (an > -0.01)
    style.hazard(c, y, av, 9.0, 9.0, bars, width=0.16, colours=(red, white))
    # yoke bearings: red bands
    tc = np.array(wa) - nrm * (at / 2)
    bear = c.cov & (c.obj == OBJ_TURRET) & (np.hypot(x - tc[0], z - tc[2]) < 0.14) & (ay > aw / 2 + 0.03)
    c.decal(bear, red)
    # the small dish: a light face
    dish = c.cov & (c.obj == OBJ_TURRET) & (c.group == G_DISH) & (c.nz > 0.3) & (c.paint == BODY) & (z > t_z1 + 0.30)
    style.stripe(c, dish, RADOME)

    # ---- road wheels, sprocket hub and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], g["wheel_r"]) for wx in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.48) & np.isin(c.obj, [OBJ_WHEELS_L, OBJ_WHEELS_R])
    best = np.full(x.shape, 9.0, np.float32)
    rad = np.full(x.shape, 1.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx, wz, wr in wheels:
        dd = np.hypot(x - wx, z - wz)
        sel = dd < best
        best = np.where(sel, dd, best)
        rad = np.where(sel, wr, rad)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wz, uz)
    disc = wo & (best < rad - 0.04) & (c.paint == BODY)
    china_style.wheels(c, disc, best, rad)
    c.seam(best - (rad - 0.075), disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = rad * 0.42
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team-colour parts: straps over the roof strips, a frame line on the array's back plate
    hc = c.cov & (c.obj >= OBJ_HC06)
    panel = hc & (c.paint == TARP) & c.top(0.8)
    c.fill(panel & (np.abs(_periodic(x, 0.55)) < 0.014), "dark", 0.30)
    back = hc & (c.obj == OBJ_HC07) & (c.paint == TARP) & ((c.nx * nrm[0] + c.nz * nrm[2]) < -0.9)
    c.seam(np.maximum(np.abs(y) - (aw / 2 - 0.22), np.abs(av) - (ah / 2 - 0.22)), back, w=0.012, k=0.6)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, weather=WEATHER)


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
