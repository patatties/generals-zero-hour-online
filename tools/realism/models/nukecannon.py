"""2S7 Pion 203 mm self-propelled gun, in PLA paint, for the realism mod: replaces the look of the China Nuke cannon
(model NVNukeCn in Zero Hour). The PLA fields no 203 mm / nuclear-capable SP gun (PLZ-05 is the Inferno's, PLZ-45 and
Type 83 are 155/152 mm), so it is the Soviet 2S7 in PLA olive with soft sand/brown blotches (the artillery's camo).

    blender -b --factory-startup --python nukecannon.py -- --orig <dir with nvnukecn*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvnukecn.w3d, nvnukecn_d.w3d (REALLYDAMAGED, with the same deploy animation), nvnukecn_d1.w3d
(RUBBLE and the hulk ChinaVehicleNukeCannonHulk), nvnukecn_d2.w3d (a gun-carriage chunk), nvnukecn_d3.w3d (a travel
lock half) and nvnukecn_d4.w3d (a spade half; the three thrown by OCL_ChinaVehicleNukeCannonDie),
<out>/Art/Textures/RM_Pion*.dds, <out>/build-report-nukecannon.txt and previews (texture PNGs, bake.npz,
nukecannon.blend, and nvnukecn_travel.w3d / nvnukecn_deployed.w3d: the two poses alone, for render checks only, never
packed) in <out>/preview-nukecannon. The W3D files keep the original names and bones (read from --orig at build time
and written back unchanged). Visual only: no INI changes. NVNukeCn_B (the Strategy Center's shell) stays EA's.

What the Nuke cannon does with its model (ChinaVehicleNukeLauncher and the Infa_, Nuke_ and CINE_ copies):
W3DTankDraw with DeployStyleAIUpdate. Travel (DefaultConditionState, no animation = the bind pose): HideSubObject
TURRET01, ShowSubObject TURRETFRONT TURRETBACK. UNPACKING / PACKING drive the file's own animation NVNUKECN (101
frames, 30 fps) MANUAL over the 3.3 s pack time, MOVING plays it ONCE_BACKWARDS, DEPLOYED holds its last frame and
swaps to TURRET01 (Turret = TURRET01 yaw, TurretPitch = TURRETEL, FirePitch 0: the gun stays at TURRETEL's bind pitch,
35 degrees up; BARREL01 recoils 8 units, MUZZLE01 / MUZZLEFX01). Hiding a mesh also hides the meshes on its bone's
descendant bones (W3DModelDraw::doHideShowBoneSubObjs), not other meshes on the same bone: so everything of the
firing gun is the mesh TURRET01 or hangs on TURRETEL / BARREL01, everything of the travel gun is TURRETFRONT,
TURRETBACK or hangs on ELEVATIONBARREL / GUNBARREL / LIFTERS.

How the 2S7 maps onto EA's rig (bones unchanged; the meshes and the animation are ours):
  * TURRET01 = the open gun mount: a turntable on the rear deck, the side frames carrying the trunnions, the gun
    layer's seat with sight and hand wheels (left), the shell crane/rammer post (right). TURRETEL = the cradle (with
    the recoil cylinders, the toothed elevating arc and team-colour boards HOUSECOLOR08), BARREL01 = the 203 mm tube
    with the breech block (recoils) and its team-colour muzzle end HOUSECOLOR06.
  * Travel: TURRETFRONT (turntable, gun layer's station, crane) + TURRETBACK (base plate, side frames) = the same
    mount, ELEVATIONBARREL = the cradle, LIFTERS = the recoil cylinders, GUNBARREL = the tube (+ HOUSECOLOR09 /
    HOUSECOLOR07), all copies of the firing gun's meshes (same atlas) lowered to horizontal about the trunnions, so
    the swap at DEPLOYED does not jump. The travel gun lies in a travel lock on the engine deck behind the cab.
  * EA's four outriggers (ARM01-04 slide out, HOUSECOLOR01-04 legs drop, TOE feet unfold) become the 2S7's own
    parts: ARM02 / ARM04 = the right / left half of the big rear spade (stowed up against the rear, swung down 130
    degrees into the ground), HOUSECOLOR02 / 04 = team-colour boards on its back face; ARM01 / ARM03 = the right / left
    half of the travel lock (an A-frame that folds back flat onto the deck), HOUSECOLOR01 / 03 = boards on its cross
    plate. TOE01-12, DUST01-04 carry no meshes (pivots kept).
  * HOUSECOLOR05 (chassis) = stripes along both fender lips the full length and bands on the cab sides.
  * No HEADLIGHT beam meshes (EA's Lightbeam cones; the INI does not use them; the pivots stay).

The animation (ours, written after the export: same name, 101 frames, 30 fps; channels on EA's pivots, each a pure
rigid motion: quaternion + x/y/z translation channels where the hinge is not the pivot):
  frames  0-45   ARM02 / ARM04: the spade swings down 130 degrees about its hinge at the hull rear (teeth dig in)
  frames 12-24   ELEVATIONBARREL: the gun lifts 2 degrees off the travel lock
  frames 22-55   ARM01 / ARM03: the travel lock folds back 88 degrees onto the engine deck
  frames 55-100  ELEVATIONBARREL: the gun rises to 35 degrees (TURRETEL's bind pitch) about the trunnions
EA's CHASSIS lift (the jacks) and TURRETFRONT / TURRETBACK slide are not used (the 2S7 has neither).

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
2S7: hull 10.5 m, 3.38 m wide over the track guards, the armoured cab across the full width at the front (roof
2.45 m), the crew compartment behind it on the left, engine deck on the right, the open gun mount on the rear deck,
a low loading platform with the shell racks and the big spade at the rear; seven road wheels a side, the drive
sprocket at the front.

S = 4.05 game units per metre (the scale rule S = 4.57 * (10.5 / 7) ^ -0.3 = 4.05): hull 42.5 units (EA's chassis 61),
13.7 wide (EA's 20.5). The bones stay; the mesh is built around them: the turret ring (TURRET01) on the deck 1.75 m
up, 4.5 m ahead of the hull rear; the trunnions (TURRETEL) 2.25 m behind it, 3.29 m up (real about 2.6 m: the
travel gun sits 0.5 m higher than on the real vehicle, clear of the cab roof); the muzzle face 8.62 m from the
trunnions, between MUZZLEFX01 (8.56) and MUZZLE01 (8.97) (the real L/55 tube is ~10 m from the trunnions: 15 %
short), so in travel it overhangs the nose by 1.2 m (real 2.6 m). The tread meshes hang on EA's TREADS* bones
(y +-8.5 units) at the 2S7's track centres (y +-1.40 m = 5.7 units), each side split at the middle into the front
(TREADS*01) and rear (TREADS*02) half of one continuous loop.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector, Quaternion  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import nukecannon_paint as npaint  # noqa: E402
import abrams_paint  # noqa: E402
import style  # noqa: E402
import w3dwrite  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.05                    # game units per metre (see the docstring)
TREAD_U_PER_UNIT = 0.262    # tread texture repeats per game unit (the Abrams' / EA's ratio)

NAMES = ("NVNUKECN", "NVNUKECN_D", "NVNUKECN_D1", "NVNUKECN_D2", "NVNUKECN_D3", "NVNUKECN_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVNUKECN"].pivots}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


TP = bone_m("TURRET01")                 # turret ring (m)
EL = bone_m("TURRETEL")                 # trunnions (m)
_q = piv["TURRETEL"]["wq"]
PITCH = 2 * math.asin(-_q[1])           # TURRETEL's bind pitch (35 degrees up)
MUZ_U = piv["MUZZLE01"]["t"][0] / S     # trunnion -> MUZZLE01 along the gun (8.97 m)
FX_U = piv["MUZZLEFX01"]["t"][0] / S    # trunnion -> MUZZLEFX01 (8.56 m)
MUZZLE_U = FX_U + 0.06                  # muzzle face
M = Matrix.Scale(S, 4)

# face groups (variants drop some)
G_CREWBOX, G_SHELL_L, G_SHELL_R, G_EXHAUST, G_LIGHTS, G_BOX_R, G_ANT, G_FENDER_LF, G_FENDER_RR = 1, 2, 3, 4, 5, 6, 7, 8, 9
G_HATCH = 10
G_WHEEL = tuple(range(20, 27))
G_IDLER, G_SPROCKET, G_ROLLER = 27, 28, 29
G_CFRONT, G_CBACK, G_SEAT, G_CRANE = 30, 31, 32, 33
G_RECOIL, G_ARC = 34, 35
G_LOCK_L, G_LOCK_R, G_SPADE_L, G_SPADE_R = 40, 41, 42, 43
G_BREECH, G_MUZZLE = 44, 45

# ============================================================================================ hull and running gear
X_REAR, X_NOSE = -5.60, 4.95
BELLY = 0.45
FENDER_Z = 1.20             # track guard shelf top
HW = 1.28                   # upper hull half width (mid / rear)
FW = 1.69                   # over the track guards
DECK = TP.z                 # engine / gun deck (1.75 m, the turret ring)
PLAT = 1.32                 # rear loading platform
X_PLAT = -3.70              # platform step
CAB = (2.90, 2.45)          # cab: rear x, roof z
X_CREW = 1.05               # crew compartment (left) front x... its rear
LOCK_X = 2.55               # travel lock hinge x
LOCK_Z = DECK + 0.05

TRK_Y0, TRK_Y1 = 1.11, 1.69
ROAD_X = [3.55, 2.30, 1.05, -0.20, -1.45, -2.70, -3.95]
WHEEL_R = 0.33
TRACK_T = 0.07
WHEEL_Z = TRACK_T + WHEEL_R
SPROCKET = (4.45, 0.74, 0.30)
IDLER = (-4.95, 0.70, 0.30)
ROLLERS = [2.9, 0.4, -2.1]
ROLLER_R = 0.10


def hull(b):
    # lower hull between the tracks
    b.prism_y([(-5.42, BELLY), (4.25, BELLY), (X_NOSE, 1.02), (X_NOSE, FENDER_Z), (X_REAR, FENDER_Z),
               (X_REAR, 0.62)], -1.10, 1.10)
    # track guards (shelves) with a raised outer lip the full length
    for s in (1, -1):
        b.group = G_FENDER_LF if s > 0 else 0
        ya, yb = sorted((s * 1.10, s * FW))
        b.box(((X_NOSE - 0.05 + 2.0) / 2, s * (1.10 + FW) / 2, FENDER_Z - 0.04), (X_NOSE - 0.05 - 2.0, FW - 1.10, 0.08))
        b.group = G_FENDER_RR if s < 0 else 0
        b.box(((2.0 + X_REAR + 0.05) / 2, s * (1.10 + FW) / 2, FENDER_Z - 0.04), (2.0 - X_REAR - 0.05, FW - 1.10, 0.08))
        b.group = 0
        ya, yb = sorted((s * (FW - 0.03), s * (FW + 0.02)))
        b.prism_y([(X_REAR + 0.05, 0.98), (X_NOSE - 0.10, 0.98), (X_NOSE + 0.02, 1.10), (X_NOSE + 0.02, FENDER_Z + 0.02),
                   (X_REAR + 0.05, FENDER_Z + 0.02)], ya, yb)
        # mud flaps at the front and the rear
        b.box((X_NOSE - 0.02, s * 1.40, 0.92), (0.04, 0.56, 0.32), PAINT_RUBBER)

    # upper hull: engine deck and gun deck (|y| < HW), the low rear platform
    def ring(x, zb, zt, w=HW, c=0.10):
        return [(x, w, zb), (x, w, zt - c), (x, w - c, zt), (x, -(w - c), zt), (x, -w, zt - c), (x, -w, zb)]
    b.loft([ring(X_PLAT, FENDER_Z, DECK), ring(CAB[0] + 0.02, FENDER_Z, DECK)])
    b.box(((X_REAR + X_PLAT) / 2, 0.0, (FENDER_Z + PLAT) / 2), (X_PLAT - X_REAR, 2 * HW, PLAT - FENDER_Z))
    b.box((X_REAR - 0.04, 0.0, 0.95), (0.10, 2.20, 0.60), PAINT_METAL)          # rear plate reinforcement
    # turret ring collar
    b.cyl((TP.x, 0, DECK - 0.01), (TP.x, 0, DECK + 0.04), 1.30, seg=24, paint=PAINT_METAL)
    # the cab across the full width at the front: sloped front with armoured windows, side doors
    cx, cz = CAB
    b.prism_y([(cx, FENDER_Z - 0.02), (X_NOSE - 0.02, FENDER_Z - 0.02), (X_NOSE + 0.02, 1.62), (X_NOSE - 0.42, cz),
               (cx, cz)], -1.66, 1.66)
    a = math.atan2(cz - 1.62, 0.44)
    for k, wy in enumerate((-1.15, -0.62, 0.62, 1.15)):
        b.box((X_NOSE - 0.19, wy, 2.02), (0.06, 0.40, 0.36), PAINT_GLASS, rot_y=-(math.pi / 2 - a))
        b.box((X_NOSE - 0.27, wy, 2.25), (0.12, 0.48, 0.05), PAINT_METAL, rot_y=-(math.pi / 2 - a))  # visor
    for s in (1, -1):
        b.box((3.85, s * 1.68, 1.80), (0.80, 0.04, 0.58))                         # side door
        b.box((3.85, s * 1.705, 2.18), (0.40, 0.02, 0.10), PAINT_GLASS)           # door vision block
        b.box((4.35, s * 1.68, 2.10), (0.04, 0.04, 0.04), PAINT_METAL)
    # cab roof: two hatches with periscopes, a searchlight, whip antennas
    b.group = G_HATCH
    for hy in (0.85, -0.85):
        b.cyl((3.55, hy, cz - 0.01), (3.55, hy, cz + 0.07), 0.30, seg=12)
        b.box((3.90, hy, cz + 0.06), (0.10, 0.30, 0.10), PAINT_GLASS)
    b.group = G_LIGHTS
    for s in (1, -1):
        b.box((X_NOSE - 0.02, s * 1.40, 1.45), (0.14, 0.24, 0.18))
        b.box((X_NOSE + 0.055, s * 1.40, 1.45), (0.012, 0.18, 0.12), PAINT_LIGHT)
        b.box((X_REAR - 0.03, s * 1.45, 1.22), (0.06, 0.16, 0.10), PAINT_LIGHT)
    b.cyl((4.30, 1.30, cz), (4.30, 1.30, cz + 0.12), 0.05, seg=6, paint=PAINT_METAL)
    b.cyl((4.36, 1.30, cz + 0.20), (4.50, 1.30, cz + 0.20), 0.11, seg=10)
    b.cyl((4.50, 1.30, cz + 0.20), (4.51, 1.30, cz + 0.20), 0.09, seg=10, paint=PAINT_LIGHT)
    b.group = G_ANT
    for s in (1, -1):
        b.cyl((3.05, s * 1.45, cz - 0.01), (3.05, s * 1.45, cz + 0.10), 0.05, seg=6, paint=PAINT_BLACK)
        b.cyl((3.05, s * 1.45, cz + 0.10), (2.90, s * 1.45, cz + 1.60), 0.016, 0.008, seg=4, paint=PAINT_BLACK)
    b.group = 0
    # tow hooks front and rear, splash board on the front
    for s in (1, -1):
        b.box((X_NOSE + 0.05, s * 0.70, 0.98), (0.16, 0.14, 0.16), PAINT_METAL)
        b.box((X_REAR - 0.10, s * 0.75, 0.62), (0.16, 0.14, 0.16), PAINT_METAL)
    # crew compartment behind the cab, left: a box with a roof hatch and vision blocks
    b.group = G_CREWBOX
    b.prism_y([(X_CREW, DECK - 0.02), (cx + 0.02, DECK - 0.02), (cx + 0.02, 2.30), (X_CREW + 0.18, 2.30),
               (X_CREW, 2.12)], 0.78, 1.64)
    b.cyl((1.85, 1.20, 2.29), (1.85, 1.20, 2.35), 0.26, seg=10)
    b.box((X_CREW + 0.06, 1.20, 2.10), (0.03, 0.40, 0.10), PAINT_GLASS)
    b.box((1.95, 1.645, 2.08), (0.36, 0.012, 0.10), PAINT_GLASS)
    b.group = 0
    # engine deck: grilles (right), the exhaust on the right side
    b.box((1.95, -0.55, DECK + 0.015), (1.40, 1.15, 0.03), PAINT_GRILLE)
    b.group = G_EXHAUST
    b.box((2.20, -(HW + 0.10), 1.48), (0.80, 0.20, 0.36), PAINT_METAL)
    b.box((2.20, -(HW + 0.205), 1.48), (0.70, 0.012, 0.28), PAINT_GRILLE)
    b.group = 0
    # stowage box on the right front of the gun deck
    b.group = G_BOX_R
    b.box((0.70, -(HW - 0.05), DECK + 0.20), (0.90, 0.40, 0.40))
    b.group = 0
    # rear platform: shell racks on both sides (two 203 mm rounds each), hand rails, the spade hinge brackets
    for s in (1, -1):
        b.group = G_SHELL_L if s > 0 else G_SHELL_R
        b.box((-4.65, s * 1.34, PLAT + 0.08), (1.60, 0.62, 0.16), PAINT_METAL)   # cradle tray
        for k in range(2):
            y = s * (1.17 + 0.32 * k)
            z = PLAT + 0.28
            b.cyl((-5.40, y, z), (-4.35, y, z), 0.12, seg=10)                       # shell body
            b.cyl((-4.35, y, z), (-3.95, y, z), 0.12, 0.03, seg=10)                 # ogive (painted tip)
            b.cyl((-5.43, y, z), (-5.40, y, z), 0.125, seg=10, paint=PAINT_METAL)  # driving band end
        b.group = 0
        b.tube([(X_REAR + 0.06, s * 1.62, PLAT), (X_REAR + 0.06, s * 1.62, PLAT + 0.70),
                (X_PLAT + 0.1, s * 1.62, PLAT + 0.70), (X_PLAT + 0.1, s * 1.62, DECK)], 0.025)
        b.box((X_REAR + 0.05, s * 1.30, 0.90), (0.22, 0.16, 0.36), PAINT_METAL)   # spade hinge bracket
    # travel lock base (the hinge block the lock folds about)
    b.box((LOCK_X, 0.0, DECK + 0.03), (0.26, 1.10, 0.10), PAINT_METAL)


def running_gear(side):
    s = side
    b = Builder("WHEELSL" if s > 0 else "WHEELSR")
    ya, yb = sorted((s * 1.13, s * 1.67))
    for k, x in enumerate(ROAD_X):
        b.group = G_WHEEL[k]
        a, c = sorted((s * 1.13, s * 1.67))                   # the dual road wheel as one tyre block
        b.cyl((x, a, WHEEL_Z), (x, c, WHEEL_Z), WHEEL_R, seg=12, paint=PAINT_RUBBER, phase=0.26)
        a, c = sorted((s * 1.67, s * 1.69))
        b.cyl((x, a, WHEEL_Z), (x, c, WHEEL_Z), WHEEL_R - 0.05, seg=12, phase=0.26)   # disc
        a, c = sorted((s * 1.69, s * 1.73))
        b.cyl((x, a, WHEEL_Z), (x, c, WHEEL_Z), 0.09, seg=6, paint=PAINT_METAL)        # hub cap
    b.group = G_SPROCKET
    sx, sz, sr = SPROCKET
    for y0, y1 in ((1.60, 1.67), (1.13, 1.20)):
        a, c = sorted((s * y0, s * y1))
        b.star_y((sx, sz), sr + 0.04, sr - 0.03, 12, a, c, PAINT_METAL)
    a, c = sorted((s * 1.08, s * 1.62))
    b.cyl((sx, a, sz), (sx, c, sz), 0.19, seg=12, paint=PAINT_METAL)
    a, c = sorted((s * 1.67, s * 1.73))
    b.cyl((sx, a, sz), (sx, c, sz), 0.12, seg=8, paint=PAINT_METAL)
    b.group = G_IDLER
    ix, iz, ir = IDLER
    b.cyl((ix, ya, iz), (ix, yb, iz), ir, seg=12, paint=PAINT_RUBBER)
    a, c = sorted((s * 1.67, s * 1.69))
    b.cyl((ix, a, iz), (ix, c, iz), ir - 0.05, seg=12)
    a, c = sorted((s * 1.69, s * 1.73))
    b.cyl((ix, a, iz), (ix, c, iz), 0.08, seg=8, paint=PAINT_METAL)
    b.group = G_ROLLER
    top = SPROCKET[1] + SPROCKET[2] + TRACK_T
    for x in ROLLERS:
        zr = top - TRACK_T - ROLLER_R - 0.01 - (SPROCKET[0] - x) * 0.004
        b.cyl((x, s * 1.18, zr), (x, s * 1.62, zr), ROLLER_R, seg=8, paint=PAINT_RUBBER)
        b.cyl((x, s * 1.08, zr), (x, s * 1.18, zr), 0.05, seg=6, paint=PAINT_METAL)
    b.group = 0
    return b


def track_path():
    circles = [(x, WHEEL_Z, WHEEL_R + TRACK_T) for x in (ROAD_X[0], ROAD_X[-1])]
    circles += [(SPROCKET[0], SPROCKET[1], SPROCKET[2] + TRACK_T), (IDLER[0], IDLER[1], IDLER[2] + TRACK_T)]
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
        n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.60))
        for k in range(n):
            out.append((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n))
    return out


X_SPLIT = -0.70      # the front (TREADS*01) and rear (TREADS*02) half of each loop


def treads(side):
    """One continuous loop per side, its faces split at X_SPLIT into the front and rear tread mesh (same u run)."""
    tag = "L" if side > 0 else "R"
    bf, br = Builder(f"TREADS{tag}01"), Builder(f"TREADS{tag}02")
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
        b = bf if (x0 + x1) / 2 > X_SPLIT else br
        b.poly([(x0, ya, z0), (x1, ya, z1), (x1, yb, z1), (x0, yb, z0)], PAINT_RUBBER,
               [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)])
        b.poly([(ix0, yb, iz0), (ix1, yb, iz1), (ix1, ya, iz1), (ix0, ya, iz0)], PAINT_RUBBER,
               [(u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0)])
        b.poly([(x0, yb, z0), (x1, yb, z1), (ix1, yb, iz1), (ix0, yb, iz0)], PAINT_RUBBER,
               [(u0, 0.97), (u1, 0.97), (u1, 1.0), (u0, 1.0)])
        b.poly([(ix0, ya, iz0), (ix1, ya, iz1), (x1, ya, z1), (x0, ya, z0)], PAINT_RUBBER,
               [(u0, 0.0), (u1, 0.0), (u1, 0.03), (u0, 0.03)])
    return bf, br


# ============================================================================================ the gun mount
TT_R = 1.25                 # turntable radius
CHEEK_Y = (0.50, 0.68)      # side frames (|y|)
BASE_Z = DECK + 0.22        # top of the turntable / base plate


def carriage():
    """TURRET01 (world, bind pose): turntable, base plate, side frames with the trunnion bearings, the gun layer's
    station on the left and the crane / rammer post on the right. Groups: G_CFRONT (+ seat, crane) = TURRETFRONT's
    part, G_CBACK = TURRETBACK's part."""
    b = Builder("CARRIAGE")
    tx, tz = TP.x, TP.z
    ex, ez = EL.x, EL.z
    b.group = G_CFRONT
    b.cyl((tx, 0, tz), (tx, 0, tz + 0.12), TT_R, seg=24, paint=PAINT_METAL, caps=(False, False))   # race
    b.cyl((tx, 0, tz + 0.12), (tx, 0, BASE_Z), TT_R - 0.06, TT_R - 0.12, seg=24)    # turntable
    b.box((tx + 0.85, 0.0, BASE_Z + 0.05), (0.50, 1.30, 0.10), PAINT_METAL)         # front step
    b.group = G_CBACK
    # base plate from the turntable back under the trunnions
    b.plan_z(outline([(tx + 0.55, 0.0), (tx + 0.55, 0.80), (ex - 0.20, 0.86), (ex - 0.75, 0.62), (ex - 0.80, 0.0)]),
             BASE_Z,
             outline([(tx + 0.50, 0.0), (tx + 0.50, 0.76), (ex - 0.18, 0.82), (ex - 0.70, 0.58), (ex - 0.75, 0.0)]),
             BASE_Z + 0.12, cap_bottom=False)
    # side frames: a tall plate each side carrying a trunnion bearing; a cross brace behind the cradle
    for s in (1, -1):
        ya, yb = sorted((s * CHEEK_Y[0], s * CHEEK_Y[1]))
        b.prism_y([(tx + 0.40, BASE_Z), (ex - 0.65, BASE_Z), (ex - 0.62, ez - 0.10), (ex - 0.35, ez + 0.36),
                   (ex + 0.30, ez + 0.40), (ex + 0.62, ez + 0.05), (tx + 0.40, BASE_Z + 0.50)], ya, yb)
        ya, yb = sorted((s * CHEEK_Y[1], s * (CHEEK_Y[1] + 0.10)))
        b.cyl((ex, ya, ez), (ex, yb, ez), 0.24, seg=12, paint=PAINT_METAL)             # bearing cap
        b.cyl((ex, s * (CHEEK_Y[1] + 0.10), ez), (ex, s * (CHEEK_Y[1] + 0.13), ez), 0.12, seg=8, paint=PAINT_METAL)
        # gusset ribs on the frames' outer faces
        for gx in (ex + 0.25, tx - 0.55):
            ya, yb = sorted((s * CHEEK_Y[1], s * (CHEEK_Y[1] + 0.05)))
            b.prism_y([(gx - 0.05, BASE_Z), (gx + 0.05, BASE_Z), (gx + 0.05, ez - 0.25), (gx - 0.05, ez - 0.10)],
                      ya, yb)
    b.box((ex - 0.55, 0.0, BASE_Z + 0.25), (0.18, 2 * CHEEK_Y[0], 0.40))               # cross brace
    # elevating gear box (right frame, inside), meshing with the cradle's arc
    b.box((ex + 0.10, -(CHEEK_Y[0] - 0.08), ez - 0.95), (0.40, 0.16, 0.36), PAINT_METAL)
    # the gun layer's station (left): seat, sight on a post, two hand wheels, a small shield
    b.group = G_SEAT
    sx, sy = tx - 0.35, 0.98
    b.box((sx, sy, BASE_Z + 0.30), (0.42, 0.40, 0.08))                                # seat
    b.box((sx - 0.20, sy, BASE_Z + 0.55), (0.06, 0.40, 0.50))                         # backrest
    b.cyl((sx, sy, BASE_Z), (sx, sy, BASE_Z + 0.26), 0.06, seg=6, paint=PAINT_METAL)
    b.cyl((sx + 0.45, sy - 0.18, BASE_Z), (sx + 0.45, sy - 0.18, BASE_Z + 0.95), 0.05, seg=6, paint=PAINT_METAL)
    b.box((sx + 0.45, sy - 0.18, BASE_Z + 1.06), (0.30, 0.16, 0.22))                  # panoramic sight
    b.box((sx + 0.61, sy - 0.18, BASE_Z + 1.08), (0.012, 0.12, 0.10), PAINT_GLASS)
    for k, (hx, hz) in enumerate(((sx + 0.32, BASE_Z + 0.62), (sx + 0.10, BASE_Z + 0.78))):
        ya, yb = sorted((CHEEK_Y[1] + 0.02, CHEEK_Y[1] + 0.06))
        b.cyl((hx, ya + 0.05, hz), (hx, yb + 0.05, hz), 0.15, seg=10, paint=PAINT_METAL)
    b.box((sx + 0.62, sy + 0.05, BASE_Z + 0.55), (0.05, 0.62, 0.60))                  # splinter shield
    b.group = G_CRANE
    # the shell crane / rammer post (right): a post with a jib and a hoist hook
    cxp, cyp = tx - 0.55, -1.00
    b.cyl((cxp, cyp, BASE_Z), (cxp, cyp, BASE_Z + 1.25), 0.09, seg=8)
    b.tube([(cxp, cyp, BASE_Z + 1.20), (cxp - 1.10, cyp + 0.05, BASE_Z + 1.30)], 0.06, seg=6, paint=PAINT_BODY)
    b.tube([(cxp, cyp, BASE_Z + 0.75), (cxp - 0.95, cyp + 0.05, BASE_Z + 1.27)], 0.035, seg=6)
    b.cyl((cxp - 1.05, cyp + 0.05, BASE_Z + 1.28), (cxp - 1.05, cyp + 0.05, BASE_Z + 0.85), 0.012, seg=4,
          paint=PAINT_BLACK)
    b.box((cxp - 1.05, cyp + 0.05, BASE_Z + 0.82), (0.10, 0.10, 0.08), PAINT_METAL)
    b.box((cxp, cyp, BASE_Z + 0.35), (0.30, 0.30, 0.40), PAINT_METAL)                  # hydraulic pack
    b.group = 0
    return b


# ---- the gun: built in its own frame (u along the bore from the trunnions, y, w up), placed by GUN_M
CR_HW = 0.42                # cradle half width


def gun_m(pitch=PITCH):
    """Gun frame (metres) -> model (game units) at the given pitch."""
    return M @ Matrix.Translation(EL) @ Matrix.Rotation(-pitch, 4, "Y")


def cradle():
    """TURRETEL: the cradle sleeve, trunnion pins, the toothed elevating arc (right) and the recoil cylinders above
    the tube (group G_RECOIL: LIFTERS' part in travel)."""
    b = Builder("CRADLE")
    b.prism_y([(-0.62, -0.34), (2.10, -0.34), (2.35, -0.22), (2.35, 0.24), (2.10, 0.34), (-0.62, 0.34)],
              -CR_HW, CR_HW)
    b.cyl((2.35, 0, 0), (2.50, 0, 0), 0.34, 0.30, seg=16, paint=PAINT_METAL)        # front collar
    for s in (1, -1):
        ya, yb = sorted((s * CR_HW, s * (CHEEK_Y[0] + 0.02)))
        b.cyl((0, ya, 0), (0, yb, 0), 0.16, seg=10, paint=PAINT_METAL)               # trunnion pins
    b.group = G_ARC
    # toothed elevating arc under the right side (an arc about the trunnions, radius 0.95)
    ya, yb = -(CR_HW - 0.02), -(CR_HW - 0.14)
    pts_o, pts_i = [], []
    for k in range(9):
        a = math.radians(-100 + 55 * k / 8)
        pts_o.append((1.00 * math.cos(a), 1.00 * math.sin(a)))
        pts_i.append((0.78 * math.cos(a), 0.78 * math.sin(a)))
    b.prism_y(pts_o + pts_i[::-1], ya, yb)
    b.prism_y([(-0.20, -0.30), (0.25, -0.30), (0.55, -0.70), (-0.05, -0.80)], -(CR_HW - 0.04), -(CR_HW - 0.12))
    b.group = G_RECOIL
    for y in (0.20, -0.20):
        b.cyl((-0.45, y, 0.47), (2.05, y, 0.47), 0.13, seg=10)
        b.cyl((2.05, y, 0.47), (2.12, y, 0.47), 0.13, 0.10, seg=10, paint=PAINT_METAL)
        b.box((1.80, y, 0.39), (0.14, 0.18, 0.12), PAINT_METAL)                      # clamp to the sleeve
    b.cyl((-0.40, 0, -0.46), (1.70, 0, -0.46), 0.11, seg=10)                         # recuperator underneath
    b.group = 0
    # gun sight bracket on the left cheek
    b.box((0.60, CR_HW + 0.08, 0.16), (0.40, 0.16, 0.20))
    return b


def barrel():
    """BARREL01: the 203 mm tube and the breech block (they recoil together); muzzle collar at MUZZLE_U."""
    b = Builder("BARREL")
    b.group = G_BREECH
    b.box((-0.82, 0, 0), (0.70, 0.64, 0.64))                                        # breech block
    b.box((-1.18, 0, 0), (0.04, 0.46, 0.46), PAINT_METAL)
    b.cyl((-0.47, 0, 0), (-0.22, 0, 0), 0.36, seg=16, paint=PAINT_METAL)             # breech ring
    b.box((-1.00, 0.34, -0.10), (0.30, 0.06, 0.10), PAINT_METAL)                     # opening lever
    b.group = 0
    b.cyl((-0.22, 0, 0), (2.60, 0, 0), 0.28, 0.27, seg=16)                           # tube in the cradle
    b.cyl((2.60, 0, 0), (MUZZLE_U - 0.55, 0, 0), 0.26, 0.19, seg=16)                 # chase
    b.group = G_MUZZLE
    b.cyl((MUZZLE_U - 0.55, 0, 0), (MUZZLE_U - 0.45, 0, 0), 0.19, 0.24, seg=16, paint=PAINT_METAL)
    b.cyl((MUZZLE_U - 0.45, 0, 0), (MUZZLE_U, 0, 0), 0.24, seg=16)                   # muzzle swell
    b.cyl((MUZZLE_U - 0.002, 0, 0), (MUZZLE_U + 0.004, 0, 0), 0.11, seg=12, paint=PAINT_BLACK)   # bore
    b.group = 0
    return b


# ---- the rear spade and the travel lock: built in their working pose, turned to the stowed pose (the bind pose)
SPADE_H = (X_REAR - 0.02, 0.88)          # hinge (x, z)
SPADE_A = math.radians(130)              # stowed -> dug in, turning x towards z (seen from -y: backwards and down)
LOCK_A = math.radians(88)                # up -> folded back flat onto the deck


def rot_about(hx, hz, ang):
    """Model-space (metres) rotation by ang about the y-parallel axis through (hx, *, hz); positive turns +x to +z."""
    return Matrix.Translation((hx, 0, hz)) @ Matrix.Rotation(-ang, 4, "Y") @ Matrix.Translation((-hx, 0, -hz))


def spade():
    """The 2S7's rear spade (dug-in pose): a torque tube on the hinge, two arms down and back, the wide blade with
    teeth, ribs on its front. Halves: G_SPADE_L (y > 0, ARM04) and G_SPADE_R (ARM02)."""
    b = Builder("SPADE")
    hx, hz = SPADE_H
    arm = Vector((-math.cos(math.radians(45)), 0, -math.sin(math.radians(45))))
    L = 1.30
    e = Vector((hx, 0, hz)) + arm * L
    up = Vector((-0.34, 0, 0.94)).normalized()            # blade direction (bottom -> top)
    bt = e + Vector((0.06, 0, -0.14))                     # blade bottom edge (dug in 0.2 m)
    tp = bt + up * 0.95
    back = Vector((-0.94, 0, -0.34))                      # blade outer normal
    for s, g in ((1, G_SPADE_L), (-1, G_SPADE_R)):
        b.group = g
        y0, y1 = (0.0, 1.52) if s > 0 else (-1.52, 0.0)
        b.cyl((hx, y0, hz), (hx, y1, hz), 0.15, seg=12, paint=PAINT_METAL)          # torque tube half
        ya = s * 1.20
        p0 = Vector((hx, 0, hz))
        # the arm: a box beam from the hinge to the blade
        d = (e - p0)
        n = Vector((d.z, 0, -d.x)).normalized() * 0.13
        q = [p0 + n, e + n, e - n, p0 - n]
        a, c = sorted((ya - 0.09, ya + 0.09))
        b.prism_y([(v.x, v.z) for v in q], a, c)
        # the blade half: a thick plate
        corners = [bt, tp, tp + back * 0.10, bt + back * 0.10]
        b.prism_y([(v.x, v.z) for v in corners], y0 + (0.01 if s > 0 else 0), y1 - (0.0 if s > 0 else 0.01))
        # ribs on the blade's inner face and teeth along the bottom edge
        for ry in (0.55, 1.10, 1.45):
            rb, rt = bt - back * 0.02, tp - back * 0.02
            rr = [rb, rt, rt - back * 0.18 + up * -0.25, rb - back * 0.25]
            a, c = sorted((s * (ry - 0.04), s * (ry + 0.04)))
            b.prism_y([(v.x, v.z) for v in rr], a, c)
        for k in range(4):
            ty = s * (0.20 + 0.36 * k)
            tb = bt - up * 0.12 + back * 0.05
            b.prism_y([(bt.x, bt.z), ((bt + back * 0.10).x, (bt + back * 0.10).z), (tb.x, tb.z)],
                      ty - 0.10, ty + 0.10, PAINT_METAL)
    b.group = 0
    return b, (bt, tp, back, up)


def lock():
    """The travel lock in its raised pose: an A-frame (two legs, a cross plate, the saddle with a clamp) on the
    hinge at LOCK_X. Halves: G_LOCK_L (ARM03) / G_LOCK_R (ARM01). The saddle's top meets the tube's underside."""
    b = Builder("LOCK")
    u = LOCK_X - EL.x
    z_top = EL.z - 0.20 - 0.02                    # under the tube's chase radius there
    for s, g in ((1, G_LOCK_L), (-1, G_LOCK_R)):
        b.group = g
        a, c = sorted((s * 0.40, s * 0.54))
        b.prism_y([(LOCK_X - 0.08, LOCK_Z), (LOCK_X + 0.08, LOCK_Z), (LOCK_X + 0.05, z_top - 0.10),
                   (LOCK_X - 0.05, z_top - 0.10)], a, c)                                 # leg
        a, c = sorted((0.0, s * 0.48))
        b.prism_y([(LOCK_X - 0.04, LOCK_Z + 0.30), (LOCK_X + 0.04, LOCK_Z + 0.30), (LOCK_X + 0.04, LOCK_Z + 0.95),
                   (LOCK_X - 0.04, LOCK_Z + 0.95)], a, c)                                # cross plate
        # saddle half: a block with a half-round seat, the clamp arm over the tube
        a, c = sorted((0.0, s * 0.44))
        b.prism_y([(LOCK_X - 0.12, z_top - 0.14), (LOCK_X + 0.12, z_top - 0.14), (LOCK_X + 0.12, z_top),
                   (LOCK_X - 0.12, z_top)], a, c)
        a, c = sorted((s * 0.26, s * 0.34))
        b.prism_y([(LOCK_X - 0.06, z_top), (LOCK_X + 0.06, z_top), (LOCK_X + 0.06, z_top + 0.30),
                   (LOCK_X - 0.06, z_top + 0.30)], a, c, PAINT_METAL)
        b.cyl((LOCK_X, s * 0.20, LOCK_Z + 0.02), (LOCK_X, s * 0.56, LOCK_Z + 0.02), 0.07, seg=8, paint=PAINT_METAL)
    b.group = 0
    return b, z_top


# ============================================================================================ team colour
def housecolor_parts(sp):
    """HOUSECOLOR05 (chassis): boards on both fender lips the full length and bands on the cab sides.
    HC01/HC03 (lock halves): the lock's cross plate, front and back. HC02/HC04 (spade halves): the blade's outer face.
    HC06 (BARREL01): the muzzle end; HC08 (TURRETEL): boards on both cradle sides."""
    hc05 = Builder("HOUSECOLOR05")
    for s in (1, -1):
        hc05.group = G_FENDER_LF if s > 0 else G_FENDER_RR
        style.hc_board(hc05, X_REAR + 0.20, X_NOSE - 0.25, 0.99, FENDER_Z + 0.01, FW + 0.02, t=0.015, side=(s,))
        hc05.group = 0
        style.hc_board(hc05, CAB[0] + 0.10, X_NOSE - 0.55, 2.02, 2.32, 1.66, t=0.015, side=(s,))
    hcl = Builder("HCLOCK")
    for s, g in ((1, G_LOCK_L), (-1, G_LOCK_R)):
        hcl.group = g
        y0, y1 = (0.02, 0.46) if s > 0 else (-0.46, -0.02)
        for fx in (LOCK_X + 0.045, LOCK_X - 0.06):
            hcl.box((fx + 0.0075, (y0 + y1) / 2, LOCK_Z + 0.62), (0.015, y1 - y0, 0.55), PAINT_BODY)
    hcl.group = 0
    hcs = Builder("HCSPADE")
    bt, tp, back, up = sp
    for s, g in ((1, G_SPADE_L), (-1, G_SPADE_R)):
        hcs.group = g
        y0, y1 = (0.05, 1.45) if s > 0 else (-1.45, -0.05)
        o = back * 0.115
        p0, p1 = bt + up * 0.42 + o, bt + up * 0.88 + o
        q = [p0, p1, p1 + back * 0.015, p0 + back * 0.015]
        hcs.prism_y([(v.x, v.z) for v in q], y0, y1)
    hcs.group = 0
    hcg = Builder("HCGUN")
    style.hc_band(hcg, MUZZLE_U - 1.30, MUZZLE_U - 0.56, 0.215, 0.0)
    hcc = Builder("HCCRADLE")
    style.hc_board(hcc, 0.25, 1.95, -0.22, 0.22, CR_HW, t=0.015)
    return hc05, hcl, hcs, hcg, hcc


def muzzle_flash():
    """MUZZLEFX01: crossed quads in the bone's own space (EA's flash texture by name, EXTnkMzl01; not shipped)."""
    b = Builder("MUZZLEFX01")
    x0, x1, w = 0.0, 22.0, 6.1
    quads = [[(x0, -w, 0), (x1, -w, 0), (x1, w, 0), (x0, w, 0)], [(x0, 0, -w), (x1, 0, -w), (x1, 0, w), (x0, 0, w)]]
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for q in quads:
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ animation
NF = 101


def smooth(f, f0, f1):
    t = min(1.0, max(0.0, (f - f0) / (f1 - f0)))
    return t * t * (3 - 2 * t)


def gun_angle(f):
    """Elevation of the travel gun above horizontal (radians)."""
    return math.radians(2.0) * smooth(f, 12, 24) + (PITCH - math.radians(2.0)) * smooth(f, 55, 100)


def motions(f):
    """World motions (model space, game units) at frame f, per animated bone: applied to the bind pose."""
    hx, hz = SPADE_H
    sp = M @ rot_about(hx, hz, SPADE_A * smooth(f, 0, 45)) @ M.inverted()
    lk = M @ rot_about(LOCK_X, LOCK_Z + 0.02, LOCK_A * smooth(f, 22, 55)) @ M.inverted()
    gn = M @ rot_about(EL.x, EL.z, gun_angle(f)) @ M.inverted()
    return {"ARM02": sp, "ARM04": sp, "ARM01": lk, "ARM03": lk, "ELEVATIONBARREL": gn}


def bind_world(p):
    q = p["wq"]
    return Matrix.Translation(p["wt"]) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()


def append_deploy(path, name, pivots):
    """The deploy animation (see the docstring). Channels per animated bone over all 101 frames: x/y/z translation
    (types 0/1/2) and the quaternion (type 6), each the bone's local delta D = Wbind^-1 * motion * Wbind (the engine
    composes parent * base * T(t) * R(q))."""
    names = [p["name"].upper() for p in pivots]

    def chunk(cid, payload, cont=False):
        return struct.pack("<II", cid, len(payload) | (0x80000000 if cont else 0)) + payload
    nm = name.encode("latin-1")[:15]
    nm += b"\0" * (16 - len(nm))
    body = chunk(0x201, struct.pack("<I", 0x40001) + nm + nm + struct.pack("<II", NF, 30))
    frames = [motions(f) for f in range(NF)]
    for bone in ("ARM01", "ARM02", "ARM03", "ARM04", "ELEVATIONBARREL"):
        pv = names.index(bone)
        W = bind_world(pivots[pv])
        Wi = W.inverted()
        ts, qs, prev = [], [], None
        for f in range(NF):
            D = Wi @ frames[f][bone] @ W
            t = D.to_translation()
            q = D.to_quaternion()
            if prev is not None and q.dot(prev) < 0:
                q = -q
            prev = q
            ts.append(t)
            qs.append(q)
        for axis in range(3):
            vals = [t[axis] for t in ts]
            if max(abs(v) for v in vals) < 1e-4:
                continue
            body += chunk(0x202, struct.pack("<6H", 0, NF - 1, 1, axis, pv, 0) + struct.pack(f"<{NF}f", *vals))
        keys = b"".join(struct.pack("<4f", q.x, q.y, q.z, q.w) for q in qs)
        body += chunk(0x202, struct.pack("<6H", 0, NF - 1, 4, 6, pv, 0) + keys)
    with open(path, "ab") as f:
        f.write(chunk(0x200, body, True))


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-nukecannon")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    sp_b, sp_geo = spade()
    lk_b, lock_top = lock()
    hc05, hcl, hcs, hcg, hcc = housecolor_parts(sp_geo)
    stow = M @ rot_about(SPADE_H[0], SPADE_H[1], -SPADE_A)
    # bake order = nukecannon_paint's OBJ_* ids; the gun at its bind (firing) pitch, spade stowed, lock raised
    body = [ch.to_object(M, cleanup=False), running_gear(1).to_object(M, cleanup=False),
            running_gear(-1).to_object(M, cleanup=False), carriage().to_object(M, cleanup=False),
            cradle().to_object(gun_m(), cleanup=False), barrel().to_object(gun_m(), cleanup=False),
            lk_b.to_object(M, cleanup=False), sp_b.to_object(stow, cleanup=False),
            hc05.to_object(M, cleanup=False), hcl.to_object(M, cleanup=False), hcs.to_object(stow, cleanup=False),
            hcg.to_object(gun_m(), cleanup=False), hcc.to_object(gun_m(), cleanup=False)]
    trl, trl2 = treads(1)
    trr, trr2 = treads(-1)
    treads_o = [t.to_object(M) for t in (trl, trl2, trr, trr2)]
    flash = muzzle_flash().to_object(Matrix(), cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=40.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=npaint.GROUND, wheel_z=WHEEL_Z, road_x=ROAD_X, idler=list(IDLER),
               sprocket=list(SPROCKET), wheel_r=WHEEL_R, turret=[TP.x, TP.y], el=[EL.x, EL.y, EL.z], pitch=PITCH,
               deck=DECK, plat=PLAT, x_plat=X_PLAT, hw=HW, fw=FW, fender_z=FENDER_Z, cab=list(CAB), x_nose=X_NOSE,
               x_rear=X_REAR, x_crew=X_CREW, muzzle_u=MUZZLE_U, cr_hw=CR_HW, lock_x=LOCK_X, lock_z=LOCK_Z,
               spade_h=list(SPADE_H), spade_a=SPADE_A, base_z=BASE_Z, cheek_y=list(CHEEK_Y))
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Pion": npaint.paint(maps, geo, "new")[0],
        "RM_Pion_D": npaint.paint(maps, geo, "damaged")[0],
        "RM_Pion_D1": npaint.paint(maps, geo, "hulk")[0],
        "RM_PionHC": npaint.paint(maps, geo, "hc")[0],
        "RM_PionHC_D": npaint.paint(maps, geo, "hc_damaged")[0],
        "RM_PionTrack": abrams_paint.track_texture(),
        "RM_PionTrack_D": abrams_paint.track_texture(damaged=True),
    }
    import dds
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body + treads_o, 35.0)
    by = {o.name: o for o in body + treads_o}

    def copy(name, newname, drop=None, keep=None, xf=None):
        c = rmlib.copy_object(by[name], newname)
        if keep is not None:
            gl = set(range(0, 64)) - set(keep)
            rmlib.drop_groups(c, gl)
        if drop:
            rmlib.drop_groups(c, drop)
        if xf is not None:
            c.data.transform(xf)
        return c

    # the travel gun: copies lowered to horizontal about the trunnions (game units)
    lower = M @ rot_about(EL.x, EL.z, -PITCH) @ M.inverted()
    all_g = set(range(64))
    car_front = {G_CFRONT, G_SEAT, G_CRANE}
    tr = dict(
        TURRETFRONT=copy("CARRIAGE", "TRV_FRONT", keep=car_front),
        TURRETBACK=copy("CARRIAGE", "TRV_BACK", drop=car_front),
        ELEVATIONBARREL=copy("CRADLE", "TRV_CRADLE", drop={G_RECOIL}, xf=lower),
        LIFTERS=copy("CRADLE", "TRV_RECOIL", keep={G_RECOIL}, xf=lower),
        GUNBARREL=copy("BARREL", "TRV_BARREL", xf=lower),
        HOUSECOLOR07=copy("HCGUN", "TRV_HCGUN", xf=lower),
        HOUSECOLOR09=copy("HCCRADLE", "TRV_HCCRADLE", xf=lower))
    halves = dict(
        ARM01=copy("LOCK", "LOCK_R", keep={G_LOCK_R}), ARM03=copy("LOCK", "LOCK_L", keep={G_LOCK_L}),
        ARM02=copy("SPADE", "SPADE_R", keep={G_SPADE_R}), ARM04=copy("SPADE", "SPADE_L", keep={G_SPADE_L}),
        HOUSECOLOR01=copy("HCLOCK", "HCL_R", keep={G_LOCK_R}), HOUSECOLOR03=copy("HCLOCK", "HCL_L", keep={G_LOCK_L}),
        HOUSECOLOR02=copy("HCSPADE", "HCS_R", keep={G_SPADE_R}),
        HOUSECOLOR04=copy("HCSPADE", "HCS_L", keep={G_SPADE_L}))
    del all_g

    HC_MESHES = {"HOUSECOLOR01", "HOUSECOLOR02", "HOUSECOLOR03", "HOUSECOLOR04", "HOUSECOLOR05", "HOUSECOLOR06",
                 "HOUSECOLOR07", "HOUSECOLOR08", "HOUSECOLOR09"}

    def parts(body_t, hc_t, trk_t, objs, which=("travel", "deployed")):
        """objs: name -> object override (variants)."""
        o = dict(CHASSIS=by["CHASSIS"], WHEELSL=by["WHEELSL"], WHEELSR=by["WHEELSR"],
                 TURRET01=by["CARRIAGE"], TURRETEL=by["CRADLE"], BARREL01=by["BARREL"],
                 HOUSECOLOR05=by["HOUSECOLOR05"], HOUSECOLOR06=by["HCGUN"], HOUSECOLOR08=by["HCCRADLE"],
                 TREADSL01=by["TREADSL01"], TREADSL02=by["TREADSL02"], TREADSR01=by["TREADSR01"],
                 TREADSR02=by["TREADSR02"], **tr, **halves)
        o.update(objs)
        bones = dict(WHEELSL="CHASSIS", WHEELSR="CHASSIS", HOUSECOLOR06="BARREL01", HOUSECOLOR08="TURRETEL",
                     HOUSECOLOR07="GUNBARREL", HOUSECOLOR09="ELEVATIONBARREL")
        travel = {"TURRETFRONT", "TURRETBACK", "ELEVATIONBARREL", "LIFTERS", "GUNBARREL", "HOUSECOLOR07",
                  "HOUSECOLOR09"}
        deployed = {"TURRET01", "TURRETEL", "BARREL01", "HOUSECOLOR06", "HOUSECOLOR08"}
        p = []
        for name, ob in o.items():
            if ob is None or (name in travel and "travel" not in which) or (name in deployed and "deployed" not in which):
                continue
            kind = "housecolor" if name in HC_MESHES else ("tread" if name.startswith("TREADS") else "body")
            # HOUSECOLOR01-04 hang on EA's HOUSECOLOR01-04 pivots (children of the ARMs: they ride along)
            p.append(dict(object=ob, name=name, bone=bones.get(name, name), kind=kind,
                          texture={"body": body_t, "housecolor": hc_t, "tread": trk_t}[kind] + ".tga"))
        if "deployed" in which:
            p.append(dict(object=flash, name="MUZZLEFX01", bone="MUZZLEFX01", kind="fx", local=True,
                          texture="EXTnkMzl01.tga"))
        return p

    report = []

    def export(fname, plist, anim=False):
        model = fname.upper()
        path = os.path.join(out_w3d, fname + ".w3d")
        n = rmlib.export_w3d(path, model, orig[model].pivots, plist)
        if anim:
            append_deploy(path, model, orig[model].pivots)
        report.append((fname, n))

    export("nvnukecn", parts("RM_Pion", "RM_PionHC", "RM_PionTrack", {}), anim=True)

    # previews (never packed): the travel pose alone, and the deployed pose (frame 100) alone
    mo = motions(NF - 1)

    def posed(plist):
        for q in plist:
            b = {"HOUSECOLOR01": "ARM01", "HOUSECOLOR02": "ARM02", "HOUSECOLOR03": "ARM03",
                 "HOUSECOLOR04": "ARM04"}.get(q["bone"], q["bone"])
            if b in mo:
                q["transform"] = mo[b]
        return plist
    p = rmlib.export_w3d(os.path.join(out_prev, "nvnukecn_travel.w3d"), "NVNUKECN", orig["NVNUKECN"].pivots,
                         parts("RM_Pion", "RM_PionHC", "RM_PionTrack", {}, which=("travel",)))
    p = rmlib.export_w3d(os.path.join(out_prev, "nvnukecn_deployed.w3d"), "NVNUKECN", orig["NVNUKECN"].pivots,
                         posed(parts("RM_Pion", "RM_PionHC", "RM_PionTrack", {}, which=("deployed",))))
    del p

    # damaged (REALLYDAMAGED, also deploying): scorched; the left front fender, the rear right fender, the exhaust
    # box, the right stowage box, the antennas, the left shell rack's rounds and a cab hatch gone
    drop_ch = {G_FENDER_LF, G_FENDER_RR, G_EXHAUST, G_BOX_R, G_ANT, G_SHELL_L, G_HATCH}
    ch_d = copy("CHASSIS", "CHASSIS_D", drop=drop_ch)
    hc05_d = copy("HOUSECOLOR05", "HC05_D", drop={G_FENDER_LF, G_FENDER_RR})
    car_d = copy("CARRIAGE", "CARRIAGE_D", drop={G_CRANE})
    tf_d = copy("CARRIAGE", "TRV_FRONT_D", keep={G_CFRONT, G_SEAT})
    export("nvnukecn_d", parts("RM_Pion_D", "RM_PionHC_D", "RM_PionTrack_D",
                               dict(CHASSIS=ch_d, HOUSECOLOR05=hc05_d, TURRET01=car_d, TURRETFRONT=tf_d)), anim=True)

    # hulk (RUBBLE and ChinaVehicleNukeCannonHulk; bones CHASSIS, TURRET01, BARREL01, BARREL02): burnt out, the
    # travel lock gone (it flies as _D3), the left spade half gone (_D4), the crane and the gun layer's station
    # gone, the mount knocked askew and the gun drooping onto the cab; static treads
    tex_h, trk_h = "RM_Pion_D1.tga", "RM_PionTrack_D.tga"
    droop = M @ rot_about(EL.x, EL.z, -PITCH - math.radians(4)) @ M.inverted()
    askew = (Matrix.Translation(Vector(TP) * S) @ Matrix.Rotation(math.radians(-5), 4, "X") @
             Matrix.Rotation(math.radians(7), 4, "Z") @ Matrix.Translation(-Vector(TP) * S))
    sink = Matrix.Translation((0, 0, -0.08 * S))
    car_h = copy("CARRIAGE", "CARRIAGE_H", drop={G_CRANE, G_SEAT})
    gun_h = [copy("CRADLE", "CRADLE_H", xf=droop), copy("BARREL", "BARREL_H", xf=droop)]
    hulk = [dict(object=copy("CHASSIS", "CHASSIS_H", drop={G_SHELL_L, G_SHELL_R, G_LIGHTS, G_ANT, G_EXHAUST, G_BOX_R,
                                                            G_HATCH, G_FENDER_LF}), name="CHASSIS", bone="CHASSIS"),
            dict(object=by["WHEELSL"], name="WHEELSL", bone="CHASSIS"),
            dict(object=copy("WHEELSR", "WHEELSR_H", drop={G_WHEEL[2], G_WHEEL[3]}), name="WHEELSR", bone="CHASSIS"),
            dict(object=halves["ARM02"], name="SPADE", bone="CHASSIS"),
            dict(object=car_h, name="TURRET01", bone="TURRET01", transform=askew),
            dict(object=gun_h[0], name="BARREL02", bone="BARREL02", transform=askew),
            dict(object=gun_h[1], name="BARREL01", bone="BARREL01", transform=askew)]
    for q in hulk:
        q.update(kind="body", texture=tex_h)
        q["transform"] = sink @ q.get("transform", Matrix())
    for t in ("TREADSL01", "TREADSL02", "TREADSR01", "TREADSR02"):
        hulk.append(dict(object=by[t], name="TRACK" + t[6:], bone="CHASSIS", kind="body", texture=trk_h,
                         transform=sink))
    hulk.append(dict(object=hc05_d, name="HOUSECOLOR05", bone="CHASSIS", kind="housecolor",
                     texture="RM_PionHC_D.tga", transform=sink))
    export("nvnukecn_d1", hulk)

    # debris on EA's single bones (at the origin; the mesh is centred there): _D2 (TURRET02) = the mount's frames and
    # base plate, _D3 (ARM01) = the travel lock's right half, _D4 (ARM03) = the spade's left half
    def debris(fname, bone, objs, origin):
        tr_ = Matrix.Translation(-origin * S)
        plist = [dict(object=o, name=(bone if i == 0 else f"{bone}_{i}"), bone=bone, kind="body", texture=tex_h,
                      transform=tr_) for i, o in enumerate(objs)]
        export(fname, plist)

    debris("nvnukecn_d2", "TURRET02", [copy("CARRIAGE", "DEB_CAR", keep={G_CBACK})],
           Vector(((TP.x + EL.x) / 2, 0.0, BASE_Z + 0.5)))
    debris("nvnukecn_d3", "ARM01", [halves["ARM01"]], Vector((LOCK_X, -0.25, LOCK_Z + 0.6)))
    hx, hz = SPADE_H
    sl = halves["ARM04"]
    bb = [sl.matrix_world @ Vector(v) for v in sl.bound_box]
    cen = sum(bb, Vector()) / 8 / S
    debris("nvnukecn_d4", "ARM03", [sl], cen)

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-nukecannon.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "nukecannon.blend"))


main()
