"""ZBD-04 electronic-warfare variant ("ZBD-04 EW") for the realism mod: replaces the look of the China ECM tank
(model NVBanshee in Zero Hour).

    blender -b --factory-startup --python ecm.py -- --orig <dir with nvbanshee*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvbanshee.w3d, nvbanshee_d.w3d (REALLYDAMAGED), nvbanshee_d1.w3d (RUBBLE and the hulk
DeadChinaECMTankHulk), nvbanshee_d2.w3d (the jammer turret thrown off by OCL_ChinaTankECMDebris),
<out>/Art/Textures/RM_Ecm*.dds, <out>/build-report-ecm.txt and previews (texture PNGs, bake.npz, ecm.blend) in
<out>/preview-ecm. The W3D files keep the original names and bones (read from --orig at build time and written back
unchanged). Visual only: no INI changes.

What the ECM tank does with its model (ChinaTankECM and the Infa_, Nuke_, Tank_ copies, all the same): W3DTankDraw,
Turret = TURRET01 (yaw only, idle-scans all the time); the jamming weapon's beam starts at WEAPONA01 (a child of
TURRET01, ExtraPublicBone); TREADSL01 / TREADSR02 scroll (EA's odd numbering, kept); HEADLIGHT01/02 are the night
beams (the engine shows HEADLIGHT* meshes at night only); BLINKINGLIGHTS is EA's rear light bar (a Coplight quad, not
used by the INI); team colour on HOUSECOLOR06 (chassis: EA's blue skirt strips). No sub-object is shown or hidden and
EA's files carry no animation (no 0x200 chunk), so there is none to write. The hull bone is CHASIS (EA's spelling) in
the intact and damaged files and CHASSIS in the hulk.

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres). The hull is
the ZBD-04A hull of the Dragon (dragon.py, same numbers, so the two read as one family), moved 0.30 m back so the
jammer turret, whose bone is 1.35 m behind the origin, sits on the rear (troop compartment) roof as on a real
command/EW conversion: hull 7.25 m long, 3.3 m over the side armour, roof 1.85 m, six road wheels, front sprocket.
The 100 mm turret is gone; on the rear roof a low armoured equipment turret carries a big tilted jammer array (2.4 x
1.4 m) on a yoke, its face centre exactly on WEAPONA01 (1.24 m ahead of and 0.89 m over the turret bone), so the
jamming beam leaves the array; behind it a small dish, a telescopic mast with a log-periodic ("fishbone") antenna and
two whips. On the hull: two bicone antennas on the front roof corners, two whips on the rear stowage boxes, the
commander's cupola and a power unit on the front roof, two beacons on the rear roof (BLINKINGLIGHTS).

S = 4.5 game units per metre (as the Dragon): the scale rule S = 4.57 * (D / 7) ^ -0.3 with D = 7.25 m gives 4.52.
Hull 32.6 units long, 14.9 wide (EA's chassis 27.5 x 19.0). The tread meshes hang on EA's TREADSL01 / TREADSR02 bones
(y +6.1 / -9.4, asymmetric in EA's file) but are drawn at the ZBD-04's track centres (y +-1.37 m), so they scroll as
before. The hulk object is placed by EA's OCL 6.62 units behind the tank (EA's own hulk jumps back as much); it is
left that way (the smoke bones belong to that place).
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import ecm_paint  # noqa: E402
import abrams_paint  # noqa: E402
import style  # noqa: E402
import w3dwrite  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.5                     # game units per metre (see the docstring)
TREAD_U_PER_UNIT = 0.45     # tread texture repeats per game unit (as the Dragon)

NAMES = ("NVBANSHEE", "NVBANSHEE_D", "NVBANSHEE_D1", "NVBANSHEE_D2")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVBANSHEE"].pivots}
piv_d = {p["name"]: p for p in orig["NVBANSHEE_D"].pivots}


def bone_m(name, table=piv):
    return Vector(table[name]["wt"]) / S


TP = bone_m("TURRET01")            # turret rotation axis (m)
TX, TY = TP.x, 0.0                 # (the bone is 0.002 m off the centre line)
WA = bone_m("WEAPONA01")           # the jamming beam's origin: the array's face centre
WA = Vector((WA.x, 0.0, WA.z))
M = Matrix.Scale(S, 4)

# face groups (variants drop some; debris keeps some)
G_SKIRT_L, G_SKIRT_R = (1, 2, 3), (4, 5, 6)     # side armour + skirt panels, front to rear
G_BOX_L, G_BOX_R, G_VANE, G_HOLE = 7, 8, 9, 10
G_DISH, G_LPDA, G_ANT_L, G_ANT_R, G_ELEM_A = 11, 12, 13, 14, 15
G_BICONE_L, G_BICONE_R, G_WHIP_L, G_WHIP_R = 16, 17, 18, 19
G_FACE, G_TBODY = 20, 21
G_WHEEL = (30, 31, 32, 33, 34, 35)
G_IDLER, G_SPROCKET = 36, 37

# ============================================================================================ hull and running gear
# the Dragon's ZBD-04A hull (dragon.py) moved back by XO
XO = -0.30
BELLY = 0.42
ROOF = 1.85
UB = 0.92                    # upper hull (over the tracks) bottom
HW = 1.58                    # upper hull half width
LW = 1.12                    # lower hull half width (between the tracks)
X_REAR, X_GLACIS, X_NOSE = -3.40 + XO, 1.95 + XO, 3.82 + XO
Z_NOSE = 1.05
SLOPE = math.atan2(ROOF - Z_NOSE, X_NOSE - X_GLACIS)
SKIRT_Y = 1.60               # skirt / side armour inner face (|y|)
PANELS = [(1.05 + XO, 2.75 + XO), (-0.80 + XO, 0.95 + XO), (-2.95 + XO, -0.90 + XO)]   # front to rear (x0, x1)

TRK_Y0, TRK_Y1 = 1.16, 1.58  # track belt (|y|)
ROAD_X = [v + XO for v in (2.15, 1.30, 0.45, -0.40, -1.25, -2.10)]
WHEEL_R = 0.32
TRACK_T = 0.07
WHEEL_Z = TRACK_T + WHEEL_R
SPROCKET = (2.92 + XO, 0.58, 0.27)  # front drive sprocket (x, z, r)
IDLER = (-2.98 + XO, 0.56, 0.27)    # rear idler
LAMP = (3.66 + XO, 1.30, Z_NOSE + 0.12)   # headlights (x, |y|, z)
BOX_X = (-3.62, -2.48)              # rear stowage boxes (x0, x1)
BICONE = (1.30, 1.28)               # bicone antennas (x, |y|)
BEACON = (-3.50, 0.55)              # beacons (x, |y|)


def glacis_z(x):
    return ROOF - (x - X_GLACIS) * math.tan(SLOPE)


def hull(b):
    # lower hull between the tracks: belly, lower glacis, rear plate
    b.prism_y([(-3.30 + XO, BELLY), (2.80 + XO, BELLY), (3.80 + XO, 0.96), (3.80 + XO, 1.04), (-3.38 + XO, 1.04),
               (-3.40 + XO, 0.60)], -LW, LW)
    # upper hull over the tracks: chamfered roof edges, the long shallow upper glacis of the ZBD-04

    def ring(x, zb, zt, w=HW, c=0.14):
        c = min(c, zt - zb - 0.02)
        return [(x, w, zb), (x, w, zt - c), (x, w - c, zt), (x, -(w - c), zt), (x, -w, zt - c), (x, -w, zb)]
    b.loft([ring(X_REAR, UB, ROOF - 0.05), ring(X_REAR + 0.10, UB, ROOF), ring(X_GLACIS, UB, ROOF),
            ring(X_NOSE, UB, Z_NOSE)])
    # turret ring collar; the dark well under the turret (only the hulk shows it)
    b.cyl((TX, TY, ROOF - 0.01), (TX, TY, ROOF + 0.06), 1.00, seg=16, paint=PAINT_METAL)
    b.group = G_HOLE
    b.cyl((TX, TY, ROOF + 0.06), (TX, TY, ROOF + 0.075), 0.88, seg=16, paint=PAINT_BLACK)
    b.group = 0
    # upper glacis: driver's hatch and periscopes (front left), engine grille (front right), the folded trim vane
    a = SLOPE
    gz = glacis_z
    x = 2.25 + XO
    b.box((x, 0.78, gz(x) + 0.04), (0.58, 0.56, 0.08), rot_y=a)
    for k in range(3):
        x = 2.62 + XO
        b.box((x, 0.62 + 0.16 * k, gz(x) + 0.06), (0.06, 0.12, 0.07), PAINT_GLASS, rot_y=a)
    x = 2.40 + XO
    b.box((x, -0.72, gz(x) + 0.015), (0.80, 0.86, 0.03), PAINT_GRILLE, rot_y=a)
    b.group = G_VANE
    x = 3.40 + XO
    b.box((x, 0.0, gz(x) + 0.055), (0.72, 2.80, 0.08), rot_y=a)
    for s in (1, -1):
        x = 3.06 + XO
        b.box((x, s * 1.10, gz(x) + 0.10), (0.10, 0.10, 0.10), PAINT_METAL, rot_y=a)
    b.group = 0
    for s in (1, -1):
        # headlights in guards on the nose corners, tow hooks front and rear, tail lights
        lx, ly, lz = LAMP
        b.box((lx, s * ly, lz), (0.16, 0.24, 0.16))
        b.box((lx + 0.085, s * ly, lz), (0.012, 0.18, 0.11), PAINT_LIGHT)
        b.box((3.70 + XO, s * 0.80, 0.58), (0.20, 0.14, 0.14), PAINT_METAL)
        b.box((X_REAR - 0.04, s * 0.80, 0.58), (0.16, 0.14, 0.14), PAINT_METAL)
        b.box((X_REAR - 0.01, s * 1.32, 1.60), (0.04, 0.16, 0.10), PAINT_LIGHT)
        # water-jet outlets on the rear plate (the ZBD-04 swims)
        b.cyl((X_REAR + 0.01, s * 0.85, 0.78), (X_REAR - 0.07, s * 0.85, 0.78), 0.20, seg=12)
        b.cyl((X_REAR - 0.065, s * 0.85, 0.78), (X_REAR - 0.075, s * 0.85, 0.78), 0.14, seg=12, paint=PAINT_BLACK)
        # lifting eyes
        b.box((1.70 + XO, s * 1.36, ROOF + 0.03), (0.10, 0.04, 0.07), PAINT_METAL)
        # side armour (ZBD-04A appliqué) and the skirts under it, in three panels a side
        for k, (x0, x1) in enumerate(PANELS):
            b.group = (G_SKIRT_L if s > 0 else G_SKIRT_R)[k]
            ya, yb = sorted((s * (HW - 0.01), s * (HW + 0.11)))
            b.prism_y([(x0, 1.10), (x1, 1.10), (x1 + 0.06, 1.42), (x1, 1.74), (x0, 1.74), (x0 - 0.06, 1.42)], ya, yb)
            ya, yb = sorted((s * SKIRT_Y, s * (SKIRT_Y + 0.06)))
            b.prism_y([(x0, 0.50), (x1, 0.50), (x1 + 0.08, 0.60), (x1 + 0.08, 0.98), (x0, 0.98)], ya, yb)
            b.group = 0
        # stowage boxes on the rear roof corners, a whip antenna on each
        b.group = G_BOX_L if s > 0 else G_BOX_R
        bx = (BOX_X[0] + BOX_X[1]) / 2
        b.box((bx, s * 1.22, ROOF + 0.15), (BOX_X[1] - BOX_X[0], 0.56, 0.30))
        b.box((bx, s * 1.22, ROOF + 0.305), (BOX_X[1] - BOX_X[0] - 0.10, 0.48, 0.012), PAINT_METAL)
        b.group = G_WHIP_L if s > 0 else G_WHIP_R
        ax, ay = BOX_X[0] + 0.14, s * 1.38
        b.cyl((ax, ay, ROOF + 0.30), (ax, ay, ROOF + 0.42), 0.06, seg=6, paint=PAINT_BLACK)
        b.cyl((ax, ay, ROOF + 0.42), (ax - 0.15, ay, ROOF + 2.10), 0.018, 0.008, seg=4, paint=PAINT_BLACK)
        # bicone (discone) antennas on short masts on the front roof corners
        b.group = G_BICONE_L if s > 0 else G_BICONE_R
        cx, cy = BICONE[0], s * BICONE[1]
        b.cyl((cx, cy, ROOF - 0.01), (cx, cy, ROOF + 0.06), 0.12, seg=8, paint=PAINT_METAL)
        b.cyl((cx, cy, ROOF + 0.06), (cx, cy, ROOF + 0.55), 0.035, seg=6, paint=PAINT_METAL)
        b.cyl((cx, cy, ROOF + 0.55), (cx, cy, ROOF + 0.78), 0.20, 0.03, seg=10)
        b.cyl((cx, cy, ROOF + 0.78), (cx, cy, ROOF + 1.01), 0.03, 0.20, seg=10)
        b.cyl((cx, cy, ROOF + 1.01), (cx, cy, ROOF + 1.30), 0.012, seg=4, paint=PAINT_BLACK)
        b.group = 0
    # exhaust grille on the right front side (front engine)
    b.box((2.05 + XO, -(HW + 0.01), 1.45), (0.55, 0.03, 0.30), PAINT_GRILLE)
    # rear door with its vision block
    b.box((X_REAR - 0.02, 0.0, 1.20), (0.05, 0.86, 0.96))
    b.box((X_REAR - 0.05, 0.0, 1.50), (0.015, 0.18, 0.10), PAINT_GLASS)
    b.box((X_REAR - 0.05, 0.30, 1.10), (0.04, 0.05, 0.22), PAINT_METAL)
    # front roof: the commander's cupola with periscopes (left), the jammers' power unit with its cooler (right)
    cx, cy = 0.95, 0.62
    b.cyl((cx, cy, ROOF - 0.01), (cx, cy, ROOF + 0.22), 0.36, 0.33, seg=12)
    b.cyl((cx, cy, ROOF + 0.22), (cx, cy, ROOF + 0.29), 0.27, seg=12, paint=PAINT_METAL)
    b.box((cx, cy, ROOF + 0.305), (0.36, 0.06, 0.03), PAINT_METAL)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        b.box((cx + 0.33 * math.cos(a), cy + 0.33 * math.sin(a), ROOF + 0.16), (0.05, 0.14, 0.08), PAINT_GLASS,
              rot_z=a)
    px, py = 0.80, -0.68
    b.box((px, py, ROOF + 0.20), (0.95, 0.80, 0.40))
    b.box((px, py, ROOF + 0.405), (0.70, 0.60, 0.012), PAINT_GRILLE)
    b.box((px - 0.49, py, ROOF + 0.20), (0.03, 0.60, 0.26), PAINT_GRILLE)
    b.cyl((px + 0.30, py - 0.30, ROOF + 0.40), (px + 0.30, py - 0.30, ROOF + 0.62), 0.06, seg=8, paint=PAINT_BLACK)
    # cable ducts from the power unit to the turret ring
    b.tube([(px - 0.48, py + 0.25, ROOF + 0.06), (TX + 1.05, -0.30, ROOF + 0.06)], 0.05, paint=PAINT_BLACK)


def beacons():
    """BLINKINGLIGHTS (EA's rear light bar): two beacons on the rear roof, red lenses (the paint makes LIGHT faces
    behind the middle red)."""
    b = Builder("BLINKINGLIGHTS")
    bx, by = BEACON
    for s in (1, -1):
        b.cyl((bx, s * by, ROOF - 0.01), (bx, s * by, ROOF + 0.08), 0.11, seg=10, paint=PAINT_METAL)
        b.cyl((bx, s * by, ROOF + 0.08), (bx, s * by, ROOF + 0.24), 0.08, 0.06, seg=10, paint=PAINT_LIGHT)
        b.cyl((bx, s * by, ROOF + 0.24), (bx, s * by, ROOF + 0.27), 0.07, seg=10, paint=PAINT_METAL)
    return b


def running_gear(side):
    """Road wheels, front sprocket and rear idler of one side (static meshes on the hull)."""
    s = side
    b = Builder("WHEELSL" if s > 0 else "WHEELSR")
    ya, yb = sorted((s * 1.20, s * 1.54))
    for k, x in enumerate(ROAD_X):
        b.group = G_WHEEL[k]
        b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.05, WHEEL_R, ya, yb, seg=12, paint=PAINT_RUBBER)
        b.cyl((x, s * 1.50, WHEEL_Z), (x, s * 1.53, WHEEL_Z), WHEEL_R - 0.05, seg=12)
        b.cyl((x, s * 1.53, WHEEL_Z), (x, s * 1.56, WHEEL_Z), 0.08, seg=6, paint=PAINT_METAL)
        a, c = sorted((s * 1.12, s * 1.30))
        b.cyl((x, a, WHEEL_Z), (x, c, WHEEL_Z), 0.06, seg=6, paint=PAINT_METAL)
    b.group = G_SPROCKET
    sx, sz, sr = SPROCKET
    for y0, y1 in ((s * 1.48, s * 1.54), (s * 1.20, s * 1.26)):
        a, c = sorted((y0, y1))
        b.star_y((sx, sz), sr + 0.03, sr - 0.03, 10, a, c, PAINT_METAL)
    a, c = sorted((s * 1.12, s * 1.50))
    b.cyl((sx, a, sz), (sx, c, sz), 0.17, seg=12, paint=PAINT_METAL)
    b.cyl((sx, s * 1.54, sz), (sx, s * 1.59, sz), 0.11, seg=8, paint=PAINT_METAL)
    b.group = G_IDLER
    ix, iz, ir = IDLER
    b.ring_tube((ix, iz), ir - 0.05, ir, ya, yb, seg=12, paint=PAINT_RUBBER)
    b.cyl((ix, s * 1.50, iz), (ix, s * 1.53, iz), ir - 0.05, seg=12)
    b.cyl((ix, s * 1.53, iz), (ix, s * 1.57, iz), 0.08, seg=8, paint=PAINT_METAL)
    b.group = 0
    return b


def track_path():
    """Outer surface of the track loop (x, z): the convex hull around the end road wheels, sprocket and idler."""
    circles = [(x, WHEEL_Z, WHEEL_R + TRACK_T) for x in (ROAD_X[0], ROAD_X[-1])]
    circles += [(SPROCKET[0], SPROCKET[1], SPROCKET[2] + TRACK_T), (IDLER[0], IDLER[1], IDLER[2] + TRACK_T)]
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
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.60))
        for k in range(n):
            out.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
    return out


def tread(name, side):
    """One track as a closed band; U runs along it (W3DTankDraw scrolls it)."""
    b = Builder(name)
    path = track_path()
    n = len(path)
    normals = []
    for i in range(n):
        p0, p2 = path[i - 1], path[(i + 1) % n]
        tx, tz = p2[0] - p0[0], p2[1] - p0[1]
        ln = math.hypot(tx, tz) or 1
        normals.append((-tz / ln, tx / ln))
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


# ============================================================================================ the jammer turret
T_Z0, T_Z1 = ROOF + 0.06, 2.55
T_HW0, T_HW1 = 1.08, 0.98          # turret side half width at the bottom and the top
T_LEAN = (T_HW0 - T_HW1) / (T_Z1 - T_Z0)
T_FRONT, T_REAR = TX + 0.95, TX - 1.00
T_BOT = outline([(T_FRONT, 0.0), (T_FRONT - 0.25, T_HW0), (T_REAR + 0.10, T_HW0), (T_REAR, T_HW0 - 0.12),
                 (T_REAR, 0.0)])
T_TOP = outline([(T_FRONT - 0.12, 0.0), (T_FRONT - 0.32, T_HW1), (T_REAR + 0.14, T_HW1), (T_REAR + 0.06, T_HW1 - 0.12),
                 (T_REAR + 0.06, 0.0)])

TILT = math.radians(25.0)          # the array leans back: its face looks forward and up
NRM = Vector((math.cos(TILT), 0.0, math.sin(TILT)))   # face normal
UP = Vector((-math.sin(TILT), 0.0, math.cos(TILT)))   # up along the face
ARR_W, ARR_H, ARR_T = 2.40, 1.40, 0.22
TRUN_Y = ARR_W / 2 + 0.04
DISH = (TX - 0.62, -0.48)          # small dish on the turret rear (x, y)
MAST = (TX - 0.58, 0.50)           # telescopic mast with the log-periodic antenna (x, y)
MAST_TOP = 3.70


def turret(b):
    b.group = G_TBODY
    b.plan_z([(x, y + TY) for x, y in T_BOT], T_Z0, [(x, y + TY) for x, y in T_TOP], T_Z1)
    # cooling grilles on the turret sides (rear half), roof hatch, lifting eyes
    for s in (1, -1):
        y = s * (T_HW0 - T_LEAN * 0.19 + 0.005)
        b.box((T_REAR + 0.37, y, T_Z0 + 0.19), (0.45, 0.02, 0.16), PAINT_GRILLE)
        b.box((TX + 0.40, s * (T_HW1 - 0.02), T_Z1 + 0.02), (0.10, 0.04, 0.07), PAINT_METAL)
    b.cyl((TX + 0.10, -0.40, T_Z1 - 0.01), (TX + 0.10, -0.40, T_Z1 + 0.06), 0.27, seg=10)
    b.box((TX + 0.10, -0.40, T_Z1 + 0.075), (0.30, 0.05, 0.03), PAINT_METAL)
    # equipment rack on the turret rear: two cases
    for s in (1, -1):
        b.box((T_REAR - 0.13, s * 0.48, T_Z0 + 0.30), (0.24, 0.62, 0.40))
        b.box((T_REAR - 0.255, s * 0.48, T_Z0 + 0.30), (0.012, 0.50, 0.06), PAINT_METAL)
    # the yoke: for each side a trunnion bearing on a triangular frame of two thick struts from the turret roof
    tc = WA - NRM * (ARR_T / 2)
    for s in (1, -1):
        yy = s * TRUN_Y
        t0, t1 = sorted((yy, yy + s * 0.14))
        b.cyl((tc.x, t0, tc.z), (tc.x, t1, tc.z), 0.13, seg=12, paint=PAINT_METAL)
        tp = (tc.x, yy + s * 0.07, tc.z)
        b.cyl((T_FRONT - 0.30, s * (T_HW1 - 0.06), T_Z1 - 0.02), tp, 0.075, seg=8)
        b.cyl((TX - 0.15, s * (T_HW1 - 0.06), T_Z1 - 0.02), tp, 0.075, seg=8)
        b.box((T_FRONT - 0.30, s * (T_HW1 - 0.06), T_Z1 + 0.02), (0.22, 0.16, 0.08), PAINT_METAL)
        b.box((TX - 0.15, s * (T_HW1 - 0.06), T_Z1 + 0.02), (0.22, 0.16, 0.08), PAINT_METAL)
    # elevation jack from the roof to the array's back
    b.cyl((TX + 0.05, 0.0, T_Z1 - 0.01), (tc.x - NRM.x * 0.12 - UP.x * 0.35, 0.0, tc.z - NRM.z * 0.12 - UP.z * 0.35),
          0.07, seg=8, paint=PAINT_METAL)
    # small dish on a pedestal at the rear right, looking back and up
    b.group = G_DISH
    dx, dy = DISH
    b.cyl((dx, dy, T_Z1 - 0.01), (dx, dy, T_Z1 + 0.30), 0.07, seg=8, paint=PAINT_METAL)
    ax = Vector((-0.55, -0.15, 0.82)).normalized()
    c0 = Vector((dx, dy, T_Z1 + 0.36))
    b.cyl(c0 - ax * 0.06, c0 + ax * 0.16, 0.10, 0.46, seg=14)
    b.cyl(c0 + ax * 0.16, c0 + ax * 0.18, 0.46, 0.44, seg=14, paint=PAINT_METAL)
    b.cyl(c0 + ax * 0.10, c0 + ax * 0.52, 0.025, seg=5, paint=PAINT_BLACK)
    b.cyl(c0 + ax * 0.52, c0 + ax * 0.60, 0.06, seg=8, paint=PAINT_METAL)
    # telescopic mast at the rear left with the log-periodic antenna: a boom along x, elements across it getting
    # shorter towards the front (the "fishbone" seen from above)
    b.group = G_LPDA
    mx, my = MAST
    b.cyl((mx, my, T_Z1 - 0.01), (mx, my, T_Z1 + 0.12), 0.13, seg=8, paint=PAINT_METAL)
    b.cyl((mx, my, T_Z1 + 0.12), (mx, my, 3.15), 0.07, seg=8, paint=PAINT_METAL)
    b.cyl((mx, my, 3.15), (mx, my, MAST_TOP), 0.045, seg=8, paint=PAINT_METAL)
    b.box((mx, my, MAST_TOP + 0.04), (1.30, 0.08, 0.08), PAINT_METAL)
    for k in range(7):
        ex = mx - 0.58 + k * 0.19
        ln = 1.50 - k * 0.15
        b.box((ex, my, MAST_TOP + 0.04), (0.035, ln, 0.035), PAINT_BLACK)
    # whip antennas at the turret's rear corners
    for s, g in ((1, G_ANT_L), (-1, G_ANT_R)):
        b.group = g
        ax_, ay_ = T_REAR + 0.20, s * 0.82
        b.cyl((ax_, ay_, T_Z1 - 0.01), (ax_, ay_, T_Z1 + 0.10), 0.05, seg=6, paint=PAINT_BLACK)
        b.cyl((ax_, ay_, T_Z1 + 0.10), (ax_ - 0.14, ay_, T_Z1 + 1.60), 0.016, 0.008, seg=4, paint=PAINT_BLACK)
    b.group = 0


def array():
    """The jammer array (on TURRET01): a 2.4 x 1.4 m panel tilted back 25 degrees, a raised frame round its face and
    28 radiating elements; its face centre is WEAPONA01."""
    b = Builder("ARRAY")
    ry = -TILT

    def at(v_off, y, n_off):
        p = WA + UP * v_off + NRM * n_off
        return (p.x, y, p.z)
    b.group = G_FACE
    b.box(at(0.0, 0.0, -ARR_T / 2), (ARR_T, ARR_W, ARR_H), rot_y=ry)
    b.group = 0
    for v in (ARR_H / 2 - 0.04, -(ARR_H / 2 - 0.04)):        # frame: top and bottom bars
        b.box(at(v, 0.0, 0.04), (0.08, ARR_W, 0.10), PAINT_METAL, rot_y=ry)
    for s in (1, -1):                                          # frame: side bars
        b.box(at(0.0, s * (ARR_W / 2 - 0.05), 0.04), (0.08, 0.10, ARR_H - 0.16), PAINT_METAL, rot_y=ry)
    for i in range(7):
        for j in range(4):
            y = -0.93 + i * 0.31
            v = -0.42 + j * 0.28
            b.group = G_ELEM_A if (i >= 5 and j >= 2) else G_FACE
            b.box(at(v, y, 0.025), (0.05, 0.22, 0.17), PAINT_METAL, rot_y=ry)
    b.group = 0
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour, big and solid: HOUSECOLOR06 (chassis; EA's blue skirt strips) = a stripe along the skirts the whole
    length of both sides and strips on the roof edges beside the turret; HOUSECOLOR07 (on TURRET01, turns with it) =
    bands along both turret sides and the whole back of the jammer array (a plate inside its rim)."""
    hc06 = Builder("HOUSECOLOR06")
    for k, (x0, x1) in enumerate(PANELS):
        style.hc_board(hc06, x0 + 0.05, x1 - 0.03, 0.62, 0.94, SKIRT_Y + 0.06, t=0.015,
                       group=lambda s, k=k: (G_SKIRT_L if s > 0 else G_SKIRT_R)[k])
    for s in (1, -1):
        hc06.box((-0.85, s * 1.32, ROOF + 0.008), (2.95, 0.30, 0.016), PAINT_TARP)
    hc07 = Builder("HOUSECOLOR07")
    style.hc_board(hc07, T_REAR + 0.72, T_FRONT - 0.30, T_Z0 + 0.06, T_Z0 + 0.30, T_HW0 - T_LEAN * 0.06, t=0.014,
                   lean=T_LEAN)
    p = WA - NRM * (ARR_T + 0.008)
    hc07.box((p.x, 0.0, p.z), (0.016, ARR_W - 0.20, ARR_H - 0.20), PAINT_TARP, rot_y=-TILT)
    return hc06, hc07


# ============================================================================================ export helpers
# the night headlight beams: the game's Lightbeam texture, additive and two-sided like EA's (as hmmwv.py / m997.py)
w3dwrite.KINDS.setdefault("beam", (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\xff\xff\xff\x00",
                                   b"\xff\xff\xff\x00", 0.0, "", bytes.fromhex("03000005020100020100000200000002")))


def beam(side):
    """Four planes through the lamp's axis, fanning from the lens to 7.4 m ahead (model space, game units)."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    lx, ly, lz = LAMP
    o = Vector((lx + 0.10, side * ly, lz)) * S
    for k in range(4):
        a = math.pi * k / 4
        e = Vector((0, math.cos(a), math.sin(a)))
        far = o + Vector((7.4 * S, side * 0.3 * S, -0.10 * S))
        pts = [o - e * 0.20 * S, far - e * 1.6 * S, far + e * 1.6 * S, o + e * 0.20 * S]
        n = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized()
        base = len(md["verts"])
        md["verts"] += [tuple(q) for q in pts]
        md["normals"] += [tuple(n)] * 4
        md["uvs"] += [(0.0, 0.004), (0.0, 0.996), (1.0, 0.996), (1.0, 0.004)]
        md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


def write_model(path, name, pivots, parts):
    """rmlib.export_w3d, plus ready-made mesh dicts (the beams) and per-mesh attributes."""
    meshes = []
    for p in parts:
        if "mesh" in p:
            md = dict(p["mesh"])
        else:
            md = rmlib.mesh_data(p["object"], p.get("transform"))
        md.update(name=p["name"], bone=p["bone"], kind=p["kind"], texture=p["texture"], local=p.get("local", False))
        if "attr" in p:
            md["attr"] = p["attr"]
        meshes.append(md)
    return w3dwrite.write(path, name, pivots, meshes)


def keep_groups(ob, groups):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    kill = [f for f in bm.faces if f[gl] not in groups]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-ecm")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    tu = Builder("TURRET")
    turret(tu)
    hc06, hc07 = housecolor_parts()
    # bake order = ecm_paint's OBJ_* ids
    builders = (ch, running_gear(1), running_gear(-1), beacons(), tu, array(), hc06, hc07)
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR02", -1).to_object(M)]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=18.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=ecm_paint.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X,
               idler=list(IDLER), sprocket=list(SPROCKET), turret=[TX, TY], wa=[WA.x, WA.y, WA.z], roof=ROOF,
               t_z0=T_Z0, t_z1=T_Z1, t_hw=[T_HW0, T_HW1], t_front=T_FRONT, t_rear=T_REAR, wheel_r=WHEEL_R,
               tilt=TILT, arr=[ARR_W, ARR_H, ARR_T], panels=PANELS, skirt_y=SKIRT_Y, hw=HW, x_glacis=X_GLACIS,
               x_nose=X_NOSE, x_rear=X_REAR, z_nose=Z_NOSE, slope=SLOPE, xo=XO, box_x=list(BOX_X),
               dish=list(DISH), mast=list(MAST))
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Ecm": ecm_paint.paint(maps, geo, "new")[0],
        "RM_Ecm_D": ecm_paint.paint(maps, geo, "damaged")[0],
        "RM_Ecm_D1": ecm_paint.paint(maps, geo, "hulk")[0],
        "RM_EcmHC": ecm_paint.paint(maps, geo, "hc")[0],
        "RM_EcmHC_D": ecm_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_EcmTrack": abrams_paint.track_texture(),
        "RM_EcmTrack_D": abrams_paint.track_texture(damaged=True),
    }
    import dds
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}

    def part(obj, name, bone, kind, tex_name, transform=None):
        d = dict(object=obj, name=name, bone=bone, kind=kind, texture=tex_name + ".tga")
        if transform is not None:
            d["transform"] = transform
        return d

    report = []

    def export(fname, model, plist):
        n = write_model(os.path.join(out_w3d, fname + ".w3d"), model, orig[model].pivots, plist)
        report.append((fname, n))

    def copy(name, newname, drop=None, keep=None, mat=None):
        c = rmlib.copy_object(by[name], newname)
        if drop:
            rmlib.drop_groups(c, drop)
        if keep:
            keep_groups(c, keep)
        if mat is not None:
            c.matrix_world = mat @ c.matrix_world
        return c

    beams = {1: beam(1), -1: beam(-1)}

    def parts(t, chassis, wheels_r, turret_o, array_o, hc06_o, tshift=None):
        body_t, hc_t, trk_t = t
        return [part(chassis, "CHASIS", "CHASIS", "body", body_t),
                part(by["WHEELSL"], "WHEELSL", "CHASIS", "body", body_t),
                part(wheels_r, "WHEELSR", "CHASIS", "body", body_t),
                part(by["BLINKINGLIGHTS"], "BLINKINGLIGHTS", "BLINKINGLIGHTS", "body", body_t),
                part(turret_o, "TURRET01", "TURRET01", "body", body_t, tshift),
                part(array_o, "ARRAY", "TURRET01", "body", body_t, tshift),
                part(hc06_o, "HOUSECOLOR06", "HOUSECOLOR06", "housecolor", hc_t),
                part(by["HOUSECOLOR07"], "HOUSECOLOR07", "TURRET01", "housecolor", hc_t, tshift),
                part(by["TREADSL01"], "TREADSL01", "TREADSL01", "tread", trk_t),
                part(by["TREADSR02"], "TREADSR02", "TREADSR02", "tread", trk_t),
                dict(mesh=beams[1], name="HEADLIGHT01", bone="HEADLIGHT01", kind="beam", texture="Lightbeam.tga",
                     attr=0x2000),
                dict(mesh=beams[-1], name="HEADLIGHT02", bone="HEADLIGHT02", kind="beam", texture="Lightbeam.tga",
                     attr=0x2000)]

    # intact (the turret well is under the turret: dropped)
    ch_n = copy("CHASSIS", "CHASSIS_N", drop={G_HOLE})
    export("nvbanshee", "NVBANSHEE",
           parts(("RM_Ecm", "RM_EcmHC", "RM_EcmTrack"), ch_n, by["WHEELSR"], by["TURRET"], by["ARRAY"],
                 by["HOUSECOLOR06"]))

    # damaged (REALLYDAMAGED): scorched, the rear left and front right armour panels, the left stowage box with its
    # whip, the right bicone, the trim vane, the small dish, the right turret whip and a corner of the array's
    # elements gone. EA's _D turret bone is 0.41 units further forward: the turret parts move with it, so they still
    # turn about their own axis.
    dt = Vector(piv_d["TURRET01"]["wt"]) - Vector(piv["TURRET01"]["wt"])
    tshift = Matrix.Translation(Vector((dt.x, dt.y, 0.0)))
    ch_d = copy("CHASSIS", "CHASSIS_D", drop={G_HOLE, G_SKIRT_L[2], G_SKIRT_R[0], G_BOX_L, G_WHIP_L, G_VANE,
                                              G_BICONE_R})
    hc06_d = copy("HOUSECOLOR06", "HC06_D", drop={G_SKIRT_L[2], G_SKIRT_R[0]})
    tu_d = copy("TURRET", "TURRET_D", drop={G_ANT_R, G_DISH})
    ar_d = copy("ARRAY", "ARRAY_D", drop={G_ELEM_A})
    export("nvbanshee_d", "NVBANSHEE_D",
           parts(("RM_Ecm_D", "RM_EcmHC_D", "RM_EcmTrack_D"), ch_d, by["WHEELSR"], tu_d, ar_d, hc06_d, tshift))

    # hulk (RUBBLE and DeadChinaECMTankHulk; no turret bones: the turret is the _D2 debris): burnt out, the dark
    # turret well open, the right skirts and two right road wheels gone, the trim vane, the stowage boxes, the
    # antennas and the beacons gone, the tracks static
    tex_h = {"body": "RM_Ecm_D1", "track": "RM_EcmTrack_D", "housecolor": "RM_EcmHC_D"}
    hulk = [
        (copy("CHASSIS", "CHASSIS_H", drop=set(G_SKIRT_R) | {G_VANE, G_BOX_L, G_BOX_R, G_WHIP_L, G_WHIP_R,
                                                            G_BICONE_L, G_BICONE_R}), "CHASSIS", "CHASSIS", "body"),
        (by["WHEELSL"], "WHEELSL", "CHASSIS", "body"),
        (copy("WHEELSR", "WHEELSR_H", drop={G_WHEEL[2], G_WHEEL[3]}), "WHEELSR", "CHASSIS", "body"),
        (copy("TREADSL01", "TRACKL_H"), "TRACKL", "CHASSIS", "track"),
        (copy("TREADSR02", "TRACKR_H"), "TRACKR", "CHASSIS", "track"),
        (copy("HOUSECOLOR06", "HC06_H", drop=set(G_SKIRT_R)), "HOUSECOLOR06", "CHASSIS", "housecolor"),
    ]
    export("nvbanshee_d1", "NVBANSHEE_D1",
           [part(o, n, bone, "housecolor" if k == "housecolor" else "body", tex_h[k]) for o, n, bone, k in hulk])

    # debris _D2 (OCL_ChinaTankECMDebris): the turret with the array on EA's TURRET05 bone; its model origin is the
    # OCL's offset (2.506, 0, 7.044), so it starts where the turret was
    sh = Matrix.Translation(-Vector((2.506, 0.0, 7.044)))
    export("nvbanshee_d2", "NVBANSHEE_D2",
           [part(copy("TURRET", "TURRET_DEB", drop={G_ANT_L, G_ANT_R, G_LPDA, G_DISH}), "TURRET05", "TURRET05", "body",
                 "RM_Ecm_D1", sh),
            part(copy("ARRAY", "ARRAY_DEB", drop={G_ELEM_A}), "ARRAY", "TURRET05", "body", "RM_Ecm_D1", sh),
            part(by["HOUSECOLOR07"], "HC07", "TURRET05", "body", "RM_Ecm_D1", sh)])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-ecm.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "ecm.blend"))


main()
