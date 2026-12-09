"""Paints the F-35A atlas in the shared "style 2" (style.py: the Zero Hour originals' comic-like look), pure numpy.

The scheme: a dark stealth grey body (darker than the light-grey jets, like EA's Stealth fighter, but kept in a range
that reads at RTS distance) with the F-35's lighter grey radar-absorbent edges: the leading edges of the wings,
stabilisers and fins, the intake lips, the canopy frame, sawtooth borders around the weapon bay and gear doors and
the sawtooth access panels ("checkerboard" patches) on the top. Bold panel lines (flaperons, leading-edge flaps,
rudders, the radome joint). Decals (generic, style.py's): our USA emblem on the intake sides, small stars on the
upper left and lower right wing, a tail code and a serial on the fins (light grey), NO STEP on the wings, a red rescue
arrow by the canopy, the coalition inverted V on the spine, the refuelling receptacle, the yellow-green formation
("slime") light strips. Extra paint classes: the gold-tinted canopy, the light ceramic nozzle, the EOTS window.

This file also holds the planform (shared with f35.py, which imports it): wing, stabiliser and fin geometry in metres
from the nose tip (s = station, positive aft; y left; z up from the engine axis).

    python f35_paint.py <bake.npz> <outdir> [variants]    paints from saved bakes (for tuning; needs Pillow)
"""
import math
import numpy as np

import style
from style import Canvas, _nearest

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_HC = range(3)

# ------------------------------------------------------------------------------------------- placement, planform
S = 2.5             # game units per metre
X_NOSE = 19.6       # game x of the nose tip (the F-117's nose is at 19.4)
Z_AXIS = 2.0        # game z of the engine axis: the belly (z = -0.78 m) on the original's lowest point
NOZZLE_S = 15.45    # station of the nozzle exit

WING_Z, WING_ROOT, WING_HC, WING_TIP = -0.05, 1.30, 4.60, 5.35


def wing_le(y):
    return 6.6 + (np.abs(y) - 1.5) * 0.675          # 34 degree leading edge sweep


def wing_te(y):
    return 11.6 - (np.abs(y) - 1.5) * 0.249         # 14 degree forward-swept trailing edge


STAB_Z, STAB_ROOT, STAB_HC, STAB_TIP = -0.02, 0.95, 2.80, 3.40


def stab_le(y):
    return 12.7 + (np.abs(y) - 0.9) * 0.84


def stab_te(y):
    return 15.62 + (np.abs(y) - 0.9) * 0.012


FIN_Y, FIN_Z, FIN_CANT, FIN_H, FIN_HC = 1.15, 0.50, math.radians(25.0), 2.10, 1.45


def fin_le(h):
    return 11.3 + 0.90 * h


def fin_chord(h):
    return 2.9 - (2.9 - 1.15) * h / FIN_H


# face groups (f35.py builds with them; variants drop some)
G = dict(WING_L=1, WING_R=2, STAB_L=3, STAB_R=4, FIN_L=5, FIN_R=6, CANOPY=7, GUN=8,
         HC_TIP_L=10, HC_TIP_R=11, HC_STAB_L=12, HC_STAB_R=13, HC_FIN_L=14, HC_FIN_R=15, HC_SPINE=16)

# schemes: the dark body grey and the lighter RAM grey (cool, a touch of blue)
_air_q = (np.array([0.36, 0.58, 0.76, 0.85, 0.90]), np.array([0.22, 0.38, 0.56, 0.70, 0.80]))
style.scheme("f35_dark", [(0.040, 0.045, 0.055), (0.13, 0.14, 0.16), (0.25, 0.27, 0.30), (0.38, 0.40, 0.44),
                          (0.52, 0.55, 0.58), (0.68, 0.70, 0.73), (0.78, 0.80, 0.83)], *(q * 0.60 for q in _air_q))
style.scheme("f35_ram", [(0.06, 0.065, 0.07), (0.19, 0.20, 0.215), (0.36, 0.375, 0.39), (0.53, 0.55, 0.57),
                         (0.68, 0.70, 0.72), (0.84, 0.85, 0.86), (0.92, 0.93, 0.94)], *(q * 0.86 for q in _air_q))

INK_LIGHT = (0.62, 0.64, 0.67)      # low-vis light grey markings on the dark grey
SLIME = (0.72, 0.86, 0.36)
GOLD = np.array((0.40, 0.31, 0.12), np.float32)


def zig(u, period=0.18, amp=0.06):
    """Triangle wave (sawtooth panel edges), -amp..amp."""
    f = (u / period) % 1.0
    return amp * (4 * np.abs(f - 0.5) - 1)


def saw_rect(s, ay, s0, s1, y0, y1, period=0.18, amp=0.06):
    """Signed distance (approx., negative inside) to a panel with sawtooth front and rear edges."""
    z = zig(ay, period, amp)
    return np.maximum(np.maximum(s0 + z - s, s - s1 - z) * 0.6, np.maximum(y0 - ay, ay - y1))


# ------------------------------------------------------------------------------------------- detail
def detail(c: Canvas):
    s, y, z = -c.x, c.y, c.z
    ay, sy = np.abs(y), np.where(c.y >= 0, 1.0, -1.0)
    body = c.cov & (c.paint == BODY)
    fuse = body & (c.obj == OBJ_FUSE)
    wingo = body & (c.obj != OBJ_FUSE)
    grp = c.group
    is_wing = wingo & np.isin(grp, [G["WING_L"], G["WING_R"], G["HC_TIP_L"], G["HC_TIP_R"]])
    is_stab = wingo & np.isin(grp, [G["STAB_L"], G["STAB_R"], G["HC_STAB_L"], G["HC_STAB_R"]])
    is_fin = wingo & np.isin(grp, [G["FIN_L"], G["FIN_R"], G["HC_FIN_L"], G["HC_FIN_R"]])
    top = c.nz > 0.45
    under = c.nz < -0.45
    ram = np.zeros(c.cov.shape, np.float32)

    # ---- RAM edges: leading edges (and a thin trailing-edge band) of the flying surfaces
    d = s - wing_le(y)
    ram = np.maximum(ram, (is_wing & (d < 0.24)).astype(np.float32))
    ram = np.maximum(ram, (is_wing & (wing_te(y) - s < 0.09)).astype(np.float32))
    ram = np.maximum(ram, (is_stab & (s - stab_le(y) < 0.18)).astype(np.float32))
    h = (ay - FIN_Y) * math.sin(FIN_CANT) + (z - FIN_Z) * math.cos(FIN_CANT)
    ram = np.maximum(ram, (is_fin & (s - fin_le(h) < 0.20)).astype(np.float32))
    ram = np.maximum(ram, (is_fin & (fin_le(h) + fin_chord(h) - s < 0.08)).astype(np.float32))
    # intake lips (the mouth leans back 0.55 m from the inner to the outer edge)
    f = np.clip((ay - 0.80) / 0.76, 0, 1)
    lip = fuse & (ay > 0.76) & (s - (4.22 + 0.55 * f) < 0.30) & (s > 4.0) & (z > -0.66) & (z < 0.52)
    ram = np.maximum(ram, lip.astype(np.float32))
    # canopy frame: a band around the glass on the fuselage
    cw = np.interp(s, [2.35, 2.9, 3.6, 4.4, 5.2, 5.8, 6.2], [0.08, 0.36, 0.48, 0.52, 0.50, 0.42, 0.28])
    frame = fuse & (s > 2.2) & (s < 6.4) & (ay < cw + 0.12) & (z > 0.40) & (c.paint == BODY)
    ram = np.maximum(ram, frame.astype(np.float32))

    # ---- sawtooth doors and panels: a light RAM border (doors) or a light patch (access panels) with a bold line
    def door(s0, s1, y0, y1, where, patch=0.0, period=0.18, amp=0.06):
        sd = saw_rect(s, ay, s0, s1, y0, y1, period, amp)
        c.seam(sd, where & (np.abs(sd) < 0.06), w=0.012, k=0.85, hi=0.0)
        r = where & (sd < 0) & (sd > -0.07)
        out = np.maximum(r.astype(np.float32), (where & (sd < 0)).astype(np.float32) * patch)
        return out
    bel = fuse & under
    ram = np.maximum(ram, door(6.5, 10.6, 0.20, 1.02, bel))                     # weapon bays
    c.seam(ay - 0.61, bel & (s > 6.6) & (s < 10.5) & (np.abs(ay - 0.61) < 0.03), w=0.010, k=0.7, hi=0.0)
    ram = np.maximum(ram, door(2.9, 4.5, 0.0, 0.24, bel, period=0.16, amp=0.05))  # nose gear
    ram = np.maximum(ram, door(8.4, 10.2, 1.08, 1.56, bel))                     # main gear
    tp = fuse & top
    for s0, s1, y0, y1 in ((9.6, 10.8, 0.62, 1.05), (5.3, 6.1, 1.02, 1.45), (12.6, 13.5, 0.30, 0.70),
                           (11.0, 11.9, 0.90, 1.30), (1.3, 2.0, 0.0, 0.28)):
        ram = np.maximum(ram, door(s0, s1, y0, y1, tp, patch=0.65))
    wt = is_wing & top
    for s0, s1, y0, y1 in ((8.6, 9.6, 1.9, 2.6), (9.4, 10.2, 3.1, 3.7)):
        ram = np.maximum(ram, door(s0, s1, y0, y1, wt, patch=0.65, period=0.16, amp=0.05))
    c.ram = np.clip(ram, 0, 1)

    # ---- panel lines
    # radome joint, the forward fuselage break, the tail joint
    c.seam(s - 1.0, fuse & (np.abs(s - 1.0) < 0.04) & (c.paint == BODY))
    c.seam(s - 12.3, fuse & (np.abs(s - 12.3) < 0.04) & (ay < 1.0))
    # wings: leading-edge flap line, flaperon (inner) hinge line and its outer end
    c.seam(s - (wing_le(y) + 0.42), is_wing & (np.abs(s - wing_le(y) - 0.42) < 0.05) & (ay > 1.75) & (ay < 5.2))
    fl = wing_te(y) - 0.62
    c.seam(fl - s, is_wing & (np.abs(s - fl) < 0.05) & (ay > 1.85) & (ay < 4.4))
    c.seam(ay - 4.4, is_wing & (np.abs(ay - 4.4) < 0.04) & (s > fl - 0.02))
    c.seam(ay - 1.85, is_wing & (np.abs(ay - 1.85) < 0.04) & (s > fl - 0.02))
    # fins: rudder
    rl = fin_le(h) + 0.66 * fin_chord(h)
    c.seam(rl - s, is_fin & (np.abs(s - rl) < 0.05) & (h > 0.15) & (h < 1.40))
    c.seam(h - 0.15, is_fin & (np.abs(h - 0.15) < 0.04) & (s > rl))
    # stabilisers: the pivot line
    c.seam(s - (stab_le(y) + 0.9), is_stab & (np.abs(s - stab_le(y) - 0.9) < 0.04) & (ay < 2.6), w=0.012, k=0.6)
    # canopy: the frame bow and the seal line
    gl = c.cov & (c.paint == GLASS) & (c.obj == OBJ_FUSE) & (s > 2.3)
    c.seam(s - 5.25, gl & (np.abs(s - 5.25) < 0.05), w=0.030, k=0.9, hi=0.0)

    # ---- decals
    side = fuse & c.side(0.7)
    # USA emblem on the intake sides
    style.emblem(c, sy * (s - 5.95), z + 0.02, 0.30, side & (ay > 1.45) & (s > 5.2) & (s < 6.8))
    # stars on the upper left and the lower right wing; USAF under the left wing; NO STEP on both wings
    style.small_star(c, -y + 3.35, -s + 9.35, 0.34, is_wing & top & (y > 0), colour=INK_LIGHT, ring=INK_LIGHT)
    style.small_star(c, y + 3.35, -s + 9.35, 0.34, is_wing & under & (y < 0), colour=INK_LIGHT, ring=INK_LIGHT)
    style.text(c, y, -s, "USAF", 3.35, -9.55, 0.40, is_wing & under & (y > 0), colour=INK_LIGHT, align="center")
    for sg in (1, -1):
        style.no_step(c, -y, -s, -sg * 2.0 - 0.33, -10.75, 0.10, is_wing & top & (sy == sg))
    # fins: tail code and serial (outer faces), light grey
    fo = is_fin & (c.ny * sy > 0.6) & (h > 0.1) & (h < 1.4)
    fc = fin_le(0.55) + 0.45 * fin_chord(0.55)
    style.text(c, sy * (s - fc), h, "AF", 0.0, 0.62, 0.36, fo, colour=INK_LIGHT, align="center")
    style.text(c, sy * (s - fc), h, "12-5071", 0.0, 0.30, 0.15, fo, colour=INK_LIGHT, align="center")
    # red rescue arrow under the canopy, both sides; yellow-green formation light strips
    style.arrow(c, sy * (s - 3.55), z - 0.20, 0.36, side & (s > 3.2) & (s < 3.9), colour=style.RED)
    for s0, s1 in ((2.3, 3.0), (10.2, 11.0)):
        style.stripe(c, side & (s > s0) & (s < s1) & (np.abs(z - (0.02 if s0 < 5 else 0.18)) < 0.035), SLIME)
    style.stripe(c, is_fin & (c.ny * sy > 0.6) & (np.abs(h - 1.25) < 0.035) & (s > fin_le(h) + 0.30)
                 & (s < fin_le(h) + 0.95), SLIME)
    # refuelling receptacle on the spine, the coalition inverted V further aft
    rec = fuse & top & (np.abs(s - 6.05) < 0.20) & (ay < 0.16)
    c.decal(fuse & top & (np.abs(s - 6.05) < 0.26) & (ay < 0.22), INK_LIGHT)
    c.decal(rec, style.BLACK_INK)
    style.chevron(c, -y, -s + 10.4, 0.55, fuse & top & (s > 9.7) & (s < 11.0) & (ay < 0.6), colour=INK_LIGHT)
    # intake warning: a red band inside the lip's rim, black stencil "DANGER" above the emblem is too small: skip
    style.stripe(c, fuse & side & (ay > 1.45) & (np.abs(s - (4.22 + 0.55 * f) - 0.42) < 0.035) & (z > -0.5)
                 & (z < 0.38), style.RED)


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s):
    """Gold-tinted canopy with a glint, the light ceramic nozzle, the dark EOTS window."""
    sh = np.clip(s, 0, 1.6)[..., None]
    st_ = -c.x
    gl = c.cov & (c.paint == GLASS)
    canopy = gl & (st_ > 2.3)
    up = np.clip(c.nz, 0, 1)[..., None]
    gold = GOLD * (0.45 + 0.60 * sh) + up * 0.05
    glint = canopy & (np.abs(((-c.x * 0.8 + c.y * 0.9 + 6.0) % 1.6) - 0.8) < 0.09) & (c.nz > 0.3)
    col = np.where(canopy[..., None], np.where(glint[..., None], gold + 0.30, gold), col)
    eots = gl & (st_ <= 2.3)
    col = np.where(eots[..., None], np.array((0.20, 0.16, 0.08), np.float32) * (0.6 + 0.8 * sh), col)
    noz = c.cov & (c.paint == METAL) & (st_ > 14.4)
    ring = np.abs(((st_ - 14.55) % 0.22) - 0.11) < 0.012
    ncol = np.array((0.60, 0.58, 0.54), np.float32) * (0.40 + 0.75 * sh)
    ncol = np.where(ring[..., None], ncol * 0.55, ncol)
    heat = np.clip((st_ - 15.1) / 0.35, 0, 1)[..., None]
    ncol = ncol * (1 - 0.45 * heat) + np.array((0.25, 0.20, 0.22), np.float32) * 0.45 * heat
    return np.where(noz[..., None], ncol, col)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    w1 = c.ram
    return style.compose(c, variant, layers=[("f35_dark", 1 - w1), ("f35_ram", w1)], extra=extras)


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    zf = np.load(sys.argv[1])
    maps = {k: zf[k] for k in zf.files if k != "geo"}
    geo = json.loads(str(zf["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
