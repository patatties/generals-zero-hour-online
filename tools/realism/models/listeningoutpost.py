"""ZBL-08 radar reconnaissance vehicle (8x8, folding battlefield-surveillance radar, EO mast) for the realism mod:
replaces the look of the China Listening Outpost (models NVLOutpost* in Zero Hour).

    blender -b --factory-startup --python listeningoutpost.py -- --orig <dir with nvloutpost*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvloutpost.w3d (the vehicle), nvloutpost_d.w3d (REALLYDAMAGED), nvloutpost_d1.w3d (RUBBLE: vehicle
and wrecked radar together), nvloutpost_d3.w3d (the hulk ChinaVehicleListeningOutpostDeadHull), the radar module
nvloutpost_a / _ad (moving: folded), _b / _bd (deployed: scanning), _c / _cd (the unfold transition), the debris
nvloutpost_d2 (the radar panel), _d4 (an outrigger beam, thrown twice), _d5 (the radar pedestal, no bones), textures
<out>/Art/Textures/RM_Zbl08Rcn*.dds, <out>/build-report-listeningoutpost.txt and previews (texture PNGs, bake.npz,
listeningoutpost.blend) in <out>/preview-listeningoutpost. Every file keeps the original's bones (read from --orig at
build time and written back unchanged). Visual only: no INI changes.

How the Listening Outpost uses its models (ChinaVehicleListeningOutpost and the generals' copies): two draw modules on
one object. W3DTruckDraw draws the vehicle NVLOUTPOST (TIRE01-04 spin, the front pair steers; _D when REALLYDAMAGED,
_D1 as RUBBLE with the sub-object TURRET01 hidden because OCL_InitialListeningOutpostDebris throws the radar as _D2;
IRFX = the stealth detector's IR lens flare; HEADLIGHT = the night beam). A second W3DModelDraw draws the radar module
on the same origin: NVLOUTPOST_B standing still (deployed, its animation turns TURRET01 and sweeps SMALLDISH, LOOP),
NVLOUTPOST_A moving (folded, SMALLDISH sweeps), NVLOUTPOST_C for the transition (ONCE to deploy, ONCE_BACKWARDS to
fold), _AD / _BD / _CD when really damaged, NONE as rubble. The A, B and C files have the same bones in two rest
poses (A = C = folded, B = deployed); w3dwrite drops EA's animation chunks, so this script writes its own (same names,
frame counts, 30 fps, channels on the same pivots; deltas on the rest pose as the engine applies them).

The real-world shape: the PLA's ZBL-08 8x8 family (8.0 m hull, pointed amphibious bow with the trim vane on the
glacis, engine front right, driver front left, two water-jets at the rear) as a radar reconnaissance vehicle: a raised
mission module on the rear hull, a battlefield-surveillance radar on a turntable at its rear end (the big flat phased
array lies face down on the module roof for travel and swings up over its rear hinge to lean back 45 degrees when
deployed, then turns round and round), an EO / IR sensor head with a small dish antenna on a telescopic mast at the
front of the roof (SMALLDISH, it sweeps left and right), a fixed ESM / IR sensor post in the middle of the roof (its top
is the IRFX lens flare) and two swing-out stabiliser legs (ARM05 / ARM06 with the jacks HOUSECOLOR04 / 05).

Built in metres, x forward, y left, z up, origin on the ground at the model origin; S = 4.39 game units per metre (the
scale rule S = 4.57 * (D / 7) ^ -0.3 for the 8.0 m hull). Bones stay exactly where they are: the four wheel bones
(TIRE01-04) take axles 1 and 4 (they spin; the front pair steers), axles 2 and 3 are fixed wheels on the chassis 1.45 m
inboard. The bones' wheelbase is 5.34 m (the real ZBL-08 about 4.9 m: stretched 9 %) and their track 2.1 m: the tyres
(1.10 m, the bones 0.52 m up) sit 0.17 m outboard of their bones along the axle, so they still spin true. The hull is
8.2 m long (nose at x 4.20, ramp at -4.00), the mission module roof 2.75 m (the passengers' FIREPOINTs on its edges),
the turntable top on TURRET01 at 3.18 m. EA's outrigger pivots are under the hull sides between axles 2 and 3 and fold
the arms forward along the hull: the beams run 0.55 m outboard of their pivots and 0.3-0.5 m above them, so when folded
they lie along the hull side over the wheels and the jacks stand beside the second wheels; deployed they swing 45
degrees out and the jacks (HOUSECOLOR04 / 05 translate 0.58 m down) put their feet on the ground. EA's toe petals
(TOE13-18) have no mesh here: our jacks have round feet. The mast parts are baked 8 m to the side of the vehicle (no
baked shadows of the raised radar on the roof, which it does not cover while folded).
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import listeningoutpost_paint as lp  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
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

S = 4.39                    # game units per metre
M = Matrix.Scale(S, 4)
OFF = lp.MAST_OFF           # the mast parts are baked this many metres to the left (+y) of the vehicle
M_MAST = Matrix.Translation((0.0, OFF * S, 0.0)) @ M
TEX = "RM_Zbl08Rcn"

NAMES = ["NVLOUTPOST", "NVLOUTPOST_D", "NVLOUTPOST_D1", "NVLOUTPOST_D2", "NVLOUTPOST_D3", "NVLOUTPOST_D4",
         "NVLOUTPOST_D5", "NVLOUTPOST_A", "NVLOUTPOST_AD", "NVLOUTPOST_B", "NVLOUTPOST_BD", "NVLOUTPOST_C",
         "NVLOUTPOST_CD"]
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
PIV = {n: {p["name"].upper(): p for p in w3dwrite.world_pivots([dict(p) for p in orig[n].pivots])} for n in NAMES}


def wmat(f, bone):
    p = PIV[f][bone]
    x, y, z, w = p["wq"]
    return Matrix.Translation(Vector(p["wt"])) @ Quaternion((w, x, y, z)).to_matrix().to_4x4()


def bone_m(f, bone):
    return Vector(PIV[f][bone]["wt"]) / S


def axes(f, bone):
    x, y, z, w = PIV[f][bone]["wq"]
    r = Quaternion((w, x, y, z)).to_matrix()
    return Vector(r.col[0]), Vector(r.col[1]), Vector(r.col[2])


# ============================================================================================ dimensions (m)
V, B = "NVLOUTPOST", "NVLOUTPOST_B"       # design poses: the vehicle's, and the deployed radar module's
WHEEL_R, WHEEL_W = 0.55, 0.42
WHEEL_Z = bone_m(V, "TIRE01").z
WHEEL_Y = 1.22                            # tyre centre (the bones at 1.05)
AX1, AX4 = bone_m(V, "TIRE01").x, bone_m(V, "TIRE03").x
AXLES = [AX1, AX1 - 1.45, AX4 + 1.45, AX4]
BELLY, SPON, ROOF = 0.50, 1.15, 2.10
HW, HW_TOP = 1.48, 1.40                   # upper hull half width at the sponson and under the roof chamfer
LW = 1.00
X_REAR, X_GLACIS, X_NOSE = -4.00, 3.35, 4.20
Z_NOSE = 1.42
SLOPE = math.atan2(ROOF - Z_NOSE, X_NOSE - X_GLACIS)
SIDE_LEAN = (HW - HW_TOP) / (ROOF - 0.12 - SPON)
MOD_Z = 2.75                              # mission module roof
MOD_X = (-4.20, 1.55, 1.20)               # rear, front at the bottom, front at the top
MOD_HW = (1.30, 1.22)
MOD_LEAN = (MOD_HW[0] - MOD_HW[1]) / (MOD_Z - ROOF)
TT = bone_m(B, "TURRET01")                # turntable axis, its top
HINGE = bone_m(B, "BOX31")                # the radar's hinge (on the centre line)
PX, PY, PZ = axes(B, "BOX31")             # panel: width, length (from the hinge), face normal
LN = bone_m(B, "LINE27")
LX, LY, LZ = axes(B, "LINE27")
SD = bone_m(B, "SMALLDISH")
IR = bone_m(V, "IRFX")
PANEL_U, PANEL_V, PANEL_W = 1.45, (0.25, 2.25), (0.12, 0.40)
REST_X = -1.75                            # travel rests under the folded panel
BINS = [(0.70, 2.45), (-3.70, -0.60)]
ARM_OUT, ARM_C = 0.55, (0.28, 0.46)       # outrigger beam: outboard offset, height over the pivot

# face groups
G_BIN = {(1, 0): 10, (1, 1): 11, (-1, 0): 12, (-1, 1): 13}
G_JERRY, G_ANT, G_REST, G_LIGHT_L, G_LIGHT_R, G_EXH, G_VANE, G_HATCH, G_MIRROR = 14, 15, 16, 17, 18, 19, 20, 21, 22
G_WHEEL = (30, 31, 32, 33)
G_PBOX, G_DISH, G_BEAM, G_HOUSING, G_FOOT, G_FACE, G_TTBOX, G_HC_TOP = 40, 41, 42, 43, 44, 45, 46, 47


def glacis_z(x):
    return ROOF if x <= X_GLACIS else ROOF - (x - X_GLACIS) * math.tan(SLOPE)


def side_y(z):
    return HW - SIDE_LEAN * (z - SPON)


# ============================================================================================ vehicle
def hull(b):
    def up(x, zb, zt, wb, wt, ch=0.12):
        return [(x, wb, zb), (x, wt, zt - ch), (x, wt - ch, zt), (x, -(wt - ch), zt), (x, -wt, zt - ch), (x, -wb, zb)]
    b.loft([up(X_REAR, SPON, ROOF - 0.06, HW, HW_TOP), up(X_REAR + 0.04, SPON, ROOF, HW, HW_TOP),
            up(X_GLACIS, SPON, ROOF, HW, HW_TOP), up(X_NOSE, SPON, Z_NOSE, 1.30, 1.22, 0.08)])

    def low(x, zv):
        zs = min(SPON - 0.03, zv + 0.25)
        return [(x, LW, SPON), (x, LW, zs), (x, 0.40, zv), (x, -0.40, zv), (x, -LW, zs), (x, -LW, SPON)]
    b.loft([low(X_REAR + 0.02, 0.85), low(-3.70, BELLY), low(3.20, BELLY), low(X_NOSE - 0.04, 1.12)])
    # mission module on the rear hull: chamfered box, sloped front
    bot = outline([(MOD_X[1], 0.0), (MOD_X[1], 1.18), (MOD_X[1] - 0.10, MOD_HW[0]), (MOD_X[0] + 0.10, MOD_HW[0]),
                   (MOD_X[0], 1.20), (MOD_X[0], 0.0)])
    top = outline([(MOD_X[2], 0.0), (MOD_X[2], 1.10), (MOD_X[2] - 0.10, MOD_HW[1]), (MOD_X[0] + 0.08, MOD_HW[1]),
                   (MOD_X[0], 1.14), (MOD_X[0], 0.0)])
    b.plan_z(bot, ROOF - 0.01, top, MOD_Z)
    # turntable base ring on the module roof, roof hatches at the front firing points, periscopes
    b.cyl((TT.x, TT.y, MOD_Z - 0.01), (TT.x, TT.y, 2.84), 0.74, seg=20, paint=PAINT_METAL)
    b.group = G_HATCH
    for s in (1, -1):
        b.cyl((0.30, s * 0.62, MOD_Z - 0.01), (0.30, s * 0.62, MOD_Z + 0.10), 0.30, seg=12)
        b.cyl((0.30, s * 0.62, MOD_Z + 0.10), (0.30, s * 0.62, MOD_Z + 0.15), 0.24, seg=12)
        b.box((0.62, s * 0.62, MOD_Z + 0.08), (0.08, 0.16, 0.08), PAINT_GLASS)
    b.group = 0
    # travel rests for the folded radar
    b.group = G_REST
    for s in (1, -1):
        b.box((REST_X, s * 0.90, (MOD_Z + 3.27) / 2), (0.12, 0.12, 3.27 - MOD_Z), PAINT_METAL)
        b.box((REST_X, s * 0.90, 3.28), (0.32, 0.26, 0.04), PAINT_RUBBER)
        b.box((REST_X, s * 0.90, MOD_Z + 0.03), (0.30, 0.30, 0.06), PAINT_METAL)
    b.group = 0
    # ESM / IR sensor post (its top = IRFX)
    b.box((IR.x, IR.y, MOD_Z + 0.04), (0.34, 0.34, 0.08), PAINT_METAL)
    b.cyl((IR.x, IR.y, MOD_Z + 0.08), (IR.x, IR.y, IR.z - 0.20), 0.055, seg=8, paint=PAINT_METAL)
    b.cyl((IR.x, IR.y, IR.z - 0.22), (IR.x, IR.y, IR.z - 0.06), 0.17, 0.17, seg=12)
    b.cyl((IR.x, IR.y, IR.z - 0.06), (IR.x, IR.y, IR.z + 0.03), 0.17, 0.06, seg=12, paint=PAINT_GLASS)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        b.box((IR.x + 0.18 * math.cos(a), IR.y + 0.18 * math.sin(a), IR.z - 0.14), (0.05, 0.10, 0.10), PAINT_BLACK,
              rot_z=a)
    # whip antennas at the module's rear corners
    b.group = G_ANT
    for s in (1, -1):
        b.cyl((-3.95, s * 1.05, MOD_Z - 0.01), (-3.95, s * 1.05, MOD_Z + 0.12), 0.045, seg=6, paint=PAINT_METAL)
        b.cyl((-3.95, s * 1.05, MOD_Z + 0.12), (-3.80, s * 1.05, MOD_Z + 1.35), 0.012, 0.006, seg=4, paint=PAINT_BLACK)
    b.group = 0
    # front roof: driver's hatch (left) with periscopes, engine grilles (right), the telescopic EO mast's base
    b.cyl((2.55, 0.62, ROOF - 0.01), (2.55, 0.62, ROOF + 0.10), 0.32, seg=14)
    b.cyl((2.55, 0.62, ROOF + 0.10), (2.55, 0.62, ROOF + 0.15), 0.25, seg=12)
    for dy in (-0.18, 0.0, 0.18):
        b.box((2.88, 0.62 + dy, ROOF + 0.07), (0.07, 0.14, 0.09), PAINT_GLASS, rot_z=dy * 1.2)
    b.box((2.30, -0.72, ROOF + 0.015), (0.85, 0.85, 0.03), PAINT_GRILLE)
    b.box((1.86, 0.62, ROOF + 0.02), (0.40, 0.55, 0.04))
    b.box((SD.x, SD.y, ROOF + 0.05), (0.40, 0.40, 0.10), PAINT_METAL)
    for z0, z1, r in ((ROOF + 0.10, 2.55, 0.12), (2.55, 2.88, 0.10), (2.88, SD.z - 0.01, 0.08)):
        b.cyl((SD.x, SD.y, z0), (SD.x, SD.y, z1), r, seg=10, paint=PAINT_METAL)
        b.cyl((SD.x, SD.y, z1 - 0.05), (SD.x, SD.y, z1), r + 0.025, seg=10, paint=PAINT_METAL)
    # glacis: the folded trim vane (amphibious), splash ribs; headlight groups on the nose face
    gz, a = glacis_z, SLOPE
    b.group = G_VANE
    b.box((3.80, 0.0, gz(3.80) + 0.05), (0.62, 2.30, 0.10), PAINT_BODY, rot_y=a)
    for s in (1, -1):
        b.box((3.47, s * 1.05, gz(3.47) + 0.10), (0.16, 0.10, 0.16), PAINT_METAL, rot_y=a)
    b.group = 0
    for s in (1, -1):
        b.group = G_LIGHT_L if s > 0 else G_LIGHT_R
        b.box((X_NOSE + 0.02, s * 0.88, 1.29), (0.08, 0.34, 0.16), PAINT_BODY)
        b.box((X_NOSE + 0.065, s * 0.88, 1.29), (0.012, 0.26, 0.10), PAINT_LIGHT)
        b.box((X_NOSE + 0.10, s * 0.88, 1.29), (0.03, 0.40, 0.03), PAINT_METAL)
        b.group = 0
        b.box((X_NOSE - 0.15, s * 0.55, 0.92), (0.16, 0.14, 0.14), PAINT_METAL)    # tow eyes
        # rear: tail lights, the two water-jets under the ramp, tow hooks
        b.box((X_REAR - 0.02, s * 1.20, 1.92), (0.04, 0.16, 0.10), PAINT_LIGHT)
        b.cyl((X_REAR + 0.05, s * 0.72, 0.80), (X_REAR - 0.34, s * 0.72, 0.80), 0.25, 0.23, seg=12)
        b.cyl((X_REAR - 0.34, s * 0.72, 0.80), (X_REAR - 0.36, s * 0.72, 0.80), 0.18, seg=12, paint=PAINT_BLACK)
        b.box((X_REAR - 0.08, s * 1.18, 0.98), (0.16, 0.14, 0.14), PAINT_METAL)
    # rear ramp (frame proud of the rear plate) with its door, a jerrycan rack beside it
    b.box((X_REAR - 0.02, 0.0, 1.45), (0.04, 1.40, 1.00))
    b.box((X_REAR - 0.05, 0.30, 1.50), (0.03, 0.42, 0.70))
    b.group = G_JERRY
    for k in range(2):
        b.box((X_REAR - 0.14, -0.98 + 0.26 * k, 1.55), (0.22, 0.20, 0.44))
    b.group = 0
    # side stowage bins over the wheels, the exhaust on the right, mirrors
    for s in (1, -1):
        for k, (x0, x1) in enumerate(BINS):
            b.group = G_BIN[(s, k)]
            ya, yb = sorted((s * (side_y(1.90) - 0.03), s * (side_y(1.90) + 0.22)))
            b.prism_y([(x0, 1.78), (x1, 1.78), (x1, 2.04), (x0 + 0.02, 2.06)], ya, yb)
            b.box(((x0 + x1) / 2, s * (side_y(1.90) + 0.225), 1.98), (x1 - x0 - 0.20, 0.012, 0.03), PAINT_METAL)
        b.group = G_MIRROR
        b.box((3.20, s * 1.52, 2.20), (0.05, 0.16, 0.22), PAINT_METAL)
        b.cyl((3.20, s * 1.36, 2.06), (3.20, s * 1.50, 2.14), 0.015, seg=4, paint=PAINT_METAL)
        b.group = 0
    b.group = G_EXH
    ys = -(side_y(1.92) + 0.08)
    b.box((2.80, ys, 1.92), (0.52, 0.18, 0.26))
    b.box((2.80, ys - 0.095, 1.92), (0.42, 0.012, 0.18), PAINT_GRILLE)
    b.group = 0
    # hull side: a bolted rail under the stripe, the outrigger housings' slots between axles 2 and 3
    for s in (1, -1):
        b.box((0.07, s * (side_y(1.25) + 0.01), 1.25), (0.55, 0.03, 0.22), PAINT_BLACK)


def wheel(b, x, side):
    yc = side * WHEEL_Y
    yo = yc + side * WHEEL_W / 2
    ya, yb = sorted((yc - side * WHEEL_W / 2, yo))
    b.ring_tube((x, WHEEL_Z), 0.34, WHEEL_R, ya, yb, seg=18, paint=PAINT_RUBBER)
    ra, rb = sorted((yo - side * 0.06, yo - side * 0.02))
    b.cyl((x, ra, WHEEL_Z), (x, rb, WHEEL_Z), 0.34, seg=12)
    ha, hb = sorted((yo - side * 0.03, yo + side * 0.04))
    b.cyl((x, ha, WHEEL_Z), (x, hb, WHEEL_Z), 0.15, seg=8, paint=PAINT_METAL)
    b.box((x + 0.10, yo + side * 0.02, WHEEL_Z + 0.09), (0.06, 0.04, 0.06), PAINT_METAL)


def running_gear(b):
    for x in AXLES:
        for s in (1, -1):
            ya, yb = sorted((s * (LW - 0.02), s * (WHEEL_Y - WHEEL_W / 2 + 0.02)))
            b.cyl((x, ya, WHEEL_Z), (x, yb, WHEEL_Z), 0.10, seg=8, paint=PAINT_METAL)
            b.box((x - 0.22, s * (LW + 0.03), WHEEL_Z + 0.16), (0.50, 0.08, 0.10), PAINT_METAL)
    for i, x in ((0, AXLES[1]), (1, AXLES[2])):
        for s in (1, -1):
            b.group = G_WHEEL[2 * i + (0 if s > 0 else 1)]
            wheel(b, x, s)
    b.group = 0


def housecolor_vehicle():
    """HOUSECOLOR02 (EA's: the stripe along the body): a stripe along both hull sides over the wheels (split at the
    outrigger slots), a band high on both module sides, a stripe across the module roof's front and a board on the
    rear ramp."""
    hc = Builder("HOUSECOLOR02")
    for x0, x1 in ((-3.90, -0.30), (0.42, 3.25)):
        style_board(hc, x0, x1, 1.48, 1.72, side_y(1.48), SIDE_LEAN)
    style_board(hc, MOD_X[0] + 0.12, MOD_X[2] - 0.12, 2.44, 2.66, MOD_HW[0] - MOD_LEAN * (2.44 - ROOF), MOD_LEAN)
    hc.box((0.80, 0.0, MOD_Z + 0.008), (0.34, 2.20, 0.016), PAINT_TARP)
    hc.box((X_REAR - 0.045, -0.30, 1.78), (0.012, 0.55, 0.16), PAINT_BODY)
    return hc


def style_board(b, x0, x1, z0, z1, y, lean):
    for s in (1, -1):
        ya = lambda z: s * (y - lean * (z - z0))
        yo = lambda z: s * (y + 0.015 - lean * (z - z0))
        b.loft([[(x0, ya(z0), z0), (x1, ya(z0), z0), (x1, ya(z1), z1), (x0, ya(z1), z1)],
                [(x0, yo(z0), z0), (x1, yo(z0), z0), (x1, yo(z1), z1), (x0, yo(z1), z1)]], PAINT_BODY)


# ============================================================================================ radar module
def pp(u, v, w):
    """Panel coordinates (u across, v along from the hinge, w towards the face) -> model metres, deployed pose."""
    return HINGE + PX * u + PY * v + PZ * w


def pbox(b, u0, u1, v0, v1, w0, w1, paint=PAINT_BODY, ch=0.0):
    def ring(w):
        if ch <= 0:
            return [pp(u0, v0, w), pp(u1, v0, w), pp(u1, v1, w), pp(u0, v1, w)]
        return [pp(u0 + ch, v0, w), pp(u1 - ch, v0, w), pp(u1, v0 + ch, w), pp(u1, v1 - ch, w), pp(u1 - ch, v1, w),
                pp(u0 + ch, v1, w), pp(u0, v1 - ch, w), pp(u0, v0 + ch, w)]
    b.loft([ring(w0), ring(w1)], paint)


def panel():
    """BOX31: the phased-array panel (face down for travel, leaning back 45 degrees deployed) with its hinge brackets
    and the back's ribs and electronics box."""
    b = Builder("BOX31")
    (v0, v1), (w0, w1) = PANEL_V, PANEL_W
    pbox(b, -PANEL_U, PANEL_U, v0, v1, w0, w1, ch=0.14)
    b.group = G_FACE
    pbox(b, -PANEL_U + 0.14, PANEL_U - 0.14, v0 + 0.14, v1 - 0.18, w1 - 0.005, w1 + 0.012, PAINT_GRILLE)
    b.group = 0
    for u in (-0.95, 0.95):                                   # ribs on the back
        pbox(b, u - 0.05, u + 0.05, v0 + 0.05, v1 - 0.05, w0 - 0.07, w0 + 0.01, PAINT_METAL)
    pbox(b, -PANEL_U + 0.10, PANEL_U - 0.10, v1 - 0.40, v1 - 0.32, w0 - 0.06, w0 + 0.01, PAINT_METAL)
    b.group = G_PBOX
    pbox(b, -0.55, 0.55, 0.95, 1.60, w0 - 0.20, w0 + 0.01, ch=0.05)
    pbox(b, -0.45, 0.45, 1.58, 1.64, w0 - 0.17, w0 - 0.03, PAINT_GRILLE)
    b.group = 0
    for u in (-0.30, 0.30):                                   # hinge brackets round the axle
        pbox(b, u - 0.07, u + 0.07, -0.13, 0.60, -0.11, w0 + 0.02)
    # lifting eyes at the top corners
    for u in (-1.25, 1.25):
        pbox(b, u - 0.04, u + 0.04, v1 - 0.01, v1 + 0.06, w0 + 0.05, w0 + 0.20, PAINT_METAL)
    return b


def housecolor_panel():
    """HOUSECOLOR03 (on BOX31): the face's top band and a broad stripe across the back."""
    hc = Builder("HOUSECOLOR03")
    (v0, v1), (w0, w1) = PANEL_V, PANEL_W
    pbox(hc, -PANEL_U + 0.06, PANEL_U - 0.06, v1 - 0.17, v1 - 0.02, w1 + 0.004, w1 + 0.018)
    hc.group = G_HC_TOP
    for (a0, a1) in ((-PANEL_U + 0.06, -0.62), (0.62, PANEL_U - 0.06)):
        pbox(hc, a0, a1, 0.75, 1.15, w0 - 0.018, w0 - 0.004, PAINT_TARP)
    hc.group = 0
    return hc


def turntable():
    """TURRET01: the turntable with the hinge cheeks and axle and the radar's electronics cabinet."""
    b = Builder("TURRET01")
    tx, ty = TT.x, TT.y
    b.cyl((tx, ty, 2.83), (tx, ty, 3.02), 0.66, seg=20)
    b.cyl((tx, ty, 3.02), (tx, ty, TT.z), 0.56, 0.50, seg=20)
    for s in (1, -1):
        ya, yb = sorted((HINGE.y + s * 0.40, HINGE.y + s * 0.50))
        b.prism_y([(HINGE.x - 0.34, TT.z - 0.01), (HINGE.x + 0.32, TT.z - 0.01), (HINGE.x + 0.16, HINGE.z + 0.15),
                   (HINGE.x - 0.16, HINGE.z + 0.15)], ya, yb)
    b.cyl((HINGE.x, HINGE.y - 0.58, HINGE.z), (HINGE.x, HINGE.y + 0.47, HINGE.z), 0.075, seg=10, paint=PAINT_METAL)
    b.group = G_TTBOX
    b.box((tx - 0.42, ty - 0.02, TT.z + 0.14), (0.26, 0.74, 0.30))
    b.box((tx - 0.56, ty - 0.02, TT.z + 0.14), (0.012, 0.60, 0.20), PAINT_GRILLE)
    b.group = 0
    # an elevation ram's lower mount beside the left cheek
    b.box((HINGE.x - 0.28, HINGE.y + 0.58, TT.z + 0.10), (0.20, 0.10, 0.20), PAINT_METAL)
    return b


def crank():
    """LINE27: the elevation drive's drum and crank lever on the left end of the hinge axle (it turns 50 degrees while
    the radar rises)."""
    b = Builder("LINE27")
    y0, y1 = HINGE.y + 0.52, HINGE.y + 0.70
    b.cyl((LN.x, y0, LN.z), (LN.x, y1, LN.z), 0.16, seg=14, paint=PAINT_METAL)
    b.cyl((LN.x, y1, LN.z), (LN.x, y1 + 0.03, LN.z), 0.09, seg=10, paint=PAINT_METAL)
    ym = (y0 + y1) / 2
    def q(a, bb, w):
        return LN + LX * a + LY * bb + Vector((0.0, ym - LN.y + w, 0.0))
    rings = [[q(a, -0.06, -0.05), q(a, 0.06, -0.05), q(a, 0.06, 0.05), q(a, -0.06, 0.05)] for a in (0.0, 0.46)]
    b.loft(rings)
    e = LN + LX * 0.46 + Vector((0.0, ym - LN.y, 0.0))
    b.cyl((e.x, ym - 0.08, e.z), (e.x, ym + 0.08, e.z), 0.07, seg=10, paint=PAINT_METAL)
    return b


def sensor_head():
    """SMALLDISH: the EO / IR sensor head on the telescopic mast (windows forward) with a small dish antenna on its
    right side; it sweeps left and right."""
    b = Builder("SMALLDISH")
    x, y, z = SD.x, SD.y, SD.z
    b.cyl((x, y, z - 0.01), (x, y, z + 0.07), 0.18, seg=14, paint=PAINT_METAL)
    b.box((x, y, z + 0.10), (0.18, 0.56, 0.06), PAINT_METAL)
    for s in (1, -1):
        b.box((x, y + s * 0.255, z + 0.20), (0.14, 0.05, 0.20), PAINT_METAL)
    b.box((x, y, z + 0.32), (0.38, 0.44, 0.30))
    b.box((x + 0.195, y + 0.09, z + 0.34), (0.012, 0.16, 0.14), PAINT_GLASS)
    b.box((x + 0.195, y - 0.10, z + 0.34), (0.012, 0.10, 0.10), PAINT_GLASS)
    b.box((x + 0.195, y - 0.10, z + 0.25), (0.012, 0.07, 0.05), PAINT_BLACK)
    b.group = G_DISH
    dy = y - 0.40
    b.box((x - 0.02, y - 0.25, z + 0.30), (0.10, 0.08, 0.08), PAINT_METAL)
    b.cyl((x - 0.06, dy, z + 0.33), (x + 0.06, dy, z + 0.36), 0.05, 0.21, seg=14)
    b.cyl((x + 0.06, dy, z + 0.36), (x + 0.065, dy, z + 0.362), 0.21, 0.19, seg=14, paint=PAINT_METAL)
    b.cyl((x + 0.06, dy, z + 0.36), (x + 0.20, dy, z + 0.39), 0.02, 0.012, seg=5, paint=PAINT_METAL)
    b.group = 0
    return b


def housecolor_head():
    """HOUSECOLOR01 (child of SMALLDISH): the head's sun shade and its side covers."""
    hc = Builder("HOUSECOLOR01")
    x, y, z = SD.x, SD.y, SD.z
    hc.box((x - 0.02, y, z + 0.485), (0.48, 0.50, 0.03), PAINT_TARP)
    for s in (1, -1):
        ya, yb = sorted((y + s * 0.222, y + s * 0.236))
        hc.prism_y([(x - 0.17, z + 0.20), (x + 0.10, z + 0.20), (x + 0.10, z + 0.44), (x - 0.17, z + 0.44)], ya, yb)
    return hc


def arm_frame(f, side):
    name = "ARM06" if side > 0 else "ARM05"
    hc = "HOUSECOLOR05" if side > 0 else "HOUSECOLOR04"
    ax, ay, _ = axes(f, name)
    out = ax * (1 if side > 0 else -1)          # outboard (folded: world +-y)
    return bone_m(f, name), ay, out, bone_m(f, hc), abs(Vector(PIV[f][hc]["t"]).y) / S


def outrigger(side):
    """ARM05 (right) / ARM06 (left): the swing-out stabiliser beam with its hinge knuckle, bracket and jack housing."""
    name = "ARM06" if side > 0 else "ARM05"
    b = Builder(name)
    a0, ay, out, _, ln = arm_frame(B, side)
    up = Vector((0, 0, 1))
    c0, c1 = ARM_C

    def bar(p0, p1, wdir, w, z0, z1, paint=PAINT_BODY):
        r = [[p + wdir * (-w / 2) + up * z0, p + wdir * (w / 2) + up * z0, p + wdir * (w / 2) + up * z1,
              p + wdir * (-w / 2) + up * z1] for p in (p0, p1)]
        b.loft(r, paint)
    b.cyl(a0 + up * (-0.04), a0 + up * (c1 + 0.04), 0.10, seg=10, paint=PAINT_METAL)          # hinge knuckle
    bar(a0 - ay * 0.0, a0 + out * (ARM_OUT + 0.10), ay, 0.18, c0, c1)                          # bracket
    b.group = G_BEAM
    bar(a0 + out * ARM_OUT - ay * 0.0, a0 + out * ARM_OUT - ay * (ln + 0.02), out, 0.18, c0, c1)
    b.group = G_HOUSING
    h = a0 + out * ARM_OUT - ay * ln
    b.cyl(h + up * 0.13, h + up * 0.83, 0.13, seg=12)
    b.cyl(h + up * 0.80, h + up * 0.86, 0.15, seg=12, paint=PAINT_METAL)
    b.cyl(h + up * 0.11, h + up * 0.17, 0.15, seg=12, paint=PAINT_METAL)
    b.group = 0
    # a diagonal brace from the beam to the housing's foot
    bar(a0 + out * ARM_OUT - ay * (ln - 0.40), h - ay * 0.0, out, 0.08, c0 - 0.10, c0)
    return b


def jack(side):
    """HOUSECOLOR04 (right) / 05 (left): the jack's ram and its round foot (translates down when deploying)."""
    name = "HOUSECOLOR05" if side > 0 else "HOUSECOLOR04"
    b = Builder(name)
    a0, ay, out, j0, ln = arm_frame(B, side)
    h = Vector((j0.x, j0.y, 0.0)) + out * ARM_OUT
    z = j0.z
    b.cyl((h.x, h.y, z + 0.35), (h.x, h.y, z - 0.66), 0.09, seg=12)
    b.cyl((h.x, h.y, z - 0.30), (h.x, h.y, z - 0.24), 0.11, seg=12, paint=PAINT_METAL)
    b.group = G_FOOT
    b.cyl((h.x, h.y, z - 0.72), (h.x, h.y, z - 0.66), 0.18, 0.16, seg=14, paint=PAINT_METAL)
    b.cyl((h.x, h.y, z - 0.66), (h.x, h.y, z - 0.58), 0.12, 0.09, seg=12, paint=PAINT_METAL)
    b.group = 0
    return b


# ============================================================================================ headlight beams
w3dwrite.KINDS.setdefault("beam", (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\xff\xff\xff\x00",
                                   b"\xff\xff\xff\x00", 0.0, "", bytes.fromhex("03000005020100020100000200000002")))


def beams(sides):
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for s in sides:
        o = Vector((X_NOSE + 0.08, s * 0.88, 1.29)) * S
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


# ============================================================================================ animations
def qbase(f, bone):
    x, y, z, w = PIV[f][bone]["q"]
    return Quaternion((w, x, y, z))


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def anim_chunk(model, nframes, chans, pivots):
    """chans: [(bone, type, [values per frame 0..n-1])]: type 6 = quaternion (Quaternion values), 0/1/2 = x/y/z."""
    names = [p["name"].upper() for p in pivots]

    def chunk(cid, payload, cont=False):
        return struct.pack("<II", cid, len(payload) | (0x80000000 if cont else 0)) + payload
    nm = model.encode("latin-1")[:15]
    nm += b"\0" * (16 - len(nm))
    body = chunk(0x201, struct.pack("<I", 0x40001) + nm + nm + struct.pack("<II", nframes, 30))
    for bone, typ, vals in chans:
        pv = names.index(bone)
        if typ == 6:
            data = b"".join(struct.pack("<4f", q.x, q.y, q.z, q.w) for q in vals)
            vl = 4
        else:
            data = b"".join(struct.pack("<f", v) for v in vals)
            vl = 1
        body += chunk(0x202, struct.pack("<6H", 0, len(vals) - 1, vl, typ, pv, 0) + data)
    return chunk(0x200, body, True)


def rz(deg):
    return Quaternion((0, 0, 1), math.radians(deg))


def sweep(n, period, amp=65.0):
    return [rz(amp * math.sin(2 * math.pi * k / period)) for k in range(n)]


def mast_anim(model):
    """A (41 frames): the sensor head sweeps +-65 degrees. B (161): the radar turns once round (TURRET01) and the head
    sweeps twice. C (41): the deploy, from A's rest pose to B's: the outriggers swing out (frames 0-18), the jacks go
    down (14-34), the radar rises over its hinge with the crank turning (8-40); the head keeps sweeping."""
    kind = model.split("_")[1][0]
    if kind == "A":
        return 41, [("SMALLDISH", 6, sweep(41, 40))]
    if kind == "B":
        return 161, [("TURRET01", 6, [rz(360.0 * k / 160) for k in range(161)]), ("SMALLDISH", 6, sweep(161, 80))]
    damaged = model.endswith("D")
    fa, fb = ("NVLOUTPOST_CD", "NVLOUTPOST_BD") if damaged else ("NVLOUTPOST_C", "NVLOUTPOST_B")
    chans = [("SMALLDISH", 6, sweep(41, 40))]
    for bone, k0, k1 in (("ARM05", 0, 18), ("ARM06", 0, 18), ("LINE27", 8, 40), ("BOX31", 8, 40)):
        d = qbase(fa, bone).inverted() @ qbase(fb, bone)
        chans.append((bone, 6, [Quaternion().slerp(d, ease((k - k0) / (k1 - k0))) for k in range(41)]))
    for bone in ("HOUSECOLOR04", "HOUSECOLOR05"):
        dz = PIV[fb][bone]["t"][2] - PIV[fa][bone]["t"][2]
        chans.append((bone, 2, [dz * ease((k - 14) / 20.0) for k in range(41)]))
    return 41, chans


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-listeningoutpost")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    running_gear(ch)
    tires = []
    for i, (ax, s) in enumerate(((AXLES[0], 1), (AXLES[0], -1), (AXLES[3], 1), (AXLES[3], -1))):
        t = Builder(f"TIRE0{i + 1}")
        wheel(t, ax, s)
        tires.append(t)
    veh = [ch] + tires + [housecolor_vehicle()]
    mast = [turntable(), crank(), panel(), housecolor_panel(), outrigger(-1), outrigger(1), jack(-1), jack(1),
            sensor_head(), housecolor_head()]
    # bake order = listeningoutpost_paint's OBJ_* ids (16 at most)
    body = [b.to_object(M, cleanup=False) for b in veh] + [b.to_object(M_MAST, cleanup=False) for b in mast]
    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=26.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, mast_off=OFF, axles=AXLES, wheel_r=WHEEL_R, wheel_z=WHEEL_Z,
               wheel_y=WHEEL_Y, wheel_w=WHEEL_W, spon=SPON, roof=ROOF, hw=HW, hw_top=HW_TOP, side_lean=SIDE_LEAN,
               x_rear=X_REAR, x_glacis=X_GLACIS, x_nose=X_NOSE, z_nose=Z_NOSE, slope=SLOPE, mod_z=MOD_Z,
               mod_x=list(MOD_X), mod_hw=list(MOD_HW), mod_lean=MOD_LEAN, tt=list(TT), hinge=list(HINGE),
               px=list(PX), py=list(PY), pz=list(PZ), panel_u=PANEL_U, panel_v=list(PANEL_V),
               panel_w=list(PANEL_W), sd=list(SD), ir=list(IR), bins=BINS)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {TEX: lp.paint(maps, geo, "new")[0], TEX + "_D": lp.paint(maps, geo, "damaged")[0],
           TEX + "_D1": lp.paint(maps, geo, "hulk")[0], TEX + "HC": lp.paint(maps, geo, "hc")[0],
           TEX + "HC_D": lp.paint(maps, geo, "hc_damaged")[0]}
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body, 35.0)
    by = {o.name: o for o in body}

    def copy(name, newname, drop):
        c = rmlib.copy_object(by[name], newname)
        rmlib.drop_groups(c, drop)
        return c

    unoff = Matrix.Translation((0.0, -OFF * S, 0.0))

    def on(f, bone, design, obj_bone=None):
        """Transform taking a part built on <obj_bone> in the design file's pose to <bone> of file f."""
        return wmat(f, bone) @ wmat(design, obj_bone or bone).inverted()

    def mesh(obj, name, bone, kind, texture, transform=None, local=False):
        md = rmlib.mesh_data(obj, transform)
        md.update(name=name, bone=bone, kind=kind, texture=texture + ".tga", local=local)
        return md

    report = []

    def write(fname, meshes, pivots=None, anim=None):
        model = fname.upper()
        path = os.path.join(out_w3d, fname + ".w3d")
        piv = orig[model].pivots if pivots is None else pivots
        n = w3dwrite.write(path, model, piv, meshes)
        if anim:
            nf, chans = anim
            with open(path, "ab") as f:
                f.write(anim_chunk(model, nf, chans, piv))
        report.append((fname, n))

    # ---- the vehicle (intact, damaged)
    def vehicle(fname, chassis, hc, tex_b, tex_hc, lamps=(1, -1)):
        f = fname.upper()
        m = [mesh(chassis, "CHASSIS", "CHASSIS", "body", tex_b, on(f, "CHASSIS", V))]
        for i in range(4):
            t = f"TIRE0{i + 1}"
            m.append(mesh(by[t], t, t, "body", tex_b, on(f, t, V)))
        m.append(mesh(hc, "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", tex_hc, on(f, "CHASSIS", V)))
        m.append(dict(beams(lamps), name="HEADLIGHT", bone="HEADLIGHT", kind="beam", texture="Lightbeam.tga",
                      attr=0x2000))
        write(fname, m)

    vehicle("nvloutpost", by["CHASSIS"], by["HOUSECOLOR02"], TEX, TEX + "HC")
    drop_d = {G_BIN[(1, 1)], G_BIN[(-1, 0)], G_JERRY, G_MIRROR, G_ANT}
    vehicle("nvloutpost_d", copy("CHASSIS", "CHASSIS_D", drop_d), by["HOUSECOLOR02"], TEX + "_D", TEX + "HC_D",
            lamps=(-1,))

    # ---- the radar module (A, B, C and their damaged copies): every part on its own bone, rest pose of the file
    mast_parts = [("TURRET01", "TURRET01", "body"), ("LINE27", "LINE27", "body"), ("BOX31", "BOX31", "body"),
                  ("HOUSECOLOR03", "HOUSECOLOR03", "housecolor"), ("ARM05", "ARM05", "body"),
                  ("ARM06", "ARM06", "body"), ("HOUSECOLOR04", "HOUSECOLOR04", "housecolor"),
                  ("HOUSECOLOR05", "HOUSECOLOR05", "housecolor"), ("SMALLDISH", "SMALLDISH", "body"),
                  ("HOUSECOLOR01", "HOUSECOLOR01", "housecolor")]
    obj_d = {"BOX31": copy("BOX31", "BOX31_D", {G_PBOX}), "SMALLDISH": copy("SMALLDISH", "SMALLDISH_D", {G_DISH}),
             "TURRET01": copy("TURRET01", "TURRET01_D", {G_TTBOX})}
    for fname in ("nvloutpost_a", "nvloutpost_ad", "nvloutpost_b", "nvloutpost_bd", "nvloutpost_c", "nvloutpost_cd"):
        f = fname.upper()
        dmg = f.endswith("D")
        m = []
        for name, bone, kind in mast_parts:
            o = obj_d.get(name, by[name]) if dmg else by[name]
            tx = (TEX + "_D" if dmg else TEX) if kind == "body" else (TEX + "HC_D" if dmg else TEX + "HC")
            m.append(mesh(o, name, bone, kind, tx, on(f, bone, B) @ unoff))
        write(fname, m, anim=mast_anim(f))

    # ---- rubble (_D1): the wrecked vehicle and radar on EA's slumped bones; the panel is the sub-object TURRET01 (the
    # INI hides it: OCL_InitialListeningOutpostDebris throws it as _D2), the turntable stays as TURNTABLE
    f, th, thc = "NVLOUTPOST_D1", TEX + "_D1", TEX + "HC_D"
    drop_r = drop_d | {G_BIN[(1, 0)], G_LIGHT_L, G_REST, G_VANE}
    m = [mesh(copy("CHASSIS", "CHASSIS_R", drop_r), "CHASSIS", "CHASSIS", "body", th)]
    for i in range(4):
        t = f"TIRE0{i + 1}"
        m.append(mesh(by[t], t, t, "body", th, on(f, t, V)))
    m.append(mesh(by["HOUSECOLOR02"], "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", thc))
    m.append(mesh(copy("BOX31", "BOX31_R", {G_PBOX}), "TURRET01", "BOX31", "body", th, on(f, "BOX31", B) @ unoff))
    m.append(mesh(obj_d["TURRET01"], "TURNTABLE", "TURRET01", "body", th, on(f, "TURRET01", B) @ unoff))
    for name, bone, kind in mast_parts[4:]:
        if name == "HOUSECOLOR03":
            continue
        o = obj_d.get(name, by[name])
        m.append(mesh(o, name, bone, kind, th if kind == "body" else thc, on(f, bone, B) @ unoff))
    m.append(mesh(by["LINE27"], "LINE27", "LINE27", "body", th, on(f, "LINE27", B) @ unoff))
    m.append(dict(beams((-1,)), name="HEADLIGHT", bone="HEADLIGHT", kind="beam", texture="Lightbeam.tga", attr=0x2000))
    write("nvloutpost_d1", m)

    # ---- hulk (_D3, ChinaVehicleListeningOutpostDeadHull): the burnt hull, all eight wheels static, no radar
    f = "NVLOUTPOST_D3"
    drop_h = drop_r | {G_EXH, G_HATCH, G_LIGHT_R, G_WHEEL[1]}
    parts = [(copy("CHASSIS", "CHASSIS_H", drop_h), None)]
    for i in (0, 2, 3):
        parts.append((by[f"TIRE0{i + 1}"], None))
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o, tr in parts:
        d = rmlib.mesh_data(o, tr)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name="CHASSIS", bone="CHASSIS", kind="body", texture=th + ".tga")
    write("nvloutpost_d3", [md, mesh(by["HOUSECOLOR02"], "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", thc)])

    # ---- debris: _D2 the radar panel (on OBJECT01, centred), _D4 an outrigger beam (on ARM05, centred), _D5 the
    # pedestal (turntable, cheeks, crank; no bones)
    pc = HINGE + PY * 1.25 + PZ * 0.26
    to_panel = (Matrix.Translation(pc * S) @ Matrix(wmat(B, "BOX31").to_3x3().to_4x4())).inverted()
    m = [mesh(by["BOX31"], "OBJECT01", "OBJECT01", "body", th, to_panel @ unoff, local=True)]
    m[0]["tris"] += []
    hc_d2 = mesh(by["HOUSECOLOR03"], "X", "OBJECT01", "body", th, to_panel @ unoff, local=True)
    base = len(m[0]["verts"])
    for k in ("verts", "normals", "uvs"):
        m[0][k] += hc_d2[k]
    m[0]["tris"] += [(a + base, b + base, c + base) for a, b, c in hc_d2["tris"]]
    write("nvloutpost_d2", m)
    a0, ay, out, _, ln = arm_frame(B, -1)
    mid = a0 + out * ARM_OUT * 0.5 - ay * ln * 0.5 + Vector((0, 0, 0.4))
    to_arm = (Matrix.Translation(mid * S) @ Matrix(wmat(B, "ARM05").to_3x3().to_4x4())).inverted()
    write("nvloutpost_d4", [mesh(copy("ARM05", "ARM05_DEB", set()), "ARM05", "ARM05", "body", th, to_arm @ unoff,
                                 local=True)])
    ped = Matrix.Translation(-Vector((TT.x, TT.y, 3.10)) * S)
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o in (obj_d["TURRET01"], by["LINE27"]):
        d = rmlib.mesh_data(o, ped @ unoff)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name="NVLOUTPOST_D5", bone="", kind="body", texture=th + ".tga")
    write("nvloutpost_d5", [md], pivots=[])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-listeningoutpost.txt"), "w") as fh:
        for name, tris in report:
            fh.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "listeningoutpost.blend"))


main()
