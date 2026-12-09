"""Leopard 2A6 for the realism mod: replaces the look of the USA Crusader (model AVLeopard in Zero Hour).

    blender -b --factory-startup --python leopard2.py -- --orig <dir with avleopard*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avleopard.w3d, avleopard_d.w3d (damaged), avleopard_d1.w3d (hulk), avleopard_d2.w3d
(turret debris), avleopard_d3.w3d (barrel debris), <out>/Art/Textures/RM_Leopard2*.dds, <out>/build-report-leopard2.txt
and previews (texture PNGs, bake.npz, leopard2.blend) in <out>/preview-leopard2. The W3D files keep the original
names and bones (read from --orig at build time and written back unchanged), so the game's turret, recoil, muzzle
flash, smoke, tread and damage effects work as before. Visual only: no INI changes. (The Abrams, abrams.py, is on
the Paladin.)

Built in metres (x forward, y left, z up, origin = turret ring centre on the hull roof) after the Leopard 2A6:
    hull 7.72 m, 10.97 m overall with the gun forward, 3.75 m over the skirts, 3.0 m to the top of the PERI.
Scale: the muzzle bone (TURRETMS01, 28.45 game units ahead of the turret pivot) is fixed. On the real tank the
turret ring centre is about 3.55 m behind the hull nose and the L/55 muzzle 3.25 m ahead of it, so 6.85 m ahead of
the ring. S = 4.15 game units per metre puts our muzzle exactly on the bone with the gun at its real length (the
Abrams at S = 4.4 needed a gun 0.6 m too long). The hull is then 32.0 game units long (Crusader about 29, the
Abrams 35), 15.6 wide over the skirts; the ring sits 1.77 m above the ground, the gun axis 0.57 m above the ring.

Parts: boxy welded hull with the shallow upper glacis and the steep lower nose plate, flat engine deck with the two
intake grilles and the exhaust grille across the rear, driver's hatch front right; 7 road wheels a side with the
front idler, rear drive sprocket and 4 return rollers; the heavy 2A5/2A6 front skirt sections and four light rear
panels a side with the scalloped lower edge. The 2A4 turret box (steep flat sides, long bustle) with the 2A5/2A6
arrowhead add-on armour on the front, the pointed mantlet, the EMES 15 gunner's sight right front, the commander's
PERI R17 on its pedestal in front of the commander's cupola, the loader's hatch with MG3, two banks of 8 smoke
dischargers on the sides, stowage bins on the bustle sides and the big rear stowage box; the 120 mm L/55 with its
thermal sleeve sections, the fume extractor and the muzzle reference sensor.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import leopard2_paint  # noqa: E402
import style  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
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

S = 4.15                    # game units per metre (see the docstring)
TREAD_U_PER_UNIT = 0.262    # tread texture repeats per game unit, as the original (scroll speed matches)

orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in
        ("AVLEOPARD", "AVLEOPARD_D", "AVLEOPARD_D1", "AVLEOPARD_D2", "AVLEOPARD_D3")}
piv = {p["name"]: p for p in orig["AVLEOPARD"].pivots}
TURRET_PIVOT = Vector(piv["TURRET"]["wt"])
MUZZLE_X = piv["TURRETMS01"]["t"][0] / S          # barrel bone is at the turret pivot
GUN_Z = piv["TURRETMS01"]["t"][2] / S
G = -TURRET_PIVOT.z / S                            # ground, in metres below the turret ring
M = Matrix.Translation(TURRET_PIVOT) @ Matrix.Scale(S, 4)

# face groups: skirts (variants drop some light panels; the HOUSECOLOR02 boards sit on panels 11 and 21, which no
# variant drops)
G_HEAVY_L, G_HEAVY_R = 1, 2
DROP_DAMAGED = {12, 23}
DROP_HULK = {11, 12, 20, 22, 23}

# ============================================================================================ hull
NOSE_X, REAR_X = 3.55, -4.17
SPON_Y = 1.72               # hull sponsons over the tracks
SPON_Z = -0.68              # sponson floor (the track's top run is below it)
GLACIS = (1.95, 0.0, 3.55, -0.33)   # upper glacis: from (x0, z0) to the nose (x1, z1)


def zg(x):
    """Upper glacis surface height at x."""
    x0, z0, x1, z1 = GLACIS
    return z0 + (z1 - z0) * (x - x0) / (x1 - x0)


GLACIS_A = math.atan2(GLACIS[1] - GLACIS[3], GLACIS[2] - GLACIS[0])


def hull(b):
    # upper hull over the tracks: sloped rear plate, flat engine deck and roof, long shallow glacis, nose
    b.prism_y([(-4.08, SPON_Z), (3.22, SPON_Z), (NOSE_X, -0.40), (NOSE_X, GLACIS[3]), (GLACIS[0], 0.0),
               (-4.06, 0.0), (REAR_X, -0.10)], -SPON_Y, SPON_Y)
    # lower hull between the tracks: the steep lower nose plate, belly 0.50 m above the ground
    b.prism_y([(-4.02, -0.60), (-4.02, -1.00), (-3.72, G + 0.50), (2.85, G + 0.50), (3.50, -0.42), (3.30, -0.60)],
              -1.08, 1.08)
    # turret ring collar
    b.cyl((0, 0, -0.02), (0, 0, 0.05), 1.18, seg=16)
    # driver's hatch (front right) and his three periscopes, on the glacis slope
    b.box((2.52, -0.70, zg(2.52) + 0.035), (0.62, 0.58, 0.07), rot_y=GLACIS_A)
    for dy in (-0.20, 0.0, 0.20):
        b.box((2.14, -0.70 + dy, zg(2.14) + 0.04), (0.07, 0.15, 0.08), PAINT_GLASS, rot_y=GLACIS_A)
    for s in (1, -1):
        # headlight groups on the front corners and their guards
        b.box((3.18, s * 1.45, zg(3.18) + 0.07), (0.18, 0.30, 0.14), PAINT_LIGHT, rot_y=GLACIS_A)
        b.box((3.31, s * 1.45, zg(3.31) + 0.10), (0.04, 0.38, 0.20), PAINT_METAL, rot_y=GLACIS_A)
        # tow eyes on the lower nose plate, front mud flaps
        b.box((3.36, s * 0.70, -0.62), (0.14, 0.12, 0.14), PAINT_METAL)
        b.box((3.40, s * 1.40, -0.74), (0.10, 0.62, 0.10))
    # engine deck: two intake grilles, the access plates in front of them, the exhaust grille across the rear
    for s in (1, -1):
        b.box((-2.40, s * 0.80, 0.012), (1.25, 1.05, 0.024), PAINT_GRILLE)
        b.box((-1.30, s * 0.95, 0.008), (0.55, 1.20, 0.016))
    b.box((-3.68, 0.0, 0.012), (0.64, 3.10, 0.024), PAINT_GRILLE)
    # rear plate: tail light groups, tow eyes, the infantry telephone box
    for s in (1, -1):
        b.box((-4.17, s * 1.50, -0.24), (0.06, 0.22, 0.12), PAINT_LIGHT)
        b.box((-4.14, s * 0.75, -0.60), (0.12, 0.12, 0.14), PAINT_METAL)
    b.box((-4.17, -1.18, -0.30), (0.08, 0.20, 0.20))


def skirts(b):
    """Side skirts: the heavy 2A5/2A6 front section and four light panels per side with the scalloped lower edge
    (group ids 10..13 left, 20..23 right, front to rear, so damaged variants can leave panels off)."""
    def bottom(x):
        # arches over the road wheels, straight runs between them
        d = min(abs(x - wx) for wx in ROAD_X)
        return -1.15 + (0.20 * math.sqrt(max(0.0, 1 - (d / 0.28) ** 2)) if d < 0.28 else 0.0)

    for s in (1, -1):
        y0, y1 = (1.72, 1.875) if s > 0 else (-1.875, -1.72)
        b.group = G_HEAVY_L if s > 0 else G_HEAVY_R
        b.prism_y([(1.30, -1.14), (3.02, -1.14), (3.46, -0.74), (3.46, -0.06), (1.30, -0.06)], y0, y1)
        # bolt strip along the top of the heavy section
        b.box((2.30, s * 1.88, -0.13), (1.90, 0.02, 0.06), PAINT_METAL)
        xs = [1.28, -0.06, -1.40, -2.74, -4.08]
        for k in range(4):
            b.group = (10 if s > 0 else 20) + k
            ya, yb = (1.72, 1.79) if s > 0 else (-1.79, -1.72)
            xa, xb = xs[k + 1] + 0.015, xs[k] - 0.015
            n = max(4, int((xb - xa) / 0.06))
            bot = [(xa + (xb - xa) * i / n, bottom(xa + (xb - xa) * i / n)) for i in range(n + 1)]
            if k == 3:   # the last panel is cut back over the sprocket
                bot = [(x, z) for x, z in bot if x > xa + 0.45]
                bot = [(xa, -0.62)] + bot
            b.prism_y(bot + [(xb, -0.06), (xa, -0.06)], ya, yb)
        b.group = 0


ROAD_X = [2.22, 1.44, 0.66, -0.12, -0.90, -1.68, -2.46]
WHEEL_R = 0.35
TRACK_T = 0.08
WHEEL_Z = G + TRACK_T + WHEEL_R
IDLER = (3.02, -1.11, 0.30)
SPROCKET = (-3.60, -1.10, 0.31)
RETURN_X = [1.85, 0.27, -1.29, -2.85]
TRACK_IN, TRACK_OUT = 1.09, 1.72


def running_gear(b):
    for s in (1, -1):
        yo = s * TRACK_OUT
        yi = s * TRACK_IN
        y_lo, y_hi = sorted((yi, yo))
        for x in ROAD_X:
            b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.07, WHEEL_R, y_lo, y_hi, seg=10, paint=PAINT_RUBBER)
            b.cyl((x, yo - s * 0.02, WHEEL_Z), (x, yo + s * 0.005, WHEEL_Z), WHEEL_R - 0.07, seg=10)
            b.cyl((x, yo, WHEEL_Z), (x, yo + s * 0.05, WHEEL_Z), 0.11, seg=6, paint=PAINT_METAL)
            # road arm stub towards the hull
            b.box((x + 0.18, s * 1.05, WHEEL_Z + 0.12), (0.42, 0.08, 0.10), PAINT_METAL)
        # idler (front) and drive sprocket (rear)
        ix, iz, ir = IDLER
        b.ring_tube((ix, iz), ir - 0.06, ir, y_lo, y_hi, seg=10, paint=PAINT_RUBBER)
        b.cyl((ix, yo - s * 0.02, iz), (ix, yo + s * 0.005, iz), ir - 0.06, seg=10)
        b.cyl((ix, yo, iz), (ix, yo + s * 0.05, iz), 0.09, seg=6, paint=PAINT_METAL)
        sx, sz, sr = SPROCKET
        for ya, yb in ((s * 1.62, s * 1.70), (s * 1.11, s * 1.19)):
            a, c = sorted((ya, yb))
            b.star_y((sx, sz), sr + 0.03, sr - 0.04, 11, a, c, PAINT_METAL)
        hub_a, hub_b = sorted((s * 1.15, s * 1.66))
        b.cyl((sx, hub_a, sz), (sx, hub_b, sz), 0.20, seg=10, paint=PAINT_METAL)
        b.cyl((sx, yo, sz), (sx, yo + s * 0.08, sz), 0.13, seg=8, paint=PAINT_METAL)
        # return rollers under the top run of the track
        for x in RETURN_X:
            a, c = sorted((s * 1.20, s * 1.62))
            b.cyl((x, a, -0.89), (x, c, -0.89), 0.085, seg=8, paint=PAINT_RUBBER)


def track_path():
    """Outer surface of the track loop (x, z), clockwise seen from +y, starting under the front road wheel: the
    convex hull around the wheels, idler and sprocket (as abrams.py)."""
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
    hull_ = (lower[:-1] + upper[:-1])[::-1]
    start = min(range(len(hull_)), key=lambda i: abs(hull_[i][0] - ROAD_X[0]) + abs(hull_[i][1] - G) * 10)
    hull_ = hull_[start:] + hull_[:start]
    out = []
    for a, c in zip(hull_, hull_[1:] + hull_[:1]):
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.8))
        for k in range(n):
            out.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
    return out


def tread(name, side):
    """One track as a closed band; U runs along the band so W3DTankDraw's scrolling moves the links."""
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
    ya, yb = (TRACK_IN - 0.01, TRACK_OUT) if side > 0 else (-TRACK_OUT, -TRACK_IN + 0.01)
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
# plan outlines (front centre -> left side -> rear centre): the 2A4 turret box under the add-on armour, steep flat
# sides, long bustle with chamfered rear corners. Bottom (slightly undercut), side, roof.
T_BOT = outline([(1.70, 0.0), (1.70, 1.28), (1.48, 1.50), (-2.30, 1.50), (-2.68, 1.28), (-2.72, 0.0)])
T_SIDE = outline([(1.80, 0.0), (1.80, 1.36), (1.55, 1.60), (-2.38, 1.60), (-2.80, 1.34), (-2.85, 0.0)])
T_ROOF = outline([(1.72, 0.0), (1.72, 1.30), (1.50, 1.51), (-2.31, 1.51), (-2.74, 1.27), (-2.78, 0.0)])
T_Z0, T_Z1, T_Z2, T_Z3 = 0.05, 0.14, 0.72, 0.82
# the arrowhead add-on armour, per side: (x, y, z bottom, z top) of base outer corner, tip, base inner corner
WEDGE = [(1.58, 1.63, 0.08, 0.86), (2.88, 0.52, 0.22, 0.46), (1.58, 0.50, 0.10, 0.86)]
CMDR = (-0.30, -0.82)       # commander's cupola (right)
LOADER = (-0.35, 0.82)      # loader's hatch (left)
PERI = (0.50, -0.42)
EMES = (1.30, -0.98)


def turret(b):
    b.loft([[(x, y, T_Z0) for x, y in T_BOT], [(x, y, T_Z1) for x, y in T_SIDE],
            [(x, y, T_Z2) for x, y in T_SIDE], [(x, y, T_Z3) for x, y in T_ROOF]])
    # 2A5/2A6 wedge armour, both sides of the gun
    for s in (1, -1):
        b.loft([[(x, s * y, zb) for x, y, zb, zt in WEDGE], [(x, s * y, zt) for x, y, zb, zt in WEDGE]])
    # pointed mantlet armour
    mp = [(1.60, 0.44), (2.22, 0.44), (2.46, 0.0), (2.22, -0.44), (1.60, -0.44)]
    b.loft([[(x, y, 0.28) for x, y in mp], [(x, y, 0.84) for x, y in mp]])
    # coax MG port on the mantlet's left face
    b.box((2.24, 0.36, GUN_Z - 0.10), (0.08, 0.07, 0.07), PAINT_BLACK, rot_z=-0.6)
    # EMES 15 gunner's sight (right front of the roof): box with the window to the front and its armoured doors
    ex, ey = EMES
    b.box((ex, ey, T_Z3 + 0.15), (0.62, 0.52, 0.30))
    b.box((ex + 0.31, ey, T_Z3 + 0.16), (0.04, 0.34, 0.16), PAINT_GLASS)
    for s in (1, -1):
        b.box((ex + 0.33, ey + s * 0.22, T_Z3 + 0.16), (0.05, 0.08, 0.24))
    # PERI R17 commander's periscope on its pedestal, in front of the cupola
    px, py = PERI
    b.cyl((px, py, T_Z3 - 0.01), (px, py, T_Z3 + 0.21), 0.18, seg=10)
    b.box((px, py, T_Z3 + 0.34), (0.48, 0.38, 0.26))
    b.box((px + 0.24, py, T_Z3 + 0.34), (0.03, 0.28, 0.13), PAINT_GLASS)
    b.box((px + 0.08, py, T_Z3 + 0.485), (0.42, 0.42, 0.03))
    # commander's cupola with its periscope ring
    cx, cy = CMDR
    b.cyl((cx, cy, T_Z3 - 0.01), (cx, cy, T_Z3 + 0.10), 0.42, seg=14)
    b.cyl((cx, cy, T_Z3 + 0.10), (cx, cy, T_Z3 + 0.14), 0.34, seg=12)
    for k in range(6):
        a = math.pi * (0.25 + k / 3.0)
        b.box((cx + 0.40 * math.cos(a), cy + 0.40 * math.sin(a), T_Z3 + 0.08), (0.10, 0.14, 0.08), PAINT_GLASS,
              rot_z=a)
    # loader's hatch (left) with the MG3 on its mount, the loader's periscope
    lx, ly = LOADER
    b.box((lx, ly, T_Z3 + 0.03), (0.78, 0.68, 0.07))
    b.box((lx + 0.12, ly, T_Z3 + 0.08), (0.10, 0.58, 0.05), PAINT_METAL)
    b.cyl((lx + 0.36, ly - 0.30, T_Z3), (lx + 0.36, ly - 0.30, T_Z3 + 0.30), 0.03, seg=6, paint=PAINT_METAL)
    b.box((lx + 0.36, ly - 0.30, T_Z3 + 0.36), (0.44, 0.08, 0.11), PAINT_METAL)
    b.cyl((lx + 0.58, ly - 0.30, T_Z3 + 0.37), (lx + 1.15, ly - 0.30, T_Z3 + 0.37), 0.018, seg=5, paint=PAINT_METAL)
    b.box((0.50, 0.95, T_Z3 + 0.05), (0.10, 0.18, 0.10), PAINT_GLASS)
    # crosswind sensor mast and the two antennas at the rear of the roof
    b.cyl((-2.40, 0.30, T_Z3), (-2.40, 0.30, T_Z3 + 0.40), 0.025, seg=6, paint=PAINT_METAL)
    b.box((-2.40, 0.30, T_Z3 + 0.42), (0.10, 0.10, 0.05), PAINT_METAL)
    for s in (1, -1):
        b.cyl((-2.12, s * 1.15, T_Z3), (-2.12, s * 1.15, T_Z3 + 0.20), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((-2.12, s * 1.15, T_Z3 + 0.20), (-2.12, s * 1.15, T_Z3 + 1.50), 0.008, seg=4, paint=PAINT_BLACK)
    # smoke dischargers: a bank of 2 x 4 tubes on each side, pointing forward, up and out
    for s in (1, -1):
        b.box((-1.12, s * 1.65, 0.60), (0.70, 0.10, 0.30))
        d = Vector((0.45, s * 0.35, 0.82)).normalized() * 0.24
        for row in range(2):
            for k in range(4):
                p = Vector((-1.38 + 0.16 * k, s * 1.72, 0.52 + 0.14 * row))
                b.cyl(p, p + d, 0.042, seg=6, paint=PAINT_METAL)
    # stowage bins on the bustle sides, the hand rails ahead of them
    for s in (1, -1):
        b.box((-2.15, s * 1.71, 0.40), (1.10, 0.24, 0.52))
        b.box((-2.15, s * 1.71, 0.665), (1.14, 0.27, 0.03), PAINT_METAL)
        b.tube([(1.00, s * 1.64, 0.66), (-0.55, s * 1.64, 0.66)], 0.02)
    # the big stowage box across the rear of the bustle
    b.box((-3.08, 0.0, 0.40), (0.50, 2.66, 0.52))
    b.box((-3.08, 0.0, 0.665), (0.54, 2.70, 0.03), PAINT_METAL)


def gun(b):
    """120 mm L/55: thermal sleeve in sections with clamp collars, the fume extractor about a third of the way out,
    the muzzle reference sensor on top of the muzzle."""
    z = GUN_Z
    segs = [(2.30, 3.05, 0.175, 0.175), (3.05, 3.12, 0.190, 0.190), (3.12, 3.55, 0.160, 0.160),
            (3.55, 3.68, 0.160, 0.205), (3.68, 4.38, 0.205, 0.205), (4.38, 4.52, 0.205, 0.150),
            (4.52, 5.55, 0.150, 0.150), (5.55, 5.62, 0.162, 0.162), (5.62, MUZZLE_X - 0.12, 0.140, 0.140),
            (MUZZLE_X - 0.12, MUZZLE_X, 0.150, 0.150)]
    for x0, x1, r0, r1 in segs:
        b.cyl((x0, 0, z), (x1, 0, z), r0, r1, seg=12, paint=PAINT_BODY)
    b.cyl((MUZZLE_X - 0.02, 0, z), (MUZZLE_X + 0.002, 0, z), 0.065, seg=10, paint=PAINT_BLACK)
    b.box((MUZZLE_X - 0.10, 0, z + 0.19), (0.16, 0.09, 0.07), PAINT_METAL)
    b.box((MUZZLE_X - 0.10, 0, z + 0.15), (0.05, 0.05, 0.05), PAINT_METAL)


# ============================================================================================ team colour
HC02_X = (-1.05, -0.45)
SKIRT_STRIPE = (-0.42, -0.20)   # team-colour stripe along the skirts (z, metres)
TURRET_BAND = (0.54, 0.72)      # team-colour band along the turret sides (z)
EMBLEM = (0.36, 0.335, 0.185)    # faction emblem on the turret sides: centre x, z, half height


def housecolor_parts():
    """Team colour, the way Zero Hour does it: meshes named HOUSECOLOR* get their diffuse recoloured. Real geometry
    standing proud of the surfaces under it (no coplanar decals)."""
    # style 2 (models/style.py): big solid areas in the originals' places, readable at RTS distance
    hc02 = Builder("HOUSECOLOR02")   # stripe along the full length of the side skirts (boards carry the panel groups)
    z0, z1 = SKIRT_STRIPE
    style.hc_board(hc02, 1.32, 3.44, z0, z1, 1.875, group=lambda s: G_HEAVY_L if s > 0 else G_HEAVY_R)
    xs = [1.28, -0.06, -1.40, -2.74, -4.08]
    for k in range(4):
        style.hc_board(hc02, xs[k + 1] + 0.03, xs[k] - 0.03, z0, z1, 1.79,
                       group=lambda s, k=k: (10 if s > 0 else 20) + k)
    hc03 = Builder("HOUSECOLOR03")   # turret: a band along the top of each side and the bustle bins, a roof stripe
    style.hc_board(hc03, -0.74, 1.52, TURRET_BAND[0], TURRET_BAND[1], 1.60)
    style.hc_board(hc03, -2.68, -1.62, 0.40, 0.58, 1.83)
    hc03.box((-1.125, 0.0, T_Z3 + 0.008), (0.35, 2.96, 0.016))
    hc04 = Builder("HOUSECOLOR04")   # tarp bundle and roll on the rear stowage box
    hc04.plan_z(outline([(-2.86, 0), (-2.86, 1.24), (-3.30, 1.24), (-3.30, 0)]), 0.66,
                outline([(-2.89, 0), (-2.89, 1.18), (-3.27, 1.18), (-3.27, 0)]), 0.76, PAINT_TARP)
    hc04.cyl((-3.08, -1.10, 0.85), (-3.08, 1.10, 0.85), 0.11, seg=8, paint=PAINT_TARP)
    hc05 = Builder("HOUSECOLOR05")   # the whole muzzle end of the gun (as the originals), up to the muzzle face
    style.hc_band(hc05, MUZZLE_X - 0.95, MUZZLE_X - 0.012, 0.165, GUN_Z)
    return hc02, hc03, hc04, hc05


def muzzle_flash():
    """TURRETFX01: crossed quads in the bone's own space with the game's flash texture (as abrams.py)."""
    b = Builder("TURRETFX01")
    x0 = piv["TURRETMS01"]["t"][0] - piv["TURRETFX01"]["t"][0]
    x1 = x0 + 15.7
    w = 3.75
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
    out_prev = os.path.join(args.out, "preview-leopard2")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    skirts(ch)
    running_gear(ch)
    tu = Builder("TURRET")
    turret(tu)
    ba = Builder("BARREL01")
    gun(ba)
    hcs = housecolor_parts()
    body = [b.to_object(M, cleanup=False) for b in (ch, tu, ba) + hcs]
    treads = [tread("TREADSL01", -1).to_object(M), tread("TREADSR01", 1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=13.0)
    geo = dict(S=S, pivot=list(TURRET_PIVOT), G=G, muzzle_x=MUZZLE_X, gun_z=GUN_Z, wheel_z=WHEEL_Z, wheel_r=WHEEL_R,
               road_x=ROAD_X, idler=list(IDLER), sprocket=list(SPROCKET), hc02_x=list(HC02_X), emblem=list(EMBLEM))
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Leopard2": leopard2_paint.paint(maps, geo, "new")[0],
        "RM_Leopard2_D": leopard2_paint.paint(maps, geo, "damaged")[0],
        "RM_Leopard2_D1": leopard2_paint.paint(maps, geo, "hulk")[0],
        "RM_Leopard2HC": leopard2_paint.paint(maps, geo, "hc")[0],
        "RM_Leopard2HC_D": leopard2_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_Leopard2Track": leopard2_paint.track_texture(),
        "RM_Leopard2Track_D": leopard2_paint.track_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask", "noise"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}

    def parts(texture, hc_texture, track_texture_name, chassis, hc_objs=None):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body", texture=texture + ".tga"),
             dict(object=by["TURRET"], name="TURRET", bone="TURRET", kind="body", texture=texture + ".tga"),
             dict(object=by["BARREL01"], name="BARREL01", bone="BARREL01", kind="body", texture=texture + ".tga"),
             dict(object=flash, name="TURRETFX01", bone="TURRETFX01", kind="fx", texture="EXTnkMzl01.tga", local=True),
             dict(object=by["TREADSL01"], name="TREADSL01", bone="TREADSL01", kind="tread",
                  texture=track_texture_name + ".tga"),
             dict(object=by["TREADSR01"], name="TREADSR01", bone="TREADSR01", kind="tread",
                  texture=track_texture_name + ".tga")]
        for n in ("HOUSECOLOR02", "HOUSECOLOR03", "HOUSECOLOR04", "HOUSECOLOR05"):
            p.append(dict(object=(hc_objs or {}).get(n, by[n]), name=n, bone=n, kind="housecolor",
                          texture=hc_texture + ".tga"))
        return p

    report = []
    n = rmlib.export_w3d(os.path.join(out_w3d, "avleopard.w3d"), "AVLEOPARD", orig["AVLEOPARD"].pivots,
                         parts("RM_Leopard2", "RM_Leopard2HC", "RM_Leopard2Track", by["CHASSIS"]))
    report.append(("avleopard", n))
    # damaged (REALLYDAMAGED and RUBBLE): scorched, two light skirt panels gone (not the ones with the HC02 boards)
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, DROP_DAMAGED)
    hc02_d = rmlib.copy_object(by["HOUSECOLOR02"], "HOUSECOLOR02_D")    # the skirt stripe goes with its panels
    rmlib.drop_groups(hc02_d, DROP_DAMAGED)
    n = rmlib.export_w3d(os.path.join(out_w3d, "avleopard_d.w3d"), "AVLEOPARD_D", orig["AVLEOPARD_D"].pivots,
                         parts("RM_Leopard2_D", "RM_Leopard2HC_D", "RM_Leopard2Track_D", ch_d, {"HOUSECOLOR02": hc02_d}))
    report.append(("avleopard_d", n))
    # hulk (DeadCrusaderHulk): hull only, burnt out, more skirt panels gone, tracks as static meshes on the chassis
    ch_h = rmlib.copy_object(by["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, DROP_HULK)
    hulk = [dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture="RM_Leopard2_D1.tga"),
            dict(object=by["TREADSL01"], name="TRACKL", bone="CHASSIS", kind="body", texture="RM_Leopard2Track_D.tga"),
            dict(object=by["TREADSR01"], name="TRACKR", bone="CHASSIS", kind="body", texture="RM_Leopard2Track_D.tga")]
    n = rmlib.export_w3d(os.path.join(out_w3d, "avleopard_d1.w3d"), "AVLEOPARD_D1", orig["AVLEOPARD_D1"].pivots, hulk)
    report.append(("avleopard_d1", n))
    # flying turret debris (OCL_CrusaderTurret): model origin = turret pivot
    to_turret = Matrix.Translation(-TURRET_PIVOT)
    deb = [dict(object=by["TURRET"], name="TURRET", bone="TURRET", kind="body", texture="RM_Leopard2_D1.tga",
                transform=to_turret)]
    for n_ in ("HOUSECOLOR03", "HOUSECOLOR04"):
        deb.append(dict(object=by[n_], name=n_.replace("HOUSECOLOR", "HC"), bone="TURRET", kind="body",
                        texture="RM_Leopard2HC_D.tga", transform=to_turret))
    n = rmlib.export_w3d(os.path.join(out_w3d, "avleopard_d2.w3d"), "AVLEOPARD_D2", orig["AVLEOPARD_D2"].pivots, deb)
    report.append(("avleopard_d2", n))
    # barrel debris: model origin = barrel pivot
    to_barrel = Matrix.Translation(-Vector(piv["BARREL01"]["wt"]))
    deb = [dict(object=by["BARREL01"], name="BARREL01", bone="BARREL01", kind="body", texture="RM_Leopard2_D1.tga",
                transform=to_barrel)]
    n = rmlib.export_w3d(os.path.join(out_w3d, "avleopard_d3.w3d"), "AVLEOPARD_D3", orig["AVLEOPARD_D3"].pivots, deb)
    report.append(("avleopard_d3", n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-leopard2.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "leopard2.blend"))


main()
