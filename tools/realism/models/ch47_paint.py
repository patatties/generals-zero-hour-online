"""Paints the CH-47F atlas (ch47.py) in the shared style (style.py, "style 2": the originals' comic-like value blocking)
with an olive drab scheme kept in the style's brightness range (the original Chinook is a mid green), its decals and
damage. The Combat Chinook's armour compartment (BUNKER01) is desert tan, as EA's bunker on it.

Painted detail: frame seams and rivet rows on the cabin, the sponsons' panels and fuel caps, the ramp outline and
hinge, the crew door, an anti-slip walkway on the roof, engine panels with soot behind the exhausts; decals: the USA
shield emblem on the cabin sides, side numbers on the forward pylon, ARMY on the aft pylon's rear, NO STEP and arrows
on the sponsons, hazard stripes on the ramp lip, a chevron on the roof, a small star on the sponsons, yellow/white
blade tips (seen spinning) and dark blades.
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_CH, OBJ_HUB1, OBJ_HUB2, OBJ_P1, OBJ_P2, OBJ_HC, OBJ_BUNKER, OBJ_P1H, OBJ_P2H = range(9)

# olive drab, light enough for the RTS camera (the style's green targets, a touch more top/side split than air_grey)
style.scheme("olive_drab", [(0.085, 0.085, 0.05), (0.18, 0.185, 0.10), (0.29, 0.30, 0.17), (0.41, 0.42, 0.25),
                            (0.55, 0.56, 0.37), (0.73, 0.74, 0.57), (0.86, 0.86, 0.74)],
             [0.30, 0.47, 0.60, 0.69, 0.76], [0.11, 0.19, 0.29, 0.41, 0.53])
GLASS_RGB = (0.10, 0.16, 0.20)


def detail(c: Canvas):
    g = c.geo
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    XA, XB, DX = g.get("stretch", (0.0, 0.0, 0.0))
    F = (XA - XB - DX) / (XA - XB) if XA > XB else 1.0

    def X(v):
        """Design x (the real hub spacing, as ch47.py draws it) -> built x (cabin stretched to the hub bones)."""
        return v if v >= XA else (XA + (v - XA) * F if v >= XB else v + DX)
    W, zb, zt = g["cab"]
    yc, hw, sb, st = g["spon"]
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CH)
    cab_side = ch & c.side(0.85) & (ay > W - 0.03) & (ay < W + 0.05) & (x < 0.9) & (x > X(-10.3))
    roof = ch & c.top(0.85) & (z > zt - 0.05) & (z < zt + 0.05)

    # ---- cabin: frame seams every metre, stringer seams, rivet rows, the window frames
    frames = [0.55 - 1.0 * i for i in range(int(0.55 - X(-9.45)) + 1)]
    c.seam(_nearest(x, frames), cab_side & (z > 1.0) & (z < 3.25), w=0.010)
    c.seam(_nearest(z, [1.88, 3.05]), cab_side, w=0.010)
    c.bolts(_periodic(x, 0.16), z - 1.80, cab_side & (np.abs(z - 1.80) < 0.03), r=0.014)
    c.bolts(_periodic(x, 0.16), z - 3.12, cab_side & (np.abs(z - 3.12) < 0.03), r=0.014)
    c.seam(_nearest(x, frames), roof, w=0.010)
    c.seam(_nearest(y, [-0.75, 0.75]), roof & (x < 0.9) & (x > X(-10.3)), w=0.010)
    # anti-slip walkway on the roof (dark strip) with a light edge
    walk = roof & (ay < 0.32) & (x < X(-1.9)) & (x > X(-7.6))
    c.fill(walk, "dark", 0.55)
    c.fill(walk & (np.abs(_periodic(x + y, 0.09)) < 0.012), "lite", 0.12)
    wins = [X(v) for v in (-1.6, -3.4, -5.2, -7.0, -8.6)]
    for xc in wins:
        c.rect(x, z, xc, 2.21, 0.30, 0.29, cab_side & (np.abs(x - xc) < 0.36) & (np.abs(z - 2.21) < 0.35),
               w=0.012, k=0.7)
    # glazing (painted, as the originals do): windscreen, cockpit side and door windows, chin windows, cabin windows
    glass = ch & (x > 1.72) & (c.nx > 0.30) & (z > 1.98) & (z < 2.86) & (ay > 0.06) & (ay < 0.98)
    glass |= ch & c.side(0.55) & (x > 0.62) & (x < 2.05) & (z > 1.98) & (z < 2.82) & (np.abs(x - 1.30) > 0.05)
    glass |= ch & (x > 2.0) & (c.nx > 0.2) & (z > 1.00) & (z < 1.62) & (ay > 0.16) & (ay < 0.72)
    for xc in wins:
        glass |= cab_side & (np.abs(x - xc) < 0.22) & (z > 2.0) & (z < 2.42)
    c.decal(glass, GLASS_RGB)
    c.decal(glass & (np.abs(_periodic(x * 0.8 + z, 0.9)) < 0.06), (0.45, 0.55, 0.60))
    # crew door (front right) and the escape hatch outline on the left
    door = cab_side & (y < 0)
    c.rect(x, z, 0.12, 1.75, 0.42, 0.98, door & (np.abs(x - 0.12) < 0.5), w=0.014, k=0.8)
    c.rect(x, z, X(-6.1), 2.3, 0.45, 0.55, cab_side & (y > 0) & (np.abs(x - X(-6.1)) < 0.52) & (np.abs(z - 2.3) < 0.62),
           w=0.012, k=0.6)
    # ---- nose: panel lines around the cockpit, the radome seam
    nose = ch & (x > 0.9)
    c.seam(x - 2.32, nose & (z < 2.0), w=0.012)
    c.seam(z - 1.85, nose & c.side(0.6), w=0.010)
    # ---- ramp: hinge line, the outline of the ramp door on the sloped belly, hazard stripes on its lip
    ramp = ch & (x < X(-10.2)) & (c.nz < -0.2)
    c.seam(x - X(-10.35), ch & (np.abs(x - X(-10.35)) < 0.05) & (z < 1.0), w=0.014)
    c.seam(ay - 1.18, ramp, w=0.014)
    lip = ch & (x < X(-12.75)) & (x > X(-13.25)) & (z < 2.75) & (c.nx < -0.2)
    style.hazard(c, y, z - 2.55, 1.10, 0.13, lip)
    # ---- pylons: access panel outlines and fastener rows
    pyl = ch & (z > 3.45)
    c.seam(_nearest(x, [X(v) for v in (-1.0, 0.25, -8.9, -10.0, -11.2, -12.5)]), pyl & c.side(0.7), w=0.010)
    c.bolts(_periodic(x, 0.18), z - 3.62, pyl & c.side(0.7) & (np.abs(z - 3.62) < 0.03), r=0.014)
    # engines: panel lines, a light intake lip, soot behind the exhausts
    eng = ch & (ay > 0.86) & (z > 3.5) & (x < X(-9.4)) & (x > X(-13.05))
    c.seam(_nearest(x, [X(v) for v in (-10.15, -11.15, -12.25)]), eng, w=0.010)
    c.fill(eng & (x < X(-12.45)), "dark", 0.45)
    c.fill(ch & (x < X(-12.95)) & (x > X(-13.75)) & (z > 4.80) & (z < 5.80) & (ay < 0.9), "dark", 0.30)   # exhaust staining
    # ---- sponsons: panels, fuel caps, walkway and markings
    sp = ch & (ay > W + 0.02) & (z > sb - 0.05) & (z < st + 0.05) & (x < 0.4) & (x > X(-9.9))
    c.seam(_nearest(x, [X(v) for v in (-1.4, -3.3, -5.2, -7.1, -8.6)]), sp, w=0.012)
    c.seam(z - 1.30, sp & c.side(0.8), w=0.010)
    caps = sp & c.top(0.7) & (np.hypot(x - X(-2.4), ay - yc) < 0.11)
    c.fill(caps, "dark", 0.65)
    sp_top = sp & c.top(0.8)
    for sgn in (1, -1):
        e = sp_top & (sgn * y > 0)
        style.no_step(c, -x if sgn > 0 else x, sgn * y - yc, -X(-3.75) if sgn > 0 else X(-4.85), -0.05, 0.08, e)
        style.arrow(c, sgn * (y - sgn * yc), x - X(-6.5), 0.30, e)
    sp_side = sp & c.side(0.8) & (ay > yc + 0.2)
    u_side = np.where(y > 0, -x, x)
    style.small_star(c, u_side - np.where(y > 0, -X(-5.9), X(-5.9)), z - 1.30, 0.20, sp_side, colour=style.WHITE,
                     ring=style.WHITE)
    style.text(c, u_side, z, "FUEL", np.where(y > 0, -X(-1.95), X(-2.85)), 0.92, 0.09, sp_side, colour=style.BLACK_INK)

    # ---- decals: emblem on the cabin, numbers on the forward pylon, ARMY on the aft pylon, chevron on the roof
    style.emblem(c, u_side - np.where(y > 0, -X(-4.3), X(-4.3)), z - 2.08, 0.42, cab_side)
    fp_side = ch & c.side(0.6) & (x > -1.3) & (x < 1.2) & (z > 3.45) & (z < 4.75)
    style.text(c, u_side, z, "06", np.where(y > 0, 0.25, -0.25), 3.85, 0.50, fp_side, colour=style.WHITE,
               align="center")
    rear = ch & c.rear(0.6) & (x < X(-13.3)) & (z > 3.3)
    style.text(c, -y, z, "ARMY", 0.0, 3.62, 0.22, rear, colour=style.WHITE, align="center")
    style.chevron(c, y, x - X(-8.5), 0.55, roof & (np.abs(x - X(-8.5)) < 0.7))
    style.text(c, u_side, z, "B-17", np.where(y > 0, -X(-9.3), X(-10.2)), 1.20, 0.10, cab_side & (x < X(-9.0)) & (z < 1.6))

    # ---- rotor blades: yellow / white tip stripes, a dark root cuff
    for o, hubc in ((OBJ_P1, g["hub_f"]), (OBJ_P2, g["hub_a"]), (OBJ_P1H, g["hub_f"]), (OBJ_P2H, g["hub_a"])):
        bl = c.cov & (c.obj == o)
        r = np.hypot(x - hubc[0], y - hubc[1])
        L = g["r_blade"]
        if o in (OBJ_P1, OBJ_P2):
            style.stripe(c, bl & (r > L - 0.60) & (r < L - 0.32), style.YELLOW)
            style.stripe(c, bl & (r > L - 0.32) & (r < L - 0.18), style.WHITE)
        c.fill(bl & (r < 1.25), "dark", 0.4)
        c.seam(r - 1.25, bl, w=0.012)

    # ---- bunker (Combat Chinook): plate seams, bolt rows, slit frames, a star
    bk = body & (c.obj == OBJ_BUNKER)
    c.seam(_nearest(x, [X(-4.55), X(-6.25)]), bk & c.side(0.7), w=0.012)
    c.bolts(_periodic(x, 0.22), z - 2.85, bk & c.side(0.7) & (np.abs(z - 2.85) < 0.03), r=0.018)
    c.bolts(_periodic(x, 0.22), z - 1.98, bk & c.side(0.7) & (np.abs(z - 1.98) < 0.03), r=0.018)
    style.text(c, u_side, z, "C-47", np.where(y > 0, -X(-3.0), X(-4.15)), 2.05, 0.12, bk & c.side(0.7))
    xr = X(-5.4)
    style.hazard(c, x - xr, y, 0.62, 0.62, bk & c.top(0.8) & (np.hypot(x - xr, y) > 0.48)
                 & (np.hypot(x - xr, y) < 0.56))

    # ---- team colour: thin dark lines framing the stripe (kept by the hc texture)
    hc = c.cov & (c.obj == OBJ_HC)
    c.fill(hc & c.side(0.8) & (np.minimum(np.abs(z - 2.56), np.abs(z - 2.94)) < 0.014), "dark", 0.5)


def extra(c, col, s):
    """Blades dark grey, hubs and the armour compartment in their own colours."""
    sh = np.clip(s, 0, 1.6)[..., None]
    blades = c.cov & np.isin(c.obj, [OBJ_P1, OBJ_P2, OBJ_P1H, OBJ_P2H]) & (c.paint == BODY)
    col = np.where(blades[..., None], np.array((0.11, 0.115, 0.11), np.float32) * (0.40 + 0.60 * sh), col)
    hubs = c.cov & np.isin(c.obj, [OBJ_HUB1, OBJ_HUB2]) & (c.paint == BODY)
    col = np.where(hubs[..., None], col * 0.85, col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    wb = (c.obj == OBJ_BUNKER).astype(np.float32)
    return style.compose(c, variant, layers=[("olive_drab", 1.0 - wb), ("us_tan", wb)], extra=extra, weather=WEATHER)


if __name__ == "__main__":
    # python ch47_paint.py <bake.npz> <outdir> [variants]: paints from saved bakes (for tuning, needs Pillow)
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
