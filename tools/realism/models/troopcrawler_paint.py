"""Paints the ZBL-08 atlases (troopcrawler.py: the troop crawler's and the Assault crawler's, each its own bake) in
the realism mod's shared style 2 (style.py: the Zero Hour originals' stylised, comic-like look; pure numpy, no
Blender), plain PLA olive (pla_green) like EA's China vehicles.

This file only draws the vehicle's own detail: roof and glacis seams and bolt rows, the side bolt rows, grille slats,
hatch rims, the rear door's outline, tyre tread blocks and the rims' bolt circles, and the decals: a red star with a
cream rim on the glacis and on both sides (ahead of the side exit); a white three-digit number on both sides and on
the rear door ("417"; the Assault crawler "208"); bumper codes "2-14" front and rear; a red stripe with a white
pinstripe along the side skirts; red chevrons on the folded trim vane; red-white stripes on the bow corners;
hazard stripes on the side steps and the rear tow point; a red flash hider with a white ring on the 12.7 mm gun.
The Assault crawler adds red loudspeaker horns with white rims, red-white bar armour and yellow-black hazard bands on
its parapet ends.

Side text reads left to right seen from outside on both sides (u = -x on the left side (+y), +x on the right side);
front u = +y, rear u = -y.

Input: the baked maps and GEO from troopcrawler.py. Output: HxWx3 float images, top row first.
    python troopcrawler_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of a bake (troopcrawler.py build_set)
OBJ_CHASSIS, OBJ_WHEEL, OBJ_HC, OBJ_KIT = range(4)
SCHEME = "pla_ea"               # china_style (compose sets it)
NUMBER, NUMBER_A = "417", "208"
CODE = "2-14"
G_STEP_L, G_STEP_R = 8, 9
G_PARA_L, G_PARA_R, G_PARA_B = 35, 36, 37


def detail(c: Canvas):
    g = c.geo
    assault = g.get("assault", False)
    body = c.cov & (c.paint == BODY)
    hullm = body & np.isin(c.obj, [OBJ_CHASSIS, OBJ_KIT])
    ch = body & (c.obj == OBJ_CHASSIS)
    kit = body & (c.obj == OBJ_KIT)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    u_side = -x * sy                     # left to right seen from outside, both sides
    roof, spon, hw, side_top = g["roof"], g["spon"], g["hw"], g["side_top"]
    x_rear, x_nose, xrf = g["x_rear"], g["x_nose"], g["x_roof_f"]
    red, white, cream = style.RED, style.WHITE, style.CREAM
    number = NUMBER_A if assault else NUMBER

    # ---- roof: seams across, bolt rows along the edges, hatch rims
    top = ch & c.top(0.9) & (np.abs(z - roof) < 0.03)
    c.seam(_nearest(x, [-1.30, -2.68, 0.35]), top & (ay < 1.30))
    c.seam(y, top & (x < -1.35) & (ay < 0.05), w=0.012)
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.25, top & (np.abs(ay - 1.25) < 0.035), r=0.022)
    hatch = ch & c.top(0.9) & (z > roof + 0.04) & (z < roof + 0.08) & (x < -1.5)
    for hx in (-2.05, -3.30):
        d = np.maximum(np.abs(x - hx) - 0.35, np.abs(ay - 0.52) - 0.29)
        c.seam(d, hatch & (d < 0.04), w=0.010)
    # ---- glacis: bolt row at the roof edge, the red star, the driver's hatch rim
    gla = ch & (c.nz > 0.6) & (c.nx > 0.25) & (x > xrf) & (c.group != g["g_vane"])
    c.bolts(_periodic(y, 0.22, 0.11), x - (xrf + 0.08), gla & (np.abs(x - xrf - 0.08) < 0.035) & (ay < 1.25),
            r=0.022)
    style.small_star(c, y, -(x - 2.60), 0.22, gla & (np.abs(y) < 0.34) & (np.abs(x - 2.60) < 0.36), colour=red,
                     ring=cream)
    vane = body & (c.group == g["g_vane"]) & c.top(0.5)
    for k in range(2):
        style.chevron(c, y, x - (3.04 + 0.26 * k), 0.24, vane & (ay < 0.40), colour=red)
    c.seam(ay - 1.30, vane, w=0.012)
    # bow: bumper code and red-white corner stripes on the front face, hazard at the tow hooks
    bow = ch & c.front(0.7) & (x > x_nose - 0.02) & (z < 1.25)
    style.text(c, y, z, CODE, 0.0, 1.02, 0.11, bow & (ay < 0.4), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.82, z - 1.07, 0.16, 0.11, bow & (s * y > 0.5), width=0.09, colours=(red, white))
    # grilles: slats
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & (c.nz > 0.5)
    c.fill(tg & (np.abs(_periodic(y, 0.09)) < 0.022), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(y, 0.09) - 0.040) < 0.008), "lite", 0.30)
    vg = gr & (c.nz <= 0.5)
    c.fill(vg & (np.abs(_periodic(z, 0.06)) < 0.016), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.06) - 0.026) < 0.006), "lite", 0.25)

    # ---- sides: bolt rows top and bottom, the star ahead of the side exit, the number behind it
    side = hullm & c.side(0.8) & (ay > hw - 0.03) & (z > spon) & (z < side_top + 0.01)
    for zb in (spon + 0.06, side_top - 0.06):
        c.bolts(_periodic(x, 0.24, 0.0), z - zb, side & ch & (np.abs(z - zb) < 0.03), r=0.02)
    style.small_star(c, u_side - (-1.08 * sy), z - 1.68, 0.20, side & (np.abs(x - 1.08) < 0.40), colour=red,
                     ring=cream)
    style.text(c, u_side, z, number, 2.80 * sy, 1.53, 0.30, side & (np.abs(x + 2.80) < 0.45), colour=white,
               align="center")
    # skirts: a red stripe with a white pinstripe under it, all along
    sk = body & (c.obj == OBJ_CHASSIS) & c.side(0.8) & (ay > g["skirt"][1] - 0.01) & (z < spon) & (z > 0.8)
    style.stripe(c, sk & (z > 1.24) & (z < 1.36), red)
    style.stripe(c, sk & (z > 1.19) & (z < 1.215), white)
    # side steps: hazard stripes on the tread plates
    step = c.cov & np.isin(c.group, [G_STEP_L, G_STEP_R]) & c.top(0.8)
    style.hazard(c, x + 0.41, ay - 1.50, 0.38, 0.10, step, width=0.08)
    # shoulder (under the team-colour boards: only the ends show): a seam at the roof edge
    c.seam(z - (roof - 0.012), ch & ~c.top(0.9) & ~c.side(0.9) & (ay > 1.2) & (z > side_top), w=0.010)

    # ---- rear: door outline and hinges, the number on the door, bumper code, hazard at the tow pintle
    rr = hullm & c.rear(0.7) & (x < x_rear + 0.02)
    dd = np.maximum(np.abs(y) - 0.52, np.abs(z - 1.38) - 0.61)
    c.seam(dd, rr & (np.abs(dd) < 0.03), w=0.014)
    door = rr & (x < x_rear - 0.055) & (ay < 0.5)
    style.text(c, -y, z, number, 0.0, 1.02, 0.26, door & (z < 1.5), colour=white, align="center")
    fend = rr & (z < spon) & (ay > 1.02)
    style.text(c, -y, z, CODE, -1.24, 1.10, 0.11, fend & (y > 0), colour=white, align="center")
    style.hazard(c, -y - 1.24, z - 1.15, 0.20, 0.13, fend & (y < 0), width=0.10)
    pint = c.cov & (c.paint == METAL) & c.rear(0.6) & (x < x_rear - 0.1) & (z < 0.85) & (ay < 0.2)
    style.hazard(c, -y, z - 0.72, 0.12, 0.08, pint, width=0.06)

    # ---- remote weapon station: base seams, the flash hider red with a white ring
    rx, ryy = g["rws"]
    base = ch & (np.hypot(x - rx, y - ryy) < 0.56) & (z > roof + 0.07) & (z < roof + 0.31)
    c.seam(z - (roof + 0.20), base & c.side(0.5), w=0.010)
    fh = body & (c.group == g["g_barrel"])
    c.decal(fh, red)
    c.decal(fh & (np.abs(x - (rx + 1.50)) < 0.025), white)

    # ---- wheels: tread blocks on the tyre, the sidewall shoulder, the rim lip and bolt circle
    wx, wz, wr, wy = g["wx"][0], g["wz"], g["wheel_r"], g["wheel_y"]
    wo = c.cov & (c.obj == OBJ_WHEEL)
    r = np.hypot(x - wx, z - wz)
    phi = np.arctan2(z - wz, x - wx)
    t = y - wy
    rub = wo & (c.paint == RUBBER)
    tread = rub & (np.abs(c.ny) < 0.5) & (r > wr - 0.03)
    s_ = phi * wr + np.abs(t) * 0.8
    groove = (np.abs(_periodic(s_, 0.15)) < 0.030) & (np.abs(t) > 0.03)
    c.fill(tread & groove, "dark", 0.80)
    c.fill(tread & (np.abs(t) < 0.014), "dark", 0.5)
    wall = rub & (np.abs(c.ny) > 0.6) & (t > 0)
    c.seam(r - (wr - 0.10), wall, w=0.012, k=0.45)
    c.fill(wall & (np.abs(_periodic(phi * (wr - 0.04), 0.11)) < 0.016) & (r > wr - 0.08), "dark", 0.35)
    rim = wo & (c.paint == BODY) & c.side(0.8) & (t > 0)
    china_style.wheels(c, rim, r, g["rim_r"])
    c.seam(r - (g["rim_r"] - 0.03), rim, w=0.016, k=0.65)
    c.seam(r - 0.26, rim, w=0.012, k=0.55)
    a10 = ((phi / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * 0.21
    c.bolts(a10, r - 0.21, rim & (np.abs(r - 0.21) < 0.035), r=0.024)

    # ---- the Assault kit: armour panel bolts, red horns with white rims, red-white bar armour, parapet hazard ends
    if assault:
        app = kit & c.side(0.8) & (ay > hw + 0.10)
        c.bolts(_periodic(x, 0.22, 0.05), z - (spon + 0.10), app & (np.abs(z - (spon + 0.10)) < 0.03), r=0.024)
        c.bolts(_periodic(x, 0.22, 0.05), z - (side_top - 0.10), app & (np.abs(z - (side_top - 0.10)) < 0.03),
                r=0.024)
        horns = c.cov & np.isin(c.group, g["horn_groups"]) & (c.paint == BODY)
        c.decal(horns, red)
        mx, mz = -2.70, roof + 0.87
        dist = np.hypot(np.hypot(x - mx, y), z - mz)
        c.decal(horns & (dist > 0.76), white)
        cage = c.cov & (c.group == g["g_cage"]) & (c.paint == BODY) & c.front(0.5)
        style.hazard(c, y, z - 1.04, 1.6, 0.5, cage, width=0.22, colours=(red, white))
        para = kit & np.isin(c.group, [G_PARA_L, G_PARA_R]) & c.top(0.8)
        c.bolts(_periodic(x, 0.25, 0.0), ay - 1.19, para & (np.abs(ay - 1.19) < 0.03), r=0.02)
        pe = kit & np.isin(c.group, [G_PARA_L, G_PARA_R]) & c.side(0.8) & (np.abs(x + 1.62) < 0.18)
        style.hazard(c, x + 1.55, z - (roof + 0.27), 0.18, 0.10, pe, width=0.08)
        spk = kit & (c.group == g["g_spk"]) & c.side(0.8) & (z < roof + 0.3)
        style.vent(c, u_side - 2.70 * sy, z - (roof + 0.13), 0.14, 0.07, spk, n=5)

    # ---- team-colour parts: lip lines on the boards
    hc = c.cov & (c.obj == OBJ_HC)
    c.fill(hc & (c.nz < 0.9) & (np.abs(_nearest(x, [-2.70, -0.98, 0.60])) < 0.012), "dark", 0.35)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, weather=WEATHER)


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
