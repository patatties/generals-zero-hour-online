"""Paints the M142 HIMARS atlas in the painted-light style of Zero Hour's USA vehicles (pure numpy, no Blender).

The look comes from the shared style module (style.py, "style 2": the originals' bright cream tops, strongly shaded
sides, clean value blocks, bold lines, little grime) with its US desert tan scheme; this module only draws the
HIMARS's own detail and decals and composes with style.compose.

Detail: door outlines and the bolted armour kit of the cab, grille slats, deck seams, the cradle's bolt rows, tyre
tread and rim bolts. Decals at the originals' density (generic, no real unit insignia): a star-in-shield emblem of our
own on the stowage box, the launcher's rear and the pod sides; the coalition inverted V; unit number and bumper codes;
"NO STEP" and arrows on the pod; hazard chevrons on the rear bumper and the stabiliser jacks; data plates.

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from himars.py.
    python himars_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (himars.py)
OBJ_CHASSIS, OBJ_TURRET, OBJ_TURRETEL, OBJ_POD, OBJ_HC01, OBJ_HC02, OBJ_HC03, OBJ_CRANE = range(8)
HC_OBJS = [OBJ_HC01, OBJ_HC02, OBJ_HC03]


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    cx0, cx1, cz0, cz1 = g["cab"]
    hw = g["hw"]

    # ---- cab: door outlines, the armour kit's bolt rows, roof seams, window frames
    cab = ch & (x > cx0 - 0.01) & (x < cx1 + 0.05) & (z > cz0 - 0.05)
    cside = cab & c.side(0.8) & (ay > hw - 0.01)
    c.rect(x * 1.0, z, 3.72, 2.00, 0.50, 0.72, cside, w=0.020)
    c.rect(x * 1.0, z, 2.95, 2.05, 0.30, 0.62, cside & (x < 3.20), w=0.018)
    c.bolts(_periodic(x, 0.22, 0.05), z - 1.44, cside & (np.abs(z - 1.44) < 0.05), r=0.03)
    c.seam(z - 1.52, cside, w=0.016, k=0.65)
    croof = cab & c.top(0.9) & (z > cz1 - 0.02)
    c.seam(_nearest(ay, [hw - 0.06]) * sy, croof)
    r = np.hypot(x - 2.98, y + 0.52)
    c.seam(r - 0.37, c.cov & (c.obj == OBJ_CHASSIS) & c.top(0.8) & (r < 0.44) & (z > cz1), w=0.016)
    cfront = cab & c.front(0.7) & (x > cx1 - 0.01)
    c.bolts(_periodic(y, 0.22, 0.11), z - 1.45, cfront & (np.abs(z - 1.45) < 0.05), r=0.03)
    c.seam(_nearest(ay, [0.60]) * sy, cfront & (z < 1.88) & (z > 1.36))
    # unit number (white) and bumper-style code (black) on the cab front either side of the grille
    style.text(c, y, z, "24", -0.95, 1.56, 0.22, cfront, style.WHITE, align="center")
    style.text(c, y, z, "A12", 0.95, 1.60, 0.12, cfront, align="center")
    # grilles: horizontal slats on the cab front and on the intake, vertical on the exhaust guard
    gr = c.cov & (c.paint == GRILLE)
    c.fill(gr & c.front(0.6) & (np.abs(_periodic(z, 0.07)) < 0.02), "dark", 0.95)
    c.fill(gr & c.front(0.6) & (np.abs(_periodic(z, 0.07) - 0.03) < 0.008), "lite", 0.30)
    c.fill(gr & c.top(0.6) & (np.abs(_periodic(x, 0.06)) < 0.016), "dark", 0.92)
    c.fill(gr & ~c.top(0.6) & ~c.front(0.6) & (c.obj == OBJ_CHASSIS) & (np.abs(_periodic(z, 0.06)) < 0.018), "dark", 0.9)
    c.fill(gr & c.top(0.6) & (c.obj == OBJ_TURRET) & (np.abs(_periodic(y, 0.05)) < 0.014), "dark", 0.9)

    # ---- deck, boxes, rear
    deck = ch & c.top(0.9) & (np.abs(z - g["deck_z"]) < 0.02)
    c.seam(_nearest(x, [-1.0, 0.4, 1.6]), deck)
    c.bolts(_periodic(x, 0.25, 0.0), ay - (hw - 0.08), deck & (np.abs(ay - hw + 0.08) < 0.05), r=0.028)
    box = ch & (c.group == 3) & c.side(0.8) & (y > 0)
    c.seam(z - 1.12, box, w=0.018)
    c.fill(box & (np.abs(_nearest(x, [0.95, 2.45])) < 0.04) & (z < 1.12), "strap", 1.0)
    bxm = (g["axles"][1] + g["axles"][0]) / 2
    style.emblem(c, -(x - bxm), z - 0.94, 0.20, box)
    tank = ch & (c.group == 4)
    style.text(c, x, z, "DIESEL", 1.68, 1.02, 0.08, tank & c.side(0.5), align="center")
    rb = ch & c.rear(0.7) & (x < g["x_rear"] + 0.02)
    for s in (1, -1):
        style.hazard(c, y - s * 1.0, z - 0.88, 0.22, 0.12, rb, width=0.09)
    jack = c.cov & (c.obj == OBJ_CHASSIS) & (c.group == 7) & (c.paint == METAL)
    style.hazard(c, x - g["x_rear"] - 0.20, z - 0.76, 0.25, 0.32, jack, width=0.09)

    # ---- wheels: tyre tread blocks and sidewall line, rim bolts
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx in g["axles"]:
        d = np.hypot(x - wx, z - g["wheel_r"])
        sel = d < best
        best = np.where(sel, d, best)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - g["wheel_r"], uz)
    ang = np.arctan2(uz, ux)
    wy = sum(g["wheel_y"]) / 2
    tyre = c.cov & (c.paint == RUBBER) & (best < g["wheel_r"] + 0.02) & (best > 0.34)
    tread = tyre & (best > g["wheel_r"] - 0.02) & ~c.side(0.8)
    lug = _periodic(ang * g["wheel_r"] + 0.25 * np.abs(np.abs(y) - wy), 0.14)
    c.fill(tread & (np.abs(lug) < 0.03), "dark", 0.9)
    c.fill(tread & (np.abs(np.abs(y) - wy) < 0.035), "dark", 0.8)
    wall = tyre & c.side(0.8)
    c.fill(wall & (np.abs(best - 0.49) < 0.01), "lite", 0.15)
    rim = c.cov & (c.paint == BODY) & c.side(0.8) & (best < 0.38) & (ay > 0.9)
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * 0.27
    c.bolts(a8, best - 0.27, rim & (np.abs(best - 0.27) < 0.045), r=0.03)
    c.seam(best - 0.33, rim, w=0.02, k=0.7)

    # ---- launcher: base, cradle, crane
    lx0, lx1, lz0, lz1, lhw = g["llm"]
    tb = body & (c.obj == OBJ_TURRET)
    c.bolts(_periodic(x, 0.25, 0.0), z - (lz0 - 0.07), tb & c.side(0.8) & (np.abs(z - lz0 + 0.07) < 0.04), r=0.026)
    llm = body & (c.obj == OBJ_TURRETEL)
    lside = llm & c.side(0.8)
    c.bolts(_periodic(x, 0.25, 0.0), z - (lz0 + 0.075), lside & (np.abs(z - lz0 - 0.075) < 0.045), r=0.026)
    lrear = llm & c.rear(0.7) & (x < lx0 + 0.02)
    c.rect(y, z, 0.0, (lz0 + lz1) / 2, lhw - 0.06, (lz1 - lz0) / 2 - 0.06, lrear, w=0.022)
    c.bolts(_periodic(y, 0.22, 0.0), z - (lz1 - 0.10), lrear & (np.abs(z - lz1 + 0.10) < 0.045), r=0.028)
    style.emblem(c, -y + 0.50, z - 2.30, 0.26, lrear)
    style.chevron(c, -y - 0.35, z - 2.55, 0.26, lrear)
    style.text(c, -y, z, "C-6", 0.35, 1.90, 0.13, lrear, style.WHITE, align="center")
    crane = body & (c.obj == OBJ_CRANE)
    c.bolts(_periodic(x, 0.30, 0.0), ay - (lhw - 0.11), crane & c.top(0.9) & (np.abs(ay - lhw + 0.11) < 0.05)
            & (np.abs(_periodic(x, 0.30, 0.0)) < 0.06), r=0.028)
    cends = crane & c.side(0.8) & ((x > lx1 - 0.45) | (x < lx0 + 0.35))
    style.hazard(c, x - (lx1 - 0.22), z - (lz1 - 0.10), 0.22, 0.12, cends, width=0.08)
    style.hazard(c, x - (lx0 + 0.15), z - (lz1 - 0.10), 0.18, 0.12, cends, width=0.08)

    # ---- pod: seams, emblem, stencils, data plates, NO STEP, the cells' recess rings
    pod = body & (c.obj == OBJ_POD)
    px0, px1, pz0, pz1, phw = g["pod"]
    pm = (px0 + px1) / 2
    pside = pod & c.side(0.8) & (ay > phw - 0.01)
    c.seam(z - (pz0 + pz1) / 2, pside & (np.abs(x - pm + 0.35) > 0.30), w=0.014, k=0.5)
    u = np.where(y > 0, -(x - pm), x - pm)       # reads left to right on both sides
    style.emblem(c, u - 0.35, z - (pz0 + pz1) / 2, 0.32, pside)
    style.text(c, u, z, "M26", -0.45, pz1 - 0.26, 0.14, pside, align="center")
    plate = pside & (np.abs(u + 0.50) < 0.22) & (np.abs(z - pz0 - 0.24) < 0.11)
    c.fill(plate, "inkw", 0.9)
    c.fill(plate & (np.abs(_periodic(z, 0.045)) < 0.009), "ink", 0.8)
    ptop = pod & c.top(0.9) & (z > pz1 - 0.01)
    on_top = ptop & (ay > 0.33)
    style.no_step(c, x - pm, ay, -0.95, 0.40, 0.09, on_top)
    for xa in (-0.10, 0.70):
        style.arrow(c, x - pm - xa, ay - 0.61, 0.16, on_top & (np.abs(x - pm - xa) < 0.12))
    pend = pod & (np.abs(c.nx) > 0.8)
    rr = np.min([np.hypot(y - cy, z - cz) for cy, cz in g["cells"]], axis=0)
    c.seam(rr - 0.235, pend, w=0.016, k=0.7)

    # ---- team-colour parts: straps over the bin tarps, the pod bands' edges
    hc = c.cov & np.isin(c.obj, HC_OBJS)
    tarp = hc & (c.obj == OBJ_HC02)
    c.fill(tarp & (np.abs(_nearest(x, [-1.05, -0.50, 0.05])) < 0.035), "strap", 1.0)


# ------------------------------------------------------------------------------------------- compose
def _hulk(c, col, s):
    """The hulk's cab is burnt out: glass black, tyres charred."""
    burnt = np.isin(c.paint, [GLASS, RUBBER])[..., None]
    return np.where(burnt, col * 0.25, col)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    return style.compose(c, variant, layers=[("us_tan", None)], extra=_hulk if variant == "hulk" else None)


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
