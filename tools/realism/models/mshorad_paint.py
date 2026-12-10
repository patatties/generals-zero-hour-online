"""Paints the M-SHORAD (Stryker A1 with the RIwP turret) atlas in the style of Zero Hour's USA vehicles (pure numpy).

The shared "style 2" (style.py: the Zero Hour originals' comic-like look, US tan scheme, bold lines, light tops and
dark sides, little grime) with the Stryker's own detail: roof plate seams and bolt rows, the engine access plate,
bolts on the add-on armour tiles, the rear ramp and its door, tyre tread blocks, wheel bolt circles, turret and
launcher panel lines. Decals (generic only, style.py's): our USA emblem on the hull sides, the rear roof hatch and
the turret base sides, bumper codes, the vehicle number, the coalition inverted V, NO STEP, the pod's round count and
a warning arrow, yellow/black hazard stripes on the nose and the rear. The Longbow Hellfires are olive drab with a
yellow (warhead) and a brown (motor) band and a dark radome (compose's extra).

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from mshorad.py.
Output: HxWx3 float images, top row first.
    python mshorad_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11))   # desert earth
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (mshorad.py): chassis, the four bone wheels, turret base, cradle, launchers, team colour
(OBJ_CHASSIS, OBJ_T1, OBJ_T2, OBJ_T3, OBJ_T4, OBJ_TURRET, OBJ_CRADLE, OBJ_LAUNCH,
 OBJ_HC01, OBJ_HC02, OBJ_HC03, OBJ_HC04) = range(12)


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    g = c.geo
    roof, hw = g["roof"], g["hw"]
    body = c.cov & (c.paint == BODY)
    chassis = c.obj == OBJ_CHASSIS
    hull = body & chassis & (c.group == 0)
    tiles = body & chassis & (c.group >= 10) & (c.group < 30)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)

    # ---- roof: plate seams, edge bolt rows, the engine deck and the rear hatch
    deck = hull & c.top(0.9) & (z > roof - 0.03) & (z < roof + 0.03)
    c.seam(_nearest(x, [1.32, 0.20, -2.38]), deck & (ay < hw - 0.10))
    c.seam(_nearest(ay, [0.98]) * sy, deck & (x < 2.5) & (x > -3.25))
    c.bolts(_periodic(x, 0.26, 0.0), ay - 1.10, deck & (np.abs(ay - 1.10) < 0.05) & (x < 2.45) & (x > -3.25))
    c.bolts(_periodic(ay, 0.24, 0.12), x - 2.47, deck & (np.abs(x - 2.47) < 0.05) & (ay < 1.10))
    c.rect(x, y, 1.40, -0.66, 0.20, 0.45, hull & c.top(0.9) & (z > roof), w=0.012)
    # glacis: the engine access plate (right), the plate seam, bolt rows
    gla = hull & (c.nz > 0.5) & (x > 2.56) & (z > 1.55)
    inside = c.rect(x, y, 3.02, -0.60, 0.36, 0.44, gla)
    c.bolts(np.where(np.abs(np.abs(x - 3.02) - 0.31) < 0.04, _periodic(y, 0.18, -0.60), _periodic(x, 0.18, 3.02)),
            np.where(np.abs(np.abs(x - 3.02) - 0.31) < 0.04, x - (3.02 + 0.31 * np.sign(x - 3.02)),
                     y - (-0.60 + 0.39 * np.sign(y + 0.60))), gla & (np.abs(inside + 0.05) < 0.035), r=0.024)
    c.seam(_nearest(ay, [0.08]) * sy, gla & (y > -0.10))
    c.bolts(_periodic(ay, 0.22, 0.11), x - 3.48, gla & (np.abs(x - 3.48) < 0.04) & (ay < 1.15))
    # grilles: intake slats across the engine deck, louvres on the side exhaust
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    c.fill(tg & (np.abs(_periodic(x, 0.07)) < 0.017), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(x, 0.07) - 0.028) < 0.007), "lite", 0.25)
    sg = gr & c.side(0.7)
    c.fill(sg & (np.abs(_periodic(z, 0.055)) < 0.016), "dark", 0.95)
    c.fill(sg & (np.abs(_periodic(z, 0.055) - 0.025) < 0.006), "lite", 0.22)
    # nose: bumper codes either side of the centre (black stencils, as on tan vehicles)
    fr = hull & c.front(0.7) & (x > g["x_nose"] - 0.05)
    style.text(c, -y, z, "A22", 0.55, 1.49, 0.11, fr, align="center")
    style.text(c, -y, z, "B-14", -0.55, 1.49, 0.11, fr, align="center")
    # rear: the ramp and its door, the code
    rr = hull & c.rear(0.7) & (x < g["x_rear"] + 0.03)
    c.rect(y, z, 0.0, 1.26, 0.74, 0.58, rr, w=0.022, k=0.75)
    c.rect(y, z, 0.36, 1.24, 0.25, 0.46, rr, w=0.016, k=0.7)
    c.bolts(_periodic(y, 0.20, 0.0), z - 1.79, rr & (np.abs(z - 1.79) < 0.04) & (ay < 0.70))
    style.text(c, y, z, "A22", -0.36, 1.46, 0.12, rr, align="center")
    # hazard stripes along the bottom edge of the rear plate and the nose
    style.hazard(c, y, z - (g["spon"] + 0.06), 1.25, 0.05, rr, width=0.10)
    style.hazard(c, y, z - 1.44, 0.85, 0.035, fr, width=0.10)
    # emblem on the rear roof hatch (seen from above), NO STEP by the engine deck
    hatch = c.cov & chassis & c.top(0.9) & (z > roof + 0.03) & (x < -2.40) & (x > -3.22)
    style.emblem(c, -y, x + 2.82, 0.30, hatch)
    style.no_step(c, -y, x, 0.14, 1.03, 0.09, deck & (x < 1.20) & (x > 0.95))

    # ---- armour tiles: bolt rows top and bottom, a bolt column at each end, slight tint per tile, inverted V
    so = tiles & c.side(0.8) & (ay > hw + 0.05)
    zb, zt = g["spon"] + 0.11, 1.76
    c.bolts(_periodic(x, 0.24, 0.05), z - zb, so & (np.abs(z - zb) < 0.05))
    c.bolts(_periodic(x, 0.24, 0.05), z - zt, so & (np.abs(z - zt) < 0.05) & (x < 2.5))
    ends = _nearest(x, [e + d for e in g["tile_x"] for d in (0.09, -0.09)])
    c.bolts(ends, _periodic(z, 0.19, zb), so & (np.abs(ends) < 0.05) & (z > zb + 0.08) & (z < zt - 0.08), r=0.026)
    tint = ((c.group * 0.6180339) % 1.0 - 0.5) * 0.08
    c.lite = np.where(so, c.lite + np.clip(tint, 0, None), c.lite)
    c.dark = np.where(so, np.maximum(c.dark, np.clip(-tint, 0, None)), c.dark)
    # under the team-colour stripe: the emblem (tile 2), the coalition inverted V (tile 3), the vehicle number (tile 4)
    style.emblem(c, -sy * (x + 0.83), z - 1.45, 0.14, so)
    style.chevron(c, -sy * (x - 0.15), z - 1.33, 0.26, so)
    style.text(c, -sy * (x - 1.13), z, "B14", 0.0, 1.35, 0.18, so, align="center")
    # the emblem again, bigger, on the front tile (no stripe there)
    style.emblem(c, -sy * (x - 2.95), z - 1.45, 0.15, so & (x > 2.6))

    # ---- wheels: tread blocks on the tyres, the sidewall shoulder, the rim lip and the bolt circle
    wz, wy, wr = g["wheel_z"], g["wheel_y"], g["wheel_r"]
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    for ax in g["axles"]:
        d = np.hypot(x - ax, z - wz)
        sel = d < best
        best = np.where(sel, d, best)
        ux = np.where(sel, x - ax, ux)
    uz = z - wz
    near = c.cov & (best < wr + 0.03) & (ay > g["lw"] - 0.05)
    t = ay - wy                                         # across the tyre (- inside, + outside)
    rubber = near & (c.paint == RUBBER)
    tread = rubber & (np.abs(c.ny) < 0.5) & (best > wr - 0.04)
    phi = np.arctan2(uz, ux)
    s = phi * wr + np.abs(t) * 0.7
    groove = (np.abs(_periodic(s, 0.13)) < 0.024) & (np.abs(t) > 0.025)
    c.fill(tread & groove, "dark", 0.75)
    c.fill(tread & (np.abs(t) < 0.012), "dark", 0.45)
    wall = rubber & (np.abs(c.ny) > 0.6) & (ay > wy)
    c.seam(best - (wr - 0.07), wall, w=0.012, k=0.45)
    c.fill(wall & (np.abs(_periodic(phi * (wr - 0.03), 0.10)) < 0.015) & (best > wr - 0.06), "dark", 0.35)
    rim = near & (c.paint == BODY) & c.side(0.8) & (ay > wy) & (best < 0.38)
    c.seam(best - 0.33, rim, w=0.016, k=0.65)
    c.seam(best - 0.17, rim, w=0.014, k=0.55)
    a10 = ((phi / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * 0.24
    c.bolts(a10, best - 0.24, rim & (np.abs(best - 0.24) < 0.04), r=0.024)

    # ---- radar panels: the array's outline and a fine grid; sensor head seams
    rad = body & chassis & (c.group >= 50)
    c.fill(rad & (np.abs(_periodic(z, 0.09)) < 0.006) & (z > roof + 0.12), "dark", 0.25)

    # ---- turret base: top edge bolts, mid seam, access panels on the sides
    t0, el = g["t0"], g["el"]
    tur = body & (c.obj == OBJ_TURRET)
    lx, ly, lz = x - t0[0], y - t0[1], z - t0[2]
    vert = tur & (np.abs(c.nz) < 0.5)
    u = lx * np.abs(c.ny) + ly * np.abs(c.nx)
    c.bolts(_periodic(u, 0.19, 0.0), lz - (g["base_top"] - 0.06), vert & (np.abs(lz - g["base_top"] + 0.06) < 0.04))
    c.seam(lz - 0.16, vert & (lz > 0.0))
    for cx_ in (-0.20, 0.25):
        c.rect(lx, lz, cx_, 0.20, 0.17, 0.10, vert & c.side(0.8), w=0.012)
    ttop = tur & c.top(0.9) & (lz > g["base_top"] - 0.02)
    c.seam(_nearest(lx, [-0.40]), ttop, w=0.012)
    c.bolts(_periodic(ly, 0.18, 0.0), lx - 0.48, ttop & (np.abs(lx - 0.48) < 0.04), r=0.024)

    # ---- cradle and launchers: panel lines, bolts, the pod's front frame and section joints
    ex, ez = x - el[0], z - el[2]
    cra = body & (c.obj == OBJ_CRADLE)
    c.seam(_nearest(ex, [0.05]), cra & c.side(0.8) & (np.abs(ez) < 0.24), w=0.012)
    # emblem on the turret base sides, warning stencil on the sight
    style.emblem(c, -np.sign(ly) * lx, lz - 0.20, 0.17, tur & c.side(0.7))
    c.bolts(_periodic(ex, 0.16, 0.0), ez - 0.19, cra & c.side(0.8) & (np.abs(ez - 0.19) < 0.035) & (ex < 0.38), r=0.022)
    lau = body & (c.obj == OBJ_LAUNCH) & (c.group == 0)
    fx01 = g["fx01"]
    pod = lau & (y > 0.5) & (x > fx01[0] - 1.80)
    c.seam(_nearest(x, [fx01[0] - 0.62, fx01[0] - 1.22]), pod & (np.abs(c.nx) < 0.5), w=0.014)
    c.bolts(_periodic(x, 0.20, 0.0), z - (fx01[2] + 0.15), pod & c.side(0.8) & (np.abs(z - fx01[2] - 0.15) < 0.03),
            r=0.020)
    c.bolts(_periodic(x, 0.20, 0.0), z - (fx01[2] - 0.15), pod & c.side(0.8) & (np.abs(z - fx01[2] + 0.15) < 0.03),
            r=0.020)
    pfront = pod & c.front(0.8) & (x > fx01[0] - 0.06)
    c.fill(pfront & ((np.abs(y - fx01[1]) < 0.008) | (np.abs(z - fx01[2]) < 0.008)), "dark", 0.6)
    hf = lau & (y < -0.5)
    c.bolts(_periodic(x, 0.22, 0.0), z - (g["fx02"][2] + 0.20), hf & c.side(0.8) & (np.abs(z - g["fx02"][2] - 0.20)
                                                                                     < 0.03), r=0.020)
    c.seam(_nearest(x, [el[0] + 0.55]), hf & c.side(0.8), w=0.012)
    # pod stencils: the round count and a danger stencil, a yellow band at the pod's rear
    pside = pod & c.side(0.8) & (y > fx01[1])
    style.text(c, -x, z, "4", -(fx01[0] - 0.85), fx01[2] - 0.09, 0.18, pside, align="center")
    style.stripe(c, pod & (np.abs(x - (fx01[0] - 1.60)) < 0.035), style.YELLOW)
    style.arrow(c, -x + (fx01[0] - 1.25), z - fx01[2], 0.16, pside)


    # ---- team-colour parts: board outlines, straps over the bags and tarps, the panel's hem
    hc = c.cov & (c.obj >= OBJ_HC01)
    stripe = hc & (c.obj == OBJ_HC01) & c.side(0.8)
    c.fill(stripe & (np.minimum(np.abs(z - g["hc_z"][0]), np.abs(z - g["hc_z"][1])) < 0.02), "dark", 0.45)
    bags = hc & (c.obj == OBJ_HC02) & (z > roof + 0.03)
    c.fill(bags & (np.abs(_periodic(x, 0.30, 0.0)) < 0.028), "strap", 1.0)
    vs17 = hc & (c.obj == OBJ_HC02) & (z < roof + 0.02) & (x > 1.3)
    hem = np.minimum(np.abs(np.abs(x - 1.63) - 0.225), np.abs(np.abs(y - 0.38) - 0.445))
    c.fill(vs17 & (hem < 0.012), "dark", 0.35)
    c.bolts(_periodic(y, 0.30, 0.38 - 0.445), np.abs(x - 1.63) - 0.215, vs17 & (np.abs(np.abs(x - 1.63) - 0.215) < 0.02),
            r=0.012, k=0.5)


# ------------------------------------------------------------------------------------------- compose
def missiles(c, col, s):
    """Longbow Hellfires: olive drab, yellow warhead band, brown motor band, dark radome."""
    mis = c.cov & (c.obj == OBJ_LAUNCH) & np.isin(c.group, [40, 41]) & (c.paint == BODY)
    xn = c.geo["fx02"][0]
    mc = np.where((c.x > xn - 0.07)[..., None], np.array((0.16, 0.16, 0.15), np.float32),
                  np.array(style.OLIVE, np.float32) * 1.2)
    mc = np.where((np.abs(c.x - (xn - 0.42)) < 0.03)[..., None], np.array(style.YELLOW, np.float32), mc)
    mc = np.where((np.abs(c.x - (xn - 0.95)) < 0.03)[..., None], np.array((0.48, 0.32, 0.16), np.float32), mc)
    sh = np.clip(s, 0, 1.6)[..., None]
    return np.where(mis[..., None], mc * (0.40 + 0.85 * sh), col)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    return style.compose(c, variant, layers=[("us_tan", None)], extra=missiles, weather=WEATHER)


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
