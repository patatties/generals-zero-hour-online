"""M1A2 SEPv3 Abrams with the Trophy active protection system for the realism mod: replaces the look of the USA
Paladin (model AVPaladin in Zero Hour; the Crusader is the Leopard 2, leopard2.py).

    blender -b --factory-startup --python abrams.py -- --orig <dir with avpaladin*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avpaladin.w3d, avpaladin_d.w3d (damaged), avpaladin_d1.w3d (hulk), avpaladin_d2.w3d
(turret debris), avpaladin_d3.w3d (barrel debris) and <out>/Art/Textures/RM_Abrams*.dds, plus PNG previews in
<out>/preview. The W3D files keep the original names and the original bones (read from --orig at build
time and written back unchanged), so the game's turret, recoil, muzzle flash, point-defence laser, smoke, tread
and damage effects work as before. Visual only: no INI changes, the simulation does not see models.

Everything is built here from dimensions (metres; x forward, y left, z up, origin = turret ring centre on
the hull roof) and scaled by S game units per metre so the tank fits the Paladin's place on the map:
    hull 7.93 m, width 3.66 m over the skirts, 2.44 m to the turret roof, gun 9.77 m forward overall.
At S = 4.8 (the Abrams was 4.4 on the smaller Crusader) the gun reaches the original muzzle bone (TURRETMS01)
about 0.3 m longer than the real M256. The turret ring sits at the height that puts the gun axis on the muzzle
bone; the Paladin's turret bone is higher, which does not matter: the turret only turns about it.

The Paladin's gimmick is its point-defence laser; its beam starts at the LASER bone on the rear of the turret,
about 0.9 m over the roof. The Abrams carries Trophy: four radar panels and a launcher on each side of the turret,
and a third launcher on a mast at the LASER bone (the bone is fixed, so the launcher goes to it).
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

S = 4.8                     # game units per metre
TREAD_U_PER_UNIT = 0.262    # tread texture repeats per game unit, as the original (scroll speed matches)
MODEL = "AVPALADIN"
GUN_AXIS = 0.52             # gun axis above the turret ring (m)

orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in
        ("AVPALADIN", "AVPALADIN_D", "AVPALADIN_D1", "AVPALADIN_D2", "AVPALADIN_D3")}
piv = {p["name"]: p for p in orig["AVPALADIN"].pivots}
TURRET_PIVOT = Vector(piv["TURRET01"]["wt"])
MUZZLE = Vector(piv["TURRETMS01"]["wt"])
RING_H = MUZZLE.z / S - GUN_AXIS                   # turret ring above the ground (m): the gun axis meets the muzzle bone
ORIGIN = Vector((TURRET_PIVOT.x, TURRET_PIVOT.y, RING_H * S))   # the metres' origin, in game units
MUZZLE_X = (MUZZLE.x - ORIGIN.x) / S
GUN_Z = GUN_AXIS
G = -RING_H                                        # ground, in metres below the turret ring
M = Matrix.Translation(ORIGIN) @ Matrix.Scale(S, 4)
LASER = (Vector(piv["LASER"]["wt"]) - ORIGIN) / S  # the point-defence laser's bone (m): the Trophy mast launcher
# the debris models have no bones: they are placed at the offsets of OCL_PaladinTankDeathEffect (INI), so their
# model origin is that point of the tank
DEBRIS_TURRET = Vector((-3.599, -0.056, 9.982))
DEBRIS_BARREL = Vector((14.031, 0.039, 10.322))

# ============================================================================================ hull
def hull(b):
    # upper hull over the tracks: rear plate, flat engine deck, turret roof line, long shallow glacis, nose
    b.prism_y([(-3.98, -0.62), (3.70, -0.62), (3.95, -0.42), (3.95, -0.30), (1.95, 0.0), (-3.90, 0.0),
               (-3.98, -0.08)], -1.72, 1.72)
    # lower hull between the tracks, sloped lower front plate, belly 0.48 m above ground
    b.prism_y([(-3.86, -0.62), (-3.86, -1.02), (-3.62, G + 0.48), (3.00, G + 0.48), (3.70, -0.62)], -1.06, 1.06)
    # turret ring collar
    b.cyl((0, 0, -0.02), (0, 0, 0.07), 1.15, seg=16)
    # driver's hatch and periscopes on the glacis
    b.cyl((2.55, 0.0, -0.10), (2.55, 0.0, -0.03), 0.30, seg=10)
    for dy in (-0.22, 0.0, 0.22):
        b.box((2.25, dy, -0.02), (0.08, 0.16, 0.07), PAINT_GLASS)
    # headlight / blackout light groups and their guards at the front corners
    for s in (1, -1):
        b.box((3.62, s * 1.40, -0.25), (0.16, 0.30, 0.14), PAINT_LIGHT)
        b.box((3.70, s * 1.40, -0.17), (0.04, 0.36, 0.20), PAINT_METAL)
        # tow eyes on the nose
        b.box((3.97, s * 0.75, -0.50), (0.10, 0.12, 0.14), PAINT_METAL)
    # engine deck: two large grille doors and the access panels in front of them
    for s in (1, -1):
        b.box((-3.05, s * 0.78, 0.015), (1.40, 1.30, 0.03), PAINT_GRILLE)
        b.box((-1.70, s * 0.85, 0.01), (0.90, 1.10, 0.02))
    # rear: exhaust grille, tail lights, rear stowage (the SEP's rear boxes)
    b.box((-3.995, 0.0, -0.38), (0.04, 1.90, 0.46), PAINT_GRILLE)
    for s in (1, -1):
        b.box((-3.99, s * 1.45, -0.12), (0.06, 0.20, 0.12), PAINT_LIGHT)
        b.box((-3.85, s * 1.25, 0.10), (0.30, 0.55, 0.22))
    # the SEPv3's under-armour auxiliary power unit box on the left rear of the hull
    b.box((-3.15, 1.38, 0.12), (1.05, 0.62, 0.26))
    b.box((-3.15, 1.38, 0.255), (0.70, 0.40, 0.012), PAINT_GRILLE)
    # fenders over the tracks at the rear (behind the skirts) and front mud flaps
    for s in (1, -1):
        b.box((3.86, s * 1.42, -0.66), (0.12, 0.64, 0.10))


def skirts(b, damaged_groups=()):
    """Side skirts: the heavy ballistic front section and four thin rear panels per side (group ids
    10..13 left, 20..23 right, so damaged variants can leave panels off)."""
    for s in (1, -1):
        y0, y1 = (1.72, 1.84) if s > 0 else (-1.84, -1.72)
        b.group = 1 if s > 0 else 2
        b.prism_y([(1.42, -1.00), (3.72, -1.00), (3.96, -0.62), (3.96, -0.05), (1.42, -0.05)], y0, y1)
        # bolt strip along the bottom of the heavy section
        b.box((2.60, s * 1.845, -0.93), (2.20, 0.02, 0.06), PAINT_METAL)
        xs = [1.40, 0.10, -1.20, -2.50, -3.72]
        for k in range(4):
            b.group = (10 if s > 0 else 20) + k
            ya, yb = (1.72, 1.79) if s > 0 else (-1.79, -1.72)
            xa, xb = xs[k + 1] + 0.02, xs[k] - 0.02
            bottom = -0.96
            if k == 3:   # last panel is cut back over the sprocket
                b.prism_y([(xa, -0.70), (xa + 0.30, bottom), (xb, bottom), (xb, -0.07), (xa, -0.07)], ya, yb)
            else:
                b.prism_y([(xa, bottom), (xb, bottom), (xb, -0.07), (xa, -0.07)], ya, yb)
        b.group = 0


ROAD_X = [2.25, 1.45, 0.65, -0.15, -0.95, -1.75, -2.55]
WHEEL_R = 0.32
TRACK_T = 0.07
WHEEL_Z = G + TRACK_T + WHEEL_R
IDLER = (3.22, -1.10, 0.30)
SKIRT_STRIPE = (-0.34, -0.12)   # team-colour stripe along the skirts (z, metres)
SPROCKET = (-3.48, -1.04, 0.31)


def running_gear(b):
    for s in (1, -1):
        yo = s * 1.70          # outer face of the outer wheel
        yi = s * 1.12
        y_lo, y_hi = sorted((yi, yo))
        for x in ROAD_X:
            b.ring_tube((x, WHEEL_Z), 0.25, WHEEL_R, y_lo, y_hi, seg=10, paint=PAINT_RUBBER)
            b.cyl((x, yo - s * 0.02, WHEEL_Z), (x, yo + s * 0.005, WHEEL_Z), 0.25, seg=10)
            b.cyl((x, yo, WHEEL_Z), (x, yo + s * 0.05, WHEEL_Z), 0.10, seg=6, paint=PAINT_METAL)
            # road arm stub towards the hull
            b.box((x - 0.18, s * 1.08, WHEEL_Z + 0.10), (0.40, 0.08, 0.10), PAINT_METAL)
        # idler (front) and drive sprocket (rear)
        ix, iz, ir = IDLER
        b.ring_tube((ix, iz), ir - 0.06, ir, y_lo, y_hi, seg=10, paint=PAINT_RUBBER)
        b.cyl((ix, yo - s * 0.02, iz), (ix, yo + s * 0.005, iz), ir - 0.06, seg=10)
        b.cyl((ix, yo, iz), (ix, yo + s * 0.05, iz), 0.09, seg=6, paint=PAINT_METAL)
        sx, sz, sr = SPROCKET
        for ya, yb in ((s * 1.62, s * 1.70), (s * 1.14, s * 1.22)):
            a, c = sorted((ya, yb))
            b.star_y((sx, sz), sr + 0.03, sr - 0.04, 11, a, c, PAINT_METAL)
        hub_a, hub_b = sorted((s * 1.18, s * 1.66))
        b.cyl((sx, hub_a, sz), (sx, hub_b, sz), 0.20, seg=10, paint=PAINT_METAL)
        b.cyl((sx, yo, sz), (sx, yo + s * 0.08, sz), 0.13, seg=8, paint=PAINT_METAL)


def track_path():
    """Outer surface of the track loop (x, z), clockwise seen from +y (rearward along the ground),
    starting under the front road wheel: the convex hull around the wheels, idler and sprocket."""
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
    hull = lower[:-1] + upper[:-1]          # counter-clockwise
    hull = hull[::-1]                       # clockwise: along the bottom towards -x
    # start at the bottom point under the front road wheel
    start = min(range(len(hull)), key=lambda i: abs(hull[i][0] - ROAD_X[0]) + abs(hull[i][1] - G) * 10)
    hull = hull[start:] + hull[:start]
    # split the long straight runs so the track can sag/flex in the shadow and the UV stays even
    out = []
    for a, c in zip(hull, hull[1:] + hull[:1]):
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.8))
        for k in range(n):
            out.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
    return out


def tread(name, side):
    """One track as a closed band (outer face, inner face, both edges); U runs along the band like the
    original's treads, so W3DTankDraw's scrolling moves the links."""
    b = Builder(name)
    path = track_path()
    n = len(path)
    # inward normals of the clockwise polygon
    normals = []
    for i in range(n):
        p0, p2 = path[i - 1], path[(i + 1) % n]
        tx, tz = p2[0] - p0[0], p2[1] - p0[1]
        l = math.hypot(tx, tz) or 1
        normals.append((-tz / l, tx / l))   # clockwise path: left of direction = inside
    inner = [(p[0] + nx * TRACK_T, p[1] + nz * TRACK_T) for p, (nx, nz) in zip(path, normals)]
    ya, yb = (1.08, 1.72) if side > 0 else (-1.72, -1.08)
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
# turret plan outlines (front centre -> left side -> rear centre). The front has the Abrams' recessed gun
# mantlet between two long armour cheeks, and an undercut chin: the lower ring is pulled back at the front.
T_CHIN = outline([(1.95, 0.0), (1.95, 0.42), (2.12, 0.46), (2.12, 0.96), (1.18, 1.74), (-1.95, 1.74), (-2.70, 1.46), (-2.92, 1.26), (-2.92, 0.0)])
T_LOW = outline([(2.02, 0.0), (2.02, 0.42), (2.36, 0.46), (2.36, 1.00), (1.28, 1.82), (-1.97, 1.82), (-2.74, 1.52), (-2.97, 1.30), (-2.97, 0.0)])
T_TOP = outline([(1.96, 0.0), (1.96, 0.42), (2.16, 0.46), (2.16, 0.93), (1.22, 1.70), (-1.92, 1.70), (-2.66, 1.44), (-2.88, 1.24), (-2.88, 0.0)])
T_Z0, T_ZM, T_Z1 = 0.06, 0.30, 0.86


def turret(b):
    b.loft([[(x, y, T_Z0) for x, y in T_CHIN], [(x, y, T_ZM) for x, y in T_LOW], [(x, y, T_Z1) for x, y in T_TOP]])
    # under-bustle: the bustle's floor is higher than the turret's
    b.plan_z(outline([(1.4, 0), (1.4, 1.2), (-1.9, 1.2), (-1.9, 0)]), -0.02, outline([(1.4, 0), (1.4, 1.2), (-1.9, 1.2), (-1.9, 0)]), T_Z0 + 0.01)
    # gun mantlet / shield
    b.box((2.10, 0.0, GUN_Z), (0.30, 0.80, 0.60))
    b.box((2.28, 0.0, GUN_Z), (0.10, 0.42, 0.40), PAINT_METAL)
    # coax MG port and the gunner's auxiliary sight
    b.box((2.25, 0.33, GUN_Z + 0.10), (0.06, 0.07, 0.07), PAINT_BLACK)
    # gunner's primary sight "doghouse" (right front of the roof) with its armoured doors
    b.box((1.60, -0.80, T_Z1 + 0.13), (0.10, 0.40, 0.18), PAINT_GLASS)
    b.box((1.38, -0.80, T_Z1 + 0.15), (0.50, 0.48, 0.30))
    # CITV (commander's independent thermal viewer) on the left front of the roof
    b.cyl((1.05, 0.70, T_Z1 - 0.01), (1.05, 0.70, T_Z1 + 0.22), 0.15, seg=10)
    b.box((1.05, 0.70, T_Z1 + 0.34), (0.38, 0.34, 0.26))
    b.box((1.25, 0.70, T_Z1 + 0.34), (0.03, 0.26, 0.18), PAINT_GLASS)
    # commander's hatch (right) and loader's hatch (left)
    b.cyl((-0.85, -0.70, T_Z1 - 0.01), (-0.85, -0.70, T_Z1 + 0.09), 0.40, seg=14)
    b.cyl((-0.85, -0.70, T_Z1 + 0.09), (-0.85, -0.70, T_Z1 + 0.13), 0.33, seg=12)
    b.box((-0.55, 0.78, T_Z1 + 0.04), (0.95, 0.80, 0.08))
    b.box((-0.55, 0.78, T_Z1 + 0.10), (0.10, 0.70, 0.06), PAINT_METAL)
    # periscopes around the commander's hatch
    for a in (-0.6, 0.0, 0.6, 1.2):
        b.box((-0.85 + 0.46 * math.cos(a), -0.70 + 0.46 * math.sin(a), T_Z1 + 0.06), (0.08, 0.14, 0.08), PAINT_GLASS)
    crows(b)
    loader_mg(b)
    # wind sensor mast and the SEP's rear-mounted antennas
    b.cyl((-2.55, 0.0, T_Z1), (-2.55, 0.0, T_Z1 + 0.45), 0.025, seg=6, paint=PAINT_METAL)
    b.box((-2.55, 0.0, T_Z1 + 0.47), (0.10, 0.10, 0.05), PAINT_METAL)
    for s in (1, -1):
        b.cyl((-2.30, s * 1.30, T_Z1), (-2.30, s * 1.30, T_Z1 + 0.25), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((-2.30, s * 1.30, T_Z1 + 0.25), (-2.30, s * 1.30, T_Z1 + 1.40), 0.008, seg=4, paint=PAINT_BLACK)
    # smoke grenade launchers on the front cheeks (6 tubes each side, as two banks)
    for s in (1, -1):
        ang = math.atan2(1.80 - 0.98, 1.30 - 2.30) * s
        b.box((1.72, s * 1.48, 0.58), (0.38, 0.22, 0.18), PAINT_BODY, rot_z=ang)
        for k in range(3):
            px = 1.62 + 0.09 * k
            py = s * (1.62 - 0.08 * k)
            b.cyl((px, py, 0.62), (px + 0.10, py + s * 0.12, 0.70), 0.035, seg=6, paint=PAINT_METAL)
    trophy(b)
    # side stowage boxes and the turret-side handrails
    for s in (1, -1):
        b.box((-1.35, s * 1.87, 0.42), (1.05, 0.16, 0.44))
        b.tube([(0.9, s * 1.83, 0.82), (-0.2, s * 1.83, 0.82)], 0.02)
    # bustle rack (the contents, the tarp, are team coloured: HOUSECOLOR04)
    rack = [(-2.96, 1.52), (-3.62, 1.52), (-3.62, -1.52), (-2.96, -1.52)]
    for z in (0.22, 0.82):
        b.tube([(x, y, z) for x, y in rack], 0.022)
    for x, y in rack[1:3] + [(-3.62, 0.75), (-3.62, 0.0), (-3.62, -0.75), (-3.28, 1.52), (-3.28, -1.52)]:
        b.cyl((x, y, 0.22), (x, y, 0.82), 0.022, seg=6, paint=PAINT_METAL)
    b.box((-3.29, 0.0, 0.21), (0.66, 3.04, 0.03), PAINT_METAL)


def trophy(b):
    """Trophy APS (as on the M1A2 SEPv2/v3): a flat radar panel in a frame on each front cheek side and each rear
    bustle corner, facing out, and a launcher on each turret side behind the cheeks: a turntable with the armoured
    launcher head and its magazine box."""
    for s in (1, -1):
        # radar panels: (centre x, y, facing angle from +x towards the side)
        for cx, cy, face in ((0.98, 1.86, 62.0), (-2.36, 1.66, 112.0)):
            a = math.radians(face) * s
            nx, ny = math.cos(a), math.sin(a)
            px, py = cx + nx * 0.06, s * cy + ny * 0.06
            b.box((px, py, 0.50), (0.10, 0.62, 0.48), PAINT_BODY, rot_z=a)                    # armoured frame
            b.box((px + nx * 0.055, py + ny * 0.055, 0.50), (0.012, 0.50, 0.36), PAINT_GLASS, rot_z=a)   # the array face
            b.box((cx, s * cy, 0.50), (0.08, 0.30, 0.10), PAINT_METAL, rot_z=a)               # bracket
        # side launcher: bracket arm out from the turret side, turntable, head and magazine
        lx, ly, lz = 0.42, s * 2.02, 0.70
        b.box((lx, s * 1.88, 0.50), (0.24, 0.22, 0.08), PAINT_METAL)
        b.cyl((lx, ly, 0.50), (lx, ly, 0.58), 0.17, seg=10, paint=PAINT_METAL)
        b.box((lx, ly, lz), (0.46, 0.30, 0.22), PAINT_BODY)
        b.box((lx + 0.24, ly, lz + 0.02), (0.03, 0.22, 0.12), PAINT_BLACK)                  # launch aperture
        b.box((lx - 0.12, ly, lz + 0.15), (0.26, 0.26, 0.08), PAINT_BODY)                   # magazine lid


def laser_mast():
    """The third Trophy launcher, on a mast at the LASER bone (the Paladin's point-defence laser fires from there):
    base plate on the bustle roof, a braced post, the launcher head with its aperture at the bone. In model metres
    like the turret; exported on the LASER bone."""
    b = Builder("LASER")
    x, y, zt = LASER.x, LASER.y, LASER.z
    z0 = T_Z1
    b.box((x - 0.04, y, z0 + 0.02), (0.44, 0.40, 0.04), PAINT_METAL)
    b.cyl((x - 0.08, y, z0 + 0.03), (x - 0.08, y, zt - 0.14), 0.07, seg=8, paint=PAINT_METAL)
    for dy in (-0.16, 0.16):
        b.cyl((x - 0.22, y + dy, z0 + 0.04), (x - 0.08, y + dy * 0.2, zt - 0.40), 0.022, seg=5, paint=PAINT_METAL)
    b.cyl((x - 0.08, y, zt - 0.16), (x - 0.08, y, zt - 0.10), 0.16, seg=10, paint=PAINT_METAL)   # turntable
    b.box((x - 0.10, y, zt - 0.01), (0.46, 0.32, 0.18), PAINT_BODY)                              # launcher head
    b.box((x - 0.22, y, zt + 0.11), (0.24, 0.28, 0.07), PAINT_BODY)                              # magazine lid
    b.box((x + 0.135, y, zt), (0.03, 0.24, 0.11), PAINT_BLACK)                                   # aperture
    b.box((x + 0.02, y, zt + 0.095), (0.12, 0.10, 0.04), PAINT_GLASS)                            # sensor window
    return b


def crows(b):
    """CROWS remote weapon station with an M2 .50 cal on the commander's side."""
    x, y, z = -0.15, -0.70, T_Z1
    b.box((x, y, z + 0.08), (0.62, 0.52, 0.16))
    b.cyl((x, y, z + 0.16), (x, y, z + 0.24), 0.20, seg=10)
    b.box((x + 0.02, y, z + 0.40), (0.52, 0.30, 0.32))
    b.box((x + 0.10, y + 0.26, z + 0.44), (0.30, 0.20, 0.20))           # sensor unit
    b.box((x + 0.26, y + 0.26, z + 0.44), (0.02, 0.16, 0.14), PAINT_GLASS)
    b.box((x - 0.05, y - 0.24, z + 0.38), (0.36, 0.16, 0.22), PAINT_METAL)  # ammo can
    b.box((x + 0.12, y, z + 0.60), (0.62, 0.13, 0.14), PAINT_METAL)      # receiver
    b.cyl((x + 0.40, y, z + 0.60), (x + 1.45, y, z + 0.60), 0.028, seg=6, paint=PAINT_METAL)
    b.cyl((x + 1.38, y, z + 0.60), (x + 1.48, y, z + 0.60), 0.040, seg=6, paint=PAINT_METAL)


def loader_mg(b):
    x, y, z = -0.05, 1.08, T_Z1
    b.cyl((x, y, z), (x, y, z + 0.32), 0.03, seg=6, paint=PAINT_METAL)
    b.box((x, y, z + 0.38), (0.42, 0.10, 0.12), PAINT_METAL)
    b.cyl((x + 0.20, y, z + 0.38), (x + 0.85, y, z + 0.38), 0.02, seg=5, paint=PAINT_METAL)


def gun(b):
    """M256 120 mm smoothbore: thermal sleeve in sections with clamp collars, no bore evacuator, muzzle
    reference sensor on top of the muzzle."""
    z = GUN_Z
    segs = [(2.25, 2.95, 0.165), (2.95, 3.02, 0.180), (3.02, 4.20, 0.150), (4.20, 4.27, 0.163),
            (4.27, 5.40, 0.142), (5.40, 5.47, 0.155), (5.47, MUZZLE_X - 0.10, 0.133), (MUZZLE_X - 0.10, MUZZLE_X, 0.142)]
    for x0, x1, r in segs:
        b.cyl((x0, 0, z), (x1, 0, z), r, seg=12, paint=PAINT_BODY)
    # bore: a dark disc just inside the muzzle face
    b.cyl((MUZZLE_X - 0.02, 0, z), (MUZZLE_X + 0.002, 0, z), 0.06, seg=10, paint=PAINT_BLACK)
    # muzzle reference sensor and its mount
    b.box((MUZZLE_X - 0.22, 0, z + 0.17), (0.20, 0.09, 0.07), PAINT_METAL)
    b.box((MUZZLE_X - 0.22, 0, z + 0.135), (0.06, 0.05, 0.05), PAINT_METAL)


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour, the way Zero Hour does it: meshes named HOUSECOLOR* get their diffuse recoloured.
    Small tactical marking boards and the bustle tarp, so the owner reads at RTS distance."""
    # style 2 (models/style.py): big solid areas in the originals' places, readable at RTS distance
    hc02 = Builder("HOUSECOLOR02")   # stripe along the full length of the side skirts (chassis: on HOUSECOLOR03)
    z0, z1 = SKIRT_STRIPE
    style.hc_board(hc02, 1.44, 3.94, z0, z1, 1.84, group=lambda s: 1 if s > 0 else 2)   # heavy front section
    xs = [1.40, 0.10, -1.20, -2.50, -3.72]
    for k in range(4):                                                                  # the four thin panels
        style.hc_board(hc02, xs[k + 1] + 0.03, xs[k] - 0.03, z0, z1, 1.79,
                       group=lambda s, k=k: (10 if s > 0 else 20) + k)
    hc03 = Builder("HOUSECOLOR03")   # turret: a band along the top of each side, a stripe across the roof
    style.hc_board(hc03, -1.94, 1.14, 0.64, 0.84, 1.70 + 0.12 * (0.86 - 0.64) / 0.56 + 0.002, lean=0.12 / 0.56)
    hc03.box((-1.55, 0.0, T_Z1 + 0.008), (0.34, 3.30, 0.016), PAINT_BODY)
    hc04 = Builder("HOUSECOLOR04")   # tarp and bedrolls in the bustle rack, seen from above
    hc04.plan_z(outline([(-3.00, 0), (-3.00, 1.46), (-3.57, 1.46), (-3.57, 0)]), 0.23,
                outline([(-3.06, 0), (-3.06, 1.40), (-3.51, 1.40), (-3.51, 0)]), 0.74, PAINT_TARP)
    for y in (-0.95, 0.0, 0.95):
        hc04.cyl((-3.29, y - 0.40, 0.80), (-3.29, y + 0.40, 0.80), 0.10, seg=8, paint=PAINT_TARP)
    hc04.box((-0.15, -0.70, T_Z1 + 0.565), (0.30, 0.20, 0.01), PAINT_TARP)   # identification panel on CROWS
    hc05 = Builder("HOUSECOLOR05")   # the whole muzzle end of the gun (as the originals), up to the muzzle face
    style.hc_band(hc05, MUZZLE_X - 0.95, MUZZLE_X - 0.012, 0.156, GUN_Z)
    return hc02, hc03, hc04, hc05


def muzzle_flash():
    """TURRETFX01: crossed quads (both sides) in the bone's own space, EA's flash texture as the original
    (EXTnkMzl01 is the game's texture; only its name is referenced, nothing of it is shipped)."""
    b = Builder("TURRETFX01")
    x0 = piv["TURRETMS01"]["t"][0] - piv["TURRETFX01"]["t"][0]
    x1 = x0 + 17.2
    w = 4.1
    quads = [[(x0, -w, 0), (x1, -w, 0), (x1, w, 0), (x0, w, 0)], [(x0, 0, -w), (x1, 0, -w), (x1, 0, w), (x0, 0, w)]]
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for q in quads:
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ textures
def save_png(path, img):
    h, w = img.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), w, h)
    px = np.concatenate([img[::-1], np.ones((h, w, 1), np.float32)], -1).ravel()
    im.pixels.foreach_set(px.astype(np.float32))
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


# ============================================================================================ main
def drop_groups(ob, groups):
    """Deletes the faces of the given groups (variants: missing skirt panels)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    kill = [f for f in bm.faces if f[gl] in groups]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def copy_object(ob, name):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    bpy.context.scene.collection.objects.link(c)
    return c


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview")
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
    # bake order = abrams_paint's OBJ_* ids: CHASSIS, TURRET, BARREL01, HOUSECOLOR02-05, LASER
    body = [b.to_object(M, cleanup=False) for b in (ch, tu, ba) + hcs + (laser_mast(),)]
    treads = [tread("TREADSL01", -1).to_object(M), tread("TREADSR01", 1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=12.0)
    geo = dict(S=S, pivot=list(ORIGIN), G=G, muzzle_x=MUZZLE_X, wheel_z=WHEEL_Z, road_x=ROAD_X,
               idler=list(IDLER), sprocket=list(SPROCKET))
    # the bakes, so the paint can be tuned without baking again (python abrams_paint.py bake.npz <dir>)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Abrams": abrams_paint.paint(maps, geo, "new")[0],
        "RM_Abrams_D": abrams_paint.paint(maps, geo, "damaged")[0],
        "RM_Abrams_D1": abrams_paint.paint(maps, geo, "hulk")[0],
        "RM_AbramsHC": abrams_paint.paint(maps, geo, "hc")[0],
        "RM_AbramsHC_D": abrams_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_AbramsTrack": abrams_paint.track_texture(),
        "RM_AbramsTrack_D": abrams_paint.track_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask", "noise"):
        save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}

    # team colour: the Paladin has three HOUSECOLOR bones: 01 on the turret, 02 on the barrel, 03 on the chassis
    hc_map = (("HOUSECOLOR02", "HOUSECOLOR03", "HOUSECOLOR03"),    # skirt boards
              ("HOUSECOLOR03", "HOUSECOLOR01", "HOUSECOLOR01"),    # turret side markings
              ("HOUSECOLOR04", "HOUSECOLOR01B", "HOUSECOLOR01"),   # bustle tarp, bedrolls, CROWS panel
              ("HOUSECOLOR05", "HOUSECOLOR02", "HOUSECOLOR02"))    # band on the thermal sleeve

    def parts(texture, hc_texture, track_texture_name, chassis, shift=None, hc_objs=None):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body", texture=texture + ".tga"),
             dict(object=by["TURRET"], name="TURRET01", bone="TURRET01", kind="body", texture=texture + ".tga"),
             dict(object=by["BARREL01"], name="BARREL01", bone="BARREL01", kind="body", texture=texture + ".tga"),
             dict(object=by["LASER"], name="LASER", bone="LASER", kind="body", texture=texture + ".tga"),
             dict(object=by["TREADSL01"], name="TREADSL01", bone="TREADSL01", kind="tread", texture=track_texture_name + ".tga"),
             dict(object=by["TREADSR01"], name="TREADSR01", bone="TREADSR01", kind="tread", texture=track_texture_name + ".tga")]
        for obj, mesh, bone in hc_map:
            p.append(dict(object=(hc_objs or {}).get(obj, by[obj]), name=mesh, bone=bone, kind="housecolor",
                          texture=hc_texture + ".tga"))
        if shift is not None:
            for q in p:
                q["transform"] = shift
        p.insert(3, dict(object=flash, name="TURRETFX01", bone="TURRETFX01", kind="fx", texture="EXTnkMzl01.tga", local=True))
        return p

    def debris(path, name, objs, origin, texture):
        """One mesh, no bones (as EA's debris files): the parts joined, model origin = origin (game units)."""
        tr = Matrix.Translation(-origin)
        md = dict(verts=[], normals=[], uvs=[], tris=[])
        for o in objs:
            d = rmlib.mesh_data(o, tr)
            base = len(md["verts"])
            for k in ("verts", "normals", "uvs"):
                md[k] += d[k]
            md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
        md.update(name=name, bone="", kind="body", texture=texture)
        return w3dwrite.write(path, name, [], [md])

    report = []
    # intact
    n = rmlib.export_w3d(os.path.join(out_w3d, "avpaladin.w3d"), "AVPALADIN", orig["AVPALADIN"].pivots,
                         parts("RM_Abrams", "RM_AbramsHC", "RM_AbramsTrack", by["CHASSIS"]))
    report.append(("avpaladin", n))
    # damaged (REALLYDAMAGED and RUBBLE): scorched, two skirt panels gone (not the ones with the team-colour boards).
    # EA's damaged Paladin is the same model 1.09 units further back (all its bones moved): so is this one, so the
    # turret still turns about its own centre
    dpiv = {p["name"]: p for p in orig["AVPALADIN_D"].pivots}
    shift = Matrix.Translation((dpiv["CHASSIS"]["t"][0] - piv["CHASSIS"]["t"][0], 0.0, 0.0))
    ch_d = copy_object(by["CHASSIS"], "CHASSIS_D")
    drop_groups(ch_d, {13, 21})
    hc02_d = copy_object(by["HOUSECOLOR02"], "HOUSECOLOR02_D")     # the skirt stripe goes with its panels
    drop_groups(hc02_d, {13, 21})
    n = rmlib.export_w3d(os.path.join(out_w3d, "avpaladin_d.w3d"), "AVPALADIN_D", orig["AVPALADIN_D"].pivots,
                         parts("RM_Abrams_D", "RM_AbramsHC_D", "RM_AbramsTrack_D", ch_d, shift,
                               {"HOUSECOLOR02": hc02_d}))
    report.append(("avpaladin_d", n))
    # hulk (DeadPaladinHulk): hull only, burnt out, most rear skirt panels gone, tracks as plain meshes
    ch_h = copy_object(by["CHASSIS"], "CHASSIS_H")
    drop_groups(ch_h, {11, 12, 13, 20, 22})
    hulk = [dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture="RM_Abrams_D1.tga"),
            dict(object=by["TREADSL01"], name="TRACKL", bone="CHASSIS", kind="body", texture="RM_AbramsTrack_D.tga"),
            dict(object=by["TREADSR01"], name="TRACKR", bone="CHASSIS", kind="body", texture="RM_AbramsTrack_D.tga")]
    n = rmlib.export_w3d(os.path.join(out_w3d, "avpaladin_d1.w3d"), "AVPALADIN_D1", orig["AVPALADIN_D1"].pivots, hulk)
    report.append(("avpaladin_d1", n))
    # flying turret (OCL_PaladinTankDeathEffect) with its Trophy and stowage; and the barrel
    n = debris(os.path.join(out_w3d, "avpaladin_d2.w3d"), "AVPALADIN_D2",
               [by["TURRET"], by["LASER"], by["HOUSECOLOR03"], by["HOUSECOLOR04"]], DEBRIS_TURRET, "RM_Abrams_D1.tga")
    report.append(("avpaladin_d2", n))
    n = debris(os.path.join(out_w3d, "avpaladin_d3.w3d"), "AVPALADIN_D3", [by["BARREL01"], by["HOUSECOLOR05"]],
               DEBRIS_BARREL, "RM_Abrams_D1.tga")
    report.append(("avpaladin_d3", n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "preview", "abrams.blend"))


main()
