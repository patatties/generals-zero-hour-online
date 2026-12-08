"""Paints the Leopard 2A6 atlas in the painted-light style of Zero Hour's USA vehicles (pure numpy, no Blender).

Same method as abrams_paint.py (whose canvas, line, bolt and noise helpers it uses): a sun bake on bevelled normals,
AO and short-range AO, tone-matched onto the originals' value range; painted panel lines with a lit edge, bolt rows,
grime runs, dust towards the ground, chipped edges. The colour is the Bundeswehr's NATO three-tone camouflage:
Bronzegruen (RAL 6031), Lederbraun (RAL 8027) and Teerschwarz (RAL 9021) in large soft-edged blotches. The pattern
is 3D noise in model space (domain-warped value noise), so it runs on across parts, seams and atlas islands. Each
tone is a ramp from shadow to the painted highlight, lightened and greyed so the tank sits in Zero Hour's palette
next to the khaki USA vehicles and the three tones still read at RTS distance. Markings: the Bundeswehr cross
(black with a white border) on the bustle bins and the hull rear, a generic armour tactical sign front and rear.

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from leopard2.py.
Output: HxWx3 float images, top row first.
    python leopard2_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import abrams_paint as ap
from abrams_paint import Canvas, _aa, _nearest, _periodic, _vnoise, _erode, _tone_match

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_CHASSIS, OBJ_TURRET, OBJ_BARREL, OBJ_HC02, OBJ_HC03, OBJ_HC04, OBJ_HC05 = range(7)

RAMP_POS = ap.RAMP_POS
# the three camouflage tones, shadow -> painted highlight. Lighter and greyer than the RAL chips (the game's light):
# the mid tones sit near the Abrams' khaki ramp so the Leopard is as bright as the USA units at RTS distance, and the
# Teerschwarz is a dark grey, not black
RAMP_GREEN = np.array([(0.042, 0.048, 0.034), (0.112, 0.132, 0.088), (0.238, 0.276, 0.190), (0.385, 0.436, 0.306),
                       (0.548, 0.598, 0.440), (0.735, 0.770, 0.625), (0.865, 0.880, 0.780)], np.float32)
RAMP_BROWN = np.array([(0.048, 0.038, 0.028), (0.132, 0.098, 0.068), (0.275, 0.202, 0.142), (0.428, 0.320, 0.226),
                       (0.585, 0.458, 0.340), (0.755, 0.640, 0.515), (0.870, 0.788, 0.690)], np.float32)
RAMP_BLACK = np.array([(0.034, 0.034, 0.033), (0.080, 0.080, 0.077), (0.160, 0.160, 0.152), (0.255, 0.255, 0.241),
                       (0.370, 0.370, 0.350), (0.525, 0.525, 0.496), (0.660, 0.660, 0.625)], np.float32)
FRAC_BROWN, FRAC_BLACK = 0.36, 0.16     # of the painted surface; the rest is green


def _ramp(v, table):
    v = np.clip(v, 0, 1)
    return np.stack([np.interp(v, RAMP_POS, table[:, i]) for i in range(3)], -1).astype(np.float32)


# ------------------------------------------------------------------------------------------- camouflage
def camo(c):
    """Weights (green, brown, black), soft-edged blotches about 1-2 m across, from 3D noise in model space."""
    x, y, z = c.x, c.y, c.z
    w1 = _vnoise(x + 3.1, y - 1.7, z + 0.6, 0.28, 2, seed=41) - 0.5
    w2 = _vnoise(x - 5.3, y + 2.9, z - 1.1, 0.28, 2, seed=42) - 0.5
    X, Y, Z = x + 1.8 * w1, y + 1.8 * w2, z + 1.2 * (w1 - w2)
    nb = _vnoise(X, Y, Z, 0.40, 3, seed=43)
    nk = _vnoise(X + 0.9, Y - 0.6, Z + 0.3, 0.52, 3, seed=44)
    sel = c.cov & (c.paint == BODY) & (c.obj <= OBJ_BARREL)
    tb = np.percentile(nb[sel], 100 * (1 - FRAC_BROWN))
    tk = np.percentile(nk[sel], 100 * (1 - FRAC_BLACK))
    soft = 0.010
    brown = np.clip((nb - tb) / soft + 0.5, 0, 1)
    black = np.clip((nk - tk) / soft + 0.5, 0, 1)
    wk = black
    wb = brown * (1 - black)
    wg = (1 - brown) * (1 - black)
    return wg, wb, wk


# ------------------------------------------------------------------------------------------- markings
def bw_cross(u, v, R):
    """The Bundeswehr cross (Eisernes Kreuz, flared arms with straight ends): (black, white border) masks."""
    au, av = np.abs(u), np.abs(v)
    a, b = np.maximum(au, av), np.minimum(au, av)

    def shape(r, grow):
        hw = 0.13 * R + 0.30 * R * a / R + grow
        return (a < r) & (b < hw)
    outer = shape(R, 0.10 * R)
    inner = shape(R - 0.10 * R, 0.0)
    return inner, outer & ~inner


def tac_sign(u, v, w, h, lw):
    """Generic armour tactical sign: a rectangle with an oval inside (outlines)."""
    box = (np.abs(u) < w) & (np.abs(v) < h) & ~((np.abs(u) < w - lw) & (np.abs(v) < h - lw))
    e = np.hypot(np.maximum(np.abs(u) - (w * 0.58 - h * 0.5), 0), v) - h * 0.5
    oval = np.abs(e) < lw * 0.5
    return box | oval


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS) & (c.group == 0)
    skirt = body & (c.obj == OBJ_CHASSIS) & (c.group > 0)
    tur = body & (c.obj == OBJ_TURRET)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)

    # ---- hull roof, engine deck, glacis
    deck = hull & c.top(0.9) & (z > -0.05)
    c.seam(_nearest(x, [-1.58, -3.33]), deck & (ay < 1.70))
    c.seam(_nearest(ay, [1.12]) * sy, deck & (x < 1.9) & (x > -4.0))
    c.bolts(_periodic(ay, 0.24, 0.12), x - (-1.52), deck & (np.abs(x + 1.52) < 0.05) & (ay < 1.62))
    c.bolts(_periodic(x, 0.26, 0.0), ay - 1.18, deck & (np.abs(ay - 1.18) < 0.05) & (x < 1.6) & (x > -3.3))
    c.rect(x, y, -1.30, 0.95 * sy, 0.30, 0.62, hull & c.top(0.9) & (z > 0.0), w=0.014)
    gla = hull & (c.nz > 0.85) & (x > 1.95)
    c.seam(_nearest(ay, [0.98]) * sy, gla)
    c.seam(x - 3.05, gla & (ay > 0.98))
    c.bolts(_periodic(ay, 0.22, 0.11), x - 3.44, gla & (np.abs(x - 3.44) < 0.05) & (ay < 1.66))
    c.bolts(_periodic(x, 0.22, 0.0), ay - 1.62, gla & (np.abs(ay - 1.62) < 0.05))
    # grilles: intake grilles with fine slats across, exhaust grille with louvres across the hull
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    intake = tg & (x > -3.2)
    slat = np.abs(_periodic(y, 0.065))
    c.fill(intake & (slat < 0.016), "dark", 0.92)
    c.fill(intake & (np.abs(_periodic(y, 0.065) - 0.026) < 0.007), "lite", 0.25)
    exh = tg & (x < -3.2)
    c.fill(exh & (np.abs(_periodic(x, 0.08)) < 0.022), "dark", 0.95)
    c.fill(exh & (np.abs(_periodic(x, 0.08) - 0.03) < 0.007), "lite", 0.22)
    # markings front and rear: tactical sign on the left of the glacis, cross and sign on the rear plate
    c.fill(gla & tac_sign(x - 3.25, y - 0.62, 0.16, 0.10, 0.024), "ink", 1.0)
    rr = (hull | skirt) & c.rear(0.7) & (x < -4.0)
    blk, wht = bw_cross(-y + 0.95, z + 0.34, 0.17)
    c.fill(rr & blk, "ink", 1.0)
    c.fill(rr & wht, "inkw", 1.0)
    c.fill(rr & tac_sign(y - 0.70, z + 0.32, 0.16, 0.10, 0.024), "ink", 1.0)

    # ---- side skirts: bolt rows top and bottom, the heavy section's armour joints, panel handles
    so = skirt & c.side(0.8) & (ay > 1.76)
    c.bolts(_periodic(x, 0.235, 0.05), z - (-0.13), so & (np.abs(z + 0.13) < 0.05) & ~np.isin(c.group, [1, 2]))
    heavy = so & np.isin(c.group, [1, 2])
    c.seam(_nearest(x, [2.02, 2.74]), heavy & (z < -0.20) & (z > -1.10))
    c.bolts(_nearest(x, [1.95, 2.81]), _periodic(z, 0.19, -0.30), heavy & (np.abs(_nearest(x, [1.95, 2.81])) < 0.05)
            & (z > -1.0) & (z < -0.25))
    c.seam(z + 0.24, heavy & (x > 1.32) & (x < 3.44))
    c.bolts(_periodic(x, 0.20, 0.05), z + 0.98, heavy & (np.abs(z + 0.98) < 0.05) & (x < 2.95))
    rear_panels = so & (c.group >= 10)
    tint = ((c.group * 0.6180339) % 1.0 - 0.5) * 0.08
    c.lite = np.where(rear_panels, c.lite + np.clip(tint, 0, None), c.lite)
    c.dark = np.where(rear_panels, np.maximum(c.dark, np.clip(-tint, 0, None)), c.dark)
    for hx in (0.60, -2.05, -3.40):
        c.seam(z + 0.40, so & (np.abs(x - hx) < 0.11) & (c.group >= 10), w=0.018, k=0.7)

    # ---- turret
    tside = tur & c.side(0.8) & (z > 0.10) & (z < 0.74) & (ay > 1.56) & (ay < 1.62)
    c.bolts(_periodic(x, 0.27, 0.0), z - 0.66, tside & (np.abs(z - 0.66) < 0.05) & (x < 1.5) & (x > -2.3))
    c.seam(_nearest(x, [1.20, -0.62, -1.80]), tside & (z > 0.16))
    c.seam(z - 0.20, tside & (x > -1.8))
    # wedge armour: bolt rows on the top plates, the joint between the plates
    wtop = tur & (c.nz > 0.4) & (x > 1.62) & (ay > 0.48) & (z > 0.4)
    c.bolts(_periodic(ay, 0.18, 0.0) * sy, x - 1.74, wtop & (np.abs(x - 1.74) < 0.05))
    c.bolts(_periodic(ay, 0.16, 0.0) * sy, x - 2.25, wtop & (np.abs(x - 2.25) < 0.05))
    wface = tur & (c.nx > 0.35) & (ay > 0.55) & (z > 0.1) & (z < 0.86) & (np.abs(c.nz) < 0.5)
    c.seam(z - 0.48, wface & (x > 1.6))
    # roof: plate seams, centre weld, hatch rims
    roof = tur & c.top(0.9) & (z > 0.8)
    c.seam(_nearest(x, [1.20, -1.30]), roof & (z < 0.83))
    c.seam(y, roof & (x > -1.3) & (x < 1.2) & (z < 0.83), w=0.008, k=0.45)
    c.rect(x, y, -1.80, 0.0, 0.36, 0.55, roof & (z < 0.83), w=0.014)
    for hx_, hy_, hr in ((-0.30, -0.82, 0.34), (0.50, -0.42, 0.17)):
        r = np.hypot(x - hx_, y - hy_)
        c.seam(r - hr + 0.04, tur & c.top(0.8) & (r < hr + 0.02), w=0.009)
    c.rect(x, y, -0.35, 0.82, 0.39, 0.34, tur & c.top(0.8) & (z > 0.84), w=0.014)
    # bustle bins and rear box: lid seams, straps, the cross on the bins
    bins = tur & (ay > 1.82) & (x < -1.58) & (x > -2.72)
    c.seam(z - 0.58, bins & c.side(0.8))
    c.bolts(_nearest(x, [-2.62, -1.68]), z - 0.52, bins & c.side(0.8) & (np.abs(z - 0.52) < 0.05), r=0.03)
    blk, wht = bw_cross(x + 2.15, z - 0.33, 0.17)
    c.fill(bins & c.side(0.8) & blk, "ink", 1.0)
    c.fill(bins & c.side(0.8) & wht, "inkw", 1.0)
    rbox = tur & (x < -3.32) & c.rear(0.7)
    c.seam(z - 0.58, rbox)
    c.fill(rbox & (np.abs(_nearest(y, [-0.95, 0.0, 0.95])) < 0.035) & (z < 0.58), "strap", 1.0)
    c.seam(_nearest(y, [-0.48, 0.48]), rbox & (z < 0.56), w=0.012, k=0.5)
    brear = tur & c.rear(0.7) & (x < -2.70) & (x > -2.90) & (z > 0.68)
    c.bolts(_periodic(y, 0.24, 0.0), z - 0.76, brear & (np.abs(z - 0.76) < 0.05))

    # ---- gun: thermal sleeve straps
    gun = body & (c.obj == OBJ_BARREL)
    c.seam(_periodic(x, 0.42, 0.10), gun & (((x > 3.15) & (x < 3.52)) | ((x > 4.55) & (x < 5.50)) |
                                            ((x > 5.66) & (x < g["muzzle_x"] - 0.16))), w=0.016, k=0.5)

    # ---- road wheels, idler: rim lip, bolt circle
    wr = g["wheel_r"]
    wheels = [(wx, g["wheel_z"]) for wx in g["road_x"]] + [(g["idler"][0], g["idler"][1])]
    wo = c.cov & c.side(0.8) & (ay > 1.62)
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx, wz in wheels:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wz, uz)
    disc = wo & (best < wr - 0.06) & (c.paint == BODY)
    c.seam(best - (wr - 0.115), disc, w=0.018, k=0.7)
    c.seam(best - 0.13, disc, w=0.016, k=0.6)
    ang = np.arctan2(uz, ux)
    a10 = ((ang / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * 0.19
    c.bolts(a10, best - 0.19, disc & (np.abs(best - 0.19) < 0.04), r=0.026)
    tyre = wo & (best < wr + 0.01) & (best > wr - 0.08) & (c.paint == RUBBER)
    c.fill(tyre & (np.abs(best - (wr - 0.05)) < 0.006), "lite", 0.10)

    # ---- team-colour parts: straps over the tarp, outlines of the boards
    hc = c.cov & (c.obj >= OBJ_HC02)
    tarp = hc & (c.obj == OBJ_HC04)
    c.fill(tarp & (np.abs(_nearest(y, [-1.0, -0.35, 0.35, 1.0])) < 0.03), "strap", 1.0)
    boards = hc & np.isin(c.obj, [OBJ_HC02, OBJ_HC03]) & c.side(0.8)
    edge_d = np.minimum.reduce([np.abs(c.z - zz) for zz in (-0.52, -0.28, 0.30, 0.52)])
    c.fill(boards & (edge_d < 0.02), "dark", 0.55)


# ------------------------------------------------------------------------------------------- compose
def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    hc = variant.startswith("hc")
    cov = c.cov
    sky = 0.30 + 0.70 * c.ao ** 0.9
    crev = 0.35 + 0.65 * c.aos ** 1.3
    shade = (0.40 * sky + 0.85 * c.light) * crev
    shade = shade * (1 + 0.65 * c.edge * np.clip(c.light * 1.4, 0, 1)) - 0.25 * c.edge * np.clip(0.5 - c.light, 0, 1)
    vert = np.clip(1 - np.abs(c.nz) * 1.4, 0, 1)
    shade *= 0.84 + 0.26 * c.nb
    hg = 0.50 + 0.50 * np.clip((c.hz - 0.55) / 1.4, 0, 1)
    shade *= hg ** (0.35 + 0.65 * vert)
    sn = _vnoise(c.x, c.y, c.z, 3.0, 3, seed=1, sz=0.12)
    runs = np.clip((sn - 0.50) * 4.5, 0, 1) * vert
    shade *= 1 - 0.40 * runs
    gn = _vnoise(c.x, c.y, c.z, 1.1, 5, seed=2)
    gm = np.clip((gn * 0.75 + c.nb * 0.25 - 0.52) / 0.10, 0, 1)
    shade *= 1 - 0.40 * gm
    shade *= 1 - 0.38 * vert
    shade = shade * (1 - c.dark) + c.lite * np.clip(shade + 0.2, 0, 1.2)

    body = cov & np.isin(c.paint, [BODY, TARP])
    visible = body & (c.nz > -0.3) & (c.hz > 0.25)
    v = _tone_match(shade, visible)
    wg, wb, wk = camo(c)
    col = (_ramp(v, RAMP_GREEN) * wg[..., None] + _ramp(v, RAMP_BROWN) * wb[..., None]
           + _ramp(v, RAMP_BLACK) * wk[..., None])
    # team-colour parts (boards, tarp, gun band) carry no camouflage: the engine tints them
    col = np.where((c.obj >= OBJ_HC02)[..., None], ap._ramp(v), col)
    col *= (1 + 0.03 * (c.nm[..., None] - 0.5) * np.array([0.8, 1.0, -0.6], np.float32))

    s = np.clip(shade, 0, 1.6)[..., None]
    other = {
        RUBBER: (0.12, 0.118, 0.11), METAL: (0.36, 0.37, 0.34), GLASS: (0.10, 0.17, 0.20),
        BLACK: (0.05, 0.05, 0.05), GRILLE: (0.27, 0.29, 0.24),
    }
    for p, rgb in other.items():
        m = (c.paint == p)[..., None]
        col = np.where(m, np.array(rgb, np.float32) * (0.35 + 0.9 * s), col)
    gl = (c.paint == GLASS)
    glint = gl & (np.abs(_periodic(c.x + c.z * 0.7 + c.y * 0.3, 0.5)) < 0.05)
    col = np.where(glint[..., None], col + 0.30, col)
    li = (c.paint == LIGHT)
    lens = np.where((c.x < 0)[..., None], np.array((0.62, 0.12, 0.08), np.float32),
                    np.array((0.95, 0.90, 0.70), np.float32))
    col = np.where(li[..., None], lens * (0.55 + 0.45 * np.clip(s, 0, 1)), col)
    strap = c.strap[..., None]
    col = col * (1 - strap) + np.array((0.25, 0.27, 0.19), np.float32) * (0.5 + 0.6 * s) * strap
    wear = (1 - 0.30 * (c.speck > 0.74))
    inkw = (c.inkw * wear)[..., None]
    col = col * (1 - 0.85 * inkw) + np.array((0.86, 0.86, 0.82), np.float32) * (0.55 + 0.45 * np.clip(s, 0, 1)) \
        * 0.85 * inkw
    ink = (c.ink * wear)[..., None]
    col = col * (1 - 0.90 * ink) + np.array((0.04, 0.04, 0.04), np.float32) * 0.90 * ink

    # dust: towards the ground and on the running gear, settled in the corners of top faces
    dust_col = np.array((0.62, 0.57, 0.46), np.float32)
    low = np.clip(1 - c.hz / 1.0, 0, 1) ** 1.6 * (0.45 + 0.55 * c.nb)
    settled = np.clip(c.nz, 0, 1) * np.clip(0.85 - c.aos, 0, 1) * 1.2 * c.nm
    d = np.clip(0.50 * low + settled, 0, 0.60)
    d = np.where(c.paint == GLASS, d * 0.2, d)
    d = np.where(c.paint == LIGHT, d * 0.4, d)
    col = col * (1 - d[..., None]) + dust_col * (0.55 + 0.45 * np.clip(s, 0, 1)) * d[..., None]
    grime = np.clip(0.75 - c.aos, 0, 1) * (0.4 + 0.8 * c.nm)
    col *= (1 - np.clip(grime, 0, 0.40))[..., None]
    chips = cov & np.isin(c.paint, [BODY, TARP]) & (c.edge > 0.35) & (c.speck > 0.72)
    col = np.where(chips[..., None], col * 0.40 + np.array((0.15, 0.14, 0.12), np.float32) * 0.60, col)
    rim = cov & ~_erode(cov, 3) & (c.edge > 0.25)
    col = np.where(rim[..., None], col * 0.32, col)

    if variant in ("damaged", "hulk", "hc_damaged"):
        frac = {"damaged": 0.45, "hc_damaged": 0.45, "hulk": 0.70}[variant]
        f = (c.nm * 0.45 + c.nb * 0.25 + _vnoise(c.x, c.y, c.z, 0.9, 4, seed=5) * 0.30
             + np.clip(0.8 - c.ao, 0, 1) * 0.06 + 0.04 * np.clip(1 - c.hz / 1.2, 0, 1))
        t = np.percentile(f[cov], 100 * (1 - frac))
        sc = np.clip((f - t) / 0.10 + 0.5, 0, 1)
        soot = np.array((0.06, 0.055, 0.05), np.float32)
        rust = np.array((0.38, 0.20, 0.08), np.float32)
        band = np.clip(1 - np.abs(sc - 0.5) * 2.2, 0, 1) * 0.7
        col = col * (1 - band[..., None]) + rust * (0.6 + 0.5 * np.clip(s, 0, 1)) * band[..., None]
        col = col * (1 - 0.80 * sc[..., None]) + soot * 0.80 * sc[..., None] * (0.6 + 0.8 * np.clip(s, 0, 1))
        col += (0.08 * np.clip(c.nz, 0, 1) * sc * (c.speck > 0.6))[..., None]
        col *= {"damaged": 0.92, "hc_damaged": 0.92, "hulk": 0.80}[variant]
    if hc:
        gr = (col @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
        gr = 0.18 + 0.86 * gr ** 0.85
        col = np.repeat(gr, 3, -1)
    col = np.where(cov[..., None], col, _ramp(np.full(cov.shape, 0.5, np.float32), RAMP_GREEN))
    return np.clip(col, 0, 1), c


def track_texture(size=256, damaged=False):
    """Diehl 570-style double-pin track with rubber pads: the Abrams' track painting (same link layout), a little
    darker and greyer."""
    col = ap.track_texture(size, damaged)
    return np.clip(col * np.array((0.96, 0.97, 0.97), np.float32), 0, 1)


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
