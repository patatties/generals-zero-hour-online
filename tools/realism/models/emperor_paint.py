"""Paints the Type 99A Command (emperor.py) in the shared style (style.py), plain PLA olive (pla_green) as the
Overlord's Type 99A: the hull is painted exactly like overlord_paint's (same tank), with the command tank's own number
"100"; the turret, gun pods and the command module carry the command marks: red stars with a cream ring, a red band
with white "<" chevrons round the module, red/white bands up the mast, "HQ" stencils, hazard stripes round the
weapon-station plinth, red "<" chevrons and a red band on the barrels like EA's Overlord. Team colour is geometry.

    python emperor_paint.py <bake.npz> <outdir> [variants]   (tuning; needs Pillow)
"""
import numpy as np

import china_style
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# bake object order (emperor.py)
O_CHASSIS, O_TURRET, O_GUN, O_MODULE, O_HC02, O_HC03, O_HCGUN, O_HC01 = range(8)
SCHEME = "pla_ea"               # china_style (compose sets it)
UNIT_NO = "100"


def star(c, u, v, R, where):
    style.small_star(c, u, v, R, where, colour=style.RED, ring=style.CREAM)


def detail_hull(c):
    """As overlord_paint's hull (same tank)."""
    g = c.geo
    body = c.cov & (c.paint == BODY)
    x, y, z = c.x, c.y, c.z
    ay, sy = np.abs(y), np.sign(y)
    hull = body & (c.obj == O_CHASSIS)
    roof = g["roof"]
    deck = hull & c.top(0.9) & (np.abs(z - roof) < 0.03)
    c.seam(_nearest(x, [1.45, -1.40, -3.05]), deck & (ay < 1.65))
    c.seam(_nearest(ay, [1.05]) * sy, deck & (x < 2.1))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.60, deck & (np.abs(ay - 1.60) < 0.03), r=0.022)
    gla = hull & (c.nz > 0.2) & (c.nz < 0.9) & (x > 2.2)
    c.seam(_periodic(y, 0.68, -1.36 + 0.34), gla, w=0.016)
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    c.fill(tg & (np.abs(_periodic(x, 0.09)) < 0.022), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(x, 0.09) - 0.035) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.8)
    c.fill(vg & (np.abs(_periodic(z, 0.07)) < 0.018), "dark", 0.95)
    fr = hull & c.front(0.6) & (x > g["hull_f"] - 0.50) & (z < 1.12)
    star(c, y, z - 0.80, 0.20, fr & (ay < 0.34))
    style.text(c, y, z, "1-01", 0.78, 0.86, 0.11, fr & (y > 0.4), align="center")
    style.text(c, y, z, "1-01", -0.78, 0.86, 0.11, fr & (y < -0.4), align="center")
    for s in (1, -1):
        style.hazard(c, y - s * 0.62, z - 0.78, 0.12, 0.10, hull & c.front(0.5) & (x > g["hull_f"] - 0.45))
        style.hazard(c, -y + s * 0.62, z - 0.86, 0.10, 0.10, hull & c.rear(0.6) & (x < g["hull_r"] - 0.12))
    rr = hull & c.rear(0.6) & (x < g["hull_r"] + 0.02) & (z > 1.45)
    style.text(c, -y, z, "1-01", 0.0, 1.50, 0.11, rr & (ay < 0.6), align="center")
    drum = hull & (x < g["hull_r"] - 0.05) & (z > 1.0) & (z < 1.64) & (ay > 0.10)
    style.stripe(c, drum & (np.abs(_nearest(ay, [0.45, 1.20])) < 0.035), style.RED)
    s0, z0, z1 = g["skirt"]
    sk = hull & c.side(0.8) & (ay > s0 - 0.01) & (z > z0) & (z < z1)
    c.seam(_periodic(x, 1.0, 3.45 - 0.985), sk, w=0.012)
    c.bolts(_periodic(x, 0.24, 0.0), z - (z0 + 0.06), sk & (np.abs(z - (z0 + 0.06)) < 0.03), r=0.02)
    num = sk & (x < 0.45) & (x > -2.6)
    style.text(c, -x, z, UNIT_NO, 1.15, 0.78, 0.30, num & (y > 0), colour=style.WHITE, align="center")
    style.text(c, x, z, UNIT_NO, -1.15, 0.78, 0.30, num & (y < 0), colour=style.WHITE, align="center")
    # command tank: a red / white diagonal band on the front skirt panels
    fsk = sk & (x > 2.30) & (x < 3.30) & (z > z0 + 0.05)
    band = ((x + (z - z0)) / 0.16) % 3.0
    c.decal(fsk & (band < 1.0), style.RED)
    c.decal(fsk & (band >= 1.0) & (band < 1.6), style.WHITE)


def detail_turret(c):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    x, y, z = c.x - g["tx"], c.y, c.z           # turret frame
    ay, sy = np.abs(y), np.sign(y)
    tur = body & (c.obj == O_TURRET)
    gun = c.cov & (c.obj == O_GUN)
    gz = g["gz"]
    troof = tur & c.top(0.9) & (np.abs(z - g["t_z1"]) < 0.02)
    c.seam(_nearest(x, [0.35, -1.10]), troof)
    c.bolts(_periodic(y, 0.22, 0.11), x - 1.05, troof & (np.abs(x - 1.05) < 0.03), r=0.02)
    # gun pods: star at the front of the outer face, the number behind it; seams round the pod
    pod_y = np.where(y > 0, g["gl_y"], g["gr_y"])
    pod = tur & c.side(0.8) & (np.abs(ay - (np.abs(pod_y) + 0.40)) < 0.03) & (np.abs(z - gz) < 0.42)
    star(c, -(x - 0.50) * sy, z - gz + 0.09, 0.21, pod & (np.abs(x - 0.50) < 0.28))
    style.text(c, -x, z, UNIT_NO, 0.62, gz - 0.24, 0.24, pod & (y > 0) & (x < 0.15), colour=style.WHITE,
               align="center")
    style.text(c, x, z, UNIT_NO, -0.62, gz - 0.24, 0.24, pod & (y < 0) & (x < 0.15), colour=style.WHITE,
               align="center")
    ptop = tur & c.top(0.8) & (np.abs(y - pod_y) < 0.40) & (z > gz + 0.35)
    c.seam(_periodic(x, 0.52, 0.65 - 0.26), ptop, w=0.012)
    # pod fronts: red "<" chevron
    pfr = tur & c.front(0.6) & (np.abs(y - pod_y) < 0.35) & (x > 0.9) & (x < 1.7)
    style.chevron(c, y - pod_y, z - gz - 0.18, 0.14, pfr & (z > gz + 0.08), colour=style.RED, up=False, lw=0.04)
    # bustle sides: vents and "HQ"
    bus = tur & c.side(0.8) & (ay > 1.30) & (x < -1.55) & (z < 2.30)
    style.vent(c, x + 2.3, z - 2.18, 0.45, 0.06, bus, n=7)
    # plinth: hazard stripes round its side, bolts on the flange
    px, pr = g["plinth"]
    pl = tur & ~c.top(0.85) & (np.hypot(x - px, y) < pr + 0.02) & (z > g["t_z1"] - 0.02)
    hz = ((np.arctan2(y, x - px) * pr + z) / 0.12) % 2.0 < 1.0
    c.decal(pl & hz, style.YELLOW)
    c.decal(pl & ~hz, style.BLACK_INK)
    # arrowhead bolts
    arr = tur & (x > 1.15) & (c.nx > 0.3) & ~c.top(0.85)
    c.bolts(_periodic(z, 0.20, 0.0), _nearest(ay, [0.0]), arr & (ay < 0.03), r=0.018)
    # guns: red band behind the fume extractor, red "<" chevrons on top ahead of it
    style.stripe(c, gun & (c.paint == BODY) & (np.abs(x - 2.75) < 0.05), style.RED)
    gtop = gun & (c.nz > 0.25) & (c.paint == BODY)
    gy = y - g["gr_y"]
    style.chevron(c, gy, x - 5.25, 0.20, gtop & (np.abs(x - 5.25) < 0.25), colour=style.RED, up=False, lw=0.05)
    style.chevron(c, gy, x - 5.00, 0.20, gtop & (np.abs(x - 5.00) < 0.25), colour=style.RED, up=False, lw=0.05)


def detail_module(c):
    g = c.geo
    sx, sy0, sz = g["spk"]
    body = c.cov & (c.paint == BODY)
    x, y, z = c.x - sx, c.y - sy0, c.z - sz      # SPEAKER01 local
    ay, sy = np.abs(y), np.sign(y)
    mod = body & (c.obj == O_MODULE)
    mx = g["mast_x"]
    mast = mod & (np.hypot(x - mx, y) < 0.16) & (z > 0.78) & (z < 3.40)
    band = ((z - 0.78) / 0.28) % 2.0 < 1.0
    c.decal(mast & band, style.RED)
    c.decal(mast & ~band, style.WHITE)
    box = mod & (z < 0.66)
    fr = box & c.front(0.5) & (x > 0.55)
    star(c, y, z - 0.33, 0.20, fr & (ay < 0.30))
    style.text(c, y, z, "HQ", 0.62, 0.24, 0.14, fr & (y > 0.40), colour=style.WHITE, align="center")
    style.text(c, y, z, "HQ", -0.62, 0.24, 0.14, fr & (y < -0.40), colour=style.WHITE, align="center")
    sd = box & c.side(0.7) & (ay > 0.95)
    # red band with white chevrons along the top of the module sides (above the team-colour band)
    rb = sd & (z > 0.40) & (z < 0.47)
    c.decal(rb, style.RED)
    style.text(c, -x, z, "HQ", -0.20, 0.12, 0.15, sd & (y > 0) & (z < 0.30) & (x < 0.2), colour=style.WHITE,
               align="center")
    style.text(c, x, z, "HQ", 0.20, 0.12, 0.15, sd & (y < 0) & (z < 0.30) & (x < 0.2), colour=style.WHITE,
               align="center")
    mroof = mod & c.top(0.9) & (np.abs(z - 0.66) < 0.02)
    c.seam(_nearest(x, [-0.40, 0.25]), mroof & (np.hypot(x - mx, y) > 0.40))
    c.bolts(_periodic(x, 0.22, 0.0), ay - 0.95, mroof & (np.abs(ay - 0.95) < 0.03), r=0.02)
    horn = mod & (z > 2.4) & (np.hypot(x - mx, y) > 0.3)
    c.fill(horn & (np.abs(_periodic(np.hypot(x - mx, y), 0.12)) < 0.012), "dark", 0.5)
    dish = mod & (x > 0.0) & (y < -0.1) & (z > 0.86) & (z < 1.4) & (np.abs(x - mx) > 0.4)
    style.stripe(c, dish & (np.abs(_periodic(np.hypot(x - 0.30, y + 0.45), 0.5)) < 0.02), style.RED)


def detail(c: Canvas):
    detail_hull(c)
    detail_turret(c)
    detail_module(c)


def paint(maps, geo, variant="new"):
    c = Canvas(maps, geo)
    detail(c)
    return china_style.compose(c, variant, weather=WEATHER, grey=(c.obj == O_GUN))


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
