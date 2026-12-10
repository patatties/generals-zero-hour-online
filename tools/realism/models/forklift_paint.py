"""Paints the rough-terrain forklift's atlas (forklift.py) in EA's China style (china_style.py, on style 2: the Zero
Hour originals' stylised, comic-like look; pure numpy, no Blender): EA's green olive, every panel shaded on its own,
dark green smudges, cream rim bands, plain red stars, like the other China Real-units vehicles.

What EA's China dozer (nvconstdoz.tga) does and this copies: a pale khaki-olive body with light tops and darker
sides, black panel lines and slots, yellow/black hazard stripes on the working parts and the rear, a big red star
on top where the RTS camera sees it, team colour in big solid strips along the sides (HOUSECOLOR meshes), dark
grime. This file draws the vehicle's own detail and decals:
    * a big plain red star (EA's China star, china_style.star) on the engine hood's top, a smaller one on the cab's
      left door;
    * the vehicle number "513" (white) on the counterweight's sides and rear, "PLA" on the rear;
    * yellow/black hazard stripes on the counterweight's rear and top edge, on the mast's top beam, on the carriage's
      lower fork bar and the last 0.30 m of each fork (the fork tips), at the tow pin;
    * the capacity stencil "7T" on the carriage, a warning chevron on the mast, an amber beacon;
    * panel seams and bolt rows on the hood, deck, counterweight and mast; grille slats; rim nut circles.

Side text reads left to right seen from outside on both sides (u = -x on the left side (+y), +x on the right side);
front u = +y, rear u = -y.

The look (colours, panel shading, grime, stars, rim bands) comes from china_style.py; the masks below are the
forklift's own. Hazard stripes, numbers and team colour stay as they were.

Input: the baked maps and GEO from forklift.py. Output: HxWx3 float images, top row first.
    python forklift_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import china_style
from style import Canvas, _nearest, _periodic
import leonidas_paint

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (forklift.py)
OBJ_CHASSIS, OBJ_WHEELS, OBJ_MAST, OBJ_CARRIAGE, OBJ_HC01, OBJ_HC02 = range(6)
NUMBER = "513"
AMBER = (0.95, 0.55, 0.08)


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    mst = body & (c.obj == OBJ_MAST)
    car = body & (c.obj == OBJ_CARRIAGE)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    deck = g["deck"]
    hx0, hx1, hy0, hy1, hz = g["hood"]
    cx0, cx1, cyr, cyl, cz1, croof = g["cab"]
    mx, my, mz0, mz1 = g["mast"]
    carx, cary = g["car"]
    fy, fx0, fx1, fz0 = g["fork"]
    cwy = g["cw_y"]
    red, white, cream = style.RED, style.WHITE, style.CREAM
    gr = g["groups"]

    # ---- engine hood: the big star on top, seams across, a bolt row along the outer edge; side grille slats
    htop = ch & c.top(0.9) & (np.abs(z - hz) < 0.03) & (y < hy0 - 0.02) & (x > hx0) & (x < hx1)
    china_style.star(c, -(x + 0.72), y + 0.66, 0.40, htop & (np.abs(x + 0.72) < 0.48))
    c.seam(_nearest(x, [-1.30, -0.10]), htop, w=0.012)
    c.bolts(_periodic(x, 0.25, 0.0), y - (hy1 + 0.20), htop & (np.abs(y - hy1 - 0.20) < 0.03), r=0.02)
    grl = c.cov & (c.paint == GRILLE)
    c.fill(grl & (np.abs(_periodic(x + z * 0.0, 0.09)) < 0.022), "dark", 0.92)
    c.fill(grl & (np.abs(_periodic(x, 0.09) - 0.04) < 0.008), "lite", 0.30)
    hside = ch & c.side(0.85) & (y < hy1 + 0.01) & (z > deck + 0.40) & (x > hx0) & (x < hx1)
    style.vent(c, x + 1.55, z - 1.63, 0.22, 0.08, hside & (np.abs(x + 1.55) < 0.25), n=5)

    # ---- deck plate: tread-plate dots where it shows (between the tanks and the hood), seams
    dtop = ch & c.top(0.9) & (np.abs(z - deck) < 0.03)
    c.bolts(_periodic(x, 0.12, 0.0), _periodic(y, 0.12, 0.06), dtop & (ay < 1.2), r=0.010, k=0.35, hi=0.25)

    # ---- cab: the door outline and a small star on the left door; seams on the roof edge
    door = np.maximum(np.abs(x + 0.13) - 0.53, np.abs(z - 1.83) - 0.76)
    lside = ch & (c.ny > 0.85) & (y > cyl - 0.03) & (y < cyl + 0.03)
    c.seam(door, lside & (np.abs(door) < 0.04), w=0.012)
    croof_m = ch & c.top(0.9) & (np.abs(z - croof) < 0.05) & (x < cx0 + 0.12) & (x > cx1 - 0.1)
    c.bolts(_periodic(x, 0.22, 0.0), y - (cyl + 0.02), croof_m & (np.abs(y - cyl - 0.02) < 0.03), r=0.018)
    c.bolts(_periodic(x, 0.22, 0.0), y - (cyr - 0.02), croof_m & (np.abs(y - cyr + 0.02) < 0.03), r=0.018)
    # the star on the door below the window (the HC band sits under it)
    dstar = lside & (z > 1.38) & (z < 1.62) & (np.abs(x + 0.13) < 0.20)
    china_style.star(c, -(x + 0.13), z - 1.50, 0.11, dstar)

    # ---- counterweight: number on the sides and the rear, PLA, hazard stripes on the rear and the top's rear edge
    cw = ch & (x < -1.93)
    for s in (1, -1):         # the number on the counterweight's sides behind the tyres (team colour above)
        cside = cw & (c.ny * s > 0.85) & (np.abs(ay - cwy) < 0.03) & (z < 1.45) & (x < -2.60)
        style.text(c, -x * s, z, NUMBER, 2.78 * s, 0.98, 0.16, cside, colour=white, align="center")
    crear = cw & c.rear(0.8) & (x < -2.95)
    style.hazard(c, y, z - 0.80, 1.20, 0.14, crear & (ay > 0.32), width=0.16)
    style.text(c, -y, z, NUMBER, 0.62, 1.12, 0.15, crear & (y > 0.25), colour=white, align="center")
    style.text(c, -y, z, "PLA", -0.62, 1.12, 0.15, crear & (y < -0.25), colour=white, align="center")
    ctop = cw & c.top(0.85) & (z > 1.75)
    style.hazard(c, y, x + 2.64, 1.20, 0.14, ctop, width=0.16)
    c.seam(_nearest(x, [-1.95]), ch & c.side(0.8) & (np.abs(x + 1.95) < 0.04) & (ay > 1.1) & (z > 0.5), w=0.012)
    c.bolts(_periodic(y, 0.30, 0.15), x + 2.05, ctop & (np.abs(x + 2.05) < 0.03), r=0.022)

    # ---- mast: hazard stripes on the top beam's front, a warning chevron on the outer rails, bolt rows
    mbeam = mst & c.front(0.8) & (z > mz1 - 0.16) & (x > mx + 0.06)
    style.hazard(c, y, z - (mz1 - 0.07), 0.66, 0.08, mbeam, width=0.12)
    rail = mst & c.front(0.8) & (np.abs(ay - my) < 0.075) & (z > 2.1) & (z < 2.85)
    for s in (1, -1):
        style.chevron(c, (y - s * my), z - 2.45, 0.06, rail & (y * s > 0), colour=style.YELLOW)
    rside = mst & c.side(0.8) & (np.abs(ay - my - 0.065) < 0.02)
    c.bolts(_periodic(z, 0.30, 0.0), x - mx, rside & (np.abs(x - mx) < 0.03), r=0.016)

    # ---- carriage: hazard on the lower fork bar, "7T" on the upper bar, fork tips yellow/black, backrest frame
    cfront = car & c.front(0.8)
    style.hazard(c, y, z - 0.30, 0.78, 0.07, cfront & (z < 0.39) & (x > carx + 0.02), width=0.10)
    style.text(c, y, z, "7T", 0.0, 0.665, 0.10, cfront & (np.abs(z - 0.72) < 0.08) & (ay < 0.30), colour=style.BLACK_INK,
               align="center")
    forks = car & np.isin(c.group, gr["forks"]) & (x > fx1 - 0.30)
    style.hazard(c, x - fx1, y, 0.30, 0.30, forks, width=0.08)

    # ---- the beacon: amber lens body
    c.decal(ch & (c.group == gr["beacon"]) & (z > croof + 0.05), AMBER)

    # ---- mudguards: a seam along the edge, bolts at the brackets
    fend = ch & np.isin(c.group, gr["fenders"]) & c.side(0.8)
    for xa in g["axles"]:
        d = np.hypot(x - xa, z - g["wz"])
        c.seam(d - (g["r_tyre"] + 0.095), fend & (np.abs(x - xa) < 0.8), w=0.010, k=0.5)

    # ---- rims: lip, nut circle
    ty0, ty1 = g["ty"]
    wo = c.cov & (c.obj == OBJ_WHEELS) & c.side(0.8) & (ay > ty1 - 0.10) & (c.paint == BODY)
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for xa in g["axles"]:
        dd = np.hypot(x - xa, z - g["wz"])
        sel = dd < best
        best = np.where(sel, dd, best)
        ux = np.where(sel, x - xa, ux)
        uz = np.where(sel, z - g["wz"], uz)
    china_style.wheels(c, wo, best, g["r_rim"])     # EA's China cream rim band, dark ring, cream hub
    c.seam(best - (g["r_rim"] - 0.04), wo, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rb = 0.23
    a10 = ((ang / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * rb
    c.bolts(a10, best - rb, wo & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team-colour parts: straps over the roof panel
    hc = c.cov & (c.obj >= OBJ_HC01)
    panel = hc & (c.paint == TARP) & c.top(0.8)
    c.fill(panel & (np.abs(_periodic(x + y, 0.40)) < 0.014), "dark", 0.30)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (light grey: the engine multiplies the team colour)."""
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant)


def tyre_texture(size=256, damaged=False):
    """The off-road tyres' tread (the Leonidas' chevron lug pattern; U around the tyre, V across)."""
    return leonidas_paint.tyre_texture(size, damaged)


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
