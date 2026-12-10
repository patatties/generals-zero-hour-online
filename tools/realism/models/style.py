"""Shared texture style for every realism unit ("style 2": the Zero Hour originals' stylised, comic-like look).

Pure numpy, no Blender. Imports only the generic helpers of abrams_paint (Canvas, noise, distance helpers), so a unit
paint module can switch to it without any other change. The owner's brief for every unit: "clearly recognisable as
the real vehicle, but also clearly over the top, comic-like, and in line with the normal Generals units", "with
clearly many decals and colour stripes, like the original Generals designs; not too much, it must look vanilla".

What the originals do (measured on avpaladin.dds through avpaladin.w3d's UVs and face normals, luminance 10/25/50/
75/90 %; avleopard = the Crusader and avaurora the same way):
    Paladin tops    0.33 0.77 0.90 0.945 0.97   (ivory, cream)
    Paladin sides   0.15 0.26 0.39 0.59  0.91   (dark olive-khaki; the light 10 % are painted highlights)
    Crusader tops   0.29 0.55 0.75 0.92  0.98,  sides 0.16 0.31 0.58 0.87 0.97
    Aurora (all)    0.25 0.50 0.77 0.84  0.87   (light cool grey, little top/side split)
So: a big value gap between tops and vertical faces, clean value blocks, black outlines and slots, little noise.
Decals (per 256 x 256 unit texture): one big emblem per side (a dark shield with a white star, ~1/4 of the turret side's
height), one or two chevrons / unit codes, a few small stencils, vent slots; team colour in large solid areas.

HOW A UNIT USES IT (paint module, numpy):

    import style
    from style import Canvas                       # abrams_paint.Canvas with bolder lines and a decal layer
    def detail(c):                                 # unit-specific, as before: c.seam / c.bolts / c.rect / c.fill
        ...
        style.emblem(c, u, v, R, where)            # faction emblem (USA star-in-shield, our own design)
        style.text(c, u, v, "A12", u0, v0, h, where, colour=style.WHITE)
        style.chevron(c, u, v, size, where)        # coalition inverted V
        style.hazard(c, u, v, hu, hv, where)       # yellow/black stripes
        style.no_step(c, u, v, u0, v0, h, where)   # "NO STEP" stencil with a box
        style.arrow(c, u, v, size, where)          # warning arrow (points to +v)
        style.stripe(c, mask, rgb)                 # any flat colour stripe (not team colour: use a HOUSECOLOR mesh)
    def paint(maps, geo, variant="new"):
        c = Canvas(maps, geo)
        detail(c)
        return style.compose(c, variant, layers=[("us_tan", None)])
        # camouflage: layers=[("nato_green", wg), ("nato_brown", wb), ("nato_black", wk)] with weights that sum to 1
        #             (style.camo_weights(c, [0.36, 0.16]) makes such soft blotches from 3D noise)
        # aircraft:   layers=[("air_grey", None)], scheme targets are the Aurora's (less top/side split)
        # own extras: compose(..., extra=fn) with fn(c, col, s) -> col, run after the standard paint classes and
        #             before the decals (stores, nozzles, special glass...)

    variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged' (hc = the HOUSECOLOR meshes' texture: light grey, flat,
    the engine multiplies the team colour in, so it must be light to read saturated).

SCHEMES (style.SCHEMES; each a ramp from shadow to highlight + its own top/side luminance targets):
    us_tan                USA desert tan (the originals' ivory / khaki / olive-brown)
    nato_green, nato_brown, nato_black     NATO three-tone (Leopard), toned light so it sits next to the tan units
    pla_green             PLA olive green (China);  pla_sand, pla_brown   PLA camouflage blotches
    gla_sand, gla_rust    GLA sand paint and rust patches
    air_grey, air_dark    aircraft light grey (FS 36270-like) and gunship grey (FS 36118-like)
    Make another with style.scheme(name, colours, top_q=None, side_q=None).

HOUSE COLOUR (geometry, in the unit's Blender script; the engine tints meshes named HOUSECOLOR*):
    * Big and solid, in the originals' places: a long stripe along the side skirts / body side (the full length,
      ~0.2-0.3 m high), a band on the turret / cab side (~0.25 m high, most of its length), the whole muzzle end of
      the gun (the last ~0.6-0.9 m), a stripe or panel on the turret roof / cab roof; aircraft: fin top third,
      wingtips (outer ~15 % of the span), stabiliser tips, a nose or spine band. Rule of thumb: >= 8 % of the
      visible surface from the RTS camera, every piece >= 0.2 m (1 game unit) in its smallest direction.
    * Real geometry standing 1-2 cm proud of the surface (no coplanar decals: they flicker). style.hc_board()
      and style.hc_band() build such boards / rings with an rmlib.Builder.
    * Keep the mesh names and the bones they hang on; damaged variants that drop panels drop the boards on them too
      (give the boards the panel's face group).
    * Leave room for the emblem next to the turret / cab band (the originals put it on the dark side band).

TUNING: TOP_Q / SIDE_Q, LINE_SCALE, BOLT_SCALE, GRIME, DUST, CHIPS, OUTLINE_PX below are the style; change them
here, not per unit.
"""
import math
import numpy as np

import abrams_paint as ap
from abrams_paint import _aa, _nearest, _periodic, _vnoise, _erode  # noqa: F401  (re-exported for units)

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
LUM = np.array([0.299, 0.587, 0.114], np.float32)

# ------------------------------------------------------------------------------------------- the style's knobs
# luminance targets (10, 25, 50, 75, 90 %) of the body paint on top faces and on vertical faces (from the Paladin's
# texture, a little softer at the ends: our panels are bigger, so fewer painted highlights and black slots)
TOP_Q = np.array([0.44, 0.68, 0.83, 0.90, 0.94], np.float32)
SIDE_Q = np.array([0.06, 0.11, 0.18, 0.28, 0.42], np.float32)
BOTTOM_K = 0.55        # faces pointing down: the side value times this
LINE_SCALE = 1.8       # panel lines (seams) this much wider than the realism style 1 widths
LINE_MIN_PX = 1.6      # ... and never thinner than this many texels (they must survive the mip chain)
BOLT_SCALE = 1.5       # bolt heads bigger
GRIME = 0.25           # 0..1: grime runs and patches (style 1 was 1.0)
DUST = 0.35            # dust towards the ground (style 1 was 1.0)
CHIPS = 0.0            # chipped edges (style 1: everywhere on sharp edges)
OUTLINE_PX = 4         # black outline where atlas islands end on a sharp edge, in texels at 2048
EDGE_HI = 0.80         # light bevel on convex edges facing the light
SUN = (0.35, 0.25, 0.90)   # rmlib.bake's sun direction (towards the light)

# decal colours
BLACK_INK = (0.045, 0.042, 0.036)
WHITE = (0.93, 0.92, 0.87)
CREAM = (0.90, 0.85, 0.68)
YELLOW = (0.88, 0.70, 0.10)
RED = (0.66, 0.11, 0.07)
OLIVE = (0.27, 0.27, 0.18)


# ------------------------------------------------------------------------------------------- schemes
RAMP_POS = np.array([0.00, 0.12, 0.30, 0.50, 0.70, 0.88, 1.00], np.float32)


class Scheme:
    """A paint: colours along RAMP_POS (shadow -> highlight; only their hue and saturation matter, the luminance comes
    from the targets) and the luminance targets of top and side faces."""

    def __init__(self, name, colours, top_q=None, side_q=None):
        self.name = name
        self.col = np.array(colours, np.float32)
        assert self.col.shape == (len(RAMP_POS), 3), name
        self.top_q = np.array(TOP_Q if top_q is None else top_q, np.float32)
        self.side_q = np.array(SIDE_Q if side_q is None else side_q, np.float32)

    def colour(self, lum):
        """RGB with exactly the given luminance (0..1), hue from the ramp."""
        lum = np.clip(lum, 0, 1)
        rgb = np.stack([np.interp(lum, RAMP_POS, self.col[:, i]) for i in range(3)], -1).astype(np.float32)
        l0 = np.maximum(rgb @ LUM, 1e-4)
        out = rgb * (lum / l0)[..., None]
        # past white: blend towards the ramp's top colour instead of clipping a channel
        over = np.clip(out.max(-1, keepdims=True) - 1.0, 0, None)
        return np.clip(out - over, 0, 1)


def scheme(name, colours, top_q=None, side_q=None):
    SCHEMES[name] = Scheme(name, colours, top_q, side_q)
    return SCHEMES[name]


SCHEMES = {}
# USA desert tan: dark olive-brown shadows, khaki middle, ivory highlights (the originals' three tones)
scheme("us_tan", [(0.10, 0.09, 0.06), (0.22, 0.20, 0.13), (0.33, 0.31, 0.21), (0.52, 0.49, 0.36),
                  (0.74, 0.70, 0.55), (0.93, 0.89, 0.74), (0.98, 0.96, 0.86)])
# NATO three-tone, light (so it sits with the tan units at RTS distance): one ramp per tone
_green_q = (np.array([0.40, 0.60, 0.72, 0.80, 0.85]), np.array([0.10, 0.18, 0.29, 0.42, 0.56]))
scheme("nato_green", [(0.10, 0.12, 0.08), (0.20, 0.24, 0.15), (0.32, 0.37, 0.24), (0.47, 0.53, 0.36),
                      (0.62, 0.67, 0.50), (0.80, 0.83, 0.69), (0.90, 0.92, 0.82)], *_green_q)
scheme("nato_brown", [(0.12, 0.09, 0.06), (0.25, 0.18, 0.12), (0.38, 0.28, 0.19), (0.50, 0.39, 0.29),
                      (0.60, 0.51, 0.40), (0.70, 0.63, 0.53), (0.78, 0.72, 0.63)], *(q * 0.80 for q in _green_q))
scheme("nato_black", [(0.08, 0.08, 0.08), (0.14, 0.14, 0.13), (0.22, 0.22, 0.21), (0.31, 0.31, 0.29),
                      (0.42, 0.42, 0.40), (0.56, 0.56, 0.53), (0.66, 0.66, 0.63)], *(q * 0.62 for q in _green_q))
# PLA: olive green and the sand / brown blotches of its camouflage
scheme("pla_green", [(0.09, 0.11, 0.07), (0.19, 0.22, 0.13), (0.30, 0.35, 0.21), (0.44, 0.50, 0.32),
                     (0.60, 0.66, 0.46), (0.79, 0.83, 0.67), (0.90, 0.92, 0.81)], *_green_q)
scheme("pla_sand", [(0.12, 0.10, 0.07), (0.26, 0.23, 0.16), (0.40, 0.36, 0.26), (0.58, 0.53, 0.40),
                    (0.74, 0.69, 0.55), (0.90, 0.86, 0.74), (0.97, 0.94, 0.86)])
scheme("pla_brown", [(0.11, 0.08, 0.06), (0.23, 0.16, 0.11), (0.35, 0.25, 0.17), (0.50, 0.37, 0.26),
                     (0.65, 0.51, 0.38), (0.81, 0.69, 0.56), (0.90, 0.82, 0.72)], *(q * 0.85 for q in _green_q))
# GLA: sun-bleached sand paint and rust
scheme("gla_sand", [(0.12, 0.10, 0.07), (0.27, 0.22, 0.15), (0.42, 0.35, 0.24), (0.60, 0.51, 0.37),
                    (0.76, 0.67, 0.51), (0.91, 0.84, 0.70), (0.98, 0.93, 0.83)])
scheme("gla_rust", [(0.10, 0.05, 0.03), (0.22, 0.11, 0.05), (0.36, 0.18, 0.08), (0.52, 0.28, 0.13),
                    (0.66, 0.40, 0.22), (0.80, 0.58, 0.40), (0.88, 0.72, 0.58)], *(q * 0.75 for q in _green_q))
# aircraft: light cool grey with a smaller top/side split (the Aurora's texture), and the darker gunship grey
_air_q = (np.array([0.36, 0.58, 0.76, 0.85, 0.90]), np.array([0.22, 0.38, 0.56, 0.70, 0.80]))
scheme("air_grey", [(0.07, 0.075, 0.085), (0.20, 0.215, 0.235), (0.38, 0.40, 0.43), (0.56, 0.59, 0.62),
                    (0.72, 0.75, 0.78), (0.88, 0.90, 0.92), (0.95, 0.96, 0.97)], *_air_q)
scheme("air_dark", [(0.045, 0.05, 0.055), (0.14, 0.15, 0.17), (0.27, 0.29, 0.32), (0.40, 0.43, 0.46),
                    (0.54, 0.57, 0.60), (0.70, 0.72, 0.75), (0.80, 0.82, 0.84)], *(q * 0.72 for q in _air_q))


# ------------------------------------------------------------------------------------------- canvas
class Canvas(ap.Canvas):
    """abrams_paint.Canvas with the style's bolder lines and bolts, and a colour decal layer (deco_rgb / deco_a)."""

    def __init__(self, maps, geo):
        super().__init__(maps, geo)
        self.hits = geo.get("hits")      # where the damaged variants burn (damage())
        self.deco_rgb = np.zeros(self.cov.shape + (3,), np.float32)
        self.deco_a = np.zeros(self.cov.shape, np.float32)

    def seam(self, s, where, w=0.020, hw=0.014, k=0.80, hi=0.30):
        w = max(w * LINE_SCALE, 0.5 * LINE_MIN_PX * self.px)
        hw = max(hw * LINE_SCALE * 0.8, 0.6 * self.px)
        d = _aa(np.abs(s), w, self.px) * where
        h = _aa(np.abs(s - (w + hw)), hw, self.px) * where
        self.dark = np.maximum(self.dark, max(k, 0.75) * d)
        self.lite = np.maximum(self.lite, hi * h * (1 - d))

    def bolts(self, a, b, where, r=0.032, k=0.70, hi=0.40):
        super().bolts(a, b, where, r=max(r * BOLT_SCALE, 1.3 * self.px), k=k, hi=hi)

    def decal(self, mask, rgb, alpha=1.0):
        """Paints a flat colour decal (mask 0..1); it keeps the light of the surface under it."""
        m = np.clip(np.asarray(mask, np.float32), 0, 1) * alpha
        self.deco_rgb = self.deco_rgb * (1 - m[..., None]) + np.array(rgb, np.float32) * m[..., None]
        self.deco_a = np.maximum(self.deco_a, m)


# ------------------------------------------------------------------------------------------- decals
# 3 x 5 stencil glyphs, A-Z, 0-9 and a few signs (our own)
FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "010101101101010", "P": "110101110100100",
    "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111",
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001010010",
    "8": "111101111101111", "9": "111101111001111", "-": "000000111000000", " ": "000000000000000",
    ".": "000000000000010", "/": "001001010100100", "!": "010010010000010", "#": "101111101111101",
}


def text_mask(u, v, s, u0, v0, h, stencil=True):
    """Mask of block text: left edge u0, baseline v0, cap height h (u to the right, v up, metres)."""
    cell = h / 5.0
    m = np.zeros(u.shape, bool)
    for i, ch in enumerate(s.upper()):
        g = FONT.get(ch, FONT[" "])
        cu = (u - (u0 + i * 4 * cell)) / cell
        cv = (v0 + h - v) / cell
        iu, iv = np.floor(cu).astype(int), np.floor(cv).astype(int)
        ok = (iu >= 0) & (iu < 3) & (iv >= 0) & (iv < 5)
        bits = np.array([c == "1" for c in g])
        idx = np.clip(iv, 0, 4) * 3 + np.clip(iu, 0, 2)
        solid = True
        if stencil:   # sprayed-stencil bridges
            fu, fv = cu - iu, cv - iv
            solid = (fu > 0.06) & (fu < 0.99) & (fv > 0.04) & (fv < 0.98)
        m |= ok & bits[idx] & solid
    return m


def text_width(s, h):
    return (len(s) * 4 - 1) * h / 5.0


def text(c, u, v, s, u0, v0, h, where, colour=BLACK_INK, align="left"):
    """Unit numbers, bumper codes, serials. align 'left' / 'center' (u0 = centre) / 'right' (u0 = right edge).
    Readable sizes at 2048: h >= 0.10 m on a tank; bumper codes ~0.10-0.12 m, big side numbers 0.25-0.35 m."""
    if align == "center":
        u0 = u0 - text_width(s, h) / 2
    elif align == "right":
        u0 = u0 - text_width(s, h)
    c.decal(where & text_mask(u, v, s, u0, v0, h), colour)


def star_mask(u, v, R, inner=0.40):
    """Five-pointed star, one point up (+v), outer radius R."""
    r = np.hypot(u, v)
    th = np.arctan2(u, v)
    sec = 2 * math.pi / 5
    a = np.abs((th + sec / 2) % sec - sec / 2)
    ri = R * inner
    px, py = r * np.cos(a), r * np.sin(a)
    ix, iy = ri * math.cos(sec / 2), ri * math.sin(sec / 2)
    cross = (ix - R) * py - iy * (px - R)
    return (cross >= 0) | (r < ri * 0.95)


def shield_mask(u, v, R):
    """Our shield outline: flat top with clipped corners, straight sides, a rounded point at the bottom; R = half
    height (the shield is 2 R high, 1.6 R wide). Centre at (0, 0)."""
    x, y = np.abs(u) / R, v / R
    top = (y < 1.0) & (x < 0.80 - np.clip(y - 0.82, 0, None) * 1.2)
    lower = y >= -0.12
    curve = x < 0.80 * np.sqrt(np.clip((y + 1.0) / 0.88, 0, None))
    return top & (lower | curve) & (y > -1.0)


def emblem(c, u, v, R, where, field=BLACK_INK, star=WHITE, rim=CREAM):
    """The USA faction emblem, in the role of the originals' (their star-in-shield), our own design: a dark shield
    with a light rim, a big white star and a light bar under its top edge. R = half the height (metres); give it
    about a quarter to a third of the turret / cab side's height (R ~ 0.25-0.35 m on a tank)."""
    outer = shield_mask(u, v, R) & where
    inner = shield_mask(u, v * 1.06 + 0.02 * R, R * 0.88) & where
    c.decal(outer, rim)
    c.decal(inner, field)
    bar = inner & (np.abs(v / R - 0.68) < 0.06) & (np.abs(u / R) < 0.55)
    c.decal(bar, rim)
    c.decal(star_mask(u, v - 0.02 * R, R * 0.50) & where, star)


def small_star(c, u, v, R, where, colour=WHITE, ring=None):
    """Small insignia: a star (optionally in a ring of the given colour)."""
    if ring is not None:
        r = np.hypot(u, v)
        c.decal(where & (np.abs(r - R * 1.25) < R * 0.12), ring)
    c.decal(where & star_mask(u, v, R), colour)


def chevron(c, u, v, size, where, colour=BLACK_INK, up=True, lw=None):
    """Coalition inverted V (^ when up): arms 'size' long, line width lw (default size / 5)."""
    lw = size * 0.2 if lw is None else lw
    vv = v if up else -v
    d = np.abs(vv - (size * 0.75 - np.abs(u) * 1.1)) * 0.67
    c.decal(where & (d < lw / 2) & (np.abs(u) < size * 0.68) & (vv > -lw), colour)


def arrow(c, u, v, size, where, colour=BLACK_INK):
    """Warning arrow pointing to +v: a shaft and a triangular head (size = length)."""
    head = (v > size * 0.15) & (v < size * 0.5) & (np.abs(u) < (size * 0.5 - v) * 0.9)
    shaft = (v > -size * 0.5) & (v <= size * 0.16) & (np.abs(u) < size * 0.10)
    c.decal(where & (head | shaft), colour)


def no_step(c, u, v, u0, v0, h, where, colour=BLACK_INK):
    """'NO STEP' with a thin box around it (aircraft wings, engine decks). h = letter height (>= 0.08 m)."""
    s = "NO STEP"
    w = text_width(s, h)
    c.decal(where & text_mask(u, v, s, u0, v0, h, stencil=False), colour)
    m = h * 0.35
    box = (u > u0 - m) & (u < u0 + w + m) & (v > v0 - m) & (v < v0 + h + m)
    inner = (u > u0 - m + h * 0.14) & (u < u0 + w + m - h * 0.14) & (v > v0 - m + h * 0.14) & (v < v0 + h + m - h * 0.14)
    c.decal(where & box & ~inner, colour)


def hazard(c, u, v, hu, hv, where, width=None, colours=(YELLOW, BLACK_INK)):
    """Yellow / black diagonal hazard stripes in the rectangle |u| < hu, |v| < hv (bumpers, blade edges, tow points)."""
    width = (min(hu, hv) * 0.9) if width is None else width
    box = (np.abs(u) < hu) & (np.abs(v) < hv) & where
    band = ((u + v) / width) % 2.0 < 1.0
    c.decal(box & band, colours[0])
    c.decal(box & ~band, colours[1])


def stripe(c, mask, rgb=WHITE):
    """A flat colour stripe or panel (identification bands, white recognition stripes). Team colour is NOT painted:
    it comes from HOUSECOLOR meshes."""
    c.decal(mask, rgb)


def tactical(c, u, v, w, h, where, colour=WHITE):
    """Generic tactical sign: a box with an oval (armour), outlines (lw = h / 5)."""
    lw = h * 0.2
    box = (np.abs(u) < w) & (np.abs(v) < h) & ~((np.abs(u) < w - lw) & (np.abs(v) < h - lw))
    e = np.hypot(np.maximum(np.abs(u) - (w * 0.55 - h * 0.45), 0), v) - h * 0.45
    c.decal(where & (box | (np.abs(e) < lw * 0.5)), colour)


def vent(c, u, v, hu, hv, where, n=6, horizontal=False):
    """Chunky dark vent / grille slots in the rectangle |u| < hu, |v| < hv, with a light lip on each slot."""
    t = v if horizontal else u
    span = (hv if horizontal else hu) * 2
    p = _periodic(t, span / n, 0.0)
    box = (np.abs(u) < hu) & (np.abs(v) < hv) & where
    c.fill(box & (np.abs(p) < span / n * 0.28), "dark", 0.95)
    c.fill(box & (np.abs(p - span / n * 0.36) < span / n * 0.08), "lite", 0.35)
    c.seam(np.maximum(np.abs(u) - hu, np.abs(v) - hv), where & (np.maximum(np.abs(u) - hu, np.abs(v) - hv) < 0.05))


def camo_weights(c, fractions, sel=None, scale=0.40, seed=43, soft=0.012):
    """Soft-edged camouflage blotches from domain-warped 3D noise in model space (they run on across parts and atlas
    islands). fractions: share of each extra tone (the base gets the rest). Returns [w_base, w_1, ...] summing to 1."""
    x, y, z = c.x, c.y, c.z
    w1 = _vnoise(x + 3.1, y - 1.7, z + 0.6, scale * 0.7, 2, seed=seed - 2) - 0.5
    w2 = _vnoise(x - 5.3, y + 2.9, z - 1.1, scale * 0.7, 2, seed=seed - 1) - 0.5
    X, Y, Z = x + 1.8 * w1, y + 1.8 * w2, z + 1.2 * (w1 - w2)
    sel = (c.cov & (c.paint == BODY)) if sel is None else sel
    rest = np.ones(c.cov.shape, np.float32)
    out = []
    for k, f in enumerate(fractions):
        n = _vnoise(X + 0.9 * k, Y - 0.6 * k, Z + 0.3 * k, scale * (1 + 0.3 * k), 3, seed=seed + k)
        t = np.percentile(n[sel], 100 * (1 - f))
        w = np.clip((n - t) / soft + 0.5, 0, 1)
        out.append(w)
    # later tones lie on top of earlier ones
    ws = []
    for k in range(len(out) - 1, -1, -1):
        ws.insert(0, out[k] * rest)
        rest = rest * (1 - out[k])
    return [rest] + ws


# ------------------------------------------------------------------------------------------- light and values
def shade(c, grime=None):
    """Lightness before the tone targets: the sun bake on bevelled normals with its cast shadows, sky (AO), crevices
    (short AO), a light bevel on lit edges, the painted detail; only a little grime (GRIME)."""
    grime = GRIME if grime is None else grime
    sky = 0.35 + 0.65 * c.ao ** 0.9
    crev = 0.30 + 0.70 * c.aos ** 1.5
    # the bake's sun comes from the front left; the originals paint both sides alike. So: the bake's cast shadows
    # (light / direct term) times that sun mirrored onto both sides
    d = np.array(SUN, np.float32) / np.linalg.norm(SUN)
    lam = c.nx * d[0] + c.ny * d[1] + c.nz * d[2]
    lam_sym = np.clip(c.nx * d[0] + np.abs(c.ny) * d[1] + c.nz * d[2], 0, 1)
    # cast shadow = bake / lambert where the sun is clearly on the face (the ratio is noisy at grazing light)
    ratio = np.clip(c.light / np.maximum(lam, 0.35) * 1.05, 0, 1)
    t = np.clip((ratio - 0.25) / 0.55, 0, 1)
    ratio = 0.15 + 0.85 * t * t * (3 - 2 * t)          # comic: clearly lit or clearly in shadow
    wsh = np.clip((lam - 0.30) / 0.25, 0, 1)
    shadow = wsh * ratio + (1 - wsh) * (0.45 + 0.55 * c.ao)
    light = lam_sym * shadow
    c.light_sym = light
    s = (0.30 * sky + 0.95 * light) * crev
    s = s * (1 + EDGE_HI * c.edge * np.clip(light * 1.4, 0, 1)) - 0.30 * c.edge * np.clip(0.5 - light, 0, 1)
    vert = np.clip(1 - np.abs(c.nz) * 1.4, 0, 1)
    s *= 1 - 0.10 * grime * (c.nb - 0.5) * 2
    if grime > 0:
        sn = _vnoise(c.x, c.y, c.z, 2.0, 2, seed=1, sz=0.12)
        s *= 1 - 0.45 * grime * np.clip((sn - 0.55) * 4.0, 0, 1) * vert
        gn = _vnoise(c.x, c.y, c.z, 0.8, 3, seed=2)
        s *= 1 - 0.45 * grime * np.clip((gn - 0.62) / 0.08, 0, 1)
    # the sides fade a little darker downwards (the originals' panels: light top edge, darker below)
    hg = np.clip((c.hz - 0.4) / 1.6, 0, 1)
    s *= 1 - 0.18 * vert * (1 - hg)
    c.vert = vert
    return s * (1 - c.dark) + c.lite * np.clip(s + 0.25, 0, 1.3)


def _match(v, sel, target):
    if sel.sum() < 64:
        sel = np.ones_like(sel)
    q = np.percentile(v[sel], [10, 25, 50, 75, 90])
    q = np.maximum.accumulate(q + np.arange(5) * 1e-5)
    xp = np.concatenate([[min(0.0, q[0] - 1e-3)], q, [max(2.0, q[-1] + 1e-3)]])
    fp = np.concatenate([[0.02], target, [1.0]])
    return np.interp(v, xp, fp).astype(np.float32)


def values(c, s, sel, sch):
    """Luminance per texel: top faces and vertical faces tone-matched separately onto the scheme's targets, blended
    by how much a face points up; faces pointing down darker still."""
    up = np.clip((c.nz - 0.35) / 0.40, 0, 1)
    top_sel = sel & (c.nz > 0.75)
    side_sel = sel & (np.abs(c.nz) < 0.35)
    vt = _match(s, top_sel, sch.top_q)
    vs = _match(s, side_sel, sch.side_q)
    v = vs * (1 - up) + vt * up
    down = np.clip((-c.nz - 0.35) / 0.40, 0, 1)
    return v * (1 - (1 - BOTTOM_K) * down)


# ------------------------------------------------------------------------------------------- compose
OTHER = {RUBBER: (0.11, 0.105, 0.10), METAL: (0.40, 0.39, 0.36), GLASS: (0.10, 0.17, 0.21),
         BLACK: (0.035, 0.035, 0.035), GRILLE: (0.30, 0.29, 0.25)}


def _hit_spheres(c, hits, hulk):
    """(x, y, z, r) in metres for the burn patches. A hit is a face group (int: the part that was shot away or hit;
    the patch covers it and its surroundings, so the edge where it was torn off burns) or [x, y, z, r]. No hits: a
    few spots picked on the upper surfaces (seeded, so every build paints the same)."""
    P = np.stack([c.x[c.cov], c.y[c.cov], c.z[c.cov]], -1)
    ext = float(np.linalg.norm(P.max(0) - P.min(0))) if len(P) else 1.0
    out = []
    for h in hits or ():
        if isinstance(h, (int, np.integer)):
            sel = c.cov & (c.group == int(h))
            if sel.sum() < 16:
                continue
            Q = np.stack([c.x[sel], c.y[sel], c.z[sel]], -1)
            half = 0.5 * float(np.linalg.norm(Q.max(0) - Q.min(0)))
            out.append((*Q.mean(0), 0.8 * half + 0.05 * ext))
        else:
            out.append(tuple(float(v) for v in h))
    if not out:
        up = c.cov & (c.nz > -0.2) & (c.paint == BODY)
        Q = np.stack([c.x[up], c.y[up], c.z[up]], -1) if up.sum() > 64 else P
        rng = np.random.default_rng(11)
        for q in Q[rng.choice(len(Q), 5 if hulk else 3, replace=False)]:
            out.append((*q, (0.20 if hulk else 0.15) * ext))
    return out, ext


def damage(c, col, s, variant):
    """Damage for 'damaged' / 'hc_damaged' and 'hulk': the whole unit darker and greyer (soot film, faded paint) and
    a few soft-edged burn patches centred on the parts that were hit, with a faint brown halo; no mottling.
    The hits come from the unit's geo dict: geo["hits"] = {"damaged": [...], "hulk": [...]} (see _hit_spheres)."""
    hulk = variant == "hulk"
    hits = (getattr(c, "hits", None) or {}).get("hulk" if hulk else "damaged")
    spheres, ext = _hit_spheres(c, hits, hulk)
    f = np.zeros(c.cov.shape, np.float32)
    for x, y, z, r in spheres:
        d = np.sqrt((c.x - x) ** 2 + (c.y - y) ** 2 + (c.z - z) ** 2) / r
        f = np.maximum(f, np.clip(1 - d, 0, 1) ** 1.3)
    # a ragged but soft rim: low-frequency noise (a few cells over the whole unit) moves it in and out
    n = _vnoise(c.x, c.y, c.z, 4.0 / max(ext, 1.0), 2, seed=5)
    f = np.clip(f * (0.70 + 0.70 * n), 0, 1)
    burn = np.clip((f - 0.08) / 0.40, 0, 1)
    burn = burn * burn * (3 - 2 * burn)
    halo = np.clip(1 - np.abs(f - 0.08) / 0.14, 0, 1) * (1 - burn)
    lit = np.clip(s, 0, 1)
    # the rest: faded and darker
    g = (col @ LUM)[..., None]
    desat, dark = (0.70, 0.56) if hulk else (0.45, 0.78)
    col = (col * (1 - desat) + g * desat) * dark
    brown = np.array((0.30, 0.20, 0.13), np.float32) * (0.6 + 0.5 * lit)
    col = col * (1 - 0.35 * halo[..., None]) + brown * 0.35 * halo[..., None]
    soot = np.array((0.055, 0.05, 0.045), np.float32) * (0.7 + 0.6 * lit)
    k = (0.92 if hulk else 0.85) * burn[..., None]
    return col * (1 - k) + soot * k


def compose(c, variant="new", layers=(("us_tan", None),), body_paints=(BODY, TARP), visible=None, extra=None,
            other=None, strap_rgb=OLIVE, ink_rgb=BLACK_INK, inkw_rgb=WHITE, weather=None, shade_fn=None, dust_rgb=None):
    """The standard paint of a unit from its canvas (after the unit's detail()). Returns (HxWx3 image, canvas).

    layers: [(scheme name or Scheme, weight array or None)], the body paint (camouflage = several weighted layers).
    visible: texels whose values define the tone targets (default: body paint above the ground, not facing down).
    extra(c, col, s) -> col: the unit's own paint classes (stores, nozzle, special parts), before the decals.
    other: overrides for OTHER (paint class -> rgb). The canvas' old 'ink' / 'inkw' / 'strap' layers still work.
    weather: a weather.Weather (e.g. weather.STANDARD): the weathering pass (depth, edges, mottle, dirt, streaks)
             after the decals, in place of this style's light DUST / CHIPS, and weather.damage() for the damaged
             variants. None (the default) paints exactly as before.
    shade_fn(c) -> s: replaces shade(c) (a faction's own light: china_style.shade); dust_rgb: the light dust's colour
    (without weather). Both default to the style 2 behaviour, so units that don't pass them paint exactly as before."""
    cov = c.cov
    s = shade(c) if shade_fn is None else shade_fn(c)
    body = cov & np.isin(c.paint, list(body_paints))
    if visible is None:
        visible = body & (c.nz > -0.3) & (c.hz > 0.25)
    col = np.zeros(cov.shape + (3,), np.float32)
    v = None
    for sch, w in layers:
        sch = SCHEMES[sch] if isinstance(sch, str) else sch
        v = values(c, s, visible, sch)
        rgb = sch.colour(v)
        col = col + rgb * (1.0 if w is None else np.asarray(w, np.float32)[..., None])
    c.value = v
    # a very slight warm / cool drift over big areas (not one flat colour)
    col *= (1 + 0.025 * (c.nm[..., None] - 0.5) * np.array([1.0, 0.4, -1.0], np.float32))

    sh = np.clip(s, 0, 1.6)[..., None]
    for p, rgb in {**OTHER, **(other or {})}.items():
        m = (c.paint == p)[..., None]
        col = np.where(m, np.array(rgb, np.float32) * (0.30 + 0.95 * sh), col)
    gl = c.paint == GLASS
    glint = gl & (np.abs(_periodic(c.x + c.z * 0.7 + c.y * 0.3, 0.5)) < 0.06)
    col = np.where(glint[..., None], col + 0.35, col)
    li = c.paint == LIGHT
    lens = np.where((c.x < 0)[..., None], np.array((0.70, 0.12, 0.08), np.float32),
                    np.array((0.97, 0.93, 0.72), np.float32))
    col = np.where(li[..., None], lens * (0.6 + 0.4 * np.clip(sh, 0, 1)), col)
    if extra is not None:
        col = extra(c, col, s)

    # decals: the old ink layers, then the colour layer; they keep the surface's light (a little)
    lightk = (0.55 + 0.45 * np.clip(s * 1.1, 0, 1))[..., None]
    strap = c.strap[..., None]
    col = col * (1 - strap) + np.array(strap_rgb, np.float32) * (0.5 + 0.6 * sh) * strap
    inkw = c.inkw[..., None]
    col = col * (1 - inkw) + np.array(inkw_rgb, np.float32) * lightk * inkw
    ink = c.ink[..., None]
    col = col * (1 - ink) + np.array(ink_rgb, np.float32) * ink
    da = c.deco_a[..., None]
    col = col * (1 - da) + c.deco_rgb * lightk * da

    # dust towards the ground only (DUST), chips (CHIPS), bold outlines; or the full weathering pass instead
    if weather is not None:
        import weather as _weather
        col = _weather.apply(c, col, variant, weather, s)
    if DUST > 0 and weather is None:
        dust_col = np.array((0.70, 0.64, 0.52) if dust_rgb is None else dust_rgb, np.float32)
        low = np.clip(1 - c.hz / 0.8, 0, 1) ** 1.6
        d = np.clip(0.55 * DUST * low, 0, 0.5)
        d = np.where(np.isin(c.paint, [GLASS, LIGHT]), d * 0.2, d)
        col = col * (1 - d[..., None]) + dust_col * (0.55 + 0.45 * np.clip(sh, 0, 1)) * d[..., None]
    if CHIPS > 0 and weather is None:
        chips = body & (c.edge > 0.35) & (c.speck > 1 - 0.3 * CHIPS)
        col = np.where(chips[..., None], col * 0.5 + np.array((0.16, 0.14, 0.11), np.float32) * 0.5, col)
    rpx = max(1, int(round(OUTLINE_PX * c.cov.shape[0] / 2048)))
    rim = cov & ~_erode(cov, rpx) & (c.edge > 0.20)
    col = np.where(rim[..., None], col * 0.22, col)

    if variant in ("damaged", "hulk", "hc_damaged"):
        col = damage(c, col, sh, variant) if weather is None else _weather.damage(c, col, variant, weather)
    if variant.startswith("hc"):
        col = house_colour(c, col, s)
    col = np.where(cov[..., None], col, SCHEMES["us_tan"].colour(np.full(cov.shape, 0.5, np.float32)))
    return np.clip(col, 0, 1), c


def house_colour(c, col, s):
    """The HOUSECOLOR meshes' texture: grey, light and flat so the multiplied team colour reads saturated (tops near
    white, sides about 0.6), with the dark lines and outlines kept."""
    g = col @ LUM
    up = np.clip((c.nz - 0.2) / 0.6, 0, 1)
    base = 0.62 + 0.34 * up + 0.10 * np.clip(getattr(c, "light_sym", c.light) - 0.5, -0.5, 0.5)
    g = np.minimum(base * (0.35 + 0.65 * np.clip(g / 0.55, 0, 1)), 1.0)
    g = g * (1 - 0.85 * c.dark)
    return np.repeat(g[..., None], 3, -1)


# ------------------------------------------------------------------------------------------- house-colour geometry
def hc_board(b, x0, x1, z0, z1, y, t=0.015, side=(1, -1), paint=BODY, group=None, lean=0.0):
    """A team-colour board on a side face: x0..x1 long, z0..z1 high, standing t proud of the face at |y| (the face's
    distance from the centre line), on both sides by default. lean: the face leans inwards by this many metres per
    metre of height (sloped turret sides), so the board follows it. b is an rmlib.Builder (no import here)."""
    old = b.group
    for s in side:
        if group is not None:
            b.group = group(s) if callable(group) else group
        ya = lambda z: s * (y - lean * (z - z0))
        yo = lambda z: s * (y + t - lean * (z - z0))
        pts_in = [(x0, ya(z0), z0), (x1, ya(z0), z0), (x1, ya(z1), z1), (x0, ya(z1), z1)]
        pts_out = [(x0, yo(z0), z0), (x1, yo(z0), z0), (x1, yo(z1), z1), (x0, yo(z1), z1)]
        b.loft([pts_in, pts_out], paint)
    b.group = old


def hc_band(b, x0, x1, r, z, y=0.0, seg=12, paint=BODY):
    """A team-colour ring around a gun or boom (x0..x1 along x, radius r = the tube's radius + 1-2 cm)."""
    b.cyl((x0, y, z), (x1, y, z), r, seg=seg, paint=paint)
