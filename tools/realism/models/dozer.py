"""Armoured D9-class military bulldozer for the realism mod: replaces the look of the USA Dozer (model AVCONSTDOZ_A
for AmericaVehicleDozer and the AirF_, Boss_, Lazr_ and SupW_ dozers; GLA's AVCONSTDOZ is not touched).

    blender -b --factory-startup --python dozer.py -- --orig <dir with avconstdoz*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avconstdoz_a.w3d, avconstdoz_ad.w3d (REALLYDAMAGED / RUBBLE), avconstdoz_d1.w3d (the hulk,
AmericaDeadDozerHulk), avconstdoz_d2..d5.w3d (debris of OCL_AmericaDozerExplode: an idler wheel, the blade, a push
arm, the exhaust stack), <out>/Art/Textures/RM_Dozer*.dds, <out>/build-report-dozer.txt and previews plus the scene
in <out>/preview-dozer. Generic vehicle: no brand names or logos, generic markings only.

The bones are the original's (read from --orig at build time, written back unchanged). EA's dozer is a wheel
loader-like machine: four TIRE bones (spun and steered by W3DTruckDraw), ARMS (lift arms) and BUCKET, with the
digging animation AVCONSTDOZ_A.AVCONSTDOZ_A (PREATTACK_A) inside the model file. That animation is ours here: the
new files carry their own animation chunk (same name, 151 frames at 30 fps like the original, so the INI's
TRANS_DIGGING timing is unchanged), which lowers the blade into the ground, pushes, lifts the load with the blade
rolled back and comes back to the rest pose. The arms turn about the push-arm trunnions on the track frames and the
blade about its push-arm pins (rotation channels plus the matching translation channels on the same ARMS / BUCKET
bones), not about EA's loader pivots, so the D9 linkage moves the way a dozer's does.

Built in metres (x forward, y left, z up, origin = the model origin on the ground) and scaled by S = 4.0 game units
per metre: blade 4.26 m wide (17.0 units; the original is 17.3 wide), cab roof 3.96 m (15.8; original 15.9), 7.85 m
from the blade's cutting edge to the ripper (31.4). The TIRE bones become the track idlers: their axis height
(0.84 m) and spacing (3.23 m) are those of a D9's front and rear idler; the tracks keep the real D9 gauge
(2.26 m), so the idler discs sit on the bones' spin axis but nearer the hull than the bones (a wheel spins about
its bone's y axis wherever it is along it). The elevated drive sprocket, the tracks and the idler rims are static
(W3DTruckDraw spins only the four TIRE bones); the idler discs spin with the vehicle's speed.

Compromises (bones fixed): the exhaust stack rises behind the cab (EXHAUSTFX01 is there, 4 m up), not on the hood
as on a stock D9; the dirt effect bones DIRTFX01/02 are about 2 m ahead of the blade (they belong to EA's bucket
lip); the front idler discs are steered by W3DTruckDraw (FrontWheelTurnAngle 30 in the locomotor), so they are
small discs inside the track loop, where a steering swing stays hidden in the track.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import dozer_paint  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_LIGHT)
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

S = 4.0                       # game units per metre
TRACK_U_PER_UNIT = 0.262      # track texture repeats per game unit (4 shoes of 0.24 m per repeat)
M = Matrix.Scale(S, 4)
NAMES = ("AVCONSTDOZ_A", "AVCONSTDOZ_AD", "AVCONSTDOZ_D1", "AVCONSTDOZ_D2", "AVCONSTDOZ_D3", "AVCONSTDOZ_D4",
         "AVCONSTDOZ_D5")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["AVCONSTDOZ_A"].pivots}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


# ---- running gear (metres). The idlers sit on the TIRE bones' spin axes (x, z), the tracks at the D9's gauge.
FI = bone_m("TIRE01")                       # front idler axis (x -0.39, z 0.84)
RI = bone_m("TIRE03")                       # rear idler axis (x -3.62)
TRK_Y0, TRK_Y1 = 0.80, 1.46                 # track shoes (0.66 m wide), centre 1.13 m: gauge 2.26 m
TRK_YC = (TRK_Y0 + TRK_Y1) / 2
TRK_T = 0.11                                # shoe plate with its grouser
IDL_OUT = 0.70                              # idler + track: the idlers ride a little above the ground line
IDL_R = IDL_OUT - TRK_T                     # idler rim
DISC_R = 0.36                               # the spinning disc (TIRE meshes) inside the rim
SPROCKET = (-2.85, 1.66, 0.46)              # elevated drive sprocket: centre x, z, pitch radius
ROLLER_X = [-1.18, -1.60, -2.02, -2.44, -2.86]
ROLLER_R = 0.17
# ---- body
FENDER_Z = 2.30
# fender side profiles (x, z): low over the front idler (the hood side and its emblem stay in view), up to the cab
FENDER_TOP = [(0.55, 1.82), (0.55, 1.90), (-0.45, 1.90), (-0.80, FENDER_Z + 0.08), (-3.90, FENDER_Z + 0.08),
              (-3.90, FENDER_Z), (-0.80, FENDER_Z), (-0.45, 1.82)]
FENDER_EDGE = [(0.55, 1.76), (0.55, 1.90), (-0.45, 1.90), (-0.80, FENDER_Z + 0.08), (-3.90, FENDER_Z + 0.08),
               (-3.90, FENDER_Z - 0.08), (-0.80, FENDER_Z - 0.08), (-0.45, 1.76)]
CAB_X0, CAB_X1, CAB_Z0, CAB_Z1 = -1.00, -2.62, 2.38, 3.88
HOOD_X0, HOOD_X1, HOOD_Z = 0.70, CAB_X0, 2.85
# ---- blade and push arms (rest pose = the original's: the blade carried 0.25 m off the ground)
BLADE_XC, BLADE_ZB, BLADE_H = 2.80, 0.25, 1.93     # cutting edge x, blade bottom, blade height
BLADE_HALF, WING_Y = 2.13, 1.72                     # half width; the semi-U wings start at +-1.72 m
PIN = Vector((BLADE_XC - 0.62, 0.0, BLADE_ZB + 0.25))   # push-arm pins on the blade back (blade pitch axis)
TRUNNION = Vector((-1.45, 0.0, 0.70))               # push-arm trunnions on the track roller frames (arm lift axis)
ARM_Y, ARM_W = 1.64, 0.22
LIFT_MOUNT = Vector((0.90, 1.02, 2.45))             # lift cylinders: barrel mount on the radiator guard
LIFT_PIN = Vector((BLADE_XC - 0.58, 1.02, BLADE_ZB + 1.53))   # rod eye on the blade back
STACK = bone_m("EXHAUSTFX01")                       # exhaust stack top (behind the cab)

# face groups (variants drop them)
G_CAGE_FL, G_CAGE_FR, G_CAGE_L, G_CAGE_R = 10, 11, 12, 13
G_LIGHTS = 14
G_ARM_L, G_ARM_R = 1, 2


# ============================================================================================ helpers
def bar(b, p0, p1, w, h0, h1, y, paint=PAINT_BODY):
    """Rectangular beam in an x-z plane from p0 to p1 (x, z), width w across y (centre y), heights h0 / h1."""
    def ring(p, h):
        return [(p[0], y - w / 2, p[1] - h / 2), (p[0], y + w / 2, p[1] - h / 2),
                (p[0], y + w / 2, p[1] + h / 2), (p[0], y - w / 2, p[1] + h / 2)]
    b.loft([ring(p0, h0), ring(p1, h1)], paint)


def ycyl(b, x, z, y0, y1, r, seg=12, paint=PAINT_BODY):
    """Cylinder along y (wheels, pins, hubs)."""
    b.cyl((x, y0, z), (x, y1, z), r, seg=seg, paint=paint)


def track_path():
    """Outer surface of the track loop (x, z), clockwise seen from +y: the convex hull of the front idler, the
    rear idler and the elevated sprocket, plus the ground line under the rollers (the D9's triangle)."""
    circles = [(FI.x, FI.z, IDL_OUT), (RI.x, RI.z, IDL_OUT), (SPROCKET[0], SPROCKET[1], SPROCKET[2] + 0.04 + TRK_T)]
    circles += [(x, TRK_T + ROLLER_R, ROLLER_R + TRK_T) for x in (ROLLER_X[0], ROLLER_X[-1])]
    pts = []
    for cx, cz, r in circles:
        for i in range(32):
            a = 2 * math.pi * i / 32 + 0.01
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
    hull = (lower[:-1] + upper[:-1])[::-1]
    out = []
    for a, c in zip(hull, hull[1:] + hull[:1]):
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.5))
        for k in range(n):
            out.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
    return out


def track(name):
    """The left track as a closed band (outer face with the grousers, inner face, both edges); U along the band.
    The right one is the same band moved across (it is symmetric about its own centre)."""
    b = Builder(name)
    path = track_path()
    n = len(path)
    normals = []
    for i in range(n):
        p0, p2 = path[i - 1], path[(i + 1) % n]
        tx, tz = p2[0] - p0[0], p2[1] - p0[1]
        l = math.hypot(tx, tz) or 1
        normals.append((-tz / l, tx / l))
    inner = [(p[0] + nx * TRK_T, p[1] + nz * TRK_T) for p, (nx, nz) in zip(path, normals)]
    ya, yb = TRK_Y0, TRK_Y1
    u = [0.0]
    for i in range(1, n + 1):
        a, c = path[i - 1], path[i % n]
        u.append(u[-1] + math.hypot(c[0] - a[0], c[1] - a[1]) * S * TRACK_U_PER_UNIT)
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


# ============================================================================================ chassis
def undercarriage(b):
    for s in (1, -1):
        ya, yb = sorted((s * (TRK_Y0 + 0.06), s * (TRK_Y1 - 0.06)))
        yc = s * TRK_YC
        # track roller frame (box beam between the idlers), bogies and rollers under it
        b.box((-2.00, yc, 0.66), (2.80, 0.50, 0.56))
        b.box((-2.00, yc, 0.98), (2.40, 0.40, 0.10), PAINT_METAL)          # top guiding rail
        for bx in (-1.39, -2.23, -2.86):
            b.box((bx, yc, 0.40), (0.55 if bx > -2.8 else 0.30, 0.44, 0.16), PAINT_METAL)
        for x in ROLLER_X:
            ycyl(b, x, TRK_T + ROLLER_R, ya, yb, ROLLER_R, seg=10, paint=PAINT_METAL)
        # idler yokes and recoil housing at the front of the roller frame
        b.box((FI.x - 0.30, yc, FI.z), (0.60, 0.30, 0.22), PAINT_METAL)
        b.box((RI.x + 0.30, yc, RI.z), (0.60, 0.30, 0.22), PAINT_METAL)
        # elevated sprocket: segment ring with teeth, hub, and the final drive housing inboard
        sx, sz, sr = SPROCKET
        lo, hi = sorted((s * 1.00, s * 1.26))
        b.star_y((sx, sz), sr + 0.05, sr - 0.03, 13, lo, hi, PAINT_METAL)
        lo, hi = sorted((s * 0.88, s * 1.38))
        ycyl(b, sx, sz, lo, hi, 0.30, seg=14, paint=PAINT_METAL)
        lo, hi = sorted((s * 1.38, s * 1.44))
        ycyl(b, sx, sz, lo, hi, 0.18, seg=10, paint=PAINT_METAL)
        lo, hi = sorted((s * 0.62, s * 0.90))
        ycyl(b, sx, sz, lo, hi, 0.42, seg=16)
        # pivot shaft housing between the main frame and the roller frame, and the push-arm trunnion on it
        lo, hi = sorted((s * 0.70, s * 0.90))
        ycyl(b, -2.10, 0.78, lo, hi, 0.20, seg=10)
        lo, hi = sorted((s * 1.36, s * 1.53))
        ycyl(b, TRUNNION.x, TRUNNION.z, lo, hi, 0.17, seg=12, paint=PAINT_METAL)
        b.box((TRUNNION.x, s * 1.40, TRUNNION.z), (0.40, 0.12, 0.34))


def idler_rims(b):
    """The four idler rims (static, the track runs on them); the spinning discs are the TIRE meshes."""
    for x in (FI.x, RI.x):
        for s in (1, -1):
            lo, hi = sorted((s * (TRK_Y0 + 0.07), s * (TRK_Y1 - 0.07)))
            b.ring_tube((x, FI.z), DISC_R + 0.01, IDL_R, lo, hi, seg=18, paint=PAINT_METAL)


def hull(b):
    # main frame between the tracks, the crankcase guard under the nose, the rear frame
    b.prism_y([(-3.86, 0.52), (0.55, 0.52), (0.95, 0.92), (0.95, 1.50), (-3.86, 1.50)], -0.78, 0.78)
    b.box((0.80, 0.0, 0.58), (0.50, 1.40, 0.08), PAINT_METAL)
    # radiator guard: armoured frame with the grille, two work lights on top, lift-cylinder brackets on its sides
    b.box((0.86, 0.0, 1.98), (0.32, 1.86, 1.12))
    b.box((0.86, 0.0, 2.62), (0.34, 1.90, 0.18))
    b.box((1.025, 0.0, 1.98), (0.02, 1.50, 0.90), PAINT_GRILLE)
    for s in (1, -1):
        b.box((0.92, s * 0.60, 2.81), (0.18, 0.30, 0.20))
        b.box((1.02, s * 0.60, 2.81), (0.02, 0.24, 0.15), PAINT_LIGHT)
        b.box((LIFT_MOUNT.x - 0.04, s * 0.99, LIFT_MOUNT.z), (0.30, 0.14, 0.30), PAINT_METAL)
        lo, hi = sorted((s * 0.92, s * 1.10))
        ycyl(b, LIFT_MOUNT.x, LIFT_MOUNT.z, lo, hi, 0.07, seg=8, paint=PAINT_METAL)
    # armoured engine hood: vertical sides, chamfered top edges, louvred side panels, intake grille on top
    def sec(x, top):
        return [(x, -0.92, 1.45), (x, 0.92, 1.45), (x, 0.92, top - 0.26), (x, 0.70, top), (x, -0.70, top),
                (x, -0.92, top - 0.26)]
    b.loft([sec(HOOD_X0, HOOD_Z - 0.06), sec(HOOD_X1 + 0.02, HOOD_Z)])
    for s in (1, -1):
        b.box((-0.55, s * 0.93, 2.30), (0.50, 0.03, 0.46), PAINT_GRILLE)   # louvres (the emblem is ahead of them)
        # hand rail along the hood top edge
        b.tube([(0.55, s * 0.74, HOOD_Z - 0.06), (0.55, s * 0.74, HOOD_Z + 0.10), (-0.85, s * 0.74, HOOD_Z + 0.12),
                (-0.85, s * 0.74, HOOD_Z)], 0.035)
    b.box((-0.30, 0.0, HOOD_Z - 0.015), (0.85, 0.95, 0.04), PAINT_GRILLE)
    b.box((-0.30, 0.0, HOOD_Z + 0.01), (0.95, 1.05, 0.02))
    for s in (1, -1):   # lifting eyes
        b.box((0.42, s * 0.45, HOOD_Z + 0.03), (0.10, 0.04, 0.10), PAINT_METAL)
    # fenders over the tracks (stepped down at the front over the idlers), rear fuel tank, rear plate
    for s in (1, -1):
        lo, hi = sorted((s * 0.74, s * 1.52))
        b.prism_y(FENDER_TOP, lo, hi)
        lo, hi = sorted((s * 1.50, s * 1.54))
        b.prism_y(FENDER_EDGE, lo, hi)
    tank_o = outline([(-2.66, 0.0), (-2.66, 0.78), (-3.70, 0.78), (-3.82, 0.66), (-3.82, 0.0)])
    tank_t = outline([(-2.66, 0.0), (-2.66, 0.70), (-3.62, 0.70), (-3.74, 0.58), (-3.74, 0.0)])
    b.plan_z(tank_o, 1.50, tank_t, 2.50)
    b.cyl((-3.40, 0.42, 2.50), (-3.40, 0.42, 2.58), 0.08, seg=8, paint=PAINT_METAL)      # filler cap
    b.box((-3.86, 0.0, 1.10), (0.08, 1.56, 1.20))
    for s in (1, -1):
        b.box((-3.85, s * 0.66, 2.25), (0.06, 0.16, 0.10), PAINT_LIGHT)
        b.box((-3.83, s * 0.66, 2.36), (0.10, 0.22, 0.04), PAINT_METAL)
    # step ladder and grab handle on the left at the cab door
    for k in range(4):
        z = 1.10 + 0.30 * k
        b.box((-1.15, 1.58, z), (0.40, 0.10, 0.03), PAINT_METAL)
    for x in (-0.95, -1.35):
        b.cyl((x, 1.58, 1.02), (x, 1.58, FENDER_Z), 0.02, seg=5, paint=PAINT_METAL)


def cab(b):
    """Armoured cab: thick plate box with chamfered roof edge, small armoured-glass slits, a heavy roof plate, the
    roof hatch and work lights, and the slat cage around the front and the sides."""
    lo = outline([(CAB_X0, 0.0), (CAB_X0, 1.30), (CAB_X1, 1.30), (CAB_X1, 0.0)])
    hi = outline([(CAB_X0 - 0.12, 0.0), (CAB_X0 - 0.12, 1.18), (CAB_X1, 1.18), (CAB_X1, 0.0)])
    b.plan_z(lo, CAB_Z0, hi, CAB_Z1)
    b.box(((CAB_X0 + CAB_X1) / 2 - 0.05, 0.0, CAB_Z1 + 0.04), (1.72, 2.48, 0.08))
    # window slits in armoured frames: two in front, two per side, one at the back
    slope = math.atan2(0.12, CAB_Z1 - CAB_Z0)
    zw = 3.30
    xf = CAB_X0 - 0.12 * (zw - CAB_Z0) / (CAB_Z1 - CAB_Z0)
    for s in (1, -1):
        b.box((xf + 0.02, s * 0.50, zw), (0.08, 0.90, 0.36), PAINT_BODY, rot_y=-slope)
        b.box((xf + 0.05, s * 0.50, zw), (0.04, 0.76, 0.24), PAINT_GLASS, rot_y=-slope)
        ys = 1.30 - 0.12 * (zw - CAB_Z0) / (CAB_Z1 - CAB_Z0)
        for x in (-1.45, -2.20):
            b.box((x, s * (ys + 0.02), zw), (0.66, 0.08, 0.34))
            b.box((x, s * (ys + 0.05), zw), (0.54, 0.04, 0.22), PAINT_GLASS)
    b.box((CAB_X1 - 0.02, 0.0, 3.35), (0.08, 1.00, 0.30))
    b.box((CAB_X1 - 0.05, 0.0, 3.35), (0.04, 0.86, 0.20), PAINT_GLASS)
    # door handle and hinges (left side, the ladder side)
    for z in (2.70, 3.55):
        b.box((-1.24, 1.30, z), (0.12, 0.04, 0.10), PAINT_METAL)
    b.box((-2.00, 1.305, 2.95), (0.16, 0.04, 0.04), PAINT_METAL)
    # roof: hatch, armoured air-conditioning box, work lights, beacon, antennas
    zr = CAB_Z1 + 0.08
    b.cyl((-2.05, -0.55, zr), (-2.05, -0.55, zr + 0.08), 0.32, seg=14)
    b.box((-2.25, 0.50, zr + 0.13), (0.55, 0.80, 0.26))
    b.box((-2.25, 0.50, zr + 0.27), (0.45, 0.66, 0.02), PAINT_GRILLE)
    b.group = G_LIGHTS
    for x, face in ((-1.06, 1), (-2.62, -1)):
        for s in (1, -1):
            b.box((x, s * 0.95, zr + 0.10), (0.22, 0.32, 0.22))
            b.box((x + face * 0.115, s * 0.95, zr + 0.10), (0.02, 0.26, 0.16), PAINT_LIGHT)
    b.group = 0
    b.cyl((-1.55, -0.95, zr), (-1.55, -0.95, zr + 0.10), 0.07, seg=8, paint=PAINT_LIGHT)
    for y in (0.95, 0.15):
        b.cyl((-2.50, y, zr), (-2.50, y, zr + 0.10), 0.04, seg=6, paint=PAINT_METAL)
        b.cyl((-2.50, y, zr + 0.10), (-2.50, y, zr + 1.00), 0.018, seg=4, paint=PAINT_BLACK)
    cage(b)


def cage(b):
    """Slat armour: a frame of tubes with flat horizontal slats on both cab sides, and bar grilles in front of the
    windscreen slits standing on the hood. Each panel is its own group (the damaged dozer has lost some)."""
    zs0, zs1 = FENDER_Z + 0.08, 3.78
    xs = (-0.92, -1.82, -2.72)
    for s, g in ((1, G_CAGE_L), (-1, G_CAGE_R)):
        b.group = g
        y = s * 1.49
        for x in xs:
            b.cyl((x, y, zs0), (x, y, zs1), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((xs[0], y, zs1), (xs[-1], y, zs1), 0.05, seg=6, paint=PAINT_METAL)
        for k in range(7):
            z = 2.58 + 0.185 * k
            b.box(((xs[0] + xs[-1]) / 2, y, z), (abs(xs[-1] - xs[0]), 0.035, 0.085), PAINT_METAL)
        for x in (-1.20, -2.45):     # stand-off brackets to the cab side
            b.box((x, s * 1.34, zs1 - 0.05), (0.06, 0.30, 0.05), PAINT_METAL)
            b.box((x, s * 1.40, 2.70), (0.06, 0.18, 0.05), PAINT_METAL)
    for s, g in ((1, G_CAGE_FL), (-1, G_CAGE_FR)):
        b.group = g
        x = CAB_X0 + 0.18
        y0, y1 = s * 0.06, s * 1.40
        b.cyl((x, y0, HOOD_Z), (x, y0, zs1), 0.045, seg=6, paint=PAINT_METAL)
        b.cyl((x, y1, FENDER_Z + 0.08), (x, y1, zs1), 0.045, seg=6, paint=PAINT_METAL)
        b.cyl((x, y0, zs1), (x, y1, zs1), 0.045, seg=6, paint=PAINT_METAL)
        b.cyl((x, y0, 3.02), (x, y1, 3.02), 0.045, seg=6, paint=PAINT_METAL)
        for k in range(8):
            yy = s * (0.20 + 0.15 * k)
            b.box((x, yy, (3.02 + zs1) / 2), (0.07, 0.035, zs1 - 3.02), PAINT_METAL)
        b.box((x - 0.08, s * 0.70, zs1 - 0.03), (0.20, 0.05, 0.05), PAINT_METAL)
    b.group = 0


def rear(b):
    """Single-shank ripper on a parallelogram linkage, with its lift cylinders."""
    for s in (1, -1):
        b.box((-4.02, s * 0.52, 1.10), (0.36, 0.10, 1.10))                     # mounting brackets
        bar(b, (-4.05, 1.50), (-4.86, 1.42), 0.12, 0.16, 0.16, s * 0.52)       # upper link
        bar(b, (-4.05, 0.78), (-4.86, 0.86), 0.12, 0.18, 0.18, s * 0.52)       # lower link
        b.cyl((-3.92, s * 0.30, 1.78), (-4.40, s * 0.30, 1.62), 0.09, seg=10)  # lift cylinder barrel
        b.cyl((-4.30, s * 0.30, 1.65), (-4.80, s * 0.30, 1.48), 0.045, seg=8, paint=PAINT_METAL)
    b.box((-3.95, 0.0, 1.80), (0.20, 0.80, 0.16))
    b.box((-4.92, 0.0, 1.14), (0.20, 1.40, 0.72))                              # carriage beam
    b.box((-4.92, 0.0, 1.14), (0.26, 0.30, 0.86))                              # shank pocket
    b.prism_y([(-5.02, 2.02), (-5.02, 0.72), (-4.92, 0.48), (-4.74, 0.32), (-4.58, 0.27), (-4.62, 0.40),
               (-4.78, 0.54), (-4.88, 0.74), (-4.88, 2.02)], -0.07, 0.07)
    b.prism_y([(-4.58, 0.27), (-4.40, 0.20), (-4.44, 0.30), (-4.62, 0.40)], -0.065, 0.065, PAINT_METAL)   # tip
    b.box((-4.95, 0.0, 1.75), (0.06, 0.16, 0.06), PAINT_METAL)                 # depth pin


def stack():
    """Exhaust stack behind the cab with its heat shield and rain cap (EXHAUSTFX01 at its top); D5 debris."""
    b = Builder("STACK")
    x, y = STACK.x, STACK.y
    b.cyl((x, y, 2.48), (x, y, STACK.z - 0.04), 0.11, seg=10, paint=PAINT_METAL)
    b.cyl((x, y, 2.50), (x, y, 3.35), 0.165, seg=10)                            # perforated heat shield
    b.box((x - 0.05, y, STACK.z - 0.02), (0.28, 0.26, 0.035), PAINT_METAL, rot_y=0.35)
    b.box((x + 0.12, y, 2.55), (0.10, 0.10, 0.12), PAINT_METAL)                # clamp to the cab
    # air pre-cleaner opposite (on the chassis object would merge; it stays with the stack: one fitting)
    return b


def precleaner(b):
    x, y = STACK.x, -STACK.y
    b.cyl((x, y, 2.48), (x, y, 3.40), 0.10, seg=10)
    b.cyl((x, y, 3.40), (x, y, 3.62), 0.17, seg=12)
    b.cyl((x, y, 3.62), (x, y, 3.66), 0.12, seg=12, paint=PAINT_METAL)


# ============================================================================================ blade and arms
def blade_profile():
    """Moldboard section (x offset from the cutting edge, z above the blade bottom): curved face, top lip, back."""
    return [(0.00, 0.00), (-0.12, 0.22), (-0.24, 0.55), (-0.31, 0.95), (-0.31, 1.30), (-0.25, 1.60), (-0.14, 1.82),
            (-0.03, BLADE_H), (-0.22, BLADE_H + 0.04), (-0.56, BLADE_H - 0.02), (-0.60, 1.70), (-0.62, 0.30),
            (-0.52, 0.06), (-0.30, 0.00)]


def blade():
    """Semi-U blade (BUCKET): straight centre, wings angled forward, back ribs and beams, the push-arm and lift
    brackets, end bits, the tilt cylinder (right) and brace (left) down to the push arms."""
    b = Builder("BUCKET")
    prof = blade_profile()
    wing_dx = 0.24

    def ring(y, dx):
        return [(BLADE_XC + px + dx, y, BLADE_ZB + pz) for px, pz in prof]
    b.loft([ring(-BLADE_HALF, wing_dx), ring(-WING_Y, 0.0), ring(WING_Y, 0.0), ring(BLADE_HALF, wing_dx)])
    xb = BLADE_XC - 0.62
    for y in (-1.25, -0.62, 0.0, 0.62, 1.25):
        b.box((xb - 0.05, y, BLADE_ZB + 1.00), (0.12, 0.07, 1.62))
    b.box((xb - 0.05, 0.0, BLADE_ZB + 0.30), (0.14, 3.40, 0.26))
    b.box((xb - 0.04, 0.0, BLADE_ZB + 1.62), (0.10, 3.10, 0.12))
    for s in (1, -1):
        b.box((xb - 0.10, s * ARM_Y, BLADE_ZB + 0.25), (0.26, 0.30, 0.36))                   # push-arm bracket
        lo, hi = sorted((s * (ARM_Y - 0.17), s * (ARM_Y + 0.17)))
        ycyl(b, PIN.x, PIN.z, lo, hi, 0.08, seg=10, paint=PAINT_METAL)
        b.box((xb - 0.06, s * LIFT_PIN.y, LIFT_PIN.z), (0.20, 0.20, 0.30))                   # lift bracket
        lo, hi = sorted((s * (LIFT_PIN.y - 0.12), s * (LIFT_PIN.y + 0.12)))
        ycyl(b, LIFT_PIN.x, LIFT_PIN.z, lo, hi, 0.06, seg=8, paint=PAINT_METAL)
        # end bits at the wing corners
        b.box((BLADE_XC + wing_dx - 0.12, s * (BLADE_HALF - 0.22), BLADE_ZB + 0.10), (0.20, 0.42, 0.20), PAINT_METAL)
        # tilt cylinder (right) / brace (left): from the blade's upper corner down to the push arm
        top = (xb - 0.08, s * 1.40, BLADE_ZB + 1.42)
        low = (0.95, s * ARM_Y, 0.86)
        b.box((xb - 0.10, s * 1.40, BLADE_ZB + 1.42), (0.16, 0.18, 0.24))
        if s < 0:
            mid = tuple(top[i] + (low[i] - top[i]) * 0.55 for i in range(3))
            b.cyl(top, mid, 0.085, seg=10)
            b.cyl(mid, low, 0.045, seg=8, paint=PAINT_METAL)
        else:
            b.cyl(top, low, 0.07, seg=8)
    return b


def arms():
    """Push arms (ARMS): box-section beams outboard of the tracks from the trunnions to the blade pins, the
    trunnion caps, and the rods of the lift cylinders (they move with the blade; the barrels are on the guard)."""
    b = Builder("ARMS")
    for s, g in ((1, G_ARM_L), (-1, G_ARM_R)):
        b.group = g
        y = s * ARM_Y
        bar(b, (TRUNNION.x, TRUNNION.z), (PIN.x - 0.10, PIN.z), ARM_W, 0.30, 0.38, y)
        bar(b, (TRUNNION.x + 0.6, TRUNNION.z + 0.17), (PIN.x - 0.4, PIN.z + 0.21), ARM_W + 0.02, 0.04, 0.04, y,
            PAINT_METAL)
        lo, hi = sorted((s * (ARM_Y - ARM_W / 2 - 0.01), s * (ARM_Y + ARM_W / 2 + 0.05)))
        ycyl(b, TRUNNION.x, TRUNNION.z, lo, hi, 0.21, seg=14)
        lo, hi = sorted((s * (ARM_Y + ARM_W / 2 + 0.05), s * (ARM_Y + ARM_W / 2 + 0.08)))
        ycyl(b, TRUNNION.x, TRUNNION.z, lo, hi, 0.12, seg=10, paint=PAINT_METAL)
        # lift cylinder rod: from the blade's lift pin back into the barrel on the guard
        d = (LIFT_PIN - LIFT_MOUNT).normalized()
        rod0 = LIFT_MOUNT + d * 0.40
        b.cyl((rod0.x, s * LIFT_MOUNT.y, rod0.z), (LIFT_PIN.x, s * LIFT_PIN.y, LIFT_PIN.z), 0.07, seg=8,
              paint=PAINT_METAL)
    b.group = 0
    return b


def lift_barrels(b):
    d = (LIFT_PIN - LIFT_MOUNT).normalized()
    for s in (1, -1):
        p0 = Vector((LIFT_MOUNT.x, s * LIFT_MOUNT.y, LIFT_MOUNT.z))
        dd = Vector((d.x, 0.0, d.z))
        b.cyl(p0, p0 + dd * 0.86, 0.13, seg=12)
        b.cyl(p0 + dd * 0.84, p0 + dd * 0.90, 0.15, seg=12, paint=PAINT_METAL)


def idler_disc():
    """TIRE meshes: the idler's disc with its hub (symmetric about the track centre, so the right ones are the same
    disc moved across). Built at the front left idler."""
    b = Builder("TIRE")
    yc = TRK_YC
    ycyl(b, FI.x, FI.z, yc - 0.17, yc + 0.17, DISC_R, seg=16, paint=PAINT_METAL)
    ycyl(b, FI.x, FI.z, yc - 0.27, yc + 0.27, 0.13, seg=10, paint=PAINT_METAL)
    return b


def rim():
    b = Builder("RIM")
    b.ring_tube((FI.x, FI.z), DISC_R + 0.01, IDL_R, TRK_Y0 + 0.07, TRK_Y1 - 0.07, seg=18, paint=PAINT_METAL)
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour (meshes named HOUSECOLOR*, as the original's three): the roof panel and the cab side boards
    (HOUSECOLOR01), the boards on the fuel tank top and the rear plate (HOUSECOLOR02), the boards on the push arms
    ahead of the tracks (HOUSECOLOR03, on the arms' bone, so they move with the arms). Raised plates, no overlays."""
    hc1 = Builder("HOUSECOLOR01")
    # roof: a big panel over most of the armoured roof (hatch and AC box stand on it)
    hc1.box((-1.80, 0.0, CAB_Z1 + 0.095), (1.45, 2.10, 0.03))
    for s in (1, -1):
        # band along the whole lower cab side (outside the sloped side plate) and round the cab front corners
        hc1.box(((CAB_X0 + CAB_X1) / 2, s * 1.315, 2.68), (CAB_X0 - CAB_X1 - 0.04, 0.03, 0.46))
        # stripe along the fender edge, the length of the machine (the originals' skirt stripe)
        hc1.prism_y(FENDER_EDGE, *sorted((s * 1.54, s * 1.565)))
    hc2 = Builder("HOUSECOLOR02")
    hc2.box((-3.20, 0.0, 2.515), (1.05, 1.45, 0.03))           # fuel tank top
    hc2.box((-3.915, 0.0, 1.90), (0.025, 1.50, 0.42))         # rear plate band
    hc3 = Builder("HOUSECOLOR03")

    def arm_top(x):
        t = (x - TRUNNION.x) / (PIN.x - 0.10 - TRUNNION.x)
        return TRUNNION.z + 0.15 + t * (PIN.z + 0.19 - TRUNNION.z - 0.15)
    for s in (1, -1):
        # the push arms' top and outer face ahead of the tracks
        x0, x1 = 0.35, 1.95
        bar(hc3, (x0, arm_top(x0) + 0.015), (x1, arm_top(x1) + 0.015), ARM_W - 0.02, 0.03, 0.03, s * ARM_Y)
        yo = s * (ARM_Y + ARM_W / 2 + 0.012)
        bar(hc3, (x0, arm_top(x0) - 0.13), (x1, arm_top(x1) - 0.16), 0.02, 0.20, 0.24, yo)
    return hc1, hc2, hc3


def headlights():
    """HEADLIGHT01: the night beams of the roof work lights (the engine shows HEADLIGHT* sub-objects at night only),
    four crossed quads per light like EA's beams, with the game's Lightbeam.tga (only its name is referenced)."""
    b = Builder("HEADLIGHT01")
    for s in (1, -1):
        p0 = Vector((-1.00, s * 0.95, CAB_Z1 + 0.16))
        p1 = Vector((8.0, s * 1.70, 0.0))
        ax = (p1 - p0).normalized()
        side = ax.cross(Vector((0, 0, 1))).normalized()
        up = side.cross(ax).normalized()
        r0, r1 = 0.20, 1.85
        for k in range(4):
            a = math.pi * k / 4
            d = side * math.cos(a) + up * math.sin(a)
            q = [p0 - d * r0, p0 + d * r0, p1 + d * r1, p1 - d * r1]
            uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
            b.poly([tuple(v) for v in q], PAINT_BODY, uv)
            b.poly([tuple(v) for v in q[::-1]], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ animation
FRAMES, FPS = 151, 30


def _smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def _keys(f, keys):
    """Piecewise smoothstep through (frame, value) keys."""
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f <= f1:
            return v0 + (v1 - v0) * _smooth((f - f0) / max(f1 - f0, 1e-6))
    return keys[-1][1]


# arm lift (positive: the blade goes down, about the trunnions) and blade pitch (positive: the top tips forward,
# about the push-arm pins), degrees: down into the ground, push, lift the load with the blade rolled back, return
ARM_KEYS = [(0, 0.0), (24, 4.8), (84, 4.3), (110, -5.0), (150, 0.0)]
PITCH_KEYS = [(0, 0.0), (10, 0.0), (30, 3.0), (84, 3.0), (110, -5.0), (150, 0.0)]


def anim_chunk(model, pivots):
    """W3D animation (0x200) for the digging cycle: rotation (quaternion) channels about y for ARMS and BUCKET, and
    their translation channels, so each turns about our own axis point (trunnion / blade pin) instead of the bone
    origin: offset = c - R(c), c = the axis point in the bone's frame (both bones have no base rotation)."""
    world = {p["name"]: Vector(p["wt"]) for p in w3dwrite.world_pivots([dict(p) for p in pivots])}
    index = {p["name"]: i for i, p in enumerate(pivots)}
    axis = {"ARMS": (TRUNNION * S - world["ARMS"], ARM_KEYS), "BUCKET": (PIN * S - world["BUCKET"], PITCH_KEYS)}
    out = b""
    for bone, (c, keys) in axis.items():
        qs, xs, zs = [], [], []
        for f in range(FRAMES):
            a = math.radians(_keys(f, keys))
            ca, sa = math.cos(a), math.sin(a)
            rc = (c.x * ca + c.z * sa, -c.x * sa + c.z * ca)       # rotation about +y
            xs.append(c.x - rc[0])
            zs.append(c.z - rc[1])
            qs += [0.0, math.sin(a / 2), 0.0, math.cos(a / 2)]
        for ctype, data, vl in ((0, xs, 1), (2, zs, 1), (6, qs, 4)):
            out += struct.pack("<II", 0x202, 12 + 4 * len(data)) + struct.pack("<6H", 0, FRAMES - 1, vl, ctype,
                                                                               index[bone], 0)
            out += struct.pack(f"<{len(data)}f", *data)
    head = struct.pack("<I", 0x40001) + w3dwrite._name(model, 16) + w3dwrite._name(model, 16) \
        + struct.pack("<II", FRAMES, FPS)
    body = struct.pack("<II", 0x201, len(head)) + head + out
    return struct.pack("<II", 0x200, len(body) | 0x80000000) + body


def add_animation(path, model, pivots):
    """Inserts the animation chunk after the hierarchy (where EA's file has it)."""
    data = open(path, "rb").read()
    cid, size = struct.unpack_from("<II", data, 0)
    assert cid == 0x100
    end = 8 + (size & 0x7FFFFFFF)
    with open(path, "wb") as f:
        f.write(data[:end] + anim_chunk(model, pivots) + data[end:])


# ============================================================================================ export
def mesh_of(items, name, bone, kind, texture, local=False, attr=0):
    """One W3D mesh from several (object, Matrix) pairs (the transform maps the object's game-unit coordinates)."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o, tr in items:
        d = rmlib.mesh_data(o, tr)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name=name, bone=bone, kind=kind, texture=texture, local=local, attr=attr)
    return md


def rot_about_y(c, deg):
    """Matrix turning about a y-parallel axis through c (game units), positive = the front goes down."""
    return Matrix.Translation(c) @ Matrix.Rotation(math.radians(deg), 4, "Y") @ Matrix.Translation(-c)


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-dozer")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    undercarriage(ch)
    cab(ch)
    rear(ch)
    lift_barrels(ch)
    precleaner(ch)
    builders = [ch, arms(), blade(), idler_disc(), rim(), stack()] + list(housecolor_parts())
    # bake order = dozer_paint's OBJ_* ids
    body = [bb.to_object(M, cleanup=False) for bb in builders]
    trk = track("TRACK").to_object(M)
    beams = headlights().to_object(M, cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, fi=list(FI), ri=list(RI), sprocket=list(SPROCKET),
               disc_r=DISC_R, idl_r=IDL_R, trk_yc=TRK_YC, blade_xc=BLADE_XC, blade_zb=BLADE_ZB, blade_h=BLADE_H,
               cab=[CAB_X0, CAB_X1, CAB_Z0, CAB_Z1], hood=[HOOD_X0, HOOD_X1, HOOD_Z], fender_z=FENDER_Z,
               arm_y=ARM_Y)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_Dozer": "new", "RM_Dozer_D": "damaged", "RM_Dozer_D1": "hulk", "RM_DozerHC": "hc",
                "RM_DozerHC_D": "hc_damaged"}
    for name, var in variants.items():
        img = dozer_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for name, dmg in (("RM_DozerTrack", False), ("RM_DozerTrack_D", True)):
        img = dozer_paint.track_texture(damaged=dmg)
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(body + [trk], 35.0)
    by = {o.name: o for o in body}
    I = Matrix()
    across = Matrix.Translation((0.0, -2 * TRK_YC * S, 0.0))
    back = Matrix.Translation(((RI.x - FI.x) * S, 0.0, 0.0))
    four = [I, across, back, back @ across]

    def tires(tex):
        """TIRE01..04: the front-left disc moved to each idler, in its bone's own space (bones unrotated: a plain
        translation, so the disc's centre sits on the bone's spin axis, nearer the hull)."""
        out = []
        for bone, tr in zip(("TIRE01", "TIRE02", "TIRE03", "TIRE04"), four):
            out.append(mesh_of([(by["TIRE"], tr)], bone, bone, "body", tex))
        return out

    def parts(tex, hc_tex, trk_tex, objs):
        p = [mesh_of([(objs["CHASSIS"], I)], "CHASSIS", "CHASSIS", "body", tex),
             mesh_of([(by["RIM"], t) for t in four], "IDLERS", "CHASSIS", "body", tex),
             mesh_of([(by["STACK"], I)], "STACK", "CHASSIS", "body", tex),
             mesh_of([(trk, I), (trk, across)], "TRACKS", "CHASSIS", "body", trk_tex),
             mesh_of([(objs["ARMS"], I)], "ARMS", "ARMS", "body", tex),
             mesh_of([(by["BUCKET"], I)], "BUCKET", "BUCKET", "body", tex),
             mesh_of([(by["HOUSECOLOR01"], I)], "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_tex),
             mesh_of([(by["HOUSECOLOR02"], I)], "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", hc_tex),
             mesh_of([(by["HOUSECOLOR03"], I)], "HOUSECOLOR03", "HOUSECOLOR03", "housecolor", hc_tex),
             mesh_of([(beams, I)], "HEADLIGHT01", "HEADLIGHT01", "fx", "Lightbeam.tga", attr=0x2000)]
        return p + tires(tex)

    report = []

    def write(fname, model, meshes, anim=False):
        pivots = orig[model].pivots
        path = os.path.join(out_w3d, fname + ".w3d")
        w3dwrite.write(path, model, pivots, meshes)
        if anim:
            add_animation(path, model, pivots)
        report.append((fname, sum(len(m["tris"]) for m in meshes if m["kind"] != "fx")))

    # intact
    write("avconstdoz_a", "AVCONSTDOZ_A",
          parts("RM_Dozer.tga", "RM_DozerHC.tga", "RM_DozerTrack.tga", {"CHASSIS": by["CHASSIS"], "ARMS": by["ARMS"]}),
          anim=True)
    # damaged (REALLYDAMAGED and RUBBLE): scorched, the right front cage grille and the left side slats shot away,
    # the roof work lights smashed
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {G_CAGE_FR, G_CAGE_L, G_LIGHTS})
    write("avconstdoz_ad", "AVCONSTDOZ_AD",
          parts("RM_Dozer_D.tga", "RM_DozerHC_D.tga", "RM_DozerTrack_D.tga", {"CHASSIS": ch_d, "ARMS": by["ARMS"]}),
          anim=True)

    # hulk (AmericaDeadDozerHulk, created at the dozer's CHASSIS bone: our model moved by that offset). The blade,
    # the right push arm, three idlers and the stack fly off as debris; the front left idler lies by the hulk on its
    # TIRE01 bone; the left push arm has dropped onto the ground; the cage is mostly gone; burnt out.
    hpiv = {p["name"]: p for p in orig["AVCONSTDOZ_D1"].pivots}
    shift = Matrix.Translation((hpiv["CHASSIS"]["wt"][0] - piv["CHASSIS"]["wt"][0], 0.0, 0.0))
    ch_h = rmlib.copy_object(by["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, {G_CAGE_FL, G_CAGE_FR, G_CAGE_R, G_LIGHTS})
    arm_h = rmlib.copy_object(by["ARMS"], "ARMS_H")
    rmlib.drop_groups(arm_h, {G_ARM_R})
    droop = shift @ rot_about_y(TRUNNION * S, 9.0)
    fl_c = Vector((FI.x, TRK_YC, FI.z)) * S
    to_local = Matrix.Translation(-fl_c)
    hulk = [mesh_of([(ch_h, shift)], "CHASSIS", "CHASSIS", "body", "RM_Dozer_D1.tga"),
            mesh_of([(trk, shift), (trk, shift @ across)], "TRACKS", "CHASSIS", "body", "RM_DozerTrack_D.tga"),
            mesh_of([(arm_h, droop)], "ARMS", "ARMS", "body", "RM_Dozer_D1.tga"),
            mesh_of([(by["TIRE"], to_local), (by["RIM"], to_local)], "TIRE01", "TIRE01", "body", "RM_Dozer_D1.tga",
                    local=True)]
    # the hulk's HOUSECOLOR parts stay, burnt, as plain body meshes (the hulk has no HOUSECOLOR bones)
    for n in ("HOUSECOLOR01", "HOUSECOLOR02"):
        hulk.append(mesh_of([(by[n], shift)], n.replace("HOUSECOLOR", "BOARDS"), "CHASSIS", "body", "RM_Dozer_D1.tga"))
    write("avconstdoz_d1", "AVCONSTDOZ_D1", hulk)

    # debris (OCL_AmericaDozerExplode): each piece around its bone (at the origin of its file)
    def centred(objs_tr):
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        for o, tr in objs_tr:
            for v in o.data.vertices:
                p = tr @ (o.matrix_world @ v.co)
                lo = Vector(map(min, lo, p))
                hi = Vector(map(max, hi, p))
        return Matrix.Translation(-(lo + hi) / 2)
    write("avconstdoz_d2", "AVCONSTDOZ_D2",
          [mesh_of([(by["TIRE"], to_local), (by["RIM"], to_local)], "TIRE01", "TIRE01", "body", "RM_Dozer_D1.tga",
                   local=True)])
    # the blade around the OCL's spawn point (X 8.93, Z 4.13), where it was
    write("avconstdoz_d3", "AVCONSTDOZ_D3",
          [mesh_of([(by["BUCKET"], Matrix.Translation((-8.93, 0.0, -4.13)))], "BUCKET", "BUCKET", "body",
                   "RM_Dozer_D1.tga")])
    arm_r = rmlib.copy_object(by["ARMS"], "ARMS_R")
    rmlib.drop_groups(arm_r, {G_ARM_L})
    write("avconstdoz_d4", "AVCONSTDOZ_D4",
          [mesh_of([(arm_r, centred([(arm_r, I)]))], "ARMS", "ARMS", "body", "RM_Dozer_D1.tga")])
    write("avconstdoz_d5", "AVCONSTDOZ_D5",
          [mesh_of([(by["STACK"], centred([(by["STACK"], I)]))], "PIPE", "PIPE", "body", "RM_Dozer_D1.tga")])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-dozer.txt"), "w") as f:
        f.write(f"armoured D9-class dozer for the USA Dozer: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "dozer.blend"))


main()
