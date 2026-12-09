"""Small tracked armed UGV (a generic light robotic combat vehicle in the class of the Milrem THeMIS / the US Army's
RCV-L idea; no brand) for the realism mod: replaces the look of the USA Sentry Drone (model AVSentry in Zero Hour).

    blender -b --factory-startup --python ugv.py -- --orig <dir with avsentry*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avsentry.w3d, avsentry_d.w3d (damaged), avsentry_d1.w3d (hulk), avsentry_d2.w3d (EO/IR sensor
head debris), avsentry_d3.w3d (machine gun debris), avsentry_d4.w3d (road wheel bogie debris; the OCL throws two),
<out>/Art/Textures/RM_UGV*.dds, <out>/build-report-ugv.txt and previews (texture PNGs, bake.npz, ugv.blend) in
<out>/preview-ugv. The W3D files keep the original names and bones (read from --orig at build time and written back
unchanged), so the game's turret, gun upgrade, recoil, muzzle flash, tread and damage effects work as before.
Visual only: no INI changes.

What the Sentry Drone does with its model (INI, all generals' copies): W3DTankDraw, turret TURRET01, the gun is the
sub-object TURRETUP09 (hidden until Upgrade_AmericaSentryDroneGun, WEAPONSET_PLAYER_UPGRADE shows it; it is also the
recoil bone), muzzle flash TURRETFX01. There are no DEPLOYED/PACKING condition states: the DeployStyleAIUpdate only
gates the turret. What moves is a looping 3 s animation embedded in the model (AVSENTRY.AVSENTRY, AVSENTRY_D.AVSENTRY_D,
91 frames at 30 fps): OBJECT01 (the original's rear radar fin) spins about its vertical axis and HOUSECOLOR03 (the
whip antenna) sways. The UGV does the same with its own animation (written here, nothing copied): OBJECT01 is a
twin-panel surveillance radar on a mast at the back of the mission module, one turn per loop; HOUSECOLOR03 is the
whip antenna with a team-coloured pennant, swaying a few degrees.

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after a
THeMIS-class UGV: track units 2.94 m long, 2.49 m wide over the tracks, deck 0.84 m, mission-module roof 1.40 m.
S = 4.8 game units per metre (the Abrams' scale): the tracks then fill the original's track footprint (x -6.24..7.87,
y +-5.97) exactly. The mission module turns about TURRET01; on it the EO/IR sensor head (always shown), the
radar mast, the whip antenna and, with the gun upgrade, a remote weapon station with a .50 cal heavy machine gun
(TURRETUP09). Compromise: a real machine gun is far shorter than the original's long gun; our muzzle is 1.80 m ahead
of the turret pivot (x = 6.1 game units), the original's MUZZLE01 bone is at x = 13.6 and TURRETFX01 at 19.2. The
muzzle flash mesh (TURRETFX01) is placed at our muzzle; the fire FX of the weapon still start at the fixed bone.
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
import ugv_paint  # noqa: E402
import abrams_paint  # noqa: E402
import style  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402
import dds  # noqa: E402
import w3dwrite  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.8                     # game units per metre (see the docstring)
TREAD_U_PER_UNIT = 0.62     # tread texture repeats per game unit: the original's ratio (0.5..0.7 on its tread faces)

NAMES = ("AVSENTRY", "AVSENTRY_D", "AVSENTRY_D1", "AVSENTRY_D2", "AVSENTRY_D3", "AVSENTRY_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["AVSENTRY"].pivots}
dpiv = {p["name"]: p for p in orig["AVSENTRY_D"].pivots}


def bone_m(name, table=piv):
    return Vector(table[name]["wt"]) / S


TP = bone_m("TURRET01")              # turret pivot (m): the mission module turns about it
TX, TY = TP.x, TP.y
RADAR = bone_m("OBJECT01")           # the spinning radar's axis (m)
ANT = bone_m("HOUSECOLOR03")         # whip antenna base (m)
GZ = bone_m("MUZZLE01").z            # gun axis height (m)
M = Matrix.Scale(S, 4)

# face groups (variants drop some; debris keeps one)
G_PLATE_L, G_PLATE_R, G_SENSORBAR, G_REARBOX = 1, 2, 3, 4
G_EO, G_MAST, G_ANTMOUNT = 20, 21, 22
G_BOGIE = (30, 31, 32)
G_IDLER, G_SPROCKET = 33, 34

# ============================================================================================ hull and running gear
DECK = 0.84
TRK_Y0, TRK_Y1 = 0.80, 1.22          # track belt, inner and outer edge (|y|)
ROAD_X = [1.00, 0.64, 0.28, -0.08, -0.44, -0.80]
WHEEL_R = 0.15
TRACK_T = 0.05
WHEEL_Z = TRACK_T + WHEEL_R
IDLER = (1.34, 0.64, 0.25)           # front idler (x, z, r): track front at 1.64 m
SPROCKET = (-1.02, 0.62, 0.23)       # rear drive sprocket: track rear at -1.30 m


def hull(b):
    # centre hull between the track units: sloped nose, flat deck, slightly raked rear plate; belly 0.32 m up
    b.prism_y([(-1.18, 0.32), (1.16, 0.32), (1.44, 0.58), (1.40, 0.66), (1.22, DECK), (-1.12, DECK), (-1.18, 0.76)],
              -TRK_Y0, TRK_Y0)
    for s in (1, -1):
        # track unit body between the runs (batteries, suspension), and its armoured side plate
        ya, yb = sorted((s * TRK_Y0, s * 1.17))
        b.prism_y([(-0.80, 0.42), (1.08, 0.42), (1.12, 0.60), (1.04, 0.84), (-0.76, 0.84), (-0.82, 0.62)], ya, yb)
        b.group = G_PLATE_L if s > 0 else G_PLATE_R
        ya, yb = sorted((s * 1.17, s * 1.205))
        b.prism_y([(-0.74, 0.44), (0.98, 0.44), (1.06, 0.58), (1.00, 0.82), (-0.70, 0.82), (-0.78, 0.62)], ya, yb)
        b.group = 0
        # headlight and blackout light, tow eyes, tail light
        b.box((1.40, s * 0.60, 0.60), (0.09, 0.22, 0.10), PAINT_LIGHT)
        b.box((1.36, s * 0.60, 0.675), (0.05, 0.26, 0.04), PAINT_METAL)
        b.box((1.43, s * 0.36, 0.46), (0.08, 0.07, 0.09), PAINT_METAL)
        b.box((-1.19, s * 0.64, 0.70), (0.04, 0.10, 0.07), PAINT_LIGHT)
        b.box((-1.21, s * 0.40, 0.42), (0.08, 0.07, 0.09), PAINT_METAL)
        # lifting eyes on the deck corners
        b.box((0.95, s * 0.70, DECK + 0.03), (0.08, 0.03, 0.06), PAINT_METAL)
        b.box((-1.00, s * 0.70, DECK + 0.03), (0.08, 0.03, 0.06), PAINT_METAL)
        # mud guards over the idlers
        b.box((1.52, s * 1.01, 0.86), (0.18, 0.44, 0.02))
    # turret ring collar under the mission module
    b.cyl((TX, TY, DECK - 0.01), (TX, TY, DECK + 0.10), 0.42, seg=16)
    # front driving sensors: a bar with stereo cameras and the lidar dome on the upper nose
    b.group = G_SENSORBAR
    b.box((1.27, 0.0, DECK + 0.03), (0.10, 0.90, 0.08))
    for dy in (-0.30, 0.30):
        b.box((1.325, dy, DECK + 0.035), (0.012, 0.12, 0.05), PAINT_GLASS)
    b.cyl((1.25, 0.0, DECK + 0.07), (1.25, 0.0, DECK + 0.15), 0.06, seg=10, paint=PAINT_GLASS)
    b.group = 0
    # deck: access hatches, the generator's intake grille and the exhaust at the rear, a rear camera
    b.box((0.70, 0.0, DECK + 0.01), (0.50, 1.10, 0.02))
    b.box((-0.95, 0.0, DECK + 0.012), (0.30, 1.20, 0.025), PAINT_GRILLE)
    b.box((-1.185, 0.0, 0.58), (0.03, 0.70, 0.16), PAINT_GRILLE)
    b.cyl((-1.05, -0.62, DECK), (-1.05, -0.62, DECK + 0.10), 0.04, seg=8, paint=PAINT_BLACK)
    b.box((-1.20, 0.0, 0.79), (0.06, 0.10, 0.06), PAINT_GLASS)
    # rear stowage box and the towing pintle
    b.group = G_REARBOX
    b.box((-1.25, 0.0, 0.50), (0.12, 0.66, 0.22))
    b.box((-1.315, 0.0, 0.50), (0.01, 0.60, 0.03), PAINT_METAL)
    b.group = 0
    b.box((-1.24, 0.0, 0.36), (0.14, 0.10, 0.06), PAINT_METAL)
    # short hull antenna for the datalink (static)
    b.cyl((-1.00, 0.62, DECK), (-1.00, 0.62, DECK + 0.08), 0.035, seg=6, paint=PAINT_BLACK)
    b.cyl((-1.00, 0.62, DECK + 0.08), (-1.00, 0.62, DECK + 0.55), 0.008, seg=4, paint=PAINT_BLACK)


def running_gear(side):
    """Road wheels, front idler and rear sprocket of one side (WHEELSL01 / WHEELSR01: static meshes, W3DTankDraw only
    scrolls the treads)."""
    s = side
    b = Builder("WHEELSL01" if s > 0 else "WHEELSR01")
    ya, yb = sorted((s * 0.84, s * 1.18))
    for k, x in enumerate(ROAD_X):
        b.group = G_BOGIE[k // 2]
        b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.035, WHEEL_R, ya, yb, seg=10, paint=PAINT_RUBBER)
        b.cyl((x, s * 1.16, WHEEL_Z), (x, s * 1.185, WHEEL_Z), WHEEL_R - 0.035, seg=10)
        b.cyl((x, s * 1.185, WHEEL_Z), (x, s * 1.20, WHEEL_Z), 0.05, seg=6, paint=PAINT_METAL)
        if k % 2 == 0:   # bogie arm of the wheel pair
            b.box((x - 0.18, s * 1.10, WHEEL_Z + 0.10), (0.46, 0.05, 0.07), PAINT_METAL)
            b.cyl((x - 0.18, s * 1.06, WHEEL_Z + 0.16), (x - 0.18, s * 1.14, WHEEL_Z + 0.16), 0.05, seg=8,
                  paint=PAINT_METAL)
    b.group = G_IDLER
    ix, iz, ir = IDLER
    b.ring_tube((ix, iz), ir - 0.04, ir, ya, yb, seg=12, paint=PAINT_RUBBER)
    b.cyl((ix, s * 1.16, iz), (ix, s * 1.185, iz), ir - 0.04, seg=12)
    b.cyl((ix, s * 1.185, iz), (ix, s * 1.20, iz), 0.06, seg=6, paint=PAINT_METAL)
    b.group = G_SPROCKET
    sx, sz, sr = SPROCKET
    for y0, y1 in ((s * 1.13, s * 1.18), (s * 0.84, s * 0.89)):
        a, c = sorted((y0, y1))
        b.star_y((sx, sz), sr + 0.025, sr - 0.03, 10, a, c, PAINT_METAL)
    a, c = sorted((s * 0.88, s * 1.14))
    b.cyl((sx, a, sz), (sx, c, sz), 0.13, seg=10, paint=PAINT_METAL)
    b.cyl((sx, s * 1.17, sz), (sx, s * 1.22, sz), 0.09, seg=8, paint=PAINT_METAL)
    b.group = 0
    return b


def track_path():
    """Outer surface of the track loop (x, z), clockwise seen from +y, starting under the front road wheel: the
    convex hull around the end road wheels, idler and sprocket (as the Abrams)."""
    circles = [(x, WHEEL_Z, WHEEL_R + TRACK_T) for x in (ROAD_X[0], ROAD_X[-1])]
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
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.35))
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


# ============================================================================================ mission module (turret)
T_Z0, T_Z1 = 0.95, 1.40
T_BOT = outline([(TX + 0.62, 0.0), (TX + 0.62, 0.40), (TX + 0.44, 0.62), (TX - 1.12, 0.62), (TX - 1.20, 0.52),
                 (TX - 1.20, 0.0)])
T_TOP = outline([(TX + 0.42, 0.0), (TX + 0.42, 0.36), (TX + 0.30, 0.55), (TX - 1.08, 0.55), (TX - 1.15, 0.47),
                 (TX - 1.15, 0.0)])


def turret(b):
    b.plan_z([(x, y + TY) for x, y in T_BOT], T_Z0, [(x, y + TY) for x, y in T_TOP], T_Z1)
    y0 = TY
    # roof: two access panels, GPS puck, a small hatch; rear electronics box with its cooling grille
    b.box((TX - 0.20, y0 - 0.20, T_Z1 + 0.01), (0.36, 0.30, 0.02))
    b.cyl((TX - 0.55, y0 - 0.32, T_Z1), (TX - 0.55, y0 - 0.32, T_Z1 + 0.04), 0.06, seg=8, paint=PAINT_METAL)
    b.box((TX - 1.24, y0, 1.17), (0.10, 0.80, 0.36))
    b.box((TX - 1.295, y0, 1.17), (0.01, 0.34, 0.22), PAINT_GRILLE)
    # searchlight / IR illuminator on the front left
    b.box((TX + 0.46, y0 + 0.44, T_Z1 - 0.06), (0.14, 0.16, 0.12))
    b.box((TX + 0.535, y0 + 0.44, T_Z1 - 0.06), (0.012, 0.12, 0.08), PAINT_LIGHT)
    # smoke grenade launchers, two pairs on the front corners
    for s in (1, -1):
        for k in range(2):
            px, py = TX + 0.36 - 0.10 * k, y0 + s * (0.60 - 0.06 * k)
            b.cyl((px, py, 1.20), (px + 0.12, py + s * 0.12, 1.29), 0.05, seg=6, paint=PAINT_METAL)
        # lifting eyes
        b.box((TX - 0.90, y0 + s * 0.56, T_Z1 + 0.02), (0.08, 0.03, 0.05), PAINT_METAL)
    # rear camera
    b.box((TX - 1.30, y0 - 0.32, T_Z1 - 0.05), (0.06, 0.10, 0.07), PAINT_GLASS)
    eo_sensor(b)
    radar_mast(b)
    # whip antenna mount on the left rear side (the antenna itself is HOUSECOLOR03, it sways)
    b.group = G_ANTMOUNT
    b.box((ANT.x, ANT.y - 0.03, ANT.z - 0.03), (0.12, 0.10, 0.06), PAINT_METAL)
    b.group = 0


def eo_sensor(b):
    """EO/IR sensor head (day camera, thermal imager, laser range finder) on a pedestal, right front of the roof."""
    b.group = G_EO
    x, y = TX + 0.16, TY - 0.34
    b.cyl((x, y, T_Z1 - 0.01), (x, y, T_Z1 + 0.14), 0.11, seg=10)
    b.cyl((x, y, T_Z1 + 0.14), (x, y, T_Z1 + 0.19), 0.15, seg=10, paint=PAINT_METAL)
    b.box((x + 0.02, y, T_Z1 + 0.34), (0.38, 0.36, 0.28))
    b.box((x - 0.12, y, T_Z1 + 0.495), (0.12, 0.24, 0.03), PAINT_METAL)
    b.box((x + 0.212, y + 0.08, T_Z1 + 0.37), (0.012, 0.13, 0.13), PAINT_GLASS)
    b.box((x + 0.212, y - 0.09, T_Z1 + 0.37), (0.012, 0.10, 0.10), PAINT_GLASS)
    b.box((x + 0.212, y - 0.09, T_Z1 + 0.27), (0.012, 0.08, 0.05), PAINT_BLACK)
    b.group = 0


def radar_mast(b):
    """The radar mast: a bracket on the module's rear plate and a two-section telescopic mast on the OBJECT01 axis."""
    b.group = G_MAST
    x, y = RADAR.x, RADAR.y
    for z in (1.08, 1.30):
        b.box(((TX - 1.29 + x) / 2, y, z), (TX - 1.29 - x + 0.06, 0.10, 0.06), PAINT_METAL)
    b.cyl((x, y, 1.02), (x, y, 1.75), 0.055, seg=8, paint=PAINT_METAL)
    b.cyl((x, y, 1.75), (x, y, 2.06), 0.038, seg=8, paint=PAINT_METAL)
    b.cyl((x, y, 1.73), (x, y, 1.78), 0.07, seg=8, paint=PAINT_METAL)
    b.group = 0


def radar():
    """OBJECT01: the ground surveillance radar on the mast top, two back-to-back flat arrays; spins about the bone."""
    b = Builder("OBJECT01")
    x, y = RADAR.x, RADAR.y
    zc = 2.36
    b.cyl((x, y, 2.04), (x, y, 2.12), 0.09, seg=10, paint=PAINT_METAL)
    b.box((x, y, 2.15), (0.16, 0.30, 0.06))
    for s in (1, -1):
        b.box((x + s * 0.075, y, zc), (0.08, 0.92, 0.44))
        b.box((x + s * 0.117, y, zc), (0.006, 0.82, 0.34), PAINT_GRILLE)
    b.box((x, y, zc + 0.24), (0.22, 0.12, 0.05), PAINT_METAL)
    return b


def gun():
    """TURRETUP09 (shown with the gun upgrade, the recoil bone): a remote weapon station with a .50 cal heavy machine
    gun: turntable, yoke, cradle with the gun, the ammunition box on the left and the sight unit on the right."""
    b = Builder("TURRETUP09")
    x0, y = TX + 0.05, TY + 0.10
    b.cyl((x0, y, T_Z1 - 0.01), (x0, y, T_Z1 + 0.08), 0.27, seg=14)
    for s in (1, -1):
        b.prism_y([(x0 - 0.18, T_Z1 + 0.08), (x0 + 0.18, T_Z1 + 0.08), (x0 + 0.12, GZ + 0.11),
                   (x0 - 0.14, GZ + 0.11)], *sorted((y + s * 0.16, y + s * 0.22)))
    # cradle and receiver (oversized a little, the Generals way)
    b.box((x0 + 0.20, y, GZ), (0.70, 0.24, 0.22))
    b.box((x0 + 0.24, y, GZ + 0.12), (0.56, 0.14, 0.04), PAINT_METAL)
    # barrel: support collar, the thick barrel with carrying handle, flash hider
    b.cyl((x0 + 0.55, y, GZ), (x0 + 0.80, y, GZ), 0.075, seg=10, paint=PAINT_METAL)
    b.cyl((x0 + 0.80, y, GZ), (x0 + 1.64, y, GZ), 0.050, seg=8, paint=PAINT_METAL)
    b.cyl((x0 + 1.64, y, GZ), (x0 + 1.75, y, GZ), 0.066, seg=8, paint=PAINT_METAL)
    b.cyl((x0 + 1.745, y, GZ), (x0 + 1.752, y, GZ), 0.035, seg=8, paint=PAINT_BLACK)
    b.box((x0 + 0.95, y, GZ + 0.08), (0.16, 0.04, 0.07), PAINT_METAL)
    # ammunition box and feed chute (left), sight unit with its windows (right)
    b.box((x0 + 0.10, y + 0.34, GZ - 0.04), (0.38, 0.20, 0.28))
    b.box((x0 + 0.18, y + 0.21, GZ + 0.05), (0.14, 0.10, 0.08), PAINT_METAL)
    b.box((x0 + 0.16, y - 0.31, GZ + 0.03), (0.36, 0.18, 0.24))
    b.box((x0 + 0.345, y - 0.34, GZ + 0.05), (0.012, 0.10, 0.10), PAINT_GLASS)
    b.box((x0 + 0.345, y - 0.27, GZ + 0.05), (0.012, 0.05, 0.06), PAINT_GLASS)
    return b


MUZZLE_X = TX + 0.05 + 1.752


def antenna():
    """HOUSECOLOR03: the whip antenna (dark: stays dark under the team colour) with a team-coloured pennant; sways."""
    b = Builder("HOUSECOLOR03")
    x, y, z = ANT.x, ANT.y, ANT.z
    b.cyl((x, y, z), (x, y, z + 0.16), 0.04, seg=6, paint=PAINT_BLACK)
    top = (x - 0.14, y, 2.95)
    b.cyl((x, y, z + 0.16), top, 0.018, 0.010, seg=4, paint=PAINT_BLACK)
    # pennant near the top, trailing back (team colour)
    f = (2.55 - z) / (2.95 - z)
    px = x - 0.14 * f
    b.prism_y([(px, 2.42), (px, 2.70), (px - 0.46, 2.56)], y - 0.006, y + 0.006, PAINT_TARP)
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour (meshes named HOUSECOLOR*, diffuse recoloured), big and solid as the originals' (style 2):
    HOUSECOLOR02 (chassis): a stripe the full length of both track side plates and an air identification panel over
    the front deck; HOUSECOLOR01 (on the module): a band along both module sides in front of the emblem and a stripe
    across the module roof; HOUSECOLOR04 (on TURRET01; the original's is on the gun bone, which the INI hides until the
    gun upgrade, so it would float): a band round the radar mast and boards on the module's rear plate.
    HOUSECOLOR03 is the antenna's pennant (antenna())."""
    hc02 = Builder("HOUSECOLOR02")
    hc02.box((0.80, 0.0, DECK + 0.016), (0.62, 1.30, 0.012), PAINT_TARP)
    style.hc_board(hc02, -0.72, 1.00, 0.60, 0.80, 1.205, t=0.014,
                   group=lambda s: G_PLATE_L if s > 0 else G_PLATE_R)
    hc01 = Builder("HOUSECOLOR01")
    hc01.box((TX - 0.80, TY, T_Z1 + 0.008), (0.30, 1.08, 0.012), PAINT_TARP)
    lean = (0.62 - 0.55) / (T_Z1 - T_Z0)
    z0, z1 = 1.00, 1.30
    style.hc_board(hc01, TX - 0.36, TX + 0.22, z0, z1, 0.62 - lean * (z0 - T_Z0), t=0.012, lean=lean)
    hc04 = Builder("HOUSECOLOR04")
    hc04.cyl((RADAR.x, RADAR.y, 1.42), (RADAR.x, RADAR.y, 1.70), 0.072, seg=10, paint=PAINT_BODY)
    for s in (1, -1):
        hc04.box((TX - 1.296, TY + s * 0.29, 1.17), (0.012, 0.18, 0.30), PAINT_BODY)
    return hc01, hc02, hc04


def muzzle_flash():
    """TURRETFX01: crossed quads at our muzzle (model space), EA's flash texture by name (EXTnkMzl01, not shipped)."""
    b = Builder("TURRETFX01")
    x0 = MUZZLE_X * S
    x1 = x0 + 4.2
    y, z, w = (TY + 0.10) * S, GZ * S, 1.0
    quads = [[(x0, y - w, z), (x1, y - w, z), (x1, y + w, z), (x0, y + w, z)],
             [(x0, y, z - w), (x1, y, z - w), (x1, y, z + w), (x0, y, z + w)]]
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for q in quads:
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ animation
def _qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def _qaxis(axis, deg):
    h = math.radians(deg) / 2
    return tuple(a * math.sin(h) for a in axis) + (math.cos(h),)


def append_animation(path, name, pivots, frames=91, rate=30):
    """Appends our own looping animation <name>.<name> to a written W3D file (the INI's Animation = AVSENTRY.AVSENTRY):
    OBJECT01 (radar) one turn per loop about its z axis; HOUSECOLOR03 (whip antenna) sways. The antenna bone's frame
    is turned (its local x is the model's -y, its local z the model's +x): fore-aft sway about local x, sideways
    about local z. Quaternion channels (x, y, z, w), one key per frame; rotation only, on pivots whose base rotation
    is identity, so the base pose is kept."""
    idx = {p["name"].upper(): i for i, p in enumerate(pivots)}
    n = frames - 1
    chans = []
    radar_q = [_qaxis((0, 0, 1), -360.0 * f / n) for f in range(frames)]
    chans.append((idx["OBJECT01"], radar_q))
    sway = []
    for f in range(frames):
        t = 2 * math.pi * f / n
        a = 4.0 * math.sin(2 * t) + 1.5 * math.sin(5 * t + 0.7)
        c = 2.5 * math.sin(3 * t + 1.1)
        sway.append(_qmul(_qaxis((1, 0, 0), a), _qaxis((0, 0, 1), c)))
    chans.append((idx["HOUSECOLOR03"], sway))
    body = w3dwrite._chunk(0x201, struct.pack("<I", 0x40001) + w3dwrite._name(name, 16) + w3dwrite._name(name, 16)
                           + struct.pack("<II", frames, rate))
    for pi, qs in chans:
        data = struct.pack("<6H", 0, frames - 1, 4, 6, pi, 0) + b"".join(struct.pack("<4f", *q) for q in qs)
        body += w3dwrite._chunk(0x202, data)
    with open(path, "ab") as f:
        f.write(w3dwrite._chunk(0x200, body, True))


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
    out_prev = os.path.join(args.out, "preview-ugv")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    tu = Builder("TURRET01")
    turret(tu)
    hc01, hc02, hc04 = housecolor_parts()
    # bake order = ugv_paint's OBJ_* ids
    builders = (ch, running_gear(1), running_gear(-1), tu, gun(), radar(), hc01, hc02, antenna(), hc04)
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR01", -1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=14.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=ugv_paint.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X, idler=list(IDLER),
               sprocket=list(SPROCKET), turret=[TX, TY], radar=[RADAR.x, RADAR.y], deck=DECK, t_z1=T_Z1,
               wheel_r=WHEEL_R, gun_z=GZ)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_UGV": ugv_paint.paint(maps, geo, "new")[0],
        "RM_UGV_D": ugv_paint.paint(maps, geo, "damaged")[0],
        "RM_UGV_D1": ugv_paint.paint(maps, geo, "hulk")[0],
        "RM_UGVHC": ugv_paint.paint(maps, geo, "hc")[0],
        "RM_UGVHC_D": ugv_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_UGVTrack": abrams_paint.track_texture(),
        "RM_UGVTrack_D": abrams_paint.track_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}
    turret_parts = ("TURRET01", "TURRETUP09", "OBJECT01", "HOUSECOLOR01", "HOUSECOLOR03", "HOUSECOLOR04")

    def parts(texture, hc_texture, track_texture, chassis, wheels_r, turret_shift=None):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body"),
             dict(object=by["WHEELSL01"], name="WHEELSL01", bone="WHEELSL01", kind="body"),
             dict(object=wheels_r, name="WHEELSR01", bone="WHEELSR01", kind="body"),
             dict(object=by["TURRET01"], name="TURRET01", bone="TURRET01", kind="body"),
             dict(object=by["TURRETUP09"], name="TURRETUP09", bone="TURRETUP09", kind="body"),
             dict(object=by["OBJECT01"], name="OBJECT01", bone="OBJECT01", kind="body"),
             dict(object=by["HOUSECOLOR01"], name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor"),
             dict(object=by["HOUSECOLOR02"], name="HOUSECOLOR02", bone="HOUSECOLOR02", kind="housecolor"),
             dict(object=by["HOUSECOLOR03"], name="HOUSECOLOR03", bone="HOUSECOLOR03", kind="housecolor"),
             dict(object=by["HOUSECOLOR04"], name="HOUSECOLOR04", bone="TURRET01", kind="housecolor"),
             dict(object=flash, name="TURRETFX01", bone="TURRETFX01", kind="fx"),
             dict(object=by["TREADSL01"], name="TREADSL01", bone="TREADSL01", kind="tread"),
             dict(object=by["TREADSR01"], name="TREADSR01", bone="TREADSR01", kind="tread")]
        for q in p:
            q["texture"] = {"body": texture, "housecolor": hc_texture, "tread": track_texture,
                            "fx": "EXTnkMzl01"}[q["kind"]] + ".tga"
            if turret_shift is not None and (q["name"] in turret_parts or q["name"] == "TURRETFX01"):
                q["transform"] = turret_shift
        return p

    report = []

    def export(fname, model, plist, anim=True):
        path = os.path.join(out_w3d, fname + ".w3d")
        n = rmlib.export_w3d(path, model, orig[model].pivots, plist)
        if anim:
            append_animation(path, model, orig[model].pivots)
        report.append((fname, n))

    # intact, with its looping animation
    export("avsentry", "AVSENTRY", parts("RM_UGV", "RM_UGVHC", "RM_UGVTrack", by["CHASSIS"], by["WHEELSR01"]))
    # damaged: scorched, the front sensor bar and the rear box gone. EA's damaged model has its turret bones 0.66
    # units lower and a little off: the whole mission module moves with TURRET01, so it turns about its own centre
    shift = Matrix.Translation(Vector(dpiv["TURRET01"]["wt"]) - Vector(piv["TURRET01"]["wt"]))
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {G_SENSORBAR, G_REARBOX})
    export("avsentry_d", "AVSENTRY_D",
           parts("RM_UGV_D", "RM_UGVHC_D", "RM_UGVTrack_D", ch_d, by["WHEELSR01"], shift))

    # hulk (also the RUBBLE state; that state hides TURRETUP09): burnt out, the right track thrown with two bogies,
    # the mission module knocked askew on the deck without its sensor head and mast, the gun on the ground beside it,
    # the radar fallen off behind
    def hulk_copy(name, newname, mat=None, drop=None, keep=None):
        c = rmlib.copy_object(by[name], newname)
        if drop:
            rmlib.drop_groups(c, drop)
        if keep:
            keep_groups(c, keep)
        if mat is not None:
            c.matrix_world = mat @ c.matrix_world
        return c

    tp = Vector((TX, TY, T_Z0)) * S
    knock = (Matrix.Translation(tp + Vector((-0.30, -0.10, -0.06)) * S) @ Matrix.Rotation(math.radians(28), 4, "Z")
             @ Matrix.Rotation(math.radians(-9), 4, "X") @ Matrix.Translation(-tp))
    gun_down = (Matrix.Translation(Vector((0.4, 1.75, 0.08)) * S) @ Matrix.Rotation(math.radians(-70), 4, "Z")
                @ Matrix.Rotation(math.radians(12), 4, "X") @ Matrix.Translation(-Vector((TX + 0.6, TY + 0.1, GZ)) * S))
    rad_c = Vector((RADAR.x, RADAR.y, 2.25)) * S
    radar_down = (Matrix.Translation(Vector((-2.05, -0.95, 0.12)) * S) @ Matrix.Rotation(math.radians(80), 4, "Y")
                  @ Matrix.Rotation(math.radians(35), 4, "Z") @ Matrix.Translation(-rad_c))
    hulk = [
        (hulk_copy("CHASSIS", "CHASSIS_H", drop={G_PLATE_R, G_SENSORBAR, G_REARBOX}), "CHASSIS", "body"),
        (by["WHEELSL01"], "WHEELSL01", "body"),
        (hulk_copy("WHEELSR01", "WHEELSR_H", drop={G_BOGIE[1], G_BOGIE[2]}), "WHEELSR01", "body"),
        (hulk_copy("TREADSL01", "TRACKL_H"), "TRACKL", "track"),
        (hulk_copy("TURRET01", "TURRET_H", knock, drop={G_EO, G_MAST, G_ANTMOUNT}), "TURRET01", "body"),
        (hulk_copy("TURRETUP09", "GUN_H", gun_down), "TURRETUP09", "body"),
        (hulk_copy("OBJECT01", "RADAR_H", radar_down), "OBJECT01", "body"),
        (hulk_copy("HOUSECOLOR02", "HC02_H", drop={G_PLATE_R}), "HOUSECOLOR02", "housecolor"),
        (hulk_copy("HOUSECOLOR01", "HC01_H", knock), "HOUSECOLOR01", "housecolor"),
    ]
    tex_h = {"body": "RM_UGV_D1", "track": "RM_UGVTrack_D", "housecolor": "RM_UGVHC_D"}
    export("avsentry_d1", "AVSENTRY_D1",
           [dict(object=o, name=n, bone="ROOTTRANSFORM", kind="housecolor" if k == "housecolor" else "body",
                 texture=tex_h[k] + ".tga") for o, n, k in hulk], anim=False)

    # debris (OCL_AmericaVehicleSentryDroneDie): one mesh each, no bones, model origin at the piece's centre
    def debris(fname, model, objs):
        md = dict(verts=[], normals=[], uvs=[], tris=[])
        pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        ctr = Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])
        for o in objs:
            d = rmlib.mesh_data(o, Matrix.Translation(-ctr))
            base = len(md["verts"])
            for k in ("verts", "normals", "uvs"):
                md[k] += d[k]
            md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
        md.update(name=model, bone="", kind="body", texture="RM_UGV_D1.tga")
        n = w3dwrite.write(os.path.join(out_w3d, fname + ".w3d"), model, [], [md])
        report.append((fname, n))

    debris("avsentry_d2", "AVSENTRY_D2", [hulk_copy("TURRET01", "EO_DEB", keep={G_EO})])
    debris("avsentry_d3", "AVSENTRY_D3", [hulk_copy("TURRETUP09", "GUN_DEB")])
    debris("avsentry_d4", "AVSENTRY_D4", [hulk_copy("WHEELSR01", "BOGIE_DEB", keep={G_BOGIE[1]})])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-ugv.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "ugv.blend"))


main()
