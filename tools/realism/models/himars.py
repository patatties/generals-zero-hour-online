"""M142 HIMARS (High Mobility Artillery Rocket System) for the realism mod: replaces the look of the USA Tomahawk
launcher (model AVTomahawk in Zero Hour, used by AmericaVehicleTomahawk and the AirF_, Boss_, Lazr_ and SupW_ copies).

    blender -b --factory-startup --python himars.py -- --orig <dir with avtomahawk*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avtomahawk.w3d, avtomahawk_d.w3d (damaged), avtomahawk_d1.w3d (hulk), avtomahawk_d2.w3d,
avtomahawk_d3.w3d, avtomahawk_d4.w3d (debris of OCL_AmericaVehicleTomahawkDie), <out>/Art/Textures/RM_Himars*.dds,
<out>/build-report-himars.txt and previews in <out>/preview-himars. The W3D files keep the original names and bones
(read from --orig at build time and written back unchanged). The projectile (avtomahawk_m) is not touched.

The original is a tracked hull with a turret (bone TURRET, the INI's Turret) carrying a launch rail on the right
(TURRETEL, the INI's TurretPitch: it elevates to FirePitch = 70 degrees about its rear end) and a radar box on the
left (RADAR). The Tomahawk on the rail is the sub-object MISSILE (WeaponHideShowBone: hidden after the shot until the
reload is done; its blue fins, HOUSECOLOR03, hang on a child bone and hide with it). The shot leaves at WEAPONA01.

The HIMARS on it, in metres (x forward, y left, z up; origin on the ground under the truck's centre line, which is
the CHASSIS bone's y), scaled by S game units per metre:
  * an FMTV 6x6 with the armoured cab (LSAC), 7.0 m long and 3.2 m high like the real one; for the Generals look a
    little chunkier: 2.64 m wide (real 2.4), tyres 1.24 m (real 1.10), a pod 1.4 x 1.12 m (real about 1.05 x 0.84);
  * TURRET = the turntable and the launcher's base frame with the elevation hinge brackets and two tarp-covered bins;
  * TURRETEL = the launcher-loader module (LLM) cradle: floor, rear bulkhead with the hoist drive, front frame, side
    posts and the trunnions; it elevates on the original's elevating bone, whose pivot falls on the module's rear,
    half-way up (the real module's hinge is at its rear end as well);
  * CRANE (on TURRETEL) = the two reload crane booms on the module's roof with the hoist trolley;
  * MISSILE = the rocket pod (launch pod container, six cells in two rows) in the cradle: the game hides it after the
    salvo and shows it again when reloaded, which reads as the pod being exchanged (the HIMARS reloads by pods);
    HOUSECOLOR03 (on the MISSILE's child bone) = two bands round the pod and the cell end caps.
S = 3.5 puts the truck at the original's length (24.5 units) with the module's hinge on the TURRETEL pivot: the truck
runs from x = -8.2 to 16.3 (the Tomahawk -10.7 to 13.9; it is narrower too, 9.2 units over the cab against the
tracked Tomahawk's 15.2, as a truck is). Team colour in big solid areas (style 2): see housecolor_parts(). The turret bone's axis is 0.35 m left of the truck's centre line: the
module is built on the centre line and turns about that axis (0.35 m off, invisible at RTS distance). WEAPONA01 lies
0.5 m outside the pod's right side at mid-length (the original rail was on the right): the rocket starts from there.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import himars_paint  # noqa: E402
from rmlib import (Builder, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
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

S = 3.5                     # game units per metre
NAMES = ("AVTOMAHAWK", "AVTOMAHAWK_D", "AVTOMAHAWK_D1", "AVTOMAHAWK_D2", "AVTOMAHAWK_D3", "AVTOMAHAWK_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["AVTOMAHAWK"].pivots}
ORIGIN = Vector((0.0, piv["CHASSIS"]["wt"][1], 0.0))      # the metres' origin, in game units
M = Matrix.Translation(ORIGIN) @ Matrix.Scale(S, 4)


def bone_m(name):
    return (Vector(piv[name]["wt"]) - ORIGIN) / S


HINGE = bone_m("TURRETEL")          # (-2.05, -1.25, 2.32): the module's elevation hinge (x, z used)
TUR = bone_m("TURRET")              # turntable axis (x, y)
POD_X = bone_m("MISSILE").x         # pod centre (x)
# debris: no bones, placed by the offsets of OCL_AmericaVehicleTomahawkDie, so their origin is that point of the unit
DEBRIS_D2 = Vector((-3.001, 5.79, 12.829))    # the original's radar box: here the reload crane
DEBRIS_D3 = Vector((-2.643, -0.349, 9.954))   # a turret plate: here the turntable base
DEBRIS_D4 = Vector((-3.499, -3.779, 8.132))   # the launch rail: here the launcher module with the pod

# truck dimensions (m)
X_REAR, X_FRONT = HINGE.x - 0.30, HINGE.x - 0.30 + 7.0
HW = 1.32                           # half width of cab and deck (2.4 m real: a little wider, Generals-chunky)
WHEEL_R, WHEEL_RIN = 0.62, 0.37   # tyres a size up (real 0.55 m radius)
WHEEL_Y0, WHEEL_Y1 = 0.80, 1.30    # tyre inner and outer face
AXLES = (X_FRONT - 1.25, X_FRONT - 1.25 - 3.45, X_FRONT - 1.25 - 4.90)
CAB_X0, CAB_X1 = 2.52, X_FRONT - 0.15
CAB_Z0, CAB_Z1 = 1.30, 2.88
DECK_Z = 1.52
# launcher module (m)
LLM_X0, LLM_X1 = HINGE.x - 0.15, 2.25
LLM_Z0, LLM_Z1 = 1.70, 3.18
LLM_HW = 0.95
POD_X0, POD_X1 = POD_X - 2.0, POD_X + 2.0
POD_Z0, POD_Z1 = 1.87, 2.99
POD_HW = 0.70
CELLS = [(cy, cz) for cz in (2.17, 2.69) for cy in (-0.44, 0.0, 0.44)]
CELL_R = 0.20


# ============================================================================================ truck
def cab(b):
    """FMTV armoured cab (cab over engine): flat front with the grille, raked two-pane windscreen, doors with
    small armoured windows, roof hatch, mirrors."""
    prof = [(CAB_X0, CAB_Z0), (CAB_X1, CAB_Z0), (CAB_X1, 1.92), (CAB_X1 - 0.20, 2.76), (CAB_X1 - 0.34, CAB_Z1),
            (CAB_X0 + 0.05, CAB_Z1), (CAB_X0, CAB_Z1 - 0.06)]
    b.prism_y(prof, -HW, HW)
    # armour kit: a raised plate band round the lower cab and the roof rim
    b.prism_y([(CAB_X0 + 0.02, CAB_Z0 - 0.02), (CAB_X1 + 0.03, CAB_Z0 - 0.02), (CAB_X1 + 0.03, 1.50),
               (CAB_X0 + 0.02, 1.50)], -HW - 0.025, HW + 0.025)
    # windscreen: two panes in a frame on the raked front
    a = -math.atan2(0.20, 0.84)
    for s in (1, -1):
        b.box((CAB_X1 - 0.095, s * 0.52, 2.34), (0.02, 0.86, 0.66), PAINT_GLASS, rot_y=a)
    b.box((CAB_X1 - 0.10, 0.0, 2.34), (0.03, 0.10, 0.74), PAINT_BODY, rot_y=a)
    # door windows, rear window
    for s in (1, -1):
        b.box((3.72, s * (HW + 0.004), 2.32), (0.78, 0.02, 0.56), PAINT_GLASS)
        b.box((2.95, s * (HW + 0.004), 2.36), (0.36, 0.02, 0.46), PAINT_GLASS)
        # door handles and hinges
        b.box((3.30, s * (HW + 0.035), 1.78), (0.14, 0.03, 0.04), PAINT_METAL)
    b.box((CAB_X0 - 0.01, 0.40, 2.40), (0.02, 0.60, 0.36), PAINT_GLASS)
    # grille, bumper, headlights, tow hooks, the engine block under the cab
    b.box((CAB_X1 + 0.005, 0.0, 1.62), (0.02, 1.10, 0.48), PAINT_GRILLE)
    b.box((CAB_X1 - 0.70, 0.0, 0.95), (1.40, 1.40, 0.70))
    b.box((X_FRONT - 0.12, 0.0, 0.86), (0.24, 2 * HW + 0.04, 0.34))
    for s in (1, -1):
        b.box((X_FRONT + 0.005, s * 0.98, 0.88), (0.02, 0.28, 0.18), PAINT_LIGHT)
        b.box((X_FRONT + 0.01, s * 0.55, 0.74), (0.06, 0.10, 0.08), PAINT_METAL)
        # front fender flares over the front wheels and mud flaps
        b.box((AXLES[0] - 0.70, s * 1.05, 0.86), (0.03, 0.50, 0.70), PAINT_RUBBER)
        # step under the door
        b.box((2.64, s * 1.19, 0.62), (0.24, 0.26, 0.05), PAINT_METAL)
        b.box((2.64, s * 1.19, 0.98), (0.24, 0.26, 0.05), PAINT_METAL)
        b.box((2.64, s * 1.31, 0.82), (0.24, 0.02, 0.44), PAINT_METAL)
    # roof hatch with its ring, and the antenna bases
    b.cyl((2.98, -0.52, CAB_Z1), (2.98, -0.52, CAB_Z1 + 0.12), 0.42, seg=14)
    b.cyl((2.98, -0.52, CAB_Z1 + 0.12), (2.98, -0.52, CAB_Z1 + 0.17), 0.33, seg=12)
    for s in (1, -1):
        b.cyl((CAB_X0 + 0.15, s * 1.05, CAB_Z1), (CAB_X0 + 0.15, s * 1.05, CAB_Z1 + 0.10), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((CAB_X0 + 0.15, s * 1.05, CAB_Z1 + 0.10), (CAB_X0 + 0.15, s * 1.05, CAB_Z1 + 1.30), 0.008, seg=4, paint=PAINT_BLACK)
    # mirrors (groups 1 left, 2 right)
    for s in (1, -1):
        b.group = 1 if s > 0 else 2
        b.tube([(CAB_X1 - 0.25, s * HW, 2.05), (CAB_X1 - 0.20, s * (HW + 0.22), 2.05),
                (CAB_X1 - 0.20, s * (HW + 0.22), 2.20)], 0.018)
        b.box((CAB_X1 - 0.20, s * (HW + 0.26), 2.40), (0.08, 0.26, 0.46), PAINT_BODY)
        b.box((CAB_X1 - 0.245, s * (HW + 0.26), 2.40), (0.01, 0.21, 0.39), PAINT_GLASS)
    b.group = 0


def chassis_body(b):
    """Frame, rear deck under the launcher, side stowage, fuel tank, exhaust and intake, fenders, rear bumper,
    the stabiliser jacks."""
    # frame rails and cross members
    for s in (1, -1):
        b.box(((X_REAR + 3.2) / 2, s * 0.45, 0.95), (3.2 - X_REAR, 0.14, 0.28), PAINT_METAL)
    for x in (X_REAR + 0.10, 0.70, 1.80):
        b.box((x, 0.0, 0.95), (0.10, 0.80, 0.20), PAINT_METAL)
    # rear deck (sub-frame and platform the launcher's turntable sits on)
    b.prism_y([(X_REAR, 1.28), (2.30, 1.28), (2.30, DECK_Z), (X_REAR, DECK_Z)], -HW, HW)
    b.cyl((TUR.x, 0.0, DECK_Z), (TUR.x, 0.0, DECK_Z + 0.04), 1.00, seg=20, paint=PAINT_METAL)
    # rear tandem fenders and mud flaps (groups 5 left, 6 right)
    for s in (1, -1):
        b.group = 5 if s > 0 else 6
        b.box((AXLES[2] - 0.70, s * 1.05, 0.88), (0.03, 0.50, 0.76), PAINT_RUBBER)
        b.group = 0
    # left: battery and stowage box (group 3); right: fuel tank on straps (group 4)
    bx0, bx1 = AXLES[1] + 0.68, AXLES[0] - 0.68
    b.group = 3
    b.box(((bx0 + bx1) / 2, 1.08, 0.96), (bx1 - bx0 - 0.10, 0.44, 0.56))
    b.group = 4
    b.cyl((bx0 + 0.05, -1.04, 0.94), (bx1 - 0.05, -1.04, 0.94), 0.30, seg=12)
    for x in (bx0 + 0.35, bx1 - 0.35):
        b.cyl((x, -1.04, 0.94), (x + 0.07, -1.04, 0.94), 0.32, seg=12, paint=PAINT_METAL)
    b.box(((bx0 + bx1) / 2, -0.66, 0.94), (bx1 - bx0 - 0.4, 0.06, 0.40), PAINT_METAL)
    b.group = 0
    # exhaust stack (right, behind the cab: group 9) and air intake (left: group 10)
    b.group = 9
    # (both on the cab's rear corners, outside the launcher's sweep)
    b.cyl((CAB_X0 + 0.12, -HW - 0.12, 1.40), (CAB_X0 + 0.12, -HW - 0.12, 3.05), 0.10, seg=8, paint=PAINT_METAL)
    b.cyl((CAB_X0 + 0.12, -HW - 0.12, 2.35), (CAB_X0 + 0.12, -HW - 0.12, 2.98), 0.135, seg=8, paint=PAINT_GRILLE)
    for z in (1.70, 2.60):
        b.box((CAB_X0 + 0.12, -HW - 0.05, z), (0.08, 0.14, 0.06), PAINT_METAL)
    b.group = 10
    b.box((CAB_X0 + 0.14, HW + 0.13, 2.10), (0.26, 0.26, 1.30))
    b.box((CAB_X0 + 0.14, HW + 0.13, 2.82), (0.34, 0.34, 0.16), PAINT_GRILLE)
    b.group = 0
    # rear: bumper, tail lights, the hinge brackets of the stabiliser jacks (group 7)
    b.box((X_REAR + 0.06, 0.0, 0.88), (0.12, 2 * HW - 0.10, 0.26), PAINT_METAL)
    for s in (1, -1):
        b.box((X_REAR - 0.005, s * 1.06, 1.08), (0.02, 0.24, 0.12), PAINT_LIGHT)
        b.group = 7
        b.box((X_REAR + 0.20, s * 1.18, 1.20), (0.26, 0.24, 0.22), PAINT_METAL)
        b.cyl((X_REAR + 0.20, s * 1.18, 1.10), (X_REAR + 0.20, s * 1.18, 0.42), 0.09, seg=8, paint=PAINT_METAL)
        b.cyl((X_REAR + 0.20, s * 1.18, 0.42), (X_REAR + 0.20, s * 1.18, 0.35), 0.19, seg=10, paint=PAINT_METAL)
        b.group = 0
    # axles and the tandem's walking-beam springs
    for x in AXLES:
        b.box((x, 0.0, WHEEL_R), (0.18, 1.70, 0.18), PAINT_METAL)
        b.box((x, 0.0, WHEEL_R), (0.42, 0.40, 0.30), PAINT_METAL)
    for s in (1, -1):
        b.box(((AXLES[1] + AXLES[2]) / 2, s * 0.58, 0.76), (AXLES[1] - AXLES[2] + 0.30, 0.10, 0.12), PAINT_METAL)
        b.box((AXLES[0], s * 0.58, 0.76), (1.10, 0.10, 0.10), PAINT_METAL)


def wheels(b):
    """Six 395/85R20 tyres (1.10 m) with the CTIS hubs; static (W3DTankDraw spins no wheels)."""
    for x in AXLES:
        for s in (1, -1):
            yi, yo = s * WHEEL_Y0, s * WHEEL_Y1
            lo, hi = sorted((yi, yo))
            b.ring_tube((x, WHEEL_R), WHEEL_RIN, WHEEL_R, lo, hi, seg=16, paint=PAINT_RUBBER)
            # rim (recessed), hub and the CTIS valve housing
            b.cyl((x, yo - s * 0.08, WHEEL_R), (x, yo - s * 0.05, WHEEL_R), WHEEL_RIN + 0.005, seg=16)
            b.cyl((x, yo - s * 0.05, WHEEL_R), (x, yo + s * 0.01, WHEEL_R), 0.18, seg=8, paint=PAINT_METAL)
            b.cyl((x, yo + s * 0.01, WHEEL_R), (x, yo + s * 0.05, WHEEL_R), 0.08, seg=6, paint=PAINT_METAL)
            b.cyl((x, yi + s * 0.03, WHEEL_R), (x, yi + s * 0.06, WHEEL_R), WHEEL_RIN + 0.005, seg=12, paint=PAINT_METAL)


# ============================================================================================ launcher
def turret_base(b):
    """TURRET: turntable and base frame, the elevation hinge brackets at the rear, the elevation jacks' housings."""
    b.cyl((TUR.x, 0.0, DECK_Z + 0.04), (TUR.x, 0.0, LLM_Z0 - 0.13), 0.92, seg=20, paint=PAINT_METAL)
    b.prism_y([(LLM_X0, LLM_Z0 - 0.13), (1.30, LLM_Z0 - 0.13), (1.45, LLM_Z0 - 0.04), (1.45, LLM_Z0),
               (LLM_X0, LLM_Z0)], -1.28, 1.28)
    for s in (1, -1):
        # hinge brackets (ears) with the pin, outside the module's trunnions
        b.prism_y([(HINGE.x - 0.25, LLM_Z0), (HINGE.x + 0.30, LLM_Z0), (HINGE.x + 0.12, HINGE.z + 0.02),
                   (HINGE.x - 0.12, HINGE.z + 0.14), (HINGE.x - 0.25, HINGE.z)], *sorted((s * 1.00, s * 1.12)))
        b.cyl((HINGE.x, s * 0.96, HINGE.z), (HINGE.x, s * 1.17, HINGE.z), 0.09, seg=8, paint=PAINT_METAL)
        # elevation jack housings at the front of the base
        b.box((1.05, s * 0.62, LLM_Z0 + 0.0), (0.40, 0.22, 0.10), PAINT_METAL)
        # walkway grating strip and handrail stanchions along the base sides
        b.box((0.80, s * 1.12, LLM_Z0 + 0.005), (0.60, 0.26, 0.01), PAINT_GRILLE)
    # traverse drive housing at the front of the turntable
    b.box((TUR.x + 0.95, -0.80, DECK_Z + 0.18), (0.30, 0.30, 0.20), PAINT_METAL)


def module(b):
    """TURRETEL: the launcher-loader module's cradle (the pod sits inside it)."""
    # cradle floor
    b.box(((LLM_X0 + LLM_X1) / 2, 0.0, LLM_Z0 + 0.075), (LLM_X1 - LLM_X0, 2 * LLM_HW, 0.15))
    # rear bulkhead with the hoist drive and the hinge trunnions
    b.box((LLM_X0 + 0.09, 0.0, (LLM_Z0 + LLM_Z1) / 2), (0.18, 2 * LLM_HW, LLM_Z1 - LLM_Z0))
    b.box((LLM_X0 - 0.09, 0.32, 2.80), (0.18, 0.62, 0.48), PAINT_BODY)
    b.cyl((LLM_X0 - 0.18, 0.32, 2.80), (LLM_X0 - 0.25, 0.32, 2.80), 0.14, seg=10, paint=PAINT_METAL)
    b.box((LLM_X0 - 0.05, -0.45, 2.25), (0.10, 0.40, 0.60), PAINT_BODY)    # electronics box
    for s in (1, -1):
        b.cyl((HINGE.x, s * LLM_HW, HINGE.z), (HINGE.x, s * (LLM_HW + 0.04), HINGE.z), 0.14, seg=10, paint=PAINT_METAL)
    # front frame round the pod's muzzle end
    for s in (1, -1):
        b.box((LLM_X1 - 0.07, s * (LLM_HW - 0.07), (LLM_Z0 + LLM_Z1) / 2), (0.14, 0.14, LLM_Z1 - LLM_Z0))
    b.box((LLM_X1 - 0.07, 0.0, LLM_Z1 - 0.10), (0.14, 2 * LLM_HW, 0.20))
    # side posts and diagonal braces
    for s in (1, -1):
        y = s * (LLM_HW - 0.05)
        for x in (-0.80, 0.75):
            b.box((x, y, (LLM_Z0 + LLM_Z1) / 2), (0.12, 0.10, LLM_Z1 - LLM_Z0))
        b.box((-0.025, y, LLM_Z0 + 0.22), (1.50, 0.08, 0.10))
        # pod latches
        for x in (POD_X0 + 0.35, POD_X1 - 0.35):
            b.box((x, s * (POD_HW + 0.06), POD_Z0 + 0.10), (0.16, 0.10, 0.14), PAINT_METAL)
    # elevation jack heads under the floor at the front
    for s in (1, -1):
        b.box((1.05, s * 0.62, LLM_Z0 - 0.02), (0.30, 0.18, 0.04), PAINT_METAL)


def crane(b):
    """CRANE (on TURRETEL): the two reload booms along the module roof and the hoist trolley between them."""
    for s in (1, -1):
        y = s * (LLM_HW - 0.11)
        b.box(((LLM_X0 + LLM_X1) / 2, y, LLM_Z1 - 0.10), (LLM_X1 - LLM_X0 + 0.10, 0.26, 0.22))
        b.box(((LLM_X0 + LLM_X1) / 2, y, LLM_Z1 + 0.02), (LLM_X1 - LLM_X0 - 0.30, 0.12, 0.04), PAINT_METAL)
    # trolley with the hoist motor and cable sheaves
    tx = -1.15
    b.box((tx, 0.0, LLM_Z1 - 0.06), (0.46, 2 * LLM_HW - 0.30, 0.14))
    b.box((tx, 0.25, LLM_Z1 + 0.06), (0.30, 0.34, 0.14), PAINT_BODY)
    for y in (-0.35, 0.35):
        b.cyl((tx, y - 0.04, LLM_Z1 - 0.16), (tx, y + 0.04, LLM_Z1 - 0.16), 0.09, seg=8, paint=PAINT_METAL)
    # front cross beam
    b.box((LLM_X1 - 0.30, 0.0, LLM_Z1 - 0.06), (0.16, 2 * LLM_HW - 0.30, 0.12))


def pod(b):
    """MISSILE: the launch pod container: a ribbed box with six cells (2 rows of 3), lifting lugs on the corners."""
    b.box(((POD_X0 + POD_X1) / 2, 0.0, (POD_Z0 + POD_Z1) / 2), (POD_X1 - POD_X0, 2 * POD_HW, POD_Z1 - POD_Z0))
    # external stiffener frames
    for x in (POD_X0 + 0.12, POD_X0 + 1.1, POD_X - 0.05, POD_X1 - 1.0, POD_X1 - 0.12):
        b.box((x, 0.0, (POD_Z0 + POD_Z1) / 2), (0.08, 2 * POD_HW + 0.04, POD_Z1 - POD_Z0 + 0.04))
    # lifting lugs
    for x in (POD_X0 + 0.12, POD_X1 - 0.12):
        for s in (1, -1):
            b.box((x, s * (POD_HW - 0.06), POD_Z1 + 0.06), (0.10, 0.06, 0.08), PAINT_METAL)
    # cell rims front and rear (the end caps are team colour: HOUSECOLOR03)
    for cy, cz in CELLS:
        for x0, x1 in ((POD_X1, POD_X1 + 0.03), (POD_X0, POD_X0 - 0.03)):
            b.cyl((x0, cy, cz), (x1, cy, cz), CELL_R, seg=12, paint=PAINT_METAL)


def housecolor_parts():
    """Team colour (meshes named HOUSECOLOR*, recoloured by the engine), big solid areas as the originals have them:
    HC01 on the chassis = the identification panel over the whole cab roof, a band along the cab sides under the
    windows, a stripe along the rear sub-frame sides under the launcher, the front bumper face and the rear boards;
    HC02 on the turret = the tarps over the bins beside the module and a band round the base frame's sides;
    HC03 on the missile's bone = a stripe along the pod top, two wide bands round the pod and the cells' end caps
    (all hidden with the pod after the salvo)."""
    h1 = Builder("HOUSECOLOR01")
    h1.box(((CAB_X0 + CAB_X1 - 0.34) / 2, 0.0, CAB_Z1 + 0.02), (CAB_X1 - 0.34 - CAB_X0 - 0.16, 2 * HW - 0.16, 0.04),
           PAINT_TARP)
    for s in (1, -1):
        h1.box(((CAB_X0 + CAB_X1) / 2, s * (HW + 0.01), 1.74), (CAB_X1 - CAB_X0 - 0.04, 0.02, 0.36), PAINT_BODY)
        h1.box(((X_REAR + 2.30) / 2, s * (HW + 0.01), 1.40), (2.30 - X_REAR - 0.06, 0.02, 0.20), PAINT_BODY)
        h1.box((X_REAR + 0.005, s * 0.55, 0.88), (0.02, 0.40, 0.18), PAINT_BODY)
    h1.box((X_FRONT + 0.01, 0.0, 0.86), (0.02, 1.36, 0.24), PAINT_BODY)
    h2 = Builder("HOUSECOLOR02")
    for s in (1, -1):
        y0, y1 = sorted((s * 0.99, s * 1.26))
        h2.plan_z([(-1.45, y0), (0.45, y0), (0.45, y1), (-1.45, y1)], LLM_Z0,
                  [(-1.42, y0 + 0.02), (0.42, y0 + 0.02), (0.42, y1 - 0.02), (-1.42, y1 - 0.02)], LLM_Z0 + 0.24,
                  PAINT_TARP)
        h2.box(((LLM_X0 + 1.30) / 2, s * 1.29, LLM_Z0 - 0.065), (1.30 - LLM_X0 - 0.06, 0.02, 0.11), PAINT_BODY)
    h3 = Builder("HOUSECOLOR03")
    for x in (POD_X0 + 0.65, POD_X1 - 0.60):
        h3.box((x, 0.0, (POD_Z0 + POD_Z1) / 2), (0.55, 2 * POD_HW + 0.03, POD_Z1 - POD_Z0 + 0.03), PAINT_TARP)
    h3.box(((POD_X0 + POD_X1) / 2, 0.0, POD_Z1 + 0.025), (POD_X1 - POD_X0 - 0.10, 0.62, 0.03), PAINT_TARP)
    for cy, cz in CELLS:
        h3.cyl((POD_X1 + 0.03, cy, cz), (POD_X1 + 0.05, cy, cz), CELL_R - 0.035, seg=12, paint=PAINT_BODY)
        h3.cyl((POD_X0 - 0.03, cy, cz), (POD_X0 - 0.05, cy, cz), CELL_R - 0.035, seg=12, paint=PAINT_BODY)
    return h1, h2, h3


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-himars")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    cab(ch)
    chassis_body(ch)
    wheels(ch)
    tu = Builder("TURRET")
    turret_base(tu)
    el = Builder("TURRETEL")
    module(el)
    pd = Builder("MISSILE")
    pod(pd)
    cr = Builder("CRANE")
    crane(cr)
    hcs = housecolor_parts()
    # bake order = himars_paint's OBJ_* ids
    body = [b.to_object(M, cleanup=False) for b in (ch, tu, el, pd) + hcs + (cr,)]
    by = {o.name: o for o in body}

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=12.0)
    geo = dict(S=S, pivot=list(ORIGIN), G=0.0, axles=list(AXLES), wheel_r=WHEEL_R, wheel_y=[WHEEL_Y0, WHEEL_Y1],
               cab=[CAB_X0, CAB_X1, CAB_Z0, CAB_Z1], x_front=X_FRONT, x_rear=X_REAR, hw=HW, deck_z=DECK_Z,
               llm=[LLM_X0, LLM_X1, LLM_Z0, LLM_Z1, LLM_HW], pod=[POD_X0, POD_X1, POD_Z0, POD_Z1, POD_HW],
               cells=CELLS, tur=[TUR.x, TUR.y])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Himars": himars_paint.paint(maps, geo, "new")[0],
        "RM_Himars_D": himars_paint.paint(maps, geo, "damaged")[0],
        "RM_Himars_D1": himars_paint.paint(maps, geo, "hulk")[0],
        "RM_HimarsHC": himars_paint.paint(maps, geo, "hc")[0],
        "RM_HimarsHC_D": himars_paint.paint(maps, geo, "hc_damaged")[0],
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body, 35.0)

    def parts(t, hct, chassis):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body", texture=t + ".tga"),
             dict(object=by["TURRET"], name="TURRET", bone="TURRET", kind="body", texture=t + ".tga"),
             dict(object=by["TURRETEL"], name="TURRETEL", bone="TURRETEL", kind="body", texture=t + ".tga"),
             dict(object=by["CRANE"], name="CRANE", bone="TURRETEL", kind="body", texture=t + ".tga"),
             dict(object=by["MISSILE"], name="MISSILE", bone="MISSILE", kind="body", texture=t + ".tga")]
        for n in ("HOUSECOLOR01", "HOUSECOLOR02", "HOUSECOLOR03"):
            p.append(dict(object=by[n], name=n, bone=n, kind="housecolor", texture=hct + ".tga"))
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
    n = rmlib.export_w3d(os.path.join(out_w3d, "avtomahawk.w3d"), "AVTOMAHAWK", orig["AVTOMAHAWK"].pivots,
                         parts("RM_Himars", "RM_HimarsHC", by["CHASSIS"]))
    report.append(("avtomahawk", n))
    # damaged (REALLYDAMAGED and RUBBLE): same bones in the same places; scorched, left mirror and right mud flap gone
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {1, 6})
    n = rmlib.export_w3d(os.path.join(out_w3d, "avtomahawk_d.w3d"), "AVTOMAHAWK_D", orig["AVTOMAHAWK_D"].pivots,
                         parts("RM_Himars_D", "RM_HimarsHC_D", ch_d))
    report.append(("avtomahawk_d", n))
    # hulk (AmericaVehicleTomahawkHulk): the burnt truck; the launcher is gone (it flies off as D3 and D4)
    ch_h = rmlib.copy_object(by["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, {1, 2, 3, 5, 9, 10})
    n = rmlib.export_w3d(os.path.join(out_w3d, "avtomahawk_d1.w3d"), "AVTOMAHAWK_D1", orig["AVTOMAHAWK_D1"].pivots,
                         [dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture="RM_Himars_D1.tga")])
    report.append(("avtomahawk_d1", n))
    # debris of OCL_AmericaVehicleTomahawkDie: the crane (D2), the turntable base (D3), the module with its pod (D4)
    n = debris(os.path.join(out_w3d, "avtomahawk_d2.w3d"), "AVTOMAHAWK_D2", [by["CRANE"]], DEBRIS_D2, "RM_Himars_D1.tga")
    report.append(("avtomahawk_d2", n))
    n = debris(os.path.join(out_w3d, "avtomahawk_d3.w3d"), "AVTOMAHAWK_D3", [by["TURRET"], by["HOUSECOLOR02"]],
               DEBRIS_D3, "RM_Himars_D1.tga")
    report.append(("avtomahawk_d3", n))
    n = debris(os.path.join(out_w3d, "avtomahawk_d4.w3d"), "AVTOMAHAWK_D4",
               [by["TURRETEL"], by["MISSILE"], by["HOUSECOLOR03"]], DEBRIS_D4, "RM_Himars_D1.tga")
    report.append(("avtomahawk_d4", n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-himars.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "himars.blend"))


main()
