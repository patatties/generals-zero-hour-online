"""Paints the armoured dozer's atlas in the shared realism style (style.py: the Zero Hour originals' stylised look,
US desert tan, bold panel lines, little grime, big value gap between tops and sides; pure numpy, no Blender).

The dozer's own detail: armour-plate seams and bolt rows on the hood and the cab, louvre and grille slots, the
spinning idler discs' bolt circle and lightening holes (they show the wheels turn), the moldboard scoured to bare
steel by the soil with a bright cutting edge. Decals at vanilla density, generic only: our USA star-in-shield emblem
on the hood sides, yellow / black hazard stripes on the fender noses, the radiator guard's top bar, the rear plate and
the ripper carriage, NO STEP and an arrow on the hood, unit numbers and a white chevron on the blade back, bumper
codes on the cab and the rear.

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from dozer.py.
Output: HxWx3 float images, top row first.
    python dozer_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import abrams_paint as ap
import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11))   # desert earth
from abrams_paint import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# bake order (dozer.py)
OBJ_CHASSIS, OBJ_ARMS, OBJ_BLADE, OBJ_TIRE, OBJ_RIM, OBJ_STACK, OBJ_HC01, OBJ_HC02, OBJ_HC03 = range(9)

# the look is the shared realism style (style.py: tones, lines, grime, dust, decals); the dozer's own:
SCHEME = "us_tan"             # US desert tan, like the Abrams
SCOUR = 1.0                   # bare steel on the moldboard


def hazard(u, v, where, period=0.16):
    """Yellow and black diagonal hazard stripes: (yellow, black) masks."""
    k = ((u + v) / period) % 1.0
    return where & (k < 0.5), where & (k >= 0.5)


def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    cx0, cx1, cz0, cz1 = g["cab"]
    hx0, hx1, hz = g["hood"]

    # ---- hood: armour plate seams, bolt rows along the top edges and the sides
    hood = ch & (x < hx0 + 0.01) & (x > hx1 - 0.01) & (ay < 0.95) & (z > 1.40) & (z < hz + 0.02)
    htop = hood & c.top(0.9)
    c.seam(_nearest(x, [0.10, -0.62]), htop & ((ay > 0.55) | (np.abs(x + 0.30) > 0.50)))
    c.bolts(_periodic(x, 0.22, 0.0), ay - 0.64, htop & (np.abs(ay - 0.64) < 0.05))
    hside = hood & c.side(0.8)
    c.bolts(_periodic(x, 0.22, 0.05), z - 2.50, hside & (np.abs(z - 2.50) < 0.05))
    c.bolts(_periodic(x, 0.22, 0.05), z - 1.55, hside & (np.abs(z - 1.55) < 0.05))
    c.seam(_nearest(x, [0.60, -0.84]), hside & (z > 1.6))
    # louvres on the hood sides (horizontal slots), intake grille on top (slots across), radiator grille (grid)
    gr = c.cov & (c.paint == GRILLE)
    sideg = gr & c.side(0.7)
    c.fill(sideg & (np.abs(_periodic(z, 0.075)) < 0.020), "dark", 0.92)
    c.fill(sideg & (np.abs(_periodic(z, 0.075) - 0.028) < 0.007), "lite", 0.25)
    topg = gr & c.top(0.7)
    c.fill(topg & (np.abs(_periodic(x, 0.07)) < 0.018), "dark", 0.92)
    c.fill(topg & (np.abs(_periodic(x, 0.07) - 0.026) < 0.007), "lite", 0.25)
    frg = gr & c.front(0.7)
    c.fill(frg & (np.abs(_periodic(z, 0.065)) < 0.018), "dark", 0.95)
    c.fill(frg & (np.abs(_periodic(y, 0.25)) < 0.020), "lite", 0.30)
    # radiator guard frame: heavy bolts
    guard = ch & c.front(0.7) & (x > 0.95)
    c.bolts(_periodic(y, 0.20, 0.0), z - 2.58, guard & (np.abs(z - 2.58) < 0.05))
    c.bolts(_periodic(z, 0.20, 0.0), ay - 0.86, guard & (np.abs(ay - 0.86) < 0.05) & (z < 2.5))

    # ---- cab: armour plate edges with bolt rows, door outline (left), inverted V on both doors
    cabm = ch & (x < cx0 + 0.02) & (x > cx1 - 0.02) & (z > cz0) & (z < cz1 + 0.02)
    cside = cabm & c.side(0.8) & (ay > 1.15)
    c.bolts(_periodic(x, 0.20, 0.0), z - 3.78, cside & (np.abs(z - 3.78) < 0.05))
    c.bolts(_periodic(x, 0.20, 0.0), z - 2.50, cside & (np.abs(z - 2.50) < 0.05))
    door = cside & (y > 0)
    c.rect(x, z, -1.62, 3.10, 0.48, 0.60, door, w=0.016)
    c.seam(_nearest(x, [-2.18]), cside & (y < 0) & (z > 2.45) & (z < 3.75))
    hs = ch & c.side(0.8) & (ay > 0.90) & (ay < 0.96) & (x < 0.56) & (x > -0.30)
    style.emblem(c, (x - 0.05) * sy, z - 2.24, 0.27, hs)
    cfront = cabm & (c.nx > 0.6)
    c.bolts(_periodic(y, 0.20, 0.0), z - 3.78, cfront & (np.abs(z - 3.78) < 0.05))
    c.seam(y, cfront & (z < 3.05), w=0.010, k=0.5)
    croof = ch & c.top(0.9) & (z > cz1 + 0.03) & (x < cx0) & (x > cx1 - 0.1)
    c.bolts(_periodic(x, 0.22, 0.0), ay - 1.12, croof & (np.abs(ay - 1.12) < 0.05))
    c.bolts(_periodic(y, 0.22, 0.0), x - (cx1 + 0.04), croof & (np.abs(x - cx1 - 0.04) < 0.05))
    r = np.hypot(x + 2.05, y + 0.55)
    c.seam(r - 0.26, croof & (r < 0.34), w=0.010)
    crear = cabm & c.rear(0.7)

    # ---- fenders: anti-slip tread plate (speckle) and edge bolts
    fen = ch & c.top(0.9) & (ay > 0.74) & (ay < 1.54) & (z > 1.8) & (z < 2.42)
    c.fill(fen & (c.speck > 0.66) & (np.abs(_periodic(x + y, 0.09)) < 0.012), "lite", 0.18)
    c.bolts(_periodic(x, 0.30, 0.0), ay - 1.47, fen & (np.abs(ay - 1.47) < 0.04))

    # ---- fuel tank and rear: straps, filler ring, codes
    tank = ch & (x < -2.64) & (x > -3.84) & (ay < 0.80) & (z > 1.5)
    c.fill(tank & c.top(0.8) & (np.abs(_nearest(x, [-2.85, -3.55])) < 0.035), "strap", 1.0)
    c.seam(z - 2.10, tank & c.side(0.8))
    rr = ch & c.rear(0.7) & (x < -3.80)
    c.bolts(_periodic(y, 0.22, 0.0), z - 0.62, rr & (np.abs(z - 0.62) < 0.05) & (ay < 0.75))

    # ---- track frames: bolt rows
    tf = ch & c.side(0.8) & (z > 0.36) & (z < 0.96) & (ay > 1.30) & (ay < 1.40)
    c.bolts(_periodic(x, 0.30, 0.0), z - 0.86, tf & (np.abs(z - 0.86) < 0.05))

    # ---- blade back: ribs and beams bolted, bumper code on the right half
    bl = body & (c.obj == OBJ_BLADE)
    bback = bl & (c.nx < -0.6)
    c.seam(z - (g["blade_zb"] + 1.86), bl & c.top(0.6), w=0.014, k=0.5)

    # ---- push arms: bolt rows along the top
    arm = body & (c.obj == OBJ_ARMS) & c.side(0.8)
    c.bolts(_periodic(x, 0.30, 0.0), z - 0.72, arm & (np.abs(z - 0.72) < 0.04) & (x < 1.9))

    # ---- idler discs (spinning): bolt circle, five lightening holes, hub ring
    fx, fz = g["fi"][0], g["fi"][2]
    disc = c.cov & (c.obj == OBJ_TIRE) & c.side(0.8)
    d = np.hypot(x - fx, z - fz)
    ang = np.arctan2(z - fz, x - fx)
    c.seam(d - 0.15, disc & (d < 0.30), w=0.014, k=0.7)
    a12 = ((ang / (2 * math.pi) * 12) % 1.0 - 0.5) * (2 * math.pi / 12) * 0.20
    c.bolts(a12, d - 0.20, disc & (np.abs(d - 0.20) < 0.04), r=0.022)
    a5 = ((ang / (2 * math.pi) * 5 + 0.5) % 1.0 - 0.5) * (2 * math.pi / 5) * 0.285
    hole = disc & (np.hypot(a5, d - 0.285) < 0.050)
    c.fill(hole, "dark", 0.95)
    c.seam(d - (g["disc_r"] - 0.02), disc, w=0.012, k=0.6)
    rimf = c.cov & (c.obj == OBJ_RIM) & c.side(0.8)
    c.seam(np.hypot(x - fx, z - fz) - (g["idl_r"] - 0.06), rimf, w=0.014, k=0.6)

    # ---- decals at vanilla density: hazard stripes on the fender noses, the radiator guard's top bar, the rear
    # plate's lower band and the ripper carriage; NO STEP on the hood, unit number on the guard, arrows at the
    # lifting eyes, a chevron on the blade back
    c.hy = np.zeros(c.cov.shape, bool)
    c.hk = np.zeros(c.cov.shape, bool)

    def haz(where, u, v, period=0.16):
        yy, kk = hazard(u, v, where, period)
        c.hy |= yy
        c.hk |= kk
    fn = ch & (ay > 0.74) & (ay < 1.53) & (x > -0.80) & (x < -0.44) & (c.nz > 0.5) & (z > 1.85)
    haz(fn, x * 1.0, ay)
    haz(ch & c.front(0.7) & (x > 1.0) & (z > 2.54) & (z < 2.71), y * sy, z)
    haz(ch & c.rear(0.7) & (x < -3.88) & (z > 0.55) & (z < 0.85), y, z)
    haz(ch & c.rear(0.7) & (x < -5.0) & (z > 0.80) & (z < 1.50) & (ay > 0.16), y, z, 0.14)
    htop2 = ch & c.top(0.9) & (z > hz - 0.1) & (x > 0.15) & (x < 0.66) & (ay < 0.62)
    style.no_step(c, y, -x, -0.25, -0.50, 0.09, htop2)
    style.text(c, -y, z, "21", -1.30, g["blade_zb"] + 1.05, 0.18, bback)
    style.text(c, -y, z, "B-3", 0.40, g["blade_zb"] + 1.05, 0.18, bback)
    style.text(c, -y, z, "A12", 0.0, 2.20, 0.12, rr & (ay < 0.62), align="center")
    style.text(c, -y, z, "A12", 0.0, 2.62, 0.13, crear, align="center")
    style.arrow(c, y * sy, -x, 0.14, ch & c.top(0.9) & (np.abs(x - 0.42) < 0.12) & (np.abs(ay - 0.30) < 0.10) & (z > hz - 0.1))
    style.chevron(c, -y, z - (g["blade_zb"] + 1.30), 0.40, bback, colour=style.WHITE)

    # ---- team-colour parts: outlines of the boards
    hc = c.cov & (c.obj >= OBJ_HC01)
    edge_d = c.edge
    c.fill(hc & (edge_d > 0.5), "dark", 0.35)


# ------------------------------------------------------------------------------------------- compose
def _blade_steel(c, col, s):
    """The moldboard scoured to bare steel by the soil (vertical scratches, brightest at the bottom), the cutting edge
    bright worn steel, the hazard stripes (yellow / black)."""
    g = c.geo
    sh = np.clip(s, 0, 1.6)
    bl = c.cov & (c.obj == OBJ_BLADE) & (c.nx > 0.25) & (c.paint == BODY)
    hb = np.clip((c.z - g["blade_zb"]) / g["blade_h"], 0, 1)
    scour = np.clip(1.05 - hb * 1.1, 0, 1) * (0.60 + 0.40 * c.nb)
    scratch = 0.85 + 0.30 * c.streak
    steel = np.array((0.62, 0.60, 0.56), np.float32) * (0.45 + 0.75 * np.clip(sh, 0, 1.2))[..., None] * scratch[..., None]
    w = (bl * np.clip(SCOUR * scour * 1.2, 0, 0.92))[..., None]
    col = col * (1 - w) + steel * w
    edge = bl & (c.z < g["blade_zb"] + 0.15)
    col = np.where(edge[..., None], np.array((0.82, 0.80, 0.75), np.float32) * (0.55 + 0.5 * np.clip(sh, 0, 1))[..., None], col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = style.Canvas(maps, geo)
    detail(c)
    c.decal(c.hy, style.YELLOW)
    c.decal(c.hk, style.BLACK_INK)
    img, c = style.compose(c, variant, layers=[(SCHEME, None)], extra=_blade_steel, weather=WEATHER)
    if variant == "hulk":   # glass blown out / blackened
        img = np.where((c.paint == GLASS)[..., None], img * 0.3, img)
    return img, c


def track_texture(size=256, damaged=False):
    """Tiling dozer track: plain steel shoes with one tall grouser bar each (no rubber pads), link rails and pins at
    the edges; worn bright on the grouser tips, dark in the gaps, caked with dust. U along the track (4 shoes per
    repeat), V across."""
    u = (np.arange(size) + 0.5) / size
    v = (np.arange(size) + 0.5) / size
    U, V = np.meshgrid(u, v)
    link = (U * 4.0) % 1.0
    img = np.full((size, size), 0.30, np.float32)                   # shoe plate
    img[(link > 0.10) & (link < 0.22)] = 0.18                      # shadow in front of the grouser
    grouser = (link > 0.22) & (link < 0.40)
    img[grouser] = 0.55
    img[(link > 0.22) & (link < 0.28)] = 0.80                      # worn tip
    img[(link > 0.40) & (link < 0.47)] = 0.20
    gap = (link < 0.04) | (link > 0.96)
    img[gap] = 0.03
    rails = (V < 0.12) | (V > 0.88)
    img[rails & ~gap] = 0.38
    img[rails & ~gap & (link < 0.10)] = 0.62
    pins = rails & (np.abs(link - 0.07) < 0.03) & ((np.abs(V - 0.06) < 0.03) | (np.abs(V - 0.94) < 0.03))
    img[pins] = 0.15
    bolts = ~rails & (np.abs(link - 0.70) < 0.03) & (np.abs(np.abs(V - 0.5) - 0.24) < 0.03)
    img[bolts] = 0.12
    col = img[..., None] * np.array((1.0, 0.96, 0.88), np.float32)[None, None]
    rng = np.random.default_rng(11)
    noise = rng.random((size, size)).astype(np.float32)
    blob = np.real(np.fft.ifft2(np.fft.fft2(noise) * np.exp(-((np.fft.fftfreq(size)[:, None] ** 2
                                                               + np.fft.fftfreq(size)[None] ** 2) * 900))))
    blob = (blob - blob.min()) / (np.ptp(blob) + 1e-6)
    dust = np.array((0.64, 0.57, 0.45), np.float32)
    a = (0.22 + 0.36 * blob * (0.7 + 0.3 * noise))[..., None] * np.where(gap, 0.4, 1.0)[..., None]
    a = a * np.where(grouser & (link < 0.28), 0.3, 1.0)[..., None]
    col = col * (1 - a) + dust * a * (0.45 + 0.55 * img[..., None] / 0.8)
    if damaged:
        col = col * 0.45 + np.array((0.22, 0.12, 0.06), np.float32) * 0.12 * (noise[..., None] > 0.5)
    return np.clip(col, 0, 1)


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
    Image.fromarray((track_texture() * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], "track.png"))
