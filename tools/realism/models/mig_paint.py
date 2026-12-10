"""Paints the J-10C atlas in the shared "style 2" (style.py: the Zero Hour originals' comic-like look), pure numpy.

The scheme: PLAAF two-tone, a light blue-grey with soft dark blue-grey blotches on the upper surfaces only, the
radome and the anti-glare panel in the dark grey. Detail: panel seams (radome joint, fuselage breaks, flaperon and
leading-edge flap lines, the canard pivots, the rudder), gear doors and access panels, the gold-tinted canopy, the
dark nozzle petals. Decals (generic, our own; no real insignia or serials): a red star with a yellow rim flanked by
red bars with yellow edges ("star and bars") on both fin faces and on the wings top and bottom, a red nose number
"105", a red fin band under the team-colour fin top, a red arrow on the spine pointing forward, red intake warning
chevrons, a yellow rescue arrow and a red / yellow ejection triangle by the canopy, NO STEP on the wing roots, vents on
the rear fuselage. The four napalm missiles: light grey with a red and a yellow band.
Nuke general ('nuke', 'nuke_damaged'): the upper surfaces a near-black dark grey, yellow / black hazard bands on the
fin and the missiles, radiation trefoils (our own drawing) on the fin and on the wings above the pylons.

This file also holds the planform (shared with mig.py, which imports it): stations s = metres aft of the nose tip,
y left, z up from the engine axis.

    python mig_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_STORES, OBJ_HC = range(4)

# ------------------------------------------------------------------------------------------- placement, planform
S = 2.67            # game units per metre (aircraft curve 2.80 * (16.9 / 15) ** -0.4 = 2.67)
NOZZLE_S = 16.30    # station of the nozzle exit: on the BURNERFX bones
X_BURNER = -15.213  # game x of the BURNERFX01/02 bones
X_NOSE = round(X_BURNER + NOZZLE_S * S, 3)    # 28.308
Z_AXIS = 2.40       # game z of the engine axis: the BURNERFX bones (z 1.70, y +-0.75) inside the nozzle (r 1.5)

# wing: cropped delta, 54 degree leading edge, straight trailing edge, a hint of anhedral
WING_ROOT, WING_HC, WING_TIP = 0.80, 4.00, 4.875
WING_TE = 14.0


def wing_le(y):
    return 7.4 + (np.abs(y) - 0.85) * 1.38


def wing_te(y):
    return WING_TE + 0.0 * np.abs(y)


def wing_z(y):
    return 0.02 - (np.abs(y) - 0.85) * 0.02


# canards: high on the intake trunk, ahead of the wing
CAN_ROOT, CAN_HC, CAN_TIP, CAN_Z = 0.70, 2.15, 2.75, 0.14


def can_le(y):
    return 5.4 + (np.abs(y) - 0.8) * 1.19


def can_te(y):
    return 7.3 + (np.abs(y) - 0.8) * 0.45


# the single fin on the spine
FIN_Z, FIN_H, FIN_HC = 0.62, 2.65, 1.75


def fin_le(h):
    return 11.0 + 1.07 * h


def fin_chord(h):
    return 4.4 - (4.4 - 1.3) * h / FIN_H


# face groups (mig.py builds with them; variants drop some)
G = dict(FIN=1, HC_FIN=2, CANOPY=3, CAN_L=4, CAN_R=5, HC_CAN_L=6, HC_CAN_R=7, VENT_L=8, VENT_R=9, WING_L=10,
         WING_R=11, HC_TIP_L=12, HC_TIP_R=13, HC_SPINE=14, NOZZLE=15, INTAKE=16, PYLON=20, MSL1=21, MSL2=22,
         MSL3=23, MSL4=24)
MSL = (21, 22, 23, 24)
MSL_NOSE, MSL_LEN = 10.55, 2.70

# schemes: PLAAF blue-grey and its dark grey (the Aurora's aircraft targets, the dark one at ~0.7x)
_tq, _sq = style.SCHEMES["air_grey"].top_q, style.SCHEMES["air_grey"].side_q
_ramp = [(0.06, 0.07, 0.09), (0.18, 0.20, 0.24), (0.35, 0.38, 0.43), (0.53, 0.57, 0.62), (0.70, 0.74, 0.79),
         (0.86, 0.89, 0.92), (0.94, 0.96, 0.98)]
style.scheme("plaaf_grey", _ramp, _tq, _sq)
style.scheme("plaaf_dark", [(0.05, 0.055, 0.07), (0.14, 0.16, 0.19), (0.27, 0.30, 0.35), (0.40, 0.44, 0.50),
                            (0.54, 0.58, 0.64), (0.70, 0.73, 0.78), (0.80, 0.82, 0.86)], _tq * 0.70, _sq * 0.70)
style.scheme("plaaf_night", [(0.04, 0.045, 0.05), (0.10, 0.11, 0.13), (0.20, 0.22, 0.25), (0.31, 0.33, 0.37),
                             (0.43, 0.45, 0.49), (0.58, 0.60, 0.64), (0.70, 0.72, 0.75)], _tq * 0.42, _sq * 0.58)

GOLD = (0.46, 0.37, 0.15)


# ------------------------------------------------------------------------------------------- decals
def star_bars(c, u, v, R, where):
    """Our generic "star and bars": a red star in a yellow ring, red bars with yellow edges either side."""
    edge = (np.abs(v) < 0.44 * R) & (np.abs(u) > R * 1.22) & (np.abs(u) < R * 2.66)
    bar = (np.abs(v) < 0.29 * R) & (np.abs(u) > R * 1.36) & (np.abs(u) < R * 2.52)
    c.decal(where & edge, style.YELLOW)
    c.decal(where & bar, style.RED)
    style.small_star(c, u, v, R, where, colour=style.RED, ring=style.YELLOW)


def trefoil(c, u, v, R, where):
    """Radiation trefoil (our own drawing): black blades and hub on a yellow disc with a black rim."""
    r = np.hypot(u, v)
    th = np.degrees(np.arctan2(v, u))
    c.decal(where & (r < R * 1.22), style.BLACK_INK)
    c.decal(where & (r < R * 1.12), style.YELLOW)
    blade = np.zeros(r.shape, bool)
    for a in (30.0, 150.0, 270.0):
        d = (th - a + 180.0) % 360.0 - 180.0
        blade |= np.abs(d) < 30.0
    c.decal(where & ((r < 0.20 * R) | (blade & (r > 0.32 * R) & (r < R * 0.98))), style.BLACK_INK)


def triangle(c, u, v, R, where, fill=style.RED, rim=style.YELLOW):
    """Ejection-seat warning triangle (point up)."""
    def tri(k):
        return (v > -0.5 * k) & (v < k - 1.732 * np.abs(u))
    c.decal(where & tri(R), rim)
    c.decal(where & tri(R * 0.62) & (v > -0.5 * R * 0.62 + 0.0), fill)


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas, nuke=False):
    s, y, z = -c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.where(y >= 0, 1.0, -1.0)
    body = c.cov & (c.paint == BODY)
    fuse = body & (c.obj == OBJ_FUSE)
    wobj = body & (c.obj == OBJ_WINGS)
    grp = c.group
    wing = wobj & np.isin(grp, [G["WING_L"], G["WING_R"]])
    can = wobj & np.isin(grp, [G["CAN_L"], G["CAN_R"]])
    fin = wobj & (grp == G["FIN"])
    top = c.nz > 0.5
    under = c.nz < -0.5
    fbody = fuse & np.isin(grp, [0, G["INTAKE"]])
    side = fbody & c.side(0.55)

    # ---- fuselage panel lines
    c.seam(_nearest(s, [2.2, 6.1, 9.6, 12.5, 14.5]), fbody & (s < 15.2))
    c.seam(y, fuse & (grp == 0) & top & (s > 9.8) & (s < 11.2), w=0.010)
    # access panels on the sides, gear doors and the gun port under the trunk
    c.rect(s, z, 8.4, 0.22, 0.50, 0.17, side & (z > -0.1), w=0.012)
    c.rect(s, z, 11.3, 0.15, 0.40, 0.15, side & (z > -0.1), w=0.012)
    c.rect(s, z, 13.4, -0.15, 0.35, 0.12, side, w=0.012)
    bel = fbody & under
    c.rect(y, s, 0.0, 3.9, 0.22, 0.75, bel, w=0.012)
    c.rect(ay, s, 0.45, 10.6, 0.28, 1.0, bel & (s > 9.0), w=0.012)
    gun = fbody & (y > 0) & (np.abs(s - 6.6) < 0.30) & (np.abs(z + 0.78) < 0.05) & c.side(0.3)
    c.fill(gun, "dark", 0.95)
    # canopy: the windscreen bow, the sill line
    gl = c.cov & (c.paint == GLASS) & (grp == G["CANOPY"])
    c.seam(s - 3.15, gl & (np.abs(s - 3.15) < 0.05), w=0.030, k=0.9, hi=0.0)
    cz = np.interp(s, [2.6, 3.9, 5.7], [0.62, 0.70, 0.76])
    c.fill(fuse & (grp == 0) & (np.abs(z - cz) < 0.03) & (s > 2.6) & (s < 5.7) & (ay < 0.6), "dark", 0.8)

    # ---- wings: leading-edge flaps, flaperons; canards: pivot line; fin: rudder
    wt = wing & (np.abs(c.nz) > 0.5)
    c.seam(s - (wing_le(y) + 0.38), wt & (ay > 1.3))
    c.seam(s - (WING_TE - 0.75), wt & (ay > 1.1) & (s > WING_TE - 1.0))
    c.seam(ay - 2.7, wt & (s > WING_TE - 0.75))
    c.seam(ay - 1.1, wt & (s > WING_TE - 0.75))
    c.bolts(_periodic(s, 0.35, 0.0), ay - 1.02, wt & top & (np.abs(ay - 1.02) < 0.04) & (s > 9.0) & (s < 13.6))
    c.seam(s - (can_le(y) + 0.75), can & (np.abs(c.nz) > 0.5) & (ay < 1.1), w=0.012, k=0.6)
    h = z - FIN_Z
    rl = fin_le(h) + 0.70 * fin_chord(h)
    c.seam(rl - s, fin & (h > 0.20) & (h < 1.55))
    c.seam(h - 0.20, fin & (s > rl))

    # ---- decals
    fs = np.where(c.ny >= 0, 1.0, -1.0)
    fface = fin & (np.abs(c.ny) > 0.6)
    band = fface & (h > 1.50) & (h < 1.70)
    if nuke:
        hz = band & ((((s + h) / 0.16) % 2.0) < 1.0)
        style.stripe(c, hz, style.YELLOW)
        style.stripe(c, band & ~hz, style.BLACK_INK)
        fc = fin_le(0.95) + 0.48 * fin_chord(0.95)
        trefoil(c, fs * (s - fc), h - 0.95, 0.36, fface)
    else:
        style.stripe(c, band, style.RED)
        fc = fin_le(0.95) + 0.47 * fin_chord(0.95)
        star_bars(c, fs * (s - fc), h - 0.95, 0.34, fface)
    # wings: star and bars on top (both wings) and underneath (both wings)
    wc = 0.5 * (wing_le(3.15) + WING_TE)
    star_bars(c, -(y - sy * 3.15), -(s - wc), 0.31, wing & top)
    star_bars(c, (y - sy * 3.15), -(s - wc), 0.31, wing & under)
    if nuke:
        trefoil(c, -(y - sy * 1.55), -(s - 12.5), 0.24, wing & top)
    for sg in (1, -1):
        style.no_step(c, -y, -s, -sg * 1.75 - 0.30, -10.3, 0.09, wing & top & (sy == sg))
    # nose number, rescue arrow, ejection triangle (both sides)
    style.text(c, sy * (s - 3.0), z, "105", 0.0, -0.42, 0.30, side & (s > 2.4) & (s < 3.7),
               colour=style.RED, align="center")
    style.arrow(c, sy * (s - 4.45), z - 0.18, 0.34, side & (s > 4.1) & (s < 4.8) & (z > -0.1), colour=style.YELLOW)
    triangle(c, sy * (s - 3.75), z - 0.30, 0.15, side & (np.abs(s - 3.75) < 0.25))
    # red spine arrow pointing forward, behind the team-colour spine panel
    sp = fuse & top & (grp == 0) & (s > 8.95) & (s < 10.9)
    arr = sp & (((s > 9.45) & (ay < 0.09)) | ((s <= 9.45) & (ay < (s - 8.95) * 0.5)))
    style.stripe(c, arr, style.RED)
    # red intake warning chevrons on the trunk sides, vents on the rear fuselage
    isd = fuse & (grp == G["INTAKE"]) & c.side(0.5)
    style.chevron(c, sy * (s - 5.35), -(z + 0.70), 0.24, isd & (s < 6.0), colour=style.RED, up=False)
    style.vent(c, sy * (s - 12.9), z - 0.30, 0.30, 0.08, side & (np.abs(s - 12.9) < 0.4))
    style.vent(c, -y, -(s - 7.6), 0.14, 0.24, fuse & top & (np.abs(s - 7.6) < 0.3) & (ay < 0.2), horizontal=True)
    # a small stencil on the trunk (white), refuelling probe base
    style.text(c, sy * (s - 7.6), z, "31", 0.0, -0.62, 0.12, isd, colour=style.WHITE, align="center")


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s, nuke=False):
    """Missiles (light grey, red / yellow bands; Nuke: yellow with black hazard bands), pylons, the nozzle petals,
    the gold canopy, the IRST ball."""
    sh = np.clip(s, 0, 1.6)[..., None]
    st_ = -c.x
    for g in MSL:
        m = c.cov & (c.obj == OBJ_STORES) & (c.group == g)
        ss = st_ - MSL_NOSE
        if nuke:
            hz = ((ss + 2.0 * c.z) / 0.14) % 2.0 < 1.0
            base = np.where(hz[..., None], np.array(style.YELLOW, np.float32), np.array(style.BLACK_INK, np.float32))
            mid = (ss > 0.7) & (ss < 1.6)
            mc = np.where(mid[..., None], base, np.array(style.YELLOW, np.float32))
            mc = np.where((ss < 0.22)[..., None], np.array((0.10, 0.10, 0.09), np.float32), mc)
        else:
            mc = np.where((ss < 0.22)[..., None], np.array((0.20, 0.20, 0.19), np.float32),
                          np.array((0.86, 0.86, 0.83), np.float32))
            mc = np.where((np.abs(ss - 0.55) < 0.07)[..., None], np.array(style.RED, np.float32), mc)
            mc = np.where((np.abs(ss - 0.80) < 0.05)[..., None], np.array(style.YELLOW, np.float32), mc)
        col = np.where(m[..., None], mc * (0.40 + 0.75 * sh), col)
    noz = c.cov & (c.group == G["NOZZLE"]) & (c.paint == METAL)
    t = np.clip((st_ - 15.4) / 0.9, 0, 1)[..., None]
    heat = np.array((0.34, 0.33, 0.32), np.float32) * (1 - t) + np.array((0.22, 0.19, 0.21), np.float32) * t
    ring = (np.abs(_periodic(np.arctan2(c.z, c.y) * 0.6, 0.12)) < 0.012)[..., None]
    heat = np.where(ring, heat * 0.55, heat)
    col = np.where(noz[..., None], heat * (0.35 + 0.85 * sh), col)
    gl = c.cov & (c.paint == GLASS)
    gold = np.array(GOLD, np.float32) * (0.45 + 0.75 * sh)
    crown = np.clip(1 - np.abs(c.y) / 0.18, 0, 1)[..., None] * np.clip(c.nz, 0, 1)[..., None]
    gold = gold + 0.35 * crown * np.array((1.0, 0.92, 0.70), np.float32)
    canopy = gl & (c.group == G["CANOPY"])
    col = np.where(canopy[..., None], gold, col)
    irst = gl & (c.group != G["CANOPY"])
    col = np.where(irst[..., None], np.array((0.16, 0.12, 0.06), np.float32) * (0.6 + 0.8 * sh), col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged', 'nuke', 'nuke_damaged'."""
    nuke = variant.startswith("nuke")
    base = {"nuke": "new", "nuke_damaged": "damaged"}.get(variant, variant)
    c = Canvas(maps, geo)
    detail(c, nuke)
    s = -c.x
    upk = np.clip((c.nz + 0.05) / 0.35, 0, 1)
    radome = (c.obj == OBJ_FUSE) & (s < 2.2)
    glare = (c.obj == OBJ_FUSE) & (s >= 2.2) & (s < 2.75) & (c.nz > 0.45) & (np.abs(c.y) < 0.45)
    special = np.maximum(radome, glare).astype(np.float32)
    if nuke:
        w_dk = np.maximum(np.clip((c.nz - 0.10) / 0.30, 0, 1), special)
        layers = [("plaaf_grey", 1 - w_dk), ("plaaf_night", w_dk)]
    else:
        w_lo, w_bl = style.camo_weights(c, [0.38], scale=0.32, seed=37, soft=0.012)
        w_dk = np.maximum(w_bl * upk, special)
        layers = [("plaaf_grey", 1 - w_dk), ("plaaf_dark", w_dk)]
    return style.compose(c, base, layers=layers, extra=lambda cc, col, sh: extras(cc, col, sh, nuke),
                         other={GLASS: GOLD}, weather=WEATHER)


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    zf = np.load(sys.argv[1])
    maps = {k: zf[k] for k in zf.files if k != "geo"}
    geo = json.loads(str(zf["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc", "nuke"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
