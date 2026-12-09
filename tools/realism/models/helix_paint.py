"""Paints the Z-8 atlas (helix.py) in the shared style (style.py, "style 2", pure numpy): PLA Army Aviation olive
(EA's Helix is olive too) with the aircraft brightness targets, the sides a little darker.

Painted detail: frame seams and rivet rows on the cabin, cockpit glazing with dark frames, cabin windows, the sliding
door and the emergency exit, the fairing's panels, vents and the exhaust soot, the sponsons' panels and fuel caps, the
boom's seams. Decals (generic, our own): a red star with a yellow ring and red bars with yellow edges on the rear
cabin sides and on the bomb wings, a white nose number "07", a white fictional serial "G-2180" (letter prefix: cannot be a real one) on the tail section, a yellow
band round the boom, a yellow rescue arrow, hazard stripes on the fairing's intake front and the tail bumper, NO STEP
on the cockpit roof and the stabiliser, FUEL on the sponsons; rotor blades dark grey with yellow / white tips, the tail
rotor's blades red / white; the napalm canisters with a red band; the speaker horns' mouths black.
"""
import math
import numpy as np

import style
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
(OBJ_CH, OBJ_HUB, OBJ_BLADES, OBJ_TAIL, OBJ_HC, OBJ_WING, OBJ_MG, OBJ_T01, OBJ_TEL, OBJ_BARREL, OBJ_HCUP, OBJ_SPK,
 OBJ_BK, OBJ_BROKEN, OBJ_HC2) = range(15)

# PLA olive (style's pla_green colours) with the aircraft targets; the sides a little darker than air_grey's
_air_top = np.array([0.36, 0.58, 0.76, 0.85, 0.90])
_air_side = np.array([0.22, 0.38, 0.56, 0.70, 0.80])
style.scheme("z8_olive", [(0.085, 0.09, 0.05), (0.18, 0.195, 0.10), (0.29, 0.31, 0.17), (0.41, 0.44, 0.25),
                          (0.55, 0.59, 0.37), (0.73, 0.77, 0.57), (0.86, 0.88, 0.74)], _air_top * 0.85, _air_side * 0.72)
GLASS_RGB = (0.10, 0.15, 0.18)


def star_bars(c, u, v, R, where):
    """Our generic "star and bars": a red star in a yellow ring, red bars with yellow edges either side."""
    edge = (np.abs(v) < 0.44 * R) & (np.abs(u) > R * 1.22) & (np.abs(u) < R * 2.66)
    bar = (np.abs(v) < 0.29 * R) & (np.abs(u) > R * 1.36) & (np.abs(u) < R * 2.52)
    c.decal(where & edge, style.YELLOW)
    c.decal(where & bar, style.RED)
    style.small_star(c, u, v, R, where, colour=style.RED, ring=style.YELLOW)


def detail(c: Canvas):
    g = c.geo
    xr, y, z = c.x, c.y, c.z
    nx0, nk = g["nose"]
    x = np.where(xr > nx0, nx0 + (xr - nx0) / nk, xr)          # design x (the nose stretch undone)
    ay = np.abs(y)
    W, zb, zt = g["cab"]
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CH)
    u_side = np.where(y > 0, -xr, xr)                         # reads left to right on both sides
    side = ch & c.side(0.80) & (ay > W - 0.05) & (ay < W + 0.05)
    cab_side = side & (x < 4.3) & (x > -4.4)

    # ---- cabin: frame seams, stringers, rivet rows
    frames = [4.0 - 0.95 * i for i in range(9)]
    c.seam(_nearest(x, frames), cab_side & (z > 0.75) & (z < 2.95), w=0.010)
    c.seam(_nearest(z, [1.05, 2.60]), cab_side, w=0.010)
    for zz in (1.12, 2.53):
        c.bolts(_periodic(x, 0.17), z - zz, cab_side & (np.abs(z - zz) < 0.03), r=0.014)
    roof = ch & c.top(0.85) & (z > zt - 0.06) & (ay < W)
    c.seam(_nearest(x, frames), roof & (ay > 0.92), w=0.010)
    # windows (painted, as the originals do): four square ones a side, the door window on the right
    wins = [1.25, 0.05, -1.15, -2.35]
    glass = np.zeros(c.cov.shape, bool)
    for xc in wins:
        m = cab_side & (np.abs(x - xc) < 0.26) & (np.abs(z - 2.05) < 0.24)
        if xc == 1.25:
            m &= y > 0
        glass |= m
        c.rect(x, z, xc, 2.05, 0.30, 0.28, cab_side & (np.abs(x - xc) < 0.40) & (np.abs(z - 2.05) < 0.40)
               & ((y > 0) | (xc != 1.25)), w=0.012, k=0.7)
    # sliding door (right front) with its window, emergency exit on the left
    door = cab_side & (y < 0)
    c.rect(x, z, 2.45, 1.62, 0.78, 1.00, door & (np.abs(x - 2.45) < 0.9) & (z < 2.75), w=0.016, k=0.85)
    glass |= door & (np.abs(x - 2.45) < 0.26) & (np.abs(z - 2.10) < 0.24)
    c.rect(x, z, 2.20, 1.95, 0.42, 0.55, cab_side & (y > 0) & (np.abs(x - 2.2) < 0.5) & (np.abs(z - 1.95) < 0.62),
           w=0.012, k=0.6)
    # ---- cockpit: windscreen, side windows, chin windows
    nose = ch & (x > 4.3)
    glass |= nose & (x > 5.95) & (c.nx > 0.25) & (z > 2.18) & (z < 2.98) & (ay > 0.05) & (ay < 1.02)
    glass |= nose & c.side(0.55) & (x > 5.05) & (x < 6.35) & (z > 2.05) & (z < 2.80)
    glass |= nose & (x > 6.75) & (c.nx > 0.2) & (z > 1.25) & (z < 1.70) & (ay > 0.18) & (ay < 0.62)
    c.decal(glass, GLASS_RGB)
    c.decal(glass & (np.abs(_periodic(xr * 0.8 + z, 0.9)) < 0.06), (0.42, 0.52, 0.56))
    c.seam(_nearest(y, [0.0]), nose & glass & (c.nx > 0.25) & (z > 2.18), w=0.02, k=0.95)
    c.seam(x - 6.35, nose & c.side(0.5) & (z > 2.0) & (z < 2.85), w=0.016, k=0.9)
    c.seam(z - 2.10, nose & (x > 5.0) & (np.abs(z - 2.10) < 0.05), w=0.012)
    c.seam(x - 4.55, nose & (z > 0.7), w=0.012)                  # cockpit / cabin joint
    c.seam(x - 6.95, nose & (z < 2.1), w=0.012)                  # nose cone
    # ---- fairing: panels, vents, intake hazard, soot
    fair = ch & (z > 3.03) & (ay < 0.95) & (x < 3.3) & (x > -4.2)
    c.seam(_nearest(x, [2.30, 0.95, -0.85, -2.55, -3.45]), fair, w=0.012)
    c.seam(z - 3.35, fair & c.side(0.6), w=0.010)
    c.bolts(_periodic(x, 0.20), z - 3.28, fair & c.side(0.6) & (np.abs(z - 3.28) < 0.03), r=0.014)
    style.vent(c, u_side - np.where(y > 0, 2.0, -2.0), z - 3.55, 0.30, 0.10, fair & c.side(0.6) & (x < -1.6) & (x > -2.4), n=5)
    front = fair & (c.nx > 0.45) & (x > 2.6)
    style.hazard(c, y, z - 3.36, 0.85, 0.42, front & (np.hypot(ay - 0.42, z - 3.36) > 0.24))
    soot = ch & (x < -0.85) & (x > -2.2) & (ay > 0.6) & (z > 3.15) & (z < 3.62)
    c.fill(soot & (np.abs(z - 3.40) < 0.20 - 0.12 * np.clip(-0.85 - x, 0, 1.35) / 1.35), "dark", 0.55)
    c.fill(ch & (x < -3.9) & (x > -4.8) & (ay < 0.35) & (z > 3.02) & (z < 3.25), "dark", 0.40)
    # cockpit roof stencil
    croof = ch & c.top(0.8) & (x > 3.35) & (x < 4.7) & (ay < 0.6) & (z > 2.98)
    style.no_step(c, y, -x, -0.24, -4.40, 0.08, croof & (np.abs(y) < 0.6))
    # ---- sponsons: seams, fuel caps, FUEL
    sy, sw, szb, szt = g["spon"]
    sp = ch & (np.isin(c.group, [1, 2])) & (x < -0.1)
    c.seam(_nearest(x, [-0.85, -2.05, -3.15]), sp, w=0.012)
    c.seam(z - 0.98, sp & c.side(0.7), w=0.010)
    caps = sp & c.top(0.6) & (np.hypot(x + 3.45, ay - sy) < 0.10)
    c.fill(caps, "dark", 0.65)
    sp_side = sp & c.side(0.7) & (ay > sy + 0.2)
    style.text(c, u_side, z, "FUEL", np.where(y > 0, 0.95, -1.55), 0.88, 0.10, sp_side, colour=style.BLACK_INK)
    # ---- tail section and boom: seams, yellow band, serial
    tl = ch & (x < -4.4) & (z > 0.7)
    c.seam(_nearest(x, [-5.40, -6.40, -7.50, -9.00, -10.0]), tl & (x > -10.3), w=0.011)
    c.bolts(_periodic(x, 0.20), z - 3.0, tl & c.top(0.5) & (x < -4.5) & (x > -10.0) & (ay < 0.06), r=0.013)
    band = ch & (x < -9.30) & (x > -9.75) & (z > 2.8) & (ay < 0.5)
    style.stripe(c, band, style.YELLOW)
    # ramp outline under the tail section
    ramp = ch & (x < -3.75) & (x > -6.45) & (c.nz < -0.3)
    c.seam(ay - 0.85, ramp, w=0.014)
    c.seam(x + 3.80, ch & (np.abs(x + 3.80) < 0.05) & (z < 1.0), w=0.014)
    # fin: tail rotor warning stripes at the fin root, the bumper hazard
    fin = ch & (x < -9.9) & (z > 3.3) & c.side(0.6)
    c.seam(z - 4.20, fin, w=0.010)
    bump = ch & (x < -9.75) & (x > -10.35) & (z < 2.62)
    style.hazard(c, x + 10.05, z - 2.52, 0.25, 0.10, bump)

    # ---- markings: star and bars on the rear cabin, nose number, serial, rescue arrow
    rear_side = ch & c.side(0.75) & (x < -4.0) & (x > -6.2) & (z > 1.35)
    star_bars(c, u_side - np.where(y > 0, 5.05, -5.05), z - 2.18, 0.44, rear_side)
    nose_side = ch & c.side(0.45) & (x > 4.8) & (x < 6.9) & (z > 1.0) & (z < 2.0)
    xn = 3.6 + (6.05 - 3.6) * nk
    style.text(c, u_side, z, "07", np.where(y > 0, -xn, xn), 1.22, 0.50, nose_side, colour=style.WHITE,
               align="center")
    ser_side = ch & c.side(0.6) & (x < -6.0) & (x > -8.15) & (z > 2.4)
    style.text(c, u_side, z, "G-2180", np.where(y > 0, 7.05, -7.05), 2.66, 0.20, ser_side, colour=style.WHITE,
               align="center")
    style.arrow(c, u_side - np.where(y > 0, -0.65, 0.65), z - 2.65, 0.30, cab_side & (np.abs(x - 0.65) < 0.25)
                & (np.abs(z - 2.65) < 0.2), colour=style.YELLOW)
    style.text(c, u_side, z, "RESCUE", np.where(y > 0, -0.65, 0.65), 2.40, 0.07, cab_side & (np.abs(x - 0.65) < 0.4),
               colour=style.YELLOW, align="center")

    # ---- rotor blades: yellow / white tips (seen spinning), a dark root cuff
    hub = g["hub"]
    for o, hx, hz in ((OBJ_BLADES, hub[0], None), (OBJ_BROKEN, -(g["pivot"][0]) / g["S"], None)):
        bl = c.cov & (c.obj == o)
        r = np.hypot(xr - hx, y)
        L = g["r_main"]
        if o == OBJ_BLADES:
            style.stripe(c, bl & (r > L - 0.60) & (r < L - 0.30), style.YELLOW)
            style.stripe(c, bl & (r > L - 0.30) & (r < L - 0.15), style.WHITE)
        c.fill(bl & (r < 1.30), "dark", 0.4)
        c.seam(r - 1.30, bl, w=0.012)
    # tail rotor: red / white bands
    trr = c.cov & (c.obj == OBJ_TAIL) & (c.paint == BODY)
    tr = g["tr"]
    rt = np.hypot(xr - tr[0], z - tr[2])
    for k in range(4):
        r0 = 0.55 + k * 0.36
        style.stripe(c, trr & (rt > r0) & (rt < r0 + 0.18) & (rt > 0.5), style.RED if k % 2 == 0 else style.WHITE)

    # ---- bomb wing: star and bars on the tops, NO STEP, red bands on the canisters
    wg = c.cov & (c.obj == OBJ_WING)
    wtop = wg & (c.paint == BODY) & c.top(0.6)
    wax, way = g["wa"][0], abs(g["wa"][1])
    for s in (1, -1):
        e = wtop & (s * y > 1.35) & (s * y < way + 0.2)
        star_bars(c, s * (y - s * (1.2 + way) / 2), x - (wax - 0.05), 0.20, e)
    can = wg & (c.paint == TARP)
    style.stripe(c, can & (np.abs(xr - (wax + 0.55)) < 0.10), style.RED)
    style.stripe(c, can & (np.abs(xr - (wax - 0.55)) < 0.06), style.YELLOW)

    # ---- bunker: plate seams, bolt rows, a small star
    bk = body & (c.obj == OBJ_BK)
    bkx = g["bk"][0]
    c.seam(_nearest(x, [bkx + 0.52, bkx - 0.52]), bk & c.side(0.7), w=0.012)
    for zz in (2.62, 1.55):
        c.bolts(_periodic(x, 0.24), z - zz, bk & c.side(0.7) & (np.abs(z - zz) < 0.03), r=0.018)
    style.small_star(c, u_side - np.where(y > 0, -(bkx + 1.32), bkx + 1.32), z - 1.92, 0.16, bk & c.side(0.7),
                     colour=style.RED, ring=style.YELLOW)
    # ---- speakers: grille lines on the amplifier boxes
    spk = body & (c.obj == OBJ_SPK)
    c.seam(_periodic(z, 0.08), spk & (c.nx < -0.7) & (z > 0.82) & (z < 1.18) & (ay > W + 0.06) & (ay < W + 0.54),
           w=0.008, k=0.6)
    # ---- gattling: housing seams
    gat = body & np.isin(c.obj, [OBJ_T01, OBJ_TEL, OBJ_BARREL])
    c.fill(gat & (c.edge > 0.3), "dark", 0.3)

    # ---- team colour: thin dark lines framing the panels (kept by the hc texture)
    hc = c.cov & (c.obj == OBJ_HC)
    c.fill(hc & (c.edge > 0.35), "dark", 0.5)


def extra(c, col, s):
    """Blades dark grey, hubs and gun barrels in darker tones."""
    sh = np.clip(s, 0, 1.6)[..., None]
    blades = c.cov & np.isin(c.obj, [OBJ_BLADES, OBJ_BROKEN, OBJ_TAIL]) & (c.paint == BODY)
    col = np.where(blades[..., None], np.array((0.12, 0.125, 0.12), np.float32) * (0.45 + 0.60 * sh), col)
    hubs = c.cov & np.isin(c.obj, [OBJ_HUB, OBJ_T01, OBJ_TEL]) & (c.paint == BODY)
    col = np.where(hubs[..., None], col * 0.85, col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    return style.compose(c, variant, layers=[("z8_olive", None)], extra=extra)


if __name__ == "__main__":
    # python helix_paint.py <bake.npz> <outdir> [variants]: paints from saved bakes (for tuning, needs Pillow)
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
