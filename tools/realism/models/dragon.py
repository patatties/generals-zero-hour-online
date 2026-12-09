"""ZBD-04A infantry fighting vehicle with a flame projector turret ("ZBD-04A Flamethrower") for the realism mod:
replaces the look of the China Dragon tank (model NVDragon in Zero Hour).

    blender -b --factory-startup --python dragon.py -- --orig <dir with nvdragon*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvdragon.w3d, nvdragon_d.w3d (damaged: REALLYDAMAGED and RUBBLE), nvdragon_d1.w3d (the hulk
ChinaTankDragonDeadHull), nvdragon_d2.w3d (a fuel tank: OCL_DragonDebris throws three), nvdragon_d3.w3d (the turret
with the flame projector), <out>/Art/Textures/RM_Dragon*.dds, <out>/build-report-dragon.txt and previews (texture
PNGs, bake.npz, dragon.blend) in <out>/preview-dragon. The W3D files keep the original names and bones (read from
--orig at build time and written back unchanged). Visual only: no INI changes.

What the Dragon does with its model (ChinaTankDragon and the Boss_, Infa_, Nuke_, Tank_, CINE_ copies, all the same):
W3DTankDraw, Turret = TURRET (yaw), TurretPitch = TURRETEL (pitch, MinPhysicalPitch -15), both weapons (the flame
stream and the fire wall) fire and launch from WEAPONA01 (a child of TURRETEL); TREADSL01 / TREADSR01 scroll. No
sub-object is shown or hidden and the model carries no animation. Team colour: HOUSECOLOR01 (chassis: EA's blue
fender plates), HOUSECOLOR02 (on TURRET: EA's turret ring band), HOUSECOLOR03 (on TURRETEL: the gun's band).

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
ZBD-04A: hull 7.25 m long, 3.3 m over the side armour (a little chunkier than the real 3.2 m), roof 1.85 m, six road
wheels a side with the drive sprocket at the front (front engine), the troop compartment at the rear. The 100 mm /
30 mm turret is replaced by a low ZBD-04A-style turret carrying a big flame projector in an armoured cradle over its
roof, nitrogen pressure bottles on the turret rear and a stack of three fuel tanks on the rear deck (the _D2 debris
is one of them).

S = 4.5 game units per metre: the realism mod's scale rule for ground vehicles, S = 4.57 * (D / 7) ^ -0.3 with the
hull length D = 7.25 m (curve 4.52). The bones stay where they are and the mesh is built around them: the turret bone
(z 9.60) is the turret ring at 2.13 m (on a 1.85 m roof: the turret sits on a low ring), the projector's trunnions
sit on the TURRETEL pivot (2.95 m high, over the turret roof, 0.12 m behind the turret's axis as EA's) and the nozzle
ends exactly on WEAPONA01, 2.49 m ahead of the trunnions, so the flame leaves the nozzle. The nozzle ends 0.6 m behind
the bow (the turret bone is only 0.8 m ahead of the hull's middle). The hull is 32.6 units long (EA's chassis 25.2)
and 14.9 wide over the side armour (EA's squat Dragon 21.8 over its tracks): the tread meshes hang on EA's TREADSL01 /
TREADSR01 bones (y +-9.06) but are drawn at the ZBD-04's track centres (y +-6.2), so they scroll as before; the
TREADFX dust bones (y +-7.6, x -10.1) are a little outside the tracks and ahead of their rear end (x -14.9).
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
import dragon_paint  # noqa: E402
import abrams_paint  # noqa: E402
import style  # noqa: E402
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
TREAD_U_PER_UNIT = 0.45     # tread texture repeats per game unit

NAMES = ("NVDRAGON", "NVDRAGON_D", "NVDRAGON_D1", "NVDRAGON_D2", "NVDRAGON_D3")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVDRAGON"].pivots}


def bone_m(name, table=piv):
    return Vector(table[name]["wt"]) / S


TP = bone_m("TURRET")               # turret rotation axis (m)
TX, TY = TP.x, TP.y
EL = bone_m("TURRETEL")             # projector trunnions (m)
WA = bone_m("WEAPONA01")            # nozzle (m): the flame leaves here
M = Matrix.Scale(S, 4)

# face groups (variants drop some; debris keeps one)
G_SKIRT_L, G_SKIRT_R = (1, 2, 3), (4, 5, 6)     # side armour + skirt panels, front to rear
G_BOX_L, G_BOX_R, G_VANE, G_HOLE = 7, 8, 9, 10
G_TANK_L, G_TANK_R, G_TANK_T = 11, 12, 13
G_SIGHT, G_SMOKE_L, G_SMOKE_R, G_BOTTLES, G_ANT_L, G_ANT_R = 20, 21, 22, 23, 24, 25
G_WHEEL = (30, 31, 32, 33, 34, 35)
G_IDLER, G_SPROCKET = 36, 37

# ============================================================================================ hull and running gear
BELLY = 0.42
ROOF = 1.85
UB = 0.92                    # upper hull (over the tracks) bottom
HW = 1.58                    # upper hull half width
LW = 1.12                    # lower hull half width (between the tracks)
X_REAR, X_GLACIS, X_NOSE = -3.40, 1.95, 3.82
Z_NOSE = 1.05
SLOPE = math.atan2(ROOF - Z_NOSE, X_NOSE - X_GLACIS)
SKIRT_Y = 1.60               # skirt / side armour inner face (|y|)
PANELS = [(1.05, 2.75), (-0.80, 0.95), (-2.95, -0.90)]   # side armour panels, front to rear (x0, x1)

TRK_Y0, TRK_Y1 = 1.16, 1.58  # track belt (|y|)
ROAD_X = [2.15, 1.30, 0.45, -0.40, -1.25, -2.10]
WHEEL_R = 0.32
TRACK_T = 0.07
WHEEL_Z = TRACK_T + WHEEL_R
SPROCKET = (2.92, 0.58, 0.27)  # front drive sprocket (x, z, r)
IDLER = (-2.98, 0.56, 0.27)    # rear idler

TANK_X0, TANK_X1, TANK_R = -3.30, -1.70, 0.30
TANKS = [(0.50, ROOF + 0.32, G_TANK_L), (-0.50, ROOF + 0.32, G_TANK_R), (0.0, ROOF + 0.84, G_TANK_T)]


def glacis_z(x):
    return ROOF - (x - X_GLACIS) * math.tan(SLOPE)


def hull(b):
    # lower hull between the tracks: belly, lower glacis, rear plate
    b.prism_y([(-3.30, BELLY), (2.80, BELLY), (3.80, 0.96), (3.80, 1.04), (-3.38, 1.04), (-3.40, 0.60)], -LW, LW)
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
    b.box((2.25, 0.78, gz(2.25) + 0.04), (0.58, 0.56, 0.08), rot_y=a)
    for k in range(3):
        b.box((2.62, 0.62 + 0.16 * k, gz(2.62) + 0.06), (0.06, 0.12, 0.07), PAINT_GLASS, rot_y=a)
    b.box((2.40, -0.72, gz(2.40) + 0.015), (0.80, 0.86, 0.03), PAINT_GRILLE, rot_y=a)
    b.group = G_VANE
    b.box((3.40, 0.0, gz(3.40) + 0.055), (0.72, 2.80, 0.08), rot_y=a)
    for s in (1, -1):
        b.box((3.06, s * 1.10, gz(3.06) + 0.10), (0.10, 0.10, 0.10), PAINT_METAL, rot_y=a)
    b.group = 0
    for s in (1, -1):
        # headlights in guards on the nose corners, tow hooks front and rear, tail lights
        b.box((3.66, s * 1.30, Z_NOSE + 0.12), (0.16, 0.24, 0.16))
        b.box((3.745, s * 1.30, Z_NOSE + 0.12), (0.012, 0.18, 0.11), PAINT_LIGHT)
        b.box((3.70, s * 0.80, 0.58), (0.20, 0.14, 0.14), PAINT_METAL)
        b.box((-3.44, s * 0.80, 0.58), (0.16, 0.14, 0.14), PAINT_METAL)
        b.box((-3.41, s * 1.32, 1.60), (0.04, 0.16, 0.10), PAINT_LIGHT)
        # water-jet outlets on the rear plate (the ZBD-04 swims)
        b.cyl((-3.39, s * 0.85, 0.78), (-3.47, s * 0.85, 0.78), 0.20, seg=12)
        b.cyl((-3.465, s * 0.85, 0.78), (-3.475, s * 0.85, 0.78), 0.14, seg=12, paint=PAINT_BLACK)
        # roof hatches of the troop compartment, in front of the fuel tanks
        b.cyl((-1.15, s * 0.58, ROOF - 0.01), (-1.15, s * 0.58, ROOF + 0.06), 0.30, seg=10)
        b.box((-1.15, s * 0.58, ROOF + 0.075), (0.36, 0.06, 0.03), PAINT_METAL)
        # lifting eyes
        b.box((1.70, s * 1.36, ROOF + 0.03), (0.10, 0.04, 0.07), PAINT_METAL)
        # side armour (ZBD-04A appliqué) and the skirts under it, in three panels a side
        for k, (x0, x1) in enumerate(PANELS):
            b.group = (G_SKIRT_L if s > 0 else G_SKIRT_R)[k]
            ya, yb = sorted((s * (HW - 0.01), s * (HW + 0.11)))
            b.prism_y([(x0, 1.10), (x1, 1.10), (x1 + 0.06, 1.42), (x1, 1.74), (x0, 1.74), (x0 - 0.06, 1.42)], ya, yb)
            ya, yb = sorted((s * SKIRT_Y, s * (SKIRT_Y + 0.06)))
            b.prism_y([(x0, 0.50), (x1, 0.50), (x1 + 0.08, 0.60), (x1 + 0.08, 0.98), (x0, 0.98)], ya, yb)
            b.group = 0
        # stowage boxes on the rear roof corners, beside the fuel tanks
        b.group = G_BOX_L if s > 0 else G_BOX_R
        b.box((-2.55, s * 1.25, ROOF + 0.15), (1.40, 0.50, 0.30))
        b.box((-2.55, s * 1.25, ROOF + 0.305), (1.30, 0.42, 0.012), PAINT_METAL)
        b.group = 0
    # exhaust grille on the right front side (front engine)
    b.box((2.05, -(HW + 0.01), 1.45), (0.55, 0.03, 0.30), PAINT_GRILLE)
    # rear door with its vision block
    b.box((-3.42, 0.0, 1.20), (0.05, 0.86, 0.96))
    b.box((-3.45, 0.0, 1.50), (0.015, 0.18, 0.10), PAINT_GLASS)
    b.box((-3.45, 0.30, 1.10), (0.04, 0.05, 0.22), PAINT_METAL)
    # tank rack: saddles, a feed pipe to the turret ring
    for x in (-2.85, -2.15):
        b.box((x, 0.0, ROOF + 0.10), (0.14, 1.70, 0.22), PAINT_METAL)
    b.tube([(-1.75, 0.0, ROOF + 0.30), (-1.45, 0.0, ROOF + 0.10), (TX - 1.05, 0.0, ROOF + 0.06)], 0.05, paint=PAINT_BLACK)


def fuel_tanks():
    """The flame fuel: three tanks lengthwise on the rear deck (two below, one on top), steel straps, filler valves."""
    b = Builder("FUEL")
    for y, z, g in TANKS:
        b.group = g
        b.cyl((TANK_X0, y, z), (TANK_X0 + 0.15, y, z), TANK_R * 0.55, TANK_R, seg=12)
        b.cyl((TANK_X0 + 0.15, y, z), (TANK_X1 - 0.15, y, z), TANK_R, seg=12)
        b.cyl((TANK_X1 - 0.15, y, z), (TANK_X1, y, z), TANK_R, TANK_R * 0.55, seg=12)
        for x in (-2.85, -2.15):
            b.cyl((x - 0.04, y, z), (x + 0.04, y, z), TANK_R + 0.018, seg=12, paint=PAINT_METAL)
        b.cyl((TANK_X1 - 0.30, y, z + TANK_R - 0.02), (TANK_X1 - 0.30, y, z + TANK_R + 0.08), 0.06, seg=8,
              paint=PAINT_METAL)
    b.group = 0
    return b


def running_gear(side):
    """Road wheels, front sprocket and rear idler of one side (static meshes on CHASSIS)."""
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
T_Z0, T_Z1 = ROOF + 0.03, 2.55
T_HW0, T_HW1 = 1.12, 0.98          # turret side half width at the bottom and the top
T_LEAN = (T_HW0 - T_HW1) / (T_Z1 - T_Z0)
T_BOT = outline([(TX + 1.40, 0.0), (TX + 0.80, T_HW0), (TX - 0.85, T_HW0), (TX - 1.05, 0.90), (TX - 1.05, 0.0)])
T_TOP = outline([(TX + 1.18, 0.0), (TX + 0.68, T_HW1), (TX - 0.78, T_HW1), (TX - 0.97, 0.80), (TX - 0.97, 0.0)])
YOKE_Y = (0.31, 0.42)


def turret(b):
    b.plan_z([(x, y + TY) for x, y in T_BOT], T_Z0, [(x, y + TY) for x, y in T_TOP], T_Z1)
    y0 = TY
    # the projector's yoke: two armoured cheeks on the roof, trunnion caps
    for s in (1, -1):
        ya, yb = sorted((y0 + s * YOKE_Y[0], y0 + s * YOKE_Y[1]))
        b.prism_y([(EL.x - 0.42, T_Z1 - 0.02), (EL.x + 0.50, T_Z1 - 0.02), (EL.x + 0.34, EL.z + 0.10),
                   (EL.x + 0.10, EL.z + 0.22), (EL.x - 0.30, EL.z + 0.16)], ya, yb)
        ya, yb = sorted((y0 + s * YOKE_Y[1], y0 + s * (YOKE_Y[1] + 0.06)))
        b.cyl((EL.x, ya, EL.z), (EL.x, yb, EL.z), 0.12, seg=10, paint=PAINT_METAL)
        # smoke grenade launchers, four a side on the front cheeks
        b.group = G_SMOKE_L if s > 0 else G_SMOKE_R
        b.box((TX + 0.66, y0 + s * 1.00, T_Z1 - 0.17), (0.34, 0.20, 0.26), PAINT_METAL)
        for k in range(4):
            px, pz = TX + 0.70, T_Z1 - 0.26 + 0.075 * (k % 2) + 0.0
            py = y0 + s * (0.92 + 0.07 * k)
            b.cyl((px, py, pz + 0.05 * (k // 2)), (px + 0.20, py + s * 0.06, pz + 0.07 + 0.05 * (k // 2)), 0.05,
                  seg=6, paint=PAINT_METAL)
        b.group = 0
        # lifting eyes, side stowage rail
        b.box((TX - 0.62, y0 + s * (T_HW1 + 0.02), T_Z1 - 0.02), (0.10, 0.04, 0.07), PAINT_METAL)
    # gunner's sight (front left of the yoke), commander's panoramic sight (right rear), commander's hatch (left rear)
    b.box((TX + 0.40, y0 + 0.62, T_Z1 + 0.14), (0.40, 0.26, 0.30))
    b.box((TX + 0.605, y0 + 0.62, T_Z1 + 0.17), (0.012, 0.18, 0.13), PAINT_GLASS)
    b.group = G_SIGHT
    sx, sy = TX - 0.30, y0 - 0.62
    b.cyl((sx, sy, T_Z1 - 0.01), (sx, sy, T_Z1 + 0.30), 0.10, seg=10, paint=PAINT_METAL)
    b.box((sx, sy, T_Z1 + 0.42), (0.36, 0.34, 0.26))
    b.box((sx + 0.185, sy, T_Z1 + 0.44), (0.012, 0.24, 0.12), PAINT_GLASS)
    b.box((sx, sy, T_Z1 + 0.565), (0.30, 0.28, 0.03), PAINT_METAL)
    b.group = 0
    b.cyl((TX - 0.30, y0 + 0.60, T_Z1 - 0.01), (TX - 0.30, y0 + 0.60, T_Z1 + 0.06), 0.24, seg=10)
    b.box((TX - 0.30, y0 + 0.60, T_Z1 + 0.075), (0.30, 0.05, 0.03), PAINT_METAL)
    # nitrogen pressure bottles across the turret rear, in a frame
    b.group = G_BOTTLES
    bx = TX - 1.21
    for z in (T_Z0 + 0.24, T_Z0 + 0.50):
        b.cyl((bx, y0 - 0.80, z), (bx, y0 + 0.80, z), 0.15, seg=12)
        b.cyl((bx, y0 + 0.80, z), (bx, y0 + 0.86, z), 0.15, 0.07, seg=12, paint=PAINT_METAL)
        b.cyl((bx, y0 - 0.80, z), (bx, y0 - 0.86, z), 0.15, 0.07, seg=12, paint=PAINT_METAL)
    for yy in (-0.55, 0.55):
        b.box((bx + 0.02, y0 + yy, T_Z0 + 0.37), (0.36, 0.06, 0.56), PAINT_METAL)
    b.group = 0
    # flexible fuel hose from the bottles over the roof to the left trunnion
    b.tube([(TX - 1.05, y0 + 0.20, T_Z0 + 0.62), (TX - 0.70, y0 + 0.22, T_Z1 + 0.06),
            (EL.x - 0.20, y0 + 0.24, T_Z1 + 0.10), (EL.x - 0.12, y0 + 0.26, EL.z - 0.14)], 0.05, paint=PAINT_BLACK)
    # whip antennas at the rear corners
    for s, g in ((1, G_ANT_L), (-1, G_ANT_R)):
        b.group = g
        ax, ay = TX - 0.80, y0 + s * 0.80
        b.cyl((ax, ay, T_Z1 - 0.01), (ax, ay, T_Z1 + 0.10), 0.05, seg=6, paint=PAINT_BLACK)
        b.cyl((ax, ay, T_Z1 + 0.10), (ax - 0.12, ay, T_Z1 + 1.40), 0.016, 0.008, seg=4, paint=PAINT_BLACK)
    b.group = 0


NOZZLE_X = WA.x
SHROUD = (NOZZLE_X - 0.60, NOZZLE_X - 0.10)    # the team-coloured shroud (HOUSECOLOR03)


def projector():
    """TURRETEL: the flame projector in its armoured cradle; pitches about the trunnions. Feed housing at the rear,
    a thick heat-jacketed tube with cooling rings, an igniter tube underneath, the nozzle ending on WEAPONA01."""
    b = Builder("TURRETEL")
    px, py, pz = EL.x, EL.y, EL.z
    b.box((px + 0.10, py, pz), (1.10, 0.58, 0.46))                       # cradle
    b.box((px + 0.70, py, pz - 0.01), (0.14, 0.50, 0.40))                # front armour plate
    b.box((px + 0.10, py, pz + 0.24), (0.80, 0.40, 0.03), PAINT_METAL)   # top plate
    b.cyl((px - 0.62, py, pz), (px - 0.45, py, pz), 0.21, seg=12)       # feed housing
    b.cyl((px - 0.66, py, pz), (px - 0.62, py, pz), 0.14, seg=12, paint=PAINT_METAL)
    b.cyl((px + 0.76, py, pz), (SHROUD[0] + 0.02, py, pz), 0.14, seg=12)   # heat jacket
    for k in range(4):
        x = px + 0.95 + k * (SHROUD[0] - px - 1.05) / 3
        b.cyl((x - 0.035, py, pz), (x + 0.035, py, pz), 0.17, seg=12, paint=PAINT_METAL)
    b.cyl((SHROUD[1] - 0.02, py, pz), (NOZZLE_X, py, pz), 0.13, 0.09, seg=12, paint=PAINT_METAL)
    b.cyl((NOZZLE_X - 0.005, py, pz), (NOZZLE_X, py, pz), 0.06, seg=10, paint=PAINT_BLACK)
    # igniter tube and its head under the nozzle
    b.cyl((px + 0.76, py, pz - 0.19), (NOZZLE_X - 0.18, py, pz - 0.19), 0.04, seg=6, paint=PAINT_METAL)
    b.box((NOZZLE_X - 0.14, py, pz - 0.18), (0.12, 0.10, 0.10), PAINT_METAL)
    # searchlight on the cradle's left side
    b.box((px + 0.38, py + 0.36, pz + 0.10), (0.24, 0.14, 0.18))
    b.box((px + 0.505, py + 0.36, pz + 0.10), (0.012, 0.11, 0.13), PAINT_LIGHT)
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour, big and solid: HOUSECOLOR01 (chassis; EA's fender plates) = a stripe along the skirts the whole
    length of both sides and strips on the roof edges beside the turret; HOUSECOLOR02 (turret; EA's turret band) =
    bands along both turret sides, a board on the turret rear frame and a panel on the turret roof; HOUSECOLOR03
    (on TURRETEL's child bone, pitches with it; EA's gun band) = the projector's nozzle shroud."""
    hc01 = Builder("HOUSECOLOR01")
    for k, (x0, x1) in enumerate(PANELS):
        style.hc_board(hc01, x0 + 0.05, x1 - 0.03, 0.62, 0.94, SKIRT_Y + 0.06, t=0.015,
                       group=lambda s, k=k: (G_SKIRT_L if s > 0 else G_SKIRT_R)[k])
    for s in (1, -1):
        hc01.box((0.25, s * 1.20, ROOF + 0.008), (3.20, 0.30, 0.016), PAINT_TARP)
    hc02 = Builder("HOUSECOLOR02")
    style.hc_board(hc02, TX - 0.78, TX + 0.72, T_Z0 + 0.10, T_Z0 + 0.36, T_HW0 - T_LEAN * 0.10, t=0.014,
                   lean=T_LEAN)
    hc02.box((TX - 0.68, TY, T_Z1 + 0.008), (0.44, 0.56, 0.016), PAINT_TARP)
    hc03 = Builder("HOUSECOLOR03")
    style.hc_band(hc03, SHROUD[0], SHROUD[1], 0.18, EL.z, EL.y, seg=14)
    return hc01, hc02, hc03


# ============================================================================================ main
def keep_groups(ob, groups):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    kill = [f for f in bm.faces if f[gl] not in groups]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-dragon")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    tu = Builder("TURRET")
    turret(tu)
    hc01, hc02, hc03 = housecolor_parts()
    # bake order = dragon_paint's OBJ_* ids
    builders = (ch, running_gear(1), running_gear(-1), fuel_tanks(), tu, projector(), hc01, hc02, hc03)
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR01", -1).to_object(M)]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=17.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=dragon_paint.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X,
               idler=list(IDLER), sprocket=list(SPROCKET), turret=[TX, TY], el=[EL.x, EL.y, EL.z], roof=ROOF,
               t_z0=T_Z0, t_z1=T_Z1, t_hw=[T_HW0, T_HW1], wheel_r=WHEEL_R, nozzle_x=NOZZLE_X, shroud=list(SHROUD),
               tanks=[[y, z] for y, z, _ in TANKS], tank_x=[TANK_X0, TANK_X1], tank_r=TANK_R, panels=PANELS,
               skirt_y=SKIRT_Y, hw=HW, x_glacis=X_GLACIS, x_nose=X_NOSE, z_nose=Z_NOSE, slope=SLOPE)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Dragon": dragon_paint.paint(maps, geo, "new")[0],
        "RM_Dragon_D": dragon_paint.paint(maps, geo, "damaged")[0],
        "RM_Dragon_D1": dragon_paint.paint(maps, geo, "hulk")[0],
        "RM_DragonHC": dragon_paint.paint(maps, geo, "hc")[0],
        "RM_DragonHC_D": dragon_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_DragonTrack": abrams_paint.track_texture(),
        "RM_DragonTrack_D": abrams_paint.track_texture(damaged=True),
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

    def parts(t, chassis, wheels_r, fuel, turret_o):
        body_t, hc_t, trk_t = t
        return [part(chassis, "CHASSIS", "CHASSIS", "body", body_t),
                part(by["WHEELSL"], "WHEELSL", "CHASSIS", "body", body_t),
                part(wheels_r, "WHEELSR", "CHASSIS", "body", body_t),
                part(fuel, "FUEL", "CHASSIS", "body", body_t),
                part(turret_o, "TURRET", "TURRET", "body", body_t),
                part(by["TURRETEL"], "TURRETEL", "TURRETEL", "body", body_t),
                part(by["HOUSECOLOR01"], "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_t),
                part(by["HOUSECOLOR02"], "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", hc_t),
                part(by["HOUSECOLOR03"], "HOUSECOLOR03", "HOUSECOLOR03", "housecolor", hc_t),
                part(by["TREADSL01"], "TREADSL01", "TREADSL01", "tread", trk_t),
                part(by["TREADSR01"], "TREADSR01", "TREADSR01", "tread", trk_t)]

    report = []

    def export(fname, model, plist):
        n = rmlib.export_w3d(os.path.join(out_w3d, fname + ".w3d"), model, orig[model].pivots, plist)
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

    # intact (the turret well is under the turret: dropped)
    ch_n = copy("CHASSIS", "CHASSIS_N", drop={G_HOLE})
    export("nvdragon", "NVDRAGON",
           parts(("RM_Dragon", "RM_DragonHC", "RM_DragonTrack"), ch_n, by["WHEELSR"], by["FUEL"], by["TURRET"]))

    # damaged (REALLYDAMAGED and RUBBLE): scorched, the rear left and front right armour panels, the left stowage box,
    # the trim vane and the right antenna gone. The bones of EA's _D have other rotations but the same places.
    ch_d = copy("CHASSIS", "CHASSIS_D", drop={G_HOLE, G_SKIRT_L[2], G_SKIRT_R[0], G_BOX_L, G_VANE})
    hc01_d = copy("HOUSECOLOR01", "HC01_D", drop={G_SKIRT_L[2], G_SKIRT_R[0]})
    tu_d = copy("TURRET", "TURRET_D", drop={G_ANT_R})
    pd = parts(("RM_Dragon_D", "RM_DragonHC_D", "RM_DragonTrack_D"), ch_d, by["WHEELSR"], by["FUEL"], tu_d)
    for q in pd:
        if q["name"] == "HOUSECOLOR01":
            q["object"] = hc01_d
    export("nvdragon_d", "NVDRAGON_D", pd)

    # hulk (ChinaTankDragonDeadHull; no turret bones: the turret is the _D3 debris): burnt out, the dark turret well
    # open, the right skirts and two right road wheels gone, the trim vane and both stowage boxes gone, only the
    # left lower fuel tank left (the others are the _D2 debris), the tracks static
    tex_h = {"body": "RM_Dragon_D1", "track": "RM_DragonTrack_D", "housecolor": "RM_DragonHC_D"}
    hulk = [
        (copy("CHASSIS", "CHASSIS_H", drop=set(G_SKIRT_R) | {G_VANE, G_BOX_L, G_BOX_R}), "CHASSIS", "CHASSIS", "body"),
        (by["WHEELSL"], "WHEELSL", "CHASSIS", "body"),
        (copy("WHEELSR", "WHEELSR_H", drop={G_WHEEL[2], G_WHEEL[3]}), "WHEELSR", "CHASSIS", "body"),
        (copy("FUEL", "FUEL_H", keep={G_TANK_L}), "FUEL", "CHASSIS", "body"),
        (copy("TREADSL01", "TRACKL_H"), "TRACKL", "CHASSIS", "track"),
        (copy("TREADSR01", "TRACKR_H"), "TRACKR", "CHASSIS", "track"),
        (copy("HOUSECOLOR01", "HC01_H", drop=set(G_SKIRT_R)), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor"),
    ]
    export("nvdragon_d1", "NVDRAGON_D1",
           [part(o, n, bone, "housecolor" if k == "housecolor" else "body", tex_h[k]) for o, n, bone, k in hulk])

    # debris (OCL_DragonDebris). _D2: one fuel tank on EA's OBJECT01 bone, centred on the model origin (thrown three
    # times from the rear deck); _D3: the turret with the projector on EA's TURRET bone, its origin at the OCL's
    # offset (3.655, 0, 11.703), so it starts where the turret was
    ty, tz, _ = TANKS[2]
    ctr = Vector(((TANK_X0 + TANK_X1) / 2, ty, tz)) * S
    tank = copy("FUEL", "TANK_DEB", keep={G_TANK_T})
    export("nvdragon_d2", "NVDRAGON_D2", [part(tank, "OBJECT01", "OBJECT01", "body", "RM_Dragon_D1",
                                               Matrix.Translation(-ctr))])
    sh = Matrix.Translation(-Vector((3.655, 0.0, 11.703)))
    export("nvdragon_d3", "NVDRAGON_D3",
           [part(copy("TURRET", "TURRET_DEB", drop={G_ANT_L, G_ANT_R, G_SIGHT}), "TURRET", "TURRET", "body",
                 "RM_Dragon_D1", sh),
            part(by["TURRETEL"], "TURRETEL", "TURRET", "body", "RM_Dragon_D1", sh),
            part(by["HOUSECOLOR02"], "HOUSECOLOR02", "TURRET", "body", "RM_Dragon_D1", sh),
            part(by["HOUSECOLOR03"], "HOUSECOLOR03", "TURRET", "body", "RM_Dragon_D1", sh)])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-dragon.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "dragon.blend"))


main()
