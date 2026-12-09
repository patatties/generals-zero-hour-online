"""HMMWV M1151 (up-armoured armament carrier) for the realism mod: replaces the look of the USA Humvee (model
AVHummer; AmericaVehicleHumvee, the generals' AirF_, Lazr_ and SupW_ versions, CINE_ and the civilian-map copies all
use the same files).

    blender -b --factory-startup --python hmmwv.py -- --orig <dir with avhummer*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avhummer.w3d, avhummer_d.w3d (damaged), avhummer_d1.w3d (hulk), avhummer_d2.w3d (tyre debris),
avhummer_d3.w3d (door debris) and <out>/Art/Textures/RM_Hmmwv*.dds, plus previews in <out>/preview-hmmwv. The W3D
files keep the original names and bones (read from --orig at build time and written back unchanged), so
W3DTruckDraw's spinning tyres, the turret, the TOW upgrade swap, the muzzle flashes, the passengers' fire points,
the exit paths, the night headlight beams and the smoke bones work as before. Visual only.

Built from dimensions in metres (x forward, y left, z up; origin = the model origin on the ground) and scaled by
S game units per metre. S comes from the wheel bones, as for the M997 (m997.py), the other HMMWV: the original's
wheelbase (17.5 units) is the HMMWV's 3.30 m, so S = 5.30. The bones' track (2.15 m) is wider than the real 1.82 m:
the tyres sit 0.16 m inboard of their bones along the axle (the axis they spin about), so they still turn true,
and the body is the real M1151's 2.31 m over the fenders. The bones put the wheel centres 0.547 m over the ground:
the tyres are 0.52 m in radius (a 37-inch tyre is 0.47 m), so they stand on the ground.

Sub-objects the INI swaps (W3DTruckDraw, Upgrade_AmericaTOWMissile): TURRET is the O-GPK gunner's turret with the
M2 .50 cal; TURRETUP01 (its own bone, nearly at the same place) is the same turret with an ITAS TOW launcher on the
right side, the tube's muzzle at the fixed WEAPONB01 bone (where the missiles leave); HOUSECOLOR03 (on a child bone
of TURRETUP01) is shown with it. MUZZLEFX01 / MUZZLEFXUP01 are the M2's flash, at the original muzzle bones (the M2
reaches them at 2.0 m ahead of the turret ring: about 0.15 m long for a real M2 on an O-GPK mount).
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import hmmwv_paint  # noqa: E402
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


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


FILES = ("AVHUMMER", "AVHUMMER_D", "AVHUMMER_D1", "AVHUMMER_D2", "AVHUMMER_D3")
orig = {n: load(n) for n in FILES}
piv = {p["name"]: p for p in orig["AVHUMMER"].pivots}

S = 5.30                                    # game units per metre (wheelbase 17.5 units = 3.30 m)
M = Matrix.Scale(S, 4)
FA = piv["TIRE01"]["wt"][0] / S             # front axle (m)
RA = piv["TIRE03"]["wt"][0] / S             # rear axle
WZ = piv["TIRE01"]["wt"][2] / S             # wheel centre height
BONE_Y = piv["TIRE01"]["wt"][1] / S         # the tyre bones' half track (1.075 m)
WY = BONE_Y - 0.16                          # the tyres' half track (real 0.91 m)
TR, TW = 0.52, 0.36                         # tyre radius and width
TX = piv["TURRET"]["wt"][0] / S             # turret ring centre
TZ = piv["TURRET"]["wt"][2] / S             # turret bone height (top of the ring)
MUZZLE = Vector(piv["MUZZLE01"]["wt"]) / S
GUN_Z = MUZZLE.z
WEAPONB = Vector(piv["WEAPONB01"]["wt"]) / S   # TOW launch point: the ITAS tube's muzzle
BW = 1.155                                  # half width over the fenders (M1151: 2.31 m)
CW = 1.08                                   # cab half width
CORE = 0.70                                 # body between the wheels
ROOF = 1.93
FRONT, REAR = 2.86, -2.08                   # bumper front, tailgate rear
LAMP_X, LAMP_Y, LAMP_Z = 2.77, 0.56, 0.98   # headlights


# ============================================================================================ helpers
def vplate(b, p0, p1, z0, z1, t, paint=PAINT_BODY):
    """Vertical plate between two plan points (its centre line), thickness t."""
    (x0, y0), (x1, y1) = p0, p1
    b.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (math.hypot(x1 - x0, y1 - y0), t, z1 - z0), paint,
          rot_z=math.atan2(y1 - y0, x1 - x0))


def slab(b, corners, n, t0, t1, paint=PAINT_BODY):
    """A thin slab on a face: the four corners moved t0 and t1 along the normal n."""
    n = Vector(n).normalized()
    b.loft([[Vector(p) + n * t0 for p in corners], [Vector(p) + n * t1 for p in corners]], paint)


def annulus_z(b, c, r0, r1, z0, z1, seg=24, paint=PAINT_BODY):
    """Flat ring around a vertical axis (outer side, top, inner side, bottom)."""
    def ring(r, z):
        return [(c[0] + r * math.cos(2 * math.pi * i / seg), c[1] + r * math.sin(2 * math.pi * i / seg), z)
                for i in range(seg)]
    b.loft([ring(r1, z0), ring(r1, z1), ring(r0, z1), ring(r0, z0), ring(r1, z0)], paint,
           cap_start=False, cap_end=False)


def hood_z(x):
    """Hood top height at x (it falls from the cowl to the grille)."""
    return 1.38 - (x - 1.20) * (0.20 / 1.55)


# ============================================================================================ body
def body(b):
    # core between the wheels: engine bay, cab floor, cargo floor (the bed floor is its top), sloped grille face
    b.prism_y([(REAR + 0.03, 0.50), (2.70, 0.50), (2.80, 0.62), (2.74, 1.10), (REAR + 0.03, 1.10)], -CORE, CORE)
    # hood and front fenders: one wide panel over the front wheels, falling towards the grille, rounded nose
    b.prism_y([(1.20, 1.10), (2.70, 1.10), (2.77, 1.13), (2.75, 1.18), (1.20, 1.38)], -BW, BW)
    # fender fronts beside the grille, turn signals on them
    for s in (1, -1):
        b.box((2.70, s * 0.96, 1.05), (0.12, 0.39, 0.10))
        b.box((2.765, s * 1.00, 1.05), (0.02, 0.14, 0.06), PAINT_LIGHT)
    # headlights in the grille (with bezels), blackout drive light
    for s in (1, -1):
        b.box((LAMP_X - 0.02, s * LAMP_Y, LAMP_Z), (0.06, 0.28, 0.24))
        b.cyl((LAMP_X, s * LAMP_Y, LAMP_Z), (LAMP_X + 0.03, s * LAMP_Y, LAMP_Z), 0.09, seg=10, paint=PAINT_LIGHT)
    b.box((2.78, 0.36, 0.80), (0.03, 0.10, 0.06), PAINT_LIGHT)
    # bumper, tow shackles, front cross member
    b.box((FRONT - 0.08, 0, 0.66), (0.16, 2.24, 0.28))
    for s in (1, -1):
        b.box((FRONT + 0.02, s * 0.45, 0.62), (0.08, 0.06, 0.10), PAINT_METAL)
        b.cyl((FRONT + 0.06, s * 0.45 - 0.05, 0.62), (FRONT + 0.06, s * 0.45 + 0.05, 0.62), 0.03, seg=6, paint=PAINT_METAL)
    # raised air intake on the right of the cowl (M1151) and its grille; hood latches on the fender sides
    b.box((1.42, -0.80, 1.40), (0.36, 0.40, 0.16))
    b.box((1.42, -0.80, 1.485), (0.28, 0.32, 0.012), PAINT_GRILLE)
    for s in (1, -1):
        b.box((2.25, s * (BW + 0.01), 1.14), (0.10, 0.02, 0.05), PAINT_METAL)
    # cab: lower part between the wheels, then the armoured upper cab with the near-upright windshield
    b.prism_y([(1.36, 0.52), (-0.76, 0.52), (-0.76, 1.10), (1.36, 1.10)], -CW, CW)
    b.prism_y([(1.20, 1.10), (1.20, 1.38), (0.80, ROOF), (-1.02, ROOF), (-1.02, 1.10)], -CW, CW)
    b.box((-0.11, 0, ROOF + 0.012), (1.80, 2.10, 0.025))                 # roof plate (a drip lip all round)
    # rocker armour under the doors
    for s in (1, -1):
        b.box((0.29, s * (CW + 0.03), 0.56), (2.02, 0.05, 0.10))
    # windshield: two flat armoured panes and the centre post
    d = Vector((-0.40, 0, 0.55))
    n = Vector((0.55, 0, 0.40))
    def ws(t, y):
        return Vector((1.20, y, 1.38)) + d * t
    for y0, y1 in ((0.06, 0.98), (-0.98, -0.06)):
        slab(b, [ws(0.10, y0), ws(0.10, y1), ws(0.92, y1), ws(0.92, y0)], n, 0.0, 0.012, PAINT_GLASS)
    slab(b, [ws(0.0, -0.06), ws(0.0, 0.06), ws(1.0, 0.06), ws(1.0, -0.06)], n, 0.0, 0.02)
    # rear cab wall windows
    for s in (1, -1):
        b.box((-1.027, s * 0.45, 1.66), (0.012, 0.50, 0.26), PAINT_GLASS)
    doors(b)
    # gunner's turret ring adapter on the roof
    b.cyl((TX, 0, ROOF), (TX, 0, ROOF + 0.07), 0.64, seg=20)
    # cargo bed: fender shelves over the rear wheels, side walls, the corners behind the wheels, tailgate
    for s in (1, -1):
        b.box((-1.415, s * 0.9275, 1.105), (1.31, 0.455, 0.05))
        b.box((-1.55, s * (BW - 0.025), 1.30), (1.06, 0.05, 0.36))
        b.box((-1.99, s * 0.9275, 0.86), (0.18, 0.455, 0.52))
        b.box((REAR + 0.005, s * 0.95, 0.98), (0.02, 0.14, 0.10), PAINT_LIGHT)      # tail lights
        b.box((REAR - 0.03, s * 0.85, 0.66), (0.10, 0.26, 0.10), PAINT_METAL)      # bumperettes
        # mud flaps behind the rear wheels
        b.box((-1.93, s * 0.92, 0.72), (0.02, 0.30, 0.30), PAINT_RUBBER)
    b.box((REAR + 0.03, 0, 1.29), (0.05, 2.21, 0.38))
    b.box((REAR - 0.05, 0, 0.62), (0.12, 0.10, 0.08), PAINT_METAL)                 # pintle hook
    # running gear inboard of the tyres: geared hubs, control arms, steering track rod in front
    for wx in (FA, RA):
        for s in (1, -1):
            b.cyl((wx, s * (WY - TW / 2 - 0.08), WZ), (wx, s * (WY - TW / 2 + 0.01), WZ), 0.13, seg=10, paint=PAINT_METAL)
            b.box((wx, s * (CORE + 0.04), WZ - 0.06), (0.12, 0.16, 0.06), PAINT_METAL)
            b.box((wx - 0.10, s * (CORE + 0.04), WZ + 0.12), (0.30, 0.14, 0.05), PAINT_METAL)
    stowage(b)


def doors(b):
    """Four armoured doors as proud plates with small thick windows, hinges and handles (groups 31..34: FL, FR, RL,
    RR) and the mirrors on the front doors (40 left, 41 right)."""
    for s in (1, -1):
        y0, y1 = sorted((s * CW, s * (CW + 0.04)))
        gy0, gy1 = sorted((s * (CW + 0.04), s * (CW + 0.048)))
        b.group = 31 if s > 0 else 32
        b.prism_y([(1.16, 0.54), (0.10, 0.54), (0.10, 1.88), (0.78, 1.88), (1.16, 1.36)], y0, y1)
        b.box((0.47, s * (CW + 0.044), 1.61), (0.52, 0.008, 0.36), PAINT_GLASS)
        for hz in (0.80, 1.55):
            b.box((1.12, s * (CW + 0.05), hz), (0.07, 0.03, 0.10), PAINT_METAL)
        b.box((0.20, s * (CW + 0.055), 1.25), (0.12, 0.03, 0.04), PAINT_METAL)
        b.group = 33 if s > 0 else 34
        b.prism_y([(0.06, 0.54), (-0.74, 0.54), (-0.74, 1.12), (-0.98, 1.12), (-0.98, 1.88), (0.06, 1.88)], y0, y1)
        b.box((-0.46, s * (CW + 0.044), 1.61), (0.72, 0.008, 0.36), PAINT_GLASS)
        for hz in (0.80, 1.55):
            b.box((0.02, s * (CW + 0.05), hz), (0.07, 0.03, 0.10), PAINT_METAL)
        b.box((-0.86, s * (CW + 0.055), 1.25), (0.12, 0.03, 0.04), PAINT_METAL)
        # mirror on a bent arm from the front door's A-pillar corner
        b.group = 40 if s > 0 else 41
        b.cyl((1.06, s * (CW + 0.04), 1.50), (1.06, s * (CW + 0.20), 1.56), 0.022, seg=5, paint=PAINT_METAL)
        b.box((1.05, s * (CW + 0.26), 1.60), (0.07, 0.16, 0.28))
        b.box((1.014, s * (CW + 0.26), 1.60), (0.006, 0.12, 0.23), PAINT_GLASS)
        b.group = 0


def stowage(b):
    """Antennas at the front corners of the bed (60 left, 61 right), jerry cans against the tailgate (50) and
    ammunition cans against the cab wall (51)."""
    for s in (1, -1):
        b.group = 60 if s > 0 else 61
        b.cyl((-1.12, s * (BW - 0.03), 1.48), (-1.12, s * (BW - 0.03), 1.62), 0.05, seg=8, paint=PAINT_METAL)
        b.cyl((-1.12, s * (BW - 0.03), 1.62), (-1.14, s * (BW - 0.03), 2.75), 0.014, seg=4, paint=PAINT_BLACK)
    b.group = 50
    for y in (0.62, 0.42, -0.62):
        b.box((-1.92, y, 1.335), (0.33, 0.165, 0.47))
        b.box((-1.82, y, 1.59), (0.06, 0.05, 0.05), PAINT_METAL)
    b.group = 51
    for k, y in enumerate((-0.58, -0.40)):
        b.box((-1.18, y, 1.19), (0.30, 0.15, 0.18), PAINT_METAL)
        b.box((-1.18, y, 1.29), (0.24, 0.03, 0.02), PAINT_BLACK)
    b.group = 0


# ============================================================================================ tyres
def tyre(name, cx, cy, side):
    """37-inch run-flat tyre on the HMMWV's two-piece rim: a tube of rubber rings around the axle (y), the rim's
    dished face, the geared hub's cap; the inner side closed. Group 0 rubber, 1 rim (the hulk keeps the rims)."""
    b = Builder(name)
    seg = 16
    ph = math.pi / seg
    def ring(r, dy):
        return [(cx + r * math.cos(ph + 2 * math.pi * i / seg), cy + side * dy, WZ + r * math.sin(ph + 2 * math.pi * i / seg))
                for i in range(seg)]
    prof = [(0.27, 0.14), (0.43, 0.175), (0.50, 0.170), (TR, 0.13), (TR, -0.13), (0.50, -0.170), (0.43, -0.175),
            (0.27, -0.14)]
    b.loft([ring(r, dy) for r, dy in prof], PAINT_RUBBER, cap_start=False, cap_end=False)
    b.group = 1
    b.loft([ring(0.27, 0.14), ring(0.245, 0.105), ring(0.15, 0.095)], PAINT_BODY, cap_start=False, cap_end=False)
    b.loft([ring(0.15, 0.095), ring(0.14, 0.15), ring(0.085, 0.175)], PAINT_METAL, cap_start=False)
    b.loft([ring(0.27, -0.14), ring(0.20, -0.11)], PAINT_BODY, cap_start=False)
    b.group = 0
    return b


# ============================================================================================ turret
def turret(b, up=False):
    """O-GPK gunner's protection kit on the turret ring: front shield with ballistic glass over it, angled wings,
    side and rear plates; the M2 on its cradle; the gunner. up: the ITAS TOW launcher on the right (the shield's
    right half is cut down under the launch tube)."""
    z0 = TZ - 0.06
    def L(x, y):
        return (TX + x, y)
    annulus_z(b, (TX, 0), 0.50, 0.66, TZ - 0.09, TZ - 0.02, seg=20)       # the turning ring
    lo = TZ + 0.44                                                        # cut-down height under the TOW tube
    top_o, top_g = TZ + 0.56, TZ + 0.90                                   # plate top, glass top
    # front: the gun goes through between the two halves
    for s in (1, -1):
        cut = up and s < 0
        p0, p1 = L(0.75, s * 0.05), L(0.75, s * 0.40)
        vplate(b, p0, p1, z0, lo if cut else top_o, 0.06)
        if not cut:
            vplate(b, p0, p1, top_o, top_g, 0.04, PAINT_GLASS)
            vplate(b, p0, p1, top_g, top_g + 0.06, 0.07)
        # wing
        p0, p1 = L(0.75, s * 0.40), L(0.50, s * 0.72)
        vplate(b, p0, p1, z0, lo if cut else top_o, 0.06)
        if not cut:
            vplate(b, p0, p1, top_o, top_g, 0.04, PAINT_GLASS)
            vplate(b, p0, p1, top_g, top_g + 0.06, 0.07)
        # side and rear plates
        vplate(b, L(0.50, s * 0.72), L(-0.45, s * 0.72), z0, TZ + 0.62, 0.06)
        vplate(b, L(-0.45, s * 0.72), L(-0.68, s * 0.40), z0, TZ + 0.48, 0.06)
        # glass frame posts at the wing joints
        if not cut:
            b.box((TX + 0.75, s * 0.40, (top_o + top_g) / 2), (0.08, 0.08, top_g - top_o))
    # gun slot cover below the gun
    b.box((TX + 0.76, 0, TZ + 0.06), (0.04, 0.12, 0.24))
    # M2 .50 cal on its cradle and pintle
    gz = GUN_Z
    b.cyl((TX + 0.36, 0, z0), (TX + 0.36, 0, gz - 0.10), 0.04, seg=8, paint=PAINT_METAL)
    b.box((TX + 0.40, 0, gz - 0.08), (0.30, 0.16, 0.06), PAINT_METAL)
    b.box((TX + 0.50, 0, gz), (0.64, 0.17, 0.21), PAINT_METAL)            # receiver
    b.box((TX + 0.17, 0, gz), (0.05, 0.14, 0.14), PAINT_METAL)            # back plate
    for s in (1, -1):
        b.cyl((TX + 0.17, s * 0.06, gz), (TX + 0.08, s * 0.06, gz), 0.026, seg=5, paint=PAINT_BLACK)   # spade grips
    b.box((TX + 0.48, 0.17, gz - 0.03), (0.32, 0.14, 0.22), PAINT_BODY)  # ammo can
    b.cyl((TX + 0.81, 0, gz), (TX + 1.05, 0, gz), 0.07, seg=10, paint=PAINT_METAL)   # barrel support
    b.cyl((TX + 1.05, 0, gz), (MUZZLE.x - 0.10, 0, gz), 0.042, seg=8, paint=PAINT_METAL)
    b.cyl((MUZZLE.x - 0.10, 0, gz), (MUZZLE.x, 0, gz), 0.06, seg=8, paint=PAINT_METAL)   # flash hider
    b.cyl((MUZZLE.x - 0.005, 0, gz), (MUZZLE.x + 0.001, 0, gz), 0.032, seg=8, paint=PAINT_BLACK)
    b.box((TX + 0.86, 0, gz + 0.10), (0.07, 0.03, 0.08), PAINT_METAL)    # carrying handle
    # the gunner, standing in the hatch: torso with body armour, arms to the grips, helmet
    gx = TX - 0.14
    b.box((gx, 0, TZ + 0.22), (0.26, 0.42, 0.52), PAINT_TARP)
    b.box((gx + 0.01, 0, TZ + 0.30), (0.30, 0.44, 0.30), PAINT_BODY)      # plate carrier
    for s in (1, -1):
        b.cyl((gx + 0.02, s * 0.20, TZ + 0.44), (TX + 0.10, s * 0.07, gz - 0.02), 0.045, seg=6, paint=PAINT_TARP)
    b.cyl((gx, 0, TZ + 0.48), (gx, 0, TZ + 0.60), 0.085, seg=8, paint=PAINT_TARP)
    b.cyl((gx, 0, TZ + 0.56), (gx, 0, TZ + 0.72), 0.15, 0.10, seg=10, paint=PAINT_BODY)
    if up:
        itas(b)


def itas(b):
    """ITAS (TOW): pedestal on the turret ring, the target acquisition subsystem box with its sight windows, the
    launch tube over it with its muzzle at WEAPONB01, a battery box behind."""
    x1, y, z = WEAPONB.x, WEAPONB.y, WEAPONB.z
    x0 = x1 - 1.30
    b.cyl((TX + 0.33, y + 0.05, TZ - 0.06), (TX + 0.33, y + 0.05, z - 0.36), 0.05, seg=8, paint=PAINT_METAL)
    b.box((TX + 0.33, y + 0.05, z - 0.34), (0.16, 0.20, 0.06), PAINT_METAL)
    b.box((x0 + 0.62, y, z - 0.22), (0.64, 0.36, 0.26))                  # TAS
    b.box((x0 + 0.92, y, z - 0.22), (0.02, 0.26, 0.16), PAINT_GLASS)
    b.box((x0 + 0.30, y, z - 0.25), (0.20, 0.24, 0.16))                  # battery box
    for s in (1, -1):
        b.box((x0 + 0.62, y + s * 0.15, z - 0.10), (0.30, 0.04, 0.08), PAINT_METAL)   # tube clamps
    b.cyl((x0, y, z), (x1, y, z), 0.14, seg=14)
    b.cyl((x1 - 0.06, y, z), (x1, y, z), 0.155, seg=14, paint=PAINT_METAL)
    b.cyl((x0, y, z), (x0 + 0.06, y, z), 0.155, seg=14, paint=PAINT_METAL)
    b.cyl((x1 - 0.01, y, z), (x1 + 0.002, y, z), 0.11, seg=12, paint=PAINT_BLACK)


# ============================================================================================ team colour
def shield_boards(b, up):
    """Team-colour boards on the outside of the O-GPK's wings and side plates (the turret's band)."""
    for s in (1, -1):
        p0, p1 = Vector((TX + 0.735, s * 0.42)), Vector((TX + 0.515, s * 0.70))
        d = (p1 - p0).normalized()
        n = Vector((d.y, -d.x)) * s if s > 0 else Vector((-d.y, d.x)) * -s
        n = Vector((abs(n.x), s * abs(n.y))).normalized()
        top = TZ + (0.40 if up and s < 0 else 0.50)
        vplate(b, tuple(p0 + n * 0.036), tuple(p1 + n * 0.036), TZ + 0.02, top, 0.01)
        y0, y1 = sorted((s * 0.752, s * 0.762))
        b.prism_y([(TX + 0.47, TZ - 0.02), (TX - 0.42, TZ - 0.02), (TX - 0.42, TZ + 0.56), (TX + 0.47, TZ + 0.56)], y0, y1)
    # the M2's barrel support and the muzzle end of the barrel (the originals colour the muzzle end)
    b.cyl((TX + 0.86, 0, GUN_Z), (TX + 1.02, 0, GUN_Z), 0.08, seg=10)
    b.cyl((MUZZLE.x - 0.72, 0, GUN_Z), (MUZZLE.x - 0.11, 0, GUN_Z), 0.056, seg=8)


def housecolor_parts():
    """Big, solid team-colour areas where the original has its own (style 2): HOUSECOLOR01 (chassis): a stripe
    along both sides over the doors, two stripes along the hood, bands across the roof in front of and behind the
    turret, the turret ring's cover ring, the bed's side walls and tailgate, the tarp-covered load in the bed.
    HOUSECOLOR02 (a child bone of TURRET, so it turns with it and is hidden with it in the TOW state) and
    HOUSECOLOR03 (child of TURRETUP01, shown with it): the boards on the shield's wings and sides and a band on the
    M2's barrel; HOUSECOLOR03 also a band on the TOW tube."""
    h1 = Builder("HOUSECOLOR01")
    nz = Vector((0.20 / 1.55, 0, 1))
    def hp(x, y):
        return Vector((x, y, hood_z(x)))
    for s in (1, -1):
        ya, yb = 0.26 * s, 0.62 * s
        slab(h1, [hp(1.34, ya), hp(2.66, ya), hp(2.66, yb), hp(1.34, yb)], nz, 0.003, 0.012)
        # side stripe over the doors (and the cab side between them)
        y0, y1 = sorted((s * (CW + 0.041), s * (CW + 0.050)))
        h1.prism_y([(1.15, 0.66), (-0.97, 0.66), (-0.97, 0.94), (1.15, 0.94)], y0, y1)
        # bed side walls and the front fender sides
        y0, y1 = sorted((s * BW, s * (BW + 0.008)))
        h1.prism_y([(-1.05, 1.14), (-2.05, 1.14), (-2.05, 1.46), (-1.05, 1.46)], y0, y1)
        h1.prism_y([(1.24, 1.105), (2.70, 1.105), (2.70, 1.165), (1.24, 1.34)], y0, y1)
    # roof bands, ring cover
    h1.box((0.62, 0, ROOF + 0.028), (0.30, 1.96, 0.012))
    h1.box((-0.92, 0, ROOF + 0.028), (0.16, 1.96, 0.012))
    annulus_z(h1, (TX, 0), 0.62, 0.84, ROOF + 0.025, ROOF + 0.07, seg=24)
    # tailgate
    h1.box((REAR - 0.002, 0, 1.30), (0.008, 2.00, 0.28))
    # load in the bed
    h1.plan_z(outline([(-1.10, 0), (-1.10, 0.62), (-1.76, 0.62), (-1.76, 0)]), 1.12,
              outline([(-1.16, 0), (-1.16, 0.54), (-1.70, 0.54), (-1.70, 0)]), 1.44, PAINT_TARP)
    for y in (-0.30, 0.30):
        h1.cyl((-1.43, y - 0.24, 1.50), (-1.43, y + 0.24, 1.50), 0.10, seg=8, paint=PAINT_TARP)
    h2 = Builder("HOUSECOLOR02")
    shield_boards(h2, False)
    h3 = Builder("HOUSECOLOR03")
    shield_boards(h3, True)
    h3.cyl((WEAPONB.x - 0.75, WEAPONB.y, WEAPONB.z), (WEAPONB.x - 0.35, WEAPONB.y, WEAPONB.z), 0.146, seg=14)
    return h1, h2, h3


# ============================================================================================ effects
def muzzle_flash(pivots, fx_bone, muzzle_bone):
    """Crossed quads (both sides) in the flash bone's own space (EA's EXTnkMzl01 texture, only referenced)."""
    pv = {p["name"]: p for p in pivots}
    x0 = pv[muzzle_bone]["t"][0] - pv[fx_bone]["t"][0]
    x1, w = x0 + 5.4, 1.48
    quads = [[(x0, -w, 0), (x1, -w, 0), (x1, w, 0), (x0, w, 0)], [(x0, 0, -w), (x1, 0, -w), (x1, 0, w), (x0, 0, w)]]
    uv = [(0.0, 0.27), (1.0, 0.27), (1.0, 0.76), (0.0, 0.76)]
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for q in quads:
        n = Vector(q[1]) - Vector(q[0])
        n = n.cross(Vector(q[3]) - Vector(q[0])).normalized()
        for pts, nn, uu in ((q, n, uv), (q[::-1], -n, uv[::-1])):
            base = len(md["verts"])
            md["verts"] += pts
            md["normals"] += [tuple(nn)] * 4
            md["uvs"] += uu
            md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


# the night headlight beams: the game's Lightbeam texture, additive and two-sided like the original's
w3dwrite.KINDS.setdefault("beam", (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\xff\xff\xff\x00",
                                   b"\xff\xff\xff\x00", 0.0, "", bytes.fromhex("03000005020100020100000200000002")))


def beams(sides):
    """Four planes through each lamp's axis, fanning from the lens to 7.4 m ahead (model space, game units).
    W3DModelDraw shows meshes named HEADLIGHT* only at night."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for s in sides:
        o = Vector((LAMP_X + 0.03, s * LAMP_Y, LAMP_Z)) * S
        for k in range(4):
            a = math.pi * k / 4
            e = Vector((0, math.cos(a), math.sin(a)))
            far = o + Vector((7.4 * S, 0, -0.10 * S))
            pts = [o - e * 0.22 * S, far - e * 1.6 * S, far + e * 1.6 * S, o + e * 0.22 * S]
            n = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized()
            base = len(md["verts"])
            md["verts"] += [tuple(p) for p in pts]
            md["normals"] += [tuple(n)] * 4
            md["uvs"] += [(0.0, 0.004), (0.0, 0.996), (1.0, 0.996), (1.0, 0.004)]
            md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


# ============================================================================================ main
def mesh(o, name, bone, kind, texture, transform=None, local=False, **kw):
    md = rmlib.mesh_data(o, transform)
    md.update(name=name, bone=bone, kind=kind, texture=texture, local=local, **kw)
    return md


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-hmmwv")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    body(ch)
    tu = Builder("TURRET")
    turret(tu)
    tup = Builder("TURRETUP01")
    turret(tup, up=True)
    wheels = {"TIRE01": (FA, 1), "TIRE02": (FA, -1), "TIRE03": (RA, 1), "TIRE04": (RA, -1)}
    tyres = [tyre(n, x, s * WY, s) for n, (x, s) in wheels.items()]
    hcs = housecolor_parts()
    # bake order = hmmwv_paint's OBJ_* ids: CHASSIS, TURRET, TURRETUP01, TIRE01-04, HOUSECOLOR01-03
    objs = [b.to_object(M, cleanup=False) for b in [ch, tu, tup] + tyres + list(hcs)]
    by = {o.name: o for o in objs}

    rmlib.atlas_unwrap(objs)
    # bake the parts that move apart from the rest: the tyres spin (no fender shadow on them) and the upgrade
    # turret is never shown with the plain one
    away = {"TURRETUP01": (0, 60, 0), "HOUSECOLOR03": (0, 60, 0), "TIRE01": (0, -60, 0), "TIRE02": (0, -90, 0),
            "TIRE03": (0, -120, 0), "TIRE04": (0, -150, 0)}
    for n, off in away.items():
        by[n].location = off
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    for n in away:
        by[n].location = (0, 0, 0)
    bpy.context.view_layer.update()
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, wheels=[[FA, WY, WZ], [FA, -WY, WZ], [RA, WY, WZ], [RA, -WY, WZ]],
               tx=TX, tz=TZ, roof=ROOF, cw=CW, bw=BW, front=FRONT, rear=REAR, weaponb=list(WEAPONB))
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Hmmwv": hmmwv_paint.paint(maps, geo, "new")[0],
        "RM_Hmmwv_D": hmmwv_paint.paint(maps, geo, "damaged")[0],
        "RM_Hmmwv_D1": hmmwv_paint.paint(maps, geo, "hulk")[0],
        "RM_HmmwvHC": hmmwv_paint.paint(maps, geo, "hc")[0],
        "RM_HmmwvHC_D": hmmwv_paint.paint(maps, geo, "hc_damaged")[0],
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(objs, 35.0)

    def model(fname, tex_, hc_tex, chassis, lamps):
        pv = orig[fname].pivots
        names = {p["name"] for p in pv}
        t = tex_ + ".tga"
        m = [mesh(chassis, "CHASSIS", "CHASSIS", "body", t),
             mesh(by["TURRET"], "TURRET", "TURRET", "body", t),
             mesh(by["TURRETUP01"], "TURRETUP01", "TURRETUP01", "body", t)]
        for n in wheels:
            m.append(mesh(by[n], n, n, "body", t))
        for n in ("HOUSECOLOR01", "HOUSECOLOR02", "HOUSECOLOR03"):
            m.append(mesh(by[n], n, n, "housecolor", hc_tex + ".tga"))
        for fx, mz in (("MUZZLEFX01", "MUZZLE01"), ("MUZZLEFXUP01", "MUZZLEUP01")):
            m.append(dict(muzzle_flash(pv, fx, mz), name=fx, bone=fx, kind="fx", texture="EXTnkMzl01.tga", local=True))
        hl = [n for n in names if n.startswith("HEADLIGHT")][0]
        m.append(dict(beams(lamps), name=hl, bone=hl, kind="beam", texture="Lightbeam.tga", attr=0x2000))
        # review copies (preview dir, never packed): each turret state alone, no night beams, for render.py
        for tag, drop in (("plain", ("TURRETUP01", "HOUSECOLOR03")), ("tow", ("TURRET", "HOUSECOLOR02"))):
            keep = [q for q in m if q["name"] not in drop and not q["name"].startswith("HEADLIGHT")]
            w3dwrite.write(os.path.join(out_prev, f"{fname.lower()}_{tag}.w3d"), fname, pv, keep)
        return w3dwrite.write(os.path.join(out_w3d, fname.lower() + ".w3d"), fname, pv, m)

    report = []
    report.append(("avhummer", model("AVHUMMER", "RM_Hmmwv", "RM_HmmwvHC", by["CHASSIS"], (1, -1))))
    # damaged: scorched, the left mirror, the right antenna and the jerry cans gone, the left headlight out (EA's
    # damaged Humvee has only the right beam, on HEADLIGHT02)
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {40, 50, 61})
    report.append(("avhummer_d", model("AVHUMMER_D", "RM_Hmmwv_D", "RM_HmmwvHC_D", ch_d, (-1,))))

    # hulk: burnt out, the front doors and two tyres flung off (OCL_FinalHumveeDebris), the other two burnt down to
    # their rims; it has settled 0.25 m
    sink = Matrix.Translation((0, 0, -0.25 * S))
    ch_h = rmlib.copy_object(by["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, {31, 32, 40, 41, 50, 60, 61})
    hulk = [mesh(ch_h, "CHASSIS", "CHASSIS", "body", "RM_Hmmwv_D1.tga", sink)]
    for n in ("TIRE01", "TIRE04"):
        r = rmlib.copy_object(by[n], n + "_H")
        rmlib.drop_groups(r, {0})
        hulk.append(mesh(r, "RIM" + n[-2:], "CHASSIS", "body", "RM_Hmmwv_D1.tga", sink))
    report.append(("avhummer_d1", w3dwrite.write(os.path.join(out_w3d, "avhummer_d1.w3d"), "AVHUMMER_D1",
                                                 orig["AVHUMMER_D1"].pivots, hulk)))
    # tyre debris: a burnt tyre and rim, centred on its bone
    c = Matrix.Translation(-Vector((FA, WY, WZ)) * S)
    report.append(("avhummer_d2", w3dwrite.write(os.path.join(out_w3d, "avhummer_d2.w3d"), "AVHUMMER_D2",
                                                 orig["AVHUMMER_D2"].pivots,
                                                 [mesh(by["TIRE01"], "TIRE01", "TIRE01", "body", "RM_Hmmwv_D1.tga", c)])))
    # door debris: the front left door in DOOR02's own space (x along the door from the hinge edge, y up, z out)
    door = rmlib.copy_object(by["CHASSIS"], "DOOR")
    rmlib.drop_groups(door, set(range(0, 31)) | {32, 33, 34, 40, 41, 50, 51, 60, 61})
    rot = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    dt = rot @ Matrix.Translation(-Vector((1.16, CW + 0.04, 1.21)) * S)
    report.append(("avhummer_d3", w3dwrite.write(os.path.join(out_w3d, "avhummer_d3.w3d"), "AVHUMMER_D3",
                                                 orig["AVHUMMER_D3"].pivots,
                                                 [mesh(door, "DOOR02", "DOOR02", "body", "RM_Hmmwv_D1.tga", dt, local=True)])))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-hmmwv.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "hmmwv.blend"))


main()
