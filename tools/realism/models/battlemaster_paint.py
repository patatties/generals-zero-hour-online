"""Paints the Type 96B atlas (battlemaster.py) in the realism mod's shared style 2 (style.py), PLA olive (pla_green).

This file only draws the tank's own detail: deck and turret seams and bolt rows, grille slats, road wheel rims and
bolt circles, skirt bolts, and the decals: a red star with a cream rim on the lower front plate, on the heavy front
skirt sections and on the turret sides; the three-digit hull number "317" in white on the turret bins; bumper codes
"2-14" on the front plate; a red pinstripe along the sponsons; red bands either side of the fume extractor and on the
fuel drums; red / white stripes on the front mud guards; hazard stripes at the tow hooks; vents. The Nuke general's
texture (ng=True) puts yellow radiation trefoils on the bins instead of the number, paints the turret-rear canister
yellow with trefoils and hazard bands and adds hazard stripes on its gun.

Input: the baked maps and GEO from battlemaster.py. Output: HxWx3 float images, top row first.
    python battlemaster_paint.py <bake.npz> <outdir> [variants] [ng]   paints from saved bakes (needs Pillow)
"""
import math
import numpy as np

import style
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
(OBJ_CHASSIS, OBJ_WHEELS, OBJ_TURRET, OBJ_BARREL, OBJ_HC01, OBJ_HC02, OBJ_HC03, OBJ_REACTOR, OBJ_BARREL_NG,
 OBJ_HC02_NG) = range(10)
GROUND = 0.0
SCHEME = "pla_green"
NUMBER = "317"
CODE = "2-14"
G_DRUM = (30, 31)
G_CANISTER = 50


def trefoil(c, u, v, R, where, disc=style.YELLOW, ink=style.BLACK_INK):
    """Radiation trefoil (our drawing of the standard sign): a yellow disc, three black blades (two up, one down) and
    a black centre."""
    r = np.hypot(u, v)
    c.decal(where & (r < R * 1.18), disc)
    th = np.degrees(np.arctan2(u, v))       # 0 = up (+v), clockwise
    blade = np.zeros(r.shape, bool)
    for a in (60.0, 180.0, 300.0):
        d = np.abs((th - a + 180.0) % 360.0 - 180.0)
        blade |= d < 30.0
    c.decal(where & ((blade & (r > R * 0.32) & (r < R)) | (r < R * 0.20)), ink)


def detail(c: Canvas, ng=False):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    deck_z, tx, t_z1, gz, m = g["deck"], g["tx"], g["t_z1"], g["gz"], g["muzzle_x"]
    nose, tail = g["nose"], g["tail"]
    t_z0 = deck_z + 0.02

    # ---- deck: plate seams, bolt rows along the edges; the engine deck access panels
    deck = hull & c.top(0.9) & (np.abs(z - deck_z) < 0.03)
    c.seam(_nearest(x, [1.30, -1.25, -3.40]), deck & (ay < 1.68))
    c.seam(_nearest(ay, [1.15]) * sy, deck & (x < -1.25))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.66, deck & (np.abs(ay - 1.66) < 0.04), r=0.022)
    c.rect(x, y, -1.55, 0.0, 0.25, 0.55, deck, w=0.012)
    # glacis: weld line at the top, bolts on the ERA lids' rims come from the geometry
    gl = hull & (c.nx > 0.25) & (c.nz > 0.6) & (x > 1.85)
    c.seam(_nearest(x, [1.95]), gl & (ay < 1.70))
    # sponson sides: a red pinstripe along the upper edge, a bolt row under it
    sp = hull & c.side(0.85) & (ay > 1.70) & (z > 1.24) & (z < deck_z)
    style.stripe(c, sp & (np.abs(z - 1.40) < 0.035) & (x > tail + 0.10) & (x < nose - 0.30), style.RED)
    c.bolts(_periodic(x, 0.30, 0.0), z - 1.30, sp & (np.abs(z - 1.30) < 0.03), r=0.02)

    # ---- lower front plate: red star, bumper codes, hazard stripes at the tow hooks
    fr = hull & c.front(0.55) & (x > 2.85) & (z < 1.06) & (ay < 1.12)
    style.small_star(c, y, z - 0.80, 0.19, fr, colour=style.RED, ring=style.CREAM)
    for s in (1, -1):
        style.text(c, y, z, CODE, s * 0.72, 0.93, 0.09, fr, colour=style.WHITE, align="center")
        style.hazard(c, y - s * 0.80, z - 0.70, 0.16, 0.10, fr, width=0.07)
    # front mud guards: red / white stripes on their front faces
    mg = hull & c.front(0.6) & (x > nose - 0.06) & (ay > 1.16) & (z > 1.02) & (z < 1.12)
    style.hazard(c, y, z - 1.07, 2.0, 0.05, mg, width=0.10, colours=(style.RED, style.WHITE))
    # rear plate: bumper code, the fuel drums' red bands
    rr = hull & c.rear(0.7) & (x < tail + 0.10) & (z > 0.62)
    style.text(c, -y, z, CODE, 0.0, 0.68, 0.09, rr & (z < 0.82), colour=style.WHITE, align="center")
    drum = hull & np.isin(c.group, G_DRUM)
    style.stripe(c, drum & (np.abs(ay - 0.60) < 0.06), style.RED)

    # ---- skirts: bolts along the top, panel seams; the red star on the heavy front sections
    sk = hull & c.side(0.8) & (ay > 1.84)
    c.bolts(_periodic(x, 0.22, 0.05), z - 0.86, sk & (np.abs(z - 0.86) < 0.03) & (x < 2.18), r=0.02)
    fs = sk & (x > 2.24)
    style.small_star(c, (x - 2.78) * sy, z - 0.93, 0.19, fs, colour=style.RED, ring=style.CREAM)
    skf = hull & (c.nx > 0.4) & (ay > 1.72) & (z < 1.0) & (x > 2.9)
    style.hazard(c, ay, z - 0.80, 2.0, 0.30, skf, width=0.10, colours=(style.RED, style.WHITE))
    # exhaust frame
    c.rect(x, z, -2.55, 1.36, 0.30, 0.13, hull & c.side(0.8) & (ay > 1.74) & (np.abs(x + 2.55) < 0.40), w=0.012)

    # ---- grilles: slats
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    c.fill(tg & (np.abs(_periodic(x, 0.09)) < 0.022), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(x, 0.09) - 0.035) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.8)
    c.fill(vg & (np.abs(_periodic(z, 0.05)) < 0.014), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.05) - 0.022) < 0.006), "lite", 0.25)

    # ---- turret: roof seams and bolts, side weld lines, the stars, the bins' numbers (or the NG's trefoils)
    roof = tur & c.top(0.9) & (z > t_z1 - 0.01)
    c.seam(_nearest(x, [tx + 0.30, tx - 1.05]), roof & (ay < 1.40))
    c.seam(_nearest(ay, [0.25]) * sy, roof & (x > tx + 0.95))
    c.bolts(_periodic(y, 0.20, 0.10), x - (tx - 1.80), roof & (np.abs(x - (tx - 1.80)) < 0.03), r=0.02)
    tside = tur & c.side(0.75) & (z > t_z0) & (z < t_z1 - 0.02) & (ay > 1.30) & (ay < 1.66)
    c.seam(_nearest(z, [t_z1 - 0.10]), tside)
    style.small_star(c, (x - (tx + 0.22)) * sy, z - 2.03, 0.17, tside & (x > tx - 0.30) & (x < tx + 0.66),
                     colour=style.RED, ring=style.CREAM)
    bins = tur & c.side(0.8) & (ay > 1.86) & (np.abs(x - (tx - 1.08)) < 0.66)
    if ng:
        trefoil(c, (x - (tx - 1.08)) * sy, z - 2.00, 0.15, bins)
    else:
        style.text(c, (x - (tx - 1.08)) * (-sy), z, NUMBER, 0.0, 1.87, 0.26, bins, colour=style.WHITE,
                   align="center")
    # turret front (mantlet): a vent, the wedges' front faces a bolted frame
    wf = tur & (c.nx > 0.35) & (ay > 0.5) & (z < t_z1 - 0.02)
    c.bolts(_periodic(y, 0.16, 0.0), z - (t_z1 - 0.10), wf & (np.abs(z - (t_z1 - 0.10)) < 0.03), r=0.02)
    # rear bustle: a vent
    tr = tur & c.rear(0.7) & (x < tx - 1.85) & (z < t_z1)
    style.vent(c, -y, z - (t_z0 + 0.40), 0.40, 0.14, tr, n=6)

    # ---- gun: red bands either side of the fume extractor, collar lines
    fe = tx + 3.05
    gun = body & np.isin(c.obj, [OBJ_BARREL, OBJ_BARREL_NG])
    style.stripe(c, gun & ((np.abs(x - (fe - 0.10)) < 0.05) | (np.abs(x - (fe + 0.72)) < 0.05)), style.RED)
    if ng:
        ngun = body & (c.obj == OBJ_BARREL_NG) & (c.nz > 0.2)
        style.hazard(c, x - (tx + 2.70), y, 0.30, 0.30, ngun, width=0.10)

    # ---- the NG's canister: yellow, black trefoils on its rear face and top, hazard bands at the ends
    can = body & (c.obj == OBJ_REACTOR) & (c.group == G_CANISTER)
    xc, zc = tx - 3.02, 2.02
    style.stripe(c, can, style.YELLOW)
    for s in (1, -1):
        trefoil(c, -y + s * 0.50, z - zc, 0.20, can & c.rear(0.6), disc=style.YELLOW)
        style.hazard(c, ay - 0.92, x - xc + z, 0.08, 3.0, can & (np.abs(ay - 0.92) < 0.08), width=0.12)
    trefoil(c, -y, x - xc, 0.22, can & c.top(0.8) & (ay < 0.4), disc=style.YELLOW)

    # ---- road wheels and idler: rim lip, bolt circle
    wheels = [(wx, g["wheel_z"], g["wheel_r"]) for wx in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.60) & (c.obj == OBJ_WHEELS)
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
    c.seam(best - (rad - 0.10), disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = rad * 0.45
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team-colour parts: straps over the tarp
    hc = c.cov & np.isin(c.obj, [OBJ_HC01, OBJ_HC02, OBJ_HC03, OBJ_HC02_NG])
    panel = hc & (c.paint == TARP) & c.top(0.8)
    c.fill(panel & (np.abs(_periodic(y, 0.45)) < 0.015), "dark", 0.30)


def paint(maps, geo, variant="new", ng=False):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged'; ng: the Nuke general's decals."""
    c = Canvas(maps, geo)
    detail(c, ng)
    return style.compose(c, variant, layers=[(SCHEME, None)])


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    z = np.load(sys.argv[1])
    maps = {k: z[k] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    ngf = len(sys.argv) > 4 and sys.argv[4] == "ng"
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = paint(maps, geo, var, ngf)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}{'_ng' if ngf else ''}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
