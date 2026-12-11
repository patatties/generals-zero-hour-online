"""Paints the 2S7 Pion atlas (nukecannon.py) in the realism mod's shared style 2 (style.py: the Zero Hour originals'
stylised, comic-like look; pure numpy, no Blender): PLA olive (pla_green) with soft sand and brown blotches
(pla_sand, pla_brown), the artillery's camouflage (as the Inferno's PLZ-05).

This file only draws the vehicle's own detail: deck and cab seams and bolt rows, grille slats, hatch rims, road wheel
rims and bolt circles, the gun mount's bolts, and the decals: a red star with a cream rim on the cab front and on
both hull sides; the white tactical number "731" on the crew compartment (left) and the upper hull side (right);
bumper codes "4-02" front and rear; red forward chevrons on the tube and a red muzzle with a white ring (EA's red
marks on the China guns); yellow-black hazard stripes on the breech; red-white hazard stripes along the spade's
edge and on the travel lock's saddle; the 203 mm rounds on the rear racks olive with a yellow band and a red tip.

Input: the baked maps and GEO from nukecannon.py. Output: HxWx3 float images, top row first.
    python nukecannon_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (nukecannon.py)
(OBJ_CHASSIS, OBJ_WHEELS_L, OBJ_WHEELS_R, OBJ_CARRIAGE, OBJ_CRADLE, OBJ_BARREL, OBJ_LOCK, OBJ_SPADE,
 OBJ_HC05, OBJ_HCLOCK, OBJ_HCSPADE, OBJ_HCGUN, OBJ_HCCRADLE) = range(13)
GROUND = 0.0
BLOTCH = 0.22                  # share of darker green blotches (china_style; EA's China units have no sand/brown)
NUMBER = "731"
CODE = "4-02"
G_SHELL_L, G_SHELL_R, G_CREWBOX = 2, 3, 1
G_BREECH, G_MUZZLE = 44, 45


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    deck, plat, hw, fw = g["deck"], g["plat"], g["hw"], g["fw"]
    cab_x, cab_z = g["cab"]
    xn, xr = g["x_nose"], g["x_rear"]
    red, white, cream, yellow, ink = style.RED, style.WHITE, style.CREAM, style.YELLOW, style.BLACK_INK

    # ---- hull deck: seams, bolt rows along the edges; cab roof
    top = hull & c.top(0.9)
    dk = top & (np.abs(z - deck) < 0.03)
    c.seam(_nearest(x, [-2.4, 0.95, cab_x - 0.05]), dk & (ay < hw - 0.12))
    c.bolts(_periodic(x, 0.25, 0.0), ay - (hw - 0.06), dk & (np.abs(ay - (hw - 0.06)) < 0.04), r=0.022)
    roof = top & (np.abs(z - cab_z) < 0.03)
    c.seam(_nearest(x, [3.20, 4.20]), roof)
    c.seam(_nearest(y, [0.0]), roof & (x < 3.20), w=0.012)
    c.bolts(_periodic(y, 0.22, 0.11), x - (cab_x + 0.08), roof & (np.abs(x - (cab_x + 0.08)) < 0.03), r=0.02)
    pl = top & (np.abs(z - plat) < 0.03)
    c.seam(_periodic(x, 0.40, 0.0), pl & (ay < 0.9), w=0.010)            # tread plate of the loading platform
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.5)
    c.fill(tg & (np.abs(_periodic(y, 0.08)) < 0.02), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(y, 0.08) - 0.035) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.5)
    c.fill(vg & (np.abs(_periodic(z, 0.06)) < 0.016), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.06) - 0.026) < 0.006), "lite", 0.25)

    # ---- cab front: the big red star, bumper codes, hazard stripes at the tow hooks
    fr = hull & c.front(0.7) & (x > xn - 0.05)
    style.small_star(c, y, z - 1.40, 0.24, fr & (ay < 0.45) & (z < 1.64), colour=red, ring=cream)
    style.text(c, y, z, CODE, 0.95, 1.25, 0.11, fr & (y > 0.6) & (y < 1.3) & (z < 1.40), colour=white,
               align="center")
    style.text(c, y, z, "PLA", -0.95, 1.25, 0.11, fr & (y < -0.6) & (y > -1.3) & (z < 1.40), colour=white,
               align="center")
    lo = hull & c.front(0.4) & (x > 4.2) & (z < 1.05)
    for s in (1, -1):
        style.hazard(c, y - s * 0.70, z - 0.86, 0.16, 0.12, lo, width=0.10, colours=(red, white))
    c.seam(_nearest(x, [3.45, 4.25]), hull & c.side(0.8) & (ay > 1.67) & (z > 1.50) & (z < 2.10), w=0.012)
    c.seam(_nearest(z, [1.51, 2.09]), hull & c.side(0.8) & (ay > 1.67) & (x > 3.45) & (x < 4.25), w=0.012)
    # rear plate: bumper code, hazard stripes at the tow points
    rr = hull & c.rear(0.7) & (x < xr + 0.05)
    style.text(c, -y, z, CODE, 0.0, 1.00, 0.11, rr & (ay < 0.5) & (z > 0.9), colour=white, align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.75, z - 0.62, 0.14, 0.10, body & c.rear(0.5) & (x < xr - 0.05), width=0.10,
                     colours=(red, white))

    # ---- hull sides: red star and the number (crew compartment left, upper hull side right); side vents
    crew = body & c.side(0.8) & (y > 1.6) & (x > g["x_crew"]) & (x < cab_x) & (z > deck)
    style.small_star(c, -(x - 2.42), z - 2.03, 0.19, crew, colour=red, ring=cream)
    style.text(c, -x, z, NUMBER, -1.55, 1.88, 0.30, crew & (x < 2.10), colour=white, align="center")
    side_r = hull & c.side(0.8) & (y < -(hw - 0.02)) & (y > -(hw + 0.05)) & (z > g["fender_z"] + 0.02) & (z < deck)
    style.small_star(c, x - 0.55, z - 1.48, 0.20, side_r & (np.abs(x - 0.55) < 0.3), colour=red, ring=cream)
    style.text(c, x, z, NUMBER, -0.60, 1.33, 0.30, side_r & (x < 0.15) & (x > -1.3), colour=white, align="center")
    side_l = hull & c.side(0.8) & (y > hw - 0.02) & (y < hw + 0.05) & (z > g["fender_z"] + 0.02) & (z < deck)
    style.small_star(c, -(x - 0.55), z - 1.48, 0.20, side_l & (np.abs(x - 0.55) < 0.3), colour=red, ring=cream)
    style.vent(c, x + 2.3, z - 1.48, 0.45, 0.14, side_l & (np.abs(x + 2.3) < 0.6))
    style.vent(c, x + 2.3, z - 1.48, 0.45, 0.14, side_r & (np.abs(x + 2.3) < 0.6))
    # fender lips: bolt rows
    lip = hull & c.side(0.8) & (ay > fw - 0.01) & (z < g["fender_z"] + 0.03)
    c.bolts(_periodic(x, 0.30, 0.0), z - 1.03, lip & (np.abs(z - 1.03) < 0.03), r=0.02)

    # ---- the rounds on the rear racks: olive, a yellow band, a red tip, a copper driving band
    sh = c.cov & np.isin(c.group, [G_SHELL_L, G_SHELL_R]) & (c.obj == OBJ_CHASSIS) & (z > plat + 0.14)
    c.decal(sh & (x > -4.30), red)
    c.decal(sh & (np.abs(x + 4.62) < 0.07), yellow)
    c.decal(sh & (np.abs(x + 5.30) < 0.04), (0.62, 0.36, 0.16))

    # ---- gun mount: bolts round the turntable, the frames' bolt rows, a red-white stripe on the frames' tops
    car = body & (c.obj == OBJ_CARRIAGE)
    tx, ty = g["turret"]
    ex, ey, ez = g["el"]
    rt = np.hypot(x - tx, y - ty)
    c.bolts(np.arctan2(y - ty, x - tx) * 1.15, rt - 1.10, car & c.top(0.8) & (np.abs(rt - 1.10) < 0.03), r=0.02)
    chk = car & c.side(0.8) & (ay > g["cheek_y"][1] - 0.01) & (ay < g["cheek_y"][1] + 0.02)
    c.bolts(_periodic(x, 0.22, 0.0), z - (g["base_z"] + 0.12), chk & (np.abs(z - g["base_z"] - 0.12) < 0.03),
            r=0.02)
    style.small_star(c, -(x - (ex + 1.10)) * sy, z - (g["base_z"] + 0.55), 0.16,
                     chk & (np.abs(x - (ex + 1.10)) < 0.25), colour=red, ring=cream)

    # ---- the gun (built at its bind pitch): coordinates along the bore
    p = g["pitch"]
    u = (x - ex) * math.cos(p) + (z - ez) * math.sin(p)
    w = -(x - ex) * math.sin(p) + (z - ez) * math.cos(p)
    gun = c.cov & (c.obj == OBJ_BARREL)
    mu = g["muzzle_u"]
    upf = c.nx * -math.sin(p) + c.nz * math.cos(p)
    muz = gun & (c.group == G_MUZZLE) & (c.paint == BODY)
    c.decal(muz, red)
    c.decal(muz & (np.abs(u - (mu - 0.22)) < 0.05), white)
    tube = gun & (c.paint == BODY) & (u > 3.0) & (u < mu - 1.4) & (upf > 0.3)
    for k in range(2):
        style.chevron(c, y, u - (4.4 + 0.40 * k), 0.22, tube & (np.abs(u - 4.6) < 0.5), colour=red)
    br = gun & (c.group == G_BREECH) & (c.paint == BODY) & (u < -1.10)
    style.hazard(c, y, w, 0.30, 0.30, br, width=0.12)
    crd = body & (c.obj == OBJ_CRADLE)
    c.seam(_nearest(u, [0.9, 1.9]), crd & (np.abs(c.ny) > 0.8), w=0.010)

    # ---- the spade (baked stowed): back to its working pose for the stripes along the blade's top edge
    hx, hz = g["spade_h"]
    a = g["spade_a"]
    sx_, sz_ = x - hx, z - hz
    wx = sx_ * math.cos(a) - sz_ * math.sin(a)
    wz = sx_ * math.sin(a) + sz_ * math.cos(a)
    spd = body & (c.obj == OBJ_SPADE)
    bw = 0.34 * wx * -1 + 0.94 * wz           # along the blade, bottom -> top (working pose)
    blade = spd & (wx < -0.70)
    style.hazard(c, y, bw - 0.16, 1.6, 0.07, blade & (bw > 0.07), width=0.16, colours=(red, white))
    c.seam(_nearest(y, [0.0]), spd, w=0.012)
    lk = body & (c.obj == OBJ_LOCK)
    style.hazard(c, y, z - (g["el"][2] - 0.29), 0.50, 0.07, lk & (z > g["el"][2] - 0.40), width=0.10,
                 colours=(red, white))

    # ---- road wheels and idler: rim lip, bolt circle
    wheels = [(wx_, g["wheel_z"], g["wheel_r"]) for wx_ in g["road_x"]] + [tuple(g["idler"])]
    wo = c.cov & c.side(0.8) & (ay > 1.62) & np.isin(c.obj, [OBJ_WHEELS_L, OBJ_WHEELS_R])
    best = np.full(x.shape, 9.0, np.float32)
    rad = np.full(x.shape, 1.0, np.float32)
    ux = np.zeros_like(x); uz = np.zeros_like(x)
    for wx_, wz_, wr in wheels:
        d = np.hypot(x - wx_, z - wz_)
        sel = d < best
        best = np.where(sel, d, best); rad = np.where(sel, wr, rad)
        ux = np.where(sel, x - wx_, ux); uz = np.where(sel, z - wz_, uz)
    disc = wo & (best < rad - 0.04) & (c.paint == BODY)
    china_style.wheels(c, disc, best, rad)
    c.seam(best - (rad - 0.075), disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = rad * 0.42
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team-colour parts: a lip line on the boards
    hc = c.cov & (c.obj >= OBJ_HC05)
    c.fill(hc & c.side(0.8) & (np.abs(_periodic(x, 0.60)) < 0.010), "dark", 0.30)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, blotch=BLOTCH, weather=WEATHER, grey=(c.obj == OBJ_BARREL))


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
