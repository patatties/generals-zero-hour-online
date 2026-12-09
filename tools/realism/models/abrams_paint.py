"""Paints the Abrams atlas in the style of Zero Hour's own USA vehicles (pure numpy, no Blender needed).

Input: the baked maps from rmlib.bake (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and
the model's dimensions (GEO). Output: HxWx3 float images, top row first.

What the original USA vehicle textures (Crusader, Paladin, Tomahawk, Humvee; 256 x 256 for the whole unit) do,
and what this does the same way, from our own geometry and procedural detail (no pixels of theirs):
  * strong baked light: top faces almost white ivory, sides khaki, undersides and gaps dark olive-brown
    (luminance quartiles about 0.37 / 0.65 / 0.88); here: a sun bake on bevelled normals, AO and short AO,
    then a tone curve onto those quartiles and a gradient map through the same three tones;
  * embossed edges: a light line on the lit side of every edge, a dark line on the other side;
  * painted panel lines and rows of bolts, hatches, grilles with black slots, lights, tools;
  * grime: dark in recesses and in vertical runs, dust towards the bottom, worn edges.
"""
import math
import numpy as np

NPAINT = 8
BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# object order of the bake (abrams.py): the hull, turret, gun, the four team-colour parts, the Trophy launcher mast
# (Paladin's LASER bone; painted like the turret)
OBJ_CHASSIS, OBJ_TURRET, OBJ_BARREL, OBJ_HC02, OBJ_HC03, OBJ_HC04, OBJ_HC05, OBJ_LASER = range(8)

# the originals' three tones (mean colour of their dark, middle and light quarter), and the ramp through them
RAMP_POS = np.array([0.00, 0.08, 0.22, 0.42, 0.64, 0.86, 1.00], np.float32)
RAMP_COL = np.array([(0.035, 0.032, 0.026), (0.105, 0.092, 0.066), (0.235, 0.208, 0.145), (0.40, 0.390, 0.300),
                     (0.610, 0.592, 0.480), (0.895, 0.875, 0.790), (0.985, 0.972, 0.925)], np.float32)
# luminance quartiles the body paint is brought to (10, 25, 50, 75, 90 %): a little softer than the originals,
# whose top 10 % are pure painted highlights
TARGET_Q = np.array([0.07, 0.15, 0.29, 0.49, 0.70], np.float32)


# ------------------------------------------------------------------------------------------- helpers
def _aa(d, w, px):
    """Antialiased mask of a feature: 1 where distance d < w, fading over one pixel."""
    return np.clip((w - d) / px + 0.5, 0.0, 1.0)


def _nearest(c, positions):
    """Signed distance from coordinate c to the nearest of positions."""
    p = np.asarray(positions, np.float32)
    d = c[..., None] - p
    i = np.abs(d).argmin(-1)
    return np.take_along_axis(d, i[..., None], -1)[..., 0]


def _periodic(c, spacing, offset=0.0):
    """Signed distance to the nearest point of the grid offset + k * spacing."""
    return ((c - offset) / spacing + 0.5) % 1.0 * spacing - spacing / 2


def _vnoise(x, y, z, scale, octaves=4, seed=0, sz=1.0):
    """3D value noise (0..1) in metres, fbm; sz < 1 stretches it along z (runs down vertical faces)."""
    out = np.zeros(x.shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        f = scale * 2 ** o
        X, Y, Z = x * f, y * f, z * f * sz
        xi, yi, zi = np.floor(X), np.floor(Y), np.floor(Z)
        fx, fy, fz = X - xi, Y - yi, Z - zi
        fx, fy, fz = (t * t * (3 - 2 * t) for t in (fx, fy, fz))
        xi, yi, zi = xi.astype(np.int64), yi.astype(np.int64), zi.astype(np.int64)

        def h(a, b, c):
            n = (a * 73856093) ^ (b * 19349663) ^ (c * 83492791) ^ (seed * 2654435761 + o * 97)
            n = (n ^ (n >> 13)) * 1274126177
            return ((n ^ (n >> 16)) & 0xFFFF).astype(np.float32) / 65535.0
        acc = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (fx if dx else 1 - fx) * (fy if dy else 1 - fy) * (fz if dz else 1 - fz)
                    acc = acc + w * h(xi + dx, yi + dy, zi + dz)
        out += amp * acc
        tot += amp
        amp *= 0.5
    return out / tot


def _erode(m, r):
    out = m.copy()
    for _ in range(r):
        o = out.copy()
        o[1:] &= out[:-1]; o[:-1] &= out[1:]; o[:, 1:] &= out[:, :-1]; o[:, :-1] &= out[:, 1:]
        out = o
    return out


class Canvas:
    """Value (lightness) of the paint plus the masks the detail is drawn with."""

    def __init__(self, maps, geo):
        self.cov = maps["coverage"][..., 0] > 0.5
        ids = maps["ids"]
        self.paint = np.clip(np.rint(ids[..., 0] * NPAINT), 0, NPAINT - 1).astype(int)
        self.group = np.rint(ids[..., 1] * 64).astype(int)
        self.obj = np.rint(ids[..., 2] * 16).astype(int)
        S = geo["S"]
        piv = np.array(geo["pivot"], np.float32)
        P = (maps["pos"] - piv) / S                         # metres, x forward, y left, z up from the turret ring
        self.x, self.y, self.z = P[..., 0], P[..., 1], P[..., 2]
        n = maps["nrm"] * 2 - 1
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
        self.nx, self.ny, self.nz = n[..., 0], n[..., 1], n[..., 2]
        self.hz = self.z - geo["G"]                         # height above the ground, metres
        self.light = maps["light"][..., 0]
        self.ao = np.clip(maps["ao"][..., 0], 0, 1)
        self.aos = np.clip(maps["aoshort"][..., 0], 0, 1)
        self.edge = np.clip(maps["mask"][..., 1], 0, 1)
        self.nb, self.nf, self.nm = (maps["noise"][..., i] for i in range(3))
        self.streak, self.speck, self.cell = (maps["noise2"][..., i] for i in range(3))
        # metres per pixel (the atlas has one texel density: average_islands_scale)
        gx = np.linalg.norm(np.diff(P, axis=1), axis=-1)
        ok = self.cov[:, 1:] & self.cov[:, :-1] & (gx < 0.2)
        self.px = float(np.median(gx[ok])) if ok.any() else 0.01
        self.geo = geo
        self.dark = np.zeros(self.cov.shape, np.float32)    # 0..1: paint pushed towards black (lines, gaps)
        self.lite = np.zeros(self.cov.shape, np.float32)    # added lightness (highlights)
        self.ink = np.zeros(self.cov.shape, np.float32)     # stencil paint (black)
        self.inkw = np.zeros(self.cov.shape, np.float32)    # stencil paint (white)
        self.strap = np.zeros(self.cov.shape, np.float32)   # webbing straps (olive drab)

    # where-masks
    def side(self, t=0.75):
        return np.abs(self.ny) > t

    def top(self, t=0.75):
        return self.nz > t

    def front(self, t=0.6):
        return self.nx > t

    def rear(self, t=0.6):
        return self.nx < -t

    # drawing: every feature is (signed distance, where) with the lit side on the + side of the coordinate
    def seam(self, s, where, w=0.020, hw=0.014, k=0.70, hi=0.20):
        w = max(w, 0.6 * self.px)
        hw = max(hw, 0.5 * self.px)
        d = _aa(np.abs(s), w, self.px) * where
        h = _aa(np.abs(s - (w + hw)), hw, self.px) * where
        self.dark = np.maximum(self.dark, k * d)
        self.lite = np.maximum(self.lite, hi * h * (1 - d))

    def bolts(self, a, b, where, r=0.032, k=0.60, hi=0.32):
        """Bolt heads at the points where (a, b) == 0 (signed distances, b points to the light)."""
        r = max(r, 0.9 * self.px)
        shadow = _aa(np.hypot(a + 0.25 * r, b + 0.35 * r), r * 1.15, self.px) * where
        head = _aa(np.hypot(a, b), r * 0.85, self.px) * where
        cap = _aa(np.hypot(a - 0.2 * r, b - 0.3 * r), r * 0.45, self.px) * where
        self.dark = np.maximum(self.dark, k * shadow * (1 - head))
        self.lite = np.maximum(self.lite, 0.10 * head + hi * cap)

    def rect(self, u, v, cu, cv, hu, hv, where, inset=0.0, **kw):
        """Outline of a rectangle (an access panel or plate) in the face coordinates (u, v)."""
        du, dv = np.abs(u - cu) - (hu - inset), np.abs(v - cv) - (hv - inset)
        inside = np.maximum(du, dv)
        # signed so the lit side (+u / +v) gets the highlight on the outer line
        sgn = np.where(du > dv, np.sign(u - cu), np.sign(v - cv))
        self.seam(inside * sgn, where & (inside < 0.05), **kw)
        return inside

    def fill(self, mask, layer="dark", amount=1.0):
        arr = getattr(self, layer)
        setattr(self, layer, np.maximum(arr, amount * mask))


# ------------------------------------------------------------------------------------------- stencils
_FONT = {  # 3 x 5 stencil glyphs
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001010010",
    "8": "111101111101111", "9": "111101111001111", "A": "111101111101101", "R": "110101110101101",
    "-": "000000111000000", " ": "000000000000000", "B": "110101110101110", "C": "111100100100111",
}


def _text(u, v, text, u0, v0, h):
    """Mask of stencil text, left edge u0, baseline v0, cap height h (u to the right, v up)."""
    cell = h / 5.0
    m = np.zeros(u.shape, bool)
    for i, ch in enumerate(text):
        g = _FONT.get(ch, _FONT[" "])
        cu = ((u - (u0 + i * 4 * cell)) / cell)
        cv = ((v0 + h - v) / cell)
        iu, iv = np.floor(cu).astype(int), np.floor(cv).astype(int)
        ok = (iu >= 0) & (iu < 3) & (iv >= 0) & (iv < 5)
        idx = np.clip(iv, 0, 4) * 3 + np.clip(iu, 0, 2)
        bits = np.array([c == "1" for c in g])
        # stencil bridges: a thin gap in the middle of each cell row keeps the look of a sprayed stencil
        fu, fv = cu - iu, cv - iv
        solid = (fu > 0.08) & (fu < 0.98) & (fv > 0.06) & (fv < 0.96)
        m |= ok & bits[idx] & solid
    return m


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS) & (c.group == 0)
    skirt = body & (c.obj == OBJ_CHASSIS) & (c.group > 0)
    tur = body & np.isin(c.obj, [OBJ_TURRET, OBJ_LASER])
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)   # mirrored features: u runs forward on both sides

    # ---- hull deck and glacis
    deck = hull & c.top(0.9) & (z > -0.35)
    c.seam(_nearest(x, [1.95, 1.18, -1.18, -2.33]), deck & (ay < 1.70))
    c.seam(_nearest(ay, [1.06]) * sy, deck & (x < 1.9) & (x > -3.9))
    c.bolts(_periodic(ay, 0.24, 0.12), x - (-2.27), deck & (np.abs(x + 2.27) < 0.05))
    c.bolts(_periodic(x, 0.26, 0.0), (ay - 1.12), deck & (np.abs(ay - 1.12) < 0.05) & (x > -2.3) & (x < 1.9))
    # glacis and front deck: a grid of bolted plates
    gla = deck & (x > 1.95)
    c.seam(_nearest(x, [3.15]), gla & (ay < 1.70))
    c.seam(_nearest(ay, [0.62]) * sy, gla)
    c.bolts(_periodic(ay, 0.22, 0.11), x - 2.01, deck & (np.abs(x - 2.01) < 0.05) & (ay < 1.66))
    c.bolts(_periodic(ay, 0.22, 0.11), x - 3.21, deck & (np.abs(x - 3.21) < 0.05) & (ay < 1.66))
    c.bolts(_periodic(x, 0.22, 0.0), ay - 0.68, gla & (np.abs(ay - 0.68) < 0.05))
    c.bolts(_periodic(x, 0.22, 0.0), ay - 1.62, gla & (np.abs(ay - 1.62) < 0.05))
    # driver's hatch rim and the lifting eyes on the glacis
    r = np.hypot(x - 2.55, y)
    c.seam(r - 0.34, hull & (r < 0.42) & (z > -0.15))
    for ly in (-1.30, 1.30):
        c.bolts(x - 3.55, y - ly, deck, r=0.05, k=0.7)
    # engine access panels (geometry plates): hinge lines and their bolts
    acc = hull & c.top(0.9) & (x < -1.2) & (x > -2.2)
    c.seam(_nearest(ay, [0.32, 1.38]) * sy, acc)
    # grilles: deck grille slats across, rear exhaust grille slats horizontal, APU grille
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    slat = np.abs(_periodic(x, 0.075))
    c.fill(tg & (slat < 0.018), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(x, 0.075) - 0.03) < 0.008), "lite", 0.25)
    rg = gr & c.rear(0.7)
    c.fill(rg & (np.abs(_periodic(z, 0.06)) < 0.017), "dark", 0.95)
    c.fill(rg & (np.abs(_periodic(z, 0.06) - 0.028) < 0.007), "lite", 0.22)
    # bumper codes, front and rear (stencil, black: desert tan vehicles carry them dark)
    fr = hull & c.front(0.7) & (x > 3.8)
    c.fill(fr & _text(-y, z, "1-64AR", 0.42, -0.55, 0.11), "ink", 1.0)
    c.fill(fr & _text(-y, z, "A12", -1.25, -0.55, 0.11), "ink", 1.0)
    rr = (hull | skirt) & c.rear(0.7) & (x < -3.8)
    c.fill(rr & _text(y, z, "A12", 0.95, -0.12, 0.10), "ink", 1.0)

    # ---- side skirts: bolt rows along top and bottom, the heavy section's armour seam and bolt column, and the
    # coalition inverted V
    so = skirt & c.side(0.8) & (ay > 1.76)
    c.bolts(_periodic(x, 0.235, 0.05), z - (-0.13), so & (np.abs(z + 0.13) < 0.05))
    c.bolts(_periodic(x, 0.235, 0.05), z - (-0.885), so & (np.abs(z + 0.885) < 0.05))
    heavy = so & np.isin(c.group, [1, 2])
    c.seam(x - 2.68, heavy & (z < -0.08) & (z > -0.95))
    c.bolts(x - 2.60, _periodic(z, 0.19, -0.13), heavy & (np.abs(x - 2.60) < 0.05) & (z > -0.85) & (z < -0.2))
    c.seam(_nearest(z, [-0.50]), heavy & (x > 2.72) & (x < 3.70))
    vx, vz = x - 2.05, z + 0.64
    arm = np.abs(np.abs(vx) * 0.85 - vz * 1.0 * -1 - 0.0)
    v_shape = (np.abs(vz - (0.30 - np.abs(vx) * 1.1)) < 0.045) & (np.abs(vx) < 0.24) & (vz > -0.03)
    c.fill(heavy & v_shape, "ink", 1.0)
    # each thin panel a little different (they get replaced in service)
    rear_panels = so & (c.group >= 10)
    tint = ((c.group * 0.6180339) % 1.0 - 0.5) * 0.09
    c.lite = np.where(rear_panels, c.lite + np.clip(tint, 0, None), c.lite)
    c.dark = np.where(rear_panels, np.maximum(c.dark, np.clip(-tint, 0, None)), c.dark)
    # skirt panel lifting handles
    for hx in (-0.55, -1.85, 0.75):
        c.seam(z + 0.30, so & (np.abs(x - hx) < 0.11), w=0.018, k=0.7)

    # ---- turret
    tside = tur & c.side(0.6) & (z > 0.05) & (z < 0.87) & (ay > 1.6) & (ay < 1.86)
    c.bolts(_periodic(x, 0.27, 0.0), z - 0.76, tside & (np.abs(z - 0.76) < 0.05) & (x < 1.15) & (x > -1.9))
    c.seam(_nearest(x, [0.38, -0.80]), tside & (z > 0.32))
    c.seam(_nearest(z, [0.46]), tside & (x > 0.38) & (x < 1.15))
    # front cheeks: big bolted armour plates
    cheek = tur & (c.nx > 0.45) & (ay > 0.45) & (z > 0.05)
    c.bolts(_periodic(ay, 0.20, 0.0) * sy, z - 0.77, cheek & (np.abs(z - 0.77) < 0.05))
    c.bolts(_periodic(ay, 0.20, 0.0) * sy, z - 0.38, cheek & (np.abs(z - 0.38) < 0.05))
    c.seam(z - 0.57, cheek)
    # roof: seam behind the cheeks, centre weld, and the two ammunition blow-off panels on the bustle
    roof = tur & c.top(0.9) & (z > 0.8)
    c.seam(x - 1.22, roof & (x > 1.0))
    c.seam(y, roof & (x > -1.4) & (x < 1.2), w=0.008, k=0.45)
    for cy in (0.70, -0.70):
        inside = c.rect(x, y, -2.10, cy, 0.52, 0.52, roof)
        on = roof & (np.abs(inside + 0.06) < 0.04)
        c.bolts(np.where(np.abs(np.abs(x + 2.10) - 0.46) < 0.04, _periodic(y, 0.21, cy), _periodic(x, 0.21, -2.10)),
                np.where(np.abs(np.abs(x + 2.10) - 0.46) < 0.04, x - (-2.10 + 0.46 * np.sign(x + 2.10)),
                         y - (cy + 0.46 * np.sign(y - cy))), on, r=0.026)
    # hatch rims and hinges
    for hx_, hy_, hr in ((-0.85, -0.70, 0.40), (1.05, 0.70, 0.15)):
        r = np.hypot(x - hx_, y - hy_)
        c.seam(r - hr + 0.04, tur & c.top(0.8) & (r < hr + 0.02), w=0.009)
    c.rect(x, y, -0.55, 0.78, 0.475, 0.40, tur & c.top(0.8) & (z > 0.88), w=0.016)
    # stowage boxes on the turret sides: two webbing straps and the lid seam
    box = tur & (ay > 1.90) & (x < -0.80) & (x > -1.90)
    c.fill(box & (np.abs(_nearest(x, [-1.62, -1.08])) < 0.035), "strap", 1.0)
    c.seam(z - 0.57, box & c.side(0.8))
    c.bolts(_nearest(x, [-1.80, -0.90]), z - 0.52, box & c.side(0.8) & (np.abs(z - 0.52) < 0.05), r=0.03)
    # bustle rear plate: bolts
    brear = tur & c.rear(0.7) & (x < -2.8)
    c.bolts(_periodic(y, 0.24, 0.0), z - 0.70, brear & (np.abs(z - 0.70) < 0.05))

    # ---- gun: thermal sleeve straps and the sleeve's seam on top
    gun = body & (c.obj == OBJ_BARREL)
    c.seam(_periodic(x, 0.44, 0.10), gun & (x > 3.05) & (x < g["muzzle_x"] - 0.15), w=0.018, k=0.55)

    # ---- road wheels, idler: rim lip, bolt circle, hub shadow
    wheels = [(wx, g["wheel_z"]) for wx in g["road_x"]] + [(g["idler"][0], g["idler"][1])]
    wo = c.cov & c.side(0.8) & (ay > 1.60)
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x); uz = np.zeros_like(x)
    for wx, wz in wheels:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best); ux = np.where(sel, x - wx, ux); uz = np.where(sel, z - wz, uz)
    disc = wo & (best < 0.27) & np.isin(c.paint, [BODY])
    c.seam(best - 0.225, disc, w=0.018, k=0.7)
    c.seam(best - 0.115, disc, w=0.016, k=0.6)
    ang = np.arctan2(uz, ux)
    a10 = ((ang / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * 0.165
    c.bolts(a10, best - 0.165, disc & (np.abs(best - 0.165) < 0.04), r=0.026)
    tyre = wo & (best < 0.34) & (best > 0.24) & (c.paint == RUBBER)
    c.fill(tyre & (np.abs(best - 0.29) < 0.006), "lite", 0.10)

    # ---- team-colour parts: straps over the tarp and the bedrolls, outlines of the marking boards
    hc = c.cov & (c.obj >= OBJ_HC02) & (c.obj <= OBJ_HC05)
    tarp = hc & (c.obj == OBJ_HC04)
    c.fill(tarp & (np.abs(_nearest(y, [-1.10, -0.38, 0.38, 1.10])) < 0.03), "strap", 1.0)
    roll = tarp & (z > 0.70)
    c.fill(roll & (np.abs(_periodic(y, 0.95, 0.0) - 0.0) > 0.25) & (np.abs(np.abs(_periodic(y, 0.95, 0.0)) - 0.30) < 0.03), "strap", 1.0)
    boards = hc & np.isin(c.obj, [OBJ_HC02, OBJ_HC03]) & c.side(0.8)
    edge_d = np.minimum.reduce([np.abs(c.z - zz) for zz in (-0.50, -0.28, 0.40, 0.64, 0.56)])
    c.fill(boards & (edge_d < 0.02), "dark", 0.55)


# ------------------------------------------------------------------------------------------- compose
def _tone_match(v, sel):
    q = np.percentile(v[sel], [10, 25, 50, 75, 90])
    xp = np.concatenate([[min(0.0, q[0] - 1e-3)], q, [max(1.5, q[-1] + 1e-3)]])
    fp = np.concatenate([[0.0], TARGET_Q, [1.0]])
    return np.interp(v, xp, fp).astype(np.float32)


def _ramp(v):
    v = np.clip(v, 0, 1)
    return np.stack([np.interp(v, RAMP_POS, RAMP_COL[:, i]) for i in range(3)], -1).astype(np.float32)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    hc = variant.startswith("hc")
    cov = c.cov
    # light: sun on bevelled normals (edges catch it), sky (AO) and crevices (short AO)
    sky = 0.30 + 0.70 * c.ao ** 0.9
    crev = 0.35 + 0.65 * c.aos ** 1.3
    shade = (0.40 * sky + 0.85 * c.light) * crev
    # bright convex edges (worn paint, catching light) and a dark line where an edge turns away from the light
    shade = shade * (1 + 0.65 * c.edge * np.clip(c.light * 1.4, 0, 1)) - 0.25 * c.edge * np.clip(0.5 - c.light, 0, 1)
    # paint variation: big soft blotches and grime runs down vertical faces
    vert = np.clip(1 - np.abs(c.nz) * 1.4, 0, 1)
    shade *= 0.76 + 0.40 * c.nb
    # lower down is darker (the originals' panels fade from a light top edge into olive shadow)
    hg = 0.45 + 0.55 * np.clip((c.hz - 0.55) / 1.4, 0, 1)
    shade *= hg ** (0.35 + 0.65 * vert)
    # grime runs down vertical faces and ragged grime patches (the originals' brown-olive blotches)
    sn = _vnoise(c.x, c.y, c.z, 3.0, 3, seed=1, sz=0.12)
    runs = np.clip((sn - 0.50) * 4.5, 0, 1) * vert
    shade *= 1 - 0.50 * runs
    gn = _vnoise(c.x, c.y, c.z, 1.1, 5, seed=2)
    gm = np.clip((gn * 0.75 + c.nb * 0.25 - 0.50) / 0.10, 0, 1)
    shade *= 1 - 0.55 * gm
    # sides clearly darker than the tops (olive-grey sides, ivory tops, like the originals)
    shade *= 1 - 0.42 * vert
    c.grime = gm
    # painted detail
    shade = shade * (1 - c.dark) + c.lite * np.clip(shade + 0.2, 0, 1.2)

    body = cov & np.isin(c.paint, [BODY, TARP])
    visible = body & (c.nz > -0.3) & (c.hz > 0.25)
    v = _tone_match(shade, visible)
    col = _ramp(v)
    # slight olive / warm drift over the big blotches (the originals are not one flat colour)
    col *= (1 + 0.035 * (c.nm[..., None] - 0.5) * np.array([1.0, 0.4, -1.2], np.float32))

    # other paint classes: own colour, same light
    s = np.clip(shade, 0, 1.6)[..., None]
    other = {
        RUBBER: (0.13, 0.125, 0.115), METAL: (0.42, 0.40, 0.36), GLASS: (0.10, 0.17, 0.20),
        BLACK: (0.05, 0.05, 0.05), GRILLE: (0.36, 0.34, 0.29),
    }
    for p, rgb in other.items():
        m = (c.paint == p)[..., None]
        col = np.where(m, np.array(rgb, np.float32) * (0.35 + 0.9 * s), col)
    # glass: a light glint on the upper part, dark frame
    gl = (c.paint == GLASS)
    glint = gl & (np.abs(_periodic(c.x + c.z * 0.7 + c.y * 0.3, 0.5)) < 0.05)
    col = np.where(glint[..., None], col + 0.30, col)
    # lights: front lenses cream, tail lights red, both with a dark rim
    li = (c.paint == LIGHT)
    lens = np.where((c.x < 0)[..., None], np.array((0.62, 0.12, 0.08), np.float32), np.array((0.95, 0.90, 0.70), np.float32))
    col = np.where(li[..., None], lens * (0.55 + 0.45 * np.clip(s, 0, 1)), col)
    # webbing straps (olive drab) and stencils
    strap = c.strap[..., None]
    col = col * (1 - strap) + np.array((0.30, 0.29, 0.20), np.float32) * (0.5 + 0.6 * s) * strap
    ink = (c.ink * (1 - 0.35 * (c.speck > 0.72)))[..., None]
    col = col * (1 - 0.88 * ink) + np.array((0.05, 0.045, 0.04), np.float32) * 0.88 * ink

    # dust: lighter towards the ground and on the running gear, settled in the corners of top faces
    dust_col = np.array((0.70, 0.64, 0.52), np.float32)
    low = np.clip(1 - c.hz / 1.0, 0, 1) ** 1.6 * (0.45 + 0.55 * c.nb)
    settled = np.clip(c.nz, 0, 1) * np.clip(0.85 - c.aos, 0, 1) * 1.2 * c.nm
    d = np.clip(0.55 * low + settled, 0, 0.65)
    d = np.where(c.paint == GLASS, d * 0.2, d)
    d = np.where(c.paint == LIGHT, d * 0.4, d)
    col = col * (1 - d[..., None]) + dust_col * (0.55 + 0.45 * np.clip(s, 0, 1)) * d[..., None]
    # dark grime in recesses (the originals' brown blotches)
    grime = np.clip(0.75 - c.aos, 0, 1) * (0.4 + 0.8 * c.nm)
    col *= (1 - np.clip(grime, 0, 0.45))[..., None]
    # chipped paint on convex edges: dark primer showing through
    chips = cov & np.isin(c.paint, [BODY, TARP]) & (c.edge > 0.35) & (c.speck > 0.70)
    col = np.where(chips[..., None], col * 0.35 + np.array((0.16, 0.14, 0.11), np.float32) * 0.65, col)
    # dark outline where islands end on a sharp edge (the originals' black panel borders)
    rim = cov & ~_erode(cov, 3) & (c.edge > 0.25)
    col = np.where(rim[..., None], col * 0.30, col)

    if variant in ("damaged", "hulk", "hc_damaged"):
        frac = {"damaged": 0.45, "hc_damaged": 0.45, "hulk": 0.70}[variant]
        f = c.nm * 0.45 + c.nb * 0.25 + _vnoise(c.x, c.y, c.z, 0.9, 4, seed=5) * 0.30             + np.clip(0.8 - c.ao, 0, 1) * 0.06 + 0.04 * np.clip(1 - c.hz / 1.2, 0, 1)
        t = np.percentile(f[cov], 100 * (1 - frac))
        sc = np.clip((f - t) / 0.10 + 0.5, 0, 1)
        soot = np.array((0.06, 0.055, 0.05), np.float32)
        rust = np.array((0.38, 0.20, 0.08), np.float32)
        band = np.clip(1 - np.abs(sc - 0.5) * 2.2, 0, 1) * 0.7
        col = col * (1 - band[..., None]) + rust * (0.6 + 0.5 * np.clip(s, 0, 1)) * band[..., None]
        # the burnt layer still shows the shapes: soot over the shading, not instead of it
        col = col * (1 - 0.80 * sc[..., None]) + soot * 0.80 * sc[..., None] * (0.6 + 0.8 * np.clip(s, 0, 1))
        col += (0.08 * np.clip(c.nz, 0, 1) * sc * (c.speck > 0.6))[..., None]
        overall = {"damaged": 0.92, "hc_damaged": 0.92, "hulk": 0.80}[variant]
        col *= overall
    if hc:
        g = (col @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
        # team colour is multiplied in: keep it light, so the colour reads, with the shading on top
        g = 0.18 + 0.86 * g ** 0.85
        col = np.repeat(g, 3, -1)
    col = np.where(cov[..., None], col, _ramp(np.full(cov.shape, 0.5, np.float32)))
    return np.clip(col, 0, 1), c


def track_texture(size=256, damaged=False):
    """Tiling track texture: T-158 style links with rubber pads, steel end connectors and the centre guide
    horn, painted like the originals' treads (bright worn steel against near-black gaps).
    U along the track (4 links per repeat), V across the track."""
    u = (np.arange(size) + 0.5) / size
    v = (np.arange(size) + 0.5) / size
    U, V = np.meshgrid(u, v)
    link = (U * 4.0) % 1.0
    img = np.full((size, size), 0.16, np.float32)               # link body
    pad = (link > 0.12) & (link < 0.88) & (((V > 0.11) & (V < 0.42)) | ((V > 0.58) & (V < 0.89)))
    img[pad] = 0.10                                             # rubber pads
    # pad grooves
    img[pad & (np.abs(link - 0.5) < 0.03)] = 0.06
    gap = (link < 0.05) | (link > 0.95)
    img[gap] = 0.025
    conn = ((V < 0.10) | (V > 0.90) | ((V > 0.44) & (V < 0.56))) & ~gap & (link > 0.06) & (link < 0.94)
    img[conn] = 0.50
    # light on the top edge of each connector and the guide horn, dark on the trailing edge
    img[conn & (link < 0.16)] = 0.72
    img[conn & (link > 0.86)] = 0.30
    guide = (V > 0.43) & (V < 0.57) & (link > 0.30) & (link < 0.70)
    img[guide] = 0.58
    img[guide & (link < 0.38)] = 0.80
    img[guide & (link > 0.64)] = 0.32
    # end connector bolts
    bolt = conn & (np.abs(link - 0.5) < 0.05) & ((np.abs(V - 0.05) < 0.03) | (np.abs(V - 0.95) < 0.03))
    img[bolt] = 0.25
    col = img[..., None] * np.array((1.0, 0.96, 0.88), np.float32)[None, None]
    rng = np.random.default_rng(7)
    noise = rng.random((size, size)).astype(np.float32)
    blob = np.real(np.fft.ifft2(np.fft.fft2(noise) * np.exp(-((np.fft.fftfreq(size)[:, None] ** 2 + np.fft.fftfreq(size)[None] ** 2) * 900))))
    blob = (blob - blob.min()) / (np.ptp(blob) + 1e-6)
    dust = np.array((0.62, 0.55, 0.43), np.float32)
    a = (0.12 + 0.28 * blob * (0.7 + 0.3 * noise))[..., None] * np.where(gap, 0.3, 1.0)[..., None]
    col = col * (1 - a) + dust * a * (0.4 + 0.6 * img[..., None] / 0.8)
    if damaged:
        col = col * 0.45 + np.array((0.22, 0.12, 0.06), np.float32) * 0.12 * (noise[..., None] > 0.5)
    return np.clip(col, 0, 1)


# ------------------------------------------------------------------------------------------- iteration
if __name__ == "__main__":
    # python abrams_paint.py <bake.npz> <outdir>: paints the variants from saved bakes (for tuning, needs Pillow)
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
    Image.fromarray((track_texture() * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], "track.png"))


# ------------------------------------------------------------------------------------------- style 2
paint_v1 = paint
EMBLEM = (0.08, 0.365, 0.255)    # turret side: centre x, z and half height (metres)


def detail2(c):
    """Style 2 additions over detail(): the faction emblem on the turret sides, side numbers on the stowage boxes,
    a chevron on the turret rear."""
    import style
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    body = c.cov & (c.paint == BODY)
    tur = body & np.isin(c.obj, [OBJ_TURRET])
    tside = tur & c.side(0.7) & (ay > 1.6) & (ay < 1.86) & (z > 0.08) & (z < 0.62)
    ex, ez, er = EMBLEM
    u = (x - ex) * np.sign(y)
    style.emblem(c, u, z - ez, er, tside & (np.abs(x - ex) < er))
    box = tur & (ay > 1.90) & c.side(0.8) & (x < -0.82) & (x > -1.88)
    uu = -x * np.sign(y)      # reads left to right seen from outside on both sides
    style.text(c, uu, z, "B-23", 1.35, 0.27, 0.13, box & (y > 0), colour=style.BLACK_INK, align="center")
    style.text(c, uu, z, "B-23", -1.35, 0.27, 0.13, box & (y < 0), colour=style.BLACK_INK, align="center")
    brear = tur & c.rear(0.7) & (x < -2.8)
    style.chevron(c, y, z - 0.30, 0.30, brear & (np.abs(y) < 0.4))


def paint(maps, geo, variant="new"):
    """Style 2 (models/style.py): light tops, dark sides, bold lines, decals. variant as paint_v1."""
    import style
    c = style.Canvas(maps, geo)
    detail(c)
    c.dark = np.where(c.obj >= OBJ_HC02, 0.0, c.dark)    # style 1's board outlines: the boards are new
    detail2(c)
    return style.compose(c, variant, layers=[("us_tan", None)])
