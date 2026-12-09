"""Shaanxi SX2190-style 6x6 military cargo truck for the realism mod: replaces the look of the China Supply Truck
(model NVSSupplyTk; ChinaVehicleSupplyTruck and the Boss_, Infa_, Nuke_ and Tank_ generals' copies use the same
files). The name stays "Supply Truck" (the label is shared with the GLA trucks); only the model and the cameo change.

    blender -b --factory-startup --python supplytruck.py -- --orig <dir with nvssupplytk*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvssupplytk.w3d, nvssupplytk_d.w3d (REALLYDAMAGED and RUBBLE), nvssupplytk_d1.w3d (the hulk
DeadChinaSupplyTruckHulk), nvssupplytk_d2..d5.w3d (OCL_ChinaSupplyTruckDeathEffect's debris: a dropside with its
rail, a tyre, a supply crate, an exhaust stack; plain meshes without bones, as EA's), textures
<out>/Art/Textures/RM_Sx2190*.dds, the report <out>/build-report-supplytruck.txt and previews (texture PNGs, bake
npz, supplytruck.blend) in <out>/preview-supplytruck. The W3D files keep the original names and bones (read from
--orig at build time and written back unchanged). Visual only: no INI changes.

What the INI does with the model: W3DTruckDraw spins the six tyre bones TIRE01-06 (left front 01, right front 02,
middle 03 / 04, rear 05 / 06; the front pair also steers, about the bones' z), so each tyre is its own mesh TIREnn on
its bone. CARGO01 is hidden by default and shown while CARRYING (the supply crates in the bed): our crates, a
tarp-covered pallet and fuel drums are the mesh CARGO01 on bone CARGO01. Team colour: HOUSECOLOR01 (EA's red bed
rails) and HOUSECOLOR02 (EA's boxes under the bed front). HEADLIGHT01/02 are the night beams (main file only), and
EXHAUST01/02, SMOKE01-06, TREADFX01-08 and FLAG are effect points. No animation.

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
SX2190-type forward-control (cab-over) 6x6: about 7.8 m long, 2.5 m wide, cab roof 2.95 m; the square tilt cab over
the front axle with a split windshield, the headlights in the bumper, a roof hatch, two exhaust stacks behind the
cab (EA has two EXHAUST bones; the real truck has one: a comic twin), a spare wheel between cab and bed, a steel
dropside cargo bed on a bogie of two rear axles, here with stake posts and a top rail all round (EA's red rails).

S = 4.4 game units per metre: the scale rule S = 4.57 * (D / 7) ^ -0.3 gives 4.42 for the 7.8 m truck, and EA's tyre
bones fit it: front axle to first rear axle 16.3 units = 3.71 m, the bogie 6.06 units = 1.38 m (an SX2190-type
wheelbase is about 3.85 + 1.40 m), wheel centres 2.645 units up = 0.60 m (1.20 m tyres; real 14.00 R20 1.24 m). The
bones' track (2.74 m) is wider than the truck: the tyres are drawn at 1.10 m from the centre line (0.27 m inboard of
their bones, along the axle they spin about), so they turn true; when the front wheels steer they swing about the bone,
a little off centre (EA's troop crawler does the same). The truck is 34.2 units long (EA's 34.5) and 11.6 wide
(EA's 15.9).
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import supplytruck_paint as sp  # noqa: E402
import w3dwrite  # noqa: E402
import dds  # noqa: E402
from rmlib import (Builder, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.4                     # game units per metre (see the docstring)
M = Matrix.Scale(S, 4)

NAMES = ("NVSSUPPLYTK", "NVSSUPPLYTK_D", "NVSSUPPLYTK_D1", "NVSSUPPLYTK_D2", "NVSSUPPLYTK_D3", "NVSSUPPLYTK_D4",
         "NVSSUPPLYTK_D5")


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in NAMES}
PIV = {n: {p["name"]: p for p in orig[n].pivots} for n in NAMES}
piv = PIV["NVSSUPPLYTK"]


def wvec(p):
    return Vector(p["wt"])


def bone_m(name):
    return wvec(piv[name]) / S


# ============================================================================================ dimensions (m)
FA = bone_m("TIRE01").x             # front axle  (2.28)
MA = bone_m("TIRE03").x             # first rear axle (-1.43)
RA = bone_m("TIRE05").x             # last rear axle (-2.80)
WZ = bone_m("TIRE01").z             # wheel centre height = tyre radius (0.60)
TR, TW, TY = WZ, 0.42, 1.10         # tyre radius, width, centre |y|
RIM_R = 0.36
LEFT_TIRES = ("TIRE01", "TIRE03", "TIRE05")
RIGHT_TIRES = ("TIRE02", "TIRE04", "TIRE06")
AXLE = {"TIRE01": FA, "TIRE02": FA, "TIRE03": MA, "TIRE04": MA, "TIRE05": RA, "TIRE06": RA}

FRONT = 3.70                        # bumper front face
CAB_F, CAB_FT = 3.52, 3.40          # cab front face at the bottom and at the roof (raked)
CAB_R = 1.58                        # cab rear wall
CAB_Z0, ROOF = 1.25, 2.95
CW = 1.21                           # cab half width
BED_F, REAR = 1.20, -4.10           # bed front (headboard), tailgate
FLOOR = 1.40                        # bed floor top
BW = 1.27                           # bed half width (dropsides' outer faces)
DROP_TOP = 1.92                     # dropside top
RAIL_Z0, RAIL_Z1 = 2.40, 2.62       # top rail (team colour)
EXH = [bone_m("EXHAUST01"), bone_m("EXHAUST02")]
LAMP_X, LAMP_Y, LAMP_Z = 3.715, 0.86, 0.96
HATCH = (2.55, -0.45)
POSTS = [BED_F - 0.10, 0.02, -1.30, -2.62, REAR + 0.10]

# face groups (variants drop some)
G_MIRROR_L, G_MIRROR_R, G_STACK_L, G_STACK_R, G_ANT, G_SPARE = 1, 2, 3, 4, 5, 6
G_DROP_L, G_DROP_R, G_TAILGATE, G_GLASS, G_HATCH, G_VISOR, G_FLAP = 7, 8, 9, 10, 11, 12, 13
G_STEP_L, G_STEP_R, G_BUMPER, G_TANK, G_TOOLBOX, G_ROOFHC = 14, 15, 16, 17, 18, 19
G_TYRE, G_RIM, G_HUB = 40, 41, 42
G_WOOD, G_CRATE, G_TARPLOAD, G_DRUM, G_ONE = 50, 51, 52, 53, 54


def cab_x(z):
    """Cab front face x at height z (raked back towards the roof)."""
    return CAB_F - (CAB_F - CAB_FT) * (z - CAB_Z0) / (ROOF - 0.10 - CAB_Z0)


def slab(b, corners, n, t0, t1, paint=PAINT_BODY):
    n = Vector(n).normalized()
    b.loft([[Vector(p) + n * t0 for p in corners], [Vector(p) + n * t1 for p in corners]], paint)


def rect(x0, x1, hy, z):
    return [(x0, -hy, z), (x1, -hy, z), (x1, hy, z), (x0, hy, z)]


# ============================================================================================ cab
def cab(b):
    zc = ROOF - 0.10
    # the tilt cab: a box with the raked front face and a chamfered roof edge
    b.loft([rect(CAB_R, CAB_F, CW, CAB_Z0), rect(CAB_R, CAB_FT, CW, zc), rect(CAB_R + 0.05, CAB_FT - 0.07, CW - 0.10, ROOF)])
    nf = Vector((1.0, 0.0, (CAB_F - CAB_FT) / (zc - CAB_Z0))).normalized()
    def fp(z, y):
        return Vector((cab_x(z), y, z))
    # split windshield (two panes and the centre post), its frame lip
    b.group = G_GLASS
    for y0, y1 in ((0.06, 1.08), (-1.08, -0.06)):
        slab(b, [fp(1.98, y0), fp(1.98, y1), fp(2.72, y1), fp(2.72, y0)], nf, 0.0, 0.012, PAINT_GLASS)
    b.group = 0
    slab(b, [fp(1.93, -1.14), fp(1.93, 1.14), fp(1.98, 1.14), fp(1.98, -1.14)], nf, 0.0, 0.03)
    # front panel: two grille halves either side of a centre plate (the star goes there)
    for s in (1, -1):
        y0, y1 = sorted((s * 0.30, s * 0.92))
        slab(b, [fp(1.36, y0), fp(1.36, y1), fp(1.84, y1), fp(1.84, y0)], nf, 0.0, 0.02, PAINT_GRILLE)
    # sun visor over the windshield
    b.group = G_VISOR
    b.box((CAB_FT + 0.05, 0, ROOF - 0.12), (0.22, 2.30, 0.05), rot_y=-0.15)
    b.group = 0
    # roof: marker lights at the front edge, the gunner's hatch (right), a vent
    for y in (-0.30, 0.0, 0.30):
        b.box((CAB_FT - 0.10, y, ROOF + 0.03), (0.06, 0.12, 0.06), PAINT_LIGHT)
    hx, hy = HATCH
    b.cyl((hx, hy, ROOF - 0.01), (hx, hy, ROOF + 0.07), 0.40, seg=16)
    b.group = G_HATCH
    b.cyl((hx, hy, ROOF + 0.07), (hx, hy, ROOF + 0.12), 0.34, 0.31, seg=16)
    b.box((hx + 0.30, hy, ROOF + 0.10), (0.10, 0.16, 0.08), PAINT_METAL)
    b.group = 0
    b.box((2.00, 0.55, ROOF + 0.05), (0.40, 0.40, 0.10))
    b.box((2.00, 0.55, ROOF + 0.105), (0.32, 0.32, 0.012), PAINT_GRILLE)
    # doors: proud plates with the side window, handles, hinges; steps behind the front wheel
    for s in (1, -1):
        y0, y1 = sorted((s * CW, s * (CW + 0.03)))
        b.prism_y([(1.86, 1.30), (3.30, 1.30), (cab_x(2.70) - 0.08, 2.72), (1.86, 2.72)], y0, y1)
        b.group = G_GLASS
        b.box((2.62, s * (CW + 0.032), 2.33), (1.10, 0.008, 0.66), PAINT_GLASS)
        b.group = 0
        b.box((1.95, s * (CW + 0.045), 1.86), (0.16, 0.03, 0.05), PAINT_METAL)
        for hz in (1.55, 2.45):
            b.box((3.28, s * (CW + 0.04), hz), (0.06, 0.03, 0.14), PAINT_METAL)
        # grab handle at the rear cab corner
        b.box((1.66, s * (CW + 0.05), 2.10), (0.03, 0.03, 0.60), PAINT_METAL)
        b.group = G_STEP_L if s > 0 else G_STEP_R
        ya, yb = sorted((s * 0.95, s * 1.20))
        for zst in (0.62, 0.96):
            b.prism_y([(1.40, zst - 0.03), (1.66, zst - 0.03), (1.66, zst + 0.03), (1.40, zst + 0.03)], ya, yb, PAINT_METAL)
        b.box((1.40, s * 1.18, 0.95), (0.04, 0.04, 0.70), PAINT_METAL)
        b.group = 0
        # mirrors on bent arms from the front corners
        b.group = G_MIRROR_L if s > 0 else G_MIRROR_R
        b.cyl((cab_x(2.55) - 0.05, s * CW, 2.55), (cab_x(2.55) + 0.02, s * (CW + 0.30), 2.55), 0.025, seg=5,
              paint=PAINT_METAL)
        b.cyl((cab_x(1.95) - 0.05, s * CW, 1.95), (cab_x(2.55) + 0.02, s * (CW + 0.30), 2.20), 0.02, seg=5,
              paint=PAINT_METAL)
        mx = cab_x(2.55) + 0.02
        b.box((mx, s * (CW + 0.34), 2.36), (0.07, 0.24, 0.44))
        b.box((mx - 0.037, s * (CW + 0.34), 2.36), (0.006, 0.19, 0.38), PAINT_GLASS)
        b.group = 0
    # rear cab window
    b.group = G_GLASS
    b.box((CAB_R - 0.005, 0.0, 2.40), (0.012, 0.90, 0.32), PAINT_GLASS)
    b.group = 0
    # whip antenna on the left rear roof corner
    b.group = G_ANT
    b.cyl((1.80, 1.02, ROOF), (1.80, 1.02, ROOF + 0.14), 0.05, seg=6, paint=PAINT_METAL)
    b.cyl((1.80, 1.02, ROOF + 0.14), (1.66, 1.02, ROOF + 1.30), 0.012, seg=4, paint=PAINT_BLACK)
    b.group = 0


def front_end(b):
    # bumper with the headlights in its ends, tow hooks, a red-and-white centre (painted)
    b.group = G_BUMPER
    b.box((FRONT - 0.09, 0.0, 0.95), (0.18, 2.44, 0.34))
    b.group = 0
    for s in (1, -1):
        b.box((LAMP_X - 0.01, s * LAMP_Y, LAMP_Z), (0.04, 0.34, 0.22), PAINT_BLACK)
        b.cyl((LAMP_X, s * LAMP_Y, LAMP_Z), (LAMP_X + 0.02, s * LAMP_Y, LAMP_Z), 0.085, seg=10, paint=PAINT_LIGHT)
        b.box((LAMP_X + 0.01, s * (LAMP_Y + 0.13), LAMP_Z + 0.07), (0.03, 0.06, 0.05), PAINT_LIGHT)
        b.box((FRONT + 0.03, s * 0.42, 0.72), (0.12, 0.10, 0.12), PAINT_METAL)
        b.cyl((FRONT + 0.08, s * 0.42 - 0.07, 0.72), (FRONT + 0.08, s * 0.42 + 0.07, 0.72), 0.04, seg=6,
              paint=PAINT_METAL)
        # front mudguards: a flat guard over the tyre's front half and a flap behind it
        b.box((FA + 0.30, s * TY, 1.235), (0.70, 0.50, 0.03), PAINT_METAL)
        b.group = G_FLAP
        b.box((FA - 0.70, s * TY, 0.86), (0.02, 0.46, 0.52), PAINT_RUBBER)
        b.group = 0
    # engine and gearbox block under the cab, the front axle beam and its differential
    b.box((2.30, 0.0, 0.98), (2.10, 1.30, 0.54))
    b.cyl((FA, -0.88, WZ), (FA, 0.88, WZ), 0.09, seg=8, paint=PAINT_METAL)
    b.box((FA, 0.0, WZ), (0.40, 0.40, 0.36), PAINT_METAL)


def chassis_rear(b):
    # frame rails, cross members
    for s in (1, -1):
        b.box(((REAR + 0.05 + 3.55) / 2, s * 0.48, 0.95), (3.55 - REAR - 0.05, 0.10, 0.30), PAINT_METAL)
    for x in (0.70, -0.70, -3.60):
        b.box((x, 0.0, 0.95), (0.10, 0.86, 0.22), PAINT_METAL)
    # bogie: two axle beams with differentials, the walking-beam leaf springs between them
    for ax in (MA, RA):
        b.cyl((ax, -0.88, WZ), (ax, 0.88, WZ), 0.09, seg=8, paint=PAINT_METAL)
        b.box((ax, 0.0, WZ), (0.40, 0.42, 0.38), PAINT_METAL)
    for s in (1, -1):
        b.box(((MA + RA) / 2, s * 0.62, 0.80), (1.60, 0.12, 0.14), PAINT_METAL)
        b.box(((MA + RA) / 2, s * 0.62, 0.92), (0.22, 0.16, 0.20), PAINT_METAL)
        # rear mud flaps behind the bogie
        b.group = G_FLAP
        b.box((RA - 0.70, s * TY, 0.95), (0.02, 0.46, 0.66), PAINT_RUBBER)
        b.group = 0
    # fuel tank (left) and battery / tool box (right) between the front and the middle wheels (team colour on them)
    b.group = G_TANK
    b.cyl((-0.62, 1.00, 0.82), (1.02, 1.00, 0.82), 0.27, seg=14)
    b.box((1.08, 1.00, 1.10), (0.10, 0.12, 0.06), PAINT_METAL)
    for x in (-0.30, 0.70):
        b.box((x, 0.80, 0.82), (0.06, 0.40, 0.58), PAINT_METAL)
    b.group = G_TOOLBOX
    b.box((0.20, -1.02, 0.84), (1.50, 0.46, 0.56))
    b.box((0.20, -1.255, 1.08), (1.40, 0.02, 0.04), PAINT_METAL)
    b.group = 0
    # rear under-run bar, tail lights, tow pintle
    b.box((REAR + 0.10, 0.0, 0.66), (0.14, 2.20, 0.16))
    for s in (1, -1):
        b.box((REAR + 0.12, s * 0.80, 0.86), (0.04, 0.06, 0.30), PAINT_METAL)
        b.box((REAR + 0.02, s * 0.95, 0.66), (0.03, 0.22, 0.10), PAINT_LIGHT)
    b.box((REAR + 0.02, 0.0, 0.88), (0.16, 0.22, 0.14), PAINT_METAL)


def exhausts(b):
    """Two vertical exhaust stacks behind the cab's rear corners (EXHAUST01 left, 02 right at their tips), with
    perforated heat shields and slanted rain caps."""
    for k, e in enumerate(EXH):
        s = 1 if e.y > 0 else -1
        b.group = G_STACK_L if s > 0 else G_STACK_R
        top = e.z - 0.06
        b.cyl((e.x, e.y, 1.10), (e.x, e.y, top), 0.075, seg=10, paint=PAINT_METAL)
        b.cyl((e.x, e.y, 2.15), (e.x, e.y, 3.05), 0.11, seg=10)
        b.cyl((e.x, e.y, top), (e.x + 0.05, e.y, top + 0.09), 0.085, seg=10, paint=PAINT_BLACK)
        for z in (1.65, 2.75):
            b.box(((e.x + CAB_R) / 2, e.y - s * 0.07, z), (CAB_R - e.x + 0.06, 0.05, 0.05), PAINT_METAL)
        b.group = 0


def spare(b):
    """Spare wheel upright between the cab and the headboard (axis along x)."""
    b.group = G_SPARE
    cx, cz = (CAB_R + BED_F) / 2 + 0.01, FLOOR + TR - 0.02
    seg = 16
    def ring(r, x):
        return [(x, r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    w = 0.17
    b.loft([ring(RIM_R, cx - w), ring(TR - 0.06, cx - w - 0.01), ring(TR, cx - w + 0.06), ring(TR, cx + w - 0.06),
            ring(TR - 0.06, cx + w + 0.01), ring(RIM_R, cx + w), ring(RIM_R, cx - w)], PAINT_RUBBER,
           cap_start=False, cap_end=False)
    b.cyl((cx - 0.10, 0, cz), (cx + 0.12, 0, cz), RIM_R, seg=12)
    b.box((cx, 0.0, 1.23), (0.30, 0.90, 0.28), PAINT_METAL)
    b.group = 0


def bed(b):
    """Steel dropside bed: sub-frame, floor, headboard with a cab guard, dropsides with stake posts up to the rail
    (the rail itself is team colour), tailgate; the bogie's mudguards under the floor edges."""
    b.box(((BED_F + REAR) / 2, 0.0, 1.20), (BED_F - REAR, 1.20, 0.20), PAINT_METAL)
    b.box(((BED_F + REAR) / 2, 0.0, FLOOR - 0.05), (BED_F - REAR, 2 * BW, 0.10))
    # headboard and cab guard
    b.box((BED_F - 0.03, 0.0, (FLOOR + 2.30) / 2), (0.06, 2 * BW, 2.30 - FLOOR))
    for y in (-0.80, -0.27, 0.27, 0.80):
        b.box((BED_F - 0.03, y, 2.46), (0.05, 0.05, 0.32), PAINT_METAL)
    b.box((BED_F - 0.03, 0.0, RAIL_Z1 - 0.03), (0.07, 2 * BW, 0.06), PAINT_METAL)
    for s in (1, -1):
        b.group = G_DROP_L if s > 0 else G_DROP_R
        ya, yb = sorted((s * (BW - 0.06), s * BW))
        b.prism_y([(REAR + 0.06, FLOOR), (BED_F - 0.06, FLOOR), (BED_F - 0.06, DROP_TOP), (REAR + 0.06, DROP_TOP)],
                  ya, yb)
        # stiffening ribs: a top lip and a lower rail on the outside
        ya2, yb2 = sorted((s * BW, s * (BW + 0.025)))
        b.prism_y([(REAR + 0.10, DROP_TOP - 0.05), (BED_F - 0.10, DROP_TOP - 0.05), (BED_F - 0.10, DROP_TOP),
                   (REAR + 0.10, DROP_TOP)], ya2, yb2)
        b.prism_y([(REAR + 0.10, FLOOR + 0.02), (BED_F - 0.10, FLOOR + 0.02), (BED_F - 0.10, FLOOR + 0.10),
                   (REAR + 0.10, FLOOR + 0.10)], ya2, yb2)
        # dropside hinges and the latches
        for x in (-0.60, -2.60):
            b.box((x, s * (BW + 0.03), FLOOR + 0.06), (0.14, 0.04, 0.06), PAINT_METAL)
        for x in (BED_F - 0.12, REAR + 0.12):
            b.box((x, s * (BW + 0.03), DROP_TOP - 0.15), (0.06, 0.04, 0.16), PAINT_METAL)
        # stake posts from the dropside to the rail
        for x in POSTS:
            b.box((x, s * (BW - 0.05), (DROP_TOP + RAIL_Z0) / 2 + 0.01), (0.07, 0.07, RAIL_Z0 - DROP_TOP + 0.02),
                  PAINT_METAL)
        b.group = 0
        # bogie mudguards
        b.box(((MA + RA) / 2, s * TY, 1.26), (MA - RA + 1.40, 0.50, 0.03), PAINT_METAL)
    # tailgate with hinges and its two latch chains
    b.group = G_TAILGATE
    b.box((REAR + 0.03, 0.0, (FLOOR + DROP_TOP) / 2), (0.06, 2 * BW - 0.02, DROP_TOP - FLOOR))
    b.box((REAR - 0.005, 0.0, DROP_TOP - 0.03), (0.025, 2 * BW - 0.08, 0.05))
    for y in (-0.80, 0.0, 0.80):
        b.box((REAR - 0.01, y, FLOOR + 0.04), (0.04, 0.14, 0.06), PAINT_METAL)
    b.group = 0


# ============================================================================================ tyre
def wheel(b):
    """One wheel at TIRE01's place (left front; outer face +y): a chunky cross-country tyre, the steel disc rim
    recessed into it, the central tyre-inflation hub. Copies go on the other tyre bones (the right ones turned)."""
    cx, cz = FA, WZ
    seg = 18
    y0, y1 = TY - TW / 2, TY + TW / 2
    prof = [(RIM_R + 0.02, y0 + 0.02), (TR - 0.08, y0), (TR, y0 + 0.07), (TR, y1 - 0.07), (TR - 0.08, y1),
            (RIM_R + 0.02, y1 - 0.02)]
    def ring(r, y):
        return [(cx + r * math.cos(2 * math.pi * i / seg), y, cz + r * math.sin(2 * math.pi * i / seg))
                for i in range(seg)]
    b.group = G_TYRE
    b.loft([ring(r, y) for r, y in prof + prof[:1]], PAINT_RUBBER, cap_start=False, cap_end=False)
    b.group = G_RIM
    b.cyl((cx, y1 - 0.12, cz), (cx, y1 - 0.06, cz), RIM_R + 0.02, seg=14)
    b.cyl((cx, y1 - 0.06, cz), (cx, y1 - 0.02, cz), 0.25, 0.23, seg=14)
    b.group = G_HUB
    b.cyl((cx, y1 - 0.02, cz), (cx, y1 + 0.07, cz), 0.15, 0.12, seg=10, paint=PAINT_METAL)
    b.box((cx + 0.11, y1 + 0.02, cz + 0.10), (0.07, 0.06, 0.07), PAINT_METAL)      # tyre-inflation valve
    b.group = 0


# ============================================================================================ cargo (CARGO01)
def crate(b, cx, cy, z0, lx, ly, lz, paint=PAINT_BODY):
    """A supply crate with a lid lip and two rope handles."""
    b.box((cx, cy, z0 + (lz - 0.05) / 2), (lx, ly, lz - 0.05), paint)            # body (the lid sits on it:
    b.box((cx, cy, z0 + lz - 0.025), (lx + 0.04, ly + 0.04, 0.05), paint)       # no coplanar faces)
    b.box((cx + lx / 2 + 0.015, cy, z0 + lz * 0.55), (0.03, ly * 0.35, 0.04), PAINT_METAL)
    b.box((cx - lx / 2 - 0.015, cy, z0 + lz * 0.55), (0.03, ly * 0.35, 0.04), PAINT_METAL)


def cargo(b):
    """The load shown while CARRYING: wooden supply crates two high at the front, a tarp-covered pallet load, olive
    ammunition boxes, and four fuel drums at the tailgate. Group G_ONE: the crate thrown as debris (_D4)."""
    z0 = FLOOR
    b.group = G_WOOD
    for cy in (0.60, -0.60):
        crate(b, 0.60, cy, z0, 1.00, 1.08, 0.44)
    crate(b, 0.62, 0.60, z0 + 0.44, 0.96, 1.04, 0.42)
    b.group = G_ONE
    crate(b, 0.62, -0.60, z0 + 0.44, 0.96, 1.04, 0.42)
    # tarp-covered pallet: a rounded bundle lashed with ropes
    b.group = G_TARPLOAD
    x0, x1 = -1.42, -0.05
    b.box(((x0 + x1) / 2, 0.0, z0 + 0.06), (x1 - x0 + 0.04, 2.20, 0.12), PAINT_METAL)
    def tp(x, k):
        return [(x, 1.06 * k, z0 + 0.12), (x, 1.03 * k, z0 + 0.62 * k), (x, 0.80 * k, z0 + 0.84 * k),
                (x, -0.80 * k, z0 + 0.84 * k), (x, -1.03 * k, z0 + 0.62 * k), (x, -1.06 * k, z0 + 0.12)]
    b.loft([tp(x0, 0.94), tp(x0 + 0.08, 1.0), tp(x1 - 0.08, 1.0), tp(x1, 0.94)], PAINT_TARP)
    for x in (x0 + 0.30, x1 - 0.30):
        b.box((x, 0.0, z0 + 0.89), (0.05, 1.70, 0.03), PAINT_BLACK)
        for s in (1, -1):
            b.box((x, s * 1.085, z0 + 0.50), (0.05, 0.02, 0.76), PAINT_BLACK)
    # olive ammunition boxes, 3 x 3, two layers
    b.group = G_CRATE
    for i, x in enumerate((-1.75, -2.17, -2.59)):
        for j, y in enumerate((0.72, 0.0, -0.72)):
            crate(b, x, y, z0, 0.38, 0.66, 0.30)
            if (i + j) % 2 == 0:
                crate(b, x, y, z0 + 0.30, 0.38, 0.66, 0.30)
    # fuel drums at the tailgate, a yellow band painted
    b.group = G_DRUM
    for x in (-3.15, -3.75):
        for y in (0.62, -0.62):
            b.cyl((x, y, z0), (x, y, z0 + 0.86), 0.28, seg=12)
            b.cyl((x, y, z0 + 0.86), (x, y, z0 + 0.88), 0.25, seg=12, paint=PAINT_METAL)
            b.cyl((x + 0.12, y + 0.08, z0 + 0.88), (x + 0.12, y + 0.08, z0 + 0.92), 0.04, seg=6, paint=PAINT_METAL)
    b.group = 0


# ============================================================================================ team colour
def housecolor01(b):
    """HOUSECOLOR01: the top rails along both sides of the bed (EA's red rails; thick, comic) and a band on the
    upper half of each dropside's outer face. The rails across the headboard and over the tailgate end too."""
    for s in (1, -1):
        b.group = G_DROP_L if s > 0 else G_DROP_R
        b.box(((BED_F + REAR) / 2, s * (BW - 0.05), (RAIL_Z0 + RAIL_Z1) / 2), (BED_F - REAR - 0.10, 0.13,
                                                                              RAIL_Z1 - RAIL_Z0))
        ya, yb = sorted((s * (BW + 0.026), s * (BW + 0.040)))
        b.prism_y([(REAR + 0.14, 1.60), (BED_F - 0.14, 1.60), (BED_F - 0.14, DROP_TOP - 0.07),
                   (REAR + 0.14, DROP_TOP - 0.07)], ya, yb)
        b.group = 0
    # rear cross rail over the tailgate on two posts
    b.group = G_TAILGATE
    b.box((REAR + 0.10, 0.0, (RAIL_Z0 + RAIL_Z1) / 2), (0.13, 2 * BW - 0.02, RAIL_Z1 - RAIL_Z0))
    b.group = 0


def housecolor02(b):
    """HOUSECOLOR02 (EA's boxes under the bed front): the fuel tank's middle band, the tool box's outer face, a board
    across the cab roof."""
    b.group = G_TANK
    b.cyl((-0.25, 1.00, 0.82), (0.65, 1.00, 0.82), 0.285, seg=14)
    b.group = G_TOOLBOX
    b.box((0.20, -1.262, 0.80), (1.38, 0.016, 0.40))
    b.group = G_ROOFHC
    b.box((1.95 + 0.05, 0.0, ROOF + 0.008), (0.06, 2.10, 0.016))
    b.box((1.92, -0.55, ROOF + 0.008), (0.40, 1.00, 0.016))
    b.group = 0


# ============================================================================================ effects
w3dwrite.KINDS.setdefault("beam", (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\xff\xff\xff\x00",
                                   b"\xff\xff\xff\x00", 0.0, "", bytes.fromhex("03000005020100020100000200000002")))


def beam(s):
    """Four planes through the lamp's axis, fanning from the lens to 7.4 m ahead (model space, game units).
    W3DModelDraw shows meshes named HEADLIGHT* only at night."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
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


# ============================================================================================ export
def merged(objs_tr, name, bone, kind, texture):
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o, tr in objs_tr:
        d = rmlib.mesh_data(o, tr)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name=name, bone=bone, kind=kind, texture=texture)
    return md


def keep_groups(ob, keep):
    """Deletes every face whose group is not in keep (debris pieces cut from a part)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[gl] not in keep], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-supplytruck")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    cab(ch)
    front_end(ch)
    chassis_rear(ch)
    exhausts(ch)
    spare(ch)
    bed(ch)
    wh = Builder("WHEEL")
    wheel(wh)
    cg = Builder("CARGO")
    cargo(cg)
    h1 = Builder("HC01")
    housecolor01(h1)
    h2 = Builder("HC02")
    housecolor02(h2)
    # bake order = supplytruck_paint's OBJ_* ids
    objs = [b_.to_object(M, cleanup=False) for b_ in (ch, wh, cg, h1, h2)]
    by = {o.name: o for o in objs}
    rmlib.atlas_unwrap(objs)
    # the wheel spins and the cargo comes and goes: bake them away from the body (no fender / crate shadows)
    away = {"WHEEL": (0, -80, 0), "CARGO": (0, 80, 0)}
    for n, off in away.items():
        by[n].location = off
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    for n in away:
        by[n].location = (0, 0, 0)
    bpy.context.view_layer.update()
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, fa=FA, ma=MA, ra=RA, wz=WZ, tr=TR, tw=TW, ty=TY, rim_r=RIM_R,
               front=FRONT, cab_f=CAB_F, cab_ft=CAB_FT, cab_r=CAB_R, cab_z0=CAB_Z0, roof=ROOF, cw=CW, bed_f=BED_F,
               rear=REAR, floor=FLOOR, bw=BW, drop_top=DROP_TOP, rail=[RAIL_Z0, RAIL_Z1], lamp=[LAMP_X, LAMP_Y, LAMP_Z],
               hatch=list(HATCH))
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {}
    for var, suf in (("new", ""), ("damaged", "_D"), ("hulk", "_D1"), ("hc", "HC"), ("hc_damaged", "HC_D")):
        tex["RM_Sx2190" + suf] = sp.paint(maps, geo, var)[0]
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(objs, 35.0)

    def copy(name, newname, drop=None, keep=None):
        c = rmlib.copy_object(by[name], newname)
        if drop:
            rmlib.drop_groups(c, drop)
        if keep:
            keep_groups(c, keep)
        return c

    c0g = Vector((FA, TY, WZ)) * S          # the wheel object's centre (game units)

    def wheel_at(bone, extra=Matrix()):
        """The wheel object (built at TIRE01's place) onto a tyre bone's axle at the drawn track, turned round for the
        right side; extra: a tilt about the wheel centre (the hulk)."""
        left = bone in LEFT_TIRES
        c = Vector((AXLE[bone], TY if left else -TY, WZ)) * S
        rot = Matrix() if left else Matrix.Rotation(math.pi, 4, "Z")
        return Matrix.Translation(c) @ extra @ rot @ Matrix.Translation(-c0g)

    report = []

    def write(fname, meshes, pivots=None):
        model = fname.upper()
        n = w3dwrite.write(os.path.join(out_w3d, fname + ".w3d"), model,
                           orig[model].pivots if pivots is None else pivots, meshes)
        report.append((fname, n))

    def vehicle(fname, chassis, texture, hc_texture, night):
        model = fname.upper()
        m = [merged([(chassis, None)], "NVSSUPPLYTK", "NVSSUPPLYTK", "body", texture)]
        for tb in LEFT_TIRES + RIGHT_TIRES:
            m.append(merged([(by["WHEEL"], wheel_at(tb))], tb, tb, "body", texture))
        m.append(merged([(by["CARGO"], None)], "CARGO01", "CARGO01", "body", texture))
        m.append(merged([(by["HC01"], None)], "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_texture))
        m.append(merged([(by["HC02"], None)], "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", hc_texture))
        if night:
            for hl, s in (("HEADLIGHT01", 1), ("HEADLIGHT02", -1)):
                m.append(dict(beam(s), name=hl, bone=hl, kind="beam", texture="Lightbeam.tga", attr=0x2000))
        write(fname, m)
        # review copy (preview dir, never packed): without the cargo and the night beams, for render.py
        keep = [q for q in m if q["name"] != "CARGO01" and not q["name"].startswith("HEADLIGHT")]
        w3dwrite.write(os.path.join(out_prev, fname + "_empty.w3d"), model, orig[model].pivots, keep)

    vehicle("nvssupplytk", by["CHASSIS"], "RM_Sx2190.tga", "RM_Sx2190HC.tga", True)
    # damaged: scorched, the right mirror, the left exhaust stack, the antenna and the sun visor gone
    vehicle("nvssupplytk_d", copy("CHASSIS", "CHASSIS_D", drop={G_MIRROR_R, G_STACK_L, G_ANT, G_VISOR}),
            "RM_Sx2190_D.tga", "RM_Sx2190HC_D.tga", False)

    # hulk: burnt out and settled 0.15 m; glass, mirrors, antenna, visor, hatch lid, the left stack, the spare wheel,
    # the right dropside with its rail (debris _D2) and the tailgate gone; the middle left tyre thrown (debris _D3,
    # EA's hulk has no TIRE03), two tyres burnt down to their rims, the rest knocked askew. No team colour, no cargo
    # (EA's hulk has neither bone): the left rail stays as burnt steel.
    sink = Matrix.Translation((0, 0, -0.15 * S))
    drop_h = {G_MIRROR_L, G_MIRROR_R, G_STACK_L, G_ANT, G_SPARE, G_DROP_R, G_TAILGATE, G_GLASS, G_HATCH, G_VISOR,
              G_FLAP}
    ch_h = copy("CHASSIS", "CHASSIS_H", drop=drop_h)
    rail_h = copy("HC01", "HC01_H", drop={G_DROP_R, G_TAILGATE})
    hulk = [merged([(ch_h, sink), (rail_h, sink)], "NVSSUPPLYTK", "NVSSUPPLYTK", "body", "RM_Sx2190_D1.tga")]
    rims = copy("WHEEL", "WHEEL_RIM", drop={G_TYRE})
    tilts = {"TIRE01": (rims, -6), "TIRE02": (by["WHEEL"], 9), "TIRE04": (by["WHEEL"], -4), "TIRE05": (rims, 5),
             "TIRE06": (by["WHEEL"], 12)}
    for tb, (o, deg) in tilts.items():
        tilt = Matrix.Rotation(math.radians(deg), 4, "X")
        # the rims sit on the ground, the burnt tyres sag 0.08 m
        drop = Matrix.Translation((0, 0, -((TR - RIM_R - 0.02) if o is rims else 0.08) * S))
        hulk.append(merged([(o, drop @ wheel_at(tb, tilt))], tb, tb, "body", "RM_Sx2190_D1.tga"))
    write("nvssupplytk_d1", hulk)

    # ---- debris (no bones; centred on the origin like EA's)
    def debris(fname, parts, centre, rot=Matrix()):
        t = rot @ Matrix.Translation(-Vector(centre) * S)
        md = merged([(o, t) for o in parts], fname.upper(), "", "body", "RM_Sx2190_D1.tga")
        report.append((fname, w3dwrite.write(os.path.join(out_w3d, fname + ".w3d"), fname.upper(), [], [md])))

    # _d2: the right dropside with its posts and rail, long in x, thin in y (as EA's plank)
    debris("nvssupplytk_d2", [copy("CHASSIS", "DEB_DROP", keep={G_DROP_R}), copy("HC01", "DEB_RAIL", keep={G_DROP_R})],
           ((BED_F + REAR) / 2, -BW, (FLOOR + RAIL_Z1) / 2))
    # _d3: a tyre on its rim (axle along y, as EA's)
    debris("nvssupplytk_d3", [by["WHEEL"]], (FA, TY, WZ))
    # _d4: a supply crate
    debris("nvssupplytk_d4", [copy("CARGO", "DEB_CRATE", keep={G_ONE})], (0.62, -0.60, FLOOR + 0.44 + 0.21))
    # _d5: the left exhaust stack (gone from _d and the hulk), upright
    e = EXH[0]
    debris("nvssupplytk_d5", [copy("CHASSIS", "DEB_STACK", keep={G_STACK_L})], (e.x, e.y, (1.10 + e.z) / 2))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-supplytruck.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "supplytruck.blend"))


main()
