"""Paints the Stryker / Leonidas HPM atlas in the painted-light style of Zero Hour's USA vehicles (pure numpy).

The shared style 2 (style.py: Canvas, compose, the "us_tan" scheme, decals): ivory tops, dark olive sides, bold
panel lines, little grime. Stryker detail drawn here: the bolt-on armour tiles with their bolt rows, roof plates and
hatch rims, the glacis plates, the rear ramp and its door, wheel nuts; the array face as a tiled aperture (dark grey
elements in a lighter grid, own colour via compose's extra), the power module's louvres, door seams and fan guards.
Decals (generic, our own): the USA emblem on each side, the vehicle number "C12", the coalition chevron, a tactical
sign, bumper codes front and rear, "NO STEP" on the array housing, "HPM" on the power module, hazard stripes on the
mount base. The tyre tread texture (tyre_texture) is separate: it scrolls on the TREADS meshes.

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from leonidas.py.
Output: HxWx3 float images, top row first.
    python leonidas_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34), grime_rgb=(0.22, 0.17, 0.11))   # desert earth
from style import Canvas, _aa, _nearest, _periodic, _vnoise, _erode

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
# bake order (leonidas.py)
(OBJ_CHASSIS, OBJ_WHEELS, OBJ_EMITTER, OBJ_MOUNT, OBJ_POWER, OBJ_BIN, OBJ_SENSOR, OBJ_RIMS,
 OBJ_HC01, OBJ_HC01B, OBJ_HC02, OBJ_HC03) = range(12)


def _face_coords(c):
    """(b, cc): coordinates on the array face (b to the left, cc up the face) from its centre, metres."""
    g = c.geo
    bx, by, bz = g["beam"]
    p = g["pitch"]
    b = c.y - by
    cc = -(c.x - bx) * math.sin(p) + (c.z - bz) * math.cos(p)
    return b, cc


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS) & (c.group == 0)
    tile = body & (c.obj == OBJ_CHASSIS) & (c.group >= 10)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    roof = g["roof"]
    zf = g["zf"]
    L = g["len2"]

    # ---- roof: plate seams, the welded centre joint, bolt rows along the edges, hatch rims
    deck = hull & c.top(0.9) & (z > roof - 0.02) & (z < roof + 0.02)
    c.seam(_nearest(x, [1.25, -0.42, -2.60]), deck)
    c.seam(_nearest(ay, [0.98]) * sy, deck & (x < 1.9))
    c.bolts(_periodic(x, 0.25, 0.0), ay - 1.09, deck & (np.abs(ay - 1.09) < 0.04))
    for hx_, hy_, hr in ((1.55, 0.62, 0.30), (0.92, -0.58, 0.36)):
        r = np.hypot(x - hx_, y - hy_)
        c.seam(r - hr - 0.03, hull & c.top(0.8) & (r < hr + 0.08), w=0.012)
        c.seam(r - hr + 0.05, hull & c.top(0.8) & (r < hr), w=0.009, k=0.5)
    # ---- glacis: bolted plate lines, the edges' bolt rows
    gla = hull & (c.nz > 0.5) & (c.nx > 0.35)
    c.seam(_nearest(ay, [0.30]) * sy, gla & (x > 2.2))
    c.seam(x - 2.95, gla, w=0.016)
    c.bolts(_periodic(ay, 0.22, 0.11), x - 2.0, gla & (np.abs(x - 2.0) < 0.05) & (ay < 1.1))
    c.bolts(_periodic(ay, 0.22, 0.11), x - 3.38, gla & (np.abs(x - 3.38) < 0.05) & (ay < 1.0))
    # ---- upper hull sides between the tiles: horizontal weld, bolts at the fender line
    hs = hull & c.side(0.8) & (z > zf) & (z < roof)
    c.seam(z - (zf + 0.04), hs, w=0.012, k=0.5)
    c.bolts(_periodic(x, 0.30, 0.0), z - (zf + 0.04), hs & (np.abs(z - zf - 0.04) < 0.04))
    # lower hull side and rear box
    lo = hull & c.side(0.8) & (z < zf) & (ay < 1.32)
    c.seam(_nearest(x, [2.88, -2.78]), lo, w=0.014)
    # ---- armour tiles: inset outline, four corner bolts and a bolt row top and bottom, each tile its own tint
    so = tile & c.side(0.6) & (ay > 1.15)
    tx = g["tile_x"]
    z0, z1 = g["tile_z"]
    k = np.clip(c.group % 10, 0, 4)
    cx = (np.take(np.array(tx[1:]), k) + np.take(np.array(tx[:-1]), k)) / 2
    hx = (np.take(np.array(tx[:-1]), k) - np.take(np.array(tx[1:]), k)) / 2 - 0.02
    cz, hz = (z0 + z1) / 2, (z1 - z0) / 2
    c.rect(x * sy, z, cx * sy, cz, hx, hz, so, inset=0.05, w=0.012, k=0.55)
    for zz in (z0 + 0.09, z1 - 0.09):
        c.bolts(_periodic(x - cx, 0.20, 0.0), z - zz, so & (np.abs(z - zz) < 0.04) & (np.abs(x - cx) < hx - 0.06))
    tint = ((c.group * 0.6180339) % 1.0 - 0.5) * 0.08
    c.lite = np.where(so, c.lite + np.clip(tint, 0, None), c.lite)
    c.dark = np.where(so, np.maximum(c.dark, np.clip(-tint, 0, None)), c.dark)
    # ---- rear: the ramp (outline, hinge, troop door with its handle), bumper codes front and rear
    rear = (hull | tile) & c.rear(0.7) & (x < -L + 0.05)
    c.rect(-y, z, 0.0, 1.32, 0.67, 0.54, rear, w=0.016)
    c.rect(-y, z, -0.30, 1.38, 0.24, 0.40, rear, w=0.014, k=0.6)
    c.seam(z - 0.80, rear & (ay < 0.6), w=0.012)
    c.bolts(-y - (-0.10), z - 1.40, rear, r=0.03)
    nose = hull & (c.nx > 0.3) & (c.nz < 0.3) & (z < zf + 0.05) & (x > 2.9)

    # ---- wheels: rim lip, ten wheel nuts, hub ring
    whl = c.cov & (c.obj == OBJ_WHEELS)
    face = whl & (c.paint == BODY) & c.side(0.8) & (ay > 1.28)
    axles = g["axles"]
    wz = g["wz"]
    best = np.full(x.shape, 9.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    for wx in axles:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wz, uz)
    c.seam(best - 0.245, face, w=0.016, k=0.65)
    c.seam(best - 0.150, face, w=0.012, k=0.5)
    ang = np.arctan2(uz, ux)
    a10 = ((ang / (2 * math.pi) * 10) % 1.0 - 0.5) * (2 * math.pi / 10) * 0.19
    c.bolts(a10, best - 0.19, face & (np.abs(best - 0.19) < 0.035), r=0.022)
    side_wall = whl & (c.paint == RUBBER)
    c.fill(side_wall & (np.abs(best - 0.50) < 0.006), "lite", 0.10)

    # ---- power module: door seams, louvre slats, fan guards, the deck rails' bolts
    pw = c.cov & (c.obj == OBJ_POWER)
    x0, x1, w, h = g["pwr"]
    pside = pw & (c.paint == BODY) & c.side(0.8)
    c.seam(_nearest(x, [x0 + 0.48, x0 + 0.96]), pside, w=0.012)
    c.bolts(_periodic(x, 0.18, 0.0), z - (roof + 0.42), pside & (np.abs(z - roof - 0.42) < 0.03), r=0.018)
    ptop = pw & (c.paint == BODY) & c.top(0.8)
    c.rect(x, y, (x0 + x1) / 2, 0.12, (x1 - x0) / 2 - 0.12, 0.46, ptop, w=0.012)
    gr = c.cov & (c.paint == GRILLE)
    sideg = gr & c.side(0.6)
    c.fill(sideg & (np.abs(_periodic(z, 0.045)) < 0.013), "dark", 0.92)
    c.fill(sideg & (np.abs(_periodic(z, 0.045) - 0.018) < 0.006), "lite", 0.25)
    frontg = gr & (np.abs(c.nx) > 0.6)
    c.fill(frontg & (np.abs(_periodic(z, 0.045)) < 0.013), "dark", 0.92)
    topg = gr & c.top(0.6)
    fan = topg & (pw)
    c.fill(fan & ((np.abs(_periodic(x, 0.05)) < 0.010) | (np.abs(_periodic(y, 0.05)) < 0.010)), "dark", 0.85)
    glac = topg & ~pw
    c.fill(glac & (np.abs(_periodic(y, 0.06)) < 0.016), "dark", 0.92)
    c.fill(glac & (np.abs(_periodic(y, 0.06) - 0.025) < 0.006), "lite", 0.22)

    # ---- the emitter: frame bolts on the face lip, housing seams and the back grille's slats
    em = c.cov & (c.obj == OBJ_EMITTER) & (c.paint == BODY)
    fb, fc = _face_coords(c)
    pw_, ph_ = g["panel"][0] / 2, g["panel"][1] / 2
    lip = em & (c.nx > 0.8)
    c.bolts(_periodic(fb, 0.18, 0.0), fc - (ph_ - 0.035), lip & (np.abs(fc - ph_ + 0.035) < 0.03), r=0.016)
    c.bolts(_periodic(fb, 0.18, 0.0), fc + (ph_ - 0.035), lip & (np.abs(fc + ph_ - 0.035) < 0.03), r=0.016)
    c.bolts(np.abs(fb) - (pw_ - 0.035), _periodic(fc, 0.18, 0.0), lip & (np.abs(np.abs(fb) - pw_ + 0.035) < 0.03),
            r=0.016)
    hsg = em & (c.nx < -0.5)
    c.seam(_nearest(fb, [-0.35, 0.35]), hsg, w=0.012)
    backg = gr & (c.obj == OBJ_EMITTER)
    c.fill(backg & (np.abs(_periodic(fb, 0.05)) < 0.013), "dark", 0.92)
    # ---- mount: bolt circle on the turntable, the base box's access plate
    mt = c.cov & (c.obj == OBJ_MOUNT)
    xt = g["beam"][0] - 0.20 * math.cos(g["pitch"])
    r = np.hypot(x - xt, y - g["yc"])
    c.bolts(((np.arctan2(y - g["yc"], x - xt) / (2 * math.pi) * 24) % 1.0 - 0.5) * 0.115, r - 0.44,
            mt & c.top(0.8) & (np.abs(r - 0.44) < 0.03), r=0.018)
    c.seam(_nearest(x, [-2.2]), mt & c.side(0.8) & (z < roof + 0.22), w=0.012)
    # ---- bin: lid seam, straps
    bn = c.cov & (c.obj == OBJ_BIN) & (c.paint == BODY)
    c.seam(z - (roof + 0.42), bn & ~c.top(0.8), w=0.012)
    c.fill(bn & (np.abs(_nearest(y, [-0.92, -0.32])) < 0.03), "strap", 1.0)

    # ---- decals, at the originals' density (style.py): the emblem on each side, the vehicle number, the coalition
    # chevron, a tactical sign, "NO STEP" on the array housing, hazard stripes on the mount base, codes front and rear
    ts = tile & c.side(0.6) & (ay > 1.15)
    uu = -x * sy                                        # reads left to right seen from either side
    tk = c.group % 10
    style.emblem(c, x - 1.02, z - 1.83, 0.24, ts & (tk == 1))
    style.text(c, uu, z, "C12", np.where(sy > 0, -2.05, 2.05), 1.68, 0.30, ts & (tk == 0), align="center")
    style.chevron(c, x + 1.15, z - 1.78, 0.34, ts & (tk == 3))
    style.tactical(c, x + 2.40, z - 1.86, 0.17, 0.11, ts & (tk == 4), colour=style.WHITE)
    hs_top = c.cov & (c.obj == OBJ_EMITTER) & (c.paint == BODY) & c.top(0.8)
    style.no_step(c, -(y - g["yc"]), x, -0.27, g["beam"][0] - 0.51, 0.08, hs_top)
    base = mt & c.side(0.6) & (z < roof + 0.21) & (z > roof + 0.02)
    style.hazard(c, np.where(np.abs(c.ny) > 0.7, x, y) - np.where(np.abs(c.ny) > 0.7, xt, g["yc"]), z - (roof + 0.11),
                 0.6, 0.09, base, width=0.09)
    style.text(c, -y, z, "C12", 0.0, 1.62, 0.14, rear, colour=style.WHITE, align="center")
    style.chevron(c, -y - 0.42, z - 1.62, 0.20, rear, colour=style.WHITE)
    style.text(c, y, z, "2-14", -0.75, 0.80, 0.11, nose, align="center")
    style.text(c, y, z, "C12", 0.75, 0.80, 0.11, nose, align="center")
    pside = pw & (c.paint == BODY) & c.side(0.8)
    style.text(c, uu, z, "HPM", np.where(sy > 0, 0.15, -0.15), roof + 0.12, 0.10, pside & (x > -0.33), colour=style.RED,
               align="center")
    style.stripe(c, pw & (c.paint == BODY) & c.front(0.7) & (np.abs(z - (roof + 0.43)) < 0.025), style.YELLOW)

    # ---- team-colour parts: straps over the tarps and the air panel's edge, outlines of the boards
    hc = c.cov & (c.obj >= OBJ_HC01)
    tarp = hc & (c.obj == OBJ_HC03)
    c.fill(tarp & (np.abs(_nearest(y, [0.32, 0.82])) < 0.03), "strap", 1.0)
    panel = hc & (c.obj == OBJ_HC01) & c.top(0.8)
    c.fill(panel & ((np.abs(np.abs(x - 0.50) - 0.33) < 0.02) | (np.abs(np.abs(y - 0.62) - 0.37) < 0.02)), "dark", 0.45)
    c.bolts(np.abs(x - 0.50) - 0.31, np.abs(y - 0.62) - 0.35, panel, r=0.02, k=0.4)
    boards = hc & (c.obj == OBJ_HC02)
    c.fill(boards & (_erode(boards, 2) == 0), "dark", 0.5)


# ------------------------------------------------------------------------------------------- compose
def _aperture(c, col, s, variant):
    """The array face: dark grey radiating elements in a lighter grid (0.15 m pitch), a highlight on each element's lit
    edge, so the face reads as a tiled phased array and not as a hole. The hulk's rims: burnt right out."""
    ap_m = c.cov & (c.obj == OBJ_EMITTER) & (c.paint == BLACK)
    fb, fc = _face_coords(c)
    eb, ec = _periodic(fb, 0.15, 0.075), _periodic(fc, 0.15, 0.075)
    grid = (np.abs(eb) > 0.058) | (np.abs(ec) > 0.058)
    lit_edge = (~grid) & ((ec > 0.042) | (eb > 0.042))
    elem = np.hypot(eb, ec) < 0.024
    a_col = np.where(grid[..., None], np.array((0.52, 0.52, 0.48), np.float32), np.array((0.24, 0.25, 0.245), np.float32))
    a_col = np.where(lit_edge[..., None], a_col * 1.40, a_col)
    a_col = np.where(elem[..., None], np.array((0.12, 0.125, 0.12), np.float32), a_col)
    a_shade = (0.60 + 0.50 * np.clip(c.light, 0, 1)) * (0.65 + 0.35 * c.ao)
    col = np.where(ap_m[..., None], a_col * a_shade[..., None], col)
    if variant == "hulk":
        rims = c.cov & (c.obj == OBJ_RIMS)
        col = np.where(rims[..., None], col * 0.35 + np.array((0.07, 0.06, 0.05), np.float32) * 0.65, col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    body = c.cov & np.isin(c.paint, [BODY, TARP]) & (c.obj != OBJ_RIMS)
    visible = body & (c.nz > -0.3) & (c.hz > 0.25)
    return style.compose(c, variant, layers=[("us_tan", None)], visible=visible,
                         extra=lambda c_, col, s: _aperture(c_, col, s, variant), weather=WEATHER)


def tyre_texture(size=256, damaged=False):
    """Tiling tyre tread (Michelin XML-like off-road pattern): directional lug pairs in a chevron, shoulder lugs, a
    narrow centre rib; U around the tyre (6 lug pairs per repeat, leonidas.TYRE_REPEATS repeats per turn), V across the
    tread (0 and 1 = the shoulders). Painted like the originals' treads: lit lug tops, near-black grooves, dust."""
    u = (np.arange(size) + 0.5) / size
    v = (np.arange(size) + 0.5) / size
    U, V = np.meshgrid(u, v)
    dv = np.abs(V - 0.5)
    phase = (U * 6.0 + dv * 1.1) % 1.0
    lug = (phase < 0.46) & (dv > 0.035) & (dv < 0.47)
    img = np.full((size, size), 0.055, np.float32)          # grooves
    img[lug] = 0.17
    img[lug & (phase < 0.08)] = 0.27                        # the leading edge catches the light
    img[lug & (phase > 0.40)] = 0.11
    rib = dv < 0.035
    img[rib] = 0.15
    img[rib & ((U * 12.0) % 1.0 < 0.12)] = 0.06            # sipes in the centre rib
    shoulder = dv > 0.44
    img[shoulder] = np.where(lug[shoulder], 0.19, 0.09)
    col = img[..., None] * np.array((1.0, 0.97, 0.92), np.float32)[None, None]
    rng = np.random.default_rng(11)
    noise = rng.random((size, size)).astype(np.float32)
    blob = np.real(np.fft.ifft2(np.fft.fft2(noise) * np.exp(-((np.fft.fftfreq(size)[:, None] ** 2
                                                                + np.fft.fftfreq(size)[None] ** 2) * 900))))
    blob = (blob - blob.min()) / (np.ptp(blob) + 1e-6)
    dust = np.array((0.62, 0.55, 0.43), np.float32)
    a = (0.18 + 0.32 * blob * (0.7 + 0.3 * noise))[..., None] * np.where(lug | rib, 1.0, 0.55)[..., None]
    col = col * (1 - a) + dust * a * (0.45 + 0.6 * img[..., None] / 0.27)
    if damaged:
        col = col * 0.50 + np.array((0.20, 0.11, 0.05), np.float32) * 0.10 * (noise[..., None] > 0.5)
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
    Image.fromarray((tyre_texture() * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], "tyre.png"))
