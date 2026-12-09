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
The model has no wheel bones (W3DTankDraw spins none), so the wheels are static and free to go where the truck needs.

The HIMARS on it, in metres (x forward, y left, z up; origin on the ground under the truck's centre line, which is
the CHASSIS bone's y), scaled by S game units per metre:
  * an FMTV 6x6 with the armoured cab (LSAC), 7.0 m long and 3.3 m high (real 7.0 x 3.2); for the Generals look a
    little chunkier: 2.64 m wide (real 2.4), tyres 1.20 m (real 1.10), a pod 1.32 x 1.00 m (real about 1.05 x 0.84);
  * the cab and the launcher are separate pieces: a gap between the cab's back and the module, the module standing
    0.4 m higher than the cab roof, the module an open frame (the pod shows through its sides and top) on a
    turntable that sits in a dark recess of the deck; the pod is painted olive drab (himars_paint), the truck tan;
  * TURRET = the turntable and the launcher's base frame with the elevation hinge brackets and a tarp-covered bin;
  * TURRETEL = the launcher-loader module (LLM): floor, rear bulkhead with the hoist drive, corner posts, top and
    side rails, the two pod rails the pod sits on, the hinge trunnions; it elevates on the original's elevating bone,
    whose pivot falls on the module floor's rear end (the real module's hinge is there too);
  * CRANE (on TURRETEL) = the two reload crane booms on the module's roof with the hoist trolley;
  * MISSILE = the rocket pod (launch pod container, six cells in two rows) on the pod rails: the game hides it after
    the salvo and shows it again when reloaded, which reads as the pod being exchanged (the HIMARS reloads by pods);
    HOUSECOLOR03 (on the MISSILE's child bone) = two bands round the pod, a stripe on its top and the cell end caps.
S = 4.57, the realism ground curve's value for a 7.0 m vehicle (scale.md; the 7 m Stryker gets the same, so the two
are as long as each other: 32.0 units, EA's Tomahawk 24.6). The truck runs from x = -9.9 to 22.1 (the Tomahawk -10.7 to 13.9): the module's hinge must stay on the
TURRETEL pivot near the truck's rear, so the extra length goes forward. The pod's lower cell row and its right cell
column are placed on WEAPONA01 (0.13 m off the column's axis, inside the cell): the rocket leaves from inside the pod.
That puts the module and pod 0.30 m right of the truck's centre line (the original's rail is on the right too).
The turret bone's axis is 0.27 m left of the centre line: the module turns about that axis (EA's rail is 1.2 m off
it). Team colour in big solid areas (style 2): see housecolor_parts().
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

S = 4.57                    # game units per metre: the ground curve 4.57 * (D / 7)^-0.3 at D = 7.0 m (scale.md)
NAMES = ("AVTOMAHAWK", "AVTOMAHAWK_D", "AVTOMAHAWK_D1", "AVTOMAHAWK_D2", "AVTOMAHAWK_D3", "AVTOMAHAWK_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["AVTOMAHAWK"].pivots}
ORIGIN = Vector((0.0, piv["CHASSIS"]["wt"][1], 0.0))      # the metres' origin, in game units
M = Matrix.Translation(ORIGIN) @ Matrix.Scale(S, 4)


def bone_m(name):
    return (Vector(piv[name]["wt"]) - ORIGIN) / S


HINGE = bone_m("TURRETEL")          # (-1.56, -0.95, 1.77): the module's elevation hinge (x, z used)
TUR = bone_m("TURRET")              # turntable axis (-0.50, 0.27)
WPN = bone_m("WEAPONA01")           # (0.00, -0.85, 2.46): the rockets leave here
# debris: no bones, placed by the offsets of OCL_AmericaVehicleTomahawkDie, so their origin is that point of the unit
DEBRIS_D2 = Vector((-3.001, 5.79, 12.829))    # the original's radar box: here the reload crane
DEBRIS_D3 = Vector((-2.643, -0.349, 9.954))   # a turret plate: here the turntable base
DEBRIS_D4 = Vector((-3.499, -3.779, 8.132))   # the launch rail: here the launcher module with the pod

# truck dimensions (m)
X_REAR = HINGE.x - 0.60
X_FRONT = X_REAR + 7.0
HW = 1.32                           # half width of cab and deck (2.4 m real: a little wider, Generals-chunky)
WHEEL_R, WHEEL_RIN = 0.60, 0.36     # tyres a size up (real 0.55 m radius)
WHEEL_Y0, WHEEL_Y1 = 0.80, 1.30     # tyre inner and outer face
AXLES = (X_FRONT - 1.25, X_FRONT - 1.25 - 3.45, X_FRONT - 1.25 - 4.90)
CAB_X0, CAB_X1 = X_FRONT - 2.30, X_FRONT - 0.15
CAB_Z0, CAB_Z1 = 1.30, 2.86
DECK_Z0, DECK_Z = 1.24, 1.42        # rear sub-frame / deck under the launcher
# launcher module (m): built round the pod, whose cells sit on WEAPONA01
LY = -0.30                          # the module's and the pod's centre line (y)
CELL_DY, CELL_DZ, CELL_R = 0.42, 0.42, 0.18
CELLS = [(LY + dy, WPN.z + dz) for dz in (0.0, CELL_DZ) for dy in (-CELL_DY, 0.0, CELL_DY)]
POD_HW = CELL_DY + 0.24
POD_Z0, POD_Z1 = WPN.z - 0.29, WPN.z + CELL_DZ + 0.29
LLM_X0, LLM_X1 = HINGE.x - 0.18, CAB_X0 - 0.26
POD_X0, POD_X1 = LLM_X0 + 0.28, LLM_X1 - 0.08
LLM_Z0, LLM_ZF = HINGE.z - 0.105, HINGE.z + 0.095      # module floor (the hinge in its rear end)
LLM_Z1 = POD_Z1 + 0.11
LLM_HW = 0.92
BASE_Z0, BASE_Z1 = DECK_Z + 0.10, LLM_Z0 - 0.04       # base frame on the turntable
TT_Z0, TT_Z1 = DECK_Z - 0.10, DECK_Z + 0.10           # turntable (in a recess of the deck)
BASE_HW = 0.80


# ============================================================================================ truck
def cab(b):
    """FMTV armoured cab (cab over engine): flat front with the grille, raked two-pane windscreen with a sun visor,
    doors with armoured windows, roof hatch, mirrors."""
    x0 = CAB_X0
    prof = [(CAB_X0, CAB_Z0), (CAB_X1, CAB_Z0), (CAB_X1, 1.92), (CAB_X1 - 0.20, 2.76), (CAB_X1 - 0.34, CAB_Z1),
            (CAB_X0 + 0.05, CAB_Z1), (CAB_X0, CAB_Z1 - 0.06)]
    b.prism_y(prof, -HW, HW)
    # armour kit: a raised plate band round the lower cab, the roof rim and the visor over the windscreen
    b.prism_y([(CAB_X0 + 0.02, CAB_Z0 - 0.02), (CAB_X1 + 0.03, CAB_Z0 - 0.02), (CAB_X1 + 0.03, 1.50),
               (CAB_X0 + 0.02, 1.50)], -HW - 0.025, HW + 0.025)
    b.prism_y([(CAB_X1 - 0.40, CAB_Z1 - 0.04), (CAB_X1 - 0.12, CAB_Z1 - 0.10), (CAB_X1 - 0.10, CAB_Z1 - 0.04),
               (CAB_X1 - 0.40, CAB_Z1 + 0.04)], -HW + 0.04, HW - 0.04)
    # windscreen: two panes in a frame on the raked front
    a = -math.atan2(0.20, 0.84)
    for s in (1, -1):
        b.box((CAB_X1 - 0.095, s * 0.52, 2.34), (0.02, 0.86, 0.66), PAINT_GLASS, rot_y=a)
    b.box((CAB_X1 - 0.10, 0.0, 2.34), (0.03, 0.10, 0.74), PAINT_BODY, rot_y=a)
    # door windows (big, so the cab reads as a cab), rear window
    for s in (1, -1):
        b.box((x0 + 1.32, s * (HW + 0.004), 2.32), (0.86, 0.02, 0.60), PAINT_GLASS)
        b.box((x0 + 0.48, s * (HW + 0.004), 2.36), (0.42, 0.02, 0.50), PAINT_GLASS)
        # door handles
        b.box((x0 + 0.86, s * (HW + 0.035), 1.78), (0.14, 0.03, 0.04), PAINT_METAL)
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
        # steps under the door
        b.box((x0 + 0.14, s * 1.19, 0.62), (0.24, 0.26, 0.05), PAINT_METAL)
        b.box((x0 + 0.14, s * 1.19, 0.98), (0.24, 0.26, 0.05), PAINT_METAL)
        b.box((x0 + 0.14, s * 1.31, 0.82), (0.24, 0.02, 0.44), PAINT_METAL)
    # roof hatch with its ring, and the antenna bases
    hx = x0 + 0.50
    b.cyl((hx, -0.52, CAB_Z1), (hx, -0.52, CAB_Z1 + 0.12), 0.42, seg=14)
    b.cyl((hx, -0.52, CAB_Z1 + 0.12), (hx, -0.52, CAB_Z1 + 0.17), 0.33, seg=12)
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
    """Frame, rear deck with the turntable recess, side stowage, fuel tank, exhaust and intake, fenders, rear bumper,
    the stabiliser jacks."""
    # frame rails and cross members (they show in the gap between cab and launcher)
    for s in (1, -1):
        b.box(((X_REAR + CAB_X0 + 0.6) / 2, s * 0.45, 0.95), (CAB_X0 + 0.6 - X_REAR, 0.14, 0.28), PAINT_METAL)
    for x in (X_REAR + 0.10, AXLES[1] + 0.60, CAB_X0 - 0.15):
        b.box((x, 0.0, 0.95), (0.10, 0.80, 0.20), PAINT_METAL)
    # rear deck (sub-frame and platform): it stops short of the cab, the frame shows between
    dx1 = LLM_X1 + 0.08
    b.prism_y([(X_REAR, DECK_Z0), (dx1, DECK_Z0), (dx1, DECK_Z), (X_REAR, DECK_Z)], -HW, HW)
    # the dark recess the turntable turns in
    b.cyl((TUR.x, TUR.y, DECK_Z - 0.005), (TUR.x, TUR.y, DECK_Z + 0.01), 1.06, seg=24, paint=PAINT_BLACK)
    # rear tandem fenders and mud flaps (groups 5 left, 6 right)
    for s in (1, -1):
        b.group = 5 if s > 0 else 6
        b.box((AXLES[2] - 0.70, s * 1.05, 0.88), (0.03, 0.50, 0.76), PAINT_RUBBER)
        b.group = 0
    # left: battery and stowage box (group 3); right: fuel tank on straps (group 4)
    bx0, bx1 = AXLES[1] + 0.68, AXLES[0] - 0.68
    b.group = 3
    b.box(((bx0 + bx1) / 2, 1.08, 0.94), (bx1 - bx0 - 0.10, 0.44, 0.56))
    b.group = 4
    b.cyl((bx0 + 0.05, -1.04, 0.92), (bx1 - 0.05, -1.04, 0.92), 0.30, seg=12)
    for x in (bx0 + 0.35, bx1 - 0.35):
        b.cyl((x, -1.04, 0.92), (x + 0.07, -1.04, 0.92), 0.32, seg=12, paint=PAINT_METAL)
    b.box(((bx0 + bx1) / 2, -0.66, 0.92), (bx1 - bx0 - 0.4, 0.06, 0.40), PAINT_METAL)
    b.group = 0
    # exhaust stack (right, behind the cab: group 9) and air intake (left: group 10)
    b.group = 9
    b.cyl((CAB_X0 - 0.12, -HW + 0.12, 1.40), (CAB_X0 - 0.12, -HW + 0.12, 3.05), 0.10, seg=8, paint=PAINT_METAL)
    b.cyl((CAB_X0 - 0.12, -HW + 0.12, 2.35), (CAB_X0 - 0.12, -HW + 0.12, 2.98), 0.135, seg=8, paint=PAINT_GRILLE)
    for z in (1.70, 2.60):
        b.box((CAB_X0 - 0.06, -HW + 0.12, z), (0.12, 0.08, 0.06), PAINT_METAL)
    b.group = 10
    b.box((CAB_X0 - 0.14, HW - 0.15, 2.10), (0.26, 0.26, 1.30))
    b.box((CAB_X0 - 0.14, HW - 0.15, 2.82), (0.34, 0.34, 0.16), PAINT_GRILLE)
    b.group = 0
    # rear: bumper, tail lights, the hinge brackets of the stabiliser jacks (group 7)
    b.box((X_REAR + 0.06, 0.0, 0.88), (0.12, 2 * HW - 0.10, 0.26), PAINT_METAL)
    for s in (1, -1):
        b.box((X_REAR - 0.005, s * 1.06, 1.08), (0.02, 0.24, 0.12), PAINT_LIGHT)
        b.group = 7
        b.box((X_REAR + 0.20, s * 1.18, 1.14), (0.26, 0.24, 0.20), PAINT_METAL)
        b.cyl((X_REAR + 0.20, s * 1.18, 1.05), (X_REAR + 0.20, s * 1.18, 0.42), 0.09, seg=8, paint=PAINT_METAL)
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
    """Six 395/85R20 tyres with the CTIS hubs; static (W3DTankDraw spins no wheels), standing on the ground."""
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
    """TURRET: turntable (on the turret axis) and the base frame under the module, the elevation hinge brackets at
    the rear, the elevation jacks' housings, a stowage bin on the left."""
    b.cyl((TUR.x, TUR.y, TT_Z0), (TUR.x, TUR.y, TT_Z1), 0.96, seg=24, paint=PAINT_METAL)
    b.cyl((TUR.x, TUR.y, TT_Z1), (TUR.x, TUR.y, TT_Z1 + 0.03), 0.80, seg=20, paint=PAINT_METAL)
    bx0, bx1 = LLM_X0 + 0.05, LLM_X1 - 0.60
    b.prism_y([(bx0, BASE_Z0), (bx1 - 0.15, BASE_Z0), (bx1, BASE_Z1 - 0.04), (bx1, BASE_Z1), (bx0, BASE_Z1)],
              LY - BASE_HW, LY + BASE_HW)
    for s in (1, -1):
        y = LY + s * (LLM_HW + 0.07)
        # hinge brackets (ears) with the pin, outside the module's trunnions
        lo, hi = sorted((y - 0.05, y + 0.05))
        b.prism_y([(HINGE.x - 0.24, BASE_Z0), (HINGE.x + 0.40, BASE_Z0), (HINGE.x + 0.14, HINGE.z + 0.02),
                   (HINGE.x - 0.10, HINGE.z + 0.13), (HINGE.x - 0.24, HINGE.z)], lo, hi)
        b.cyl((HINGE.x, y - 0.08, HINGE.z), (HINGE.x, y + 0.08, HINGE.z), 0.08, seg=8, paint=PAINT_METAL)
        # the brackets' feet reach across to the base frame
        b.box((HINGE.x + 0.08, (y + LY + s * BASE_HW) / 2, BASE_Z0 + 0.05),
              (0.60, abs(y - LY - s * BASE_HW) + 0.06, 0.10), PAINT_METAL)
        # elevation jacks (housing at the front of the base, ram up to the module floor)
        b.box((bx1 - 0.35, LY + s * 0.55, BASE_Z1 + 0.01), (0.40, 0.22, 0.04), PAINT_METAL)
    # traverse drive housing at the front of the turntable
    b.box((TUR.x + 0.92, TUR.y - 0.62, TT_Z1 + 0.08), (0.30, 0.30, 0.16), PAINT_METAL)
    # stowage bin left of the module (its tarp is team colour, HOUSECOLOR02)
    y0, y1 = LY + LLM_HW + 0.14, HW - 0.04
    b.box(((BIN_X0 + BIN_X1) / 2, (y0 + y1) / 2, (BASE_Z0 + BIN_Z1) / 2), (BIN_X1 - BIN_X0, y1 - y0, BIN_Z1 - BASE_Z0))


BIN_X0, BIN_X1, BIN_Z1 = LLM_X0 + 0.40, LLM_X1 - 1.10, BASE_Z1 + 0.30


def module(b):
    """TURRETEL: the launcher-loader module, an open frame: floor, rear bulkhead, corner posts, top and side rails,
    the pod rails, the hinge trunnions."""
    xm, lx = (LLM_X0 + LLM_X1) / 2, LLM_X1 - LLM_X0
    zm, lz = (LLM_Z0 + LLM_Z1) / 2, LLM_Z1 - LLM_Z0
    # floor
    b.box((xm, LY, (LLM_Z0 + LLM_ZF) / 2), (lx, 2 * LLM_HW, LLM_ZF - LLM_Z0))
    # rear bulkhead with the hoist drive, the electronics box and the hinge trunnions
    b.box((LLM_X0 + 0.08, LY, zm), (0.16, 2 * LLM_HW, lz))
    b.box((LLM_X0 - 0.08, LY + 0.36, LLM_Z1 - 0.40), (0.16, 0.62, 0.48), PAINT_BODY)
    b.cyl((LLM_X0 - 0.16, LY + 0.36, LLM_Z1 - 0.40), (LLM_X0 - 0.24, LY + 0.36, LLM_Z1 - 0.40), 0.14, seg=10,
          paint=PAINT_METAL)
    b.box((LLM_X0 - 0.05, LY - 0.45, LLM_ZF + 0.42), (0.10, 0.40, 0.56), PAINT_BODY)    # electronics box
    for s in (1, -1):
        b.cyl((HINGE.x, LY + s * LLM_HW, HINGE.z), (HINGE.x, LY + s * (LLM_HW + 0.06), HINGE.z), 0.13, seg=10,
              paint=PAINT_METAL)
    # corner posts, top rails, side rails, diagonal braces
    for s in (1, -1):
        y = LY + s * (LLM_HW - 0.07)
        b.box((LLM_X1 - 0.07, y, zm), (0.14, 0.14, lz))
        b.box((xm, y, LLM_Z1 - 0.08), (lx, 0.14, 0.16))
        b.box((xm, y, LLM_ZF + 0.10), (lx, 0.10, 0.20))
        for x in (POD_X0 + 1.20, POD_X1 - 1.20):
            b.box((x, y, zm), (0.12, 0.10, lz))
        d = POD_X1 - 1.20 - (POD_X0 + 1.20)
        a = math.atan2(LLM_Z1 - 0.16 - LLM_ZF - 0.20, d)
        b.box(((POD_X0 + POD_X1) / 2, y, zm + 0.02), (math.hypot(d, LLM_Z1 - LLM_ZF - 0.36), 0.06, 0.08), rot_y=-a)
    b.box((LLM_X1 - 0.07, LY, LLM_Z1 - 0.10), (0.14, 2 * LLM_HW, 0.20))
    # pod rails (the pod sits on them, a gap under it) and their latches
    for s in (1, -1):
        y = LY + s * (POD_HW - 0.20)
        b.box(((POD_X0 + POD_X1) / 2, y, (LLM_ZF + POD_Z0) / 2), (POD_X1 - POD_X0 + 0.10, 0.16, POD_Z0 - LLM_ZF),
              PAINT_METAL)
        for x in (POD_X0 + 0.30, POD_X1 - 0.30):
            b.box((x, LY + s * (POD_HW + 0.05), POD_Z0 + 0.06), (0.18, 0.10, 0.16), PAINT_METAL)
            b.box((x, LY + s * (POD_HW - 0.05), POD_Z0 - 0.03), (0.18, 0.30, 0.06), PAINT_METAL)


def crane(b):
    """CRANE (on TURRETEL): the two reload booms along the module roof and the hoist trolley between them."""
    for s in (1, -1):
        y = LY + s * (LLM_HW - 0.11)
        b.box(((LLM_X0 + LLM_X1) / 2, y, LLM_Z1 + 0.07), (LLM_X1 - LLM_X0 + 0.10, 0.24, 0.14))
        b.box(((LLM_X0 + LLM_X1) / 2, y, LLM_Z1 + 0.16), (LLM_X1 - LLM_X0 - 0.30, 0.12, 0.04), PAINT_METAL)
    # trolley with the hoist motor and cable sheaves
    tx = LLM_X0 + 0.60
    b.box((tx, LY, LLM_Z1 + 0.08), (0.46, 2 * LLM_HW - 0.30, 0.12))
    b.box((tx, LY + 0.25, LLM_Z1 + 0.19), (0.30, 0.34, 0.12), PAINT_BODY)
    for y in (-0.35, 0.35):
        b.cyl((tx, LY + y - 0.04, LLM_Z1 - 0.01), (tx, LY + y + 0.04, LLM_Z1 - 0.01), 0.08, seg=8, paint=PAINT_METAL)


def pod(b):
    """MISSILE: the launch pod container: a ribbed box with six cells (2 rows of 3), lifting lugs on the corners."""
    b.box(((POD_X0 + POD_X1) / 2, LY, (POD_Z0 + POD_Z1) / 2), (POD_X1 - POD_X0, 2 * POD_HW, POD_Z1 - POD_Z0))
    # external stiffener frames
    for x in (POD_X0 + 0.10, (POD_X0 + POD_X1) / 2 - 0.05, POD_X1 - 0.10):
        b.box((x, LY, (POD_Z0 + POD_Z1) / 2), (0.08, 2 * POD_HW + 0.04, POD_Z1 - POD_Z0 + 0.04))
    # lifting lugs
    for x in (POD_X0 + 0.10, POD_X1 - 0.10):
        for s in (1, -1):
            b.box((x, LY + s * (POD_HW - 0.06), POD_Z1 + 0.06), (0.10, 0.06, 0.08), PAINT_METAL)
    # cell rims front and rear (the end caps are team colour: HOUSECOLOR03), dark inside the front rims
    for cy, cz in CELLS:
        for x0, x1 in ((POD_X1, POD_X1 + 0.04), (POD_X0, POD_X0 - 0.04)):
            b.cyl((x0, cy, cz), (x1, cy, cz), CELL_R, seg=12, paint=PAINT_METAL)


def housecolor_parts():
    """Team colour (meshes named HOUSECOLOR*, recoloured by the engine), big solid areas as the originals have them:
    HC01 on the chassis = the identification panel over the whole cab roof, a band along the cab sides under the
    windows, a stripe along the rear deck's sides, the front bumper face and the rear boards;
    HC02 on the turret = the tarp over the bin beside the module and a band along the base frame's sides;
    HC03 on the missile's bone = a stripe along the pod top, two wide bands round the pod and the cells' end caps
    (all hidden with the pod after the salvo)."""
    h1 = Builder("HOUSECOLOR01")
    h1.box(((CAB_X0 + CAB_X1 - 0.40) / 2, 0.0, CAB_Z1 + 0.02), (CAB_X1 - 0.40 - CAB_X0 - 0.16, 2 * HW - 0.16, 0.04),
           PAINT_TARP)
    dx1 = LLM_X1 + 0.08
    for s in (1, -1):
        h1.box(((CAB_X0 + CAB_X1) / 2, s * (HW + 0.01), 1.74), (CAB_X1 - CAB_X0 - 0.04, 0.02, 0.36), PAINT_BODY)
        h1.box(((X_REAR + dx1) / 2, s * (HW + 0.01), (DECK_Z0 + DECK_Z) / 2), (dx1 - X_REAR - 0.06, 0.02, 0.16),
               PAINT_BODY)
        h1.box((X_REAR + 0.005, s * 0.55, 0.88), (0.02, 0.40, 0.18), PAINT_BODY)
    h1.box((X_FRONT + 0.01, 0.0, 0.86), (0.02, 1.36, 0.24), PAINT_BODY)
    h2 = Builder("HOUSECOLOR02")
    y0, y1 = LY + LLM_HW + 0.14, HW - 0.04
    h2.plan_z([(BIN_X0 - 0.02, y0 - 0.02), (BIN_X1 + 0.02, y0 - 0.02), (BIN_X1 + 0.02, y1 + 0.02),
               (BIN_X0 - 0.02, y1 + 0.02)], BIN_Z1 - 0.06,
              [(BIN_X0 + 0.02, y0 + 0.04), (BIN_X1 - 0.02, y0 + 0.04), (BIN_X1 - 0.02, y1 - 0.04),
               (BIN_X0 + 0.02, y1 - 0.04)], BIN_Z1 + 0.10, PAINT_TARP)
    bx0, bx1 = LLM_X0 + 0.05, LLM_X1 - 0.60
    for s in (1, -1):
        h2.box(((bx0 + bx1 - 0.15) / 2, LY + s * (BASE_HW + 0.01), (BASE_Z0 + BASE_Z1) / 2),
               (bx1 - bx0 - 0.25, 0.02, BASE_Z1 - BASE_Z0 - 0.02), PAINT_BODY)
    h3 = Builder("HOUSECOLOR03")
    for x in (POD_X0 + 0.60, POD_X1 - 0.75):
        h3.box((x, LY, (POD_Z0 + POD_Z1) / 2), (0.50, 2 * POD_HW + 0.03, POD_Z1 - POD_Z0 + 0.03), PAINT_TARP)
    h3.box(((POD_X0 + POD_X1) / 2, LY, POD_Z1 + 0.025), (POD_X1 - POD_X0 - 0.10, 0.50, 0.03), PAINT_TARP)
    for cy, cz in CELLS:
        h3.cyl((POD_X1 + 0.04, cy, cz), (POD_X1 + 0.06, cy, cz), CELL_R - 0.04, seg=12, paint=PAINT_BODY)
        h3.cyl((POD_X0 - 0.04, cy, cz), (POD_X0 - 0.06, cy, cz), CELL_R - 0.04, seg=12, paint=PAINT_BODY)
    return h1, h2, h3


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-himars")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)
    # the rockets leave from inside a cell
    d = min(math.hypot(WPN.y - cy, WPN.z - cz) for cy, cz in CELLS)
    assert d < CELL_R and POD_X0 < WPN.x < POD_X1, ("WEAPONA01 not inside a pod cell", d)
    print(f"WEAPONA01 {d:.3f} m from a cell's axis (cell radius {CELL_R})")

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
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    geo = dict(S=S, pivot=list(ORIGIN), G=0.0, axles=list(AXLES), wheel_r=WHEEL_R, wheel_rin=WHEEL_RIN,
               wheel_y=[WHEEL_Y0, WHEEL_Y1], cab=[CAB_X0, CAB_X1, CAB_Z0, CAB_Z1], x_front=X_FRONT, x_rear=X_REAR,
               hw=HW, deck_z=DECK_Z, ly=LY, llm=[LLM_X0, LLM_X1, LLM_Z0, LLM_Z1, LLM_HW], llm_zf=LLM_ZF,
               base=[BASE_Z0, BASE_Z1, BASE_HW], pod=[POD_X0, POD_X1, POD_Z0, POD_Z1, POD_HW], cells=CELLS,
               cell_r=CELL_R, tur=[TUR.x, TUR.y], bin=[BIN_X0, BIN_X1])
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
