"""PGZ-09 self-propelled anti-aircraft gun (twin 35 mm, radar) for the realism mod: replaces the look of the China
Gattling tank (model NVGattTank in Zero Hour).

    blender -b --factory-startup --python gattlingtank.py -- --orig <dir with nvgatttank*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvgatttank.w3d, nvgatttank_d.w3d (REALLYDAMAGED and RUBBLE), nvgatttank_d1.w3d (the hulk
DeadChinaGattlingTankHulk), nvgatttank_d2.w3d (the turret body) and nvgatttank_d3.w3d (the gun pair; both thrown by
OCL_ChinaTankGattlingDebris, plain meshes without bones like EA's), <out>/Art/Textures/RM_Pgz09*.dds,
<out>/build-report-gattlingtank.txt and previews (texture PNGs, bake.npz, gattlingtank.blend) in
<out>/preview-gattlingtank. The W3D files keep the original names and bones (read from --orig at build time and
written back unchanged). Visual only: no INI changes.

What the Gattling tank does with its model (ChinaTankGattling and the Boss_, Infa_, Nuke_, Tank_ copies, all the
same): W3DTankDraw, Turret = TURRET01 (yaw), TurretPitch = TURRETEL01 (NaturalTurretPitch 45: the guns rest raised
45 degrees, half way between ground and sky), both weapons fire from MUZZLE01 and flash MUZZLEFX01 (sub-object shown
on firing); BARREL01 (child of TURRETEL01) spins with the file's own animation NVGATTTANK (30 frames at 30 fps, one
turn about the bone's x axis = the gun axis; MANUAL when idle, LOOP at 0.5x-3x when firing; _D the same as
NVGATTTANK_D). TREADSL01 / TREADSR01 scroll. Team colour: HOUSECOLOR01 (chassis: EA's front corner plates),
HOUSECOLOR02 (on TURRET01: EA's rail round the turret rear), HOUSECOLOR03 (on TURRETEL01: the gun cradle's block).
w3dwrite drops EA's animation chunks: this script appends its own (same name, frame count, rate and channel layout:
one quaternion channel on BARREL01, frames 1-28, a full turn over 29 frames).

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
PGZ-09: hull 7.3 m long, 3.3 m over the skirts, roof 2.02 m, six road wheels a side with the drive sprocket at the
front (front engine: grille on the right of the glacis, exhaust on the right side, driver front left), a big boxy
turret at the rear with the round tracking radar on its front plate, the folding search radar on the rear roof,
armoured ammunition panniers on the turret sides, smoke launchers on the front corners.

S = 4.5 game units per metre: the scale rule S = 4.57 * (D / 7) ^ -0.3 gives 4.51 for the 7.3 m hull. The bones stay
where they are and the mesh is built around them: the turret axis (TURRET01, 1.29 m behind the hull's middle) is the
turret ring at 2.34 m; the turret roof is 3.32 m (real about 3.0: the turret is a little taller and chunkier). The
compromise is the guns: EA's model has one spinning gun bone (BARREL01) on the turret's centre line, 3.92 m high on
the TURRETEL01 trunnions, so the PGZ-09's two 35 mm guns cannot sit on the turret cheeks as on the real vehicle
(they would orbit the turret when BARREL01 spins). They are a comic "rotary twin" instead: both 35 mm barrels side by
side (0.40 m apart) in one revolver-style breech drum on the spin axis, carried by an armoured gun cradle on the
turret roof that pitches about the trunnions; the drum and barrels turn when the gun fires (EA's gattling spin).
The muzzle brakes end at the MUZZLE01 / MUZZLEFX01 bones (2.6 m ahead of the origin, 1.2 m behind the bow: the barrels
are 3.4 m from the trunnions, as the real L/90 guns). Everything within 0.55 m of the trunnion axis behind and below
it, so the cradle clears the turret roof at 0-60 degrees of pitch. The hull is 32.9 units long (EA's chassis 28.2),
14.9 wide over the skirts (EA's 19 over its tracks): the tread meshes hang on EA's TREADSL01 / TREADSR01 bones
(y +6.1 / -5.9) at the PGZ-09's track centres (y +-6.0).
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import gattlingtank_paint as gp  # noqa: E402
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
TREAD_U_PER_UNIT = 0.262    # tread texture repeats per game unit (the Abrams' / EA's ratio)

NAMES = ("NVGATTTANK", "NVGATTTANK_D", "NVGATTTANK_D1", "NVGATTTANK_D2", "NVGATTTANK_D3")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVGATTTANK"].pivots}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


TP = bone_m("TURRET01")             # turret axis (m)
TX, TY, TZ = TP.x, TP.y, TP.z
EL = bone_m("TURRETEL01")           # trunnions (m)
BAR = bone_m("BARREL01")            # spin axis point (m): the gun axis is x through (AY, AZ)
AY, AZ = BAR.y, BAR.z
MZ = bone_m("MUZZLEFX01")
MUZZLE_X = MZ.x + 0.02              # muzzle brake face
M = Matrix.Scale(S, 4)

# face groups (variants drop some)
G_SKIRT_L, G_SKIRT_R = (1, 2, 3), (4, 5, 6)
G_BOX_R, G_HOLE, G_JERRY, G_LIGHTS = 7, 10, 11, 12
G_SMOKE_L, G_SMOKE_R, G_ANT, G_RADAR, G_PAN_L, G_PAN_R, G_SIGHT = 20, 21, 22, 23, 24, 25, 26
G_WHEEL = (30, 31, 32, 33, 34, 35)
G_IDLER, G_SPROCKET = 36, 37
G_BRAKE = 40

# ============================================================================================ hull and running gear
BELLY = 0.45
ROOF = 2.02
UB = 0.98                    # upper hull (over the tracks) bottom
HW = 1.55                    # upper hull half width
LW = 1.10                    # lower hull half width
X_REAR, X_GLACIS, X_NOSE = -3.55, 1.80, 3.75
Z_NOSE = 1.10
SLOPE = math.atan2(ROOF - Z_NOSE, X_NOSE - X_GLACIS)
SKIRT_Y = 1.60
PANELS = [(1.10, 3.05), (-0.95, 1.00), (-3.05, -1.05)]

TRK_Y0, TRK_Y1 = 1.10, 1.60
ROAD_X = [2.30, 1.38, 0.46, -0.46, -1.38, -2.30]
WHEEL_R = 0.34
TRACK_T = 0.07
WHEEL_Z = TRACK_T + WHEEL_R
SPROCKET = (3.18, 0.66, 0.28)
IDLER = (-3.18, 0.62, 0.28)


def glacis_z(x):
    return ROOF - (x - X_GLACIS) * math.tan(SLOPE)


def hull(b):
    b.prism_y([(-3.45, BELLY), (2.90, BELLY), (3.75, 1.02), (3.75, 1.10), (-3.53, 1.10), (-3.55, 0.65)], -LW, LW)

    def ring(x, zb, zt, w=HW, c=0.15):
        c = min(c, zt - zb - 0.02)
        return [(x, w, zb), (x, w, zt - c), (x, w - c, zt), (x, -(w - c), zt), (x, -w, zt - c), (x, -w, zb)]
    b.loft([ring(X_REAR, UB, ROOF - 0.06), ring(X_REAR + 0.10, UB, ROOF), ring(X_GLACIS, UB, ROOF),
            ring(X_NOSE, UB, Z_NOSE)])
    # turret ring collar; the dark well (hulk only)
    b.cyl((TX, TY, ROOF - 0.01), (TX, TY, ROOF + 0.05), 1.15, seg=18, paint=PAINT_METAL)
    b.group = G_HOLE
    b.cyl((TX, TY, ROOF + 0.05), (TX, TY, ROOF + 0.065), 1.02, seg=18, paint=PAINT_BLACK)
    b.group = 0
    a, gz = SLOPE, glacis_z
    # driver's hatch with periscopes (front left), engine grilles (front right), a splash board across the glacis
    b.box((2.35, 0.75, gz(2.35) + 0.04), (0.62, 0.58, 0.08), rot_y=a)
    for k in range(3):
        b.box((2.72, 0.58 + 0.17 * k, gz(2.72) + 0.06), (0.06, 0.12, 0.07), PAINT_GLASS, rot_y=a)
    b.box((2.55, -0.62, gz(2.55) + 0.015), (0.95, 0.78, 0.03), PAINT_GRILLE, rot_y=a)
    b.box((3.45, 0.0, gz(3.45) + 0.05), (0.10, 2.40, 0.10), PAINT_METAL, rot_y=a)
    # engine deck grilles in front of the turret
    b.box((1.20, -0.70, ROOF + 0.015), (0.80, 0.95, 0.03), PAINT_GRILLE)
    b.box((1.20, 0.75, ROOF + 0.04), (0.70, 0.50, 0.08))                  # access hatch
    for s in (1, -1):
        b.group = G_LIGHTS
        b.box((3.62, s * 1.22, Z_NOSE + 0.13), (0.18, 0.26, 0.18))
        b.box((3.715, s * 1.22, Z_NOSE + 0.13), (0.012, 0.20, 0.12), PAINT_LIGHT)
        b.group = 0
        b.box((3.52, s * 0.78, 0.86), (0.20, 0.14, 0.14), PAINT_METAL)     # tow hooks
        b.box((-3.60, s * 0.78, 0.66), (0.16, 0.14, 0.14), PAINT_METAL)
        b.box((-3.565, s * 1.30, 1.75), (0.04, 0.16, 0.10), PAINT_LIGHT)   # tail lights
        b.box((1.85, s * 1.36, ROOF + 0.03), (0.10, 0.04, 0.07), PAINT_METAL)
        for k, (x0, x1) in enumerate(PANELS):
            b.group = (G_SKIRT_L if s > 0 else G_SKIRT_R)[k]
            ya, yb = sorted((s * SKIRT_Y, s * (SKIRT_Y + 0.06)))
            b.prism_y([(x0, 0.52), (x1, 0.52), (x1 + 0.08, 0.62), (x1 + 0.08, 1.02), (x0, 1.02)], ya, yb)
            # bolted appliqué armour on the upper hull side above the skirt
            ya, yb = sorted((s * (HW - 0.01), s * (HW + 0.09)))
            b.prism_y([(x0, 1.12), (x1, 1.12), (x1 + 0.06, 1.46), (x1, 1.82), (x0, 1.82), (x0 - 0.06, 1.46)], ya, yb)
            b.group = 0
        # track guards in front of the skirts, over the sprockets
        ya, yb = sorted((s * (HW - 0.02), s * (SKIRT_Y + 0.06)))
        b.prism_y([(3.13, 1.02), (3.55, 1.02), (3.75, 0.92), (3.75, 0.98), (3.55, 1.08), (3.13, 1.08)], ya, yb)
    # exhaust louvres on the right front side (front engine)
    b.box((2.25, -(HW + 0.01), 1.55), (0.62, 0.03, 0.30), PAINT_GRILLE)
    # rear plate: a stowage box (right) and jerrycans (left), rear deck grille, hand rails
    b.group = G_BOX_R
    b.box((-3.68, -0.75, 1.45), (0.26, 1.00, 0.52))
    b.box((-3.815, -0.75, 1.45), (0.012, 0.90, 0.44), PAINT_METAL)
    b.group = G_JERRY
    for k in range(3):
        b.box((-3.66, 0.35 + 0.26 * k, 1.42), (0.22, 0.20, 0.46))
    b.group = 0
    b.box((-3.20, 0.0, ROOF + 0.015), (0.50, 1.80, 0.03), PAINT_GRILLE)
    b.tube([(-3.56, 1.25, 1.95), (-3.62, 1.25, 1.95), (-3.62, -1.25, 1.95), (-3.56, -1.25, 1.95)], 0.025)


def running_gear(side):
    s = side
    b = Builder("WHEELSL" if s > 0 else "WHEELSR")
    ya, yb = sorted((s * 1.14, s * 1.56))
    for k, x in enumerate(ROAD_X):
        b.group = G_WHEEL[k]
        b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.05, WHEEL_R, ya, yb, seg=12, paint=PAINT_RUBBER)
        b.cyl((x, s * 1.52, WHEEL_Z), (x, s * 1.55, WHEEL_Z), WHEEL_R - 0.05, seg=12)
        b.cyl((x, s * 1.55, WHEEL_Z), (x, s * 1.58, WHEEL_Z), 0.09, seg=6, paint=PAINT_METAL)
        a, c = sorted((s * 1.08, s * 1.20))
        b.cyl((x, a, WHEEL_Z), (x, c, WHEEL_Z), 0.06, seg=6, paint=PAINT_METAL)
    b.group = G_SPROCKET
    sx, sz, sr = SPROCKET
    for y0, y1 in ((s * 1.50, s * 1.56), (s * 1.14, s * 1.20)):
        a, c = sorted((y0, y1))
        b.star_y((sx, sz), sr + 0.03, sr - 0.03, 10, a, c, PAINT_METAL)
    a, c = sorted((s * 1.08, s * 1.52))
    b.cyl((sx, a, sz), (sx, c, sz), 0.17, seg=12, paint=PAINT_METAL)
    b.cyl((sx, s * 1.56, sz), (sx, s * 1.61, sz), 0.11, seg=8, paint=PAINT_METAL)
    b.group = G_IDLER
    ix, iz, ir = IDLER
    b.ring_tube((ix, iz), ir - 0.05, ir, ya, yb, seg=12, paint=PAINT_RUBBER)
    b.cyl((ix, s * 1.52, iz), (ix, s * 1.55, iz), ir - 0.05, seg=12)
    b.cyl((ix, s * 1.55, iz), (ix, s * 1.59, iz), 0.08, seg=8, paint=PAINT_METAL)
    b.group = 0
    return b


def track_path():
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
T_Z0, T_Z1 = ROOF + 0.05, 3.32
T_HW0, T_HW1 = 1.30, 1.20
T_LEAN = (T_HW0 - T_HW1) / (T_Z1 - T_Z0)
T_FRONT0, T_FRONT1 = TX + 1.62, TX + 1.32      # front plate at the bottom / top
T_BOT = outline([(T_FRONT0, 0.0), (T_FRONT0, 0.72), (TX + 1.30, T_HW0), (TX - 1.50, T_HW0), (TX - 1.60, 1.08),
                 (TX - 1.60, 0.0)])
T_TOP = outline([(T_FRONT1, 0.0), (T_FRONT1, 0.64), (TX + 1.06, T_HW1), (TX - 1.45, T_HW1), (TX - 1.55, 1.00),
                 (TX - 1.55, 0.0)])
CR_HW = 0.42                       # gun cradle half width
CHEEK = (0.47, 0.62)               # trunnion cheeks (|y|)
PAN = (TX - 1.20, TX + 0.95, 2.28, 2.98, T_HW0 + 0.30)     # ammunition panniers: x0, x1, z0, z1, outer |y|
RADAR = (TX + 1.47, 2.70, 0.42)    # tracking radar dish: x of the front plate there, z, radius
SR_X = TX - 1.05                   # search radar mast


def front_x(z):
    return T_FRONT0 + (T_FRONT1 - T_FRONT0) * (z - T_Z0) / (T_Z1 - T_Z0)


def turret(b):
    b.plan_z([(x, y + TY) for x, y in T_BOT], T_Z0, [(x, y + TY) for x, y in T_TOP], T_Z1)
    y0 = TY
    # trunnion cheeks on the roof, the caps
    for s in (1, -1):
        ya, yb = sorted((s * CHEEK[0], s * CHEEK[1]))
        b.prism_y([(EL.x - 0.50, T_Z1 - 0.02), (EL.x + 0.55, T_Z1 - 0.02), (EL.x + 0.38, EL.z - 0.05),
                   (EL.x + 0.15, EL.z + 0.20), (EL.x - 0.20, EL.z + 0.20), (EL.x - 0.45, EL.z - 0.08)], ya, yb)
        ya, yb = sorted((s * CHEEK[1], s * (CHEEK[1] + 0.07)))
        b.cyl((EL.x, ya, AZ), (EL.x, yb, AZ), 0.15, seg=10, paint=PAINT_METAL)
        # ammunition panniers on the turret sides (the real guns' magazines), bolted lids
        b.group = G_PAN_L if s > 0 else G_PAN_R
        x0, x1, z0, z1, yo = PAN
        ya, yb = sorted((s * (T_HW0 - 0.06), s * yo))
        b.prism_y([(x0, z0), (x1 - 0.10, z0), (x1, z0 + 0.12), (x1, z1), (x0, z1)], ya, yb)
        ya, yb = sorted((s * (yo - 0.02), s * (yo + 0.02)))
        b.box(((x0 + x1) / 2 - 0.05, s * (yo + 0.005), z1 - 0.03), (x1 - x0 - 0.20, 0.03, 0.03), PAINT_METAL)
        # feed chute from the pannier up to the cradle (a flexible belt duct)
        b.tube([(TX + 0.30, s * (T_HW1 - 0.05), T_Z1 - 0.05), (TX + 0.40, s * 0.80, T_Z1 + 0.06),
                (EL.x - 0.05, s * (CHEEK[1] + 0.06), T_Z1 + 0.10)], 0.07, seg=6, paint=PAINT_BLACK)
        # smoke grenade launchers, four a side on the front corners
        b.group = G_SMOKE_L if s > 0 else G_SMOKE_R
        b.box((TX + 1.05, s * 1.12, T_Z1 - 0.20), (0.36, 0.26, 0.26), PAINT_METAL)
        for k in range(4):
            px, pz = TX + 1.12, T_Z1 - 0.28 + 0.10 * (k // 2)
            py = s * (1.03 + 0.09 * (k % 2) + 0.0)
            b.cyl((px, py, pz), (px + 0.26, py + s * 0.08, pz + 0.10), 0.055, seg=6, paint=PAINT_METAL)
        b.group = 0
        b.box((TX - 1.10, s * (T_HW1 + 0.02), T_Z1 - 0.02), (0.10, 0.04, 0.07), PAINT_METAL)
    # tracking radar on the front plate: a big round dish in a housing (fixed to the turret), an EO tracker beside it
    rx, rz, rr = RADAR
    b.cyl((rx - 0.05, y0, rz), (rx + 0.10, y0, rz), rr + 0.06, seg=16)
    b.cyl((rx + 0.10, y0, rz), (rx + 0.18, y0, rz), rr, rr - 0.04, seg=16, paint=PAINT_METAL)
    b.cyl((rx + 0.18, y0, rz), (rx + 0.19, y0, rz), rr - 0.10, seg=16, paint=PAINT_BLACK)
    b.cyl((rx + 0.18, y0, rz), (rx + 0.42, y0, rz), 0.05, 0.03, seg=6, paint=PAINT_METAL)   # feed horn
    b.box((front_x(2.42) + 0.12, y0 - 0.72, 2.42), (0.30, 0.34, 0.30))
    b.box((front_x(2.42) + 0.275, y0 - 0.72, 2.42), (0.012, 0.24, 0.18), PAINT_GLASS)
    # commander's panoramic sight (front left of the roof), hatches
    b.group = G_SIGHT
    sx, sy = TX + 0.70, y0 + 0.88
    b.cyl((sx, sy, T_Z1 - 0.01), (sx, sy, T_Z1 + 0.18), 0.10, seg=10, paint=PAINT_METAL)
    b.box((sx, sy, T_Z1 + 0.30), (0.34, 0.30, 0.24))
    b.box((sx + 0.175, sy, T_Z1 + 0.32), (0.012, 0.22, 0.11), PAINT_GLASS)
    b.group = 0
    for hy in (0.78, -0.78):
        b.cyl((TX - 0.55, y0 + hy, T_Z1 - 0.01), (TX - 0.55, y0 + hy, T_Z1 + 0.06), 0.27, seg=10)
        b.box((TX - 0.55, y0 + hy, T_Z1 + 0.075), (0.34, 0.05, 0.03), PAINT_METAL)
    # search radar on the rear roof: a pedestal, a mast and the big flat antenna leaning back
    b.group = G_RADAR
    b.box((SR_X, y0, T_Z1 + 0.10), (0.60, 0.60, 0.20))
    b.cyl((SR_X, y0, T_Z1 + 0.19), (SR_X, y0, T_Z1 + 0.55), 0.10, seg=10, paint=PAINT_METAL)
    b.box((SR_X - 0.06, y0, T_Z1 + 0.85), (0.14, 1.80, 0.62), rot_y=math.radians(-18))
    b.box((SR_X + 0.02, y0, T_Z1 + 0.85), (0.012, 1.68, 0.52), PAINT_GRILLE, rot_y=math.radians(-18))
    b.box((SR_X - 0.10, y0, T_Z1 + 0.55), (0.30, 0.30, 0.14), PAINT_METAL)
    b.group = 0
    # rear bustle rack and whip antennas
    b.tube([(TX - 1.58, 1.0, T_Z0 + 0.30), (TX - 1.85, 1.0, T_Z0 + 0.30), (TX - 1.85, -1.0, T_Z0 + 0.30),
            (TX - 1.58, -1.0, T_Z0 + 0.30)], 0.03)
    b.tube([(TX - 1.85, 1.0, T_Z0 + 0.30), (TX - 1.85, 1.0, T_Z0 + 0.75), (TX - 1.85, -1.0, T_Z0 + 0.75),
            (TX - 1.85, -1.0, T_Z0 + 0.30)], 0.03)
    b.box((TX - 1.73, 0.0, T_Z0 + 0.50), (0.26, 1.90, 0.38), PAINT_TARP)
    b.group = G_ANT
    for s in (1, -1):
        ax, ay = TX - 1.35, y0 + s * 1.00
        b.cyl((ax, ay, T_Z1 - 0.01), (ax, ay, T_Z1 + 0.10), 0.05, seg=6, paint=PAINT_BLACK)
        b.cyl((ax, ay, T_Z1 + 0.10), (ax - 0.12, ay, T_Z1 + 1.40), 0.016, 0.008, seg=4, paint=PAINT_BLACK)
    b.group = 0


def cradle():
    """TURRETEL01: the armoured gun cradle on the trunnions (pitches); its rear stays within 0.55 m of the axis."""
    b = Builder("CRADLE")
    ex, ez = EL.x, AZ
    b.cyl((ex, -CR_HW, ez), (ex, CR_HW, ez), 0.40, seg=16)                  # round mantlet on the trunnions
    b.prism_y([(ex - 0.10, ez - 0.30), (ex + 1.12, ez - 0.30), (ex + 1.22, ez - 0.18), (ex + 1.22, ez + 0.22),
               (ex + 1.05, ez + 0.32), (ex - 0.10, ez + 0.32)], -CR_HW, CR_HW)
    b.box((ex + 0.50, 0.0, ez + 0.335), (1.10, 0.70, 0.03), PAINT_METAL)   # top plate
    # fire-control sight on top, a small searchlight on the right
    b.box((ex + 0.20, 0.25, ez + 0.47), (0.36, 0.22, 0.24))
    b.box((ex + 0.385, 0.25, ez + 0.49), (0.012, 0.16, 0.12), PAINT_GLASS)
    b.box((ex + 0.70, -(CR_HW + 0.08), ez + 0.08), (0.24, 0.14, 0.18))
    b.box((ex + 0.825, -(CR_HW + 0.08), ez + 0.08), (0.012, 0.11, 0.13), PAINT_LIGHT)
    return b


BARREL_Y = 0.22                     # each barrel's offset from the spin axis
DRUM = (EL.x + 1.24, EL.x + 1.76, 0.34)


def guns():
    """BARREL01: the revolver-style breech drum and the two 35 mm barrels, symmetric about the spin axis."""
    b = Builder("GUNS")
    d0, d1, dr = DRUM
    b.cyl((d0 - 0.02, AY, AZ), (d0 + 0.04, AY, AZ), dr - 0.04, dr, seg=16, paint=PAINT_METAL)
    b.cyl((d0 + 0.04, AY, AZ), (d1, AY, AZ), dr, seg=16)
    b.cyl((d1, AY, AZ), (d1 + 0.08, AY, AZ), dr, dr - 0.08, seg=16, paint=PAINT_METAL)
    for k in range(6):          # drum flutes (dark grooves)
        a = 2 * math.pi * (k + 0.5) / 6
        fy, fz = AY + (dr - 0.012) * math.cos(a), AZ + (dr - 0.012) * math.sin(a)
        b.cyl((d0 + 0.10, fy, fz), (d1 - 0.06, fy, fz), 0.035, seg=6, paint=PAINT_BLACK)
    for s in (1, -1):
        y = AY + s * BARREL_Y
        b.cyl((d1 + 0.08, y, AZ), (d1 + 0.80, y, AZ), 0.115, 0.100, seg=12)         # barrel jacket
        b.cyl((d1 + 0.80, y, AZ), (MUZZLE_X - 0.30, y, AZ), 0.072, 0.064, seg=10, paint=PAINT_METAL)
        b.group = G_BRAKE
        b.cyl((MUZZLE_X - 0.30, y, AZ), (MUZZLE_X, y, AZ), 0.125, seg=12)           # muzzle brake
        b.cyl((MUZZLE_X - 0.002, y, AZ), (MUZZLE_X + 0.004, y, AZ), 0.05, seg=8, paint=PAINT_BLACK)
        b.group = 0
    # clamp plates holding the pair (at the jacket's end and half way)
    for x in (d1 + 0.76, (d1 + MUZZLE_X) / 2 + 0.20):
        b.box((x, AY, AZ), (0.09, 2 * BARREL_Y + 0.20, 0.17), PAINT_METAL)
    # muzzle velocity radar coil between the barrels, at the muzzles
    b.box((MUZZLE_X - 0.22, AY, AZ), (0.18, 2 * BARREL_Y - 0.14, 0.10), PAINT_METAL)
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """HOUSECOLOR01 (chassis; EA's front corner plates) = a stripe along the skirts the whole length of both sides and
    the two track guards at the front; HOUSECOLOR02 (turret; EA's rail round the turret rear) = bands along both
    turret sides over the panniers and a board on the bustle; HOUSECOLOR03 (on TURRETEL01, pitches with the guns;
    EA's cradle block) = boards on both cradle sides and its front face."""
    hc01 = Builder("HOUSECOLOR01")
    for k, (x0, x1) in enumerate(PANELS):
        style.hc_board(hc01, x0 + 0.05, x1 - 0.03, 0.64, 0.96, SKIRT_Y + 0.06, t=0.015,
                       group=lambda s, k=k: (G_SKIRT_L if s > 0 else G_SKIRT_R)[k])
    for s in (1, -1):           # the glacis corner plates (EA's front corner plates)
        hc01.box((3.02, s * 1.25, glacis_z(3.02) + 0.008), (0.64, 0.46, 0.016), PAINT_TARP, rot_y=SLOPE)
    hc02 = Builder("HOUSECOLOR02")
    z0 = PAN[3] + 0.04
    style.hc_board(hc02, TX - 1.30, TX + 0.95, z0, z0 + 0.24, T_HW0 - T_LEAN * (z0 - T_Z0), t=0.014, lean=T_LEAN)
    hc02.box((TX - 1.865, 0.0, T_Z0 + 0.50), (0.016, 1.70, 0.30), PAINT_TARP)
    hc03 = Builder("HOUSECOLOR03")
    ex, ez = EL.x, AZ
    style.hc_board(hc03, ex + 0.20, ex + 1.05, ez - 0.22, ez + 0.20, CR_HW, t=0.015)
    hc03.box((ex + 1.225, 0.0, ez + 0.02), (0.016, 0.62, 0.30), PAINT_TARP)
    return hc01, hc02, hc03


def muzzle_flash():
    """MUZZLEFX01: crossed quads in the bone's own space (EA's flash texture by name, EXTnkMzl01; not shipped)."""
    b = Builder("MUZZLEFX01")
    x0, x1, w = 0.0, 7.0, 2.2
    quads = [[(x0, -w, 0), (x1, -w, 0), (x1, w, 0), (x0, w, 0)], [(x0, 0, -w), (x1, 0, -w), (x1, 0, w), (x0, 0, w)]]
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for q in quads:
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ animation
def append_spin(path, name, pivots):
    """The gun spin as EA's: one quaternion channel on BARREL01, frames 1-28 of 30 (30 fps), a full turn about the
    bone's x axis (the gun axis) over 29 frames (frames 0 and 29 = rest)."""
    pv = [p["name"].upper() for p in pivots].index("BARREL01")
    nf, ff, lf = 30, 1, 28

    def chunk(cid, payload, cont=False):
        return struct.pack("<II", cid, len(payload) | (0x80000000 if cont else 0)) + payload
    nm = name.encode("latin-1")[:15]
    nm += b"\0" * (16 - len(nm))
    body = chunk(0x201, struct.pack("<I", 0x40001) + nm + nm + struct.pack("<II", nf, 30))
    keys = b""
    for k in range(ff, lf + 1):
        a = -2 * math.pi * k / 29
        keys += struct.pack("<4f", math.sin(a / 2), 0.0, 0.0, math.cos(a / 2))
    body += chunk(0x202, struct.pack("<6H", ff, lf, 4, 6, pv, 0) + keys)
    with open(path, "ab") as f:
        f.write(chunk(0x200, body, True))


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-gattlingtank")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    tu = Builder("TURRET")
    turret(tu)
    hc01, hc02, hc03 = housecolor_parts()
    # bake order = gattlingtank_paint's OBJ_* ids
    builders = (ch, running_gear(1), running_gear(-1), tu, cradle(), guns(), hc01, hc02, hc03)
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR01", -1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=21.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=gp.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X, idler=list(IDLER),
               sprocket=list(SPROCKET), wheel_r=WHEEL_R, turret=[TX, TY], el=[EL.x, AY, AZ], roof=ROOF,
               t_z0=T_Z0, t_z1=T_Z1, t_hw=[T_HW0, T_HW1], pan=list(PAN), radar=list(RADAR), sr_x=SR_X,
               panels=PANELS, skirt_y=SKIRT_Y, hw=HW, x_glacis=X_GLACIS, x_nose=X_NOSE, z_nose=Z_NOSE, slope=SLOPE,
               x_rear=X_REAR, muzzle_x=MUZZLE_X, drum=list(DRUM), barrel_y=BARREL_Y, cr_hw=CR_HW)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Pgz09": gp.paint(maps, geo, "new")[0],
        "RM_Pgz09_D": gp.paint(maps, geo, "damaged")[0],
        "RM_Pgz09_D1": gp.paint(maps, geo, "hulk")[0],
        "RM_Pgz09HC": gp.paint(maps, geo, "hc")[0],
        "RM_Pgz09HC_D": gp.paint(maps, geo, "hc_damaged")[0],
        "RM_Pgz09Track": abrams_paint.track_texture(),
        "RM_Pgz09Track_D": abrams_paint.track_texture(damaged=True),
    }
    import dds
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}

    def copy(name, newname, drop=None):
        c = rmlib.copy_object(by[name], newname)
        if drop:
            rmlib.drop_groups(c, drop)
        return c

    def parts(body_t, hc_t, trk_t, chassis, turret_o, hc01_o, hc02_o, guns_o):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body"),
             dict(object=by["WHEELSL"], name="WHEELSL", bone="CHASSIS", kind="body"),
             dict(object=by["WHEELSR"], name="WHEELSR", bone="CHASSIS", kind="body"),
             dict(object=turret_o, name="TURRET01", bone="TURRET01", kind="body"),
             dict(object=by["CRADLE"], name="TURRETEL01", bone="TURRETEL01", kind="body"),
             dict(object=guns_o, name="BARREL01", bone="BARREL01", kind="body"),
             dict(object=hc01_o, name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor"),
             dict(object=hc02_o, name="HOUSECOLOR02", bone="HOUSECOLOR02", kind="housecolor"),
             dict(object=by["HOUSECOLOR03"], name="HOUSECOLOR03", bone="HOUSECOLOR03", kind="housecolor"),
             dict(object=by["TREADSL01"], name="TREADSL01", bone="TREADSL01", kind="tread"),
             dict(object=by["TREADSR01"], name="TREADSR01", bone="TREADSR01", kind="tread"),
             dict(object=flash, name="MUZZLEFX01", bone="MUZZLEFX01", kind="fx", local=True)]
        for q in p:
            q["texture"] = {"body": body_t, "housecolor": hc_t, "tread": trk_t, "fx": "EXTnkMzl01"}[q["kind"]] + ".tga"
        return p

    report = []

    def export(fname, plist, anim=False):
        model = fname.upper()
        path = os.path.join(out_w3d, fname + ".w3d")
        n = rmlib.export_w3d(path, model, orig[model].pivots, plist)
        if anim:
            append_spin(path, model, orig[model].pivots)
        report.append((fname, n))

    # intact (the turret well is under the turret: dropped)
    ch_n = copy("CHASSIS", "CHASSIS_N", drop={G_HOLE})
    export("nvgatttank", parts("RM_Pgz09", "RM_Pgz09HC", "RM_Pgz09Track", ch_n, by["TURRET"], by["HOUSECOLOR01"],
                               by["HOUSECOLOR02"], by["GUNS"]), anim=True)

    # damaged (REALLYDAMAGED and RUBBLE): scorched, the front left and rear right skirt panels, the rear stowage box,
    # the left pannier lid... the left smoke launchers, the antennas and one headlight guard gone; a muzzle brake shot
    # off (both: the pair is symmetric)
    drop_ch = {G_HOLE, G_SKIRT_L[0], G_SKIRT_R[2], G_BOX_R}
    ch_d = copy("CHASSIS", "CHASSIS_D", drop=drop_ch)
    hc01_d = copy("HOUSECOLOR01", "HC01_D", drop={G_SKIRT_L[0], G_SKIRT_R[2]})
    tu_d = copy("TURRET", "TURRET_D", drop={G_SMOKE_L, G_ANT})
    export("nvgatttank_d", parts("RM_Pgz09_D", "RM_Pgz09HC_D", "RM_Pgz09Track_D", ch_d, tu_d, hc01_d,
                                 by["HOUSECOLOR02"], by["GUNS"]), anim=True)

    # hulk (DeadChinaGattlingTankHulk; bones CHASSIS, TREADS01/02, HOUSECOLOR01): burnt out, the turret gone (it flies
    # as _D2, the guns as _D3), the dark turret well open, the right skirts, two right road wheels, the stowage box,
    # the jerrycans and the lights gone; the tracks static
    tex_h, trk_h = "RM_Pgz09_D1.tga", "RM_Pgz09Track_D.tga"
    hulk = [dict(object=copy("CHASSIS", "CHASSIS_H", drop=set(G_SKIRT_R) | {G_BOX_R, G_JERRY, G_LIGHTS}),
                 name="CHASSIS", bone="CHASSIS", kind="body", texture=tex_h),
            dict(object=by["WHEELSL"], name="WHEELSL", bone="CHASSIS", kind="body", texture=tex_h),
            dict(object=copy("WHEELSR", "WHEELSR_H", drop={G_WHEEL[2], G_WHEEL[3]}), name="WHEELSR", bone="CHASSIS",
                 kind="body", texture=tex_h),
            dict(object=by["TREADSL01"], name="TRACKL", bone="CHASSIS", kind="body", texture=trk_h),
            dict(object=by["TREADSR01"], name="TRACKR", bone="CHASSIS", kind="body", texture=trk_h),
            dict(object=copy("HOUSECOLOR01", "HC01_H", drop=set(G_SKIRT_R)), name="HOUSECOLOR01",
                 bone="HOUSECOLOR01", kind="housecolor", texture="RM_Pgz09HC_D.tga")]
    export("nvgatttank_d1", hulk)

    # debris: plain meshes without bones (as EA's). _D2 = the turret body with its search radar and band boards,
    # origin on the turret axis at the ring; _D3 = the cradle with the gun pair, origin on the trunnions
    def debris(fname, objs, origin):
        tr = Matrix.Translation(-origin)
        md = dict(verts=[], normals=[], uvs=[], tris=[])
        for o in objs:
            d = rmlib.mesh_data(o, tr)
            base = len(md["verts"])
            for k in ("verts", "normals", "uvs"):
                md[k] += d[k]
            md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
        md.update(name=fname.upper(), bone="", kind="body", texture=tex_h)
        report.append((fname, w3dwrite.write(os.path.join(out_w3d, fname + ".w3d"), fname.upper(), [], [md])))

    debris("nvgatttank_d2", [copy("TURRET", "TURRET_DEB", drop={G_ANT, G_SIGHT}), by["HOUSECOLOR02"]],
           Vector((TX, TY, T_Z0 + 0.6)) * S)
    debris("nvgatttank_d3", [by["CRADLE"], by["GUNS"], by["HOUSECOLOR03"]], Vector((EL.x + 1.0, AY, AZ)) * S)

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-gattlingtank.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "gattlingtank.blend"))


main()
