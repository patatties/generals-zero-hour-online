"""Type 96B main battle tank (ZTZ-96B) for the realism mod: replaces the look of the China Battlemaster (model
NVBtMstr in Zero Hour) and the Nuke general's Battlemaster (NVBtMstrNG).

    blender -b --factory-startup --python battlemaster.py -- --orig <dir with nvbtmstr*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvbtmstr.w3d, nvbtmstr_d.w3d (REALLYDAMAGED and RUBBLE), nvbtmstr_d1.w3d (the hulk
ChinaVehicleBattleMasterDeadHull), nvbtmstr_d2.w3d (turret debris) and nvbtmstr_d3.w3d (barrel debris; both thrown by
OCL_ChinaTankBattleMasterDebris), nvbtmstrng.w3d and nvbtmstrng_d.w3d (the Nuke general's), textures
<out>/Art/Textures/RM_Type96B*.dds, <out>/build-report-battlemaster.txt and previews (texture PNGs, bake.npz,
battlemaster.blend) in <out>/preview-battlemaster. The W3D files keep the original names and bones (read from --orig
at build time and written back unchanged), so turret, recoil, muzzle flash, smoke, tread dust and the flag work as
before. Visual only: no INI changes.

What the INI does with the model (ChinaTankBattleMaster, Tank_, CINE_ and Nuke_ with NVBtMstrNG): W3DTankDraw,
Turret = TURRET01, recoil bone BARREL01, fire FX / launch at MUZZLE01, muzzle flash sub-object MUZZLEFX01. EA's model
has 17 bones: CHASSIS, TURRET01, BARREL01 (child of the turret), HOUSECOLOR02 (on the barrel, rotated), MUZZLE01,
MUZZLEFX01, HOUSECOLOR03 (turret), HOUSECOLOR01 (chassis), SMOKE01-05, TREADFX01/02, FLAG. No tread meshes in EA's
model; ours has TREADSL01 / TREADSR01 on CHASSIS (W3DTankDraw scrolls meshes named TREADS*). _D has the same bones;
_D1 (hulk) CHASSIS + SMOKE01-03; _D2 one bone TURRET01 at the origin (the OCL throws it from the turret bone's
place, X 2.506 Z 7.044); _D3 one bone BARREL01 at the origin, turned like the barrel's HOUSECOLOR02 (thrown from the
barrel bone's place, X 7.366 Z 9.024). So the debris meshes are the turret and the gun at their own places relative
to those bones.

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
Type 96B: hull 6.9 m, 3.7 m over the skirts (real 3.5: chunkier), six road wheels, rear sprocket, 125 mm gun.
S = 4.5 game units per metre (the owner's scale rule S = 4.57 * (D/7)^-0.3 gives 4.57 for the 7.0 m hull; 4.5 is
-1.5 %, so the gun axis on the fixed muzzle bone sits at 2.01 m and the turret keeps a sensible height). The hull is
31.5 units long (EA's chassis 26.4: ours is longer, mostly at the rear), 16.7 wide over the skirts (EA's 16.5). The
turret centre on TURRET01 is 2.75 m behind the nose (the T-72 family's place). Compromise: the muzzle bone is then
only 4.93 m ahead of the turret centre (real about 5.6 m), so the 125 mm gun is about 0.6 m short and overhangs the
nose by 2.2 m (real about 3.0). Hull deck 1.50 m, turret roof 2.32 m (real 2.3). The gun axis is level at the muzzle
bone's height (no turret pitch in the INI).

The Nuke general's Battlemaster (EA's has a bigger, ribbed barrel and a pipe loop over the turret): the same tank with
an "isotope" power pack on the turret rear (a canister with radiation trefoils and hazard bands), coolant pipes
arching over the turret roof to it, and a heavier gun with heat-sink fins and a muzzle brake; trefoils instead of the
unit number on the turret bins (own texture RM_Type96BNG).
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
import battlemaster_paint as bp  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import style  # noqa: E402
import w3d  # noqa: E402
import dds  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.5                     # game units per metre (the scale rule's 4.57 for a 7.0 m hull, -1.5 %: see the docstring)
TREAD_U_PER_UNIT = 0.262    # tread texture repeats per game unit (the Abrams' / EA's ratio)

NAMES = ("NVBTMSTR", "NVBTMSTR_D", "NVBTMSTR_D1", "NVBTMSTR_D2", "NVBTMSTR_D3", "NVBTMSTRNG", "NVBTMSTRNG_D")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVBTMSTR"].pivots}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


TP = bone_m("TURRET01")
TX = TP.x                      # turret centre (m)
MZ = bone_m("MUZZLE01")
MUZZLE_X = MZ.x                # muzzle face (m)
GZ = MZ.z                      # gun axis height (m)
BARREL_W = Vector(piv["BARREL01"]["wt"])
TURRET_W = Vector(piv["TURRET01"]["wt"])
M = Matrix.Scale(S, 4)

# face groups (variants drop some)
G_SKIRT_L = (10, 11, 12, 13, 14, 15)     # left skirt: front section, then five panels
G_SKIRT_R = (20, 21, 22, 23, 24, 25)
G_DRUM_L, G_DRUM_R = 30, 31
G_ERA_L, G_ERA_R = 32, 33
G_BOX_L, G_BOX_R = 34, 35
G_LIGHTS = 36
G_BIN_L, G_BIN_R = 40, 41
G_HMG, G_SMOKE_L, G_SMOKE_R, G_ANT = 42, 43, 44, 45
G_BASKET = 46
G_CANISTER, G_PIPES = 50, 51

# ============================================================================================ hull
DECK = 1.50
NOSE, TAIL = 3.31, -3.69
SPON_Z = 1.10                 # sponson bottom (over the tracks)
HULL_Y = 1.72                 # hull / sponson half width
SK_Y0, SK_Y1 = 1.72, 1.85     # skirt plates
GLACIS = ((NOSE, 1.04), (1.85, DECK))
SKIRT_X = [2.22 - 1.144 * k for k in range(6)]   # skirt panel ends (front section ahead of the first)


def glacis_point(t, y, off=0.0):
    """Point on the glacis at fraction t from the nose (0) to its top (1), off metres out along its normal."""
    (x0, z0), (x1, z1) = GLACIS
    dx, dz = x1 - x0, z1 - z0
    l = math.hypot(dx, dz)
    nx, nz = -dz / l, dx / l
    if nz < 0:
        nx, nz = -nx, -nz
    return (x0 + dx * t + nx * off, y, z0 + dz * t + nz * off)


def hull(b):
    # upper hull with the sponsons over the tracks: long glacis, flat deck, slightly raked rear plate
    b.prism_y([(TAIL + 0.02, SPON_Z), (NOSE, SPON_Z), GLACIS[0], GLACIS[1], (TAIL + 0.08, DECK), (TAIL, DECK - 0.12)],
              -HULL_Y, HULL_Y)
    # lower hull between the tracks, the lower front plate, belly 0.45 m up
    b.prism_y([(TAIL + 0.06, SPON_Z + 0.02), (TAIL + 0.06, 0.62), (TAIL + 0.30, 0.45), (2.90, 0.45),
               (NOSE - 0.02, SPON_Z + 0.02)], -1.12, 1.12)
    # turret ring collar
    b.cyl((TX, 0, DECK - 0.01), (TX, 0, DECK + 0.06), 1.20, seg=20)
    # glacis ERA: two rows of oversized blocks (FY-4 style), the driver's place free in the middle
    sl = math.atan2(GLACIS[1][1] - GLACIS[0][1], GLACIS[0][0] - GLACIS[1][0])
    for t in (0.24, 0.66):
        for y in (0.42, 0.88, 1.34):
            for s in (1, -1):
                b.group = G_ERA_L if s > 0 else G_ERA_R
                c = glacis_point(t, s * y, 0.065)
                b.box(c, (0.50, 0.40, 0.13), rot_y=sl)
    b.group = 0
    # driver's hatch and periscopes behind the glacis
    b.cyl((1.72, 0.0, DECK - 0.01), (1.72, 0.0, DECK + 0.07), 0.32, seg=12)
    b.cyl((1.72, 0.0, DECK + 0.07), (1.72, 0.0, DECK + 0.10), 0.24, seg=10, paint=PAINT_METAL)
    for dy in (-0.20, 0.0, 0.20):
        b.box((2.06, dy, DECK - 0.02), (0.08, 0.14, 0.08), PAINT_GLASS)
    # headlights with guards on the front corners of the glacis, tow hooks on the lower plate
    b.group = G_LIGHTS
    for s in (1, -1):
        c = glacis_point(0.18, s * 1.56, 0.08)
        b.box(c, (0.18, 0.22, 0.14), PAINT_LIGHT, rot_y=sl)
        c = glacis_point(0.18, s * 1.56, 0.12)
        b.box((c[0] + 0.06, c[1], c[2] + 0.06), (0.05, 0.30, 0.18), PAINT_METAL)
    b.group = 0
    for s in (1, -1):
        b.box((NOSE - 0.23, s * 0.80, 0.70), (0.16, 0.14, 0.16), PAINT_METAL)
        b.box((TAIL - 0.02, s * 0.85, 0.75), (0.14, 0.14, 0.16), PAINT_METAL)
        # front mud guards (the skirts' noses)
        b.box((NOSE + 0.02, s * 1.45, 1.07), (0.14, 0.56, 0.06))
    # engine deck: two big grilles, a transverse louvre at the rear, rear corner stowage boxes
    for s in (1, -1):
        b.box((-2.15, s * 0.58, DECK + 0.02), (1.40, 0.92, 0.04), PAINT_GRILLE)
        b.group = G_BOX_L if s > 0 else G_BOX_R
        b.box((-3.05, s * 1.38, DECK + 0.13), (0.78, 0.56, 0.26))
        b.box((-3.05, s * 1.38, DECK + 0.265), (0.60, 0.40, 0.012), PAINT_METAL)
        b.group = 0
    b.box((-3.20, 0.0, DECK + 0.015), (0.40, 1.60, 0.03), PAINT_GRILLE)
    # exhaust on the left sponson side at the rear (the T-72 family's)
    b.box((-2.55, HULL_Y + 0.03, 1.36), (0.64, 0.06, 0.28))
    b.box((-2.55, HULL_Y + 0.065, 1.36), (0.52, 0.012, 0.20), PAINT_GRILLE)
    # rear plate: grille, tail lights, the two external fuel drums on their brackets
    b.box((TAIL - 0.005, 0.0, 1.26), (0.03, 1.20, 0.26), PAINT_GRILLE)
    for s in (1, -1):
        b.box((TAIL - 0.02, s * 1.45, 1.34), (0.05, 0.16, 0.10), PAINT_LIGHT)
        b.group = G_DRUM_L if s > 0 else G_DRUM_R
        b.cyl((TAIL - 0.36, s * 0.10, 1.12), (TAIL - 0.36, s * 1.10, 1.12), 0.30, seg=14)
        for yy in (0.30, 0.90):
            b.cyl((TAIL - 0.36, s * yy - 0.03, 1.12), (TAIL - 0.36, s * yy + 0.03, 1.12), 0.315, seg=14,
                  paint=PAINT_METAL)
        b.box((TAIL - 0.10, s * 0.60, 0.86), (0.24, 0.80, 0.05), PAINT_METAL)
        b.group = 0
    # hull antenna base and a towing cable along the left sponson top edge
    b.tube([(-3.1, 1.60, DECK + 0.03), (-1.3, 1.62, DECK + 0.03)], 0.035)


def skirts(b):
    """Armoured side skirts: a heavy front section and five panels per side (face groups G_SKIRT_*)."""
    xs = SKIRT_X
    for s in (1, -1):
        ya, yb = sorted((s * SK_Y0, s * SK_Y1))
        grp = G_SKIRT_L if s > 0 else G_SKIRT_R
        b.group = grp[0]
        b.prism_y([(SKIRT_X[0] + 0.02, 0.62), (2.95, 0.62), (NOSE - 0.02, 0.96), (NOSE - 0.02, 1.22), (SKIRT_X[0] + 0.02, 1.22)], ya, yb)
        for k in range(5):
            b.group = grp[k + 1]
            xa, xb = xs[k + 1] + 0.015, xs[k] - 0.015
            if k == 4:
                b.prism_y([(xa, 0.86), (xa + 0.30, 0.64), (xb, 0.64), (xb, 1.22), (xa, 1.22)], ya, yb)
            else:
                b.prism_y([(xa, 0.64), (xb, 0.64), (xb, 1.22), (xa, 1.22)], ya, yb)
            # bolt strip at the bottom
            yo = s * (SK_Y1 + 0.008)
            y0, y1 = sorted((s * SK_Y1, yo))
            b.box(((xa + xb) / 2, (y0 + y1) / 2, 0.70), (xb - xa - 0.10, abs(y1 - y0) + 0.004, 0.05), PAINT_METAL)
        b.group = 0


ROAD_X = [2.25, 1.28, 0.31, -0.66, -1.63, -2.60]
WHEEL_R = 0.40
TRACK_T = 0.08
WHEEL_Z = TRACK_T + WHEEL_R
IDLER = (2.96, 0.68, 0.30)
SPROCKET = (-3.35, 0.72, 0.32)
TRK_Y0, TRK_Y1 = 1.14, 1.70


def running_gear():
    b = Builder("WHEELS")
    for s in (1, -1):
        yo, yi = s * 1.66, s * 1.18
        ya, yb = sorted((yi, yo))
        for x in ROAD_X:
            b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.07, WHEEL_R, ya, yb, seg=12, paint=PAINT_RUBBER)
            b.cyl((x, yo - s * 0.03, WHEEL_Z), (x, yo + s * 0.005, WHEEL_Z), WHEEL_R - 0.07, seg=10)
            b.cyl((x, yo, WHEEL_Z), (x, yo + s * 0.06, WHEEL_Z), 0.12, seg=8, paint=PAINT_METAL)
            b.box((x - 0.20, s * 1.10, WHEEL_Z + 0.12), (0.44, 0.10, 0.12), PAINT_METAL)
        ix, iz, ir = IDLER
        b.ring_tube((ix, iz), ir - 0.07, ir, ya, yb, seg=12, paint=PAINT_RUBBER)
        b.cyl((ix, yo - s * 0.03, iz), (ix, yo + s * 0.005, iz), ir - 0.07, seg=12)
        b.cyl((ix, yo, iz), (ix, yo + s * 0.05, iz), 0.10, seg=6, paint=PAINT_METAL)
        sx, sz, sr = SPROCKET
        for y0, y1 in ((s * 1.58, s * 1.67), (s * 1.17, s * 1.26)):
            a, c = sorted((y0, y1))
            b.star_y((sx, sz), sr + 0.04, sr - 0.04, 12, a, c, PAINT_METAL)
        a, c = sorted((s * 1.22, s * 1.62))
        b.cyl((sx, a, sz), (sx, c, sz), 0.20, seg=10, paint=PAINT_METAL)
        b.cyl((sx, yo, sz), (sx, yo + s * 0.08, sz), 0.14, seg=8, paint=PAINT_METAL)
    return b


def track_path():
    """Outer surface of the track loop (x, z), clockwise seen from +y, starting under the front road wheel."""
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
T_Z0, T_Z1 = DECK + 0.02, 2.32
# plan outlines relative to the turret centre (front centre -> left -> rear centre): the gun opening between the
# two arrowhead add-on armour wedges of the 96B, straight sides, a bustle
_LOW = [(1.36, 0.0), (1.36, 0.44), (2.06, 0.54), (0.76, 1.62), (-1.36, 1.62), (-1.96, 1.30), (-2.06, 0.0)]
_TOP = [(1.30, 0.0), (1.30, 0.42), (1.86, 0.52), (0.70, 1.45), (-1.30, 1.48), (-1.88, 1.18), (-1.96, 0.0)]
T_LOW = outline([(x + TX, y) for x, y in _LOW])
T_TOP = outline([(x + TX, y) for x, y in _TOP])
LEAN = (1.62 - 1.48) / (T_Z1 - T_Z0)    # the turret sides lean in this much per metre of height


def turret(b):
    b.plan_z(T_LOW, T_Z0, T_TOP, T_Z1)
    # gun mantlet between the wedges
    b.box((TX + 1.42, 0.0, GZ), (0.34, 0.84, 0.64))
    b.box((TX + 1.62, 0.0, GZ), (0.10, 0.46, 0.44), PAINT_METAL)
    b.box((TX + 1.60, 0.30, GZ + 0.14), (0.08, 0.08, 0.08), PAINT_BLACK)        # coax MG port
    # gunner's sight doghouse (left front) with its window, laser warning sensors on the wedges
    b.box((TX + 0.62, 0.78, T_Z1 + 0.16), (0.52, 0.42, 0.32))
    b.box((TX + 0.885, 0.78, T_Z1 + 0.19), (0.012, 0.30, 0.16), PAINT_GLASS)
    for s in (1, -1):
        b.box((TX + 1.12, s * 0.92, T_Z1 + 0.04), (0.12, 0.12, 0.08), PAINT_METAL)
    # commander's cupola (right) with periscopes, the panoramic sight in front of it, the gunner's hatch (left)
    cx, cy = TX - 0.50, -0.66
    b.cyl((cx, cy, T_Z1 - 0.01), (cx, cy, T_Z1 + 0.12), 0.44, seg=16)
    b.cyl((cx, cy, T_Z1 + 0.12), (cx, cy, T_Z1 + 0.17), 0.35, seg=14, paint=PAINT_METAL)
    for a in range(5):
        ang = math.radians(-20 + 50 * a)
        b.box((cx + 0.42 * math.cos(ang), cy + 0.42 * math.sin(ang), T_Z1 + 0.10), (0.08, 0.14, 0.08), PAINT_GLASS,
              rot_z=ang)
    px, py = TX + 0.18, -1.02
    b.cyl((px, py, T_Z1 - 0.01), (px, py, T_Z1 + 0.20), 0.14, seg=10)
    b.box((px, py, T_Z1 + 0.34), (0.36, 0.32, 0.28))
    b.box((px + 0.185, py, T_Z1 + 0.34), (0.012, 0.22, 0.16), PAINT_GLASS)
    b.box((px - 0.05, py, T_Z1 + 0.495), (0.26, 0.24, 0.03), PAINT_METAL)
    b.cyl((TX - 0.45, 0.66, T_Z1 - 0.01), (TX - 0.45, 0.66, T_Z1 + 0.09), 0.34, seg=12)
    b.box((TX - 0.45, 0.66, T_Z1 + 0.11), (0.10, 0.50, 0.05), PAINT_METAL)
    # QJC-88 12.7 mm machine gun on the cupola
    b.group = G_HMG
    b.cyl((cx + 0.10, cy, T_Z1 + 0.17), (cx + 0.10, cy, T_Z1 + 0.42), 0.04, seg=6, paint=PAINT_METAL)
    b.box((cx + 0.18, cy, T_Z1 + 0.48), (0.56, 0.14, 0.15), PAINT_METAL)
    b.cyl((cx + 0.44, cy, T_Z1 + 0.49), (cx + 1.45, cy, T_Z1 + 0.49), 0.032, seg=6, paint=PAINT_METAL)
    b.cyl((cx + 1.36, cy, T_Z1 + 0.49), (cx + 1.48, cy, T_Z1 + 0.49), 0.048, seg=6, paint=PAINT_METAL)
    b.box((cx + 0.12, cy + 0.17, T_Z1 + 0.44), (0.30, 0.16, 0.20))           # ammo box
    b.box((cx + 0.30, cy, T_Z1 + 0.62), (0.08, 0.30, 0.18))                   # gun shield
    b.group = 0
    # smoke grenade launchers: a bank of four on each wedge, pointing forward and up
    for s in (1, -1):
        b.group = G_SMOKE_L if s > 0 else G_SMOKE_R
        b.box((TX + 0.95, s * 1.18, T_Z1 + 0.04), (0.34, 0.40, 0.08), PAINT_METAL, rot_z=s * 0.5)
        for k in range(4):
            x0, y0 = TX + 0.82 + 0.08 * k, s * (1.36 - 0.11 * k)
            b.cyl((x0, y0, T_Z1 + 0.06), (x0 + 0.16, y0 + s * 0.07, T_Z1 + 0.20), 0.055, seg=6, paint=PAINT_METAL)
    # side stowage bins at the rear of the turret sides (the unit number goes on them)
    for s in (1, -1):
        b.group = G_BIN_L if s > 0 else G_BIN_R
        b.box((TX - 1.08, s * 1.70, 2.00), (1.30, 0.38, 0.40))
        b.box((TX - 1.08, s * 1.70, 2.205), (1.20, 0.30, 0.012), PAINT_METAL)
        for xx in (TX - 0.60, TX - 1.56):
            b.box((xx, s * 1.895, 2.00), (0.08, 0.012, 0.30), PAINT_METAL)
    b.group = 0
    # wind sensor and the two whip antennas
    b.group = G_ANT
    b.cyl((TX - 0.15, 0.0, T_Z1), (TX - 0.15, 0.0, T_Z1 + 0.40), 0.025, seg=6, paint=PAINT_METAL)
    b.box((TX - 0.15, 0.0, T_Z1 + 0.42), (0.10, 0.10, 0.05), PAINT_METAL)
    for s in (1, -1):
        b.cyl((TX - 1.72, s * 1.08, T_Z1), (TX - 1.72, s * 1.08, T_Z1 + 0.18), 0.06, seg=6, paint=PAINT_METAL)
        b.cyl((TX - 1.72, s * 1.08, T_Z1 + 0.18), (TX - 1.80, s * 1.08, T_Z1 + 1.50), 0.012, seg=4,
              paint=PAINT_BLACK)
    b.group = 0
    # rear stowage basket (its contents are the tarp, team colour: HOUSECOLOR03)
    b.group = G_BASKET
    rack = [(TX - 1.92, 1.22), (TX - 2.70, 1.22), (TX - 2.70, -1.22), (TX - 1.92, -1.22)]
    for z in (1.78, 2.26):
        b.tube([(x, y, z) for x, y in rack], 0.028)
    for x, y in rack[1:3] + [(TX - 2.70, 0.6), (TX - 2.70, 0.0), (TX - 2.70, -0.6), (TX - 2.31, 1.22),
                             (TX - 2.31, -1.22)]:
        b.cyl((x, y, 1.78), (x, y, 2.26), 0.028, seg=6, paint=PAINT_METAL)
    b.box((TX - 2.31, 0.0, 1.77), (0.80, 2.44, 0.04), PAINT_METAL)
    b.group = 0


def gun(ng=False):
    """The 125 mm gun on BARREL01: thermal sleeve in sections with clamp collars, an oversized fume extractor, the
    muzzle reference sensor. The last 0.8 m (the muzzle end) is the team-colour sleeve HOUSECOLOR02 (gun_hc).
    NG: thicker, a heat-sink fin pack in front of the fume extractor and a muzzle brake."""
    b = Builder("BARREL_NG" if ng else "BARREL01")
    z = GZ
    k = 1.25 if ng else 1.0
    m = MUZZLE_X
    fe = TX + 3.05                       # fume extractor start
    segs = [(TX + 1.62, TX + 2.30, 0.19), (TX + 2.30, TX + 2.36, 0.205), (TX + 2.36, fe - 0.18, 0.150),
            (fe - 0.18, fe - 0.12, 0.165), (fe - 0.12, fe, 0.150), (fe, fe + 0.62, 0.215), (fe + 0.62, fe + 0.69, 0.165),
            (fe + 0.69, m - 0.80, 0.135)]
    for x0, x1, r in segs:
        b.cyl((x0, 0, z), (x1, 0, z), r * k, seg=12)
    if ng:
        for i in range(4):
            x = fe + 0.74 + 0.09 * i
            b.cyl((x, 0, z), (x + 0.05, 0, z), 0.25, seg=12, paint=PAINT_METAL)
        # muzzle brake: a block with two side ports
        b.cyl((m - 0.40, 0, z), (m, 0, z), 0.20, seg=14)
        for s in (1, -1):
            b.box((m - 0.20, s * 0.17, z), (0.18, 0.10, 0.20), PAINT_BLACK)
        b.cyl((m - 0.02, 0, z), (m + 0.002, 0, z), 0.075, seg=10, paint=PAINT_BLACK)
    else:
        b.cyl((m - 0.02, 0, z), (m + 0.002, 0, z), 0.075, seg=10, paint=PAINT_BLACK)
        # muzzle reference sensor just behind the team-colour sleeve
        b.box((m - 0.92, 0, z + 0.175), (0.18, 0.09, 0.08), PAINT_METAL)
    return b


def gun_hc(ng=False):
    b = Builder("HC02_NG" if ng else "HOUSECOLOR02")
    m = MUZZLE_X
    if ng:
        b.cyl((m - 0.80, 0, GZ), (m - 0.40, 0, GZ), 0.185, seg=14)
    else:
        b.cyl((m - 0.80, 0, GZ), (m, 0, GZ), 0.152, seg=14)
    return b


def ng_pack():
    """The Nuke general's power pack on the turret rear: a big canister across the back of the basket on cradles,
    and two coolant pipes arching over the turret roof from the wedges to it (EA's NG has such a loop)."""
    b = Builder("REACTOR")
    xc, zc = TX - 3.02, 2.02
    b.group = G_CANISTER
    b.cyl((xc, -1.05, zc), (xc, 1.05, zc), 0.36, seg=14)
    for s in (1, -1):
        b.cyl((xc, s * 1.05, zc), (xc, s * 1.12, zc), 0.30, seg=14, paint=PAINT_METAL)
        b.box((xc + 0.22, s * 0.70, 1.80), (0.50, 0.12, 0.30), PAINT_METAL)
    b.cyl((xc, 0, zc + 0.34), (xc, 0, zc + 0.48), 0.12, seg=10, paint=PAINT_METAL)
    b.group = G_PIPES
    for s in (1, -1):
        path = [(TX + 0.45, s * 1.40, T_Z1 - 0.10), (TX + 0.10, s * 1.32, T_Z1 + 0.42), (TX - 1.00, s * 1.25, T_Z1 + 0.62),
                (TX - 2.20, s * 1.10, T_Z1 + 0.50), (xc + 0.05, s * 0.55, zc + 0.30)]
        b.tube(path, 0.07, seg=6)
    b.group = 0
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """HOUSECOLOR01 (chassis): a stripe along the five skirt panels on both sides (the heavy front section keeps the
    red star). HOUSECOLOR03 (on the turret's bone): a band along both turret sides under the bins, an air
    identification panel on the roof behind the cupola and the tarp in the stowage basket."""
    hc01 = Builder("HOUSECOLOR01")
    xs = SKIRT_X
    for k in range(5):
        style.hc_board(hc01, xs[k + 1] + 0.05, xs[k] - 0.05, 0.92, 1.18, SK_Y1, t=0.015,
                       group=lambda s, k=k: (G_SKIRT_L if s > 0 else G_SKIRT_R)[k + 1])
    hc03 = Builder("HOUSECOLOR03")
    z0, z1 = T_Z0 + 0.03, T_Z0 + 0.25
    style.hc_board(hc03, TX - 1.30, TX + 0.70, z0, z1, 1.62 - LEAN * (z0 - T_Z0), t=0.015, lean=LEAN)
    hc03.box((TX - 1.40, 0.0, T_Z1 + 0.008), (0.70, 1.70, 0.014), PAINT_TARP)
    hc03.plan_z(outline([(TX - 1.98, 0), (TX - 1.98, 1.14), (TX - 2.64, 1.14), (TX - 2.64, 0)]), 1.79,
                outline([(TX - 2.02, 0), (TX - 2.02, 1.08), (TX - 2.60, 1.08), (TX - 2.60, 0)]), 2.16, PAINT_TARP)
    for y in (-0.72, 0.0, 0.72):
        hc03.cyl((TX - 2.31, y - 0.30, 2.22), (TX - 2.31, y + 0.30, 2.22), 0.09, seg=8, paint=PAINT_TARP)
    return hc01, hc03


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
    out_prev = os.path.join(args.out, "preview-battlemaster")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    skirts(ch)
    tu = Builder("TURRET01")
    turret(tu)
    hc01, hc03 = housecolor_parts()
    # bake order = battlemaster_paint's OBJ_* ids
    builders = (ch, running_gear(), tu, gun(), hc01, gun_hc(), hc03, ng_pack(), gun(True), gun_hc(True))
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR01", -1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=14.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=bp.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X, idler=list(IDLER),
               wheel_r=WHEEL_R, tx=TX, deck=DECK, t_z1=T_Z1, gz=GZ, muzzle_x=MUZZLE_X, nose=NOSE, tail=TAIL,
               glacis=[list(GLACIS[0]), list(GLACIS[1])])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Type96B": bp.paint(maps, geo, "new")[0],
        "RM_Type96B_D": bp.paint(maps, geo, "damaged")[0],
        "RM_Type96B_D1": bp.paint(maps, geo, "hulk")[0],
        "RM_Type96BHC": bp.paint(maps, geo, "hc")[0],
        "RM_Type96BHC_D": bp.paint(maps, geo, "hc_damaged")[0],
        "RM_Type96BNG": bp.paint(maps, geo, "new", ng=True)[0],
        "RM_Type96BNG_D": bp.paint(maps, geo, "damaged", ng=True)[0],
        "RM_Type96BTrack": abrams_paint.track_texture(),
        "RM_Type96BTrack_D": abrams_paint.track_texture(damaged=True),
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

    export("nvbtmstr", parts("RM_Type96B", "RM_Type96BHC", "RM_Type96BTrack", by["CHASSIS"], by["TURRET01"],
                             by["HOUSECOLOR01"]))
    export("nvbtmstrng", parts("RM_Type96BNG", "RM_Type96BHC", "RM_Type96BTrack", by["CHASSIS"], by["TURRET01"],
                               by["HOUSECOLOR01"], ng=True))
    # damaged: scorched, two skirt panels, a fuel drum, the right glacis ERA, the right deck box, the machine gun,
    # the right smoke launchers and the antennas gone
    drop_ch = {G_SKIRT_L[3], G_SKIRT_R[4], G_DRUM_R, G_ERA_R, G_BOX_R}
    ch_d = variant("CHASSIS", "CHASSIS_D", drop_ch)
    hc_d = variant("HOUSECOLOR01", "HC01_D", drop_ch)
    tu_d = variant("TURRET01", "TURRET_D", {G_HMG, G_SMOKE_R, G_ANT})
    export("nvbtmstr_d", parts("RM_Type96B_D", "RM_Type96BHC_D", "RM_Type96BTrack_D", ch_d, tu_d, hc_d))
    export("nvbtmstrng_d", parts("RM_Type96BNG_D", "RM_Type96BHC_D", "RM_Type96BTrack_D", ch_d, tu_d, hc_d, ng=True))
    # hulk: the burnt hull, the turret is gone (it flies as _D2); more skirt panels, both drums, ERA, boxes and the
    # lights gone; the tracks as plain meshes
    ch_h = variant("CHASSIS", "CHASSIS_H", {G_SKIRT_L[2], G_SKIRT_L[3], G_SKIRT_R[1], G_SKIRT_R[4], G_SKIRT_R[5],
                                            G_DRUM_L, G_DRUM_R, G_ERA_L, G_ERA_R, G_BOX_L, G_BOX_R, G_LIGHTS})
    tex_h = "RM_Type96B_D1.tga"
    export("nvbtmstr_d1", [dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture=tex_h),
                           dict(object=by["WHEELS"], name="WHEELS", bone="CHASSIS", kind="body", texture=tex_h),
                           dict(object=by["TREADSL01"], name="TRACKL", bone="CHASSIS", kind="body",
                                texture="RM_Type96BTrack_D.tga"),
                           dict(object=by["TREADSR01"], name="TRACKR", bone="CHASSIS", kind="body",
                                texture="RM_Type96BTrack_D.tga")])
    # debris: the turret (with its band, panel and tarp, burnt) at the turret bone, the gun at the barrel bone
    tu_deb = variant("TURRET01", "TURRET_DEB", {G_HMG, G_ANT})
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
    with open(os.path.join(args.out, "build-report-battlemaster.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "battlemaster.blend"))


main()
