"""China paint for the realism units, on top of style.py ("style 2"): the look of EA's own China vehicles.

Measured on EA's China unit textures (nvovrlrd, nvbtmstr, nvdragon, nvgatttank, nvinferno, nvnukecn, nvloutpost,
nvbanshee, nvtcrawler, nvsupplytk: 256 x 256 hand-painted atlases; texels with luminance > 0.04, i.e. the painted
part), see tools/realism/china-style.md:

    luminance 10/25/50/75/90 %   0.15 0.28 0.47 0.70 0.91   (style 2's pla_green gave the same tanks ~0.19-0.51,
                                                             its upper half flat: a pale, even sage)
    tones (dark / mid / light)   (0.17, 0.17, 0.10)  (0.48, 0.50, 0.35)  (0.87, 0.88, 0.75)
    hue                          r : g : b = 1 : 1.03 : 0.74 in the mid tones: a GREEN olive (ours was 1 : 0.96 :
                                 0.70, a khaki), highlights a pale mint ivory, shadows a near-black olive
    local contrast               mean |lum - blur3px(lum)| 0.13-0.17 (ours 0.07-0.08): every panel is shaded on its
                                 own ("pillow" panels: a light middle that falls off into a dark olive rim at each
                                 seam), with a light bevel on the lit edge, black slots and grilles and dark green
                                 grime smudges and runs on the sides
    decals                       plain red stars (no rim) on light panels, a few black/yellow hazard stripes, black
                                 slots; team colour on separate HOUSECOLOR meshes (EA's Housecolor2.tga: light grey)

So this module keeps style 2's whole pipeline (bakes, tone targets per face direction, decals, damage, team colour)
and changes four things for the China units:
    * the scheme pla_ea: EA's green olive ramp, and tone targets lighter on the sides (EA's China sides are not the
      USA originals' dark khaki: their light middles reach 0.7-0.9)
    * shade(): style.shade with more grime, plus PANEL shading (light centres, dark rims along every seam, slot and
      hard edge; radius PANEL_M metres) and a stronger lit-edge bevel
    * grime runs: dark green streaks down the vertical faces (EA's smudges), not brown
    * dust: a greenish grey-khaki, not the USA's sand

USE (a China unit's paint module):

    import china_style
    def paint(maps, geo, variant="new"):
        c = Canvas(maps, geo)            # style.Canvas
        detail(c)                        # the unit's seams, bolts, decals (style.* helpers, china_style.star)
        return china_style.compose(c, variant)                 # plain PLA green, as EA's China vehicles
        # artillery / recon: china_style.compose(c, variant, blotch=0.22)   dark green blotches (EA's grime), no sand
        # own paint classes: china_style.compose(c, variant, extra=fn)     (as style.compose)

The knobs (PANEL_M, PANEL_DARK, PANEL_LIFT, EDGE_LIFT, GRIME, RUNS) are the China look: change them here, not per
unit. Units that don't import this module paint exactly as before (style.compose's defaults).
"""
import copy
import numpy as np

import style
from style import _vnoise, _erode, LUM

# ------------------------------------------------------------------------------------------- knobs
PANEL_M = 0.35        # panel shading radius (metres): how far the dark rim reaches into a panel from its seam
PANEL_DARK = 0.55     # darkening right at a seam / hard edge (fraction of the value)
PANEL_LIFT = 0.15     # lift of a panel's middle
EDGE_LIFT = 0.60      # extra light bevel on lit convex edges (on top of style.EDGE_HI)
GRIME = 0.55          # style.shade's grime (style 2 uses 0.25)
RUNS = 0.30           # dark green grime runs down the vertical faces
MOTTLE = 0.72         # EA's soft dark green smudges over the whole unit (their "dirty" look; 0 = none)
MOTTLE_M = 0.8        # smudge size (metres, roughly)
MOTTLE_LIGHT = 0.25   # the pale patches between the smudges
DUST_RGB = (0.56, 0.55, 0.44)
WEATHER_GRIME = (0.13, 0.15, 0.09)   # weather.py grime_rgb, olive
WEATHER_DUST = (0.58, 0.57, 0.43)    # weather.py dust_rgb, olive
VALUE = 0.78          # the body paint's brightness after the tone match (the match fixes luminance, so a darker ramp
                      # alone changes nothing; in game our models read lighter than EA's at the same texture values)
SATURATION = 1.10     # the body paint's colourfulness around its luminance
BEVEL = 0.80          # EA's white panel bevels: lit convex edges blend this far towards BEVEL_RGB
BEVEL_RGB = (0.90, 0.93, 0.84)       # a pale mint white (EA's highlights)
GUN_RGB = (0.60, 0.62, 0.58)         # EA's grey gun barrels (compose(..., grey=mask)), lit like the body

# EA's China olive: shadow near-black olive, mid green olive (1 : 1.03 : 0.74), light pale mint ivory
# (EA tune, Dec 11: greener, darker and more saturated than EA's texture numbers, because the game's sun and ambient
# wash the colours out: in game the first version read as a pale khaki green next to EA's own units)
style.scheme("pla_ea", [(0.04, 0.06, 0.02), (0.10, 0.14, 0.06), (0.18, 0.25, 0.10), (0.28, 0.37, 0.17),
                        (0.40, 0.50, 0.26), (0.54, 0.64, 0.38), (0.68, 0.76, 0.52)],
             top_q=[0.13, 0.21, 0.30, 0.40, 0.52], side_q=[0.07, 0.14, 0.23, 0.34, 0.47])
# the blotch tone (artillery, recon): the same green, darker
style.scheme("pla_ea_dark", [(0.04, 0.05, 0.02), (0.09, 0.12, 0.05), (0.17, 0.22, 0.10), (0.27, 0.34, 0.16),
                             (0.39, 0.47, 0.26), (0.54, 0.62, 0.40), (0.66, 0.72, 0.52)],
             top_q=[0.26, 0.38, 0.50, 0.60, 0.66], side_q=[0.09, 0.16, 0.26, 0.38, 0.50])

RED = (0.72, 0.08, 0.05)          # EA's star red, a little cleaner than style.RED
YELLOW = style.YELLOW
BLACK_INK = style.BLACK_INK
WHITE = style.WHITE


# ------------------------------------------------------------------------------------------- helpers
def _box(a, r):
    """Separable box blur of radius r texels (twice = a soft tent), edges clamped."""
    if r < 1:
        return a
    out = a.astype(np.float32)
    for _ in range(2):
        for ax in (0, 1):
            p = np.pad(out, [(r + 1, r) if i == ax else (0, 0) for i in range(2)], mode="edge")
            cs = np.cumsum(p, axis=ax, dtype=np.float64)
            hi = np.take(cs, np.arange(2 * r + 1, cs.shape[ax]), axis=ax)
            lo = np.take(cs, np.arange(0, cs.shape[ax] - 2 * r - 1), axis=ax)
            out = ((hi - lo) / (2 * r + 1)).astype(np.float32)
    return out


def panel_rims(c):
    """0..1: closeness to the nearest seam, slot or hard edge (1 on it, 0 in a panel's middle), inside each atlas
    island (the blur is normalised by the island's coverage, so islands don't bleed into each other)."""
    cov = c.cov.astype(np.float32)
    rpx = max(1, int(round(1.6 * c.cov.shape[0] / 2048)))
    border = c.cov & ~_erode(c.cov, rpx) & (c.edge > 0.20)
    lines = np.clip((c.dark - 0.25) / 0.5, 0, 1)
    hard = np.clip((c.edge - 0.30) / 0.4, 0, 1)
    e = np.maximum(np.maximum(lines, hard), border.astype(np.float32)) * cov
    r = max(2, int(round(PANEL_M / max(c.px, 1e-4) / 2)))
    num = _box(e, r)
    den = np.maximum(_box(cov, r), 1e-3)
    return np.clip(num / den * 2.2, 0, 1) * cov


def shade(c):
    """style.shade with the China look: more grime, panel shading, a stronger lit bevel and dark green runs."""
    s = style.shade(c, grime=GRIME)
    if MOTTLE > 0:
        f = 1.0 / MOTTLE_M
        w1 = _vnoise(c.x + 7.1, c.y - 2.3, c.z, f * 0.6, 2, seed=31) - 0.5
        w2 = _vnoise(c.x - 4.2, c.y + 5.5, c.z, f * 0.6, 2, seed=32) - 0.5
        n = _vnoise(c.x + 0.8 * MOTTLE_M * w1, c.y + 0.8 * MOTTLE_M * w2, c.z, f, 3, seed=33)
        dark = np.clip((n - 0.50) / 0.14, 0, 1)
        dark = dark * dark * (3 - 2 * dark)
        pale = np.clip((0.40 - n) / 0.12, 0, 1)
        s = s * (1 - MOTTLE * dark) * (1 + MOTTLE_LIGHT * pale)
    rim = panel_rims(c)
    c.panel_rim = rim
    s = s * (1 - PANEL_DARK * rim ** 1.3) * (1 + PANEL_LIFT * (1 - rim))
    lit = np.clip(getattr(c, "light_sym", c.light) * 1.4, 0, 1)
    s = s * (1 + EDGE_LIFT * c.edge * lit)
    # runs: vertical streaks from 3D noise stretched along z, on the vertical faces, stronger lower down
    if RUNS > 0:
        n = _vnoise(c.x, c.y, c.z, 5.0, 2, seed=17, sz=0.15)
        runs = np.clip((n - 0.60) / 0.12, 0, 1) * getattr(c, "vert", 1.0)
        low = np.clip(1.2 - c.hz / 2.5, 0.3, 1.0)
        s = s * (1 - RUNS * runs * low)
    return s


def bevels(c, col, s, grey=None):
    """EA's look on top of the body paint: white bevels on the lit convex edges, grey gun barrels (grey: a mask)."""
    lit = np.clip(getattr(c, "light_sym", c.light) * 1.3, 0, 1)
    sh = np.clip(s, 0, 1.6)[..., None]
    body = c.cov & np.isin(c.paint, [style.BODY, style.TARP])
    if VALUE != 1.0 or SATURATION != 1.0:
        l = (col @ np.array(LUM, np.float32))[..., None]
        adj = np.clip((l + (col - l) * SATURATION) * VALUE, 0, 1)
        col = np.where(body[..., None], adj, col)
    if grey is not None:
        g = (grey & c.cov)[..., None]
        col = np.where(g, np.array(GUN_RGB, np.float32) * (0.30 + 0.80 * sh), col)
    if BEVEL > 0:
        if grey is not None:
            body = body | (grey & c.cov)
        k = BEVEL * np.clip((c.edge - 0.15) / 0.30, 0, 1) * lit * body
        col = col * (1 - k[..., None]) + np.array(BEVEL_RGB, np.float32) * (0.55 + 0.45 * np.clip(sh, 0, 1)) * k[..., None]
    return col


def compose(c, variant="new", blotch=0.0, extra=None, grey=None, **kw):
    """style.compose with the China look. blotch: share of darker green blotches (artillery / recon units; EA's China
    units have no sand or brown camouflage). grey: mask of the gun barrels (EA paints them grey)."""
    own = extra

    def extra(c_, col, s):
        col = bevels(c_, col, s, grey)
        return own(c_, col, s) if own is not None else col

    if blotch > 0:
        wb, wd = style.camo_weights(c, [blotch], scale=0.45, soft=0.02)
        layers = [("pla_ea", wb), ("pla_ea_dark", wd)]
    else:
        layers = [("pla_ea", None)]
    w = kw.get("weather")
    if w is not None:
        # the weathering standard in olive tones: its brown grime and dust would turn EA's green to khaki
        w = copy.copy(w)
        w.grime_rgb, w.dust_rgb = WEATHER_GRIME, WEATHER_DUST
        kw["weather"] = w
    return style.compose(c, variant, layers=layers, extra=extra, shade_fn=shade, dust_rgb=DUST_RGB, **kw)


def star(c, u, v, R, where, colour=RED, rim=None):
    """EA's China star: plain red, five points, one up; rim=None (EA's have none) or a colour for a thin rim."""
    if rim is not None:
        c.decal(where & style.star_mask(u, v, R * 1.14, inner=0.42), rim)
    c.decal(where & style.star_mask(u, v, R), colour)


def stats(img, cov):
    """Luminance quantiles (10/25/50/75/90 %) and mid-tone r:g:b of a painted atlas (for comparing with EA's)."""
    rgb = img[cov]
    lum = rgb @ LUM
    q = np.quantile(lum, [0.1, 0.25, 0.5, 0.75, 0.9])
    mid = rgb[(lum > q[1]) & (lum < q[3])].mean(0)
    return q, mid


WHEEL_RIM = (0.86, 0.84, 0.72)    # EA's China road wheels: a bright cream rim band and hub cap around a dark ring
WHEEL_RING = (0.13, 0.14, 0.09)


def wheels(c, disc, best, rad):
    """EA's road-wheel look on the wheel discs a unit's detail() found: disc = the discs' texels, best = distance to
    the nearest wheel centre (metres), rad = that wheel's radius (scalar or array). A cream band at 56-88 % of the
    radius, a dark ring at 32-50 %, a cream hub cap inside 22 %."""
    r = best / np.maximum(rad, 1e-3)
    c.decal(disc & (r > 0.56) & (r < 0.88), WHEEL_RIM)
    c.decal(disc & (r > 0.32) & (r < 0.50), WHEEL_RING)
    c.decal(disc & (r < 0.22), WHEEL_RIM)
