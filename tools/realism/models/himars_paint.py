"""Paints the M142 HIMARS atlas in the painted-light style of Zero Hour's USA vehicles (pure numpy, no Blender).

The look comes from the shared style module (style.py, "style 2": the originals' bright cream tops, strongly shaded
sides, clean value blocks, bold lines) with its US desert tan scheme and the weathering pass (weather.py, the WEATHER
line below); this module only draws the HIMARS's own detail and decals and composes with style.compose. The whole
launcher (module with its pod, crane, caps, turntable and cradle) is olive drab (a scheme of its own, "himars_pod"), so it reads as a separate
piece from the tan truck and cab.

Detail: the cab's big round armour bolts on every panel, its door and panel seams, the window frames and the mesh
grilles; deck seams, box lids and straps; the module's recessed side panels, rivet rows and top seams; the pod's face
frame and cap rings; tyre tread and rim bolts. Decals at the originals' density (generic,
no real unit insignia): a star-in-shield emblem of our own on the stowage box and the module's sides, the coalition
inverted V, unit codes on the cab front and the module's rear, white stencils, NO STEP and arrows on the pod, hazard
stripes on the bumpers, the module's face beam and the U-frame.

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from himars.py.
    python himars_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11))   # desert earth
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (himars.py)
OBJ_CHASSIS, OBJ_TURRET, OBJ_TURRETEL, OBJ_POD, OBJ_HC01, OBJ_HC02, OBJ_HC03, OBJ_CRANE, OBJ_CAB, OBJ_WHEELS = range(10)
TRUCK = [OBJ_CHASSIS, OBJ_CAB, OBJ_WHEELS]
HC_OBJS = [OBJ_HC01, OBJ_HC02, OBJ_HC03]
LAUNCHER = [OBJ_TURRET, OBJ_TURRETEL, OBJ_POD, OBJ_CRANE]

# the launcher's olive drab: a little darker on top than the tan, so it stands apart from the truck at RTS distance
POD = style.scheme("himars_pod", [(0.08, 0.09, 0.05), (0.17, 0.19, 0.11), (0.27, 0.30, 0.17), (0.39, 0.42, 0.26),
                                  (0.52, 0.55, 0.37), (0.70, 0.72, 0.55), (0.82, 0.84, 0.70)],
                   top_q=[0.36, 0.52, 0.64, 0.71, 0.76], side_q=[0.07, 0.12, 0.19, 0.28, 0.40])
AMBER = (0.98, 0.62, 0.12)


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & np.isin(c.obj, TRUCK)
    x, y, z = c.x, c.y, c.z
    yt = g["yt"]
    yc = y - yt                 # across the truck (its centre line)
    ay = np.abs(yc)
    sy = np.sign(yc)
    cx0, cxf, cx1, cz0, cz1 = g["cab"]
    hw = g["hw"]

    # ---- cab: big round bolts on every panel, door and panel seams, window frames, roof seams
    cab = ch & (x > cx0 - 0.01) & (x < cx1 + 0.03) & (z > cz0 - 0.03) & (c.group == 0)
    cside = cab & c.side(0.8) & (ay > hw - 0.02)
    c.rect(x, z, 2.38, 1.96, 0.44, 0.64, cside, w=0.020)                      # door
    c.rect(x, z, 2.52, 2.33, 0.19, 0.18, cside, w=0.018)                      # window frame
    c.rect(x, z, 2.80, 2.22, 0.06, 0.29, cside, w=0.016)                      # slot window frame
    c.seam(z - 1.52, cside & ((x < 1.92) | (x > 2.84)), w=0.016, k=0.65)
    c.seam(x - 1.70, cside & (z > cz0 + 0.05), w=0.016, k=0.6)
    c.bolts(_periodic(x, 0.26, 0.10), z - 1.40, cside & (np.abs(z - 1.40) < 0.05), r=0.034)
    c.bolts(_periodic(x, 0.26, 0.10), z - 2.62, cside & (np.abs(z - 2.62) < 0.05), r=0.034)
    c.bolts(x - 1.98, _periodic(z, 0.26, 0.0), cside & (np.abs(x - 1.98) < 0.05) & (z > 1.40) & (z < 2.55), r=0.030)
    facet = cab & (x > cxf - 0.01) & ~c.front(0.85) & ~c.top(0.85)            # the chamfered side facets
    c.bolts(_periodic(z, 0.30, 0.0), np.abs(x - (cxf + cx1) / 2) - 0.0, facet & (np.abs(x - (cxf + cx1) / 2) < 0.05),
            r=0.032)
    cfront = cab & c.front(0.85) & (x > cx1 - 0.02)
    c.seam(z - 2.13, cfront, w=0.018, k=0.7)
    c.seam(z - 1.72, cfront & (ay > 0.46), w=0.016, k=0.6)
    for zz in (1.92, 2.62):
        c.bolts(_periodic(yc, 0.32, 0.16), z - zz, cfront & (np.abs(z - zz) < 0.05) & (ay < 0.95), r=0.036)
    c.bolts(np.abs(ay) - 0.95, _periodic(z, 0.30, 0.10), cfront & (np.abs(ay - 0.95) < 0.05) & (z < 2.25), r=0.034)
    for s in (1, -1):
        c.rect(yc, z, s * 0.43, 2.385, 0.29, 0.15, cfront | (c.cov & (c.paint == METAL) & c.front(0.8) & (z > 2.2)),
               w=0.020)
    style.small_star(c, yc, z - 2.02, 0.07, cfront & (np.abs(yc) < 0.12) & (np.abs(z - 2.02) < 0.12), style.BLACK_INK)
    style.text(c, yc, z, "A24", -0.98, 1.50, 0.12, cfront, style.WHITE)
    style.text(c, yc, z, "17FA", 0.52, 1.80, 0.10, cfront)
    croof = cab & c.top(0.9) & (z > cz1 - 0.02)
    c.seam(_nearest(ay, [hw - 0.34]) * sy, croof & (x < cxf), w=0.016)
    c.seam(x - (cx0 + 1.20), croof, w=0.016)
    c.bolts(_periodic(x, 0.30, 0.05), ay - (hw - 0.40), croof & (np.abs(ay - hw + 0.40) < 0.05), r=0.030)
    r = np.hypot(x - (cx0 + 0.62), y - (yt - 0.42))
    c.seam(r - 0.36, c.cov & np.isin(c.obj, TRUCK) & c.top(0.8) & (r < 0.43) & (z > cz1), w=0.016)
    # grilles: a fine mesh (both directions) on the cab front and the bumper, slats on the intake and exhaust
    gr = c.cov & (c.paint == GRILLE)
    gf = gr & c.front(0.6)
    c.fill(gf & ((np.abs(_periodic(z, 0.045)) < 0.010) | (np.abs(_periodic(yc, 0.045)) < 0.010)), "dark", 0.95)
    c.fill(gr & c.top(0.6) & (np.abs(_periodic(x, 0.05)) < 0.014), "dark", 0.92)
    c.fill(gr & ~c.top(0.6) & ~c.front(0.6) & (np.abs(_periodic(z, 0.06)) < 0.018), "dark", 0.9)
    # bumper: hazard ends, the bumper code
    bfront = ch & c.front(0.8) & (x > g["x_front"] - 0.02) & (z < cz0)
    for s in (1, -1):
        style.hazard(c, yc - s * 1.12, z - 0.99, 0.08, 0.13, bfront, width=0.08)
    style.text(c, yc, z, "C-12", -0.30, 0.62, 0.09, bfront & (z < 0.85), style.WHITE)

    # ---- deck, boxes, rear
    xr = g["x_rear"]
    deck = ch & c.top(0.9) & (np.abs(z - g["deck_z"]) < 0.02)
    c.seam(_nearest(x, [xr + 0.9, -2.2, -1.0]), deck)
    c.bolts(_periodic(x, 0.25, 0.0), ay - (hw - 0.08), deck & (np.abs(ay - hw + 0.08) < 0.05), r=0.028)
    dside = ch & c.side(0.8) & (ay > hw - 0.02) & (z > 1.19) & (z < 1.41) & (x < 0.1)
    c.bolts(_periodic(x, 0.30, 0.0), z - 1.30, dside & (np.abs(z - 1.30) < 0.04), r=0.026)
    box = ch & (c.group == 3) & c.side(0.8) & (yc > 0)
    c.seam(z - 1.06, box, w=0.018)
    ax0, ax1 = g["axles"][1] + 0.72, g["axles"][0] - 0.72
    xm = (ax0 + ax1) / 2
    for b0, b1 in ((ax0, xm - 0.03), (xm + 0.03, ax1)):
        c.fill(box & (np.abs(_nearest(x, [b0 + 0.12, b1 - 0.12])) < 0.035) & (z < 1.06), "strap", 1.0)
    style.emblem(c, -(x - (ax0 + xm) / 2), z - 0.86, 0.17, box & (x < xm))
    style.text(c, -(x - (xm + ax1) / 2), z, "TOOLS", -0.22, 0.80, 0.08, box & (x > xm), style.WHITE)
    tank = ch & (c.group == 4)
    style.text(c, x, z, "DIESEL", ax0 + 0.30, 0.82, 0.08, tank & c.side(0.5) & (x < xm + 0.30))
    rb = ch & c.rear(0.7) & (x < xr + 0.02)
    for s in (1, -1):
        style.hazard(c, yc - s * 0.85, z - 0.92, 0.22, 0.11, rb, width=0.09)
    eqb = ch & (c.group == 13) & c.side(0.8)
    c.seam(z - 1.52, eqb, w=0.016)
    style.text(c, -x, z, "BII", -0.75, 1.30, 0.09, eqb & (yc > 0), style.WHITE)

    # ---- wheels: tyre tread blocks and sidewall line, rim bolts
    wr, wrin = g["wheel_r"], g["wheel_rin"]
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx in g["axles"]:
        d = np.hypot(x - wx, z - wr)
        sel = d < best
        best = np.where(sel, d, best)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wr, uz)
    ang = np.arctan2(uz, ux)
    wy = sum(g["wheel_y"]) / 2
    tyre = c.cov & (c.paint == RUBBER) & (best < wr + 0.02) & (best > wrin - 0.03)
    tread = tyre & (best > wr - 0.02) & ~c.side(0.8)
    lug = _periodic(ang * wr + 0.25 * np.abs(ay - wy), 0.15)
    c.fill(tread & (np.abs(lug) < 0.035), "dark", 0.9)
    c.fill(tread & (np.abs(ay - wy) < 0.035), "dark", 0.8)
    wall = tyre & c.side(0.8)
    c.fill(wall & (np.abs(best - (wr - 0.11)) < 0.01), "lite", 0.15)
    rim = c.cov & (c.paint == BODY) & c.side(0.8) & (best < wrin + 0.01) & (ay > 0.9)
    a8 = ((ang / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * 0.27
    c.bolts(a8, best - 0.27, rim & (np.abs(best - 0.27) < 0.045), r=0.028)
    c.seam(best - (wrin - 0.04), rim, w=0.02, k=0.7)

    # ---- faces seen only with the module raised (its underside, the cradle and turntable tops under it): the bake is
    # of the stowed pose, where they are shut in; give them the light of an open but shaded face, not black
    shut = c.cov & (((c.obj == OBJ_TURRET) & (c.nz > 0.7) & (z > g["deck_z"] + 0.12)) |
                    ((c.obj == OBJ_TURRETEL) & (c.nz < -0.7)))
    c.ao = np.where(shut, np.maximum(c.ao, 0.62), c.ao)
    c.aos = np.where(shut, np.maximum(c.aos, 0.75), c.aos)
    c.light = np.where(shut, np.maximum(c.light, 0.45), c.light)

    # ---- launcher module (TURRETEL, it tilts whole): recessed side panels, rivet rows, seams, emblem, stencils
    lx0, lx1, lz0, lz1, ly0, ly1 = g["llm"]
    lm = (ly0 + ly1) / 2
    yl = y - lm
    ayl = np.abs(yl)
    lhw = (ly1 - ly0) / 2
    llm = body & (c.obj == OBJ_TURRETEL) & (z > lz0 - 0.01)
    lside = llm & c.side(0.8) & (ayl > lhw - 0.02)
    ll = lx1 - lx0
    panels = [(lx0 + 0.10 + i * ll / 4, lx0 + (i + 1) * ll / 4 - 0.05) for i in range(4)]
    for p0, p1 in panels:
        c.rect(x, z, (p0 + p1) / 2, (lz0 + lz1) / 2 - 0.02, (p1 - p0) / 2, (lz1 - lz0) / 2 - 0.16, lside, w=0.018)
    c.bolts(_periodic(x, 0.18, 0.0), z - (lz1 - 0.05), lside & (np.abs(z - (lz1 - 0.05)) < 0.03), r=0.020)
    c.bolts(_periodic(x, 0.18, 0.0), z - (lz0 + 0.06), lside & (np.abs(z - (lz0 + 0.06)) < 0.03), r=0.020)
    u = np.where(yl > 0, -x, x)       # reads left to right on both sides
    em = (panels[1][0] + panels[1][1]) / 2
    style.emblem(c, u - np.where(yl > 0, -em, em), z - (lz0 + lz1) / 2, 0.26, lside)
    style.text(c, u, z, "GMLRS", np.where(yl > 0, -(panels[2][1] - 0.10), panels[2][0] + 0.10), lz1 - 0.30, 0.10,
               lside, style.WHITE)
    ltop = llm & c.top(0.9) & (z > lz1 - 0.01)
    c.seam(_nearest(x, [p[1] + 0.025 for p in panels[:3]]), ltop, w=0.016)
    c.bolts(_periodic(x, 0.25, 0.0), ayl - (lhw - 0.06), ltop & (np.abs(ayl - lhw + 0.06) < 0.04), r=0.022)
    style.no_step(c, x - lx0, yl, 0.15, -0.95, 0.08, ltop & (x < lx0 + 0.60))
    # back face: unit code, chevron on the left housing's door, the frame round the pod and the aft caps' rings
    lrear = llm & c.rear(0.7) & (x < lx0 + 0.02)
    px0, px1, pz0, pz1, py0, py1 = g["pod"]
    c.rect(yl, z, (py0 + py1) / 2 - lm, (pz0 + pz1) / 2, (py1 - py0) / 2 + 0.05, (pz1 - pz0) / 2 + 0.05,
           c.cov & (c.obj == OBJ_TURRETEL) & c.rear(0.7) & (x < lx0 + 0.02), w=0.020)
    style.text(c, -yl, z, "B-2", -(ly1 - lm) + 0.12, lz1 - 0.28, 0.12, lrear & (yl > (py1 - lm) + 0.05), style.WHITE)
    style.chevron(c, -yl - (-(ly1 - lm) + 0.36), z - (lz0 + 0.30), 0.18, lrear & (yl > (py1 - lm) + 0.05))
    cr = c.cov & (c.obj == OBJ_TURRETEL) & c.rear(0.7) & (x < lx0 - 0.03)
    rr = np.min([np.hypot(y - cy, z - cz) for cy, cz in g["cells"]], axis=0)
    c.seam(rr - (g["cap_r"] - 0.03), cr, w=0.014, k=0.7)
    style.text(c, -y, z, "FRONT", -(g["cells"][2][0]) - 0.10, g["cells"][2][1] - 0.03, 0.05, cr & (rr < g["cap_r"]))
    # front: hazard stripes on the beam over the face, the right machinery's plate
    lfront = c.cov & (c.obj == OBJ_TURRETEL) & c.front(0.7) & (x > lx1 - 0.13)
    style.hazard(c, yl, z - (lz1 - 0.035), lhw, 0.035, lfront & (z > lz1 - 0.08), width=0.08)
    c.rect(yl, z, (ly0 - lm + py0 - lm) / 2, 2.30, 0.12, 0.33, c.cov & (c.obj == OBJ_TURRETEL) & c.front(0.7)
           & (c.paint == METAL) & (x > lx1), w=0.016)
    # the pod's top between the housings: stencils and the arrow pointing to the face
    ptop = llm & c.top(0.9) & (np.abs(z - pz1) < 0.012) & (y > py0) & (y < py1)
    style.text(c, x, -yl, "6 RKT", px0 + 0.20, -(py1 - lm) + 0.05, 0.07, ptop & (x < px0 + 0.70), style.WHITE)
    style.arrow(c, yl - ((py0 + py1) / 2 - lm), x - (px1 - 0.30), 0.14, ptop & (x > px1 - 0.45))
    # the cradle under it (TURRET): bolts along its beams
    cradle = body & (c.obj == OBJ_TURRET) & c.side(0.8)
    c.bolts(_periodic(x, 0.20, 0.0), z - (lz0 - 0.08), cradle & (np.abs(z - (lz0 - 0.08)) < 0.03), r=0.018)

    # ---- crane: bolts along the booms, hazard stripes on the U-frame
    crane = body & (c.obj == OBJ_CRANE)
    ux0, ux1, uz1 = g["uf"]
    c.bolts(_periodic(x, 0.22, 0.0), z - 2.83, crane & c.side(0.8) & (np.abs(z - 2.83) < 0.03), r=0.020)
    uff = crane & (x > ux0 - 0.01) & (z > 2.90)
    style.hazard(c, yl + (z - uz1), z - (uz1 - 0.06), 3.0, 0.06, uff & ~c.side(0.8), width=0.10)

    # ---- caps (MISSILE): a ring pressed into each cap
    pface = c.cov & (c.obj == OBJ_POD) & c.front(0.8)
    rr = np.min([np.hypot(y - cy, z - cz) for cy, cz in g["cells"]], axis=0)
    c.seam(rr - (g["cap_r"] - 0.035), pface & (c.paint == BODY), w=0.014, k=0.7)


# ------------------------------------------------------------------------------------------- compose
def _extras(variant):
    def fn(c, col, s):
        # amber roof marker lights and front indicators (the style makes front lenses white)
        amber = (c.paint == LIGHT) & (((c.group == 11) & (c.z > 2.6)) | ((c.x > 3.2) & (np.abs(c.y - c.geo["yt"]) > 1.0)))
        col = np.where(amber[..., None], np.array(AMBER, np.float32) * (0.7 + 0.3 * np.clip(s, 0, 1))[..., None], col)
        # the module's underside, seen only when it is raised: olive in the shade, as the sides' darker half (the
        # style treats faces turned down as unseen and leaves them near black)
        under = c.cov & (c.obj == OBJ_TURRETEL) & (c.nz < -0.7) & (c.paint == BODY)
        uc = POD.colour(np.clip(0.42 + 0.08 * (c.nm - 0.5) - 0.10 * (1 - c.aos), 0, 1)) * (1 - 0.85 * c.dark)[..., None]
        col = np.where(under[..., None], uc, col)
        if variant == "damaged":
            # the right windscreen cracked: white crack lines from an impact point
            g = (c.paint == GLASS) & (c.x > 3.15) & (c.y < c.geo["yt"])
            cy, cz = c.geo["yt"] - 0.36, 2.42
            a = np.arctan2(c.z - cz, c.y - cy)
            r = np.hypot(c.z - cz, c.y - cy)
            crack = g & ((np.abs(_periodic(a * 7 / (2 * math.pi), 1.0)) < 0.04 + 0.02 / (r + 0.05)) | (np.abs(r - 0.07) < 0.008))
            col = np.where(crack[..., None], col * 0.4 + 0.55, col)
        if variant == "hulk":
            burnt = np.isin(c.paint, [GLASS, RUBBER])[..., None]
            col = np.where(burnt, col * 0.25, col)
        return col
    return fn


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    wp = np.isin(c.obj, LAUNCHER).astype(np.float32)
    return style.compose(c, variant, layers=[("us_tan", 1.0 - wp), (POD, wp)], extra=_extras(variant), weather=WEATHER)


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
