"""Paints the F-16 atlas in the painted-light style of Zero Hour's USA units (pure numpy, no Blender needed).

Same method as abrams_paint.py (whose canvas, line, bolt and stencil helpers it uses): a sun bake on bevelled
normals, AO and short-range AO, tone-matched onto a three-tone ramp; painted panel lines with a lit edge,
rivet rows, stencils and grime from our own geometry. The colours are the USAF two-tone "Hill Gray II" scheme:
FS 36118 gunship grey on the spine, the strakes and the inner upper wing, FS 36270 neutral grey everywhere else,
with low-visibility dark grey markings (star-and-bar, tail code). Zero Hour's own USA aircraft (Raptor, Aurora)
are light, cool greys with dark leading edges; the ramps keep the F-16 in that range so it fits the game.

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from f16.py.
Output: HxWx3 float images, top row first.
"""
import math
import numpy as np

import abrams_paint as ap
from abrams_paint import Canvas, _aa, _nearest, _periodic, _vnoise, _erode, _text, _tone_match

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_STORES, OBJ_HC = range(4)
G_STAB_L, G_STAB_R, G_FIN, G_VENTRAL, G_CANOPY = 3, 4, 5, 6, 7

# stencil glyphs the Abrams didn't need (3 x 5)
ap._FONT.update({"S": "111100111001111", "W": "101101111111101", "F": "111100110100100", "U": "101101101101111",
                 "V": "101101101101010"})

RAMP_POS = np.array([0.00, 0.12, 0.35, 0.60, 0.85, 1.00], np.float32)
# FS 36270 neutral grey, from shadow to the painted highlight
RAMP_LIGHT = np.array([(0.07, 0.075, 0.085), (0.25, 0.265, 0.285), (0.46, 0.49, 0.52), (0.65, 0.68, 0.71),
                       (0.83, 0.85, 0.87), (0.94, 0.95, 0.96)], np.float32)
# FS 36118 gunship grey
RAMP_DARK = np.array([(0.045, 0.050, 0.055), (0.16, 0.17, 0.19), (0.31, 0.33, 0.36), (0.44, 0.47, 0.50),
                      (0.60, 0.63, 0.66), (0.76, 0.78, 0.80)], np.float32)
TARGET_Q = np.array([0.24, 0.42, 0.61, 0.76, 0.87], np.float32)
TAIL_Z = (1.08, 0.86, 0.70)     # tail code and serial baselines (style 2: below the team-colour fin top)
WING_INS = 2.55                  # star-and-bar on the wings: distance from the centre line


def _ramp(v, table):
    v = np.clip(v, 0, 1)
    return np.stack([np.interp(v, RAMP_POS, table[:, i]) for i in range(3)], -1).astype(np.float32)


def _smooth(d, w):
    return np.clip(d / w + 0.5, 0, 1)


def _star(u, v, R):
    """Five-pointed star (one point up, +v), outer radius R."""
    r = np.hypot(u, v)
    th = np.arctan2(u, v)
    sec = 2 * math.pi / 5
    a = np.abs((th + sec / 2) % sec - sec / 2)
    ri = R * 0.382
    # inside the triangle (0,0) - (R, 0) - (ri cos 36, ri sin 36) in (along, across) of the sector
    px, py = r * np.cos(a), r * np.sin(a)
    ox, oy = R, 0.0
    ix, iy = ri * math.cos(sec / 2), ri * math.sin(sec / 2)
    cross = (ix - ox) * (py - oy) - (iy - oy) * (px - ox)
    return (cross >= 0) | (r < ri * 0.95)


def insignia(c, u, v, R, where):
    """Low-visibility star-and-bar in dark grey: star filled, roundel and bars outlined."""
    lw = max(0.028, 0.8 * c.px)
    r = np.hypot(u, v)
    ring = np.abs(r - R) < lw / 2
    star = _star(u, v, R * 0.98)
    bars = (np.abs(u) > R * 0.85) & (np.abs(u) < R * 2.0) & (np.abs(v) < R * 0.33)
    bar_out = bars & ~((np.abs(u) > R * 0.85 + lw) & (np.abs(u) < R * 2.0 - lw) & (np.abs(v) < R * 0.33 - lw))
    bar_out &= r > R
    m = (ring | star | bar_out) & where
    c.ink = np.maximum(c.ink, m.astype(np.float32))


def camo(c):
    """1 where the paint is FS 36118 (dark), soft-sprayed edges."""
    s = -c.x
    ay = np.abs(c.y)
    fuse = c.obj == OBJ_FUSE
    wing = (c.obj == OBJ_WINGS) & ~np.isin(c.group, [G_STAB_L, G_STAB_R, G_FIN, G_VENTRAL])
    line = 0.30 + 0.09 * np.sin(s * 1.25 + 0.4) + 0.04 * np.sin(s * 3.3)
    d_fuse = _smooth(c.z - line, 0.08) * ((s > 2.3) & (s < 14.2))
    d_fuse *= _smooth(s - 2.95 - 0.12 * np.sin(c.y * 5), 0.25)
    strake = _smooth(c.nz - 0.45, 0.2) * (ay > 0.5) * (s > 3.6)
    edge = 2.25 + 0.22 * np.sin(s * 0.9 + 1.2) + 0.06 * np.sin(s * 3.0)
    d_wing = _smooth(edge - ay, 0.12) * _smooth(c.nz - 0.2, 0.2)
    return np.clip(np.where(fuse, np.maximum(d_fuse, strake), 0) + np.where(wing, d_wing, 0), 0, 1)


def detail(c, variant):
    s = -c.x
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    body = c.cov & (c.paint == BODY)
    fuse = body & (c.obj == OBJ_FUSE)
    wing = body & (c.obj == OBJ_WINGS) & np.isin(c.group, [0, 1, 2])
    hcw = body & (c.obj == OBJ_HC)
    fin = body & (c.obj == OBJ_WINGS) & (c.group == G_FIN)
    stab = body & (c.obj == OBJ_WINGS) & np.isin(c.group, [G_STAB_L, G_STAB_R])
    side = np.abs(c.ny) > 0.55

    # ---- fuselage: frame lines, the long chine line, access panels, rivet rows
    c.seam(_nearest(s, [1.30, 2.62, 7.45, 8.70, 10.15, 11.55, 12.9, 14.05]), fuse & (ay < 0.8), w=0.013, k=0.6)
    c.seam(z - 0.16, fuse & side & (s > 2.6) & (s < 13.9) & (z > -0.1) & (z < 0.4), w=0.012, k=0.55)
    c.seam(z + 0.30, fuse & side & (s > 2.4) & (s < 4.4), w=0.012, k=0.5)
    for cs, cz, hs, hz in ((3.4, -0.12, 0.35, 0.10), (8.0, 0.32, 0.45, 0.11), (9.6, 0.30, 0.38, 0.10),
                           (12.2, 0.25, 0.30, 0.10), (6.1, -0.95, 0.40, 0.16), (9.2, -0.75, 0.50, 0.10)):
        c.rect(s, z, cs, cz, hs, hz, fuse & side, w=0.012, k=0.55)
    c.bolts(_periodic(s, 0.16), z - 0.21, fuse & side & (np.abs(z - 0.21) < 0.04) & (s > 7.5) & (s < 13.8), r=0.014, k=0.45)
    top = fuse & (c.nz > 0.6)
    c.seam(y, top & (s > 8.9) & (s < 10.2), w=0.010, k=0.5)
    c.rect(s, y, 9.55, 0.0, 0.55, 0.30, top & (s > 8.9) & (s < 10.2), w=0.012, k=0.5)
    # air refuelling receptacle on the spine behind the canopy, with its light outline
    rr = top & (np.abs(s - 7.55) < 0.25) & (ay < 0.15)
    c.fill(rr, "dark", 0.75)
    c.seam(np.maximum(np.abs(s - 7.55) - 0.25, ay - 0.15), top & (np.abs(s - 7.55) < 0.32) & (ay < 0.22), w=0.012, k=0.0, hi=0.55)
    # gun port on the left strake root and its soot
    gp = fuse & (np.hypot((s - 5.6) / 0.22, (y - 0.66) / 0.06) < 1) & (c.nz > 0.0)
    c.fill(gp, "dark", 0.9)
    c.soot = np.clip(1 - np.hypot((s - 6.3) / 0.9, (y - 0.68) / 0.13), 0, 1) * fuse * (s > 5.6)
    # radome joint and the nose: slightly different shade
    c.radome = (fuse & (s < 1.30)).astype(np.float32)

    # ---- wings: leading edge flap and flaperon hinge lines, ribs, rivet rows
    le = 6.19 + 0.839 * ay
    on_wing = (wing | hcw) & (np.abs(c.nz) > 0.5)
    c.seam(s - (le + 0.42), on_wing & (ay > 1.25) & (ay < 4.7), w=0.013, k=0.6)
    c.seam(s - (11.22 - 0.72), on_wing & (ay > 0.95) & (ay < 3.65), w=0.013, k=0.6)
    c.seam(ay - 3.65, on_wing & (s > 10.45), w=0.013, k=0.6)
    c.seam(_nearest(ay, [1.95, 2.85, 3.75]), on_wing & (s > le + 0.42) & (s < 10.5), w=0.009, k=0.35)
    c.bolts(_periodic(ay, 0.17), s - (le + 0.50), on_wing & (np.abs(s - (le + 0.50)) < 0.04) & (ay > 1.3), r=0.016, k=0.4)
    c.bolts(_periodic(s, 0.17), ay - 1.95, on_wing & (np.abs(ay - 1.95) < 0.04) & (s > le + 0.5) & (s < 10.4), r=0.016, k=0.4)
    # stabiliser and fin lines
    c.seam(_nearest(ay, [1.6]), stab & (np.abs(c.nz) > 0.5), w=0.010, k=0.4)
    rud = 12.95 + 0.05 * (z - 0.6)
    c.seam(s - rud, fin & side & (z > 0.65) & (z < 2.1), w=0.013, k=0.6)
    c.seam(_nearest(z, [0.65, 2.1]), fin & side & (s > rud), w=0.012, k=0.55)
    c.seam(z - 1.2, fin & side & (s < rud) & (s > 10.3 + (z - 0.5) * 1.072 + 0.3), w=0.009, k=0.4)

    # ---- leading edges: darker (the originals' dark leading edges; erosion tape on the real jet)
    lead = (wing | hcw) & (s < le + 0.10) & (ay > 1.2)
    lead |= fin & (s < 10.3 + (z - 0.5) * 1.072 + 0.10)
    lead |= stab & (s < 12.45 + (ay - 0.95) * 0.839 + 0.08)
    c.fill(lead & (c.nx > -0.2), "dark", 0.45)

    # ---- markings: low-vis tail code and serial on the fin, star-and-bar on the intake and the wings
    fins_side = fin & side
    for sgn in (1, -1):
        where = fins_side & (sy == sgn)
        uu = -x * sgn        # reads left to right on both sides: aft on the left side, forward on the right
        p0 = lambda a, b: a if sgn > 0 else -b   # text running from station a to b
        c.fill(where & _text(uu, z, "SW", p0(11.55, 12.15), TAIL_Z[0], 0.36), "ink", 1.0)
        c.fill(where & _text(uu, z, "AF91", p0(11.20, 11.55), TAIL_Z[1], 0.11), "ink", 1.0)
        c.fill(where & _text(uu, z, "388", p0(11.23, 11.50), TAIL_Z[2], 0.11), "ink", 1.0)
        # national insignia on the intake sides
        ins = fuse & (np.abs(c.ny) > 0.6) & (sy == sgn) & (z < -0.5)
        insignia(c, uu - 6.6 * sgn, z + 0.88, 0.17, ins)
    # upper left wing, lower right wing
    insignia(c, -(ay - WING_INS) * 1.0, (x + 9.9), 0.28, (wing | hcw) & (y > 0) & (c.nz > 0.5))
    insignia(c, (ay - WING_INS), (x + 9.9), 0.28, (wing | hcw) & (y < 0) & (c.nz < -0.5))
    # stencils: "NO STEP" style blocks are below texel size; the boarding ladder hatch outline instead
    c.rect(s, z, 3.9, 0.30, 0.18, 0.10, fuse & (y > 0) & side, w=0.010, k=0.5)

    # ---- formation ("slime") lights and position lights
    c.slime = np.zeros_like(c.dark)
    c.slime = np.maximum(c.slime, (fuse & side & (np.abs(z - 0.02) < 0.025) & (s > 4.0) & (s < 4.6)).astype(np.float32))
    c.slime = np.maximum(c.slime, (fuse & side & (np.abs(z - 0.02) < 0.025) & (s > 12.3) & (s < 12.9)).astype(np.float32))
    fl = 10.3 + (z - 0.5) * 1.072 + 0.45
    c.slime = np.maximum(c.slime, (fin & side & (np.abs(s - fl) < 0.025) & (z > 0.9) & (z < 1.7)).astype(np.float32))


def paint(maps, geo, variant="new"):
    """variant: new, damaged, hulk, sw, sw_damaged, hc, hc_damaged."""
    c = Canvas(maps, geo)
    c.soot = np.zeros_like(c.dark)
    detail(c, variant)
    hc = variant.startswith("hc")
    sw = variant.startswith("sw")
    damaged = variant in ("damaged", "hulk", "hc_damaged", "sw_damaged")
    cov = c.cov
    s = -c.x

    sky = 0.35 + 0.65 * c.ao ** 0.9
    crev = 0.40 + 0.60 * c.aos ** 1.3
    shade = (0.45 * sky + 0.80 * c.light) * crev
    shade = shade * (1 + 0.55 * c.edge * np.clip(c.light * 1.4, 0, 1)) - 0.20 * c.edge * np.clip(0.5 - c.light, 0, 1)
    shade *= 0.90 + 0.20 * c.nb
    # grime streaks along the airflow (stretched along x) and a few soft patches
    sn = _vnoise(c.x * 0.10, c.y * 1.6, c.z * 1.6, 2.2, 3, seed=3)
    streak = np.clip((sn - 0.55) * 4.0, 0, 1)
    shade *= 1 - 0.16 * streak
    gn = _vnoise(c.x, c.y, c.z, 1.3, 4, seed=4)
    shade *= 1 - 0.18 * np.clip((gn - 0.58) / 0.1, 0, 1)
    # exhaust soot on the rear fuselage, gun soot
    rear = np.clip((s - 13.0) / 1.2, 0, 1) * (c.obj == OBJ_FUSE) * (0.6 + 0.4 * c.nb)
    shade *= 1 - 0.30 * rear - 0.45 * c.soot
    shade = shade * (1 - c.dark) + c.lite * np.clip(shade + 0.2, 0, 1.2)

    body = cov & np.isin(c.paint, [BODY])
    visible = body & (c.obj != OBJ_STORES)
    v = _tone_match(shade, visible)
    cd = camo(c)[..., None]
    col = _ramp(v, RAMP_LIGHT) * (1 - cd) + _ramp(v, RAMP_DARK) * cd
    col *= (1 + 0.03 * (c.nm[..., None] - 0.5) * np.array([0.6, 0.8, 1.2], np.float32))
    col = np.where((c.radome > 0)[..., None], col * np.array([0.97, 0.98, 1.0], np.float32), col)

    sh = np.clip(shade, 0, 1.6)[..., None]
    # stores: Mk 84 olive drab with the yellow (live) nose band, AIM-9 / AIM-120 light grey with their bands, pods grey
    stores = geo.get("stores", {})
    for g, (nose, length, kind) in stores.items():
        m = cov & (c.obj == OBJ_STORES) & (c.group == int(g)) & (c.paint == BODY)
        if not m.any():
            continue
        u = (s - nose) / length
        if kind == "mk84":
            thermo = sw and int(g) in (16, 17)     # the Superweapon general's jets carry thermobaric bombs inboard
            base = np.array((0.36, 0.33, 0.23) if thermo else (0.30, 0.31, 0.22), np.float32)
            band = (np.abs(u - 0.13) < 0.025) | (np.abs(u - 0.33) < 0.02)
            if thermo:
                band |= (np.abs(u - 0.52) < 0.05) | (np.abs(u - 0.62) < 0.05)
            sc_ = base * (0.30 + 0.95 * sh)
            sc_ = np.where(band[..., None], np.array((0.85, 0.68, 0.12), np.float32) * (0.35 + 0.8 * sh), sc_)
        elif kind in ("aim9", "aim120"):
            base = np.array((0.80, 0.80, 0.78), np.float32)
            sc_ = base * (0.30 + 0.85 * sh)
            band = (np.abs(u - 0.20) < 0.012) | (np.abs(u - 0.26) < 0.012)
            sc_ = np.where(band[..., None], np.array((0.80, 0.62, 0.12), np.float32) * (0.35 + 0.8 * sh), sc_)
            brown = np.abs(u - 0.45) < 0.012
            sc_ = np.where(brown[..., None], np.array((0.40, 0.26, 0.12), np.float32) * (0.35 + 0.8 * sh), sc_)
        else:
            sc_ = np.array((0.40, 0.42, 0.45), np.float32) * (0.30 + 0.90 * sh)
        col = np.where(m[..., None], sc_, col)

    other = {RUBBER: (0.13, 0.125, 0.115), METAL: (0.34, 0.33, 0.32), BLACK: (0.035, 0.035, 0.04),
             GRILLE: (0.30, 0.30, 0.30)}
    for p, rgb in other.items():
        m = (c.paint == p)[..., None]
        col = np.where(m, np.array(rgb, np.float32) * (0.35 + 0.9 * sh), col)
    # nozzle: petal lines and heat tint (bronze to blue towards the exit)
    noz = cov & (c.paint == METAL) & (s > 14.1) & (np.hypot(c.y, c.z - geo["nozzle_z"]) > 0.45)
    ang = np.arctan2(c.z - geo["nozzle_z"], c.y)
    pet = np.abs(((ang / (2 * math.pi) * 16) % 1.0) - 0.5) > 0.44
    heat = np.clip((s - 14.15) / 0.8, 0, 1)[..., None]
    tint = np.array((0.42, 0.34, 0.24), np.float32) * (1 - heat) + np.array((0.26, 0.27, 0.33), np.float32) * heat
    ncol = tint * (0.35 + 0.9 * sh)
    ncol = np.where(pet[..., None], ncol * 0.45, ncol)
    col = np.where(noz[..., None], ncol, col)
    # canopy: gold-tinted glass, darker towards the frame, a light glint, the seat and the pilot's helmet inside
    gl = cov & (c.paint == GLASS)
    gcol = np.array((0.30, 0.26, 0.13), np.float32) * (0.45 + 0.85 * sh)
    glint = np.abs(_periodic(c.x + c.z * 0.8 + c.y * 0.25, 0.9)) < 0.06
    gcol = np.where(glint[..., None], gcol + 0.25, gcol)
    seat = (np.hypot((s - 5.25) / 0.22, c.y / 0.17) < 1) | (np.hypot((s - 4.95) / 0.13, c.y / 0.12) < 1)
    gcol = np.where((seat & (c.nz > 0.3))[..., None], gcol * 0.45, gcol)
    frame = (np.abs(s - 6.25) < 0.05) | (c.z < 0.66)
    gcol = np.where(frame[..., None], np.array((0.10, 0.10, 0.11), np.float32) * (0.5 + 0.6 * sh), gcol)
    col = np.where(gl[..., None], gcol, col)
    # position lights: red left, green right
    li = cov & (c.paint == LIGHT)
    lcol = np.where((c.y > 0)[..., None], np.array((0.75, 0.12, 0.08), np.float32), np.array((0.15, 0.65, 0.20), np.float32))
    col = np.where(li[..., None], lcol * (0.6 + 0.4 * np.clip(sh, 0, 1)), col)
    # formation lights (pale green strips) and markings (dark grey)
    sl = c.slime[..., None]
    col = col * (1 - 0.6 * sl) + np.array((0.62, 0.78, 0.52), np.float32) * 0.6 * sl
    ink = (c.ink * 0.75)[..., None]
    col = col * (1 - ink) + np.array((0.16, 0.17, 0.19), np.float32) * (0.5 + 0.6 * sh) * ink

    # chipped and worn edges, outlines where islands end on a sharp edge
    chips = cov & (c.paint == BODY) & (c.edge > 0.4) & (c.speck > 0.78)
    col = np.where(chips[..., None], col * 0.6 + np.array((0.55, 0.56, 0.57), np.float32) * 0.4, col)
    rim = cov & ~_erode(cov, 3) & (c.edge > 0.25)
    col = np.where(rim[..., None], col * 0.45, col)

    if damaged:
        frac = {"damaged": 0.40, "hc_damaged": 0.40, "sw_damaged": 0.40, "hulk": 0.70}[variant]
        f = c.nm * 0.45 + c.nb * 0.25 + _vnoise(c.x, c.y, c.z, 0.9, 4, seed=5) * 0.30 + np.clip(0.8 - c.ao, 0, 1) * 0.06
        f += 0.10 * np.clip((s - 11.0) / 3.0, 0, 1)            # the engine bay burns
        t = np.percentile(f[cov], 100 * (1 - frac))
        sc = np.clip((f - t) / 0.10 + 0.5, 0, 1)
        soot = np.array((0.05, 0.05, 0.05), np.float32)
        rust = np.array((0.34, 0.20, 0.10), np.float32)
        band = np.clip(1 - np.abs(sc - 0.5) * 2.2, 0, 1) * 0.6
        col = col * (1 - band[..., None]) + rust * (0.6 + 0.5 * np.clip(sh, 0, 1)) * band[..., None]
        col = col * (1 - 0.82 * sc[..., None]) + soot * 0.82 * sc[..., None] * (0.6 + 0.8 * np.clip(sh, 0, 1))
        col += (0.07 * np.clip(c.nz, 0, 1) * sc * (c.speck > 0.6))[..., None]
        col *= {"hulk": 0.78}.get(variant, 0.92)
    if hc:
        g = (col @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
        g = 0.22 + 0.90 * g ** 0.8
        col = np.repeat(g, 3, -1)
    col = np.where(cov[..., None], col, _ramp(np.full(cov.shape, 0.6, np.float32), RAMP_LIGHT))
    return np.clip(col, 0, 1), c



# ------------------------------------------------------------------------------------------- style 2
paint_v1 = paint
EMBLEM = (5.05, -0.02, 0.24)    # faction emblem on the fuselage sides under the cockpit: station, z, half height


def detail2(c):
    """Style 2 additions: the USA emblem under the cockpit, NO STEP stencils and walkway arrows on the wing roots, a
    rescue arrow at the canopy, hazard stripes on the intake lip sides."""
    import style
    s_ = -c.x
    y, z = c.y, c.z
    ay = np.abs(y)
    body = c.cov & (c.paint == BODY)
    fuse = body & (c.obj == OBJ_FUSE)
    wing = body & (c.obj == OBJ_WINGS) & np.isin(c.group, [0, 1, 2])
    es, ez, er = EMBLEM
    side = fuse & (np.abs(c.ny) > 0.55)
    style.emblem(c, (s_ - es) * np.sign(y), z - ez, er, side & (np.abs(s_ - es) < er))
    top = wing & (c.nz > 0.5)
    for sg in (1, -1):
        on = top & (np.sign(y) == sg)
        # NO STEP reads along the span, near the trailing edge; an arrow towards the walkway
        style.no_step(c, (ay - 1.55), -(s_ - 10.35), 0.0, 0.0, 0.085, on & (s_ > 10.1) & (s_ < 10.8))
        style.arrow(c, ay - 1.45, -(s_ - 9.2), 0.40, on & (np.abs(ay - 1.45) < 0.15) & (np.abs(s_ - 9.2) < 0.25),
                    colour=style.BLACK_INK)
    # rescue arrow (yellow) on the fuselage side pointing at the canopy
    style.arrow(c, (s_ - 3.9) * np.sign(y), z - 0.30, 0.30, side & (np.abs(s_ - 3.9) < 0.20) & (np.abs(z - 0.30) < 0.18),
                colour=style.YELLOW)


def paint(maps, geo, variant="new"):
    """Style 2 (models/style.py): light cool grey with the darker grey spine and strakes; variant as paint_v1
    (new, damaged, hulk, sw, sw_damaged, hc, hc_damaged)."""
    import style
    c = style.Canvas(maps, geo)
    c.soot = np.zeros_like(c.dark)
    detail(c, variant)
    detail2(c)
    sw = variant.startswith("sw")
    s = -c.x
    # exhaust soot on the rear fuselage and the gun soot, as painted shading
    rear = np.clip((s - 13.0) / 1.2, 0, 1) * (c.obj == OBJ_FUSE)
    c.dark = np.maximum(c.dark, 0.35 * rear + 0.5 * c.soot)
    cd = camo(c) * (c.obj != OBJ_HC)
    body = c.cov & (c.paint == BODY)
    visible = body & (c.obj != OBJ_STORES)

    def extra(c, col, shade):
        sh = np.clip(shade, 0, 1.6)[..., None]
        col = np.where((c.radome > 0)[..., None], col * np.array([0.97, 0.98, 1.0], np.float32), col)
        for g, (nose, length, kind) in geo.get("stores", {}).items():
            m = c.cov & (c.obj == OBJ_STORES) & (c.group == int(g)) & (c.paint == BODY)
            if not m.any():
                continue
            u = (s - nose) / length
            if kind == "mk84":
                thermo = sw and int(g) in (16, 17)
                base = np.array((0.36, 0.33, 0.23) if thermo else (0.30, 0.31, 0.22), np.float32)
                band = (np.abs(u - 0.13) < 0.03) | (np.abs(u - 0.33) < 0.025)
                if thermo:
                    band |= (np.abs(u - 0.52) < 0.05) | (np.abs(u - 0.62) < 0.05)
                sc_ = base * (0.30 + 0.95 * sh)
                sc_ = np.where(band[..., None], np.array((0.90, 0.72, 0.12), np.float32) * (0.4 + 0.8 * sh), sc_)
            elif kind in ("aim9", "aim120"):
                sc_ = np.array((0.86, 0.86, 0.84), np.float32) * (0.35 + 0.85 * sh)
                band = (np.abs(u - 0.20) < 0.015) | (np.abs(u - 0.26) < 0.015)
                sc_ = np.where(band[..., None], np.array((0.85, 0.65, 0.12), np.float32) * (0.4 + 0.8 * sh), sc_)
            else:
                sc_ = np.array((0.40, 0.42, 0.45), np.float32) * (0.30 + 0.90 * sh)
            col = np.where(m[..., None], sc_, col)
        noz = c.cov & (c.paint == METAL) & (s > 14.1) & (np.hypot(c.y, c.z - geo["nozzle_z"]) > 0.45)
        ang = np.arctan2(c.z - geo["nozzle_z"], c.y)
        pet = np.abs(((ang / (2 * math.pi) * 16) % 1.0) - 0.5) > 0.42
        heat = np.clip((s - 14.15) / 0.8, 0, 1)[..., None]
        tint = np.array((0.45, 0.35, 0.22), np.float32) * (1 - heat) + np.array((0.26, 0.28, 0.38), np.float32) * heat
        ncol = np.where(pet[..., None], tint * (0.35 + 0.9 * sh) * 0.4, tint * (0.35 + 0.9 * sh))
        col = np.where(noz[..., None], ncol, col)
        gl = c.cov & (c.paint == GLASS)
        # smoky gold glass, dark, with one bold comic glint across the front of the bubble
        gcol = np.array((0.22, 0.19, 0.10), np.float32) * (0.40 + 0.70 * sh)
        glint = (np.abs(s - 4.35 + 0.35 * c.y) < 0.10) & (c.nz > 0.35)
        gcol = np.where(glint[..., None], np.array((0.80, 0.78, 0.66), np.float32), gcol)
        seat = (np.hypot((s - 5.25) / 0.22, c.y / 0.17) < 1) | (np.hypot((s - 4.95) / 0.13, c.y / 0.12) < 1)
        gcol = np.where((seat & (c.nz > 0.3))[..., None], gcol * 0.40, gcol)
        frame = (np.abs(s - 6.25) < 0.06) | (c.z < 0.66)
        gcol = np.where(frame[..., None], np.array((0.08, 0.08, 0.09), np.float32) * (0.5 + 0.6 * sh), gcol)
        col = np.where(gl[..., None], gcol, col)
        li = c.cov & (c.paint == LIGHT)
        lcol = np.where((c.y > 0)[..., None], np.array((0.80, 0.12, 0.08), np.float32),
                        np.array((0.15, 0.70, 0.20), np.float32))
        col = np.where(li[..., None], lcol * (0.6 + 0.4 * np.clip(sh, 0, 1)), col)
        sl = c.slime[..., None]
        return col * (1 - 0.6 * sl) + np.array((0.62, 0.78, 0.52), np.float32) * 0.6 * sl

    layers = [("air_grey", 1 - cd), ("air_dark", cd)]
    return style.compose(c, variant if not sw else variant.replace("sw_", "").replace("sw", "new"),
                         layers=layers, body_paints=(BODY,), visible=visible, extra=extra,
                         other={METAL: (0.34, 0.33, 0.32), GRILLE: (0.30, 0.30, 0.30)},
                         ink_rgb=(0.10, 0.11, 0.12))

if __name__ == "__main__":
    # python f16_paint.py <bake.npz> <outdir> [variants]: paints from saved bakes (for tuning, needs Pillow)
    import json, os, sys
    from PIL import Image
    z = np.load(sys.argv[1])
    maps = {k: z[k] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc", "sw"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
