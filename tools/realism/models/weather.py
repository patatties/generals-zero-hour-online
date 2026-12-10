r"""Weathering pass for every realism unit: the depth and wear of Zero Hour's own painted textures (pure numpy).

The owner (after the Abrams v4 and the Leopard 2): the models are good, "but Generals' own models have more depth,
weathering". This module adds that, in the originals' painted style (soft painted shapes, not photo noise), on top of
any unit's paint. It needs nothing but the unit's canvas (abrams_paint.Canvas / style.Canvas: the Blender bakes of
the real geometry, rmlib.bake: 'ao' = ambient occlusion over 1.2 m, 'aoshort' = over 0.22 m, 'light' = sun with cast
shadows, 'mask' G = convex edges, the object-space noises, position and normal per texel) and the unit's drawn lines
(c.dark: seams, bolts, slots).

What EA's textures do (measured through their W3D UVs and face normals: avpaladin, avleopard, avtomahawk, avhummer,
uvscorpion; tools\realism\README.md "Weathering" has the table), and what each layer here does about it:
    depth   recesses, gaps and lines go nearly black: 2 % of the texels are below 0.05 x their surroundings' mean
            (ours were 0.08-0.15). -> AO from the bakes, warm (olive-brown) not grey, deeper in corners; the drawn
            lines darker, with a soft grime halo (panels darker at their edges, lighter in the middle)
    edges   lit edges at ~2 x their surroundings (95-98 %: 1.8-2.1; ours 1.4-1.7) -> a light bevel on convex edges
            facing up / the light, and dark chips on the edges (primer showing through)
    mottle  cloudy grime inside the panels, band-pass amplitude 0.07-0.08 (ours 0.026) -> soft dirt clouds from 3D
            noise, darker and browner where dirty
    colour  hue variation over the tops 0.19-0.38 (ours 0.08) -> each face orientation / part / group a slightly
            different tone, a slow warm-cool drift, sun-faded (lighter, greyer) tops
    dirt    dust and earth low on the hull, skirts and running gear; grime in concave corners; dark oil / rust
            streaks running down from bolts, hatches, grilles and deck edges (traced down the real surfaces in a
            voxel grid, so a streak starts under the thing it comes from and stops where the surface ends)
    light   (v2) most of the originals' depth is painted light: bright tops, sides much darker and ~1.8 x lighter
            in their upper third than near the ground, undersides dark -> a value split by face orientation and height
    outline (v2) dark lines along every edge and panel break, 2-4 texels at 2048 -> face-group / part borders and the
            drawn seams widened, so they read at RTS distance
    damage  EA's damaged textures keep the paint's colour (mean 0.72 x, saturation 0.84 x of the intact one; hulk
            0.52 x and 0.74 x) and put black soot blotches on it, ringed by a light blistered rim and a rust band.
            damage() does that (style.damage made it grey).

USE (a unit's paint module):
    import weather
    W = weather.Weather(dust_rgb=(0.58, 0.49, 0.36))      # the standard, with the unit's own dust colour
    # style 2 units: style.compose(c, variant, layers=..., weather=W)   (compose calls apply() and damage())
    # own compose (style 1, e.g. leopard2_paint): after the paint, decals and markings, before outlines:
    col = weather.apply(c, col, variant, W)
    if variant in ("damaged", "hulk", "hc_damaged"):
        col = weather.damage(c, col, variant, W)
Knobs: every layer has a strength (1.0 = the standard measured against EA; 0 = off) and the colours; Weather.hc is how
much of it the HOUSECOLOR textures get (they must stay clean enough for the team colour to read).
    python weather.py <bake.npz> <paint module> <outdir> [variants]    paints a unit's texture from saved bakes
"""
import numpy as np

from abrams_paint import _vnoise

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
LUM = np.array([0.299, 0.587, 0.114], np.float32)


class Weather:
    """The weathering standard. Strengths are multipliers on the measured defaults (0 switches a layer off)."""

    def __init__(self, **kw):
        # strengths
        self.depth = 1.0         # AO in recesses and under overhangs
        self.lines = 1.0         # drawn lines darker, grime halo along them
        self.edges = 1.0         # light bevel on convex edges
        self.chips = 1.0         # chipped paint on edges
        self.mottle = 1.0        # cloudy grime inside the panels
        self.vary = 1.0          # tone per face orientation / part, warm-cool drift
        self.fade = 1.0          # sun-faded tops
        self.grime = 1.0         # grime in concave corners
        self.streaks = 1.0       # oil / rust streaks running down
        self.dust = 1.0          # dust and earth low down and settled on top faces
        self.light = 1.0         # painted light: bright tops, sides darker towards the ground, dark undersides
        self.outline = 1.0       # dark outline lines along every face-group border and the drawn seams, 2-4 px wide
        self.hc = 0.35           # share of all this on the HOUSECOLOR textures
        self.keep = True         # keep the paint's median value on tops and sides (weathering adds contrast, not dark)
        # sizes (metres)
        self.dust_height = 1.0   # dust fades out at this height above the ground
        self.streak_len = 0.55   # a streak's length (where it is down to 1/e)
        # colours
        self.ao_rgb = (0.80, 0.72, 0.55)       # what the AO multiplies with at full shadow (warm: olive-brown)
        self.grime_rgb = (0.20, 0.17, 0.12)    # grime, line halo, mottle
        self.streak_rgb = (0.16, 0.13, 0.10)   # oil / soot streaks
        self.rust_rgb = (0.40, 0.22, 0.10)     # rust streaks
        self.dust_rgb = (0.66, 0.58, 0.45)     # dust and dried earth
        self.chip_rgb = (0.17, 0.15, 0.12)     # primer / bare metal in the chips
        self.edge_rgb = (1.00, 0.97, 0.88)     # the edge highlight's colour
        self.soot_rgb = (0.045, 0.04, 0.035)   # damage
        self.blister_rgb = (0.92, 0.84, 0.62)  # the light rim round a burn
        self.burn_rust_rgb = (0.52, 0.28, 0.09)
        for k, v in kw.items():
            if not hasattr(self, k):
                raise AttributeError(f"Weather has no knob {k!r}")
            setattr(self, k, v)

    def scaled(self, k):
        """A copy with every strength times k (the HOUSECOLOR textures)."""
        w = Weather(**self.__dict__)
        for a in ("depth", "lines", "edges", "chips", "mottle", "vary", "fade", "grime", "streaks", "dust", "light",
                  "outline"):
            setattr(w, a, getattr(w, a) * k)
        return w


STANDARD = Weather()


# ------------------------------------------------------------------------------------------- helpers
def _box(a, r):
    """Box sum of a over (2r+1)^2 (integral image)."""
    p = np.pad(a.astype(np.float64), ((r + 1, r), (r + 1, r)))
    s = p.cumsum(0).cumsum(1)
    return s[2 * r + 1:, 2 * r + 1:] - s[:-2 * r - 1, 2 * r + 1:] - s[2 * r + 1:, :-2 * r - 1] + s[:-2 * r - 1, :-2 * r - 1]


def blur(img, mask, r):
    """Blur over the mask only (normalised box blur, two passes ~ a soft tent), radius r texels."""
    r = max(1, int(round(r)))
    w = mask.astype(np.float32)
    out = img.astype(np.float32)
    for rr in (r, max(1, r // 2)):
        out = (_box(out * w, rr) / np.maximum(_box(w, rr), 1e-6)).astype(np.float32)
    return np.where(mask, out, 0).astype(np.float32)


def _smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _hash(*ints):
    n = np.zeros(np.broadcast(*ints).shape, np.int64)
    for i, a in enumerate(ints):
        n = n ^ (np.asarray(a, np.int64) * (73856093, 19349663, 83492791, 2654435761)[i % 4])
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def down_trace(c, src, length, vs=0.03, sel=None):
    """Runs a source map down the model's real surfaces: every texel gets the strongest source above it on a surface
    that runs on (within one voxel sideways per voxel down, so sloped faces carry it too), fading with exp(-d/length).
    A voxel grid in model space (vs metres), so it crosses atlas seams and parts; air breaks the run."""
    sel = c.cov if sel is None else sel
    P = np.stack([c.x[sel], c.y[sel], c.z[sel]], -1)
    if len(P) == 0:
        return np.zeros(c.cov.shape, np.float32)
    lo = P.min(0) - vs
    idx = np.floor((P - lo) / vs).astype(np.int64)
    n = idx.max(0) + 2
    occ = np.zeros(n, bool)
    occ[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    g = np.zeros(n, np.float32)
    np.maximum.at(g, (idx[:, 0], idx[:, 1], idx[:, 2]), src[sel].astype(np.float32))
    decay = float(np.exp(-vs / max(length, 1e-3)))
    run = np.zeros(n[:2], np.float32)
    for k in range(n[2] - 1, -1, -1):
        # carried from the slice above, spread one voxel sideways (sloped faces), only where there is surface
        sp = run.copy()
        sp[1:] = np.maximum(sp[1:], run[:-1]); sp[:-1] = np.maximum(sp[:-1], run[1:])
        s2 = sp.copy()
        s2[:, 1:] = np.maximum(s2[:, 1:], sp[:, :-1]); s2[:, :-1] = np.maximum(s2[:, :-1], sp[:, 1:])
        run = np.where(occ[:, :, k], np.maximum(g[:, :, k], s2 * decay), 0.0).astype(np.float32)
        g[:, :, k] = run
    out = np.zeros(c.cov.shape, np.float32)
    out[sel] = g[idx[:, 0], idx[:, 1], idx[:, 2]]
    return out


# ------------------------------------------------------------------------------------------- the maps
_CACHE = {}


def maps(c, w=STANDARD):
    """The weathering masks of a canvas (they don't depend on the variant: cached per geo / canvas size)."""
    key = (id(c.geo), c.cov.shape, round(float(c.dark.sum()), 1), w.streak_len)
    if key in _CACHE:
        return _CACHE[key]
    cov = c.cov
    px = c.px                                       # metres per texel
    body = cov & np.isin(c.paint, [BODY, TARP])
    vert = np.clip(1 - np.abs(c.nz) * 1.4, 0, 1)
    up = np.clip((c.nz - 0.55) / 0.35, 0, 1)
    m = {}
    # depth: AO over 1.2 m (overhangs, the hull under the turret, between wheels) and 0.22 m (corners, gaps)
    ao = np.clip(c.ao, 0, 1)
    aos = np.clip(c.aos, 0, 1)
    # (the paint's own light already has the long AO: this deepens mostly the short range, the corners and gaps)
    occl = (0.62 + 0.38 * ao ** 1.2) * (0.30 + 0.70 * aos ** 1.8)
    ref = np.percentile(occl[body], 80) if body.any() else 1.0
    m["occl"] = np.clip(occl / max(ref, 1e-3), 0, 1)
    # concave corners (short AO low, not on convex edges)
    m["corner"] = _smooth((0.80 - aos) / 0.40) * (1 - np.clip(c.edge * 2, 0, 1))
    # the drawn lines and a halo of grime along them (~6 cm: the originals' panels darken towards their seams)
    lines = np.clip(c.dark, 0, 1)
    halo = blur(lines, cov, 0.06 / px)
    m["halo"] = np.clip(halo * 2.2 - lines, 0, 1)
    # ... and a wide one (~18 cm): panels darken towards their seams, lighter in the middle
    wide = blur(lines, cov, 0.18 / px)
    m["vignette"] = np.clip(wide * 3.0, 0, 1) * (1 - np.clip(lines * 2, 0, 1))
    # cloudy grime: two scales of the baked object-space noise plus 3D value noise (soft blotches 0.2 - 1 m)
    cloud = 0.30 * c.nm + 0.15 * c.nb + 0.30 * _vnoise(c.x, c.y, c.z, 3.5, 2, seed=71) + 0.25 * c.nf
    cloud = cloud - np.median(cloud[body]) if body.any() else cloud - 0.5
    m["cloud"] = np.clip(cloud / 0.10, -1, 1)
    # face tone: per part, face group and face orientation (8 directions around + up / down)
    az = np.floor((np.arctan2(c.ny, c.nx) + np.pi) / (np.pi / 4) + 0.5).astype(np.int64) % 8
    ori = np.where(c.nz > 0.6, 8, np.where(c.nz < -0.6, 9, az))
    m["tone"] = _hash(c.obj, c.group, ori, 7) - 0.5
    m["tone2"] = _hash(c.obj, c.group, ori, 13) - 0.5
    # streaks: sources = bolts, seams and slots on vertical faces, grilles / hatches, the lips of top faces;
    # only some of them run (the baked vertical-streak noise picks which), traced down the surfaces
    lip = (c.nz > 0.5) & (np.clip(c.edge, 0, 1) > 0.12)
    gate = _smooth((c.streak - 0.42) / 0.22)
    src = np.maximum.reduce([0.75 * lines * vert, 0.9 * (c.paint == GRILLE) * 1.0, 0.8 * lip * 1.0]) * gate
    src = np.where(body | (c.paint == GRILLE) | (c.paint == METAL), src, 0)
    run = down_trace(c, src, w.streak_len)
    stripes = _smooth((c.streak - 0.38) / 0.30)
    m["streak"] = np.clip(run * (0.30 + 0.70 * stripes), 0, 1) * np.clip(vert + 0.3 * (c.nz < -0.3), 0, 1)
    m["rusty"] = _smooth((_vnoise(c.x, c.y, c.z, 1.5, 2, seed=73) - 0.55) / 0.12)
    # dust: low on the hull, skirts and running gear, a ragged top line; settled on top faces in the corners
    hz = np.clip(c.hz / max(w.dust_height, 0.1), 0, 2)
    ragged = 0.75 + 0.5 * c.nb + 0.25 * (c.streak - 0.5)
    low = np.clip(1 - hz * (1.25 - 0.35 * ragged), 0, 1) ** 1.3
    settled = up * _smooth((0.85 - aos) / 0.35) * (0.5 + 0.5 * c.nm)
    m["dust"] = np.clip(0.80 * low + 0.55 * settled, 0, 1)
    # edges: convex edges (the bake's bevel mask); chips: some of them, in small clusters
    e = np.clip(c.edge * 1.6, 0, 1)
    m["edge"] = e
    clus = _smooth((c.nf - 0.58) / 0.10) * _smooth((c.speck - 0.35) / 0.25)
    m["chip"] = np.clip(e * clus * 1.5, 0, 1) * (body | (c.paint == TARP))
    # painted light (EA's value structure): tops lit, sides falling off towards the ground (the originals' sides are
    # ~1.8 x lighter in their upper third than in the lower), faces turned down and the hull's underside dark
    H = max(float(np.percentile(c.hz[body], 97)), 0.5) if body.any() else 2.0
    hn = np.clip(c.hz / H, 0, 1)
    wu = _smooth((c.nz - 0.25) / 0.50)
    wd = _smooth((-c.nz - 0.15) / 0.45)
    wv = np.clip(1 - wu - wd, 0, 1)
    lit = np.clip(getattr(c, "light_sym", c.light), 0, 1)
    lref = float(np.median(lit[body])) if body.any() else 0.5
    sun = np.clip(lit / max(lref, 1e-3), 0.4, 1.5)
    side = 0.92 * (0.36 + 0.84 * hn ** 0.8) * (0.75 + 0.25 * sun)
    top = 1.0 + 0.10 * (sun - 1)
    pl = wu * top + wv * side + wd * (0.30 + 0.20 * hn)
    m["plight"] = np.clip(pl, 0.2, 1.3)
    # outlines: the borders of the face groups / parts / atlas islands (every edge and panel break of the model)
    # and the drawn seams widened to 2-4 texels at 2048 (they must read at RTS distance)
    g = c.group * 4096 + c.obj
    edge_px = np.zeros(cov.shape, bool)
    for dy, dx in ((0, 1), (1, 0)):
        a, b = g[: g.shape[0] - dy, : g.shape[1] - dx], g[dy:, dx:]
        ca, cb = cov[: g.shape[0] - dy, : g.shape[1] - dx], cov[dy:, dx:]
        d = (a != b) | (ca != cb)
        edge_px[: g.shape[0] - dy, : g.shape[1] - dx] |= d
        edge_px[dy:, dx:] |= d
    r = max(1, int(round(cov.shape[0] / 2048)))                 # 1 texel each side of the border at 2048
    ob = np.clip(_box(edge_px.astype(np.float32), r) / (2 * r + 1) ** 2 * 2.6, 0, 1) * cov
    sw = np.clip(_box(lines, r) / (2 * r + 1) ** 2 * 2.6, 0, 1)
    m["outline"] = np.clip(np.maximum(ob * 0.85, sw), 0, 1) * cov
    m["vert"], m["up"] = vert, up
    _CACHE.clear()
    _CACHE[key] = m
    return m


# ------------------------------------------------------------------------------------------- apply
def apply(c, col, variant="new", w=None, s=None):
    """Weathers a unit's painted colour (HxWx3, after the paint, its extras and decals; before outlines and damage).
    variant 'hc*' gets w.hc of it. s (the unit's lightness before tone matching) is not needed; kept for symmetry."""
    w = STANDARD if w is None else w
    if variant.startswith("hc"):
        w = w.scaled(w.hc)
    m = maps(c, w)
    cov = c.cov
    col = col.astype(np.float32).copy()
    painted = cov & np.isin(c.paint, [BODY, TARP])
    soft = cov & ~np.isin(c.paint, [GLASS, LIGHT])        # what dirt sticks to
    lit = np.clip(getattr(c, "light_sym", c.light), 0, 1)
    P = painted[..., None].astype(np.float32)
    S = soft[..., None].astype(np.float32)
    rgb = lambda t: np.array(t, np.float32)

    # the paint's brightness before (the weathering moves values apart, not the unit's overall value)
    seen = painted & (c.ao > 0.12) & (c.hz > 0.25)
    up = np.clip((c.nz - 0.35) / 0.40, 0, 1)
    tops, sides = seen & (c.nz > 0.75), seen & (np.abs(c.nz) < 0.35)
    L0 = col @ LUM
    med0 = [np.median(L0[t]) if t.sum() > 64 else None for t in (tops, sides)]

    # colour: tone per face / part, a slow warm-cool drift, sun-faded tops
    if w.vary:
        k = 1 + w.vary * (0.12 * m["tone"][..., None] + 0.12 * m["tone2"][..., None] * rgb((1.0, 0.15, -1.1)))
        drift = 1 + 0.10 * w.vary * (c.nb[..., None] - 0.5) * rgb((1.0, 0.25, -1.2))
        col = col * (1 - P) + col * k * drift * P
    if w.fade:
        g = (col @ LUM)[..., None]
        faded = (col * 0.60 + g * 0.40) * 1.03 + 0.01
        f = (0.22 * w.fade * m["up"] * (0.75 + 0.25 * c.nm))[..., None] * P
        col = col * (1 - f) + faded * f

    # mottle: soft dirt clouds (darker, browner) and lighter clean patches
    if w.mottle:
        cl = m["cloud"][..., None]
        dirty = np.clip(cl, 0, 1) * 0.60 * w.mottle
        clean = np.clip(-cl, 0, 1) * 0.20 * w.mottle
        col = col * (1 - dirty * S) + (col * 0.40 + rgb(w.grime_rgb) * 1.25) * 0.80 * dirty * S
        col = col * (1 + 0.5 * clean * P)

    # painted light: the value split of the originals (tops / sides / undersides), on the paint and the dirt
    if w.light:
        pl = m["plight"][..., None]
        f = 1 + (pl - 1) * min(w.light, 1.5)
        col = col * np.where(soft[..., None], f, 1.0)

    # depth: warm AO, line darkening and the grime halo along the lines, grime in the corners
    if w.depth:
        o = m["occl"][..., None]
        tint = rgb(w.ao_rgb)
        dk = np.clip(o, 0, 1) ** (1.3 * min(w.depth, 2.0))
        col = col * np.clip(dk * (tint + (1 - tint) * dk), 0, 1.2)
    if w.lines:
        vg = m["vignette"][..., None] * 0.22 * w.lines * S
        col = col * (1 - vg) + rgb(w.grime_rgb) * 1.4 * vg * col.mean(-1, keepdims=True) / 0.5
        h = m["halo"][..., None] * 0.60 * w.lines
        col = col * (1 - h) + rgb(w.grime_rgb) * h * (0.6 + 0.4 * col.mean(-1, keepdims=True))
        col = col * (1 - min(0.92 * w.lines, 0.97) * np.clip(c.dark, 0, 1)[..., None])
    if w.grime:
        gk = (m["corner"] * (0.55 + 0.45 * c.nf) * 0.60 * w.grime)[..., None] * S
        col = col * (1 - gk) + rgb(w.grime_rgb) * gk

    # streaks running down: dark oil / soot, here and there rust
    if w.streaks:
        st = np.clip(m["streak"] * 1.00 * w.streaks, 0, 0.85)[..., None] * S
        rr = m["rusty"][..., None]
        sc = rgb(w.streak_rgb) * (1 - rr) + rgb(w.rust_rgb) * rr
        col = col * (1 - st) + sc * (0.7 + 0.5 * col) * st

    # dust and dried earth: low down and settled in the corners of top faces
    if w.dust:
        d = np.clip(m["dust"] * 1.00 * w.dust, 0, 0.85)
        d = np.where(c.paint == GLASS, d * 0.25, np.where(c.paint == LIGHT, d * 0.4, d))[..., None] * (cov[..., None])
        col = col * (1 - d) + rgb(w.dust_rgb) * (0.55 + 0.45 * lit[..., None]) * d

    # keep the paint's brightness: tops and sides back to their median value (a gain, so the contrast stays)
    if w.keep:
        L1 = col @ LUM
        gains = [(m0 / max(np.median(L1[t]), 1e-3)) if m0 is not None else 1.0 for m0, t in zip(med0, (tops, sides))]
        gains = [min(gains[0], 1.30), min(gains[1], 1.45)]
        if w.light:          # the painted light sets the sides' value: one gain (the tops') for everything
            gains[1] = gains[0]
        gain = np.clip(up * gains[0] + (1 - up) * gains[1], 0.8, 1.6)[..., None]
        col = col * np.where(painted[..., None], gain, 1.0)
        # no clipped (whitened) highlights: a channel past 0.97 pulls the texel down, so the hue stays
        col = col * np.minimum(1.0, 0.97 / np.maximum(col.max(-1, keepdims=True), 1e-3))

    # edges: a light bevel where a convex edge faces up or the light; chips (primer) on some of them
    if w.edges:
        e = (m["edge"] * np.clip(0.40 + 0.60 * np.clip(c.nz + 0.6, 0, 1), 0, 1) * (0.55 + 0.45 * lit)
             * 0.85 * w.edges)[..., None] * P
        hi = np.minimum(rgb(w.edge_rgb) * np.maximum(col.max(-1, keepdims=True) * 1.6, 0.80), 0.97)
        col = col + (hi - col) * np.clip(e * (1 - 0.6 * up[..., None]), 0, 0.9)
    if w.lines:
        # the lit lip beside each drawn line (c.lite: seams, bolts, rims): embossed, as the originals paint it
        lp = np.clip(c.lite * 1.8 * w.lines, 0, 0.85)[..., None] * P
        hi = np.minimum(rgb(w.edge_rgb) * np.maximum(col.max(-1, keepdims=True) * 1.5, 0.75), 0.97)
        col = col + (hi - col) * lp
    if w.chips:
        ch = np.clip(m["chip"] * w.chips, 0, 1)[..., None] * 0.85
        col = col * (1 - ch) + rgb(w.chip_rgb) * ch
    if w.outline:
        ol = np.clip(m["outline"] * 0.88 * w.outline, 0, 0.92)[..., None] * S
        col = col * (1 - ol) + rgb(w.chip_rgb) * 0.45 * ol
    return np.clip(col, 0, 1)


# ------------------------------------------------------------------------------------------- damage
def _hit_spheres(c, hits, hulk):
    """(x, y, z, r) metres: from geo['hits'] (face groups or [x, y, z, r]), else a few seeded spots on the tops."""
    P = np.stack([c.x[c.cov], c.y[c.cov], c.z[c.cov]], -1)
    ext = float(np.linalg.norm(P.max(0) - P.min(0))) if len(P) else 1.0
    out = []
    for h in hits or ():
        if isinstance(h, (int, np.integer)):
            sel = c.cov & (c.group == int(h))
            if sel.sum() < 16:
                continue
            Q = np.stack([c.x[sel], c.y[sel], c.z[sel]], -1)
            out.append((*Q.mean(0), 0.4 * float(np.linalg.norm(Q.max(0) - Q.min(0))) + 0.05 * ext))
        else:
            out.append(tuple(float(v) for v in h))
    if not out:
        up = c.cov & (c.nz > -0.2) & (c.paint == BODY)
        Q = np.stack([c.x[up], c.y[up], c.z[up]], -1) if up.sum() > 64 else P
        rng = np.random.default_rng(11)
        for q in Q[rng.choice(len(Q), 5 if hulk else 3, replace=False)]:
            out.append((*q, (0.20 if hulk else 0.15) * ext))
    return out, ext


def damage(c, col, variant, w=None):
    """EA's damaged look: the paint keeps its colour (a little darker and duller), black soot blotches spread from
    the hits and from 3D noise, each ringed by a light blistered rim and a rust band; the hulk more and darker.
    variant: 'damaged', 'hc_damaged' or 'hulk'. Hits: geo['hits'] = {'damaged': [...], 'hulk': [...]}."""
    w = STANDARD if w is None else w
    hulk = variant == "hulk"
    cov = c.cov
    hits = ((c.geo or {}).get("hits") or {}).get("hulk" if hulk else "damaged")
    spheres, ext = _hit_spheres(c, hits, hulk)
    near = np.zeros(cov.shape, np.float32)
    for x, y, z, r in spheres:
        d = np.sqrt((c.x - x) ** 2 + (c.y - y) ** 2 + (c.z - z) ** 2) / max(r, 1e-3)
        near = np.maximum(near, np.clip(1 - d, 0, 1))
    # blotch field: hits plus noise at two scales (EA's blotches are ragged, ~0.3-1 m, with smaller satellites)
    n1 = _vnoise(c.x, c.y, c.z, 1.1, 3, seed=81)
    n2 = _vnoise(c.x, c.y, c.z, 3.5, 2, seed=82)
    f = 0.60 * n1 + 0.10 * n2 + 0.45 * near + 0.05 * np.clip(1 - c.ao, 0, 1)
    frac = 0.45 if hulk else 0.24
    sel = cov & (c.paint != GLASS)
    t = np.percentile(f[sel], 100 * (1 - frac)) if sel.any() else 0.5
    soot = _smooth((f - t) / 0.018)
    rim = np.clip(1 - np.abs(f - (t - 0.014)) / 0.011, 0, 1) * (1 - soot)
    band = np.clip(1 - np.abs(f - (t - 0.042)) / 0.026, 0, 1) * (1 - soot) * (1 - rim)
    lit = np.clip(getattr(c, "light_sym", c.light), 0, 1)[..., None]
    rgb = lambda v: np.array(v, np.float32)
    # the rest: same paint, darker and a little duller
    g = (col @ LUM)[..., None]
    desat, dark = (0.30, 0.66) if hulk else (0.12, 0.86)
    out = (col * (1 - desat) + g * desat) * dark
    bk = 0.70 * band[..., None]
    out = out * (1 - bk) + rgb(w.burn_rust_rgb) * (0.65 + 0.6 * lit) * bk
    rk = (rim * (0.35 if hulk else 0.45))[..., None]
    out = out * (1 - rk) + rgb(w.blister_rgb) * (0.6 + 0.4 * lit) * rk
    sk = (soot * (0.94 if hulk else 0.90))[..., None]
    out = out * (1 - sk) + rgb(w.soot_rgb) * (0.8 + 0.8 * lit) * sk
    # glass and lights burnt dark on the hulk
    if hulk:
        out = np.where(np.isin(c.paint, [GLASS, LIGHT])[..., None], out * 0.35, out)
    return np.where(cov[..., None], np.clip(out, 0, 1), col)


if __name__ == "__main__":
    import importlib, json, os, sys
    from PIL import Image
    z = np.load(sys.argv[1])
    mp = {k: z[k] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    mod = importlib.import_module(sys.argv[2])
    os.makedirs(sys.argv[3], exist_ok=True)
    for var in (sys.argv[4].split(",") if len(sys.argv) > 4 else ["new", "damaged", "hulk", "hc"]):
        img, cv = mod.paint(mp, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[3], f"{var}.png"))
        print(var, "mean", img[cv.cov].mean(0).round(3))
