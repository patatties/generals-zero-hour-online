"""Type 99A (ZTZ-99A) main battle tank, the comic twin-gun "Overlord" way, for the realism mod: replaces the look of
the China Overlord (ChinaTankOverlord and the Boss_, Nuke_ and CINE_ copies) and its three add-on objects.

    blender -b --factory-startup --python overlord.py -- --orig <dir with nvovrlrd*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/:
    nvovrlrd.w3d       the tank (W3DOverlordTankDraw), with its looping animation NVOVRLRD (RADARDISH01 spins)
    nvovrlrd_d.w3d     REALLYDAMAGED / RUBBLE (animation NVOVRLRD_D: the tilted sensor head still spins)
    nvovrlrd_d1.w3d    the hulk ChinaTankOverlordDeadHull (also the Emperor's hulk)
    nvovrlrd_d2..d4    debris of OCL_ChinaTankOverlordDebris (also the Emperor's): the sensor head, a gun barrel
                       section (also the object ChinaTankOverlordBarrelDebris), an ERA skirt panel
    nvovrlrd_g/_gd     the gattling add-on (twin 30 mm-class rotary cannon station; TURRET01 yaw, TURRETEL pitch,
                       BARREL01/02 spin: animations NVOVRLRD_G / NVOVRLRD_GD, 31 frames)
    nvovrlrd_s/_sd     the propaganda tower add-on (loudspeaker mast; REDLIGHT01 blinks: animation NVOVRLRD_S)
    nvovrlrd_b/_bd     the battle bunker add-on (armoured fighting compartment, FIREPOINT01-07 = its firing ports)
<out>/Art/Textures/RM_Type99A*.dds (tank atlas), RM_Type99AU*.dds (add-on atlas), RM_Type99ATrack*.dds, and
<out>/build-report-overlord.txt. Previews and the scene in <out>/preview-overlord.

The bones are the original's (read from --orig, written back unchanged by w3dwrite). The add-ons are separate
objects (W3DDependencyModelDraw) attached at the tank's FIREPOINT01 (turret bustle, 15 units up): their files have
their origin there, and they are built here in the tank's frame on the bustle and moved by -FIREPOINT01.

SCALE: S = 4.95 game units per metre: the owner's curve gives 4.51 for the 99A's 7.3 m hull; 4.95 is +9.8 %, inside
the allowed band, chosen because EA's gun and add-on bones are high (gun axis 12.57 units = 2.54 m here, add-on
mount 3.03 m). Hull 7.3 x 3.5 m (36 x 17 units; EA's Overlord is 47 x 23.6). The bones stay where they are:
  * the twin 125 mm guns lie on the BARREL bones' axes (y = +-1.47 m, z = 2.54 m), so the turret is a wide twin-gun
    99A turret (the real 99A has one gun): the 99A's arrowhead wedge armour in the middle, a gun in its own tapered
    mantlet on each cheek; the barrels reach the MUZZLE bones (6.52 m ahead of the ring, about 0.6 m longer than a
    real 125 mm L/50 from that ring);
  * the turret roof is 2.84 m (real 99A 2.37 m: a chunkier, taller turret); the bustle deck at 2.74 m carries an
    armoured add-on hardpoint (a riser ring) up to FIREPOINT01 at 3.03 m, where the add-ons sit;
  * the turret bustle reaches 0.3 m past the hull rear (Overlord-style long bustle under the add-ons);
  * RADARDISH01 (0.76 m above the roof) is a sensor head on a short mast: a rotating radar paddle with a laser
    warning / dazzler box (the 99A carries a laser countermeasure box on its roof);
  * the four TREADS meshes are the front and rear halves of the two track loops (split at x = 0.23 m, between the
    original's tread bones); the hulk's tracks are static meshes.
Generic markings only (red stars, tactical numbers, chevrons): no unit insignia, no characters.

The module is importable (emperor.py may reuse the hull): building happens in main() only.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
import rmlib  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402
import dds  # noqa: E402
import w3dwrite  # noqa: E402
import abrams_paint  # noqa: E402
import overlord_paint  # noqa: E402

S = 4.95                      # game units per metre
M = Matrix.Scale(S, 4)
TREAD_U_PER_UNIT = 0.24       # the original's tread texture rate (U per game unit)

# ---- fixed bones (game units / S): see the docstring
GUN_Y = 7.268 / S             # BARREL01 (right, -y) / BARREL02 (left, +y)
GUN_Z = 12.568 / S
MUZZLE_X = 32.292 / S
FP = Vector((-15.0 / S, 0.0, 15.0 / S))          # FIREPOINT01: the add-ons' origin
RADAR = Vector((-1.492 / S, 0.0, 17.626 / S))    # RADARDISH01
X_SPLIT = (13.145 - 10.828) / 2 / S              # front / rear tread halves

# ---- hull (metres; x forward, y left, z up, origin on the ground under the turret ring)
HULL_F, HULL_R = 3.70, -3.60
ROOF = 1.72
SPONSON_Z = 1.08
HULL_W = 1.05                 # inner hull half width
SPON_W = 1.70                 # sponson / fender half width
SKIRT_Y0, SKIRT_Z0, SKIRT_Z1 = 1.70, 0.60, 1.46
TRK_Y0, TRK_Y1, TRK_T = 1.12, 1.66, 0.09
WHEEL_R, WHEEL_Z = 0.40, 0.49
ROAD_X = [2.35, 1.40, 0.45, -0.50, -1.45, -2.40]
IDLER = (3.18, 0.62, 0.32)
SPROCKET = (-3.20, 0.64, 0.33)
RETURN_X = [1.85, -0.05, -1.95]
RETURN_Z = 0.90
# ---- turret
T_Z0, T_Z1 = 1.74, 2.84       # turret base, roof
BUSTLE_Z0, BUSTLE_Z1 = 2.05, 2.74
MOUNT_R = 0.62

# face groups (variants drop them)
G_GUNF = 1                                   # gun front half (debris / broken off on the hulk)
G_SKIRT = {1: list(range(20, 27)), -1: list(range(30, 37))}
G_ERA_GLACIS = 40
G_SMOKE = {1: 41, -1: 42}
G_ANT = 43
G_DRUMS = 44
G_BOX = {1: 45, -1: 46}
G_HMG = 47
G_HORN = [50, 51, 52, 53]
G_BEACON = 54
G_CUPOLA = 55
G_PORT = 56
G_PLINTH_RAIL = 57


# ============================================================================================ helpers
def ycyl(b, x, z, y0, y1, r, seg=12, paint=PAINT_BODY):
    b.cyl((x, y0, z), (x, y1, z), r, seg=seg, paint=paint)


def sy(s, a, b_):
    return tuple(sorted((s * a, s * b_)))


def box_from(b, x0, x1, y0, y1, z0, z1, paint=PAINT_BODY):
    b.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), paint)


# ============================================================================================ hull
def hull(b):
    # inner hull: lower front plate, belly, rear plate; the upper glacis runs over the full width with the sponsons
    b.prism_y([(HULL_F, SPONSON_Z + 0.04), (HULL_F - 0.45, 0.48), (HULL_R + 0.25, 0.48), (HULL_R, 0.75),
               (HULL_R, ROOF), (2.15, ROOF)], -HULL_W, HULL_W)
    for s in (1, -1):
        b.prism_y([(HULL_F, SPONSON_Z), (HULL_F, SPONSON_Z + 0.04), (2.15, ROOF), (HULL_R, ROOF),
                   (HULL_R, SPONSON_Z)], *sy(s, HULL_W - 0.01, SPON_W))
        # mudguard flaps at the front over the idlers
        b.box((HULL_F - 0.05, s * 1.39, SPONSON_Z - 0.10), (0.10, 0.58, 0.20))
    # glacis ERA: two rows of oversized blocks, the 99A's chunky front
    b.group = G_ERA_GLACIS
    for k in range(5):
        y = -1.36 + k * 0.68
        for r, (x0, x1) in enumerate(((3.55, 3.00), (2.90, 2.35))):
            z0 = SPONSON_Z + (HULL_F - x0) / (HULL_F - 2.15) * (ROOF - SPONSON_Z - 0.04) + 0.04
            z1 = SPONSON_Z + (HULL_F - x1) / (HULL_F - 2.15) * (ROOF - SPONSON_Z - 0.04) + 0.04
            b.loft([[(x0, y - 0.31, z0), (x1, y - 0.31, z1), (x1, y + 0.31, z1), (x0, y + 0.31, z0)],
                    [(x0 - 0.02, y - 0.29, z0 + 0.10), (x1 - 0.02, y - 0.29, z1 + 0.10),
                     (x1 - 0.02, y + 0.29, z1 + 0.10), (x0 - 0.02, y + 0.29, z0 + 0.10)]])
    b.group = 0
    # driver's hatch and periscopes at the top of the glacis
    b.cyl((1.95, 0.0, ROOF), (1.95, 0.0, ROOF + 0.07), 0.30, seg=10)
    for y in (-0.22, 0.0, 0.22):
        b.box((2.12, y, ROOF + 0.05), (0.10, 0.16, 0.08), PAINT_GLASS)
    # headlight boxes with guards and tow hooks
    for s in (1, -1):
        b.box((3.55, s * 1.30, SPONSON_Z + 0.16), (0.22, 0.30, 0.18))
        b.box((3.665, s * 1.30, SPONSON_Z + 0.16), (0.02, 0.22, 0.12), PAINT_LIGHT)
        b.tube([(3.50, s * 1.14, SPONSON_Z + 0.08), (3.72, s * 1.14, SPONSON_Z + 0.32),
                (3.72, s * 1.46, SPONSON_Z + 0.32), (3.50, s * 1.46, SPONSON_Z + 0.08)], 0.022)
        b.box((HULL_F - 0.30, s * 0.62, 0.78), (0.20, 0.14, 0.16), PAINT_METAL)
        b.box((HULL_R - 0.08, s * 0.62, 0.86), (0.16, 0.14, 0.16), PAINT_METAL)
    # engine deck: two big grilles, the access plates, a cooling louvre across the rear
    b.box((-2.25, 0.0, ROOF + 0.015), (1.30, 1.40, 0.03), PAINT_GRILLE)
    b.box((-3.25, 0.0, ROOF + 0.015), (0.50, 1.80, 0.03), PAINT_GRILLE)
    for s in (1, -1):
        b.box((-2.25, s * 1.30, ROOF + 0.06), (1.60, 0.40, 0.12))        # deck stowage boxes (under the bustle)
    # rear plate: exhaust louvre (left, at SMOKE05), two big fuel drums on brackets, tail lights
    b.box((HULL_R - 0.03, 0.80, 1.25), (0.06, 0.70, 0.36), PAINT_GRILLE)
    b.group = G_DRUMS
    for s in (1, -1):
        ycyl(b, HULL_R - 0.36, 1.32, *sy(s, 0.12, 1.55), 0.30, seg=10)
        for y in (0.30, 1.30):
            b.box((HULL_R - 0.22, s * y, 1.32), (0.44, 0.06, 0.64), PAINT_METAL)
    b.group = 0
    for s in (1, -1):
        b.box((HULL_R - 0.02, s * 1.45, 1.55), (0.06, 0.16, 0.10), PAINT_LIGHT)
    # fender stowage boxes and the front hand rails on the sponsons
    for s in (1, -1):
        b.box((1.10, s * 1.48, ROOF + 0.12), (1.20, 0.34, 0.24))
        b.tube([(0.30, s * 1.62, ROOF), (0.30, s * 1.62, ROOF + 0.10), (-0.60, s * 1.62, ROOF + 0.10),
                (-0.60, s * 1.62, ROOF)], 0.02)


def skirts(b):
    """Side skirts: seven panels a side; the front three carry chunky ERA blocks (the 99A's armoured front skirts)."""
    for s in (1, -1):
        for k in range(7):
            b.group = G_SKIRT[s][k]
            x0 = 3.45 - k * 1.0
            x1 = x0 - 0.97
            era = k < 3
            yo = SKIRT_Y0 + (0.12 if era else 0.05)
            lo, hi = sy(s, SKIRT_Y0, yo)
            prof = [(x0, SKIRT_Z1), (x1, SKIRT_Z1), (x1, SKIRT_Z0), (x0 - (0.18 if k == 0 else 0.0), SKIRT_Z0)]
            b.prism_y(prof[::-1], lo, hi)
            if era:
                for j in range(2):
                    for i in range(2):
                        cx = x0 - 0.25 - i * 0.48
                        cz = SKIRT_Z0 + 0.22 + j * 0.36
                        b.box((cx, s * (yo + 0.06), cz), (0.42, 0.12, 0.30))
            # mounting bolts strip
            b.box(((x0 + x1) / 2, s * (yo + 0.01), SKIRT_Z1 - 0.03), (x0 - x1 - 0.04, 0.03, 0.05), PAINT_METAL)
    b.group = 0


def running_gear(b):
    for s in (1, -1):
        ya, yb = sy(s, TRK_Y0 + 0.04, TRK_Y1 - 0.04)
        ym = s * (TRK_Y0 + TRK_Y1) / 2
        for x in ROAD_X:
            # dual road wheel: rubber tyres, dished disc, hub
            b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.07, WHEEL_R, ya, yb, seg=10, paint=PAINT_RUBBER)
            lo, hi = sy(s, TRK_Y1 - 0.06, TRK_Y1 - 0.03)
            b.cyl((x, lo, WHEEL_Z), (x, hi, WHEEL_Z), WHEEL_R - 0.07, seg=10)
            lo, hi = sy(s, TRK_Y1 - 0.04, TRK_Y1 + 0.02)
            b.cyl((x, lo, WHEEL_Z), (x, hi, WHEEL_Z), 0.10, seg=6, paint=PAINT_METAL)
            # torsion-bar arm to the hull
            b.box((x + 0.18, s * (HULL_W + 0.04), WHEEL_Z + 0.08), (0.42, 0.10, 0.10), PAINT_METAL)
        ix, iz, ir = IDLER
        b.ring_tube((ix, iz), ir - 0.08, ir, ya, yb, seg=10, paint=PAINT_METAL)
        lo, hi = sy(s, TRK_Y1 - 0.06, TRK_Y1 - 0.02)
        b.cyl((ix, lo, iz), (ix, hi, iz), ir - 0.08, seg=10)
        b.box((ix - 0.25, s * (HULL_W + 0.05), iz + 0.05), (0.40, 0.12, 0.14), PAINT_METAL)
        sx, sz, sr = SPROCKET
        b.star_y((sx, sz), sr + 0.03, sr - 0.04, 9, *sy(s, TRK_Y0 + 0.06, TRK_Y1 - 0.06), PAINT_METAL)
        ycyl(b, sx, sz, *sy(s, TRK_Y0 - 0.06, TRK_Y1 - 0.02), 0.17, seg=8, paint=PAINT_METAL)
        ycyl(b, sx, sz, *sy(s, HULL_W - 0.05, TRK_Y0), 0.28, seg=8)        # final drive housing


def track_path():
    """Outer surface of the track loop (x, z): the convex hull of the end road wheels, idler, sprocket and return
    rollers (clockwise seen from +y), as the Abrams' / UGV's."""
    T = TRK_T
    circles = [(x, WHEEL_Z, WHEEL_R + T) for x in (ROAD_X[0], ROAD_X[-1])]
    circles += [(IDLER[0], IDLER[1], IDLER[2] + T), (SPROCKET[0], SPROCKET[1], SPROCKET[2] + T)]
    circles += [(x, RETURN_Z, 0.07 + T) for x in RETURN_X]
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
    out = []
    for a, c in zip(hl, hl[1:] + hl[:1]):
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.55))
        for k in range(n):
            out.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
    return out


def treads(side):
    """One track loop as two bands (front and rear half, the TREADS?01 / ?02 meshes); U runs along the loop, so the
    halves join and scroll together."""
    front, rear = Builder(f"TRK{side}F"), Builder(f"TRK{side}R")
    path = track_path()
    n = len(path)
    normals = []
    for i in range(n):
        p0, p2 = path[i - 1], path[(i + 1) % n]
        tx, tz = p2[0] - p0[0], p2[1] - p0[1]
        l = math.hypot(tx, tz) or 1
        normals.append((-tz / l, tx / l))
    inner = [(p[0] + nx * TRK_T, p[1] + nz * TRK_T) for p, (nx, nz) in zip(path, normals)]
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
        b = front if (x0 + x1) / 2 > X_SPLIT else rear
        b.poly([(x0, ya, z0), (x1, ya, z1), (x1, yb, z1), (x0, yb, z0)], PAINT_RUBBER,
               [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)])
        b.poly([(ix0, yb, iz0), (ix1, yb, iz1), (ix1, ya, iz1), (ix0, ya, iz0)], PAINT_RUBBER,
               [(u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0)])
        b.poly([(x0, yb, z0), (x1, yb, z1), (ix1, yb, iz1), (ix0, yb, iz0)], PAINT_RUBBER,
               [(u0, 0.97), (u1, 0.97), (u1, 1.0), (u0, 1.0)])
        b.poly([(ix0, ya, iz0), (ix1, ya, iz1), (x1, ya, z1), (x0, ya, z0)], PAINT_RUBBER,
               [(u0, 0.0), (u1, 0.0), (u1, 0.03), (u0, 0.03)])
    return front, rear


# ============================================================================================ turret
CORE_BOT = outline([(1.40, 0.0), (1.40, 1.00), (1.12, 1.78), (-1.70, 1.78), (-1.80, 0.0)])
CORE_TOP = outline([(1.20, 0.0), (1.20, 0.95), (0.96, 1.66), (-1.70, 1.66), (-1.80, 0.0)])
BUS_BOT = outline([(-1.50, 0.0), (-1.50, 1.60), (-3.70, 1.45), (-3.95, 1.10), (-3.95, 0.0)])
BUS_TOP = outline([(-1.50, 0.0), (-1.50, 1.55), (-3.65, 1.40), (-3.90, 1.05), (-3.90, 0.0)])


def turret(b):
    # ring collar, core with sloped sides, the long bustle under the add-on hardpoint
    b.cyl((0.0, 0.0, ROOF - 0.01), (0.0, 0.0, T_Z0 + 0.04), 1.30, seg=16, paint=PAINT_METAL)
    b.plan_z(CORE_BOT, T_Z0, CORE_TOP, T_Z1)
    b.plan_z(BUS_BOT, BUSTLE_Z0, BUS_TOP, BUSTLE_Z1)
    # the 99A's arrowhead wedge armour in the middle of the front (oversized)
    b.plan_z([(1.30, -1.02), (2.40, 0.0), (1.30, 1.02)], T_Z0 + 0.06, [(1.15, -0.96), (2.12, 0.0), (1.15, 0.96)],
             T_Z1 - 0.04)
    # twin gun mantlets: tapered armour blocks round each gun, cheek wedges outboard
    for s in (1, -1):
        y = s * GUN_Y
        def ring(x, hy, hz):
            return [(x, y - hy, GUN_Z - hz), (x, y + hy, GUN_Z - hz), (x, y + hy, GUN_Z + hz), (x, y - hy, GUN_Z + hz)]
        b.loft([ring(1.00, 0.36, 0.40), ring(1.55, 0.30, 0.33), ring(1.85, 0.21, 0.23)])
        b.plan_z([(1.20, s * 1.80), (1.62, s * 1.84), (1.05, s * 1.98)][::s],
                 T_Z0 + 0.10, [(1.10, s * 1.78), (1.45, s * 1.82), (1.00, s * 1.94)][::s], T_Z1 - 0.12)
    # side armour boxes (core) and bustle side bins; the HOUSECOLOR02 bands go on their faces
    for s in (1, -1):
        b.group = G_BOX[s]
        box_from(b, -0.15, -1.62, s * 1.74, s * 1.92, 1.95, 2.60)
        box_from(b, -1.62, -3.60, s * 1.46, s * 1.74, 2.10, 2.66)
        b.group = 0
        # smoke grenade launchers: two banks of three, angled up and forward
        b.group = G_SMOKE[s]
        box_from(b, 0.25, 0.95, s * 1.70, s * 1.86, 2.40, 2.50, PAINT_METAL)
        for k in range(3):
            for r in range(2):
                x = 0.40 + k * 0.22
                p0 = (x, s * (1.80 + r * 0.0), 2.52 + r * 0.14)
                p1 = (x + 0.16, s * (1.86 + r * 0.0), 2.72 + r * 0.14)
                b.cyl(p0, p1, 0.065, seg=6)
        b.group = 0
    # roof: commander's cupola with the HMG, gunner's hatch, sights, laser warning boxes, sensor-head mast
    zr = T_Z1
    b.cyl((-0.40, -0.80, zr), (-0.40, -0.80, zr + 0.16), 0.40, seg=12)
    b.cyl((-0.40, -0.80, zr + 0.16), (-0.40, -0.80, zr + 0.22), 0.32, seg=12, paint=PAINT_METAL)
    for k in range(5):
        a = math.pi * 0.25 + k * math.pi * 0.30
        b.box((-0.40 + 0.38 * math.cos(a), -0.80 + 0.38 * math.sin(a), zr + 0.10), (0.08, 0.08, 0.07), PAINT_GLASS)
    b.cyl((-0.40, 0.80, zr), (-0.40, 0.80, zr + 0.08), 0.34, seg=12)
    b.group = G_HMG
    b.box((-0.40, -0.80, zr + 0.36), (0.12, 0.12, 0.28), PAINT_METAL)            # pintle
    b.box((-0.30, -0.80, zr + 0.52), (0.62, 0.16, 0.16))                         # QJC-88 receiver
    b.box((-0.42, -0.62, zr + 0.48), (0.30, 0.18, 0.22))                         # ammo box
    b.cyl((0.0, -0.80, zr + 0.52), (1.05, -0.80, zr + 0.52), 0.035, seg=8, paint=PAINT_METAL)
    b.cyl((0.85, -0.80, zr + 0.52), (1.08, -0.80, zr + 0.52), 0.055, seg=8, paint=PAINT_BLACK)
    b.box((-0.15, -0.80, zr + 0.64), (0.20, 0.30, 0.10))                         # gun shield top
    b.group = 0
    # gunner's sight (left) and the commander's panoramic sight (right front)
    b.box((0.70, 0.85, zr + 0.14), (0.42, 0.36, 0.28))
    b.box((0.915, 0.85, zr + 0.16), (0.02, 0.28, 0.16), PAINT_GLASS)
    b.cyl((0.55, -1.05, zr), (0.55, -1.05, zr + 0.32), 0.16, seg=12)
    b.box((0.55, -1.05, zr + 0.42), (0.30, 0.28, 0.20))
    b.box((0.705, -1.05, zr + 0.42), (0.02, 0.22, 0.12), PAINT_GLASS)
    for s in (1, -1):
        b.box((0.95, s * 1.45, zr + 0.06), (0.18, 0.18, 0.12))
        b.box((1.045, s * 1.45, zr + 0.06), (0.02, 0.12, 0.07), PAINT_GLASS)
    # sensor-head mast (the head itself spins on RADARDISH01)
    b.cyl((RADAR.x, 0.0, zr), (RADAR.x, 0.0, zr + 0.10), 0.22, seg=12)
    b.cyl((RADAR.x, 0.0, zr + 0.10), (RADAR.x, 0.0, RADAR.z - 0.01), 0.09, seg=10, paint=PAINT_METAL)
    # add-on hardpoint: an armoured riser ring on the bustle up to FIREPOINT01, bolted flange on top
    b.cyl((FP.x, 0.0, BUSTLE_Z1 - 0.01), (FP.x, 0.0, FP.z - 0.04), MOUNT_R, seg=16)
    b.cyl((FP.x, 0.0, FP.z - 0.05), (FP.x, 0.0, FP.z - 0.005), MOUNT_R + 0.07, seg=16, paint=PAINT_METAL)
    b.cyl((FP.x, 0.0, FP.z - 0.006), (FP.x, 0.0, FP.z - 0.002), MOUNT_R - 0.15, seg=12, paint=PAINT_METAL)
    # bustle: rear stowage rack, snorkel tube, antennas on the side bins
    b.tube([(-3.95, -1.0, BUSTLE_Z0 + 0.05), (-4.05, -1.0, BUSTLE_Z0 + 0.10), (-4.05, 1.0, BUSTLE_Z0 + 0.10),
            (-3.95, 1.0, BUSTLE_Z0 + 0.05)], 0.025)
    b.cyl((-3.98, -0.55, BUSTLE_Z0 + 0.15), (-3.98, 0.55, BUSTLE_Z0 + 0.15), 0.10, seg=10)
    b.group = G_ANT
    for s in (1, -1):
        b.cyl((-3.35, s * 1.62, 2.66), (-3.35, s * 1.62, 2.76), 0.05, seg=8, paint=PAINT_METAL)
        b.cyl((-3.35, s * 1.62, 2.76), (-3.40, s * 1.66, 4.30), 0.012, seg=4, paint=PAINT_BLACK)
    b.group = 0


def gun(b, y=None, front_from=3.30):
    """One 125 mm gun along its axis (default: BARREL01's, the right one): breech collar, thermal sleeve with clamp
    bands, fume extractor, muzzle with the reference-system box; faces ahead of front_from are G_GUNF."""
    y = -GUN_Y if y is None else y
    z = GUN_Z

    def seg(x0, x1, r0, r1=None, paint=PAINT_BODY, s=12):
        b.group = G_GUNF if (x0 + x1) / 2 > front_from else 0
        b.cyl((x0, y, z), (x1, y, z), r0, r1, seg=s, paint=paint, caps=(x0 < 1.7 or paint != PAINT_BODY, x1 > MUZZLE_X - 0.01 or paint != PAINT_BODY))
    seg(1.60, 2.20, 0.17)
    seg(2.20, 3.40, 0.125)
    for x in (2.62, 3.05):
        seg(x - 0.04, x + 0.04, 0.145, paint=PAINT_METAL)
    seg(3.40, 3.55, 0.125, 0.21)
    seg(3.55, 4.05, 0.21)
    seg(4.05, 4.20, 0.21, 0.12)
    seg(4.20, 6.00, 0.12)
    seg(6.00, MUZZLE_X, 0.135)
    seg(MUZZLE_X - 0.002, MUZZLE_X + 0.002, 0.10, paint=PAINT_BLACK)
    b.group = G_GUNF
    b.box((6.30, y, z + 0.17), (0.14, 0.10, 0.08), PAINT_METAL)
    b.group = 0


def gun_hc():
    """Team colour on the gun end (HOUSECOLOR01 on BARREL01's axis; HOUSECOLOR04 is the same moved across)."""
    b = Builder("HCGUN")
    b.group = G_GUNF
    style_hc_band(b, 4.95, 5.95, 0.14, GUN_Z, -GUN_Y)
    style_hc_band(b, 6.10, 6.45, 0.15, GUN_Z, -GUN_Y)
    b.group = 0
    return b


def style_hc_band(b, x0, x1, r, z, y):
    b.cyl((x0, y, z), (x1, y, z), r, seg=14)


def sensor_head():
    """RADARDISH01: a rotating radar paddle over a laser warning / dazzler box (built at the bone, in metres)."""
    b = Builder("RADAR")
    x, z = RADAR.x, RADAR.z
    b.cyl((x, 0.0, z), (x, 0.0, z + 0.06), 0.14, seg=12, paint=PAINT_METAL)
    b.box((x, 0.0, z + 0.17), (0.34, 0.40, 0.20))
    b.box((x + 0.175, 0.0, z + 0.17), (0.02, 0.26, 0.10), PAINT_GLASS)
    b.box((x - 0.06, 0.0, z + 0.30), (0.08, 0.10, 0.08), PAINT_METAL)
    b.box((x - 0.06, 0.0, z + 0.44), (0.07, 0.86, 0.30), PAINT_BODY, rot_y=math.radians(-12))
    b.box((x - 0.025, 0.0, z + 0.44), (0.01, 0.78, 0.24), PAINT_GRILLE, rot_y=math.radians(-12))
    return b


def housecolor_hull():
    """HOUSECOLOR03 (chassis): a stripe along the top of the skirts, the full length, both sides (per panel group),
    and a panel on the rear deck plate behind the bustle."""
    b = Builder("HC03")
    for s in (1, -1):
        for k in range(7):
            b.group = G_SKIRT[s][k]
            x0 = 3.45 - k * 1.0
            x1 = x0 - 0.97
            yo = SKIRT_Y0 + (0.12 if k < 3 else 0.05)
            if k < 3:      # above the ERA blocks
                box_from(b, x0 - 0.02, x1 + 0.02, s * yo, s * (yo + 0.02), SKIRT_Z1 - 0.26, SKIRT_Z1 - 0.07)
            else:
                box_from(b, x0 - 0.02, x1 + 0.02, s * yo, s * (yo + 0.02), SKIRT_Z1 - 0.28, SKIRT_Z1 - 0.07)
    b.group = 0
    box_from(b, HULL_R + 0.05, HULL_R + 0.55, -1.0, 1.0, ROOF, ROOF + 0.02)
    return b


def housecolor_turret():
    """HOUSECOLOR02 (turret): the arrowhead's top plate, bands on the side armour boxes and bustle bins."""
    b = Builder("HC02")
    b.plan_z([(1.25, -0.80), (1.95, 0.0), (1.25, 0.80)], T_Z1 - 0.04,
             [(1.25, -0.80), (1.95, 0.0), (1.25, 0.80)], T_Z1 - 0.02)
    for s in (1, -1):
        b.group = G_BOX[s]
        box_from(b, -0.20, -1.57, s * 1.92, s * 1.94, 2.38, 2.57)
        box_from(b, -1.67, -3.55, s * 1.74, s * 1.76, 2.30, 2.56)
        b.group = 0
    return b


def muzzle_flash():
    """MUZZLEFX01 (right gun), in game units: crossed quads ahead of the muzzle (EA's EXTnkMzl01 texture)."""
    b = Builder("FLASH")
    x0, x1, h = MUZZLE_X * S, (MUZZLE_X + 3.2) * S, 0.9 * S
    y, z = -GUN_Y * S, GUN_Z * S
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for d in ((0, 1, 0), (0, 0, 1)):
        q = [(x0, y - d[1] * h * 0.4, z - d[2] * h * 0.4), (x1, y - d[1] * h, z - d[2] * h),
             (x1, y + d[1] * h, z + d[2] * h), (x0, y + d[1] * h * 0.4, z + d[2] * h * 0.4)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ add-ons
def L(x, y, z):
    """Add-on local metres (origin FIREPOINT01) -> tank model metres."""
    return (FP.x + x, y, FP.z + z)


# gattling bones (add-on local metres)
G_TUR = Vector((3.590, 0.0, 1.022)) / S
G_EL = Vector((2.190, 0.0, 6.904)) / S
G_B1 = Vector((0.464, 3.130, 7.784)) / S
G_B2 = Vector((0.465, -3.197, 7.784)) / S
G_MZ = 12.082 / S


def gat_base():
    """GATTLING01: the fixed mount plate with its bolted ring and two armoured cable boxes."""
    b = Builder("GATBASE")
    c = G_TUR.x - 0.25
    oct_b = [(c + 0.85 * math.cos(a), 0.85 * math.sin(a)) for a in [math.pi / 8 + k * math.pi / 4 for k in range(8)]]
    oct_t = [(c + 0.74 * math.cos(a), 0.74 * math.sin(a)) for a in [math.pi / 8 + k * math.pi / 4 for k in range(8)]]
    b.loft([[L(x, y, 0.0) for x, y in oct_b], [L(x, y, 0.18) for x, y in oct_t]])
    b.cyl(L(G_TUR.x, 0, 0.17), L(G_TUR.x, 0, 0.21), 0.62, seg=20, paint=PAINT_METAL)
    for s in (1, -1):
        b.box(L(c - 0.55, s * 0.40, 0.26), (0.36, 0.30, 0.18))
    return b


def gat_turret():
    """TURRET01: turntable, pedestal and the two ammunition boxes (the gun cradle elevates on TURRETEL)."""
    b = Builder("GATTUR")
    x = G_TUR.x
    b.cyl(L(x, 0, G_TUR.z), L(x, 0, G_TUR.z + 0.14), 0.58, seg=20)
    b.loft([[L(x - 0.40, -0.30, 0.34), L(x + 0.25, -0.30, 0.34), L(x + 0.25, 0.30, 0.34), L(x - 0.40, 0.30, 0.34)],
            [L(G_EL.x - 0.22, -0.24, G_EL.z - 0.10), L(G_EL.x + 0.18, -0.24, G_EL.z - 0.10),
             L(G_EL.x + 0.18, 0.24, G_EL.z - 0.10), L(G_EL.x - 0.22, 0.24, G_EL.z - 0.10)]])
    for s in (1, -1):
        b.box(L(x - 0.15, s * 0.50, 0.70), (0.70, 0.40, 0.66))
        b.box(L(x - 0.15, s * 0.50, 1.045), (0.72, 0.42, 0.04), PAINT_METAL)
        b.box(L(x - 0.52, s * 0.50, 0.70), (0.04, 0.24, 0.30), PAINT_METAL)
    return b


def gat_cradle():
    """TURRETEL: the elevating cradle: trunnion block, the two gun receivers on the barrel axes, the sight."""
    b = Builder("GATEL")
    e = G_EL
    b.box(L(e.x - 0.02, 0.0, e.z + 0.05), (0.62, 0.54, 0.42))
    ycyl(b, L(e.x, 0, e.z)[0], L(e.x, 0, e.z)[2], -0.38, 0.38, 0.13, seg=12, paint=PAINT_METAL)
    for by in (G_B1.y, G_B2.y):
        b.box(L(G_B1.x - 0.12, by, G_B1.z), (0.80, 0.34, 0.38))
        b.box(L(G_B1.x + 0.30, by, G_B1.z + 0.21), (0.30, 0.20, 0.04), PAINT_METAL)
        b.box(L(G_B1.x - 0.12, (by + (0.27 if by < 0 else -0.27)) / 1.0, G_B1.z - 0.02), (0.50, 0.20, 0.26))
    b.box(L(e.x + 0.10, 0.0, e.z + 0.40), (0.36, 0.30, 0.26))
    b.box(L(e.x + 0.285, 0.0, e.z + 0.40), (0.02, 0.22, 0.14), PAINT_GLASS)
    return b


def gat_barrels():
    """BARREL01: the rotary cluster on the bone's x axis (it spins about it): six barrels, rear housing, mid clamp
    (the HOUSECOLORUP01 ring is the front clamp). BARREL02 is the same moved across."""
    b = Builder("GATBAR")
    y, z = G_B1.y, G_B1.z
    b.cyl(L(G_B1.x, y, z), L(G_B1.x + 0.42, y, z), 0.17, seg=14, paint=PAINT_METAL)
    for k in range(6):
        a = k * math.pi / 3
        dy, dz = 0.085 * math.cos(a), 0.085 * math.sin(a)
        b.cyl(L(G_B1.x + 0.40, y + dy, z + dz), L(G_MZ, y + dy, z + dz), 0.034, seg=6, paint=PAINT_METAL)
    b.cyl(L(1.08, y, z), L(1.18, y, z), 0.14, seg=14)
    b.cyl(L(G_MZ - 0.06, y, z), L(G_MZ - 0.02, y, z), 0.13, seg=14, paint=PAINT_METAL)
    return b


def gat_hc():
    ring = Builder("HCGATRING")
    y, z = G_B1.y, G_B1.z
    ring.cyl(L(1.80, y, z), L(2.10, y, z), 0.15, seg=14)
    side = Builder("HCGATSIDE")
    for s in (1, -1):
        box_from(side, *[L(G_TUR.x + 0.18, 0, 0)[0], L(G_TUR.x - 0.48, 0, 0)[0]], s * 0.70, s * 0.72,
                 FP.z + 0.48, FP.z + 0.92)
    return ring, side


def gat_flash():
    b = Builder("GATFLASH")
    x0, x1, h = L(G_MZ, 0, 0)[0] * S, L(G_MZ + 1.2, 0, 0)[0] * S, 0.32 * S
    y, z = G_B1.y * S, L(0, 0, G_B1.z)[2] * S
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for d in ((0, 1, 0), (0, 0, 1)):
        q = [(x0, y - d[1] * h * 0.4, z - d[2] * h * 0.4), (x1, y - d[1] * h, z - d[2] * h),
             (x1, y + d[1] * h, z + d[2] * h), (x0, y + d[1] * h * 0.4, z + d[2] * h * 0.4)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


RED_L = Vector((-2.982, 0.123, 20.593)) / S       # REDLIGHT01 (add-on local)


def speaker():
    """SPEAKER01: the propaganda tower: armoured amplifier box, a three-stage mast up to the red beacon, two rings of
    horn loudspeakers, a banner frame (the team-colour banner is HOUSECOLOR01)."""
    b = Builder("SPEAKER")
    bb = outline([(0.80, 0.0), (0.80, 0.70), (0.60, 0.90), (-0.80, 0.90), (-0.80, 0.0)])
    bt = outline([(0.62, 0.0), (0.62, 0.60), (0.48, 0.76), (-0.70, 0.76), (-0.70, 0.0)])
    b.plan_z([L(x, y, 0)[:2] for x, y in bb], FP.z, [L(x, y, 0)[:2] for x, y in bt], FP.z + 0.50)
    for s in (1, -1):
        b.box(L(-0.10, s * 0.80, 0.22), (0.80, 0.10, 0.22), PAINT_GRILLE)
    mx = RED_L.x
    b.cyl(L(mx, 0, 0.48), L(mx, 0, 0.60), 0.30, seg=14)
    b.cyl(L(mx, 0, 0.60), L(mx, 0, 1.90), 0.13, seg=12)
    b.cyl(L(mx, 0, 1.88), L(mx, 0, 1.96), 0.16, seg=12, paint=PAINT_METAL)
    b.cyl(L(mx, 0, 1.96), L(mx, 0, 3.10), 0.10, seg=10)
    b.cyl(L(mx, 0, 3.08), L(mx, 0, 3.14), 0.13, seg=10, paint=PAINT_METAL)
    b.cyl(L(mx, 0, 3.14), L(mx, 0, RED_L.z - 0.12), 0.075, seg=10)
    for s in (1, -1):         # braces
        b.cyl(L(mx + 0.55 * s, 0.0, 0.50), L(mx, 0.0, 1.30), 0.03, seg=6, paint=PAINT_METAL)
        b.cyl(L(mx, 0.55 * s, 0.50), L(mx, 0.0, 1.30), 0.03, seg=6, paint=PAINT_METAL)
    # horns: four big ones up top facing out, four smaller ones lower, turned 45 degrees
    for ring_i, (zh, r0, r1, ln, a0) in enumerate(((3.40, 0.12, 0.34, 0.62, 0.0), (2.55, 0.09, 0.26, 0.48, 45.0))):
        for k in range(4):
            b.group = G_HORN[k] if ring_i == 0 else 0
            a = math.radians(a0 + 90 * k)
            d = Vector((math.cos(a), math.sin(a), -0.10)).normalized()
            p0 = Vector(L(mx, 0, zh))
            b.cyl(tuple(p0 + d * 0.06), tuple(p0 + d * 0.22), r0 * 0.9, seg=10, paint=PAINT_METAL)
            b.cyl(tuple(p0 + d * 0.22), tuple(p0 + d * ln), r0, r1, seg=12)
            b.cyl(tuple(p0 + d * (ln - 0.01)), tuple(p0 + d * (ln + 0.005)), r1 * 0.85, seg=12, paint=PAINT_BLACK)
        b.group = 0
        b.box(L(mx, 0, zh), (0.30, 0.30, 0.26))
    # beacon housing (the lens; the blinking glow is REDLIGHT01)
    b.group = G_BEACON
    b.cyl(L(mx, 0, RED_L.z - 0.14), L(mx, 0, RED_L.z - 0.08), 0.12, seg=12, paint=PAINT_METAL)
    b.cyl(L(mx, 0, RED_L.z - 0.08), L(mx, 0, RED_L.z + 0.10), 0.09, seg=12, paint=PAINT_LIGHT)
    b.cyl(L(mx, 0, RED_L.z + 0.10), L(mx, 0, RED_L.z + 0.14), 0.10, seg=12, paint=PAINT_METAL)
    b.group = 0
    # banner frame (two arms out to the left and right of the mast)
    for s in (1, -1):
        b.cyl(L(mx, 0, 1.55), L(mx, s * 0.95, 1.55), 0.025, seg=6, paint=PAINT_METAL)
        b.cyl(L(mx, s * 0.95, 1.55), L(mx, s * 0.95, 1.00), 0.025, seg=6, paint=PAINT_METAL)
    # whip antennas on the box
    for s in (1, -1):
        b.cyl(L(-0.62, s * 0.62, 0.50), L(-0.66, s * 0.66, 2.20), 0.012, seg=4, paint=PAINT_BLACK)
    return b


def speaker_hc():
    """HOUSECOLOR01 of the tower: two big banner boards left and right of the mast (both faces)."""
    b = Builder("HCSPK")
    mx = RED_L.x
    for s in (1, -1):
        box_from(b, L(mx - 0.015, 0, 0)[0], L(mx + 0.015, 0, 0)[0], s * 0.16, s * 0.94, FP.z + 1.02, FP.z + 1.54)
    return b


def redlight_glow():
    """REDLIGHT01: the beacon's glow (crossed quads with the game's PMredlight sprite), in game units."""
    b = Builder("GLOW")
    c = Vector(L(RED_L.x, 0, RED_L.z)) * S
    h = 0.40 * S
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for ax in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        a = Vector(ax)
        u = Vector((0, 0, 1)) if ax != (0, 0, 1) else Vector((1, 0, 0))
        v = a.cross(u)
        q = [tuple(c - u * h - v * h), tuple(c + u * h - v * h), tuple(c + u * h + v * h), tuple(c - u * h + v * h)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


B_FP = [(8.361, -6.262), (3.547, 8.922), (-3.799, 6.979), (-7.895, 0.0), (-4.106, -6.946), (3.547, -9.219),
        (8.361, 6.377)]


def bunker():
    """BUNKER01: an armoured fighting compartment on the bustle: sloped walls, a firing port at each FIREPOINT
    (the infantry inside fire from them), roof hatches and a vision cupola."""
    b = Builder("BUNKER")
    bot = outline([(1.50, 0.0), (1.50, 1.05), (1.20, 1.50), (-1.20, 1.50), (-1.45, 1.25), (-1.45, 0.0)])
    top = outline([(1.20, 0.0), (1.20, 0.88), (0.98, 1.22), (-1.00, 1.22), (-1.20, 1.02), (-1.20, 0.0)])
    b.plan_z([L(x, y, 0)[:2] for x, y in bot], FP.z, [L(x, y, 0)[:2] for x, y in top], FP.z + 0.92)
    # firing ports: an armoured box with a dark slit at each firepoint's bearing, on the wall
    for i, (fx, fy) in enumerate(B_FP):
        b.group = G_PORT if i == 1 else 0
        a = math.atan2(fy, fx)
        d = Vector((math.cos(a), math.sin(a), 0))
        # find the wall: walk out from the centre to the bottom outline radius at this bearing (approx.)
        r = 1.32 if abs(math.cos(a)) > 0.6 else 1.38
        p = Vector(L(0, 0, 0.36)) + d * r
        b.box(tuple(p), (0.20, 0.42, 0.26), rot_z=a)
        b.box(tuple(p + d * 0.105), (0.02, 0.30, 0.07), PAINT_BLACK, rot_z=a)
    b.group = 0
    # roof: cupola with vision blocks, two hatches, a periscope, lifting eyes
    b.group = G_CUPOLA
    b.cyl(L(0.05, 0, 0.92), L(0.05, 0, 1.12), 0.42, seg=16)
    for k in range(6):
        a = k * math.pi / 3
        b.box(L(0.05 + 0.41 * math.cos(a), 0.41 * math.sin(a), 1.03), (0.07, 0.12, 0.08), PAINT_GLASS, rot_z=a)
    b.cyl(L(0.05, 0, 1.12), L(0.05, 0, 1.17), 0.30, seg=16, paint=PAINT_METAL)
    b.group = 0
    for s in (1, -1):
        b.cyl(L(-0.75, s * 0.62, 0.92), L(-0.75, s * 0.62, 0.98), 0.27, seg=14)
        b.box(L(0.85, s * 0.55, 0.97), (0.14, 0.12, 0.10), PAINT_GLASS)
        b.box(L(1.00, s * 1.00, 0.95), (0.10, 0.04, 0.08), PAINT_METAL)
    return b


def bunker_hc():
    b = Builder("HCBUNK")
    for s in (1, -1):         # roof side strips and a band round the front corners
        box_from(b, *(L(0.95, 0, 0)[0], L(-0.95, 0, 0)[0]), s * 0.86, s * 1.14, FP.z + 0.92, FP.z + 0.94)
    box_from(b, *(L(-1.00, 0, 0)[0], L(-1.18, 0, 0)[0]), -0.70, 0.70, FP.z + 0.92, FP.z + 0.94)
    return b


# ============================================================================================ animation
def _qaxis(axis, deg):
    a = math.radians(deg) / 2
    s = math.sin(a)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(a))


def _qmul(a, b):
    return w3dwrite._qmul(a, b)


def append_anim(path, name, frames, rot=(), vis=()):
    """Appends an animation <name> (30 fps): rot = [(pivot index, [quaternion per frame 0..frames-1])],
    vis = [(pivot index, first, last, [0/1 per frame first..last], default)] (bit channels)."""
    body = w3dwrite._chunk(0x201, struct.pack("<I", 0x40001) + w3dwrite._name(name, 16) + w3dwrite._name(name, 16)
                           + struct.pack("<II", frames, 30))
    for pi, qs in rot:
        data = struct.pack("<6H", 0, len(qs) - 1, 4, 6, pi, 0) + b"".join(struct.pack("<4f", *q) for q in qs)
        body += w3dwrite._chunk(0x202, data)
    for pi, ff, lf, bits, default in vis:
        by = bytearray((len(bits) + 7) // 8)
        for i, v in enumerate(bits):
            if v:
                by[i // 8] |= 1 << (i % 8)
        body += w3dwrite._chunk(0x203, struct.pack("<4HB", ff, lf, 0, pi, default) + bytes(by))
    with open(path, "ab") as f:
        f.write(w3dwrite._chunk(0x200, body, True))


# ============================================================================================ export helpers
def mesh_of(items, name, bone, kind, texture, local=False):
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o, tr in items:
        d = rmlib.mesh_data(o, tr)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name=name, bone=bone, kind=kind, texture=texture, local=local)
    return md


def keep_groups(ob, groups):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[gl] not in groups], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def centre_of(objs_tr):
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o, tr in objs_tr:
        for v in o.data.vertices:
            p = tr @ (o.matrix_world @ v.co)
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))
    return (lo + hi) / 2


def pivot_name(pivots, stripped):
    for p in pivots:
        if p["name"].strip().upper() == stripped:
            return p["name"]
    raise KeyError(stripped)


# ============================================================================================ main
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--samples", type=int, default=48)
    args = ap.parse_args(argv)

    names = ("NVOVRLRD", "NVOVRLRD_D", "NVOVRLRD_D1", "NVOVRLRD_D2", "NVOVRLRD_D3", "NVOVRLRD_D4", "NVOVRLRD_G",
             "NVOVRLRD_GD", "NVOVRLRD_S", "NVOVRLRD_SD", "NVOVRLRD_B", "NVOVRLRD_BD")
    orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in names}
    for n, o in orig.items():
        w3dwrite.world_pivots(o.pivots)

    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-overlord")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    # ---------------------------------------------------------------- the tank
    ch = Builder("CHASSIS")
    hull(ch)
    skirts(ch)
    running_gear(ch)
    tu = Builder("TURRET")
    turret(tu)
    gb = Builder("GUN")
    gun(gb)
    tank_builders = [ch, tu, gb, sensor_head(), housecolor_turret(), housecolor_hull(), gun_hc()]
    tank = [b.to_object(M, cleanup=False) for b in tank_builders]       # = overlord_paint.T_* ids
    trk = {}
    for s in (1, -1):
        f, r = treads(s)
        trk[(s, "F")] = f.to_object(M)
        trk[(s, "R")] = r.to_object(M)
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    # ---------------------------------------------------------------- the add-ons (tank frame, on the bustle)
    addon_builders = [gat_base(), gat_turret(), gat_cradle(), gat_barrels(), speaker(), bunker()]
    addon_builders += list(gat_hc()) + [speaker_hc(), bunker_hc()]
    addons = [b.to_object(M, cleanup=False) for b in addon_builders]     # = overlord_paint.A_* ids
    gflash = gat_flash().to_object(Matrix(), cleanup=False)
    glow = redlight_glow().to_object(Matrix(), cleanup=False)

    # ---------------------------------------------------------------- bakes and paint
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, gun_y=GUN_Y, gun_z=GUN_Z, muzzle_x=MUZZLE_X, roof=ROOF,
               t_z1=T_Z1, hull_f=HULL_F, hull_r=HULL_R, skirt=[SKIRT_Y0, SKIRT_Z0, SKIRT_Z1], fp=list(FP),
               radar=list(RADAR), red_l=list(RED_L), b_fp=B_FP, road_x=ROAD_X, wheel=[WHEEL_R, WHEEL_Z],
               bustle=[BUSTLE_Z0, BUSTLE_Z1], g_b1=list(G_B1), g_tur=list(G_TUR))
    texmaps = {}
    for key, objs, painter, prefix in (("tank", tank, overlord_paint.paint_tank, "RM_Type99A"),
                                       ("addons", addons, overlord_paint.paint_addons, "RM_Type99AU")):
        bpy.ops.object.select_all(action="DESELECT")
        rmlib.atlas_unwrap(objs)
        maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=24.0)
        np.savez_compressed(os.path.join(out_prev, f"bake_{key}.npz"), geo=json.dumps(geo), **maps)
        for suffix, var in (("", "new"), ("_D", "damaged"), ("_D1", "hulk"), ("HC", "hc"), ("HC_D", "hc_damaged")):
            if key == "addons" and var == "hulk":
                continue
            img = painter(maps, geo, var)[0]
            dds.save_dxt1(os.path.join(out_tex, prefix + suffix + ".dds"), img)
            rmlib.save_png(os.path.join(out_prev, prefix + suffix + ".png"), img)
        for k in ("ao", "light"):
            rmlib.save_png(os.path.join(out_prev, f"bake_{key}_{k}.png"), np.clip(maps[k], 0, 1))
    for name, dmg in (("RM_Type99ATrack", False), ("RM_Type99ATrack_D", True)):
        img = abrams_paint.track_texture(damaged=dmg)
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(tank + addons + list(trk.values()), 35.0)
    T = {o.name: o for o in tank}
    A = {o.name: o for o in addons}
    I = Matrix()
    across = Matrix.Translation((0.0, 2 * GUN_Y * S, 0.0))      # BARREL01 (right) -> BARREL02 (left)
    rad_local = Matrix.Translation(-RADAR * S)
    report = []

    def write(fname, model, meshes):
        path = os.path.join(out_w3d, fname + ".w3d")
        w3dwrite.write(path, model, orig[model].pivots, meshes)
        report.append((fname, sum(len(m["tris"]) for m in meshes if m["kind"] != "fx")))
        return path

    # ---------------------------------------------------------------- tank, intact and damaged
    def tank_meshes(model, tex, hc, trk_tex, chassis, turret_o, hc02, hc03):
        pv = orig[model].pivots
        m = [mesh_of([(chassis, I)], "CHASSIS", "CHASSIS", "body", tex),
             mesh_of([(turret_o, I)], "TURRET01", "TURRET01", "body", tex),
             mesh_of([(T["GUN"], I)], "BARREL01", "BARREL01", "body", tex),
             mesh_of([(T["GUN"], across)], "BARREL02", "BARREL02", "body", tex),
             mesh_of([(T["RADAR"], rad_local)], "RADARDISH01", "RADARDISH01", "body", tex, local=True),
             mesh_of([(T["HCGUN"], I)], "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc),
             mesh_of([(T["HCGUN"], across)], "HOUSECOLOR04", "HOUSECOLOR04", "housecolor", hc),
             mesh_of([(hc02, I)], "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", hc),
             mesh_of([(hc03, I)], "HOUSECOLOR03", "HOUSECOLOR03", "housecolor", hc),
             mesh_of([(flash, I)], "MUZZLEFX01", "MUZZLEFX01", "fx", "EXTnkMzl01.tga"),
             mesh_of([(flash, across)], "MUZZLEFX02", "MUZZLEFX02", "fx", "EXTnkMzl01.tga")]
        for side, letter in ((1, "L"), (-1, "R")):
            for half, num in (("F", "01"), ("R", "02")):
                bn = pivot_name(pv, f"TREADS{letter}{num}")
                m.append(mesh_of([(trk[(side, half)], I)], bn, bn, "tread", trk_tex))
        return m

    def radar_anim(path, model, frames=61):
        pv = orig[model].pivots
        idx = next(i for i, p in enumerate(pv) if p["name"] == "RADARDISH01")
        base = tuple(pv[idx]["q"])
        qs = [_qmul(base, _qaxis((0, 0, 1), -6.0 * f)) for f in range(frames)]
        append_anim(path, model, frames, rot=[(idx, qs)])

    p = write("nvovrlrd", "NVOVRLRD", tank_meshes("NVOVRLRD", "RM_Type99A.tga", "RM_Type99AHC.tga",
                                                  "RM_Type99ATrack.tga", T["CHASSIS"], T["TURRET"], T["HC02"],
                                                  T["HC03"]))
    radar_anim(p, "NVOVRLRD")
    ch_d = rmlib.copy_object(T["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {G_SKIRT[1][1], G_SKIRT[-1][4], G_DRUMS})
    hc03_d = rmlib.copy_object(T["HC03"], "HC03_D")
    rmlib.drop_groups(hc03_d, {G_SKIRT[1][1], G_SKIRT[-1][4]})
    tu_d = rmlib.copy_object(T["TURRET"], "TURRET_D")
    rmlib.drop_groups(tu_d, {G_SMOKE[-1], G_ANT})
    p = write("nvovrlrd_d", "NVOVRLRD_D", tank_meshes("NVOVRLRD_D", "RM_Type99A_D.tga", "RM_Type99AHC_D.tga",
                                                      "RM_Type99ATrack_D.tga", ch_d, tu_d, T["HC02"], hc03_d))
    radar_anim(p, "NVOVRLRD_D")

    # ---------------------------------------------------------------- hulk (also the Emperor's): burnt out, skirts
    # torn off, the turret knocked askew on the ring with both guns broken off (the barrel debris), static tracks
    tex_h = "RM_Type99A_D1.tga"
    hulk_drop = {G_SKIRT[1][1], G_SKIRT[1][3], G_SKIRT[1][4], G_SKIRT[-1][0], G_SKIRT[-1][2], G_SKIRT[-1][5],
                 G_DRUMS}
    ch_h = rmlib.copy_object(T["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, hulk_drop)
    hc03_h = rmlib.copy_object(T["HC03"], "HC03_H")
    rmlib.drop_groups(hc03_h, hulk_drop)
    tu_h = rmlib.copy_object(T["TURRET"], "TURRET_H")
    rmlib.drop_groups(tu_h, {G_SMOKE[1], G_ANT, G_HMG, G_BOX[-1]})
    hc02_h = rmlib.copy_object(T["HC02"], "HC02_H")
    rmlib.drop_groups(hc02_h, {G_BOX[-1]})
    stub = rmlib.copy_object(T["GUN"], "GUN_STUB")
    rmlib.drop_groups(stub, {G_GUNF})
    c = Vector((0.0, 0.0, T_Z0)) * S
    knock = (Matrix.Translation(c + Vector((0.10, 0.05, -0.12)) * S) @ Matrix.Rotation(math.radians(21), 4, "Z")
             @ Matrix.Rotation(math.radians(-4), 4, "X") @ Matrix.Rotation(math.radians(2.5), 4, "Y")
             @ Matrix.Translation(-c))
    droop = Matrix.Translation(Vector((1.6, -GUN_Y, GUN_Z)) * S) @ Matrix.Rotation(math.radians(6), 4, "Y") \
        @ Matrix.Translation(-Vector((1.6, -GUN_Y, GUN_Z)) * S)
    tracks_all = [(o, I) for o in trk.values()]
    write("nvovrlrd_d1", "NVOVRLRD_D1", [
        mesh_of([(ch_h, I), (hc03_h, I)], "CHASSIS", "CHASSIS", "body", tex_h),
        mesh_of(tracks_all, "TRACKS", "CHASSIS", "body", "RM_Type99ATrack_D.tga"),
        mesh_of([(tu_h, knock), (hc02_h, knock), (stub, knock @ droop), (stub, knock @ across)],
                "TURRET01", "TURRET01", "body", tex_h)])

    # ---------------------------------------------------------------- debris
    write("nvovrlrd_d2", "NVOVRLRD_D2",
          [mesh_of([(T["RADAR"], rad_local)], "RADARDISH01", "RADARDISH01", "body", tex_h, local=True)])
    front = rmlib.copy_object(T["GUN"], "GUN_FRONT")
    keep_groups(front, {G_GUNF})
    cg = centre_of([(front, I)])
    to_c = Matrix.Translation(-cg)
    write("nvovrlrd_d3", "NVOVRLRD_D3", [mesh_of([(front, to_c), (T["HCGUN"], to_c)], "BARREL01", "BARREL01",
                                                 "body", tex_h)])
    panel = rmlib.copy_object(T["CHASSIS"], "SKIRT_PANEL")
    keep_groups(panel, {G_SKIRT[1][1]})
    hcp = rmlib.copy_object(T["HC03"], "HC_PANEL")
    keep_groups(hcp, {G_SKIRT[1][1]})
    cp = Matrix.Translation(-centre_of([(panel, I)]))
    write("nvovrlrd_d4", "NVOVRLRD_D4", [mesh_of([(panel, cp), (hcp, cp)], "CHUNK", "CHUNK", "body", tex_h)])

    # ---------------------------------------------------------------- add-ons: origin = FIREPOINT01
    to_a = Matrix.Translation(-FP * S)
    b_across = Matrix.Translation((0.0, (G_B2.y - G_B1.y) * S, 0.0))

    def gattling(model, tex, hc):
        m = [mesh_of([(A["GATBASE"], to_a)], "GATTLING01", "GATTLING01", "body", tex),
             mesh_of([(A["GATTUR"], to_a)], "TURRET01", "TURRET01", "body", tex),
             mesh_of([(A["GATEL"], to_a)], "TURRETEL", "TURRETEL", "body", tex),
             mesh_of([(A["GATBAR"], to_a)], "BARREL01", "BARREL01", "body", tex),
             mesh_of([(A["GATBAR"], to_a @ b_across)], "BARREL02", "BARREL02", "body", tex),
             mesh_of([(A["HCGATRING"], to_a)], "HOUSECOLORUP01", "HOUSECOLORUP01", "housecolor", hc),
             mesh_of([(A["HCGATRING"], to_a @ b_across)], "HOUSECOLORUP02", "HOUSECOLORUP02", "housecolor", hc),
             mesh_of([(A["HCGATSIDE"], to_a)], "HOUSECOLORUP03", "TURRET01", "housecolor", hc),
             mesh_of([(gflash, to_a)], "MUZZLEFX01", "MUZZLEFX01", "fx", "EXTnkMzl01.tga"),
             mesh_of([(gflash, to_a @ b_across)], "MUZZLEFX02", "MUZZLEFX02", "fx", "EXTnkMzl01.tga")]
        path = write(model.lower(), model, m)
        pv = orig[model].pivots
        i1 = next(i for i, p_ in enumerate(pv) if p_["name"] == "BARREL01")
        i2 = next(i for i, p_ in enumerate(pv) if p_["name"] == "BARREL02")
        append_anim(path, model, 31, rot=[(i1, [_qaxis((1, 0, 0), -12.0 * f) for f in range(31)]),
                                          (i2, [_qaxis((1, 0, 0), 12.0 * f) for f in range(31)])])

    gattling("NVOVRLRD_G", "RM_Type99AU.tga", "RM_Type99AUHC.tga")
    gattling("NVOVRLRD_GD", "RM_Type99AU_D.tga", "RM_Type99AUHC_D.tga")

    p = write("nvovrlrd_s", "NVOVRLRD_S", [
        mesh_of([(A["SPEAKER"], to_a)], "SPEAKER01", "SPEAKER01", "body", "RM_Type99AU.tga"),
        mesh_of([(A["HCSPK"], to_a)], "HOUSECOLOR01", "SPEAKER01", "housecolor", "RM_Type99AUHC.tga"),
        mesh_of([(glow, to_a)], "REDLIGHT01", "REDLIGHT01", "fx", "PMredlight.tga")])
    pv = orig["NVOVRLRD_S"].pivots
    ri = next(i for i, p_ in enumerate(pv) if p_["name"] == "REDLIGHT01")
    # blink like the original: on for frames 0-14, off 15-29, on 30-44, off 45-59, on at 60 (bit channel 15..59)
    append_anim(p, "NVOVRLRD_S", 61, vis=[(ri, 15, 59, [1 if 30 <= f <= 44 else 0 for f in range(15, 60)], 1)])
    spk_d = rmlib.copy_object(A["SPEAKER"], "SPEAKER_D")
    rmlib.drop_groups(spk_d, {G_HORN[1], G_HORN[2], G_BEACON})
    write("nvovrlrd_sd", "NVOVRLRD_SD", [
        mesh_of([(spk_d, to_a)], "SPEAKER01", "SPEAKER01", "body", "RM_Type99AU_D.tga"),
        mesh_of([(A["HCSPK"], to_a)], "HOUSECOLOR01", "SPEAKER01", "housecolor", "RM_Type99AUHC_D.tga")])

    write("nvovrlrd_b", "NVOVRLRD_B", [
        mesh_of([(A["BUNKER"], to_a)], "BUNKER01", "BUNKER01", "body", "RM_Type99AU.tga"),
        mesh_of([(A["HCBUNK"], to_a)], "HOUSECOLOR01", "BUNKER01", "housecolor", "RM_Type99AUHC.tga")])
    bk_d = rmlib.copy_object(A["BUNKER"], "BUNKER_D")
    rmlib.drop_groups(bk_d, {G_CUPOLA, G_PORT})
    write("nvovrlrd_bd", "NVOVRLRD_BD", [
        mesh_of([(bk_d, to_a)], "BUNKER01", "BUNKER01", "body", "RM_Type99AU_D.tga"),
        mesh_of([(A["HCBUNK"], to_a)], "HOUSECOLOR01", "BUNKER01", "housecolor", "RM_Type99AUHC_D.tga")])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-overlord.txt"), "w") as f:
        f.write(f"Type 99A (twin-gun) on the Overlord: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "overlord.blend"))


if __name__ == "__main__":
    main()
