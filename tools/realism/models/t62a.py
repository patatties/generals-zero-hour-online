"""T-62A main battle tank for the realism mod: replaces the look of the China Battlemaster (model NVBtMstr in Zero
Hour) and the Nuke general's Battlemaster (NVBtMstrNG). Owner's pick: "die is classic".

    blender -b --factory-startup --python t62a.py -- --orig <dir with nvbtmstr*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvbtmstr.w3d, nvbtmstr_d.w3d (REALLYDAMAGED and RUBBLE), nvbtmstr_d1.w3d (the hulk
ChinaVehicleBattleMasterDeadHull), nvbtmstr_d2.w3d (turret debris) and nvbtmstr_d3.w3d (barrel debris; both thrown by
OCL_ChinaTankBattleMasterDebris), nvbtmstrng.w3d and nvbtmstrng_d.w3d (the Nuke general's), textures
<out>/Art/Textures/RM_T62A*.dds, <out>/build-report-t62a.txt and previews (texture PNGs, bake.npz, t62a.blend) in
<out>/preview-t62a. The W3D files keep the original names and bones (read from --orig at build time and written back
unchanged), so turret, recoil, muzzle flash, smoke, tread dust and the flag work as before. Visual only: no INI
changes.

What the INI does with the model: see battlemaster.py (the Type 96B this replaces): W3DTankDraw, Turret = TURRET01,
recoil bone BARREL01, MUZZLE01 / MUZZLEFX01, HOUSECOLOR01 (chassis) / 02 (barrel) / 03 (turret), SMOKE01-05,
TREADFX01/02, FLAG. Tread meshes TREADSL01 / TREADSR01 on CHASSIS (scrolled). _D2 = one bone TURRET01 at the origin,
_D3 = one bone BARREL01 at the origin.

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
T-62A (T-62 obr. 1972 fit: DShK on the loader's hatch): hull 6.20 m (real 6.63: compressed, the owner found the true length too long), 3.40 m over the fenders (real 3.30), the cast
"frying pan" dome turret, five big road wheels with the T-62's wide gaps between the third, fourth and fifth, no return
rollers, rear sprocket, the 115 mm U-5TS smoothbore with its bore evacuator a third back from the muzzle, the Luna
L-2G infrared searchlight right of the gun, three fuel tanks on the right fender, two 200 l drums and the unditching log
on the rear. S = 4.6 game units per metre (the scale curve gives 4.65 for the 6.63 m hull; 4.6 is -1 %, so the gun axis
on EA's fixed muzzle bone sits at 1.96 m). The turret centre on TURRET01 is 2.55 m behind the nose, over the third road wheel (as on the real tank); the muzzle bone is
4.82 m ahead of it, so the gun overhangs the nose by 2.27 m (real 2.71) and is about 1 m short. The gun axis is level
at the muzzle bone's height (no turret pitch in the INI).

Team colour: HOUSECOLOR01 = the stowage boxes on the left fender and the fuel tanks on the right one (big blocks seen
from above and from the sides); HOUSECOLOR03 = a band around the dome and the tarp roll on the turret rear;
HOUSECOLOR02 = the last 0.6 m of the gun.

The Nuke general's version (EA's has a bigger, ribbed barrel and a pipe loop): an "isotope" canister on cradles behind
the turret, coolant pipes arching over the dome to it and a heavier gun with heat-sink fins and a muzzle brake;
trefoils instead of the turret number (own texture RM_T62ANG).
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import abrams_paint  # noqa: E402
import t62a_paint as tp  # noqa: E402
from rmlib import (Builder, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402
import dds  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.6                     # game units per metre (the scale curve's 4.65 for a 6.63 m hull, -1 %: see the docstring)
TREAD_U_PER_UNIT = 0.262    # tread texture repeats per game unit (the Abrams' / EA's ratio)

NAMES = ("NVBTMSTR", "NVBTMSTR_D", "NVBTMSTR_D1", "NVBTMSTR_D2", "NVBTMSTR_D3", "NVBTMSTRNG", "NVBTMSTRNG_D")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVBTMSTR"].pivots}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


TX = bone_m("TURRET01").x      # turret centre (m)
MZ = bone_m("MUZZLE01")
MUZZLE_X = MZ.x                # muzzle face (m)
GZ = MZ.z                      # gun axis height (m)
BARREL_W = Vector(piv["BARREL01"]["wt"])
TURRET_W = Vector(piv["TURRET01"]["wt"])
M = Matrix.Scale(S, 4)

# face groups (variants drop some); the HOUSECOLOR01 boxes and tanks use the same ids as their brackets
G_BOX_L = (10, 11, 12)          # left fender stowage boxes, front to rear
G_TANK_R = (20, 21, 22)         # right fender fuel tanks, front to rear
G_BOX_RF = 23                   # right front fender box
G_DRUM_L, G_DRUM_R = 30, 31
G_LOG = 32
G_LIGHTS = 33
G_FENDER_L, G_FENDER_R = 34, 35   # the front mud guards
G_SPLASH = 36
G_HMG, G_SEARCH, G_ANT, G_RAILS, G_SNORKEL = 42, 43, 44, 45, 46
G_CANISTER, G_PIPES = 50, 51

# ============================================================================================ hull
NOSE = TX + 2.55
TAIL = TX - 3.65              # 6.20 m hull (real 6.63, -6.5 %: the owner found the true length too long; the turret
                              # sits over the third road wheel as on the real tank)
DECK = 1.38
SPON_Z = 1.00                 # sponson bottom = fender level (the track runs on the road wheels' tops at 0.98)
HULL_Y = 1.42                 # upper hull half width
LOW_Y = 1.02                  # lower hull half width (between the tracks)
FEND_Y = 1.70                 # fender outer edge
FEND_T = 0.04
G0, G1 = (NOSE, 0.82), (NOSE - 1.10, DECK)      # glacis: nose edge, top edge
GL_SLOPE = (G1[1] - G0[1]) / (G0[0] - G1[0])
GL_X_AT_SPON = NOSE - (SPON_Z - G0[1]) / GL_SLOPE   # where the glacis plane meets the sponson bottom


def glacis_point(t, y, off=0.0):
    """Point on the glacis at fraction t from the nose (0) to its top (1), off metres out along its normal."""
    (x0, z0), (x1, z1) = G0, G1
    dx, dz = x1 - x0, z1 - z0
    l = math.hypot(dx, dz)
    nx, nz = -dz / l, dx / l
    if nz < 0:
        nx, nz = -nx, -nz
    return (x0 + dx * t + nx * off, y, z0 + dz * t + nz * off)


def hull(b):
    # upper hull over the tracks (sponsons): the glacis plane, flat deck, near-vertical rear plate
    b.prism_y([(TAIL + 0.03, SPON_Z), (GL_X_AT_SPON, SPON_Z), G1, (TAIL + 0.06, DECK), (TAIL, DECK - 0.10)],
              -HULL_Y, HULL_Y)
    # lower hull between the tracks: the lower front plate up to the glacis' nose edge, belly 0.43 m up
    b.prism_y([(TAIL + 0.06, SPON_Z + 0.01), (TAIL + 0.06, 0.62), (TAIL + 0.32, 0.43), (NOSE - 0.30, 0.43), G0,
               (GL_X_AT_SPON, SPON_Z + 0.01)], -LOW_Y, LOW_Y)
    # fenders: a shelf over each track, the front mud guard sloping down to the nose
    for s in (1, -1):
        ya, yb = sorted((s * (HULL_Y - 0.02), s * FEND_Y))
        b.prism_y([(TAIL + 0.03, SPON_Z), (GL_X_AT_SPON - 0.10, SPON_Z), (GL_X_AT_SPON - 0.10, SPON_Z + FEND_T),
                   (TAIL + 0.03, SPON_Z + FEND_T)], ya, yb)
        b.group = G_FENDER_L if s > 0 else G_FENDER_R
        b.prism_y([(GL_X_AT_SPON - 0.10, SPON_Z), (NOSE + 0.06, 0.86), (NOSE + 0.06, 0.86 + FEND_T),
                   (GL_X_AT_SPON - 0.10, SPON_Z + FEND_T)], ya, yb)
        b.group = 0
    sl = math.atan2(G1[1] - G0[1], G0[0] - G1[0])
    # splash board across the glacis
    b.group = G_SPLASH
    b.box(glacis_point(0.42, 0.0, 0.06), (0.05, 2.10, 0.12), rot_y=sl)
    b.group = 0
    # driver's hatch (left front) and his periscopes
    hx, hy = G1[0] - 0.05, 0.64
    b.cyl((hx, hy, DECK - 0.04), (hx, hy, DECK + 0.06), 0.27, seg=12)
    b.cyl((hx, hy, DECK + 0.06), (hx, hy, DECK + 0.09), 0.20, seg=10, paint=PAINT_METAL)
    for dy in (-0.12, 0.12):
        b.box((hx + 0.30, hy + dy, DECK - 0.01), (0.08, 0.12, 0.08), PAINT_GLASS)
    # headlights on both front fenders, with their guards; tow hooks on the lower plate
    b.group = G_LIGHTS
    for s in (1, -1):
        lx = GL_X_AT_SPON - 0.05
        b.box((lx, s * 1.55, SPON_Z + 0.13), (0.16, 0.20, 0.18), PAINT_BODY)
        b.box((lx + 0.085, s * 1.55, SPON_Z + 0.13), (0.012, 0.15, 0.13), PAINT_LIGHT)
        b.box((lx + 0.16, s * 1.55, SPON_Z + 0.16), (0.04, 0.28, 0.04), PAINT_METAL)
    b.group = 0
    for s in (1, -1):
        b.box((NOSE - 0.12, s * 0.72, 0.66), (0.16, 0.14, 0.16), PAINT_METAL)
        b.box((TAIL - 0.02, s * 0.80, 0.72), (0.14, 0.14, 0.16), PAINT_METAL)
    # engine deck: two long louvre grilles, the transverse rear grille, a hatch between the louvres
    for s in (1, -1):
        b.box((TX - 2.30, s * 0.62, DECK + 0.015), (1.20, 0.80, 0.03), PAINT_GRILLE)
        # raised louvre frames
        b.box((TX - 2.30, s * 0.62, DECK + 0.005), (1.30, 0.90, 0.02))
    b.box((TAIL + 0.45, 0.0, DECK + 0.012), (0.40, 2.30, 0.024), PAINT_GRILLE)
    b.box((TX - 2.30, 0.0, DECK + 0.02), (0.90, 0.32, 0.04), PAINT_METAL)
    # an access plate on the front deck right of the driver, lifting eyes on the deck corners
    b.box((G1[0] - 0.05, -0.62, DECK + 0.01), (0.46, 0.56, 0.02))
    for s in (1, -1):
        for xx in (G1[0] - 0.30, TAIL + 0.20):
            b.box((xx, s * (HULL_Y - 0.10), DECK + 0.04), (0.10, 0.04, 0.08), PAINT_METAL)
    # exhaust on the left fender at the rear (the T-55 / T-62's)
    b.box((TAIL + 0.95, HULL_Y + 0.03, SPON_Z + 0.20), (0.60, 0.08, 0.26))
    b.box((TAIL + 0.95, HULL_Y + 0.075, SPON_Z + 0.20), (0.50, 0.012, 0.18), PAINT_GRILLE)
    # rear plate: tail lights, the two 200 l drums on their brackets at the top, the unditching log under them
    for s in (1, -1):
        b.box((TAIL - 0.02, s * 1.30, 1.24), (0.05, 0.14, 0.10), PAINT_LIGHT)
        b.group = G_DRUM_L if s > 0 else G_DRUM_R
        b.cyl((TAIL - 0.24, s * 0.08, 1.20), (TAIL - 0.24, s * 1.02, 1.20), 0.29, seg=14)
        for yy in (0.32, 0.78):
            b.cyl((TAIL - 0.24, s * yy - 0.03, 1.20), (TAIL - 0.24, s * yy + 0.03, 1.20), 0.305, seg=14,
                  paint=PAINT_METAL)
        b.box((TAIL - 0.06, s * 0.55, 0.92), (0.18, 0.90, 0.05), PAINT_METAL)
        b.group = 0
    b.group = G_LOG
    b.cyl((TAIL - 0.14, -1.42, 0.68), (TAIL - 0.14, 1.42, 0.68), 0.12, seg=10)
    b.group = 0
    for s in (1, -1):
        b.box((TAIL - 0.08, s * 1.20, 0.68), (0.10, 0.06, 0.30), PAINT_METAL)     # log brackets
    # tow cable along the right fender edge
    b.tube([(TAIL + 0.15, -1.66, SPON_Z + FEND_T + 0.03), (TAIL + 1.30, -1.66, SPON_Z + FEND_T + 0.03)], 0.03)


def fender_kit(b, hc):
    """The fender stowage: brackets and lids on the chassis (b), the boxes and the fuel tanks themselves on HOUSECOLOR01
    (hc): three boxes on the left fender, three fuel tanks and a box on the right one."""
    z0 = SPON_Z + FEND_T
    yc = (HULL_Y + FEND_Y) / 2 + 0.01
    w = FEND_Y - HULL_Y + 0.02
    left = [(NOSE - 1.25, NOSE - 2.00), (TX + 0.30, TX - 0.55), (TX - 0.75, TX - 1.90)]
    for k, (xa, xb) in enumerate(left):
        hc.group = b.group = G_BOX_L[k]
        hc.box(((xa + xb) / 2, yc, z0 + 0.19), (xa - xb, w, 0.38))
        b.box(((xa + xb) / 2, yc + 0.02, z0 + 0.385), (xa - xb - 0.08, w - 0.06, 0.012), PAINT_METAL)
        for xx in (xa - 0.12, xb + 0.12):
            b.box((xx, FEND_Y + 0.025, z0 + 0.20), (0.06, 0.012, 0.30), PAINT_METAL)     # latches
    right = [(TX + 0.55, TX - 0.30), (TX - 0.40, TX - 1.25), (TX - 1.35, TX - 2.20)]
    for k, (xa, xb) in enumerate(right):
        hc.group = b.group = G_TANK_R[k]
        hc.box(((xa + xb) / 2, -yc, z0 + 0.20), (xa - xb, w, 0.36))
        hc.cyl((xa, -yc, z0 + 0.38), (xb, -yc, z0 + 0.38), w / 2 - 0.01, seg=10)     # rounded top
        b.cyl(((xa + xb) / 2 + 0.18, -yc, z0 + 0.48), ((xa + xb) / 2 + 0.18, -yc, z0 + 0.56), 0.05, seg=6,
              paint=PAINT_METAL)                                                         # filler cap
        for xx in (xa - 0.10, xb + 0.10):                                                # straps
            b.box((xx, -yc, z0 + 0.20), (0.05, w + 0.03, 0.40), PAINT_METAL)
    hc.group = b.group = G_BOX_RF
    xa, xb = NOSE - 1.25, NOSE - 2.00
    hc.box(((xa + xb) / 2, -yc, z0 + 0.15), (xa - xb, w, 0.30))
    hc.group = b.group = 0


ROAD_X = [TX + 1.60, TX + 0.80, TX, TX - 0.95, TX - 1.90]   # turret over wheel 3; the T-62's wide gaps between 3, 4 and 5
WHEEL_R = 0.41
TRACK_T = 0.08
WHEEL_Z = TRACK_T + WHEEL_R
IDLER = (NOSE - 0.30, 0.52, 0.26)
SPROCKET = (TAIL + 0.38, 0.55, 0.30)
TRK_Y0, TRK_Y1 = 1.04, 1.62


def running_gear():
    b = Builder("WHEELS")
    for s in (1, -1):
        yo, yi = s * 1.60, s * 1.06
        ya, yb = sorted((yi, yo))
        for x in ROAD_X:
            b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.06, WHEEL_R, ya, yb, seg=14, paint=PAINT_RUBBER)
            b.cyl((x, yo - s * 0.03, WHEEL_Z), (x, yo + s * 0.005, WHEEL_Z), WHEEL_R - 0.06, seg=14)
            b.cyl((x, yo, WHEEL_Z), (x, yo + s * 0.07, WHEEL_Z), 0.11, seg=8, paint=PAINT_METAL)
            b.box((x - 0.24, s * 0.98, WHEEL_Z + 0.10), (0.50, 0.10, 0.12), PAINT_METAL)    # torsion arm
        ix, iz, ir = IDLER
        b.ring_tube((ix, iz), ir - 0.07, ir, ya, yb, seg=12, paint=PAINT_RUBBER)
        b.cyl((ix, yo - s * 0.03, iz), (ix, yo + s * 0.005, iz), ir - 0.07, seg=12)
        b.cyl((ix, yo, iz), (ix, yo + s * 0.05, iz), 0.10, seg=6, paint=PAINT_METAL)
        sx, sz, sr = SPROCKET
        for y0, y1 in ((s * 1.52, s * 1.61), (s * 1.06, s * 1.15)):
            a, c = sorted((y0, y1))
            b.star_y((sx, sz), sr + 0.04, sr - 0.04, 13, a, c, PAINT_METAL)
        a, c = sorted((s * 1.10, s * 1.56))
        b.cyl((sx, a, sz), (sx, c, sz), 0.20, seg=10, paint=PAINT_METAL)
        b.cyl((sx, yo, sz), (sx, yo + s * 0.08, sz), 0.14, seg=8, paint=PAINT_METAL)
    return b


def track_path():
    """Outer surface of the track loop (x, z), starting under the front road wheel. No return rollers: the upper run
    lies on the road wheels' tops."""
    circles = [(x, WHEEL_Z, WHEEL_R + TRACK_T) for x in ROAD_X]
    circles += [(IDLER[0], IDLER[1], IDLER[2] + TRACK_T), (SPROCKET[0], SPROCKET[1], SPROCKET[2] + TRACK_T)]
    pts = []
    for cx, cz, r in circles:
        for i in range(24):
            a = 2 * math.pi * i / 24 + 0.01
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    pts = sorted(set(pts))

    def cross(o, a, c):
        return (a[0] - o[0]) * (c[1] - o[1]) - (a[1] - o[1]) * (c[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hl = (lower[:-1] + upper[:-1])[::-1]
    start = min(range(len(hl)), key=lambda i: abs(hl[i][0] - ROAD_X[0]) + abs(hl[i][1]) * 10)
    hl = hl[start:] + hl[:start]
    out = []
    for a, c in zip(hl, hl[1:] + hl[:1]):
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.8))
        for k in range(n):
            out.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
    return out


def tread(name, side):
    """One track as a closed band; U runs along it (W3DTankDraw scrolls meshes named TREADS*)."""
    b = Builder(name)
    path = track_path()
    n = len(path)
    normals = []
    for i in range(n):
        p0, p2 = path[i - 1], path[(i + 1) % n]
        tx, tz = p2[0] - p0[0], p2[1] - p0[1]
        l = math.hypot(tx, tz) or 1
        normals.append((-tz / l, tx / l))
    inner = [(p[0] + nx * TRACK_T, p[1] + nz * TRACK_T) for p, (nx, nz) in zip(path, normals)]
    ya, yb = (TRK_Y0, TRK_Y1) if side > 0 else (-TRK_Y1, -TRK_Y0)
    u = [0.0]
    for i in range(1, n + 1):
        a, c = path[i - 1], path[i % n]
        u.append(u[-1] + math.hypot(c[0] - a[0], c[1] - a[1]) * S * TREAD_U_PER_UNIT)
    for i in range(n):
        j = (i + 1) % n
        u0, u1 = u[i], u[i + 1]
        (x0, z0), (x1, z1) = path[i], path[j]
        (ix0, iz0), (ix1, iz1) = inner[i], inner[j]
        b.poly([(x0, ya, z0), (x1, ya, z1), (x1, yb, z1), (x0, yb, z0)], PAINT_RUBBER,
               [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)])
        b.poly([(ix0, yb, iz0), (ix1, yb, iz1), (ix1, ya, iz1), (ix0, ya, iz0)], PAINT_RUBBER,
               [(u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0)])
        b.poly([(x0, yb, z0), (x1, yb, z1), (ix1, yb, iz1), (ix0, yb, iz0)], PAINT_RUBBER,
               [(u0, 0.97), (u1, 0.97), (u1, 1.0), (u0, 1.0)])
        b.poly([(ix0, ya, iz0), (ix1, ya, iz1), (x1, ya, z1), (x0, ya, z0)], PAINT_RUBBER,
               [(u0, 0.0), (u1, 0.0), (u1, 0.03), (u0, 0.03)])
    return b


# ============================================================================================ turret
# the cast dome: a plan radius per direction (front a little flatter, rear fuller), scaled by k(z) per height
T_Z0 = DECK - 0.02
DOME = [(T_Z0, 0.96), (1.52, 1.0), (1.70, 0.995), (1.88, 0.955), (2.02, 0.88), (2.14, 0.77), (2.23, 0.62),
        (2.28, 0.48)]
T_Z1 = DOME[-1][0]            # the flat roof
SEG = 28


def dome_r(theta):
    """Plan radius at the dome's widest (theta 0 = forward, counter-clockwise seen from above)."""
    return 1.31 - 0.09 * math.cos(theta)


def dome_k(z):
    if z <= DOME[0][0]:
        return DOME[0][1]
    for (z0, k0), (z1, k1) in zip(DOME, DOME[1:]):
        if z <= z1:
            return k0 + (k1 - k0) * (z - z0) / (z1 - z0)
    return DOME[-1][1]


def dome_pt(theta, z, off=0.0):
    r = dome_r(theta) * dome_k(z) + off
    return (TX + r * math.cos(theta), r * math.sin(theta), z)


def dome(b):
    rings = [[dome_pt(2 * math.pi * i / SEG, z) for i in range(SEG)] for z, _ in DOME]
    b.loft(rings)


def turret(b):
    dome(b)
    # gun mantlet collar (the canvas dust cover's ring) where the gun leaves the dome
    xf = dome_pt(0.0, GZ)[0]
    b.cyl((xf - 0.20, 0, GZ), (xf + 0.22, 0, GZ), 0.30, 0.26, seg=14)
    b.box((xf + 0.10, 0.27, GZ + 0.10), (0.10, 0.08, 0.08), PAINT_BLACK)         # coax MG port
    # gunner's sight hood (left front of the roof)
    b.box((TX + 0.52, 0.42, T_Z1 - 0.06), (0.30, 0.24, 0.24))
    b.box((TX + 0.675, 0.42, T_Z1 - 0.02), (0.012, 0.18, 0.10), PAINT_GLASS)
    # commander's cupola (left) with periscopes and the OU-3GK infrared light in front of it
    cx, cy = TX - 0.22, 0.55
    b.cyl((cx, cy, T_Z1 - 0.12), (cx, cy, T_Z1 + 0.08), 0.40, seg=16)
    b.cyl((cx, cy, T_Z1 + 0.08), (cx, cy, T_Z1 + 0.13), 0.31, seg=14, paint=PAINT_METAL)
    for a in range(4):
        ang = math.radians(-60 + 40 * a)
        b.box((cx + 0.38 * math.cos(ang), cy + 0.38 * math.sin(ang), T_Z1 + 0.05), (0.08, 0.13, 0.08), PAINT_GLASS,
              rot_z=ang)
    b.box((cx + 0.48, cy, T_Z1 + 0.14), (0.16, 0.16, 0.14))
    b.box((cx + 0.565, cy, T_Z1 + 0.14), (0.012, 0.12, 0.10), PAINT_LIGHT)
    # loader's hatch (right) and the ventilator dome
    lx, ly = TX - 0.28, -0.55
    b.cyl((lx, ly, T_Z1 - 0.10), (lx, ly, T_Z1 + 0.05), 0.36, seg=14)
    b.cyl((lx, ly, T_Z1 + 0.05), (lx, ly, T_Z1 + 0.08), 0.29, seg=12, paint=PAINT_METAL)
    b.cyl((TX + 0.28, -0.12, T_Z1 - 0.04), (TX + 0.28, -0.12, T_Z1 + 0.07), 0.16, 0.12, seg=10)
    # DShKM 12.7 mm on the loader's ring mount (the 1972 fit)
    b.group = G_HMG
    b.cyl((lx, ly, T_Z1 + 0.08), (lx, ly, T_Z1 + 0.40), 0.045, seg=6, paint=PAINT_METAL)
    b.box((lx + 0.10, ly, T_Z1 + 0.46), (0.62, 0.15, 0.16), PAINT_METAL)
    b.cyl((lx + 0.40, ly, T_Z1 + 0.47), (lx + 1.55, ly, T_Z1 + 0.47), 0.034, seg=6, paint=PAINT_METAL)
    b.cyl((lx + 1.40, ly, T_Z1 + 0.47), (lx + 1.60, ly, T_Z1 + 0.47), 0.055, seg=8, paint=PAINT_METAL)
    b.box((lx + 0.08, ly - 0.18, T_Z1 + 0.42), (0.30, 0.16, 0.22))              # ammo box
    b.box((lx - 0.20, ly, T_Z1 + 0.50), (0.12, 0.06, 0.10), PAINT_METAL)        # spade grips
    b.group = 0
    # Luna L-2G infrared searchlight on the right of the gun, on its bracket
    b.group = G_SEARCH
    sx, sy, sz = xf - 0.05, -0.66, GZ + 0.12
    b.cyl((sx - 0.22, sy, sz), (sx + 0.16, sy, sz), 0.21, 0.23, seg=14)
    b.cyl((sx + 0.16, sy, sz), (sx + 0.19, sy, sz), 0.19, seg=14, paint=PAINT_LIGHT)
    b.box((sx - 0.10, sy + 0.20, sz - 0.05), (0.14, 0.24, 0.08), PAINT_METAL)
    b.group = 0
    # hand rails along the dome sides
    b.group = G_RAILS
    for s in (1, -1):
        zr = 2.05
        pts = [dome_pt(s * math.radians(a), zr, 0.07) for a in (70, 100, 130, 152)]
        b.tube(pts, 0.025, paint=PAINT_METAL)
        for p in (pts[0], pts[-1]):
            q = dome_pt(math.atan2(p[1], p[0] - TX), zr, -0.02)
            b.cyl(q, p, 0.02, seg=4, paint=PAINT_METAL)
    b.group = 0
    # whip antenna (left rear)
    b.group = G_ANT
    ab = dome_pt(math.radians(160), 2.10, -0.02)
    b.cyl(ab, (ab[0], ab[1], 2.32), 0.06, seg=6, paint=PAINT_METAL)
    b.cyl((ab[0], ab[1], 2.32), (ab[0] - 0.08, ab[1], 3.80), 0.012, seg=4, paint=PAINT_BLACK)
    b.group = 0
    # snorkel tube stowed across the turret rear, with its brackets; the spent-case port
    b.group = G_SNORKEL
    rx = dome_pt(math.pi, 1.62)[0]
    b.cyl((rx - 0.06, -0.80, 1.60), (rx - 0.06, 0.48, 1.60), 0.10, seg=10)
    b.cyl((rx - 0.06, -0.82, 1.60), (rx - 0.06, -0.76, 1.60), 0.12, seg=10, paint=PAINT_METAL)
    for y in (-0.55, 0.25):
        b.box((rx + 0.02, y, 1.60), (0.14, 0.05, 0.26), PAINT_METAL)
    b.group = 0
    b.box((dome_pt(math.pi, 1.95)[0] + 0.01, 0.35, 1.95), (0.06, 0.34, 0.28), PAINT_METAL)
    # lifting eyes on the dome
    for ang in (35, 145, 215, 325):
        p = dome_pt(math.radians(ang), 2.12, 0.0)
        b.box(p, (0.10, 0.10, 0.08), PAINT_METAL, rot_z=math.radians(ang))


def gun(ng=False):
    """The 115 mm U-5TS on BARREL01: a slim tube with the bore evacuator about a third back from the muzzle. The last
    0.6 m is the team-colour sleeve HOUSECOLOR02 (gun_hc). NG: thicker, a heat-sink fin pack behind the evacuator and
    a muzzle brake."""
    b = Builder("BARREL_NG" if ng else "BARREL01")
    z = GZ
    k = 1.25 if ng else 1.0
    m = MUZZLE_X
    x0 = dome_pt(0.0, GZ)[0] + 0.10
    fe = m - 1.55                     # bore evacuator start
    segs = [(x0, x0 + 0.30, 0.125, 0.115), (x0 + 0.30, fe - 0.06, 0.112, 0.104), (fe - 0.06, fe, 0.104, 0.165),
            (fe, fe + 0.50, 0.170, 0.170), (fe + 0.50, fe + 0.56, 0.165, 0.100), (fe + 0.56, m - 0.60, 0.098, 0.095)]
    for a, c, r0, r1 in segs:
        b.cyl((a, 0, z), (c, 0, z), r0 * k, r1 * k, seg=12)
    if ng:
        for i in range(4):
            x = fe - 0.50 + 0.10 * i
            b.cyl((x, 0, z), (x + 0.05, 0, z), 0.23, seg=12, paint=PAINT_METAL)
        b.cyl((m - 0.38, 0, z), (m, 0, z), 0.18, seg=14)
        for s in (1, -1):
            b.box((m - 0.19, s * 0.15, z), (0.16, 0.10, 0.18), PAINT_BLACK)
        b.cyl((m - 0.02, 0, z), (m + 0.002, 0, z), 0.07, seg=10, paint=PAINT_BLACK)
    else:
        b.cyl((m - 0.02, 0, z), (m + 0.002, 0, z), 0.065, seg=10, paint=PAINT_BLACK)
    return b


def gun_hc(ng=False):
    b = Builder("HC02_NG" if ng else "HOUSECOLOR02")
    m = MUZZLE_X
    if ng:
        b.cyl((m - 0.80, 0, GZ), (m - 0.38, 0, GZ), 0.15, seg=14)
    else:
        b.cyl((m - 0.60, 0, GZ), (m, 0, GZ), 0.108, seg=14)
    return b


def ng_pack():
    """The Nuke general's power pack: a big canister on cradles behind the turret, and two coolant pipes arching over
    the dome from its front flanks to it (EA's NG has such a loop)."""
    b = Builder("REACTOR")
    xc, zc = dome_pt(math.pi, 2.0)[0] - 0.55, 2.02
    b.group = G_CANISTER
    b.cyl((xc, -0.95, zc), (xc, 0.95, zc), 0.33, seg=14)
    for s in (1, -1):
        b.cyl((xc, s * 0.95, zc), (xc, s * 1.02, zc), 0.28, seg=14, paint=PAINT_METAL)
        b.box((xc + 0.32, s * 0.62, 1.86), (0.56, 0.10, 0.22), PAINT_METAL)
    b.cyl((xc, 0, zc + 0.31), (xc, 0, zc + 0.45), 0.11, seg=10, paint=PAINT_METAL)
    b.group = G_PIPES
    for s in (1, -1):
        path = [dome_pt(s * math.radians(55), 1.95, 0.02), dome_pt(s * math.radians(65), 2.20, 0.12),
                (TX - 0.30, s * 0.95, 2.50), (TX - 1.10, s * 0.80, 2.42), (xc + 0.05, s * 0.50, zc + 0.28)]
        b.tube(path, 0.065, seg=6)
    b.group = 0
    return b


# ============================================================================================ team colour
def band(b, a0, a1, z0, z1, step=7.5):
    """A team-colour band on the dome from angle a0 to a1 (degrees), z0..z1 high, standing 2.5 cm proud: a closed
    rectangle section swept along the arc."""
    n = max(2, int(round((a1 - a0) / step)) + 1)
    rings = []
    for i in range(n):
        t = math.radians(a0 + (a1 - a0) * i / (n - 1))
        rings.append([dome_pt(t, z0, -0.02), dome_pt(t, z0, 0.025), dome_pt(t, z1, 0.025), dome_pt(t, z1, -0.02)])
    b.loft(rings)


def housecolor03():
    """HOUSECOLOR03 (on the turret's bone): a band around the dome (open at the gun and behind the snorkel) and the
    tarp roll strapped on the turret rear."""
    b = Builder("HOUSECOLOR03")
    band(b, 40, 146, 1.50, 1.72)
    band(b, 214, 320, 1.50, 1.72)
    rx = dome_pt(math.pi, 1.92)[0]
    b.cyl((rx - 0.08, -0.72, 1.92), (rx - 0.08, 0.72, 1.92), 0.16, seg=10, paint=PAINT_TARP)
    return b


def muzzle_flash():
    """MUZZLEFX01: crossed quads in the bone's own space (EA's flash texture by name, EXTnkMzl01; not shipped)."""
    b = Builder("MUZZLEFX01")
    x0 = (MUZZLE_X * S) - piv["MUZZLEFX01"]["wt"][0]
    x1 = x0 + 9.4
    w = 2.6
    quads = [[(x0, -w, 0), (x1, -w, 0), (x1, w, 0), (x0, w, 0)], [(x0, 0, -w), (x1, 0, -w), (x1, 0, w), (x0, 0, w)]]
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for q in quads:
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-t62a")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hc01 = Builder("HOUSECOLOR01")
    hull(ch)
    fender_kit(ch, hc01)
    tu = Builder("TURRET01")
    turret(tu)
    # bake order = t62a_paint's OBJ_* ids
    builders = (ch, running_gear(), tu, gun(), hc01, gun_hc(), housecolor03(), ng_pack(), gun(True), gun_hc(True))
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR01", -1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=14.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=tp.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X, idler=list(IDLER),
               wheel_r=WHEEL_R, tx=TX, deck=DECK, t_z1=T_Z1, gz=GZ, muzzle_x=MUZZLE_X, nose=NOSE, tail=TAIL,
               hull_y=HULL_Y, fend_y=FEND_Y, spon_z=SPON_Z, glacis=[list(G0), list(G1)],
               dome_x_rear=dome_pt(math.pi, 1.62)[0], dome_x_front=dome_pt(0.0, GZ)[0])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_T62A": tp.paint(maps, geo, "new")[0],
        "RM_T62A_D": tp.paint(maps, geo, "damaged")[0],
        "RM_T62A_D1": tp.paint(maps, geo, "hulk")[0],
        "RM_T62AHC": tp.paint(maps, geo, "hc")[0],
        "RM_T62AHC_D": tp.paint(maps, geo, "hc_damaged")[0],
        "RM_T62ANG": tp.paint(maps, geo, "new", ng=True)[0],
        "RM_T62ANG_D": tp.paint(maps, geo, "damaged", ng=True)[0],
        "RM_T62ATrack": abrams_paint.track_texture(),
        "RM_T62ATrack_D": abrams_paint.track_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}

    def variant(src, name, drop):
        c = rmlib.copy_object(by[src], name)
        rmlib.drop_groups(c, drop)
        return c

    def parts(texture, hc_texture, track, chassis, turret_ob, hc01_ob, ng=False):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body"),
             dict(object=by["WHEELS"], name="WHEELS", bone="CHASSIS", kind="body"),
             dict(object=by["TREADSL01"], name="TREADSL01", bone="CHASSIS", kind="tread"),
             dict(object=by["TREADSR01"], name="TREADSR01", bone="CHASSIS", kind="tread"),
             dict(object=turret_ob, name="TURRET01", bone="TURRET01", kind="body"),
             dict(object=by["BARREL_NG" if ng else "BARREL01"], name="BARREL01", bone="BARREL01", kind="body"),
             dict(object=hc01_ob, name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor"),
             dict(object=by["HC02_NG" if ng else "HOUSECOLOR02"], name="HOUSECOLOR02", bone="HOUSECOLOR02",
                  kind="housecolor"),
             dict(object=by["HOUSECOLOR03"], name="HOUSECOLOR03", bone="HOUSECOLOR03", kind="housecolor"),
             dict(object=flash, name="MUZZLEFX01", bone="MUZZLEFX01", kind="fx", local=True)]
        if ng:
            p.insert(5, dict(object=by["REACTOR"], name="REACTOR", bone="TURRET01", kind="body"))
        for q in p:
            q["texture"] = {"body": texture, "housecolor": hc_texture, "tread": track, "fx": "EXTnkMzl01"}[q["kind"]] \
                + ".tga"
        return p

    report = []

    def export(fname, plist):
        n = rmlib.export_w3d(os.path.join(out_w3d, fname + ".w3d"), fname.upper(), orig[fname.upper()].pivots, plist)
        report.append((fname, n))

    export("nvbtmstr", parts("RM_T62A", "RM_T62AHC", "RM_T62ATrack", by["CHASSIS"], by["TURRET01"],
                             by["HOUSECOLOR01"]))
    export("nvbtmstrng", parts("RM_T62ANG", "RM_T62AHC", "RM_T62ATrack", by["CHASSIS"], by["TURRET01"],
                               by["HOUSECOLOR01"], ng=True))
    # damaged: scorched, a left box, the rear fuel tank, the right drum, the right mud guard and the splash board, the
    # machine gun, the searchlight and the antenna gone
    drop_ch = {G_BOX_L[1], G_TANK_R[2], G_DRUM_R, G_FENDER_R, G_SPLASH}
    ch_d = variant("CHASSIS", "CHASSIS_D", drop_ch)
    hc_d = variant("HOUSECOLOR01", "HC01_D", drop_ch)
    tu_d = variant("TURRET01", "TURRET_D", {G_HMG, G_SEARCH, G_ANT})
    export("nvbtmstr_d", parts("RM_T62A_D", "RM_T62AHC_D", "RM_T62ATrack_D", ch_d, tu_d, hc_d))
    export("nvbtmstrng_d", parts("RM_T62ANG_D", "RM_T62AHC_D", "RM_T62ATrack_D", ch_d, tu_d, hc_d, ng=True))
    # hulk: the burnt hull, the turret is gone (it flies as _D2); the boxes, tanks, drums, log, lights and mud guards
    # gone; the tracks as plain meshes
    ch_h = variant("CHASSIS", "CHASSIS_H", set(G_BOX_L) | set(G_TANK_R) | {G_BOX_RF, G_DRUM_L, G_DRUM_R, G_LOG,
                                                                             G_LIGHTS, G_FENDER_L, G_FENDER_R,
                                                                             G_SPLASH})
    tex_h = "RM_T62A_D1.tga"
    export("nvbtmstr_d1", [dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture=tex_h),
                           dict(object=by["WHEELS"], name="WHEELS", bone="CHASSIS", kind="body", texture=tex_h),
                           dict(object=by["TREADSL01"], name="TRACKL", bone="CHASSIS", kind="body",
                                texture="RM_T62ATrack_D.tga"),
                           dict(object=by["TREADSR01"], name="TRACKR", bone="CHASSIS", kind="body",
                                texture="RM_T62ATrack_D.tga")])
    # debris: the turret (with its band and tarp, burnt) at the turret bone, the gun at the barrel bone
    tu_deb = variant("TURRET01", "TURRET_DEB", {G_HMG, G_ANT, G_RAILS})
    sh = Matrix.Translation(-TURRET_W)
    export("nvbtmstr_d2", [dict(object=tu_deb, name="TURRET01", bone="TURRET01", kind="body", texture=tex_h,
                                transform=sh),
                           dict(object=by["HOUSECOLOR03"], name="TARP", bone="TURRET01", kind="body", texture=tex_h,
                                transform=sh)])
    sh = Matrix.Translation(-BARREL_W)
    export("nvbtmstr_d3", [dict(object=by["BARREL01"], name="BARREL01", bone="BARREL01", kind="body", texture=tex_h,
                                transform=sh),
                           dict(object=by["HOUSECOLOR02"], name="SLEEVE", bone="BARREL01", kind="body", texture=tex_h,
                                transform=sh)])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-t62a.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "t62a.blend"))


main()
