"""PLZ-05 155 mm self-propelled howitzer for the realism mod: replaces the look of the China Inferno cannon (model
NVInferno in Zero Hour).

    blender -b --factory-startup --python inferno.py -- --orig <dir with nvinferno*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvinferno.w3d, nvinferno_d.w3d (REALLYDAMAGED and RUBBLE), nvinferno_d1.w3d (the hulk
InfernoCannonHulk), nvinferno_d2.w3d (the gun: a plain mesh without bones, as EA's) and nvinferno_d3.w3d (a turret
stowage bin on EA's OBJECT01 bone; both thrown by OCL_InfernoCannonDeathEffect), textures
<out>/Art/Textures/RM_Plz05*.dds, <out>/build-report-inferno.txt and previews (texture PNGs, bake.npz, inferno.blend)
in <out>/preview-inferno. The W3D files keep the original names and bones (read from --orig at build time and written
back unchanged). Visual only: no INI changes.

What the INI does with the model (ChinaVehicleInfernoCannon and the Infa_, Nuke_ and CINE_ copies, all the same):
W3DTankDraw, Turret = TURRET (yaw), TurretPitch = TURRETEL (the gun goes up to FirePitch 45 when it fires), recoil
bone BARREL01 (child of TURRETEL), fire FX / launch at MUZZLE01, muzzle flash sub-object MUZZLEFX01; TREADSL01 /
TREADSR01 scroll. No sub-object is shown or hidden and EA's files carry no animation. Team colour: HOUSECOLOR01 (on
the barrel, recoils with it: EA's barrel bands) and HOUSECOLOR02 (on the turret: EA's turret rear box). Other bones:
HEADLIGHT01/02, SMOKE01-05, TREADFX01/02, FLAG. The hulk (_D1) has CHASSIS and TURRET slumped and tilted and the tread
bones renamed DESTROYED01/02; our hulk parts keep that slump (each part is moved with its bone's change).

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
PLZ-05: hull 7.3 m long, 3.4 m over the skirts, deck 1.90 m, turret roof 3.15 m (real about 3.1 m), seven road wheels
a side, front drive sprocket (the engine is in the front right, the driver front left), the big boxy turret at the
rear with its rear face flush with the hull rear, a 155 mm L/52 gun with a fume extractor and a multi-baffle muzzle
brake, the muzzle velocity radar on the cradle, the travel lock folded on the glacis.

S = 4.5 game units per metre: the scale rule S = 4.57 * (D / 7) ^ -0.3 with D = 7.3 m gives 4.51. The bones fit
the real layout well: TURRET (2.29 m up, 1.08 m behind the hull's middle) is the turret ring of a rear turret; the
trunnions on TURRETEL are 1.26 m ahead of the ring and 2.84 m up (real gun axis is a little lower: our turret is a bit
taller, 3.15 m, so the gun sits in the upper part of the turret front); the muzzle bone is 7.21 m ahead of the
trunnions, which is just the L/52 tube's real reach, so the gun is real length (3.7 m overhang over the nose). The
hull is 32.9 units long (EA's chassis 32.3) and 15.3 wide over the skirts (EA's 18.3 over its wide tracks): the tread
meshes hang on EA's TREADSL01 / TREADSR01 bones (y +-7.4) but are drawn at the PLZ-05's track centres (y +-6.3). The
headlight bones (x 14.6, 4.8 up) are on the nose, where the light boxes sit on the fenders.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector, Quaternion  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import abrams_paint  # noqa: E402
import inferno_paint as ip  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import style  # noqa: E402
import w3d  # noqa: E402
import w3dwrite  # noqa: E402
import dds  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.5                     # game units per metre (see the docstring)
TREAD_U_PER_UNIT = 0.262    # tread texture repeats per game unit (EA's / the Abrams' ratio)

NAMES = ("NVINFERNO", "NVINFERNO_D", "NVINFERNO_D1", "NVINFERNO_D2", "NVINFERNO_D3")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in w3dwrite.world_pivots([dict(p) for p in orig["NVINFERNO"].pivots])}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


TP = bone_m("TURRET")
TX = TP.x                      # turret ring centre (m)
EL = bone_m("TURRETEL")        # trunnions (m)
GZ = EL.z                      # gun axis height (m)
MZ = bone_m("MUZZLE01")
MUZZLE_X = MZ.x
M = Matrix.Scale(S, 4)

# face groups (variants drop some)
G_SKIRT_L = (10, 11, 12, 13)
G_SKIRT_R = (20, 21, 22, 23)
G_BOX_L, G_BOX_R = 30, 31
G_HMG, G_ANT, G_SMOKE_L, G_SMOKE_R, G_HOLE, G_LOCK, G_SPARE, G_ACU, G_LIGHTS = 40, 41, 42, 43, 44, 45, 46, 47, 48
G_RADAR, G_CUPOLA = 50, 51
G_WHEEL = 60                   # + index (0..6 left, 10..16 right)

# ============================================================================================ hull
BELLY = 0.42
DECK = 1.90
UB = 1.12                      # upper hull bottom (over the tracks)
HW = 1.62                      # upper hull half width
LW = 1.10                      # lower hull half width
X_REAR, X_NOSE = -3.62, 3.68
Z_NOSE = 1.18
X_GLACIS = 2.20                # upper glacis top edge
SLOPE = math.atan2(DECK - Z_NOSE, X_NOSE - X_GLACIS)
SK_Y0, SK_Y1 = 1.64, 1.71      # skirts
SKIRT_X = [3.05, 1.55, 0.05, -1.45, -3.05]   # skirt panel ends, front to rear (4 panels)

ROAD_X = [2.55, 1.70, 0.85, 0.0, -0.85, -1.70, -2.55]
WHEEL_R = 0.34
TRACK_T = 0.08
WHEEL_Z = TRACK_T + WHEEL_R
SPROCKET = (3.22, 0.74, 0.30)  # front drive sprocket (x, z, r)
IDLER = (-3.24, 0.66, 0.30)    # rear idler
TRK_Y0, TRK_Y1 = 1.14, 1.64


def glacis_z(x):
    return DECK - (x - X_GLACIS) * math.tan(SLOPE)


def hull(b):
    # lower hull between the tracks: belly, lower glacis, rear plate
    b.prism_y([(X_REAR + 0.10, BELLY + 0.10), (X_REAR + 0.30, BELLY), (3.00, BELLY), (X_NOSE, Z_NOSE - 0.10),
               (X_NOSE, UB + 0.02), (X_REAR + 0.02, UB + 0.02)], -LW, LW)

    # upper hull over the tracks: chamfered roof edges, the long upper glacis
    def ring(x, zb, zt, w=HW, c=0.12):
        c = min(c, zt - zb - 0.02)
        return [(x, w, zb), (x, w, zt - c), (x, w - c, zt), (x, -(w - c), zt), (x, -w, zt - c), (x, -w, zb)]
    b.loft([ring(X_REAR, UB, DECK - 0.06), ring(X_REAR + 0.08, UB, DECK), ring(X_GLACIS, UB, DECK),
            ring(X_NOSE, UB, Z_NOSE)])
    # turret ring collar, the dark well (only the hulk shows it)
    b.cyl((TX, 0, DECK - 0.01), (TX, 0, DECK + 0.05), 1.15, seg=18, paint=PAINT_METAL)
    b.group = G_HOLE
    b.cyl((TX, 0, DECK + 0.05), (TX, 0, DECK + 0.065), 1.02, seg=18, paint=PAINT_BLACK)
    b.group = 0
    a = SLOPE
    gz = glacis_z
    # driver's hatch and periscopes (front left)
    b.cyl((1.95, 0.78, DECK - 0.01), (1.95, 0.78, DECK + 0.07), 0.32, seg=12)
    b.box((1.95, 0.78, DECK + 0.085), (0.10, 0.44, 0.03), PAINT_METAL)
    for dy in (-0.20, 0.0, 0.20):
        b.box((2.32, 0.78 + dy, gz(2.32) + 0.05), (0.08, 0.14, 0.08), PAINT_GLASS, rot_y=a)
    # engine deck (front right): two grilles, the exhaust louvre on the right side
    b.box((1.25, -0.80, DECK + 0.02), (1.10, 0.95, 0.04), PAINT_GRILLE)
    b.box((2.65, -0.80, gz(2.65) + 0.02), (0.60, 0.95, 0.04), PAINT_GRILLE, rot_y=a)
    b.box((1.70, -(HW + 0.03), 1.55), (0.80, 0.06, 0.32))
    b.box((1.70, -(HW + 0.065), 1.55), (0.68, 0.012, 0.24), PAINT_GRILLE)
    # travel lock, folded back onto the upper glacis (an A-frame and its clamp)
    b.group = G_LOCK
    for s in (1, -1):
        p0 = (3.40, s * 0.45, gz(3.40) + 0.06)
        p1 = (2.45, s * 0.12, gz(2.45) + 0.10)
        b.tube([p0, p1], 0.06, seg=6, paint=PAINT_BODY)
        b.box((3.42, s * 0.45, gz(3.42) + 0.05), (0.16, 0.16, 0.12), PAINT_METAL, rot_y=a)
    b.box((2.40, 0.0, gz(2.40) + 0.12), (0.22, 0.44, 0.16), rot_y=a)
    b.cyl((2.40, -0.22, gz(2.40) + 0.20), (2.40, 0.22, gz(2.40) + 0.20), 0.10, seg=10, paint=PAINT_METAL)
    b.group = 0
    # nose: tow hooks, splash board; front fenders with the headlight boxes (HEADLIGHT01/02 bones)
    for s in (1, -1):
        b.box((X_NOSE + 0.04, s * 0.72, 0.92), (0.18, 0.16, 0.16), PAINT_METAL)
        b.box((X_REAR - 0.06, s * 0.80, 0.80), (0.16, 0.16, 0.16), PAINT_METAL)
        b.box((3.42, s * 1.42, 1.06), (0.60, 0.56, 0.05))                  # front mud guard
        b.group = G_LIGHTS
        b.box((3.28, s * 1.35, 1.18), (0.20, 0.26, 0.18))
        b.box((3.385, s * 1.35, 1.18), (0.012, 0.18, 0.12), PAINT_LIGHT)
        b.box((3.34, s * 1.35, 1.29), (0.30, 0.30, 0.03), PAINT_METAL)     # guard
        b.group = 0
        # rear: mud guards, tail lights
        b.box((X_REAR - 0.10, s * 1.42, 1.10), (0.24, 0.56, 0.05))
        b.box((X_REAR - 0.02, s * 1.42, 1.62), (0.05, 0.16, 0.10), PAINT_LIGHT)
        # lifting eyes on the deck edges
        b.box((2.00, s * 1.48, DECK + 0.03), (0.10, 0.04, 0.07), PAINT_METAL)
    # rear plate: the crew / ammunition door with its vision block and hinges, spare track links
    b.box((X_REAR - 0.03, 0.0, 1.30), (0.06, 1.00, 0.86))
    b.box((X_REAR - 0.065, 0.0, 1.52), (0.015, 0.20, 0.10), PAINT_GLASS)
    for z in (1.02, 1.58):
        b.box((X_REAR - 0.06, -0.52, z), (0.06, 0.06, 0.14), PAINT_METAL)
    b.group = G_SPARE
    for k in range(4):
        b.box((X_REAR - 0.05, 1.05, 1.62 - 0.17 * k), (0.06, 0.42, 0.14), PAINT_METAL)
    b.group = 0
    # towing cables along the deck edges
    for s in (1, -1):
        b.tube([(0.30, s * 1.52, DECK + 0.03), (1.80, s * 1.52, DECK + 0.03)], 0.035)


def skirts(b):
    """Side skirts in four panels a side (face groups G_SKIRT_*), a bolt strip at the bottom."""
    for s in (1, -1):
        ya, yb = sorted((s * SK_Y0, s * SK_Y1))
        grp = G_SKIRT_L if s > 0 else G_SKIRT_R
        for k in range(4):
            b.group = grp[k]
            xa, xb = SKIRT_X[k + 1] + 0.015, SKIRT_X[k] - 0.015
            if k == 0:
                b.prism_y([(xa, 0.76), (xb - 0.25, 0.76), (xb, 0.98), (xb, 1.30), (xa, 1.30)], ya, yb)
            elif k == 3:
                b.prism_y([(xa, 0.94), (xa + 0.20, 0.76), (xb, 0.76), (xb, 1.30), (xa, 1.30)], ya, yb)
            else:
                b.prism_y([(xa, 0.76), (xb, 0.76), (xb, 1.30), (xa, 1.30)], ya, yb)
            yo = s * (SK_Y1 + 0.008)
            y0, y1 = sorted((s * SK_Y1, yo))
            b.box(((xa + xb) / 2, (y0 + y1) / 2, 0.82), (xb - xa - 0.10, abs(y1 - y0) + 0.004, 0.05), PAINT_METAL)
        b.group = 0


def running_gear():
    b = Builder("WHEELS")
    for s in (1, -1):
        yo, yi = s * 1.60, s * 1.18
        ya, yb = sorted((yi, yo))
        for k, x in enumerate(ROAD_X):
            b.group = G_WHEEL + k + (0 if s > 0 else 10)
            b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.07, WHEEL_R, ya, yb, seg=10, paint=PAINT_RUBBER)
            b.cyl((x, yo - s * 0.03, WHEEL_Z), (x, yo + s * 0.005, WHEEL_Z), WHEEL_R - 0.07, seg=10)
            b.cyl((x, yo, WHEEL_Z), (x, yo + s * 0.06, WHEEL_Z), 0.11, seg=8, paint=PAINT_METAL)
            b.box((x - 0.20, s * 1.08, WHEEL_Z + 0.12), (0.44, 0.10, 0.12), PAINT_METAL)
        b.group = 0
        ix, iz, ir = IDLER
        b.ring_tube((ix, iz), ir - 0.07, ir, ya, yb, seg=12, paint=PAINT_RUBBER)
        b.cyl((ix, yo - s * 0.03, iz), (ix, yo + s * 0.005, iz), ir - 0.07, seg=12)
        b.cyl((ix, yo, iz), (ix, yo + s * 0.05, iz), 0.10, seg=6, paint=PAINT_METAL)
        sx, sz, sr = SPROCKET
        for y0, y1 in ((s * 1.52, s * 1.61), (s * 1.17, s * 1.26)):
            a, c = sorted((y0, y1))
            b.star_y((sx, sz), sr + 0.04, sr - 0.04, 11, a, c, PAINT_METAL)
        a, c = sorted((s * 1.10, s * 1.56))
        b.cyl((sx, a, sz), (sx, c, sz), 0.19, seg=10, paint=PAINT_METAL)
        b.cyl((sx, yo, sz), (sx, yo + s * 0.08, sz), 0.13, seg=8, paint=PAINT_METAL)
    return b


def track_path():
    """Outer surface of the track loop (x, z), starting under the front road wheel."""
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
T_Z0, T_Z1 = DECK + 0.02, 3.15
T_FRONT = 0.72                 # turret front face (bottom) x
T_REAR = X_REAR + 0.02
# plan outlines (absolute x, y >= 0), front centre -> left -> rear centre: a big box with chamfered front corners
_LOW = [(T_FRONT, 0.0), (T_FRONT, 0.60), (0.20, 1.62), (T_REAR + 0.12, 1.62), (T_REAR, 1.48), (T_REAR, 0.0)]
_TOP = [(T_FRONT - 0.14, 0.0), (T_FRONT - 0.14, 0.56), (0.08, 1.50), (T_REAR + 0.20, 1.50), (T_REAR + 0.10, 1.38),
        (T_REAR + 0.10, 0.0)]
T_LOW = outline(_LOW)
T_TOP = outline(_TOP)
LEAN = (1.62 - 1.50) / (T_Z1 - T_Z0)
BOX_X = (T_REAR + 0.20, -1.70)          # turret side stowage bins (x0, x1)
BOX_Z = (2.12, 2.72)


def turret(b):
    b.plan_z(T_LOW, T_Z0, T_TOP, T_Z1)
    # the dark gun port in the turret front (behind the mantlet; shows when the gun is up and on the hulk)
    b.box((T_FRONT - 0.08, 0.0, GZ - 0.02), (0.20, 0.80, 0.56), PAINT_BLACK)
    # commander's cupola (right rear) with periscopes and the 12.7 mm machine gun on a ring
    cx, cy = -1.55, -0.78
    b.group = G_CUPOLA
    b.cyl((cx, cy, T_Z1 - 0.01), (cx, cy, T_Z1 + 0.16), 0.42, seg=16)
    b.cyl((cx, cy, T_Z1 + 0.16), (cx, cy, T_Z1 + 0.21), 0.33, seg=14, paint=PAINT_METAL)
    for k in range(5):
        ang = math.radians(-30 + 50 * k)
        b.box((cx + 0.40 * math.cos(ang), cy + 0.40 * math.sin(ang), T_Z1 + 0.12), (0.08, 0.14, 0.08), PAINT_GLASS,
              rot_z=ang)
    b.group = G_HMG
    b.cyl((cx + 0.10, cy, T_Z1 + 0.21), (cx + 0.10, cy, T_Z1 + 0.46), 0.04, seg=6, paint=PAINT_METAL)
    b.box((cx + 0.20, cy, T_Z1 + 0.52), (0.60, 0.15, 0.16), PAINT_METAL)
    b.cyl((cx + 0.48, cy, T_Z1 + 0.53), (cx + 1.55, cy, T_Z1 + 0.53), 0.034, seg=6, paint=PAINT_METAL)
    b.cyl((cx + 1.45, cy, T_Z1 + 0.53), (cx + 1.58, cy, T_Z1 + 0.53), 0.05, seg=6, paint=PAINT_METAL)
    b.box((cx + 0.14, cy + 0.18, T_Z1 + 0.48), (0.30, 0.16, 0.20))            # ammo box
    b.box((cx + 0.34, cy, T_Z1 + 0.66), (0.08, 0.34, 0.20))                    # shield
    b.group = 0
    # gunner's sight (left front) with its window, loader's hatch (left rear)
    b.box((-0.05, 0.80, T_Z1 + 0.15), (0.56, 0.42, 0.30))
    b.box((0.235, 0.80, T_Z1 + 0.18), (0.012, 0.30, 0.15), PAINT_GLASS)
    b.cyl((-1.55, 0.70, T_Z1 - 0.01), (-1.55, 0.70, T_Z1 + 0.08), 0.34, seg=12)
    b.box((-1.55, 0.70, T_Z1 + 0.10), (0.10, 0.50, 0.04), PAINT_METAL)
    # roof: ventilator domes, a meteorological sensor mast on the rear
    for x in (-0.70, -2.50):
        b.cyl((x, 0.0, T_Z1 - 0.01), (x, 0.0, T_Z1 + 0.10), 0.20, 0.16, seg=10, paint=PAINT_METAL)
    # smoke grenade launchers on the front corners: four tubes a side, pointing forward and out
    for s in (1, -1):
        b.group = G_SMOKE_L if s > 0 else G_SMOKE_R
        b.box((0.10, s * 1.36, T_Z1 + 0.05), (0.42, 0.34, 0.10), PAINT_METAL, rot_z=s * 0.45)
        for k in range(4):
            x0, y0 = 0.00 + 0.08 * k, s * (1.50 - 0.10 * k)
            b.cyl((x0, y0, T_Z1 + 0.07), (x0 + 0.17, y0 + s * 0.08, T_Z1 + 0.22), 0.06, seg=6, paint=PAINT_METAL)
    b.group = 0
    # big stowage bins along the rear half of the turret sides (the unit number goes on them)
    for s in (1, -1):
        b.group = G_BOX_L if s > 0 else G_BOX_R
        x0, x1 = BOX_X
        z0, z1 = BOX_Z
        ya, yb = sorted((s * (1.62 - LEAN * (z0 - T_Z0) - 0.02), s * 1.96))
        b.box(((x0 + x1) / 2, (ya + yb) / 2, (z0 + z1) / 2), (x1 - x0, yb - ya, z1 - z0))
        b.box(((x0 + x1) / 2, s * 1.80, z1 + 0.006), (x1 - x0 - 0.10, 0.28, 0.012), PAINT_METAL)
        for xx in (x0 + 0.30, x1 - 0.30):
            b.box((xx, s * 1.965, (z0 + z1) / 2), (0.07, 0.012, z1 - z0 - 0.12), PAINT_METAL)
    b.group = 0
    # rear: the ammunition loading door (left of centre), the air conditioner box (right)
    b.box((T_REAR - 0.03, 0.42, 2.45), (0.06, 0.80, 0.70))
    for z in (2.20, 2.70):
        b.box((T_REAR - 0.07, 0.86, z), (0.05, 0.06, 0.14), PAINT_METAL)
    b.group = G_ACU
    b.box((T_REAR - 0.22, -0.78, 2.58), (0.40, 0.60, 0.50))
    b.box((T_REAR - 0.425, -0.78, 2.58), (0.012, 0.46, 0.36), PAINT_GRILLE)
    b.group = 0
    # whip antennas at the rear corners of the roof
    b.group = G_ANT
    for s in (1, -1):
        ax, ay = T_REAR + 0.40, s * 1.20
        b.cyl((ax, ay, T_Z1 - 0.01), (ax, ay, T_Z1 + 0.14), 0.06, seg=6, paint=PAINT_METAL)
        b.cyl((ax, ay, T_Z1 + 0.14), (ax - 0.12, ay, T_Z1 + 1.60), 0.014, seg=4, paint=PAINT_BLACK)
    b.cyl((-3.00, 0.0, T_Z1), (-3.00, 0.0, T_Z1 + 0.45), 0.025, seg=6, paint=PAINT_METAL)
    b.box((-3.00, 0.0, T_Z1 + 0.47), (0.12, 0.12, 0.05), PAINT_METAL)
    b.group = 0


def cradle():
    """TURRETEL: the gun mantlet (pitches about the trunnions, does not recoil) and the muzzle velocity radar on top
    of the cradle, as the PLZ-05's."""
    b = Builder("TURRETEL")
    px, pz = EL.x, GZ
    b.box((px + 0.55, 0.0, pz - 0.02), (0.56, 1.00, 0.66))                 # mantlet
    b.box((px + 0.87, 0.0, pz - 0.02), (0.10, 0.66, 0.50), PAINT_METAL)    # front plate
    b.cyl((px + 0.92, 0.0, pz), (px + 1.02, 0.0, pz), 0.24, seg=14)         # gun collar
    for s in (1, -1):
        b.cyl((px + 0.55, s * 0.50, pz), (px + 0.55, s * 0.56, pz), 0.14, seg=10, paint=PAINT_METAL)
    b.group = G_RADAR
    b.box((px + 1.00, 0.0, pz + 0.38), (0.12, 0.10, 0.20), PAINT_METAL)    # bracket
    b.box((px + 1.10, 0.0, pz + 0.56), (0.40, 0.40, 0.24))                 # radar head
    b.box((px + 1.305, 0.0, pz + 0.56), (0.012, 0.32, 0.18), PAINT_BLACK)  # its face
    b.group = 0
    return b


FE = (2.50, 3.30)              # fume extractor (x0, x1)
BRAKE = (MUZZLE_X - 0.78, MUZZLE_X)
SLEEVE = (BRAKE[0] - 0.92, BRAKE[0] - 0.04)    # HOUSECOLOR01: the team-coloured sleeve behind the brake


def gun():
    """BARREL01 (recoils): the 155 mm L/52 tube from the mantlet collar to the muzzle bone: a heavy root sleeve, the
    oversized fume extractor, the tapering tube, a multi-baffle muzzle brake."""
    b = Builder("BARREL01")
    z = GZ
    x0 = EL.x + 1.00
    segs = [(x0, 2.05, 0.175, 0.170), (2.05, 2.12, 0.19, 0.19), (2.12, FE[0], 0.150, 0.150),
            (FE[0], FE[0] + 0.10, 0.150, 0.225), (FE[0] + 0.10, FE[1] - 0.10, 0.225, 0.225),
            (FE[1] - 0.10, FE[1], 0.225, 0.145), (FE[1], SLEEVE[0], 0.140, 0.122), (SLEEVE[0], BRAKE[0], 0.122, 0.12)]
    for a, c, r0, r1 in segs:
        b.cyl((a, 0, z), (c, 0, z), r0, r1, seg=12)
    # muzzle brake: five baffles between ported walls
    m0, m1 = BRAKE
    b.cyl((m0, 0, z), (m0 + 0.06, 0, z), 0.15, 0.20, seg=14, paint=PAINT_METAL)
    n = 5
    for k in range(n):
        xa = m0 + 0.06 + k * (m1 - m0 - 0.06) / n
        xb = xa + (m1 - m0 - 0.06) / n
        b.cyl((xa, 0, z), (xb - 0.04, 0, z), 0.19, seg=14)
        b.cyl((xb - 0.04, 0, z), (xb, 0, z), 0.205, seg=14, paint=PAINT_METAL)
        for s in (1, -1):
            b.box(((xa + xb - 0.04) / 2, s * 0.18, z), (0.07, 0.04, 0.16), PAINT_BLACK)
    b.cyl((m1 - 0.002, 0, z), (m1 + 0.002, 0, z), 0.09, seg=10, paint=PAINT_BLACK)
    return b


def gun_hc():
    b = Builder("HOUSECOLOR01")
    style.hc_band(b, SLEEVE[0], SLEEVE[1], 0.142, GZ, seg=14)
    style.hc_band(b, 1.25, 1.85, 0.192, GZ, seg=14)          # a second band on the root sleeve
    return b


def turret_hc():
    """HOUSECOLOR02 (turret): bands along both turret sides in front of the bins, a big board on the turret rear (EA's
    rear box), an air identification panel on the roof."""
    b = Builder("HOUSECOLOR02")
    z0, z1 = 2.16, 2.50
    style.hc_board(b, BOX_X[1] + 0.06, 0.02, z0, z1, 1.62 - LEAN * (z0 - T_Z0), t=0.015, lean=LEAN)
    # rear board: around the door, right of the air conditioner box left free
    xr = T_REAR - 0.005
    b.loft([[(xr, -0.48, 2.85), (xr, 1.30, 2.85), (xr, 1.30, 3.05), (xr, -0.48, 3.05)],
            [(xr - 0.016, -0.48, 2.85), (xr - 0.016, 1.30, 2.85), (xr - 0.016, 1.30, 3.05), (xr - 0.016, -0.48, 3.05)]])
    b.box((-2.35, 0.20, T_Z1 + 0.008), (0.80, 1.40, 0.016), PAINT_TARP)
    return b


def muzzle_flash():
    """MUZZLEFX01: crossed quads in the bone's own space (EA's flash texture by name, EXTnkMzl01; not shipped)."""
    b = Builder("MUZZLEFX01")
    x0 = (MUZZLE_X * S) - piv["MUZZLEFX01"]["wt"][0]
    x1 = x0 + 12.0
    w = 3.4
    quads = [[(x0, -w, 0), (x1, -w, 0), (x1, w, 0), (x0, w, 0)], [(x0, 0, -w), (x1, 0, -w), (x1, 0, w), (x0, 0, w)]]
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for q in quads:
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ main
def keep_groups(ob, groups):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[gl] not in groups], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def pivot_matrix(p):
    x, y, z, w = p["wq"]
    return Matrix.Translation(Vector(p["wt"])) @ Quaternion((w, x, y, z)).to_matrix().to_4x4()


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-inferno")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    skirts(ch)
    tu = Builder("TURRET")
    turret(tu)
    # bake order = inferno_paint's OBJ_* ids
    builders = (ch, running_gear(), tu, cradle(), gun(), gun_hc(), turret_hc())
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR01", -1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=ip.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X, idler=list(IDLER),
               wheel_r=WHEEL_R, tx=TX, deck=DECK, t_z0=T_Z0, t_z1=T_Z1, gz=GZ, el_x=EL.x, muzzle_x=MUZZLE_X,
               nose=X_NOSE, rear=X_REAR, z_nose=Z_NOSE, x_glacis=X_GLACIS, slope=SLOPE, hw=HW, sk_y=SK_Y1,
               skirt_x=SKIRT_X, t_front=T_FRONT, t_rear=T_REAR, box_x=list(BOX_X), box_z=list(BOX_Z), fe=list(FE),
               brake=list(BRAKE), sleeve=list(SLEEVE), lean=LEAN)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Plz05": ip.paint(maps, geo, "new")[0],
        "RM_Plz05_D": ip.paint(maps, geo, "damaged")[0],
        "RM_Plz05_D1": ip.paint(maps, geo, "hulk")[0],
        "RM_Plz05HC": ip.paint(maps, geo, "hc")[0],
        "RM_Plz05HC_D": ip.paint(maps, geo, "hc_damaged")[0],
        "RM_Plz05Track": abrams_paint.track_texture(),
        "RM_Plz05Track_D": abrams_paint.track_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}

    def variant(src, name, drop=None):
        c = rmlib.copy_object(by[src], name)
        if drop:
            rmlib.drop_groups(c, drop)
        return c

    def parts(texture, hc_texture, track, chassis, turret_ob, cradle_ob, hc02_ob):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body"),
             dict(object=by["WHEELS"], name="WHEELS", bone="CHASSIS", kind="body"),
             dict(object=by["TREADSL01"], name="TREADSL01", bone="TREADSL01", kind="tread"),
             dict(object=by["TREADSR01"], name="TREADSR01", bone="TREADSR01", kind="tread"),
             dict(object=turret_ob, name="TURRET", bone="TURRET", kind="body"),
             dict(object=cradle_ob, name="TURRETEL", bone="TURRETEL", kind="body"),
             dict(object=by["BARREL01"], name="BARREL01", bone="BARREL01", kind="body"),
             dict(object=by["HOUSECOLOR01"], name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor"),
             dict(object=hc02_ob, name="HOUSECOLOR02", bone="HOUSECOLOR02", kind="housecolor"),
             dict(object=flash, name="MUZZLEFX01", bone="MUZZLEFX01", kind="fx", local=True)]
        for q in p:
            q["texture"] = {"body": texture, "housecolor": hc_texture, "tread": track, "fx": "EXTnkMzl01"}[q["kind"]] \
                + ".tga"
        return p

    report = []

    def export(fname, plist, pivots=None):
        pv = orig[fname.upper()].pivots if pivots is None else pivots
        n = rmlib.export_w3d(os.path.join(out_w3d, fname + ".w3d"), fname.upper(), pv, plist)
        report.append((fname, n))

    ch_n = variant("CHASSIS", "CHASSIS_N", {G_HOLE})
    export("nvinferno", parts("RM_Plz05", "RM_Plz05HC", "RM_Plz05Track", ch_n, by["TURRET"], by["TURRETEL"],
                              by["HOUSECOLOR02"]))
    # damaged (REALLYDAMAGED and RUBBLE): scorched; a left and a right skirt panel, the travel lock, the spare links,
    # the left bin, the machine gun, the right smoke launchers, the antennas and the radar head gone
    drop_ch = {G_HOLE, G_SKIRT_L[2], G_SKIRT_R[0], G_LOCK, G_SPARE}
    ch_d = variant("CHASSIS", "CHASSIS_D", drop_ch)
    tu_d = variant("TURRET", "TURRET_D", {G_BOX_L, G_HMG, G_SMOKE_R, G_ANT})
    el_d = variant("TURRETEL", "TURRETEL_D", {G_RADAR})
    export("nvinferno_d", parts("RM_Plz05_D", "RM_Plz05HC_D", "RM_Plz05Track_D", ch_d, tu_d, el_d,
                                by["HOUSECOLOR02"]))

    # hulk (InfernoCannonHulk): burnt; the gun with its mantlet is the _D2 debris and a bin the _D3, so the turret
    # without them (an open gun port, as EA's); more skirt panels, the lights, two right road wheels gone. Every part moves with its bone's
    # change from the intact model (EA's hulk slumps and tilts CHASSIS and TURRET), the tracks on DESTROYED01/02.
    p1 = {p["name"]: p for p in w3dwrite.world_pivots([dict(p) for p in orig["NVINFERNO_D1"].pivots])}

    def moved(bone_new, bone_old):
        return pivot_matrix(p1[bone_new]) @ pivot_matrix(piv[bone_old]).inverted()

    tex_h = "RM_Plz05_D1.tga"
    mc, mt = moved("CHASSIS", "CHASSIS"), moved("TURRET", "TURRET")
    ch_h = variant("CHASSIS", "CHASSIS_H", {G_SKIRT_L[1], G_SKIRT_L[2], G_SKIRT_R[0], G_SKIRT_R[3], G_LOCK, G_SPARE,
                                            G_LIGHTS})
    wh_h = variant("WHEELS", "WHEELS_H", {G_WHEEL + 12, G_WHEEL + 13})
    tu_h = variant("TURRET", "TURRET_H", {G_BOX_R, G_HMG, G_ANT, G_SMOKE_L})
    export("nvinferno_d1", [
        dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture=tex_h, transform=mc),
        dict(object=wh_h, name="WHEELS", bone="CHASSIS", kind="body", texture=tex_h, transform=mc),
        dict(object=by["TREADSL01"], name="DESTROYED01", bone="DESTROYED01", kind="body",
             texture="RM_Plz05Track_D.tga", transform=moved("DESTROYED01", "TREADSL01")),
        dict(object=by["TREADSR01"], name="DESTROYED02", bone="DESTROYED02", kind="body",
             texture="RM_Plz05Track_D.tga", transform=moved("DESTROYED02", "TREADSR01")),
        dict(object=tu_h, name="TURRET", bone="TURRET", kind="body", texture=tex_h, transform=mt),
        dict(object=by["HOUSECOLOR02"], name="PANELS", bone="TURRET", kind="body", texture=tex_h, transform=mt)])

    # _D2: the gun with its mantlet and radar (as EA's: tube and mantlet) as a plain mesh without bones, centred on
    # its middle
    def merged(objs, origin):
        tr = Matrix.Translation(-origin)
        md = dict(verts=[], normals=[], uvs=[], tris=[])
        for o in objs:
            d = rmlib.mesh_data(o, tr)
            base = len(md["verts"])
            for k in ("verts", "normals", "uvs"):
                md[k] += d[k]
            md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
        return md

    ctr = Vector(((EL.x + 0.27 + MUZZLE_X) / 2, 0.0, GZ)) * S
    md = merged([by["TURRETEL"], by["BARREL01"], by["HOUSECOLOR01"]], ctr)
    md.update(name="NVINFERNO_D2", bone="", kind="body", texture=tex_h)
    report.append(("nvinferno_d2", w3dwrite.write(os.path.join(out_w3d, "nvinferno_d2.w3d"), "NVINFERNO_D2", [],
                                                  [md])))
    # _D3: the right turret bin on OBJECT01, centred on the bone (the OCL throws it from the turret's rear right)
    bin_r = variant("TURRET", "BIN_DEB")
    keep_groups(bin_r, {G_BOX_R})
    bctr = Vector(((BOX_X[0] + BOX_X[1]) / 2, -1.79, (BOX_Z[0] + BOX_Z[1]) / 2)) * S
    export("nvinferno_d3", [dict(object=bin_r, name="OBJECT01", bone="OBJECT01", kind="body", texture=tex_h,
                                 transform=Matrix.Translation(-bctr))])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-inferno.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "inferno.blend"))


main()
