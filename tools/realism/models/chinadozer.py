"""GCZ-110-style PLA armoured engineering vehicle for the realism mod: replaces the look of the China Dozer (model
NVCONSTDOZ_A for ChinaVehicleDozer and the Infa_, Nuke_ and Tank_ dozers; EA's nvconstdoz / nvconstdoz_d are unused).

    blender -b --factory-startup --python chinadozer.py -- --orig <dir with nvconstdoz*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvconstdoz_a.w3d, nvconstdoz_ad.w3d (REALLYDAMAGED and RUBBLE), nvconstdoz_d1.w3d (the hulk
ChinaDeadDozerHulk), nvconstdoz_d2.w3d (the blade), _d3 (a push arm), _d4 (a skirt section): the debris of
OCL_ChinaDozerExplode; <out>/Art/Textures/RM_ChinaDozer*.dds, <out>/build-report-chinadozer.txt and previews
(texture PNGs, bake.npz, chinadozer.blend) in <out>/preview-chinadozer. The W3D files keep the original names and
bones (read from --orig at build time and written back unchanged). Visual only: no INI change, no name or cameo
(OBJECT:Dozer and SNDozer are shared with the USA and GLA dozers). Generic markings, no real unit insignia.

What the China Dozer does with its model (all four templates the same): W3DTankDraw without a turret; TREADSL01 /
TREADSR01 scroll; EXHAUST01 carries the DozerSmokeLight / DozerSmokeHeavy particles; when it digs (FIRING_A MOVING
PREATTACK_A: building and repairing) the file's own animation NVCONSTDOZ_A.NVCONSTDOZ_A (NVCONSTDOZ_AD in _AD) plays
ONCE and DIRTFX01 drops DozerDirtFall. The animation turns ARMS (EA's lift arms) and BUCKET (EA's bucket/blade) about
y over 151 frames at 30 fps; DIRTFX01/02 are children of BUCKET. HEADLIGHT01 is the night beam. HOUSECOLOR01 (EA's
side plates) is on a bone at the chassis origin. TransitionDamageFX smokes from SMOKE01-05; TREADFX01/02 make dust.

The GCZ-110 (PLA armoured engineering vehicle on a tank chassis) with both a dozer blade and an excavator arm, so:
BUCKET = the dozer blade, ARMS = its push arms (and the lift cylinder rods), the excavator arm is stowed on the right
of the deck (static, on CHASSIS), the armoured crew cab on the left. Built in metres, x forward, y left, z up, origin
on the ground at the model origin (world = S * metres). Hull 6.9 m (a Type 96-family chassis: six road wheels, front
idler, rear sprocket), 3.40 m over the sponsons, deck 1.62 m, cab roof 3.07 m; the semi-U blade 3.74 m wide and
1.25 m high, its cutting edge 1.0 m ahead of the nose.

S = 4.57 game units per metre: the realism scale rule for ground vehicles, S = 4.57 * (D / 7) ^ -0.3 with D = 6.9 m
(curve 4.59). The bones are kept and the mesh is built around them: the tread bones (y +-1.46 m) are the Type 96's
track centres, TREADFX (x -4.27) the rear end of the tracks, DIRTFX01/02 (x 3.70, y +-1.87, z 0.50) the blade's
cutting-edge corners at rest (the blade is carried 0.25 m off the ground), EXHAUST01 (3.36 m up, right of the cab
front) the top of the exhaust stack standing beside the cab, HEADLIGHT01 the cab roof's light bar (beams from our
lamps). The digging animation is ours (same name, 151 frames, 30 fps; rotation + translation channels on ARMS and
BUCKET): the push arms turn about their trunnions on the lower glacis (the blade goes 0.3 m into the ground), the
blade pitches about its pins, pushes, lifts with the blade rolled back and returns.

Compromises (bones fixed): EA's ARMS / BUCKET pivots are a loader's; our animation channels carry the translation
that turns them about the GCZ-110's own axis points. The exhaust stack (EXHAUST01) stands 1.7 m over the deck beside
the cab, taller than a real one. FLAG (1 m over the engine deck) has nothing on it.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector, Quaternion  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import chinadozer_paint  # noqa: E402
import abrams_paint  # noqa: E402
import style  # noqa: E402
from rmlib import (Builder, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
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

S = 4.57                    # game units per metre (see the docstring)
TREAD_U_PER_UNIT = 0.45     # tread texture repeats per game unit (as the other batch C tracks)
M = Matrix.Scale(S, 4)

NAMES = ("NVCONSTDOZ_A", "NVCONSTDOZ_AD", "NVCONSTDOZ_D1", "NVCONSTDOZ_D2", "NVCONSTDOZ_D3", "NVCONSTDOZ_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVCONSTDOZ_A"].pivots}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


EXH = bone_m("EXHAUST01")           # exhaust stack top (-0.20, -0.23, 3.36)
DIRT = bone_m("DIRTFX01")           # blade corner at rest (3.70, -1.88, 0.50)

# face groups (variants drop some; debris keeps some)
G_SKIRT_L, G_SKIRT_R = (1, 2, 3), (4, 5, 6)     # skirt panels, front to rear
G_SMOKE_L, G_SMOKE_R, G_LIGHTS, G_DRUM_L, G_DRUM_R, G_RWS, G_ANT, G_XBUCKET = 7, 8, 9, 10, 11, 12, 13, 14
G_ARM_L, G_ARM_R = 20, 21
G_WHEEL = (30, 31, 32, 33, 34, 35)
G_IDLER, G_SPROCKET = 36, 37

# ============================================================================================ hull and running gear
BELLY = 0.45
DECK = 1.62
UB = 1.00                    # sponson (upper hull over the tracks) bottom
HW = 1.70                    # sponson half width (3.40 m over the hull)
LW = 1.14                    # lower hull half width (between the tracks)
X_REAR, X_GLACIS, X_NOSE = -4.25, 1.30, 2.62
Z_NOSE = 1.02
SLOPE = math.atan2(DECK - Z_NOSE, X_NOSE - X_GLACIS)
SKIRT_Y = 1.745              # skirt inner face (|y|)
PANELS = [(1.02, 2.45), (-1.18, 0.98), (-3.95, -1.22)]   # skirt panels, front to rear (x0, x1)

TRK_Y0, TRK_Y1 = 1.19, 1.73  # track belt (|y|): centre 1.46 = the TREADS bones
ROAD_X = [1.78, 0.82, -0.14, -1.10, -2.06, -3.02]
WHEEL_R = 0.33
TRACK_T = 0.07
WHEEL_Z = TRACK_T + WHEEL_R
IDLER = (2.40, 0.62, 0.27)     # front idler (x, z, r)
SPROCKET = (-3.92, 0.64, 0.28)  # rear drive sprocket

# cab (armoured crew compartment, left of the centre line)
CAB_X0, CAB_X0T, CAB_X1 = 0.30, 0.02, -2.35   # front at the deck, front at the roof, rear
CAB_YR, CAB_YL = -0.10, 1.56                   # right and left walls at the deck
CAB_Z1 = 3.02
CAB_LEAN = 0.06 / (CAB_Z1 - DECK)              # the walls lean in 6 cm
WIN_Z = 2.80                                    # vision blocks

# blade and push arms (rest pose: the blade carried 0.25 m off the ground)
BLADE_XC, BLADE_ZB, BLADE_H = 3.62, 0.25, 1.25      # cutting edge x, blade bottom, blade height
BLADE_HALF, WING_Y = 1.87, 1.50
TRUN = Vector((2.40, 0.0, 0.72))                     # push-arm trunnions on the lower glacis (arm lift axis)
PIN = Vector((3.12, 0.0, 0.47))                      # push-arm pins on the blade back (blade pitch axis)
ARM_Y, ARM_W = 0.92, 0.18
LIFT_MOUNT = Vector((2.25, 0.70, 1.26))              # lift cylinders: barrel mount on the upper glacis
LIFT_PIN = Vector((3.20, 0.70, BLADE_ZB + 1.04))     # rod eye on the blade back

# excavator arm (stowed, static): turntable on the right front deck, boom back over the right deck
EXC_Y = -0.95
EXC_TT = (0.85, EXC_Y)
BOOM = [(0.85, 2.02), (0.25, 2.88), (-2.30, 3.00)]   # boom foot, knee, elbow (x, z)
STICK = [(-2.30, 2.84), (-0.80, 2.10)]               # stick: elbow to the bucket pin

LAMPS = [(0.12, 0.30, 3.14), (0.12, 1.16, 3.14)]     # the roof light bar's lamps (x, y, z)


def glacis_z(x):
    return DECK - (x - X_GLACIS) * math.tan(SLOPE)


def bar(b, p0, p1, w, h0, h1, y, paint=PAINT_BODY):
    """Rectangular beam in an x-z plane from p0 to p1 (x, z), width w across y (centre y), heights h0 / h1."""
    def ring(p, h):
        return [(p[0], y - w / 2, p[1] - h / 2), (p[0], y + w / 2, p[1] - h / 2),
                (p[0], y + w / 2, p[1] + h / 2), (p[0], y - w / 2, p[1] + h / 2)]
    b.loft([ring(p0, h0), ring(p1, h1)], paint)


def hull(b):
    # lower hull between the tracks: belly, lower glacis, rear plate
    b.prism_y([(-4.15, BELLY), (2.05, BELLY), (X_NOSE, 0.98), (X_NOSE, 1.04), (X_REAR, 1.04), (X_REAR, 0.62)],
              -LW, LW)

    # upper hull over the tracks: chamfered deck edges, the upper glacis
    def ring(x, zb, zt, w=HW, c=0.12):
        c = min(c, zt - zb - 0.02)
        return [(x, w, zb), (x, w, zt - c), (x, w - c, zt), (x, -(w - c), zt), (x, -w, zt - c), (x, -w, zb)]
    b.loft([ring(X_REAR, UB, DECK - 0.05), ring(X_REAR + 0.10, UB, DECK), ring(X_GLACIS, UB, DECK),
            ring(X_NOSE, UB, Z_NOSE)])
    a = SLOPE
    gz = glacis_z
    # glacis: driver's hatch (front left) with periscopes, an armour plate, headlights in guards on the corners
    b.box((1.62, 0.80, gz(1.62) + 0.04), (0.52, 0.56, 0.08), rot_y=a)
    for k in range(3):
        b.box((1.94, 0.64 + 0.16 * k, gz(1.94) + 0.06), (0.06, 0.12, 0.07), PAINT_GLASS, rot_y=a)
    b.box((1.80, -0.50, gz(1.80) + 0.03), (0.70, 1.00, 0.06), rot_y=a)
    for s in (1, -1):
        b.box((2.42, s * 1.40, gz(2.42) + 0.10), (0.18, 0.26, 0.18))
        b.box((2.515, s * 1.40, gz(2.42) + 0.10), (0.012, 0.20, 0.12), PAINT_LIGHT)
        b.box((2.60, s * 1.20, gz(2.60) + 0.10), (0.04, 0.04, 0.22), PAINT_METAL)   # guard bar
        # tow hooks front and rear, tail lights
        b.box((X_NOSE + 0.04, s * 0.45, 0.98), (0.16, 0.12, 0.12), PAINT_METAL)
        b.box((X_REAR - 0.06, s * 0.75, 0.70), (0.16, 0.14, 0.14), PAINT_METAL)
        b.box((X_REAR - 0.02, s * 1.42, 1.46), (0.04, 0.16, 0.10), PAINT_LIGHT)
        # lift-cylinder mounts on the glacis, push-arm trunnion brackets on the lower glacis
        b.box((LIFT_MOUNT.x - 0.04, s * LIFT_MOUNT.y, LIFT_MOUNT.z - 0.04), (0.30, 0.26, 0.22))
        b.box((TRUN.x + 0.06, s * ARM_Y, TRUN.z), (0.30, ARM_W + 0.12, 0.30), PAINT_METAL)
        lo, hi = sorted((s * (ARM_Y - 0.15), s * (ARM_Y + 0.15)))
        b.cyl((TRUN.x, lo, TRUN.z), (TRUN.x, hi, TRUN.z), 0.09, seg=8, paint=PAINT_METAL)
        # skirt panels over the upper track run
        for k, (x0, x1) in enumerate(PANELS):
            b.group = (G_SKIRT_L if s > 0 else G_SKIRT_R)[k]
            ya, yb = sorted((s * SKIRT_Y, s * (SKIRT_Y + 0.05)))
            prof = [(x0, 0.58), (x1, 0.58), (x1 + 0.08, 0.70), (x1 + 0.08, 1.08), (x0, 1.08)]
            if k == 0:
                prof = [(x0, 0.58), (x1 - 0.20, 0.58), (x1 + 0.12, 0.86), (x1 + 0.12, 1.08), (x0, 1.08)]
            b.prism_y(prof, ya, yb)
            b.group = 0
    # lift-cylinder barrels (rods are on ARMS)
    d = (LIFT_PIN - LIFT_MOUNT).normalized()
    for s in (1, -1):
        p0 = Vector((LIFT_MOUNT.x, s * LIFT_MOUNT.y, LIFT_MOUNT.z))
        dd = Vector((d.x, 0.0, d.z))
        b.cyl(p0, p0 + dd * 0.55, 0.10, seg=10)
        b.cyl(p0 + dd * 0.53, p0 + dd * 0.58, 0.12, seg=10, paint=PAINT_METAL)
    # engine deck: two grilles, the fuel drums on the rear plate (Type 96 style)
    for s in (1, -1):
        b.box((-3.25, s * 0.66, DECK + 0.01), (1.40, 0.92, 0.03), PAINT_GRILLE)
    for s, g in ((1, G_DRUM_L), (-1, G_DRUM_R)):
        b.group = g
        lo, hi = sorted((s * 0.22, s * 1.30))
        b.cyl((X_REAR - 0.32, lo, 1.32), (X_REAR - 0.32, hi, 1.32), 0.28, seg=14)
        for yy in (0.40, 1.12):
            a0, a1 = sorted((s * (yy - 0.03), s * (yy + 0.03)))
            b.cyl((X_REAR - 0.32, a0, 1.32), (X_REAR - 0.32, a1, 1.32), 0.295, seg=14, paint=PAINT_METAL)
        b.box((X_REAR - 0.14, s * 0.76, 1.10), (0.28, 0.90, 0.06), PAINT_METAL)
        b.group = 0
    # stowage box on the right deck under the boom, a tow cable along the left deck edge
    b.box((-1.45, -1.42, DECK + 0.17), (1.70, 0.40, 0.34))
    b.box((-1.45, -1.42, DECK + 0.345), (1.60, 0.34, 0.012), PAINT_METAL)
    b.tube([(-3.9, 1.63, DECK + 0.04), (0.20, 1.63, DECK + 0.04)], 0.035, paint=PAINT_BLACK)
    # exhaust stack beside the cab's front right corner (EXHAUST01 at its top), heat shield, clamps, rain cap
    ex, ey = EXH.x, EXH.y
    b.cyl((ex, ey, DECK), (ex, ey, EXH.z - 0.03), 0.085, seg=10, paint=PAINT_METAL)
    b.cyl((ex, ey, 2.00), (ex, ey, 2.95), 0.125, seg=10)
    b.box((ex - 0.03, ey, EXH.z - 0.01), (0.24, 0.22, 0.03), PAINT_METAL, rot_y=0.35)
    for zc in (2.30, 2.85):
        b.box((ex, (ey + CAB_YR) / 2 + 0.02, zc), (0.10, abs(ey - CAB_YR) + 0.02, 0.08), PAINT_METAL)


def cab(b):
    """Armoured crew cab: thick plate box with leaning walls, a sloped front, vision blocks in armoured frames, the
    roof plate, hatch, a remote 12.7 mm gun, light bar, antennas and smoke grenade launchers on the front corners."""
    bot = [(CAB_X1, CAB_YR), (CAB_X0, CAB_YR), (CAB_X0, CAB_YL), (CAB_X1, CAB_YL)]
    dy = CAB_LEAN * (CAB_Z1 - DECK)
    top = [(CAB_X1 + 0.05, CAB_YR + dy), (CAB_X0T, CAB_YR + dy), (CAB_X0T, CAB_YL - dy), (CAB_X1 + 0.05, CAB_YL - dy)]
    b.plan_z(bot, DECK - 0.01, top, CAB_Z1)
    b.box(((CAB_X0T + CAB_X1) / 2 - 0.02, (CAB_YR + CAB_YL) / 2, CAB_Z1 + 0.025),
          (CAB_X0T - CAB_X1 + 0.10, CAB_YL - CAB_YR + 0.04, 0.05))
    slope = math.atan2(CAB_X0 - CAB_X0T, CAB_Z1 - DECK)
    xf = CAB_X0 - (CAB_X0 - CAB_X0T) * (WIN_Z - DECK) / (CAB_Z1 - DECK)
    for y in (0.18, 0.73, 1.28):          # three vision blocks in front
        b.box((xf + 0.02, y, WIN_Z), (0.08, 0.44, 0.28), rot_y=-slope)
        b.box((xf + 0.05, y, WIN_Z), (0.04, 0.34, 0.18), PAINT_GLASS, rot_y=-slope)
    yl = CAB_YL - CAB_LEAN * (WIN_Z - DECK)
    yr = CAB_YR + CAB_LEAN * (WIN_Z - DECK)
    for x in (-0.35, -1.10):              # two on the left side, one on the right
        b.box((x, yl + 0.02, WIN_Z), (0.56, 0.08, 0.26))
        b.box((x, yl + 0.05, WIN_Z), (0.46, 0.04, 0.16), PAINT_GLASS)
    b.box((-0.80, yr - 0.02, WIN_Z), (0.56, 0.08, 0.26))
    b.box((-0.80, yr - 0.05, WIN_Z), (0.46, 0.04, 0.16), PAINT_GLASS)
    # crew door in the cab rear, its handle and hinges; grab rails on the left side
    b.box((CAB_X1 - 0.02, 0.95, 2.30), (0.04, 0.70, 1.10))
    b.box((CAB_X1 - 0.05, 1.15, 2.30), (0.04, 0.12, 0.05), PAINT_METAL)
    for z in (1.90, 2.70):
        b.box((CAB_X1 - 0.04, 0.62, z), (0.06, 0.06, 0.12), PAINT_METAL)
    b.tube([(-1.60, yl + 0.06, 2.05), (-1.60, yl + 0.10, 2.10), (-2.10, yl + 0.10, 2.10), (-2.10, yl + 0.06, 2.05)],
           0.025)
    # roof: hatch, the light bar (front), remote weapon station, antennas
    zr = CAB_Z1 + 0.05
    b.cyl((-1.55, 1.05, zr), (-1.55, 1.05, zr + 0.08), 0.30, seg=12)
    b.box((-1.55, 1.05, zr + 0.095), (0.34, 0.06, 0.03), PAINT_METAL)
    b.group = G_LIGHTS
    b.box((0.02, 0.73, zr + 0.03), (0.10, 1.20, 0.06), PAINT_METAL)
    for lx, ly, lz in LAMPS:
        b.box((lx - 0.06, ly, lz), (0.16, 0.30, 0.18))
        b.box((lx + 0.025, ly, lz), (0.012, 0.24, 0.12), PAINT_LIGHT)
    b.group = G_RWS
    rx, ry = -1.85, 0.32
    b.cyl((rx, ry, zr), (rx, ry, zr + 0.10), 0.24, seg=12)
    b.box((rx, ry, zr + 0.26), (0.52, 0.34, 0.26))
    b.box((rx + 0.10, ry + 0.24, zr + 0.26), (0.30, 0.14, 0.20))          # ammo box
    b.box((rx + 0.27, ry - 0.08, zr + 0.32), (0.012, 0.12, 0.08), PAINT_GLASS)
    b.cyl((rx + 0.20, ry, zr + 0.24), (rx + 1.05, ry, zr + 0.24), 0.035, seg=6, paint=PAINT_BLACK)
    b.cyl((rx + 0.95, ry, zr + 0.24), (rx + 1.10, ry, zr + 0.24), 0.05, seg=6, paint=PAINT_BLACK)
    b.group = G_ANT
    for ay in (1.40, -0.02):
        b.cyl((CAB_X1 + 0.18, ay, zr), (CAB_X1 + 0.18, ay, zr + 0.10), 0.05, seg=6, paint=PAINT_BLACK)
        b.cyl((CAB_X1 + 0.18, ay, zr + 0.10), (CAB_X1 + 0.05, ay, zr + 1.45), 0.016, 0.008, seg=4, paint=PAINT_BLACK)
    # smoke grenade launchers on the cab's front corners, four tubes each
    for s, g, y0 in ((1, G_SMOKE_L, CAB_YL - 0.12), (-1, G_SMOKE_R, CAB_YR + 0.14)):
        b.group = g
        b.box((CAB_X0T - 0.08, y0, CAB_Z1 - 0.14), (0.30, 0.22, 0.20), PAINT_METAL)
        for k in range(4):
            py = y0 + s * (-0.06 + 0.08 * (k % 2))
            pz = CAB_Z1 - 0.18 + 0.09 * (k // 2)
            b.cyl((CAB_X0T + 0.02, py, pz), (CAB_X0T + 0.24, py + s * 0.08, pz + 0.07), 0.045, seg=6,
                  paint=PAINT_METAL)
    b.group = 0


def running_gear(side):
    """Road wheels, front idler and rear sprocket of one side (static meshes on CHASSIS)."""
    s = side
    b = Builder("WHEELSL" if s > 0 else "WHEELSR")
    ya, yb = sorted((s * 1.23, s * 1.69))
    for k, x in enumerate(ROAD_X):
        b.group = G_WHEEL[k]
        b.ring_tube((x, WHEEL_Z), WHEEL_R - 0.05, WHEEL_R, ya, yb, seg=12, paint=PAINT_RUBBER)
        b.cyl((x, s * 1.64, WHEEL_Z), (x, s * 1.68, WHEEL_Z), WHEEL_R - 0.05, seg=12)
        b.cyl((x, s * 1.68, WHEEL_Z), (x, s * 1.71, WHEEL_Z), 0.09, seg=6, paint=PAINT_METAL)
        a, c = sorted((s * 1.12, s * 1.26))
        b.cyl((x, a, WHEEL_Z), (x, c, WHEEL_Z), 0.07, seg=6, paint=PAINT_METAL)
    b.group = G_IDLER
    ix, iz, ir = IDLER
    b.ring_tube((ix, iz), ir - 0.05, ir, ya, yb, seg=12, paint=PAINT_METAL)
    b.cyl((ix, s * 1.64, iz), (ix, s * 1.68, iz), ir - 0.05, seg=12)
    b.cyl((ix, s * 1.68, iz), (ix, s * 1.71, iz), 0.08, seg=8, paint=PAINT_METAL)
    b.group = G_SPROCKET
    sx, sz, sr = SPROCKET
    for y0, y1 in ((s * 1.62, s * 1.68), (s * 1.25, s * 1.31)):
        a, c = sorted((y0, y1))
        b.star_y((sx, sz), sr + 0.03, sr - 0.03, 11, a, c, PAINT_METAL)
    a, c = sorted((s * 1.14, s * 1.64))
    b.cyl((sx, a, sz), (sx, c, sz), 0.18, seg=12, paint=PAINT_METAL)
    b.cyl((sx, s * 1.68, sz), (sx, s * 1.73, sz), 0.11, seg=8, paint=PAINT_METAL)
    b.group = 0
    return b


def track_path():
    """Outer surface of the track loop (x, z): the convex hull around the end road wheels, idler and sprocket."""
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
        ln = math.hypot(tx, tz) or 1
        normals.append((-tz / ln, tx / ln))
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


# ============================================================================================ excavator arm
def excavator():
    """The stowed excavator arm (static, on CHASSIS): turntable and foot bracket on the right front deck, a bent box
    boom back over the right deck, the stick folded under it, the bucket curled on the deck, the cylinders."""
    b = Builder("EXCAV")
    tx, ty = EXC_TT
    y = EXC_Y
    b.cyl((tx, ty, DECK - 0.01), (tx, ty, DECK + 0.20), 0.44, seg=16)
    b.cyl((tx, ty, DECK + 0.20), (tx, ty, DECK + 0.24), 0.38, seg=16, paint=PAINT_METAL)
    for s in (1, -1):
        ya, yb = sorted((y + s * 0.17, y + s * 0.25))
        b.prism_y([(tx - 0.30, DECK + 0.22), (tx + 0.30, DECK + 0.22), (BOOM[0][0] + 0.16, BOOM[0][1]),
                   (BOOM[0][0] - 0.10, BOOM[0][1] + 0.16), (tx - 0.30, DECK + 0.40)], ya, yb)
    b.cyl((BOOM[0][0], y - 0.28, BOOM[0][1]), (BOOM[0][0], y + 0.28, BOOM[0][1]), 0.08, seg=8, paint=PAINT_METAL)
    # boom: two box sections (foot to knee, knee to elbow), side plates at the knee
    bar(b, BOOM[0], BOOM[1], 0.30, 0.30, 0.36, y)
    bar(b, BOOM[1], BOOM[2], 0.30, 0.36, 0.28, y)
    b.box((BOOM[1][0] + 0.02, y, BOOM[1][1]), (0.40, 0.32, 0.42))
    b.cyl((BOOM[2][0], y - 0.20, BOOM[2][1] - 0.08), (BOOM[2][0], y + 0.20, BOOM[2][1] - 0.08), 0.10, seg=8,
          paint=PAINT_METAL)
    # boom cylinder (in front of the rising boom), stick cylinder on top of the boom
    b.cyl((tx + 0.32, y, DECK + 0.30), (0.62, y, 2.55), 0.10, seg=10)
    b.cyl((0.62, y, 2.55), (0.38, y, 2.74), 0.05, seg=8, paint=PAINT_METAL)
    b.cyl((-0.05, y, 3.18), (-1.60, y, 3.24), 0.08, seg=10)
    b.cyl((-1.60, y, 3.24), (-2.25, y, 3.20), 0.045, seg=8, paint=PAINT_METAL)
    # hydraulic lines along the boom
    b.tube([(tx, y + 0.17, DECK + 0.30), (0.30, y + 0.17, 2.92), (-2.0, y + 0.17, 3.05)], 0.022, paint=PAINT_BLACK)
    # stick
    bar(b, STICK[0], STICK[1], 0.22, 0.30, 0.22, y)
    # bucket, curled on the deck (teeth up and back)
    b.group = G_XBUCKET
    bx, bz = STICK[1]
    prof = [(bx + 0.48, bz + 0.18), (bx + 0.48, bz - 0.12), (bx + 0.36, bz - 0.33), (bx + 0.14, bz - 0.42),
            (bx - 0.10, bz - 0.38), (bx - 0.22, bz - 0.22), (bx - 0.22, bz - 0.02), (bx - 0.12, bz + 0.05)]
    b.prism_y(prof, y - 0.34, y + 0.34)
    b.cyl((bx, y - 0.16, bz), (bx, y + 0.16, bz), 0.07, seg=8, paint=PAINT_METAL)
    for k in range(4):
        b.box((bx - 0.26, y - 0.24 + 0.16 * k, bz - 0.06), (0.12, 0.07, 0.07), PAINT_METAL, rot_y=0.5)
    b.group = 0
    return b


# ============================================================================================ blade and arms
def blade_profile():
    """Moldboard section (x offset from the cutting edge, z above the blade bottom): curved face, top lip, back."""
    k = BLADE_H / 1.12
    return [(px, pz * k) for px, pz in
            [(0.00, 0.00), (-0.08, 0.13), (-0.15, 0.32), (-0.19, 0.55), (-0.19, 0.75), (-0.15, 0.93), (-0.08, 1.05),
             (-0.02, 1.12), (-0.14, 1.15), (-0.40, 1.12), (-0.44, 0.98), (-0.46, 0.20), (-0.38, 0.04), (-0.22, 0.00)]]


def blade():
    """Semi-U dozer blade (BUCKET): straight centre, wings angled forward, back ribs and beams, the push-arm and
    lift brackets, the cutting edge and end bits."""
    b = Builder("BUCKET")
    prof = blade_profile()
    wing_dx = 0.16

    def ring(yy, dx):
        return [(BLADE_XC + px + dx, yy, BLADE_ZB + pz) for px, pz in prof]
    b.loft([ring(-BLADE_HALF, wing_dx), ring(-WING_Y, 0.0), ring(WING_Y, 0.0), ring(BLADE_HALF, wing_dx)])
    xb = BLADE_XC - 0.46
    for yy in (-1.25, -0.60, 0.0, 0.60, 1.25):
        b.box((xb - 0.04, yy, BLADE_ZB + 0.64), (0.10, 0.07, 0.98))
    b.box((xb - 0.05, 0.0, BLADE_ZB + 0.22), (0.12, 2.90, 0.20))
    b.box((xb - 0.04, 0.0, BLADE_ZB + 1.03), (0.10, 2.70, 0.10))
    # cutting edge (bolted steel strip) and end bits
    b.loft([[(BLADE_XC + 0.005 + dx, yy, BLADE_ZB + z) for dx, z in ((0.0, 0.0), (-0.07, 0.11), (-0.11, 0.10),
                                                                       (-0.05, 0.0))]
            for yy in (-WING_Y, WING_Y)], PAINT_METAL)
    for s in (1, -1):
        b.box((BLADE_XC + wing_dx - 0.10, s * (BLADE_HALF - 0.16), BLADE_ZB + 0.07), (0.18, 0.30, 0.14), PAINT_METAL)
        b.box((xb - 0.08, s * ARM_Y, PIN.z), (0.24, 0.30, 0.30))                    # push-arm bracket
        lo, hi = sorted((s * (ARM_Y - 0.17), s * (ARM_Y + 0.17)))
        b.cyl((PIN.x, lo, PIN.z), (PIN.x, hi, PIN.z), 0.07, seg=8, paint=PAINT_METAL)
        b.box((xb - 0.06, s * LIFT_PIN.y, LIFT_PIN.z), (0.18, 0.20, 0.26))         # lift bracket
        lo, hi = sorted((s * (LIFT_PIN.y - 0.12), s * (LIFT_PIN.y + 0.12)))
        b.cyl((LIFT_PIN.x, lo, LIFT_PIN.z), (LIFT_PIN.x, hi, LIFT_PIN.z), 0.05, seg=8, paint=PAINT_METAL)
    return b


def arms():
    """Push arms (ARMS): box beams from the trunnions on the lower glacis to the blade pins, and the rods of the
    lift cylinders (they move with the blade; the barrels are on the glacis)."""
    b = Builder("ARMS")
    for s, g in ((1, G_ARM_L), (-1, G_ARM_R)):
        b.group = g
        y = s * ARM_Y
        bar(b, (TRUN.x, TRUN.z), (PIN.x - 0.06, PIN.z), ARM_W, 0.26, 0.24, y)
        lo, hi = sorted((s * (ARM_Y - ARM_W / 2 - 0.02), s * (ARM_Y + ARM_W / 2 + 0.02)))
        b.cyl((TRUN.x, lo, TRUN.z), (TRUN.x, hi, TRUN.z), 0.15, seg=12)
        d = (LIFT_PIN - LIFT_MOUNT).normalized()
        r0 = LIFT_MOUNT + d * 0.40
        b.cyl((r0.x, s * LIFT_MOUNT.y, r0.z), (LIFT_PIN.x, s * LIFT_PIN.y, LIFT_PIN.z), 0.055, seg=8,
              paint=PAINT_METAL)
    b.group = 0
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour, big and solid. HOUSECOLOR01 (EA's side plates; its bone is at the chassis origin): a stripe along
    the skirts, the whole length of both sides (each board on its panel's face group), bands along the lower cab
    sides and a panel on the cab roof. HOUSECOLOR02 (a mesh of our own, on the BUCKET bone so it moves with the
    blade): the blade's top spill plate and a board on the blade back."""
    hc01 = Builder("HOUSECOLOR01")
    for k, (x0, x1) in enumerate(PANELS):
        style.hc_board(hc01, x0 + 0.05, x1 - 0.03, 0.66, 0.96, SKIRT_Y + 0.05, t=0.015,
                       group=lambda s, k=k: (G_SKIRT_L if s > 0 else G_SKIRT_R)[k])
    z0, z1 = DECK + 0.08, DECK + 0.38
    yl0 = CAB_YL - CAB_LEAN * (z0 - DECK)
    yr0 = -CAB_YR - CAB_LEAN * (z0 - DECK)
    xf = CAB_X0 - (CAB_X0 - CAB_X0T) * (z1 - DECK) / (CAB_Z1 - DECK)
    style.hc_board(hc01, CAB_X1 + 0.06, xf - 0.06, z0, z1, yl0, t=0.014, side=(1,), lean=CAB_LEAN)
    style.hc_board(hc01, CAB_X1 + 0.06, xf - 0.06, z0, z1, yr0, t=0.014, side=(-1,), lean=CAB_LEAN)
    hc01.box((-0.72, 0.73, CAB_Z1 + 0.058), (0.98, 1.20, 0.016), PAINT_TARP)
    hc02 = Builder("HOUSECOLOR02")
    zt = BLADE_ZB + BLADE_H * 1.15 / 1.12 + 0.005
    hc02.box((BLADE_XC - 0.24, 0.0, zt), (0.30, 2 * WING_Y - 0.08, 0.02), PAINT_TARP)
    xb = BLADE_XC - 0.46
    hc02.box((xb - 0.105, 0.0, BLADE_ZB + 0.80), (0.014, 1.00, 0.32))
    return hc01, hc02


# ============================================================================================ night beams
w3dwrite.KINDS.setdefault("beam", (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\xff\xff\xff\x00",
                                   b"\xff\xff\xff\x00", 0.0, "", bytes.fromhex("03000005020100020100000200000002")))


def beams():
    """HEADLIGHT01: four planes through each roof lamp's axis, fanning to the ground ahead (game units)."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for lx, ly, lz in LAMPS:
        o = Vector((lx + 0.04, ly, lz)) * S
        far = Vector((lx + 8.0, ly + (ly - 0.73) * 0.6, 0.0)) * S
        ax = (far - o).normalized()
        side = ax.cross(Vector((0, 0, 1))).normalized()
        up = side.cross(ax).normalized()
        for k in range(4):
            a = math.pi * k / 4
            e = side * math.cos(a) + up * math.sin(a)
            pts = [o - e * 0.18 * S, far - e * 1.7 * S, far + e * 1.7 * S, o + e * 0.18 * S]
            n = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized()
            base = len(md["verts"])
            md["verts"] += [tuple(q) for q in pts]
            md["normals"] += [tuple(n)] * 4
            md["uvs"] += [(0.0, 0.004), (0.0, 0.996), (1.0, 0.996), (1.0, 0.004)]
            md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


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


# arm lift about the trunnions (positive: the blade goes down) and blade pitch about its pins (positive: the top
# tips forward), degrees: down into the ground, push, lift the load with the blade rolled back, return
ARM_KEYS = [(0, 0.0), (22, 14.0), (84, 12.5), (110, -7.0), (150, 0.0)]
PITCH_KEYS = [(0, 0.0), (10, 0.0), (30, 4.0), (84, 4.0), (110, -9.0), (150, 0.0)]


def rot_about(c, deg):
    """Model-space (game units) rotation about the y-parallel axis through c (metres); positive: +x goes down."""
    cg = c * S
    return Matrix.Translation(cg) @ Matrix.Rotation(math.radians(deg), 4, "Y") @ Matrix.Translation(-cg)


def bind_world(p):
    q = p["wq"]
    return Matrix.Translation(p["wt"]) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()


def append_dig(path, name, pivots):
    """The digging animation: channels on ARMS and BUCKET over all 151 frames, x/z translation (types 0/2) and the
    quaternion (type 6). Each is the bone's local delta D: the engine composes parent * base * T(t) * R(q), so for
    the arms D = Wa^-1 * A * Wa (A = the arm motion in model space) and for the blade (a child of ARMS, which already
    carries A) D = Wb^-1 * P * Wb (P = the pitch about the blade pins in the bind pose)."""
    names = [p["name"].upper() for p in pivots]

    def chunk(cid, payload, cont=False):
        return struct.pack("<II", cid, len(payload) | (0x80000000 if cont else 0)) + payload
    nm = name.encode("latin-1")[:15]
    nm += b"\0" * (16 - len(nm))
    body = chunk(0x201, struct.pack("<I", 0x40001) + nm + nm + struct.pack("<II", FRAMES, FPS))
    motion = {"ARMS": lambda f: rot_about(TRUN, _keys(f, ARM_KEYS)),
              "BUCKET": lambda f: rot_about(PIN, _keys(f, PITCH_KEYS))}
    for bone in ("ARMS", "BUCKET"):
        pv = names.index(bone)
        W = bind_world(pivots[pv])
        Wi = W.inverted()
        ts, qs, prev = [], [], None
        for f in range(FRAMES):
            D = Wi @ motion[bone](f) @ W
            q = D.to_quaternion()
            if prev is not None and q.dot(prev) < 0:
                q = -q
            prev = q
            ts.append(D.to_translation())
            qs.append(q)
        for axis in range(3):
            vals = [t[axis] for t in ts]
            if max(abs(v) for v in vals) < 1e-4:
                continue
            body += chunk(0x202, struct.pack("<6H", 0, FRAMES - 1, 1, axis, pv, 0) + struct.pack(f"<{FRAMES}f", *vals))
        keys = b"".join(struct.pack("<4f", q.x, q.y, q.z, q.w) for q in qs)
        body += chunk(0x202, struct.pack("<6H", 0, FRAMES - 1, 4, 6, pv, 0) + keys)
    with open(path, "ab") as f:
        f.write(chunk(0x200, body, True))


# ============================================================================================ main
def keep_groups(ob, groups):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    kill = [f for f in bm.faces if f[gl] not in groups]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def write_model(path, name, pivots, parts):
    """rmlib.export_w3d, plus ready-made mesh dicts (the beams) and per-mesh attributes."""
    meshes = []
    for p in parts:
        md = dict(p["mesh"]) if "mesh" in p else rmlib.mesh_data(p["object"], p.get("transform"))
        md.update(name=p["name"], bone=p["bone"], kind=p["kind"], texture=p["texture"], local=p.get("local", False))
        if "attr" in p:
            md["attr"] = p["attr"]
        meshes.append(md)
    return w3dwrite.write(path, name, pivots, meshes)


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-chinadozer")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    cab(ch)
    hc01, hc02 = housecolor_parts()
    # bake order = chinadozer_paint's OBJ_* ids
    builders = (ch, running_gear(1), running_gear(-1), excavator(), arms(), blade(), hc01, hc02)
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tread("TREADSL01", 1).to_object(M), tread("TREADSR01", -1).to_object(M)]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, deck=DECK, hw=HW, x_rear=X_REAR, x_glacis=X_GLACIS,
               x_nose=X_NOSE, z_nose=Z_NOSE, slope=SLOPE, skirt_y=SKIRT_Y, panels=PANELS, road_x=ROAD_X,
               wheel_z=WHEEL_Z, wheel_r=WHEEL_R, idler=list(IDLER), sprocket=list(SPROCKET),
               cab=[CAB_X0, CAB_X0T, CAB_X1, CAB_YR, CAB_YL, CAB_Z1], cab_lean=CAB_LEAN, win_z=WIN_Z,
               blade=[BLADE_XC, BLADE_ZB, BLADE_H, BLADE_HALF, WING_Y], exc_y=EXC_Y, boom=BOOM, stick=STICK)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_ChinaDozer": chinadozer_paint.paint(maps, geo, "new")[0],
        "RM_ChinaDozer_D": chinadozer_paint.paint(maps, geo, "damaged")[0],
        "RM_ChinaDozer_D1": chinadozer_paint.paint(maps, geo, "hulk")[0],
        "RM_ChinaDozerHC": chinadozer_paint.paint(maps, geo, "hc")[0],
        "RM_ChinaDozerHC_D": chinadozer_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_ChinaDozerTrack": abrams_paint.track_texture(),
        "RM_ChinaDozerTrack_D": abrams_paint.track_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}
    beam_md = beams()

    def part(obj, name, bone, kind, tex_name, transform=None):
        d = dict(object=obj, name=name, bone=bone, kind=kind, texture=tex_name + ".tga")
        if transform is not None:
            d["transform"] = transform
        return d

    def copy(name, newname, drop=None, keep=None):
        c = rmlib.copy_object(by[name], newname)
        if drop:
            rmlib.drop_groups(c, drop)
        if keep:
            keep_groups(c, keep)
        return c

    def parts(t, chassis, wheels_r, hc01_o):
        body_t, hc_t, trk_t = t
        return [part(chassis, "CHASSIS", "CHASSIS", "body", body_t),
                part(by["WHEELSL"], "WHEELSL", "CHASSIS", "body", body_t),
                part(wheels_r, "WHEELSR", "CHASSIS", "body", body_t),
                part(by["EXCAV"], "EXCAV", "CHASSIS", "body", body_t),
                part(by["ARMS"], "ARMS", "ARMS", "body", body_t),
                part(by["BUCKET"], "BUCKET", "BUCKET", "body", body_t),
                part(hc01_o, "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_t),
                part(by["HOUSECOLOR02"], "HOUSECOLOR02", "BUCKET", "housecolor", hc_t),
                part(by["TREADSL01"], "TREADSL01", "TREADSL01", "tread", trk_t),
                part(by["TREADSR01"], "TREADSR01", "TREADSR01", "tread", trk_t),
                dict(mesh=beam_md, name="HEADLIGHT01", bone="HEADLIGHT01", kind="beam", texture="Lightbeam.tga",
                     attr=0x2000)]

    report = []

    def export(fname, model, plist, anim=False):
        path = os.path.join(out_w3d, fname + ".w3d")
        write_model(path, model, orig[model].pivots, plist)
        if anim:
            append_dig(path, model, orig[model].pivots)
        report.append((fname, sum(len(rmlib.mesh_data(p["object"], p.get("transform"))["tris"])
                                  for p in plist if "object" in p)))

    # intact
    export("nvconstdoz_a", "NVCONSTDOZ_A",
           parts(("RM_ChinaDozer", "RM_ChinaDozerHC", "RM_ChinaDozerTrack"), by["CHASSIS"], by["WHEELSR"],
                 by["HOUSECOLOR01"]), anim=True)

    # damaged (REALLYDAMAGED and RUBBLE): scorched, the rear right skirt panel, the right smoke launcher, the light
    # bar, the right fuel drum and the antennas gone
    lost = {G_SKIRT_R[2], G_SMOKE_R, G_LIGHTS, G_DRUM_R, G_ANT}
    export("nvconstdoz_ad", "NVCONSTDOZ_AD",
           parts(("RM_ChinaDozer_D", "RM_ChinaDozerHC_D", "RM_ChinaDozerTrack_D"), copy("CHASSIS", "CHASSIS_D", drop=lost),
                 by["WHEELSR"], copy("HOUSECOLOR01", "HC01_D", drop={G_SKIRT_R[2]})), anim=True)

    # hulk (ChinaDeadDozerHulk: created 6.62 units behind the dozer's origin, its CHASSIS bone at its own origin, so
    # our model moves 6.62 forward). The blade (_D2), the right push arm (_D3) and the right skirts (_D4 and lost)
    # are gone, the left push arm has dropped onto the ground, two right road wheels and the excavator bucket gone,
    # the cab's fittings shot away; burnt out; the tracks are static meshes; the boards are burnt plain paint.
    sh = Matrix.Translation((-piv["CHASSIS"]["wt"][0], 0.0, 0.0))
    lost_h = set(G_SKIRT_R) | {G_SMOKE_R, G_SMOKE_L, G_LIGHTS, G_DRUM_R, G_ANT, G_RWS}
    arm_l = copy("ARMS", "ARMS_H", keep={G_ARM_L})
    hulk = [part(copy("CHASSIS", "CHASSIS_H", drop=lost_h), "CHASSIS", "CHASSIS", "body", "RM_ChinaDozer_D1", sh),
            part(by["WHEELSL"], "WHEELSL", "CHASSIS", "body", "RM_ChinaDozer_D1", sh),
            part(copy("WHEELSR", "WHEELSR_H", drop={G_WHEEL[1], G_WHEEL[2]}), "WHEELSR", "CHASSIS", "body",
                 "RM_ChinaDozer_D1", sh),
            part(copy("EXCAV", "EXCAV_H", drop={G_XBUCKET}), "EXCAV", "CHASSIS", "body", "RM_ChinaDozer_D1", sh),
            part(arm_l, "ARMS", "CHASSIS", "body", "RM_ChinaDozer_D1", sh @ rot_about(TRUN, 16.0)),
            part(copy("TREADSL01", "TRACKL_H"), "TRACKL", "CHASSIS", "body", "RM_ChinaDozerTrack_D", sh),
            part(copy("TREADSR01", "TRACKR_H"), "TRACKR", "CHASSIS", "body", "RM_ChinaDozerTrack_D", sh),
            part(copy("HOUSECOLOR01", "HC01_H", drop=set(G_SKIRT_R)), "BOARDS", "CHASSIS", "body", "RM_ChinaDozer_D1",
                 sh)]
    export("nvconstdoz_d1", "NVCONSTDOZ_D1", hulk)

    # debris (OCL_ChinaDozerExplode): each piece starts where it was on the dozer (its file origin = the OCL offset)
    def at(x, y, z):
        return Matrix.Translation((-x, -y, -z))
    export("nvconstdoz_d2", "NVCONSTDOZ_D2",
           [part(by["BUCKET"], "BUCKET", "BUCKET", "body", "RM_ChinaDozer_D1", at(8.93, 0.0, 4.13)),
            part(by["HOUSECOLOR02"], "BOARDS", "BUCKET", "body", "RM_ChinaDozer_D1", at(8.93, 0.0, 4.13))])
    export("nvconstdoz_d3", "NVCONSTDOZ_D3",
           [part(copy("ARMS", "ARMS_R", keep={G_ARM_R}), "ARMS", "ARMS", "body", "RM_ChinaDozer_D1",
                 at(5.224, -3.613, 10.611))])
    front = {G_SKIRT_R[0], G_SKIRT_R[1]}
    export("nvconstdoz_d4", "NVCONSTDOZ_D4",
           [part(copy("CHASSIS", "SKIRT_DEB", keep=front), "CHASSIS", "CHASSIS", "body", "RM_ChinaDozer_D1",
                 at(-2.588, -9.683, 3.87)),
            part(copy("HOUSECOLOR01", "SKIRT_HC", keep=front), "BOARDS", "CHASSIS", "body", "RM_ChinaDozer_D1",
                 at(-2.588, -9.683, 3.87))])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-chinadozer.txt"), "w") as f:
        f.write(f"GCZ-110-style engineering vehicle for the China Dozer: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "chinadozer.blend"))


main()
