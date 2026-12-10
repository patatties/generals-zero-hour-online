"""M1A2 Abrams in desert sand for the realism mod: replaces the look of the USA Paladin (model AVPaladin in Zero Hour;
the Crusader is the Leopard 2, leopard2.py).

    blender -b --factory-startup --python abrams.py -- --orig <dir with avpaladin*.w3d> --out <dir>
            [--size 2048] [--samples 48] [--hc band|brackets]

Writes <out>/Art/W3D/avpaladin.w3d, avpaladin_d.w3d (damaged), avpaladin_d1.w3d (hulk), avpaladin_d2.w3d
(turret debris), avpaladin_d3.w3d (barrel debris) and <out>/Art/Textures/RM_Abrams*.dds, plus PNG previews in
<out>/preview. The W3D files keep the original names and the original bones (read from --orig at build
time and written back unchanged), so the game's turret, recoil, muzzle flash, point-defence laser, smoke, tread
and damage effects work as before. Visual only: no INI changes, the simulation does not see models.

Version 4 (owner, 9 Dec): the look of a desert M1A2 as on the owner's reference photo, kept in the Generals style:
clean light desert sand all over; a low long hull with straight side skirts (vertical panel seams, a big dark "L4"
stencil on their rear half) and dark rubber mud flaps at the front corners; a wide flat turret whose front is a sharp
wedge (the cheeks sweep back from the mantlet and slope back, flat roof), a big dark corner-bracket square on each
turret side, 6-tube smoke grenade launchers at the front corners, a bustle rack crammed with an olive rolled tarp and
khaki / green packs, bags on the turret sides, the CITV, the commander's cupola with a .50 M2 and the loader's M240 on
its pintle, antennas; two crew figures (commander and loader, CVC helmets, olive uniforms) up in their hatches
manning the guns (part of the turret mesh: no new bones, well behind the gun); the long 120 mm gun with a thick
thermal sleeve and three bands near the muzzle. The Trophy launcher stays at the LASER bone (the Paladin's
point-defence laser fires from there), small, in sand.

Team colour (HOUSECOLOR meshes, --hc): 'band' (default, the owner's choice: the corner brackets and the L4 stay dark
as on the photo) = a band along the top of each turret side, the three gun bands and the marker panel wrapped round
the middle of the rolled tarp plus its two straps; 'brackets' (comparison only) = the corner brackets and the L4 as
team-coloured boards, the gun bands dark.

Everything is built here from dimensions (metres; x forward, y left, z up, origin = turret ring centre on
the hull roof) and scaled by S game units per metre so the tank fits the Paladin's place on the map:
    hull 7.93 m, width 3.66 m over the skirts, 2.6 m to the turret roof, gun 9.77 m forward overall.
At S = 4.8 (scale.md: +9 % over the curve, inside the tolerance) the gun reaches the original muzzle bone
(TURRETMS01) about 0.3 m longer than the real M256. The turret ring sits at the height that puts the gun axis on the
muzzle bone; the Paladin's turret bone is higher, which does not matter: the turret only turns about it.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import abrams_paint  # noqa: E402   (the track texture)
import abrams_sand_paint as asp  # noqa: E402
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
ap.add_argument("--hc", choices=("band", "brackets"), default="band")
args = ap.parse_args(argv)
HC_BRACKETS = args.hc == "brackets"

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

# face groups (abrams_sand_paint colours them; variants drop some)
G_UNIFORM, G_SKIN, G_HELMET = 40, 41, 42          # the crew
G_TARP, G_KHAKI, G_GREEN = 43, 44, 45             # stowage
G_ANT = 50                                        # antennas and the wind sensor mast
G_CREW = (G_UNIFORM, G_SKIN, G_HELMET)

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
    # rear: exhaust grille, tail lights, rear stowage boxes
    b.box((-3.995, 0.0, -0.38), (0.04, 1.90, 0.46), PAINT_GRILLE)
    for s in (1, -1):
        b.box((-3.99, s * 1.45, -0.12), (0.06, 0.20, 0.12), PAINT_LIGHT)
        b.box((-3.85, s * 1.25, 0.10), (0.30, 0.55, 0.22))
    # front fenders and the dark rubber mud flaps hanging from their front corners
    for s in (1, -1):
        b.box((3.86, s * 1.42, -0.66), (0.12, 0.64, 0.10))
        b.box((3.93, s * 1.46, -0.90), (0.035, 0.52, 0.40), PAINT_RUBBER)


def skirts(b):
    """Side skirts: the heavy ballistic front section and four thin rear panels per side (group ids
    10..13 left, 20..23 right, so damaged variants can leave panels off)."""
    for s in (1, -1):
        y0, y1 = (1.72, 1.84) if s > 0 else (-1.84, -1.72)
        b.group = 1 if s > 0 else 2
        b.prism_y([(1.42, -1.00), (3.72, -1.00), (3.96, -0.62), (3.96, -0.05), (1.42, -0.05)], y0, y1)
        xs = SKIRT_X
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


SKIRT_X = [1.40, 0.10, -1.20, -2.50, -3.72]
ROAD_X = [2.25, 1.45, 0.65, -0.15, -0.95, -1.75, -2.55]
WHEEL_R = 0.32
TRACK_T = 0.07
WHEEL_Z = G + TRACK_T + WHEEL_R
IDLER = (3.22, -1.10, 0.30)
SPROCKET = (-3.48, -1.04, 0.31)


def running_gear(b):
    for s in (1, -1):
        yo = s * 1.70          # outer face of the outer wheel
        yi = s * 1.12
        y_lo, y_hi = sorted((yi, yo))
        for x in ROAD_X:
            b.ring_tube((x, WHEEL_Z), 0.25, WHEEL_R, y_lo, y_hi, seg=10, paint=PAINT_RUBBER)
            b.cyl((x, yo - s * 0.02, WHEEL_Z), (x, yo + s * 0.005, WHEEL_Z), 0.25, seg=10)
            b.cyl((x, yo, WHEEL_Z), (x, yo + s * 0.05, WHEEL_Z), 0.10, seg=6)
        # idler (front) and drive sprocket (rear)
        ix, iz, ir = IDLER
        b.ring_tube((ix, iz), ir - 0.06, ir, y_lo, y_hi, seg=10, paint=PAINT_RUBBER)
        b.cyl((ix, yo - s * 0.02, iz), (ix, yo + s * 0.005, iz), ir - 0.06, seg=10)
        b.cyl((ix, yo, iz), (ix, yo + s * 0.05, iz), 0.09, seg=6, paint=PAINT_METAL)
        sx, sz, sr = SPROCKET
        for ya, yb in ((s * 1.62, s * 1.70), (s * 1.14, s * 1.22)):
            a, c = sorted((ya, yb))
            b.star_y((sx, sz), sr + 0.03, sr - 0.04, 9, a, c, PAINT_METAL)
        hub_a, hub_b = sorted((s * 1.18, s * 1.66))
        b.cyl((sx, hub_a, sz), (sx, hub_b, sz), 0.20, seg=10)
        b.cyl((sx, yo, sz), (sx, yo + s * 0.08, sz), 0.13, seg=8)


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
# Turret plan outlines (front centre -> left side -> rear centre). The front is the Abrams' wedge: from the recessed
# gun mantlet the armour cheeks run straight back to the sides at about 45 degrees, and they lean back (the top
# outline is 0.30 m behind the widest one); flat roof; the sides lean in a little; an undercut chin below.
T_CHIN = outline([(1.92, 0.0), (1.92, 0.40), (2.10, 0.44), (0.98, 1.72), (-1.95, 1.72), (-2.70, 1.46), (-2.92, 1.26), (-2.92, 0.0)])
T_LOW = outline([(2.00, 0.0), (2.00, 0.40), (2.42, 0.44), (1.15, 1.82), (-1.97, 1.82), (-2.74, 1.52), (-2.97, 1.30), (-2.97, 0.0)])
T_TOP = outline([(1.92, 0.0), (1.92, 0.40), (2.12, 0.44), (0.92, 1.68), (-1.92, 1.68), (-2.66, 1.44), (-2.88, 1.24), (-2.88, 0.0)])
T_Z0, T_ZM, T_Z1 = 0.06, 0.20, 0.90
SIDE_LEAN = (1.82 - 1.68) / (T_Z1 - T_ZM)          # the side leans in this many metres per metre of height


def side_y(z):
    """|y| of the turret side face at height z (between T_ZM and T_Z1)."""
    return 1.82 - SIDE_LEAN * (z - T_ZM)


# turret-side marking: the corner-bracket square (centre x, centre z, half size) and the team band (z range)
BRACKET = (-0.55, 0.455, 0.24)
BAND_Z = (0.715, 0.875)
BAND_X = (-1.85, 0.45)
L4 = (-1.86, -0.80, 0.50)
BRACKET_ARM, BRACKET_LW = 0.18, 0.08       # skirt stencil: centre x, baseline z, letter height


def turret(b):
    b.loft([[(x, y, T_Z0) for x, y in T_CHIN], [(x, y, T_ZM) for x, y in T_LOW], [(x, y, T_Z1) for x, y in T_TOP]])
    # under-bustle: the bustle's floor is higher than the turret's
    b.plan_z(outline([(1.4, 0), (1.4, 1.2), (-1.9, 1.2), (-1.9, 0)]), -0.02, outline([(1.4, 0), (1.4, 1.2), (-1.9, 1.2), (-1.9, 0)]), T_Z0 + 0.01)
    # gun mantlet / shield
    b.box((2.12, 0.0, GUN_Z), (0.34, 0.80, 0.62))
    b.box((2.31, 0.0, GUN_Z), (0.08, 0.44, 0.42))
    # coax MG port and the gunner's auxiliary sight
    b.box((2.30, 0.30, GUN_Z + 0.10), (0.06, 0.07, 0.07), PAINT_BLACK)
    # gunner's primary sight "doghouse" (right front of the roof) with its armoured doors
    b.box((1.62, -0.78, T_Z1 + 0.13), (0.06, 0.40, 0.16), PAINT_GLASS)
    b.box((1.40, -0.78, T_Z1 + 0.15), (0.46, 0.48, 0.30))
    # CITV (commander's independent thermal viewer) on the left front of the roof: a post and the head
    b.cyl((1.05, 0.62, T_Z1 - 0.01), (1.05, 0.62, T_Z1 + 0.22), 0.15, seg=10)
    b.box((1.05, 0.62, T_Z1 + 0.35), (0.40, 0.36, 0.28))
    b.box((1.26, 0.62, T_Z1 + 0.35), (0.03, 0.26, 0.18), PAINT_GLASS)
    commander(b)
    loader(b)
    # wind sensor mast and the antennas on the bustle corners
    b.group = G_ANT
    b.cyl((-2.55, 0.0, T_Z1), (-2.55, 0.0, T_Z1 + 0.45), 0.025, seg=6, paint=PAINT_METAL)
    b.box((-2.55, 0.0, T_Z1 + 0.47), (0.10, 0.10, 0.05), PAINT_METAL)
    for s in (1, -1):
        b.cyl((-2.30, s * 1.25, T_Z1), (-2.30, s * 1.25, T_Z1 + 0.22), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((-2.30, s * 1.25, T_Z1 + 0.22), (-2.30, s * 1.25, T_Z1 + 1.45), 0.010, seg=4, paint=PAINT_BLACK)
    b.group = 0
    # smoke grenade launchers at the front corners of the turret sides: a bracket and two rows of three tubes
    # pointing out, forward and up
    for s in (1, -1):
        b.box((0.80, s * (side_y(0.62) + 0.05), 0.62), (0.46, 0.10, 0.28))
        for pz in (0.55, 0.69):
            for px in (0.64, 0.80, 0.96):
                y0 = s * (side_y(pz) + 0.09)
                b.cyl((px, y0, pz), (px + 0.07, y0 + s * 0.17, pz + 0.07), 0.046, seg=6)
                b.cyl((px + 0.07, y0 + s * 0.17, pz + 0.07), (px + 0.075, y0 + s * 0.18, pz + 0.075), 0.03, seg=4,
                      paint=PAINT_BLACK)
    # bags hung on the turret sides behind the brackets (khaki and green), a strap round each
    for s in (1, -1):
        for x, ln, h, grp in ((-1.30, 0.32, 0.36, G_KHAKI), (-1.66, 0.34, 0.30, G_GREEN)):
            zc = 0.24 + h / 2
            b.group = grp
            b.box((x, s * (side_y(zc) + 0.10), zc), (ln, 0.20, h), PAINT_TARP)
        b.group = 0
    # handrails on the turret sides over the band
    for s in (1, -1):
        b.tube([(0.30, s * (side_y(0.88) + 0.06), 0.89), (-0.95, s * (side_y(0.88) + 0.06), 0.89)], 0.018)
    bustle_rack(b)


def bustle_rack(b):
    """Bustle rack crammed with stowage: packs and bags (khaki / green) inside, the big olive tarp roll on top."""
    rack = [(-2.96, 1.52), (-3.62, 1.52), (-3.62, -1.52), (-2.96, -1.52)]
    for z in (0.22, 0.80):
        b.tube([(x, y, z) for x, y in rack], 0.022)
    for x, y in rack[1:3] + [(-3.62, 0.75), (-3.62, 0.0), (-3.62, -0.75), (-3.28, 1.52), (-3.28, -1.52)]:
        b.cyl((x, y, 0.22), (x, y, 0.80), 0.022, seg=6, paint=PAINT_METAL)
    b.box((-3.29, 0.0, 0.21), (0.66, 3.04, 0.03), PAINT_METAL)
    packs = [(-1.20, 0.50, 0.46, G_KHAKI), (-0.66, 0.50, 0.40, G_GREEN), (-0.18, 0.40, 0.48, G_KHAKI),
             (0.26, 0.42, 0.38, G_GREEN), (0.72, 0.46, 0.46, G_KHAKI), (1.20, 0.46, 0.42, G_GREEN)]
    for i, (y, w, h, grp) in enumerate(packs):
        b.group = grp
        dx = 0.03 if i % 2 else -0.03
        b.box((-3.29 + dx, y, 0.23 + h / 2), (0.56, w, h), PAINT_TARP, rot_z=0.06 * (1 if i % 2 else -1))
    # a few smaller bags poking up between the packs and over the rear rail
    for y, grp in ((-0.92, G_GREEN), (0.02, G_KHAKI), (0.95, G_GREEN)):
        b.group = grp
        b.box((-3.50, y, 0.74), (0.26, 0.30, 0.18), PAINT_TARP, rot_z=0.2)
    # the rolled tarp on top, across the whole rack
    b.group = G_TARP
    b.cyl((-3.28, -1.42, 0.98), (-3.28, 1.42, 0.98), 0.21, seg=12, paint=PAINT_TARP)
    b.group = 0


def figure(b, x, y, z0, hands, lean=0.0):
    """A crew member up to the chest in his hatch: olive torso and arms, face, CVC helmet. z0 = bottom of the visible
    torso; hands = two (x, y, z) points the hands hold (the gun's grips)."""
    b.group = G_UNIFORM
    b.cyl((x, y, z0 - 0.08), (x + lean, y, z0 + 0.40), 0.19, 0.16, seg=8, paint=PAINT_TARP)
    b.box((x + lean, y, z0 + 0.38), (0.22, 0.46, 0.10), PAINT_TARP)
    sh = [(x + lean, y + 0.20, z0 + 0.36), (x + lean, y - 0.20, z0 + 0.36)]
    hs = sorted(hands, key=lambda p: -p[1])
    for (sx, sy, sz), (hx, hy, hz) in zip(sh, hs):
        ex, ey, ez = (sx + hx) / 2 + 0.02, (sy + hy) / 2 + (0.05 if sy > y else -0.05), min(sz, hz) - 0.10
        b.cyl((sx, sy, sz), (ex, ey, ez), 0.055, 0.05, seg=6, paint=PAINT_TARP)
        b.cyl((ex, ey, ez), (hx, hy, hz), 0.05, 0.045, seg=6, paint=PAINT_TARP)
    b.group = G_SKIN
    for hx, hy, hz in hands:
        b.box((hx, hy, hz), (0.07, 0.06, 0.07), PAINT_TARP)
    hx = x + lean * 1.1
    b.cyl((hx, y, z0 + 0.42), (hx, y, z0 + 0.62), 0.085, 0.080, seg=8, paint=PAINT_TARP)
    # CVC helmet: the shell, the crown and the ear cups
    b.group = G_HELMET
    b.cyl((hx - 0.01, y, z0 + 0.56), (hx - 0.01, y, z0 + 0.69), 0.118, 0.105, seg=8, paint=PAINT_TARP)
    b.cyl((hx - 0.01, y, z0 + 0.69), (hx - 0.01, y, z0 + 0.75), 0.105, 0.05, seg=8, paint=PAINT_TARP)
    for s in (1, -1):
        b.cyl((hx - 0.01, y + s * 0.10, z0 + 0.53), (hx - 0.01, y + s * 0.125, z0 + 0.53), 0.05, seg=5,
              paint=PAINT_TARP)
    b.group = 0


def commander(b):
    """Commander's cupola (right) with the vision blocks round it, its hatch standing open behind, the .50 M2 on its
    mount in front, and the commander up in the hatch on the gun."""
    x, y, z = -0.85, -0.70, T_Z1
    b.cyl((x, y, z - 0.01), (x, y, z + 0.11), 0.42, seg=16)
    b.cyl((x, y, z + 0.11), (x, y, z + 0.15), 0.36, 0.34, seg=14, caps=(True, False))
    for a in range(8):
        t = math.radians(-90 + a * 45)
        if abs(math.degrees(t)) > 170:
            continue
        b.box((x + 0.40 * math.cos(t), y + 0.40 * math.sin(t), z + 0.07), (0.06, 0.13, 0.07), PAINT_GLASS, rot_z=t)
    # hatch lid open, standing up behind the cupola
    b.cyl((x - 0.42, y, z + 0.46), (x - 0.36, y, z + 0.46), 0.34, seg=12)
    b.box((x - 0.39, y, z + 0.16), (0.10, 0.16, 0.10), PAINT_METAL)
    # M2 mount: post on the cupola's front, cradle, receiver, barrel with its flash hider, ammunition can
    mx = x + 0.38
    b.cyl((mx, y, z + 0.13), (mx, y, z + 0.44), 0.035, seg=6, paint=PAINT_METAL)
    b.box((mx, y, z + 0.47), (0.22, 0.14, 0.06), PAINT_METAL)
    b.box((mx + 0.02, y, z + 0.56), (0.66, 0.14, 0.14), PAINT_BLACK)
    b.cyl((mx + 0.35, y, z + 0.57), (mx + 1.25, y, z + 0.57), 0.024, seg=6, paint=PAINT_BLACK)
    b.cyl((mx + 0.33, y, z + 0.57), (mx + 0.80, y, z + 0.57), 0.042, seg=6, paint=PAINT_BLACK)
    b.cyl((mx + 1.20, y, z + 0.57), (mx + 1.30, y, z + 0.57), 0.034, seg=6, paint=PAINT_BLACK)
    b.box((mx + 0.04, y + 0.13, z + 0.52), (0.26, 0.12, 0.18), PAINT_METAL)
    # spade grips at the receiver's rear
    grips = [(mx - 0.33, y + 0.06, z + 0.56), (mx - 0.33, y - 0.06, z + 0.56)]
    for gx, gy, gz in grips:
        b.box((gx, gy, gz), (0.05, 0.03, 0.09), PAINT_BLACK)
    figure(b, x - 0.08, y, z + 0.14, [(gx - 0.04, gy, gz) for gx, gy, gz in grips], lean=0.05)


def loader(b):
    """Loader's hatch (left) slid open to the rear, the M240 on its pintle in front of it and the loader on it."""
    x, y, z = -0.55, 0.78, T_Z1
    # hatch ring and the lid, pushed back
    b.box((x, y, z + 0.03), (0.62, 0.62, 0.06))
    b.box((x - 0.58, y, z + 0.10), (0.80, 0.74, 0.07))
    b.box((x - 0.58, y, z + 0.145), (0.10, 0.64, 0.04), PAINT_METAL)
    # M240 pintle and gun, a little out towards the side
    px, py = x + 0.48, y + 0.12
    b.cyl((px, py, z), (px, py, z + 0.34), 0.03, seg=6, paint=PAINT_METAL)
    b.box((px, py, z + 0.40), (0.48, 0.09, 0.11), PAINT_BLACK)
    b.cyl((px + 0.22, py, z + 0.41), (px + 0.85, py, z + 0.41), 0.020, seg=5, paint=PAINT_BLACK)
    b.box((px - 0.32, py, z + 0.37), (0.20, 0.06, 0.10), PAINT_BLACK)            # stock
    b.box((px + 0.02, py - 0.10, z + 0.36), (0.16, 0.10, 0.12), PAINT_METAL)     # ammunition box
    grip = (px - 0.12, py, z + 0.34)
    figure(b, x - 0.02, y, z + 0.10, [grip, (px + 0.10, py - 0.02, z + 0.38)], lean=0.06)


def laser_mast():
    """The Trophy launcher, on a mast at the LASER bone (the Paladin's point-defence laser fires from there): base
    plate on the bustle roof, a braced post, the launcher head with its aperture at the bone; small and in sand. In
    model metres like the turret; exported on the LASER bone."""
    b = Builder("LASER")
    x, y, zt = LASER.x, LASER.y, LASER.z
    z0 = T_Z1
    b.box((x - 0.04, y, z0 + 0.02), (0.40, 0.36, 0.04), PAINT_METAL)
    b.cyl((x - 0.08, y, z0 + 0.03), (x - 0.08, y, zt - 0.12), 0.06, seg=8)
    for dy in (-0.14, 0.14):
        b.cyl((x - 0.20, y + dy, z0 + 0.04), (x - 0.08, y + dy * 0.2, zt - 0.38), 0.02, seg=5, paint=PAINT_METAL)
    b.cyl((x - 0.08, y, zt - 0.14), (x - 0.08, y, zt - 0.09), 0.13, seg=10)                     # turntable
    b.box((x - 0.08, y, zt - 0.01), (0.38, 0.26, 0.15))                                         # launcher head
    b.box((x - 0.18, y, zt + 0.09), (0.20, 0.22, 0.06))                                         # magazine lid
    b.box((x + 0.115, y, zt), (0.02, 0.18, 0.09), PAINT_BLACK)                                  # aperture
    return b


def gun(b):
    """M256 120 mm smoothbore with a thick thermal sleeve in sections with clamp collars, a plain dark muzzle; the
    three bands near the muzzle are the team-colour mesh (or dark, with --hc brackets)."""
    z = GUN_Z
    segs = [(2.25, 2.95, 0.180), (2.95, 3.03, 0.195), (3.03, 4.20, 0.170), (4.20, 4.28, 0.183),
            (4.28, 5.40, 0.162), (5.40, 5.48, 0.175), (5.48, MUZZLE_X - 0.14, 0.155)]
    for x0, x1, r in segs:
        b.cyl((x0, 0, z), (x1, 0, z), r, seg=12, paint=PAINT_BODY)
    b.cyl((MUZZLE_X - 0.14, 0, z), (MUZZLE_X, 0, z), 0.158, seg=12, paint=PAINT_BLACK)
    if HC_BRACKETS:
        for xc in GUN_BANDS:
            b.cyl((xc - 0.055, 0, z), (xc + 0.055, 0, z), 0.164, seg=12, paint=PAINT_BLACK)


GUN_BANDS = (5.78, 6.06, 6.34)


# ============================================================================================ team colour
def _glyph_rects(ch):
    """The bits of a style.FONT glyph merged into horizontal runs: (col0, col1, row) with row 0 at the top."""
    g = style.FONT[ch]
    out = []
    for r in range(5):
        c = 0
        while c < 3:
            if g[r * 3 + c] == "1":
                c0 = c
                while c < 3 and g[r * 3 + c] == "1":
                    c += 1
                out.append((c0, c, r))
            else:
                c += 1
    return out


def housecolor_parts():
    """Team colour, the way Zero Hour does it: meshes named HOUSECOLOR* get their diffuse recoloured.
    HC_TUR (turret, bone HOUSECOLOR01), HC_GUN (gun, HOUSECOLOR02), HC_HULL (chassis, HOUSECOLOR03)."""
    tur, gunb, hul = Builder("HC_TUR"), Builder("HC_GUN"), Builder("HC_HULL")
    if not HC_BRACKETS:
        # a band along the top of each turret side, over the brackets
        style.hc_board(tur, BAND_X[0], BAND_X[1], BAND_Z[0], BAND_Z[1], side_y(BAND_Z[0]), t=0.014, lean=SIDE_LEAN)
        # the marker panel wrapped round the middle of the tarp roll, and two straps
        tur.cyl((-3.28, -0.46, 0.98), (-3.28, 0.46, 0.98), 0.222, seg=12, paint=PAINT_TARP)
        for yc in (-1.02, 1.02):
            tur.cyl((-3.28, yc - 0.06, 0.98), (-3.28, yc + 0.06, 0.98), 0.220, seg=12, paint=PAINT_TARP)
        # the three bands on the thermal sleeve
        for xc in GUN_BANDS:
            gunb.cyl((xc - 0.055, 0, GUN_Z), (xc + 0.055, 0, GUN_Z), 0.164, seg=12, paint=PAINT_BODY)
    else:
        # comparison option: the corner brackets (turret) and the L4 (skirts) as team-coloured boards
        bx, bz, h = BRACKET
        arm, lw = BRACKET_ARM, BRACKET_LW
        for s in (1, -1):
            for cx in (-1, 1):
                for cz in (-1, 1):
                    xo, zo = bx + cx * h, bz + cz * h     # the corner
                    xa, xb = sorted((xo, xo - cx * arm))
                    za, zb = sorted((zo, zo - cz * lw))
                    style.hc_board(tur, xa, xb, za, zb, side_y(za), t=0.012, side=(s,), lean=SIDE_LEAN)
                    xa, xb = sorted((xo, xo - cx * lw))
                    za, zb = sorted((zo - cz * lw, zo - cz * arm))
                    style.hc_board(tur, xa, xb, za, zb, side_y(za), t=0.012, side=(s,), lean=SIDE_LEAN)
        xc, z0, hh = L4
        cell = hh / 5
        width = 7 * cell
        for s in (1, -1):
            hul.group = 12 if s > 0 else 22       # the skirt panel it is painted on (variants drop it with it)
            for i, ch in enumerate("L4"):
                for c0, c1, r in _glyph_rects(ch):
                    u0, u1 = -width / 2 + (i * 4 + c0) * cell, -width / 2 + (i * 4 + c1) * cell
                    # u runs to the viewer's right: -x on the left side (+y), +x on the right side
                    xa, xb = sorted((xc - s * u0, xc - s * u1))
                    za, zb = z0 + hh - (r + 1) * cell, z0 + hh - r * cell
                    style.hc_board(hul, xa, xb, za, zb, 1.79, t=0.012, side=(s,))
    return tur, gunb, hul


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


# ============================================================================================ main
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
    hc_tur, hc_gun, hc_hull = housecolor_parts()
    # bake order = abrams_sand_paint's OBJ_* ids: CHASSIS, TURRET, BARREL01, HC_TUR, HC_GUN, LASER, HC_HULL
    builders = [ch, tu, ba, hc_tur, hc_gun, laser_mast()]
    if len(hc_hull.bm.faces):
        builders.append(hc_hull)
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", -1).to_object(M), tread("TREADSR01", 1).to_object(M)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)
    by = {o.name: o for o in body + treads}
    for name in ("HC_TUR", "HC_GUN"):
        if not len(by[name].data.polygons):
            body.remove(by[name])
            del by[name]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=12.0)
    obj_ids = {o.name: i for i, o in enumerate(body)}
    geo = dict(S=S, pivot=list(ORIGIN), G=G, muzzle_x=MUZZLE_X, wheel_z=WHEEL_Z, road_x=ROAD_X,
               idler=list(IDLER), sprocket=list(SPROCKET), t_z1=T_Z1, side_lean=SIDE_LEAN, bracket=list(BRACKET),
               band_z=list(BAND_Z), l4=list(L4), bracket_arm=BRACKET_ARM, bracket_lw=BRACKET_LW, skirt_x=SKIRT_X, gun_bands=list(GUN_BANDS), hc_option=args.hc,
               obj_ids=obj_ids,
               hits={"damaged": [13, 21, [-0.9, 1.4, 0.6, 0.55], [2.6, -1.2, -0.2, 0.5]],
                     "hulk": [11, 12, 20, 22, [0.0, 0.0, 0.0, 1.4], [-3.0, 0.0, 0.0, 0.9]]})
    # the bakes, so the paint can be tuned without baking again (python abrams_sand_paint.py bake.npz <dir>)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Abrams": asp.paint(maps, geo, "new")[0],
        "RM_Abrams_D": asp.paint(maps, geo, "damaged")[0],
        "RM_Abrams_D1": asp.paint(maps, geo, "hulk")[0],
        "RM_AbramsHC": asp.paint(maps, geo, "hc")[0],
        "RM_AbramsHC_D": asp.paint(maps, geo, "hc_damaged")[0],
        "RM_AbramsTrack": abrams_paint.track_texture(),
        "RM_AbramsTrack_D": abrams_paint.track_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads, 35.0)

    # team colour: the Paladin has three HOUSECOLOR bones: 01 on the turret, 02 on the barrel, 03 on the chassis
    hc_map = [(n, mesh, bone) for n, mesh, bone in (("HC_TUR", "HOUSECOLOR01", "HOUSECOLOR01"),
                                                     ("HC_GUN", "HOUSECOLOR02", "HOUSECOLOR02"),
                                                     ("HC_HULL", "HOUSECOLOR03", "HOUSECOLOR03")) if n in by]

    def parts(texture, hc_texture, track_texture_name, chassis, turret_ob, hcs=None, shift=None):
        hcs = hcs or {}
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body", texture=texture + ".tga"),
             dict(object=turret_ob, name="TURRET01", bone="TURRET01", kind="body", texture=texture + ".tga"),
             dict(object=by["BARREL01"], name="BARREL01", bone="BARREL01", kind="body", texture=texture + ".tga"),
             dict(object=by["LASER"], name="LASER", bone="LASER", kind="body", texture=texture + ".tga"),
             dict(object=by["TREADSL01"], name="TREADSL01", bone="TREADSL01", kind="tread", texture=track_texture_name + ".tga"),
             dict(object=by["TREADSR01"], name="TREADSR01", bone="TREADSR01", kind="tread", texture=track_texture_name + ".tga")]
        for obj, mesh, bone in hc_map:
            p.append(dict(object=hcs.get(obj, by[obj]), name=mesh, bone=bone, kind="housecolor",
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

    def variant(src, name, drop):
        c = rmlib.copy_object(by[src], name)
        rmlib.drop_groups(c, drop)
        return c

    report = []
    # intact
    n = rmlib.export_w3d(os.path.join(out_w3d, "avpaladin.w3d"), "AVPALADIN", orig["AVPALADIN"].pivots,
                         parts("RM_Abrams", "RM_AbramsHC", "RM_AbramsTrack", by["CHASSIS"], by["TURRET"]))
    report.append(("avpaladin", n))
    # damaged (REALLYDAMAGED and RUBBLE): scorched, two skirt panels and the antennas gone, the crew still up.
    # EA's damaged Paladin is the same model 1.09 units further back (all its bones moved): so is this one, so the
    # turret still turns about its own centre
    dpiv = {p["name"]: p for p in orig["AVPALADIN_D"].pivots}
    shift = Matrix.Translation((dpiv["CHASSIS"]["t"][0] - piv["CHASSIS"]["t"][0], 0.0, 0.0))
    ch_d = variant("CHASSIS", "CHASSIS_D", {13, 21})
    tu_d = variant("TURRET", "TURRET_D", {G_ANT})
    hcs_d = {"HC_HULL": variant("HC_HULL", "HC_HULL_D", {13, 21})} if "HC_HULL" in by else {}
    n = rmlib.export_w3d(os.path.join(out_w3d, "avpaladin_d.w3d"), "AVPALADIN_D", orig["AVPALADIN_D"].pivots,
                         parts("RM_Abrams_D", "RM_AbramsHC_D", "RM_AbramsTrack_D", ch_d, tu_d, hcs_d, shift))
    report.append(("avpaladin_d", n))
    # hulk (DeadPaladinHulk): hull only, burnt out, most rear skirt panels gone, tracks as plain meshes
    ch_h = variant("CHASSIS", "CHASSIS_H", {11, 12, 13, 20, 22})
    hulk = [dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture="RM_Abrams_D1.tga"),
            dict(object=by["TREADSL01"], name="TRACKL", bone="CHASSIS", kind="body", texture="RM_AbramsTrack_D.tga"),
            dict(object=by["TREADSR01"], name="TRACKR", bone="CHASSIS", kind="body", texture="RM_AbramsTrack_D.tga")]
    n = rmlib.export_w3d(os.path.join(out_w3d, "avpaladin_d1.w3d"), "AVPALADIN_D1", orig["AVPALADIN_D1"].pivots, hulk)
    report.append(("avpaladin_d1", n))
    # flying turret (OCL_PaladinTankDeathEffect) with its stowage, without the crew and the antennas; and the barrel
    tu_deb = variant("TURRET", "TURRET_DEB", set(G_CREW) | {G_ANT})
    n = debris(os.path.join(out_w3d, "avpaladin_d2.w3d"), "AVPALADIN_D2",
               [tu_deb, by["LASER"]] + ([by["HC_TUR"]] if "HC_TUR" in by else []), DEBRIS_TURRET, "RM_Abrams_D1.tga")
    report.append(("avpaladin_d2", n))
    n = debris(os.path.join(out_w3d, "avpaladin_d3.w3d"), "AVPALADIN_D3",
               [by["BARREL01"]] + ([by["HC_GUN"]] if "HC_GUN" in by else []), DEBRIS_BARREL, "RM_Abrams_D1.tga")
    report.append(("avpaladin_d3", n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "preview", "abrams.blend"))


main()
