"""Paints the F-22A Raptor atlas in the Zero Hour style (style.py, "style 2"; pure numpy).

Air-superiority two-tone: light grey (air_grey) with big soft blotches of a darker grey (air_dark) from 3D noise in
model space, as the real FS 36375 / 36170 scheme. Detail: panel seams (radome, bay and gear doors with the F-22's
sawtooth ends, flaperon / aileron / leading-edge flap lines, rudders, stabilator hinge), the gold canopy, pale green
formation-light strips, a heat-tinted nozzle. Decals (generic, style.py's): our USA emblem on both intakes and both
upper wings, a big "AF" tail code with a serial on the fins, a yellow fin band under the team-colour fin tops, NO
STEP on the wing roots, a yellow rescue arrow by the cockpit, red intake warning chevrons, walkway lines on the spine.
King Raptor ('ag', 'ag_damaged'): more of the dark grey, yellow / black checker bands on the fins, a yellow chevron on
the spine, and its AIM-120s white with a yellow and a brown band.

    python f22_paint.py <bake.npz> <outdir> [variants]      (paints from saved bakes, for tuning; needs Pillow)
"""
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_STORES, OBJ_HC = range(4)
G_WING_L, G_WING_R, G_FIN_L, G_FIN_R, G_STAB_L, G_STAB_R, G_CANOPY, G_INTAKE, G_NOZZLE = 1, 2, 3, 4, 5, 6, 7, 8, 9
G_AG_PYLON = 20
FORMATION = (0.72, 0.88, 0.50)
GOLD = (0.50, 0.40, 0.16)


def wing_le(y):
    return 8.0 + (np.abs(y) - 1.7) * 0.90


def wing_te(y):
    return 15.4 - (np.abs(y) - 1.7) * 0.30


def detail(c: Canvas, ag=False):
    x, y, z = c.x, c.y, c.z
    s = -x                                  # station (metres aft of the nose)
    ay, sy = np.abs(y), np.sign(y)
    body = c.cov & (c.paint == BODY)
    fuse = body & (c.obj == OBJ_FUSE)
    wobj = body & (c.obj == OBJ_WINGS)
    wing = wobj & np.isin(c.group, [G_WING_L, G_WING_R])
    fin = wobj & np.isin(c.group, [G_FIN_L, G_FIN_R])
    stab = wobj & np.isin(c.group, [G_STAB_L, G_STAB_R])
    hcw = c.cov & (c.obj == OBJ_HC)
    top = c.top(0.6)
    under = c.nz < -0.6

    # ---- fuselage panel lines: radome joint, frames, the spine centre line
    c.seam(_nearest(s, [2.35, 7.6, 10.0, 12.8, 15.1]), fuse & (c.group == 0) & (s < 16.4))
    c.seam(y, fuse & (c.group == 0) & top & (s > 7.4) & (s < 16.0), w=0.010)
    # walkway lines either side of the spine (dashed)
    walk = fuse & top & (s > 7.6) & (s < 12.4) & (np.abs(_periodic(s, 0.5)) < 0.17)
    c.fill(walk & (np.abs(ay - 0.62) < 0.022), "dark", 0.9)
    # belly: main weapons bay doors with sawtooth ends, the side bays, the nose gear doors
    saw = 0.10 * np.abs(_periodic(y, 0.30)) / 0.15
    bay = fuse & under & (c.group == 0)
    c.rect(y, s, 0.0, 8.6, 0.66, 2.1, bay, w=0.014)
    c.seam(y, bay & (np.abs(s - 8.6) < 2.1), w=0.012)
    c.seam(s - (6.5 - saw), bay & (np.abs(y) < 0.66) & (np.abs(s - 6.5) < 0.2), w=0.012)
    c.seam(s - (10.7 + saw), bay & (np.abs(y) < 0.66) & (np.abs(s - 10.7) < 0.2), w=0.012)
    c.rect(y, s, 0.0, 3.6, 0.22, 0.75, bay, w=0.012)
    ib = c.cov & (c.group == G_INTAKE) & under            # intake bottoms: side weapons bays
    c.rect(ay, s, 1.0, 7.6, 0.24, 0.9, ib, w=0.012)
    # sides: access panels on the intakes, a gun port over the right intake
    side = (fuse & np.isin(c.group, [0, 8])) & c.side(0.5)
    c.rect(s, z, 9.0, -0.35, 0.40, 0.22, side & (z < 0.15), w=0.012)
    gun = fuse & (y < 0) & (np.abs(s - 6.9) < 0.35) & (np.abs(z - 0.26) < 0.05)
    c.fill(gun, "dark", 0.95)
    # canopy frame line at the sill
    c.fill(c.cov & (c.group == G_CANOPY) & (np.abs(z - (np.interp(s, [2.45, 4.5, 7.3], [0.64, 0.76, 0.85]))) < 0.03),
           "dark", 0.8)

    # ---- wings: flaperons, ailerons, leading-edge flaps, the tip break
    wt = wing & (np.abs(c.nz) > 0.5)
    c.seam(s - (wing_te(y) - 0.85), wt & (ay > 1.95) & (ay < 4.7))
    c.seam(s - (wing_te(y) - 0.70), wt & (ay > 4.7))
    c.seam(ay - 4.7, wt & (s > wing_te(y) - 0.85))
    c.seam(s - (wing_le(y) + 0.55), wt & (ay > 2.4))
    c.seam(ay - 2.0, wt & (s > wing_le(y)))
    c.bolts(_periodic(s, 0.35, 0.0), ay - 2.08, wt & top & (np.abs(ay - 2.08) < 0.04) & (s > 9.0) & (s < 14.6))
    # ---- fins: rudder hinge, a light at the tip; stabilators: the pivot
    h = (z - 0.42) / np.cos(np.radians(c.geo["cant"]))
    c.seam(s - (12.7 + 0.42 * h + 3.6 - 2.15 * h / 2.6 - 0.75), fin & (h > 0.15) & (h < 1.8))
    c.seam(_nearest(s, [16.2]), stab, w=0.012)

    # ---- decals
    # emblem on the intake sides (seen from the side and the RTS camera) and on both upper wings
    isd = fuse & (c.group == G_INTAKE) & c.side(0.55)
    style.emblem(c, -np.sign(c.ny) * (x + 7.4), z + 0.33, 0.36, isd)
    wtop = wing & top
    style.emblem(c, -(y - sy * 3.9), x + 12.3, 0.62, wtop)
    for sg in (1, -1):
        m = wtop & (sy == sg) & (np.abs(ay - 2.6) < 0.5) & (np.abs(s - 10.6) < 0.4)
        style.no_step(c, -y, x, -sg * 2.6 - 0.27, -10.65, 0.10, m)
    # tail: "AF" tail code and serial on both faces of each fin, a yellow band under the team-colour tip
    fface = fin & (np.abs(c.nz) < 0.7)
    u = -np.sign(c.ny) * x
    hh = z                                                   # height on the fin
    fs = fface & (hh > 0.8)
    style.text(c, u, hh, "AF", -np.sign(c.ny) * -14.5, 1.05, 0.48, fs, colour=style.BLACK_INK, align="center")
    style.text(c, u, hh, "04-4065", -np.sign(c.ny) * -14.6, 0.78, 0.11, fface & (hh > 0.6), align="center")
    band = fface & (hh > 1.80) & (hh < 1.97)
    if ag:
        chk = (np.floor(s / 0.15) + np.floor(hh / 0.075)) % 2 == 0
        style.stripe(c, band & chk, style.YELLOW)
        style.stripe(c, band & ~chk, style.BLACK_INK)
    else:
        style.stripe(c, band, style.YELLOW)
    # formation-light strips (pale green): nose sides, fins, aft fuselage
    fside = fuse & c.side(0.5) & (c.group == 0)
    c.decal(fside & (np.abs(s - 2.0) < 0.45) & (np.abs(z - 0.28) < 0.035), FORMATION)
    c.decal(fside & (np.abs(s - 14.3) < 0.55) & (np.abs(z - 0.24) < 0.035), FORMATION)
    c.decal(fface & (np.abs(s - 13.75) < 0.035) & (hh > 1.55) & (hh < 1.78), FORMATION)
    # rescue arrow by the cockpit (yellow), red intake warning chevrons, the nose number
    nside = fuse & c.side(0.45) & (c.group == 0) & (s > 3.4) & (s < 5.0)
    style.arrow(c, -np.sign(c.ny) * (x + 4.2), z - 0.45, 0.32, nside, colour=style.YELLOW)
    style.chevron(c, -np.sign(c.ny) * (x + 5.75), -(z + 0.05), 0.20, isd & (s < 6.3), colour=style.RED, up=False)
    style.text(c, -np.sign(c.ny) * x, z, "065", -np.sign(c.ny) * -1.6, -0.15, 0.14,
               fuse & c.side(0.5) & (np.abs(s - 1.6) < 0.4), colour=style.BLACK_INK, align="center")
    if ag:
        spine = fuse & top & (s > 7.8) & (s < 11.2)
        style.chevron(c, -y, x + 9.6, 0.75, spine, colour=style.YELLOW)

    # ---- team-colour pieces: a dark edge where they meet the paint
    c.seam(ay - 5.76, hcw & (ay < 5.9), w=0.014)
    c.seam(ay - 3.71, hcw & (ay < 3.85) & (ay > 3.6) & (np.abs(z) < 0.3), w=0.014)


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s):
    """AIM-120s (white, yellow warhead band, brown motor band, dark radome tip), pylons in the body grey, nozzle
    heat tint."""
    sh = np.clip(s, 0, 1.6)[..., None]
    for g, (nose, length) in c.geo["stores"].items():
        g = int(g)
        m = c.cov & (c.obj == OBJ_STORES) & (c.group == g)
        ss = -c.x - nose
        mc = np.where((ss < 0.10)[..., None], np.array((0.22, 0.22, 0.20), np.float32),
                      np.array((0.90, 0.90, 0.86), np.float32))
        mc = np.where((np.abs(ss - 0.62) < 0.05)[..., None], np.array(style.YELLOW, np.float32), mc)
        mc = np.where((np.abs(ss - 1.1) < 0.05)[..., None], np.array((0.48, 0.32, 0.16), np.float32), mc)
        col = np.where(m[..., None], mc * (0.40 + 0.75 * sh), col)
    noz = c.cov & (c.group == G_NOZZLE) & (c.paint == METAL)
    t = np.clip((-c.x - 16.6) / 1.1, 0, 1)[..., None]
    heat = np.array((0.30, 0.30, 0.31), np.float32) * (1 - t) + np.array((0.24, 0.20, 0.22), np.float32) * t
    col = np.where(noz[..., None], heat * (0.35 + 0.85 * sh), col)
    # the gold canopy: one soft highlight along its crown instead of the generic glint stripes
    gl = c.cov & (c.paint == GLASS)
    gold = np.array(GOLD, np.float32) * (0.45 + 0.75 * sh)
    crown = np.clip(1 - np.abs(c.y) / 0.16, 0, 1)[..., None] * np.clip(c.nz, 0, 1)[..., None]
    gold = gold + 0.35 * crown * np.array((1.0, 0.92, 0.70), np.float32)
    col = np.where(gl[..., None], gold, col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged', 'ag', 'ag_damaged'."""
    ag = variant.startswith("ag")
    base = {"ag": "new", "ag_damaged": "damaged"}.get(variant, variant)
    c = Canvas(maps, geo)
    detail(c, ag)
    w_lo, w_dk = style.camo_weights(c, [0.50 if ag else 0.36], scale=0.30, seed=71, soft=0.010)
    return style.compose(c, base, layers=[("air_grey", w_lo), ("air_dark", w_dk)], extra=extras,
                         other={GLASS: GOLD}, weather=WEATHER)


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    z = np.load(sys.argv[1])
    maps = {k: z[k] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc", "ag"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
