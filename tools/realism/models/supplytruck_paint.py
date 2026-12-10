"""Paints the SX2190 supply truck atlas (supplytruck.py) in the realism mod's shared style 2 (style.py: the Zero Hour
originals' stylised, comic-like look; pure numpy, no Blender), plain PLA olive (pla_green) like EA's China vehicles.

This file only draws the truck's own detail: the cab's tilt line, door outlines and roof bolt rows, grille slats,
the hatch rim, perforated heat shields on the exhaust stacks, the dropsides' panel lines, floor planks, the fuel tank's
straps, tyre lugs and the rims' stud circles; the load: wooden crates with planks, olive ammunition boxes with yellow
stencil bars, fuel drums with a yellow band; and the decals: a red star with a cream rim on the cab front and on both
doors; the white number "306" on the tailgate; bumper codes "2-14" front and rear; a red stripe with a white
pinstripe along the dropsides' foot; red-white stripes on the bumper ends and the rear under-run bar; hazard stripes on
the cab steps and the tow pintle.

Side text reads left to right seen from outside on both sides (u = -x on the left side (+y), +x on the right side);
front u = +y, rear u = -y.

Input: the baked maps and GEO from supplytruck.py. Output: HxWx3 float images, top row first.
    python supplytruck_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (supplytruck.py)
OBJ_CHASSIS, OBJ_WHEEL, OBJ_CARGO, OBJ_HC01, OBJ_HC02 = range(5)
SCHEME = "pla_ea"               # china_style (compose sets it)
NUMBER, CODE = "306", "2-14"
G_STEP_L, G_STEP_R, G_BUMPER, G_TANK, G_TOOLBOX = 14, 15, 16, 17, 18
G_STACK_L, G_STACK_R = 3, 4
G_WOOD, G_CRATE, G_TARPLOAD, G_DRUM, G_ONE = 50, 51, 52, 53, 54
WOOD = (0.55, 0.40, 0.22)


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    u_side = -x * sy                     # left to right seen from outside, both sides
    roof, cw, cab_r, cab_z0 = g["roof"], g["cw"], g["cab_r"], g["cab_z0"]
    front, rear, bed_f, floor, bw, drop_top = g["front"], g["rear"], g["bed_f"], g["floor"], g["bw"], g["drop_top"]
    red, white, cream = style.RED, style.WHITE, style.CREAM
    cab = ch & (x > cab_r - 0.02) & (z > cab_z0 - 0.01)

    # ---- cab roof: bolt rows along the edges, a seam across, the hatch rim
    top = cab & c.top(0.9) & (z > roof - 0.02)
    c.bolts(_periodic(x, 0.22, 0.0), ay - 1.02, top & (np.abs(ay - 1.02) < 0.035), r=0.02)
    c.seam(x - 2.95, top & (ay < 0.95), w=0.010)
    hx, hy = g["hatch"]
    r = np.hypot(x - hx, y - hy)
    c.seam(r - 0.355, cab & c.top(0.8) & (np.abs(r - 0.355) < 0.05), w=0.010)
    # cab sides: the tilt line low on the cab, door outlines, the red star on each door (below the window)
    side = cab & c.side(0.8) & (ay > cw - 0.01)
    c.seam(z - (cab_z0 + 0.08), side, w=0.010)
    dd = np.maximum(np.abs(x - 2.58) - 0.72, np.abs(z - 2.01) - 0.71)
    c.seam(dd, side & (np.abs(dd) < 0.03) & (ay < cw + 0.05), w=0.012)
    style.small_star(c, u_side - (-2.50 * sy), z - 1.66, 0.24, side & (ay > cw + 0.02) & (np.abs(x - 2.50) < 0.40)
                     & (z < 1.98), colour=red, ring=cream)
    # cab front: the star on the centre plate between the grilles, the tilt line, slats in the grilles
    fr = cab & c.front(0.8) & (x > 3.30)
    style.small_star(c, y, z - 1.60, 0.20, fr & (ay < 0.29) & (z > 1.32) & (z < 1.88), colour=red, ring=cream)
    c.seam(z - (cab_z0 + 0.08), fr, w=0.010)
    gr = c.cov & (c.paint == GRILLE)
    vg = gr & (c.nz <= 0.5)
    c.fill(vg & (np.abs(_periodic(z, 0.07)) < 0.018), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.07) - 0.030) < 0.007), "lite", 0.25)
    tg = gr & (c.nz > 0.5)
    c.fill(tg & (np.abs(_periodic(y, 0.08)) < 0.020), "dark", 0.9)
    # bumper: code in the middle, red-white stripes on the ends
    bump = c.cov & (c.group == G_BUMPER) & c.front(0.7)
    style.text(c, y, z, CODE, 0.0, 0.89, 0.12, bump & (ay < 0.55), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 1.12, z - 0.95, 0.11, 0.17, bump & (s * y > 1.0), width=0.09, colours=(red, white))
    # cab steps: hazard stripes on the treads
    steps = c.cov & np.isin(c.group, [G_STEP_L, G_STEP_R]) & c.top(0.7)
    style.hazard(c, x - 1.53, ay - 1.07, 0.14, 0.13, steps, width=0.07)

    # ---- exhaust heat shields: perforation slots
    stacks = body & np.isin(c.group, [G_STACK_L, G_STACK_R]) & (z > 2.17) & (z < 3.03)
    c.fill(stacks & (np.abs(_periodic(z, 0.09)) < 0.020), "dark", 0.85)

    # ---- bed: dropside panel lines and the red-white foot stripe, floor planks, tailgate number and code
    dside = ch & c.side(0.8) & (ay > bw - 0.01) & (x < bed_f) & (z > floor) & (z < drop_top + 0.01)
    c.seam(_nearest(x, [-0.60, -1.95]), dside & (z > floor + 0.11), w=0.010)
    style.stripe(c, dside & (ay > bw + 0.02) & (z > floor + 0.03) & (z < floor + 0.085), red)
    style.stripe(c, dside & (ay < bw + 0.005) & (z > floor + 0.115) & (z < floor + 0.14), white)
    flo = ch & c.top(0.9) & (np.abs(z - floor) < 0.02) & (x < bed_f - 0.05) & (x > rear + 0.05)
    c.seam(_periodic(y, 0.32, 0.0), flo & (ay < bw - 0.07), w=0.008, k=0.55)
    tg_ = ch & c.rear(0.8) & (x < rear + 0.01) & (z > floor) & (z < drop_top)
    style.text(c, -y, z, NUMBER, 0.0, floor + 0.12, 0.30, tg_ & (ay < 0.8), colour=white, align="center")
    style.text(c, -y, z, CODE, -0.95, floor + 0.32, 0.11, tg_ & (y > 0.6), colour=white, align="center")
    bar = ch & c.rear(0.7) & (x < rear + 0.05) & (z > 0.57) & (z < 0.75)
    style.hazard(c, -y, z - 0.66, 1.2, 0.09, bar & (ay > 0.20), width=0.12, colours=(red, white))
    pint = c.cov & (c.paint == METAL) & c.rear(0.6) & (x < rear + 0.0) & (z > 0.80) & (z < 0.96) & (ay < 0.12)
    style.hazard(c, -y, z - 0.88, 0.11, 0.07, pint, width=0.05)

    # ---- fuel tank straps, tool box lid seam
    tank = body & (c.group == G_TANK) & (c.obj == OBJ_CHASSIS)
    c.seam(_nearest(x, [-0.30, 0.70]), tank, w=0.025, k=0.9)
    tb = body & (c.group == G_TOOLBOX) & c.side(0.8)
    c.seam(z - 1.04, tb, w=0.010)

    # ---- wheels (the spare too): lugs on the tread, sidewall shoulder, rim lip and stud circle
    fa, wz, tr, ty = g["fa"], g["wz"], g["tr"], g["ty"]
    wo = c.cov & (c.obj == OBJ_WHEEL)
    r = np.hypot(x - fa, z - wz)
    phi = np.arctan2(z - wz, x - fa)
    t = y - ty
    rub = wo & (c.paint == RUBBER)
    tread = rub & (np.abs(c.ny) < 0.5) & (r > tr - 0.03)
    s_ = phi * tr + np.abs(t) * 0.9
    groove = (np.abs(_periodic(s_, 0.17)) < 0.036) & (np.abs(t) > 0.025)
    c.fill(tread & groove, "dark", 0.85)
    c.fill(tread & (np.abs(t) < 0.012), "dark", 0.5)
    wall = rub & (np.abs(c.ny) > 0.6) & (t > 0)
    c.seam(r - (tr - 0.09), wall, w=0.012, k=0.45)
    c.fill(wall & (np.abs(_periodic(phi * (tr - 0.04), 0.12)) < 0.018) & (r > tr - 0.07), "dark", 0.35)
    rim = wo & (c.paint == BODY) & c.side(0.8) & (t > 0)
    china_style.wheels(c, rim, r, g["rim_r"])
    c.seam(r - (g["rim_r"] - 0.02), rim, w=0.016, k=0.65)
    c.seam(r - 0.25, rim, w=0.012, k=0.55)
    a10 = ((phi / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * 0.20
    c.bolts(a10, r - 0.20, rim & (np.abs(r - 0.20) < 0.035), r=0.022)
    # rims: a red hub ring (comic)
    c.decal(rim & (r > 0.22) & (r < 0.25), red)

    # ---- the load
    cg = c.cov & (c.obj == OBJ_CARGO)
    wood = cg & np.isin(c.group, [G_WOOD, G_ONE]) & (c.paint == BODY)
    c.decal(wood, WOOD, 0.85)
    sidew = wood & (np.abs(c.nz) < 0.5)
    c.fill(sidew & (np.abs(_periodic(z - floor, 0.105)) < 0.010), "dark", 0.70)
    topw = wood & (c.nz > 0.5)
    c.fill(topw & (np.abs(_periodic(y, 0.13)) < 0.010), "dark", 0.65)
    # black stencil bars on the wooden crates' sides (not text: generic marks)
    for zc in (floor + 0.22, floor + 0.65):
        c.decal(sidew & (np.abs(z - zc) < 0.035) & (np.abs(_periodic(np.where(np.abs(c.nx) > 0.5, y, x), 1.0, 0.1))
                                                   < 0.20), style.BLACK_INK, 0.9)
    ammo = cg & (c.group == G_CRATE) & (c.paint == BODY)
    am_side = ammo & (np.abs(c.nz) < 0.5)
    c.decal(am_side & (np.abs(_periodic(z - floor, 0.30, 0.15)) < 0.025), style.YELLOW, 0.9)
    c.seam(_periodic(z - floor, 0.30), am_side, w=0.008, k=0.6)
    drum = cg & (c.group == G_DRUM) & (c.paint == BODY)
    c.decal(drum & (np.abs(c.nz) < 0.5) & (np.abs(z - (floor + 0.62)) < 0.05), style.YELLOW, 0.95)
    c.seam(_nearest(z, [floor + 0.29, floor + 0.57]), drum & (np.abs(c.nz) < 0.5), w=0.010, k=0.7)
    # tarp load: folds
    tarp = cg & (c.paint == TARP)
    c.fill(tarp & (np.abs(_periodic(x + 0.3 * y, 0.45)) < 0.02), "dark", 0.35)

    # ---- team-colour parts: lip lines
    hc = c.cov & np.isin(c.obj, [OBJ_HC01, OBJ_HC02])
    c.fill(hc & c.side(0.8) & (np.abs(_nearest(x, [0.02, -1.30, -2.62])) < 0.015), "dark", 0.35)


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
