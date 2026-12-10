"""M142 HIMARS (High Mobility Artillery Rocket System) for the realism mod: replaces the look of the USA Tomahawk
launcher (model AVTomahawk in Zero Hour, used by AmericaVehicleTomahawk and the AirF_, Boss_, Lazr_ and SupW_ copies).

    blender -b --factory-startup --python himars.py -- --orig <dir with avtomahawk*.w3d> --out <dir>
            [--size 2048] [--samples 48] [--check]

Writes <out>/Art/W3D/avtomahawk.w3d, avtomahawk_d.w3d (damaged), avtomahawk_d1.w3d (hulk), avtomahawk_d2.w3d,
avtomahawk_d3.w3d, avtomahawk_d4.w3d (debris of OCL_AmericaVehicleTomahawkDie), <out>/Art/Textures/RM_Himars*.dds,
<out>/build-report-himars.txt and previews in <out>/preview-himars. The W3D files keep the original names and bones
(read from --orig at build time and written back unchanged). The projectile (avtomahawk_m) is not touched.

The original is a tracked hull with a turret (bone TURRET, the INI's Turret) carrying a launch rail on the right
(TURRETEL, the INI's TurretPitch: the draw module tilts it about its own pivot, up to FirePitch = 70 degrees; the
files hold no animation) and a radar box (RADAR). The Tomahawk on the rail is the sub-object MISSILE
(WeaponHideShowBone: hidden after the shot until the reload is done; its fins, HOUSECOLOR03, hang on a child bone and
hide with it). The shot leaves at WEAPONA01. No wheel bones (W3DTankDraw spins none): the wheels are static.

The HIMARS on it, in metres (x forward, y left, z up; origin on the ground under the CHASSIS bone's y), S = 4.57:
  * the full real length, 7.6 m (owner: the HIMARS is not kept small; scale.md), 2.4 m wide, cab roof 2.73 m, as
    measured on side photos (tyre 1.18 m, axles 3.75 m and 1.40 m apart); the truck's centre line is 0.25 m right of
    the bones' y, under the pod;
  * the FMTV LSAC armoured cab: a faceted box whose near-vertical front is a wide hexagon (big upper and small lower
    chamfers) running into chamfered side facets, a flat roof with the amber marker lights and the hatch ring, two
    small separate windscreens with wipers, a small side window and a slot window, grab rails, steps, mirrors on
    tube arms; the mesh grille low in the cab front and the heavy bumper under it (headlights, indicators, tow
    shackles); the air-intake box on the cab's right rear corner, the exhaust on the left;
  * the 6x6 chassis: frame rails, the front axle under the cab and the tandem under the launcher, stowage boxes and
    the fuel tank between them, the rear deck with the turntable;
  * the launcher-loader module (LLM), one 4.1 m box, olive drab against the tan truck, that tilts up WHOLE on its
    rear hinge as on the real one (owner). TURRETEL = the module: floor, the wide left housing, the right-hand
    machinery, the pod between them (six tubes, 3 x 2; the upper tube of the vehicle's right column has WEAPONA01 on
    its axis, 2.4 m behind its mouth), the back face with the aft caps, the trunnions; CRANE (on TURRETEL) = the
    reload booms with the U-frame ahead of the face; MISSILE = the six caps over the tube mouths (hidden after the
    salvo until the reload: the empty mouths show); TURRET = turntable, the cradle the module rests on and the hinge
    brackets, which turn with the launcher. The bones put the TURRETEL pivot only 1.57 m behind the muzzle bone, and
    anything more than ~0.35 m behind that pivot would dive into the deck at 70 degrees, so the module hangs ahead of
    it and the TRUCK is placed 2.51 m forward of EA's layout (ORIGIN): the pivot then sits at the module's rear end,
    0.22 m inside the truck's rear, where the real hinge is. checks below: 0..70 degrees clear of the deck and the
    cradle, and the launcher can turn full circle in every pitch without touching the cab, intake or exhaust.
Team colour in big solid areas (style 2): see housecolor_parts().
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
ap.add_argument("--check", action="store_true", help="only the layout checks (no build)")
args = ap.parse_args(argv)

S = 4.57                    # game units per metre (the agreed ~4.6; the curve gives 4.46 for 7.6 m: +2.5 %)
FIRE_PITCH = 70.0           # the INI's FirePitch: the TURRETEL tilt when firing
NAMES = ("AVTOMAHAWK", "AVTOMAHAWK_D", "AVTOMAHAWK_D1", "AVTOMAHAWK_D2", "AVTOMAHAWK_D3", "AVTOMAHAWK_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["AVTOMAHAWK"].pivots}
LLM_X0 = -4.20                      # the launcher-loader module's rear end (m), 0.10 m inside the truck's rear
HINGE_IN = 0.12                     # the module's hinge (the TURRETEL pivot) this far ahead of its rear end
# The metres' origin, in game units. The whole 4.1 m module tilts on TURRETEL, so it must hang AHEAD of that pivot
# (anything more than ~0.35 m behind it would dive into the deck at 70 degrees): the truck is placed so that the pivot
# sits at the module's rear end, as on the real M142 (its hinge is at the truck's rear). That puts the truck 2.51 m
# (11.5 units) forward of EA's layout: the object's position is between the tandem axles, the point a 6x6 turns about.
ORIGIN = Vector((piv["TURRETEL"]["wt"][0] - S * (LLM_X0 + HINGE_IN), piv["CHASSIS"]["wt"][1], 0.0))
M = Matrix.Translation(ORIGIN) @ Matrix.Scale(S, 4)


def bone_m(name):
    return (Vector(piv[name]["wt"]) - ORIGIN) / S


HINGE = bone_m("TURRETEL")          # (-4.08, -0.96, 1.78): the module's tilt hinge, at its rear end
TUR = bone_m("TURRET")              # turntable axis (-3.01, 0.27)
WPN = bone_m("WEAPONA01")           # (-2.51, -0.85, 2.47): the rockets leave here, 1.57 m ahead of the hinge
# debris: no bones, placed by the offsets of OCL_AmericaVehicleTomahawkDie, so their origin is that point of the unit
DEBRIS_D2 = Vector((-3.001, 5.79, 12.829))    # the original's radar box: here the reload crane
DEBRIS_D3 = Vector((-2.643, -0.349, 9.954))   # a turret plate: here the turntable and the cradle
DEBRIS_D4 = Vector((-3.499, -3.779, 8.132))   # the launch rail: here the whole module with the pod

# ---------------------------------------------------------------------------------------------- truck (m)
YT = -0.25                          # the truck's centre line (y)
X_REAR, X_FRONT = -4.30, 3.30       # 7.6 m
HW = 1.20                           # half width (2.4 m)
WHEEL_R, WHEEL_RIN = 0.59, 0.34     # 395/85R20: 1.18 m
WHEEL_Y0, WHEEL_Y1 = 0.79, 1.18     # tyre inner and outer face, from the centre line
AXLES = (X_FRONT - 1.30, X_FRONT - 1.30 - 3.75, X_FRONT - 1.30 - 3.75 - 1.40)    # 2.00, -1.75, -3.15
CAB_X0, CAB_XF, CAB_X1 = 1.30, 2.90, 3.18          # cab back, start of the front facets, front face
CAB_Z0, CAB_Z1 = 1.22, 2.73
DECK_Z0, DECK_Z = 1.20, 1.40        # rear sub-frame / deck under the launcher
# ---------------------------------------------------------------------------------------------- launcher (m)
LLM_X1 = LLM_X0 + 4.10                             # its front (the pod's face): 1.40 m clear of the cab
LLM_Y0, LLM_Y1 = YT - 1.18, YT + 1.18             # the module: the truck's width
LLM_Z0, LLM_Z1 = 1.70, 2.75                        # its bottom (the floor's underside) and top
FLOOR_Z = 1.85                                     # top of the module's floor (the pod rails on it)
CELL_DY, CELL_DZ, CAP_R = 0.35, 0.37, 0.155
COLS = [WPN.y + i * CELL_DY for i in range(3)]     # right column on WEAPONA01's axis, then to the left
ROWS = [WPN.z, WPN.z - CELL_DZ]                    # upper row on WEAPONA01's axis
CELLS = [(cy, cz) for cz in ROWS for cy in COLS]
POD_Y0, POD_Y1 = COLS[0] - CAP_R - 0.045, COLS[2] + CAP_R + 0.045
POD_Z0, POD_Z1 = ROWS[1] - CAP_R - 0.06, ROWS[0] + CAP_R + 0.045
POD_X0, POD_X1 = LLM_X0 + 0.04, LLM_X1 - 0.02      # the pod runs the module's length; its face is the front
BOOM_HW, BOOM_Z1 = 0.10, 2.90                      # reload booms on the housings
BOOM_X0 = LLM_X0 + 0.25
BOOMS = [LLM_Y1 - 0.14, LLM_Y0 + 0.14]
UF_X0, UF_X1, UF_Z1 = LLM_X1 + 0.36, LLM_X1 + 0.50, 3.06     # the U-frame ahead of the face
BASE_Z0, BASE_Z1 = DECK_Z + 0.13, LLM_Z0 - 0.01    # the cradle the module rests on
BASE_X0, BASE_X1 = HINGE.x + 0.10, LLM_X1 - 0.45
TT_Z0, TT_Z1 = DECK_Z - 0.05, DECK_Z + 0.13         # turntable
CLEAR_GAP = 0.05                                   # the least clearance the checks accept (m)


# ============================================================================================ truck
def hexring(x, hw, z0, z1, bc, tcy, tcz):
    """The cab's cross-section at x: a wide hexagon (bottom chamfer bc, top chamfers tcy x tcz), counter-clockwise."""
    return [(x, YT - hw + bc, z0), (x, YT + hw - bc, z0), (x, YT + hw, z0 + bc), (x, YT + hw, z1 - tcz),
            (x, YT + hw - tcy, z1), (x, YT - hw + tcy, z1), (x, YT - hw, z1 - tcz), (x, YT - hw, z0 + bc)]


def cab(b):
    """FMTV LSAC armoured cab: a faceted box (the hexagon front running into chamfered side facets), flat roof."""
    rings = [hexring(CAB_X0, HW, CAB_Z0, CAB_Z1, 0.12, 0.30, 0.34),
             hexring(CAB_XF, HW, CAB_Z0, CAB_Z1, 0.12, 0.30, 0.34),
             hexring(CAB_X1, HW - 0.12, CAB_Z0 + 0.03, CAB_Z1 - 0.05, 0.10, 0.36, 0.44)]
    b.loft(rings)
    # the lower cab front: the engine housing under the face, narrower, with the mesh grille in it
    b.box((CAB_X1 - 0.70, YT, 0.95), (1.40, 1.40, 0.56))
    b.box((CAB_X1 + 0.004, YT, 1.47), (0.02, 0.80, 0.42), PAINT_GRILLE)
    b.box((CAB_X1 - 0.02, YT, 1.47), (0.06, 0.88, 0.50), PAINT_METAL)
    # two separate small windscreens high on the front, each with its wiper (group 11: the right one cracks)
    for s in (1, -1):
        y = YT + s * 0.43
        b.box((CAB_X1 + 0.004, y, 2.385), (0.02, 0.58, 0.30), PAINT_METAL)
        b.box((CAB_X1 + 0.012, y, 2.385), (0.02, 0.52, 0.24), PAINT_GLASS)
        b.box((CAB_X1 + 0.03, y - 0.06, 2.34), (0.015, 0.36, 0.02), PAINT_BLACK, rot_z=0.0)
    # roof: the marker light bar along the front edge (4-5 amber lamps), hatch ring, camera mast, antenna bases
    b.group = 11
    b.box((CAB_X1 - 0.30, YT, CAB_Z1 + 0.025), (0.10, 1.70, 0.05), PAINT_METAL)
    for yl in (-0.62, -0.16, 0.0, 0.15, 0.61):
        b.box((CAB_X1 - 0.25, YT + yl, CAB_Z1 + 0.04), (0.04, 0.10, 0.06), PAINT_LIGHT)
    b.cyl((CAB_X1 - 0.30, YT, CAB_Z1 + 0.05), (CAB_X1 - 0.30, YT, CAB_Z1 + 0.22), 0.025, seg=6, paint=PAINT_METAL)
    b.box((CAB_X1 - 0.30, YT, CAB_Z1 + 0.26), (0.12, 0.10, 0.08), PAINT_BLACK)
    b.group = 0
    hx, hy = CAB_X0 + 0.62, YT - 0.42
    b.cyl((hx, hy, CAB_Z1), (hx, hy, CAB_Z1 + 0.13), 0.40, seg=16)
    b.cyl((hx, hy, CAB_Z1 + 0.13), (hx, hy, CAB_Z1 + 0.18), 0.32, seg=14, paint=PAINT_METAL)
    for s in (1, -1):
        b.cyl((CAB_X0 + 0.12, YT + s * 0.95, CAB_Z1), (CAB_X0 + 0.12, YT + s * 0.95, CAB_Z1 + 0.10), 0.05, seg=6,
              paint=PAINT_METAL)
        b.cyl((CAB_X0 + 0.12, YT + s * 0.95, CAB_Z1 + 0.10), (CAB_X0 + 0.12, YT + s * 0.95, CAB_Z1 + 1.40), 0.008,
              seg=4, paint=PAINT_BLACK)
    # sides: the small door window and the narrow slot window, grab rails, steps, door handle
    for s in (1, -1):
        ys = YT + s * (HW + 0.004)
        b.box((2.52, ys, 2.33), (0.32, 0.02, 0.30), PAINT_GLASS)
        b.box((2.80, ys, 2.22), (0.07, 0.02, 0.52), PAINT_GLASS)
        b.box((2.15, YT + s * (HW + 0.03), 1.80), (0.14, 0.03, 0.04), PAINT_METAL)
        b.group = 12
        yr = YT + s * (HW + 0.06)
        b.tube([(1.40, YT + s * HW, 1.45), (1.40, yr, 1.48), (1.40, yr, 2.42), (1.40, YT + s * HW, 2.45)], 0.018)
        b.tube([(CAB_X0 + 0.10, YT + s * (HW - 0.05), CAB_Z1 + 0.02), (CAB_X0 + 0.10, YT + s * (HW - 0.05),
                CAB_Z1 + 0.10), (CAB_XF - 0.30, YT + s * (HW - 0.05), CAB_Z1 + 0.10),
                (CAB_XF - 0.30, YT + s * (HW - 0.05), CAB_Z1 + 0.02)], 0.016)
        b.group = 0
        for z in (0.62, 0.98):
            b.box((2.80, YT + s * (HW - 0.06), z), (0.34, 0.24, 0.04), PAINT_METAL)
        b.box((2.80, YT + s * (HW + 0.06), 0.82), (0.34, 0.02, 0.48), PAINT_METAL)
    # mirrors on tube arms from the cab's upper front corners (groups 1 left, 2 right)
    for s in (1, -1):
        b.group = 1 if s > 0 else 2
        yc = YT + s * (HW - 0.12)
        yo = YT + s * (HW + 0.30)
        b.tube([(CAB_X1 - 0.10, yc, 2.62), (CAB_X1 - 0.05, yo, 2.55), (CAB_X1 - 0.05, yo, 1.80),
                (CAB_X1 - 0.20, YT + s * HW, 1.75)], 0.020)
        b.box((CAB_X1 - 0.02, yo + s * 0.02, 2.20), (0.08, 0.16, 0.40), PAINT_BODY)
        b.box((CAB_X1 - 0.065, yo + s * 0.02, 2.20), (0.01, 0.13, 0.34), PAINT_GLASS)
    b.group = 0
    # the heavy bumper under the cab: a full-width upper bar, a narrower lower block with its grille, headlights,
    # indicators and the tow shackles
    b.box((X_FRONT - 0.15, YT, 0.99), (0.30, 2 * HW + 0.04, 0.28))
    b.box((X_FRONT - 0.17, YT, 0.70), (0.26, 1.50, 0.30))
    b.box((X_FRONT - 0.035, YT, 0.70), (0.02, 0.80, 0.18), PAINT_GRILLE)
    for s in (1, -1):
        b.cyl((X_FRONT, YT + s * 0.82, 0.99), (X_FRONT + 0.02, YT + s * 0.82, 0.99), 0.10, seg=12, paint=PAINT_METAL)
        b.cyl((X_FRONT + 0.02, YT + s * 0.82, 0.99), (X_FRONT + 0.03, YT + s * 0.82, 0.99), 0.075, seg=12,
              paint=PAINT_LIGHT)
        b.box((X_FRONT + 0.01, YT + s * 1.07, 0.99), (0.02, 0.12, 0.10), PAINT_LIGHT)
        b.box((X_FRONT + 0.04, YT + s * 0.43, 0.96), (0.08, 0.10, 0.18), PAINT_METAL)
        b.cyl((X_FRONT + 0.10, YT + s * 0.43 - 0.06, 0.92), (X_FRONT + 0.10, YT + s * 0.43 + 0.06, 0.92), 0.05,
              seg=8, paint=PAINT_METAL)
        # front fenders over the front tyres, behind the bumper (the cab floor's wings)
        b.box((AXLES[0] + 0.05, YT + s * 0.99, CAB_Z0 - 0.015), (1.30, 0.42, 0.03))
        b.box((AXLES[0] - 0.62, YT + s * 0.99, 0.95), (0.03, 0.40, 0.50), PAINT_RUBBER)    # mud flap


def chassis_body(b):
    """Frame, rear deck, side stowage, fuel tank, equipment box, exhaust and intake, rear bumper and lights."""
    for s in (1, -1):
        b.box(((X_REAR + 0.05 + CAB_X1 - 0.30) / 2, YT + s * 0.45, 1.02),
              (CAB_X1 - 0.30 - X_REAR - 0.05, 0.14, 0.30), PAINT_METAL)
    for x in (X_REAR + 0.15, AXLES[1] + 0.70, 0.30, CAB_X0 - 0.10):
        b.box((x, YT, 1.02), (0.10, 0.80, 0.22), PAINT_METAL)
    # rear deck under the launcher: it ends before the cab, so the frame and the boxes show between
    dx1 = 0.05
    b.prism_y([(X_REAR, DECK_Z0), (dx1, DECK_Z0), (dx1, DECK_Z), (X_REAR, DECK_Z)], YT - HW, YT + HW)
    b.cyl((TUR.x, TUR.y, DECK_Z - 0.005), (TUR.x, TUR.y, DECK_Z + 0.01), 1.02, seg=24, paint=PAINT_BLACK)
    # mud guards over the tandem and the rear mud flaps (groups 5 left, 6 right)
    for s in (1, -1):
        b.group = 5 if s > 0 else 6
        b.box((AXLES[2] - 0.70, YT + s * 0.99, 0.88), (0.03, 0.42, 0.62), PAINT_RUBBER)
        b.group = 0
    # between the cab and the tandem: left two stowage boxes (group 3), right the fuel tank and the battery box (4)
    bx0, bx1 = AXLES[1] + 0.72, AXLES[0] - 0.72
    b.group = 3
    xm = (bx0 + bx1) / 2
    for x0, x1 in ((bx0, xm - 0.03), (xm + 0.03, bx1)):
        b.box(((x0 + x1) / 2, YT + 0.96, 0.88), (x1 - x0, 0.44, 0.56))
        b.box(((x0 + x1) / 2, YT + 1.185, 1.10), (x1 - x0 - 0.10, 0.02, 0.05), PAINT_METAL)   # lid hinge
    b.group = 4
    tx1 = xm + 0.30
    b.cyl((bx0 + 0.05, YT - 0.94, 0.86), (tx1, YT - 0.94, 0.86), 0.28, seg=12)
    for x in (bx0 + 0.30, tx1 - 0.30):
        b.cyl((x, YT - 0.94, 0.86), (x + 0.07, YT - 0.94, 0.86), 0.30, seg=12, paint=PAINT_METAL)
    b.box(((bx0 + tx1) / 2, YT - 0.62, 0.86), (tx1 - bx0 - 0.3, 0.06, 0.40), PAINT_METAL)
    b.box(((tx1 + 0.05 + bx1) / 2, YT - 0.96, 0.88), (bx1 - tx1 - 0.05, 0.44, 0.56))
    b.group = 0
    # the equipment box between the cab and the launcher (low: the launcher turns over it)
    b.group = 13
    b.box((0.55, YT + 0.80, 1.43), (0.80, 0.70, 0.42))
    b.box((0.55, YT + 1.155, 1.43), (0.70, 0.01, 0.32), PAINT_METAL)
    b.group = 0
    # exhaust stack on the cab's left rear (group 9), the big air-intake box on its right rear corner (group 10)
    b.group = 9
    ex, ey = CAB_X0 - 0.10, YT + HW - 0.18
    b.cyl((ex, ey, 1.20), (ex, ey, 2.95), 0.09, seg=8, paint=PAINT_METAL)
    b.cyl((ex, ey, 2.30), (ex, ey, 2.88), 0.125, seg=8, paint=PAINT_GRILLE)
    for z in (1.60, 2.55):
        b.box((ex + 0.07, ey, z), (0.10, 0.08, 0.06), PAINT_METAL)
    b.group = 10
    ix, iy = CAB_X0 - 0.13, YT - HW + 0.20
    b.box((ix, iy, 2.02), (0.26, 0.40, 1.56))
    b.box((ix, iy, 2.86), (0.34, 0.48, 0.14), PAINT_GRILLE)
    b.box((ix, iy, 2.95), (0.30, 0.44, 0.04))
    b.box((ix + 0.14, iy, 1.40), (0.04, 0.30, 0.20), PAINT_METAL)
    b.group = 0
    # rear: bumper, light clusters on out-rigged brackets, tow pintle, reflectors
    b.box((X_REAR + 0.06, YT, 0.92), (0.12, 2 * HW - 0.20, 0.24), PAINT_METAL)
    b.box((X_REAR + 0.04, YT, 0.82), (0.10, 0.20, 0.14), PAINT_METAL)
    b.cyl((X_REAR - 0.02, YT, 0.82), (X_REAR - 0.12, YT, 0.82), 0.05, seg=8, paint=PAINT_METAL)
    for s in (1, -1):
        b.group = 7
        b.box((X_REAR + 0.10, YT + s * (HW + 0.06), 1.02), (0.12, 0.24, 0.10), PAINT_METAL)
        b.box((X_REAR + 0.02, YT + s * (HW + 0.10), 1.08), (0.06, 0.18, 0.16))
        b.box((X_REAR - 0.012, YT + s * (HW + 0.10), 1.08), (0.01, 0.14, 0.12), PAINT_LIGHT)
        b.group = 0
    # axles and the tandem's walking-beam springs
    for x in AXLES:
        b.box((x, YT, WHEEL_R), (0.18, 1.62, 0.18), PAINT_METAL)
        b.box((x, YT, WHEEL_R), (0.42, 0.40, 0.30), PAINT_METAL)
    for s in (1, -1):
        b.box(((AXLES[1] + AXLES[2]) / 2, YT + s * 0.58, 0.80), (AXLES[1] - AXLES[2] + 0.30, 0.10, 0.12), PAINT_METAL)
        b.box(((AXLES[1] + AXLES[2]) / 2, YT + s * 0.58, 0.98), (0.30, 0.16, 0.30), PAINT_METAL)
        b.box((AXLES[0], YT + s * 0.58, 0.82), (1.10, 0.10, 0.10), PAINT_METAL)


def wheels(b):
    """Six single 395/85R20 tyres with bead-lock rims and the CTIS hubs; static, standing on the ground."""
    for x in AXLES:
        for s in (1, -1):
            yi, yo = YT + s * WHEEL_Y0, YT + s * WHEEL_Y1
            lo, hi = sorted((yi, yo))
            b.ring_tube((x, WHEEL_R), WHEEL_RIN, WHEEL_R, lo, hi, seg=18, paint=PAINT_RUBBER)
            b.cyl((x, yo - s * 0.09, WHEEL_R), (x, yo - s * 0.06, WHEEL_R), WHEEL_RIN + 0.005, seg=16)
            b.cyl((x, yo - s * 0.06, WHEEL_R), (x, yo + s * 0.01, WHEEL_R), 0.17, seg=10, paint=PAINT_METAL)
            b.cyl((x, yo + s * 0.01, WHEEL_R), (x, yo + s * 0.05, WHEEL_R), 0.08, seg=6, paint=PAINT_METAL)
            b.cyl((x, yi + s * 0.03, WHEEL_R), (x, yi + s * 0.06, WHEEL_R), WHEEL_RIN + 0.005, seg=12,
                  paint=PAINT_METAL)


# ============================================================================================ launcher
def turret_base(b):
    """TURRET (turns, never tilts): turntable, the cradle the module rests on, the hinge brackets at the module's rear
    end (outside its sides) and the traverse drive. Stowed, the module hides it all; raised, it shows under it."""
    b.cyl((TUR.x, TUR.y, TT_Z0), (TUR.x, TUR.y, TT_Z1), 0.92, seg=24, paint=PAINT_METAL)
    b.box(((BASE_X0 + BASE_X1) / 2, YT, (BASE_Z0 + BASE_Z1) / 2), (BASE_X1 - BASE_X0, 2.0, BASE_Z1 - BASE_Z0),
          PAINT_METAL)
    for y in (YT - 0.70, YT + 0.70):                   # the cradle's long beams, standing proud of it
        b.box(((BASE_X0 + BASE_X1) / 2, y, BASE_Z1 - 0.03), (BASE_X1 - BASE_X0 + 0.10, 0.14, 0.08))
    for y in (LLM_Y0 - 0.06, LLM_Y1 + 0.06):
        b.prism_y([(HINGE.x - 0.10, TT_Z1), (HINGE.x + 0.45, TT_Z1), (HINGE.x + 0.10, HINGE.z + 0.04),
                   (HINGE.x - 0.06, HINGE.z + 0.10), (HINGE.x - 0.12, HINGE.z)], y - 0.05, y + 0.05)
        b.cyl((HINGE.x, y - 0.08, HINGE.z), (HINGE.x, y + 0.08, HINGE.z), 0.07, seg=8, paint=PAINT_METAL)
    b.box((TUR.x + 0.80, TUR.y - 0.60, TT_Z1 + 0.06), (0.30, 0.30, 0.12), PAINT_METAL)   # traverse drive


def module(b):
    """TURRETEL: the whole launcher-loader module, 4.1 m, hinged at its rear end: floor with the pod rails, the wide
    left housing, the right-hand machinery, the pod between them (its top a little lower) with the six tube mouths in
    its face, the beam over the face, the back face with the aft caps, the hinge trunnions."""
    xm, lx = (LLM_X0 + LLM_X1) / 2, LLM_X1 - LLM_X0
    b.box((xm, (LLM_Y0 + LLM_Y1) / 2, (LLM_Z0 + FLOOR_Z) / 2), (lx, LLM_Y1 - LLM_Y0, FLOOR_Z - LLM_Z0))
    ly1 = POD_Y1 + 0.02
    b.box((xm + 0.01, (ly1 + LLM_Y1) / 2, (FLOOR_Z + LLM_Z1) / 2), (lx + 0.02, LLM_Y1 - ly1, LLM_Z1 - FLOOR_Z))
    ry0 = POD_Y0 - 0.02
    b.box((xm + 0.01, (LLM_Y0 + ry0) / 2, (FLOOR_Z + LLM_Z1) / 2), (lx + 0.02, ry0 - LLM_Y0, LLM_Z1 - FLOOR_Z))
    # the pod: a long box between them, on its rails
    pym, pzm = (POD_Y0 + POD_Y1) / 2, (POD_Z0 + POD_Z1) / 2
    b.box(((POD_X0 + POD_X1) / 2, pym, pzm), (POD_X1 - POD_X0, POD_Y1 - POD_Y0, POD_Z1 - POD_Z0))
    for y in (POD_Y0 + 0.20, POD_Y1 - 0.20):
        b.box((xm, y, (FLOOR_Z + POD_Z0) / 2), (lx - 0.10, 0.12, POD_Z0 - FLOOR_Z), PAINT_METAL)
    # its face: the thick border frame, the mid bar, six tube mouths (rims, dark inside; the caps are MISSILE)
    t = 0.045
    fx = POD_X1 + 0.02
    b.box((fx, pym, POD_Z1 - t / 2), (0.04, POD_Y1 - POD_Y0, t), PAINT_METAL)
    b.box((fx, pym, POD_Z0 + t / 2), (0.04, POD_Y1 - POD_Y0, t), PAINT_METAL)
    for y in (POD_Y0 + t / 2, POD_Y1 - t / 2):
        b.box((fx, y, pzm), (0.04, t, POD_Z1 - POD_Z0 - 2 * t), PAINT_METAL)
    b.box((POD_X1 + 0.01, pym, (ROWS[0] + ROWS[1]) / 2), (0.02, POD_Y1 - POD_Y0 - 2 * t, 0.02), PAINT_METAL)
    for cy, cz in CELLS:
        b.cyl((POD_X1 - 0.03, cy, cz), (POD_X1 + 0.002, cy, cz), CAP_R - 0.005, seg=16, paint=PAINT_METAL,
              caps=(False, False))
        b.cyl((POD_X1 - 0.06, cy, cz), (POD_X1 - 0.03, cy, cz), CAP_R - 0.015, seg=16, paint=PAINT_BLACK)
    # the right machinery's front: a hinged plate and the hoist gear; the beam over the face
    b.box((LLM_X1 + 0.035, (LLM_Y0 + ry0) / 2, 2.30), (0.03, ry0 - LLM_Y0 - 0.06, 0.70), PAINT_METAL)
    b.cyl((LLM_X1 + 0.05, (LLM_Y0 + ry0) / 2, 2.05), (LLM_X1 + 0.10, (LLM_Y0 + ry0) / 2, 2.05), 0.06, seg=8,
          paint=PAINT_METAL)
    b.box((LLM_X1 - 0.06, pym, LLM_Z1 - 0.035), (0.12, POD_Y1 - POD_Y0 + 0.06, 0.07))
    # lifting lugs on the pod's top
    for x in (POD_X0 + 0.25, POD_X1 - 0.30):
        for y in (POD_Y0 + 0.08, POD_Y1 - 0.08):
            b.box((x, y, POD_Z1 + 0.03), (0.10, 0.06, 0.06), PAINT_METAL)
    # the back face: the frame round the pod's aft end, six aft caps, the housings' doors, hydraulics and lights
    xr = LLM_X0
    b.box((xr - 0.02, pym, pzm), (0.04, POD_Y1 - POD_Y0 + 0.10, POD_Z1 - POD_Z0 + 0.10), PAINT_METAL)
    for cy, cz in CELLS:
        b.cyl((xr - 0.04, cy, cz), (xr - 0.07, cy, cz), CAP_R, seg=14)
    b.box((xr - 0.015, (LLM_Y1 + POD_Y1) / 2 + 0.05, 2.25), (0.03, 0.55, 0.70))       # left housing's door
    b.box((xr - 0.03, LLM_Y0 + 0.18, 2.10), (0.06, 0.22, 0.40), PAINT_METAL)            # right: hydraulics
    b.cyl((xr - 0.06, LLM_Y0 + 0.18, 2.45), (xr - 0.12, LLM_Y0 + 0.18, 2.45), 0.07, seg=8, paint=PAINT_METAL)
    for y in (LLM_Y0 + 0.10, LLM_Y1 - 0.10):
        b.box((xr - 0.02, y, LLM_Z1 - 0.06), (0.04, 0.12, 0.08), PAINT_LIGHT)
    # the trunnions, coaxial with the TURRET brackets' pins
    for y0, y1 in ((LLM_Y0, LLM_Y0 - 0.05), (LLM_Y1, LLM_Y1 + 0.05)):
        b.cyl((HINGE.x, y0, HINGE.z), (HINGE.x, y1, HINGE.z), 0.12, seg=10, paint=PAINT_METAL)


def crane(b):
    """CRANE (on TURRETEL): the two reload booms along the housings, their hinge blocks at the rear, and the U-frame
    arching ahead of the pod's face with the hoist sheaves."""
    for y in BOOMS:
        b.box(((BOOM_X0 + UF_X1) / 2, y, (LLM_Z1 + BOOM_Z1) / 2), (UF_X1 - BOOM_X0, 2 * BOOM_HW, BOOM_Z1 - LLM_Z1))
        b.box((BOOM_X0 + 0.12, y, BOOM_Z1 + 0.03), (0.24, 2 * BOOM_HW + 0.04, 0.06), PAINT_METAL)          # hinge block
        b.cyl((BOOM_X0 + 0.12, y - BOOM_HW - 0.03, BOOM_Z1 - 0.04), (BOOM_X0 + 0.12, y + BOOM_HW + 0.03, BOOM_Z1 - 0.04),
              0.05, seg=8, paint=PAINT_METAL)
        b.box(((UF_X0 + UF_X1) / 2, y, (BOOM_Z1 + UF_Z1) / 2), (UF_X1 - UF_X0, 2 * BOOM_HW, UF_Z1 - BOOM_Z1))
    ya, yb = BOOMS[1] - BOOM_HW, BOOMS[0] + BOOM_HW
    b.box(((UF_X0 + UF_X1) / 2, (ya + yb) / 2, UF_Z1 - 0.06), (UF_X1 - UF_X0, yb - ya, 0.12))
    b.box(((UF_X0 + UF_X1) / 2, (ya + yb) / 2, UF_Z1 - 0.17), (0.06, 0.40, 0.10), PAINT_METAL)        # sheave block
    for y in (-0.08, 0.08):
        yy = (ya + yb) / 2 + y
        b.cyl(((UF_X0 + UF_X1) / 2 - 0.05, yy, UF_Z1 - 0.20), ((UF_X0 + UF_X1) / 2 + 0.05, yy, UF_Z1 - 0.20), 0.05,
              seg=8, paint=PAINT_METAL)


def caps(b):
    """MISSILE: the six round caps over the tube mouths. WeaponHideShowBone hides this sub-object (and HOUSECOLOR03,
    on its child bone) after the salvo until the reload: the caps are gone and the six empty mouths show."""
    for cy, cz in CELLS:
        b.cyl((POD_X1 + 0.002, cy, cz), (POD_X1 + 0.032, cy, cz), CAP_R, seg=16)


def housecolor_parts():
    """Team colour (meshes named HOUSECOLOR*, tinted by the engine), big solid areas as the originals have them:
    HC01 on the chassis = a panel over most of the cab roof, a band along each cab side under the windows and the
    bumper's upper face;
    HC02 on TURRETEL (the mesh keeps the name; EA's HOUSECOLOR02 bone stays empty) = two wide bands round the module
    (over the housings, the pod's top and down both sides) and a strip along the left housing's top: they tilt with it;
    HC03 on its own bone under MISSILE = the caps' rims (hidden with the caps after the salvo)."""
    h1 = Builder("HOUSECOLOR01")
    h1.box(((CAB_X0 + 0.95 + CAB_XF - 0.05) / 2, YT, CAB_Z1 + 0.015),
           (CAB_XF - 0.05 - CAB_X0 - 0.95, 2 * HW - 0.70, 0.03), PAINT_TARP)
    for s in (1, -1):
        h1.box(((CAB_X0 + 0.05 + CAB_XF) / 2, YT + s * (HW + 0.012), 1.86), (CAB_XF - CAB_X0 - 0.10, 0.02, 0.26),
               PAINT_BODY)
    h1.box((X_FRONT + 0.012, YT, 1.06), (0.02, 1.10, 0.12), PAINT_BODY)
    h2 = Builder("HOUSECOLOR02")
    for bx0, bx1 in HC_BANDS:
        xm, lx = (bx0 + bx1) / 2, bx1 - bx0
        h2.box((xm, (POD_Y1 + 0.02 + LLM_Y1) / 2, LLM_Z1 + 0.012), (lx, LLM_Y1 - POD_Y1 - 0.06, 0.024), PAINT_TARP)
        h2.box((xm, (LLM_Y0 + POD_Y0 - 0.02) / 2, LLM_Z1 + 0.012), (lx, POD_Y0 - LLM_Y0 - 0.06, 0.024), PAINT_TARP)
        h2.box((xm, (POD_Y0 + POD_Y1) / 2, POD_Z1 + 0.012), (lx, POD_Y1 - POD_Y0 - 0.04, 0.024), PAINT_TARP)
        for s, y in ((1, LLM_Y1), (-1, LLM_Y0)):
            h2.box((xm, y + s * 0.012, (LLM_Z0 + LLM_Z1) / 2 + 0.05), (lx, 0.024, LLM_Z1 - LLM_Z0 - 0.18), PAINT_BODY)
    sx0, sx1 = HC_BANDS[0][1] + 0.15, HC_BANDS[1][0] - 0.15
    h2.box(((sx0 + sx1) / 2, (LLM_Y1 + POD_Y1) / 2 + 0.03, LLM_Z1 + 0.012), (sx1 - sx0, 0.40, 0.024), PAINT_TARP)
    h3 = Builder("HOUSECOLOR03")
    for cy, cz in CELLS:
        h3.cyl((POD_X1 + 0.002, cy, cz), (POD_X1 + 0.016, cy, cz), CAP_R + 0.014, seg=16, paint=PAINT_BODY)
    return h1, h2, h3


HC_BANDS = [(LLM_X0 + 0.35, LLM_X0 + 1.00), (LLM_X1 - 1.30, LLM_X1 - 0.65)]


# ============================================================================================ checks
def tilting_boxes():
    """What tilts on TURRETEL, as boxes (x0, x1, y0, y1, z0, z1) in the stowed pose: the module (with trunnions,
    lugs and the caps), the booms with their hinge blocks, the U-frame."""
    bx = [(LLM_X0 - 0.12, LLM_X1 + 0.11, LLM_Y0 - 0.05, LLM_Y1 + 0.05, LLM_Z0, LLM_Z1 + 0.06)]
    for y in BOOMS:
        bx.append((BOOM_X0, UF_X1, y - BOOM_HW - 0.03, y + BOOM_HW + 0.03, LLM_Z1, BOOM_Z1 + 0.06))
    bx.append((UF_X0, UF_X1, BOOMS[1] - BOOM_HW, BOOMS[0] + BOOM_HW, LLM_Z1, UF_Z1))
    return bx


def static_boxes():
    """TURRET's parts under the module (turns, never tilts): the cradle and its beams, the turntable's footprint."""
    return [(BASE_X0 - 0.05, BASE_X1 + 0.05, YT - 1.0, YT + 1.0, BASE_Z0, BASE_Z1),
            (TUR.x - 0.92, TUR.x + 0.92, TUR.y - 0.92, TUR.y + 0.92, TT_Z0, TT_Z1)]


def tilt(x, z, deg):
    """A point of the tilting part, pitched up by deg about the hinge (front up)."""
    a = math.radians(deg)
    dx, dz = x - HINGE.x, z - HINGE.z
    return HINGE.x + dx * math.cos(a) - dz * math.sin(a), HINGE.z + dx * math.sin(a) + dz * math.cos(a)


def _pts(bx, n=6):
    """Points on the box's edges (n per edge), enough for the convex tests below."""
    x0, x1, y0, y1, z0, z1 = bx
    out = []
    for i in range(n + 1):
        f = i / n
        for y in (y0, y1):
            out += [(x0 + f * (x1 - x0), y, z0), (x0 + f * (x1 - x0), y, z1), (x0, y, z0 + f * (z1 - z0)),
                    (x1, y, z0 + f * (z1 - z0))]
        for x in (x0, x1):
            for z in (z0, z1):
                out.append((x, y0 + f * (y1 - y0), z))
    return out


def _rect_dist(px, py, x0, x1, y0, y1):
    return math.hypot(max(x0 - px, 0.0, px - x1), max(y0 - py, 0.0, py - y1))


def check_layout():
    """The rockets leave along a tube's axis; the whole module tilts on its rear hinge from 0 to FIRE_PITCH without
    touching the deck, the ground or the turret's cradle and turntable; and in every pitch it can turn full circle
    (TURRET) without touching the cab, the intake, the exhaust or the equipment box."""
    d = min(math.hypot(WPN.y - cy, WPN.z - cz) for cy, cz in CELLS)
    assert d < 1e-6 and POD_X0 < WPN.x < POD_X1, ("WEAPONA01 not on a tube's axis inside the pod", d, WPN.x)
    print(f"WEAPONA01 on tube 1's axis ({d:.4f} m), {POD_X1 - WPN.x:.2f} m behind its mouth; "
          f"hinge -> muzzle bone {WPN.x - HINGE.x:.2f} m; module {LLM_X1 - LLM_X0:.2f} m, hinge "
          f"{HINGE.x - LLM_X0:.2f} m from its rear end")
    # things on the truck the launcher must clear when it turns: (x0, x1, y0, y1, top z)
    obstacles = {"cab": (CAB_X0, X_FRONT, YT - HW - 0.35, YT + HW + 0.35, CAB_Z1 + 0.40),
                 "intake": (CAB_X0 - 0.30, CAB_X0, YT - HW, YT - HW + 0.44, 2.98),
                 "exhaust": (CAB_X0 - 0.23, CAB_X0, YT + HW - 0.31, YT + HW - 0.05, 2.96),
                 "equipment box": (0.15, 0.95, YT + 0.45, YT + 1.16, 1.64)}
    lowest, worst = 9.0, {k: 9.0 for k in obstacles}
    stat = static_boxes()
    for deg in range(0, int(FIRE_PITCH) + 1):
        for bx in tilting_boxes():
            for x, y, z in _pts(bx):
                tx, tz = tilt(x, z, deg)
                lowest = min(lowest, tz)
                for sx0, sx1, sy0, sy1, sz0, sz1 in stat:
                    assert not (sx0 < tx < sx1 and sy0 < y < sy1 and sz0 < tz < sz1 - 0.001), \
                        ("the module hits the turret's cradle or turntable", deg, x, y, z, tx, tz)
                r = math.hypot(tx - TUR.x, y - TUR.y)
                for k, (ox0, ox1, oy0, oy1, top) in obstacles.items():
                    if tz < top:
                        worst[k] = min(worst[k], _rect_dist(TUR.x, TUR.y, ox0, ox1, oy0, oy1) - r)
    for bx in stat:
        for x, y, z in _pts(bx):
            r = math.hypot(x - TUR.x, y - TUR.y)
            for k, (ox0, ox1, oy0, oy1, top) in obstacles.items():
                if z < top:
                    worst[k] = min(worst[k], _rect_dist(TUR.x, TUR.y, ox0, ox1, oy0, oy1) - r)
    assert lowest > DECK_Z + CLEAR_GAP, ("the module reaches the deck", lowest)
    for k, v in worst.items():
        assert v > CLEAR_GAP, (f"the launcher hits the {k} when it turns", v)
    top = max(tilt(x, z, FIRE_PITCH)[1] for bx in tilting_boxes() for x, y, z in _pts(bx))
    print(f"0..{FIRE_PITCH:.0f} deg: lowest point {lowest:.2f} m (deck {DECK_Z}), raised top {top:.2f} m; "
          "turning clearance " + ", ".join(f"{k} {v:.2f} m" for k, v in worst.items()))
    print(f"truck in game units: x {S * X_REAR + ORIGIN.x:.1f} .. {S * X_FRONT + ORIGIN.x:.1f} "
          f"(EA's Tomahawk -12.3 .. 13.9)")


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-himars")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)
    check_layout()
    if args.check:
        return

    # the truck in three meshes on the CHASSIS bone, each small enough for the engine's static shadow slot
    # (volume <= 3960 indices; a mesh over that would be cut into CHASSIS_2... by w3dwrite anyway)
    ch = Builder("CHASSIS")
    chassis_body(ch)
    cb = Builder("CAB")
    cab(cb)
    wh = Builder("WHEELS")
    wheels(wh)
    tu = Builder("TURRET")
    turret_base(tu)
    el = Builder("TURRETEL")
    module(el)
    pd = Builder("MISSILE")
    caps(pd)
    cr = Builder("CRANE")
    crane(cr)
    hcs = housecolor_parts()
    # bake order = himars_paint's OBJ_* ids
    body = [b.to_object(M, cleanup=False) for b in (ch, tu, el, pd) + hcs + (cr, cb, wh)]
    by = {o.name: o for o in body}

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    geo = dict(S=S, pivot=list(ORIGIN), G=0.0, yt=YT, axles=list(AXLES), wheel_r=WHEEL_R, wheel_rin=WHEEL_RIN,
               wheel_y=[WHEEL_Y0, WHEEL_Y1], cab=[CAB_X0, CAB_XF, CAB_X1, CAB_Z0, CAB_Z1], x_front=X_FRONT,
               x_rear=X_REAR, hw=HW, deck_z=DECK_Z, llm=[LLM_X0, LLM_X1, LLM_Z0, LLM_Z1, LLM_Y0, LLM_Y1],
               floor_z=FLOOR_Z, pod=[POD_X0, POD_X1, POD_Z0, POD_Z1, POD_Y0, POD_Y1], cells=CELLS,
               cap_r=CAP_R, hc_bands=HC_BANDS, tur=[TUR.x, TUR.y], booms=BOOMS, boom_hw=BOOM_HW,
               uf=[UF_X0, UF_X1, UF_Z1], hinge=[HINGE.x, HINGE.z])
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

    def truck(t, objs):
        return [dict(object=o, name=n, bone="CHASSIS", kind="body", texture=t + ".tga")
                for n, o in zip(("CHASSIS", "CAB", "WHEELS"), objs)]

    def variant(suffix, groups):
        objs = []
        for n in ("CHASSIS", "CAB", "WHEELS"):
            o = rmlib.copy_object(by[n], n + suffix)
            rmlib.drop_groups(o, groups)
            objs.append(o)
        return objs

    def parts(t, hct, chassis):
        p = truck(t, chassis) + [
             dict(object=by["TURRET"], name="TURRET", bone="TURRET", kind="body", texture=t + ".tga"),
             dict(object=by["TURRETEL"], name="TURRETEL", bone="TURRETEL", kind="body", texture=t + ".tga"),
             dict(object=by["CRANE"], name="CRANE", bone="TURRETEL", kind="body", texture=t + ".tga"),
             dict(object=by["MISSILE"], name="MISSILE", bone="MISSILE", kind="body", texture=t + ".tga")]
        for n, bone in (("HOUSECOLOR01", "HOUSECOLOR01"), ("HOUSECOLOR02", "TURRETEL"), ("HOUSECOLOR03", "HOUSECOLOR03")):
            p.append(dict(object=by[n], name=n, bone=bone, kind="housecolor", texture=hct + ".tga"))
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
                         parts("RM_Himars", "RM_HimarsHC", [by["CHASSIS"], by["CAB"], by["WHEELS"]]))
    report.append(("avtomahawk", n))
    # damaged (REALLYDAMAGED and RUBBLE): same bones in the same places; scorched, the left mirror, a mud flap, the
    # roof lights and a grab rail gone
    ch_d = variant("_D", {1, 6, 11})
    n = rmlib.export_w3d(os.path.join(out_w3d, "avtomahawk_d.w3d"), "AVTOMAHAWK_D", orig["AVTOMAHAWK_D"].pivots,
                         parts("RM_Himars_D", "RM_HimarsHC_D", ch_d))
    report.append(("avtomahawk_d", n))
    # hulk (AmericaVehicleTomahawkHulk): the burnt truck; the launcher is gone (it flies off as D3 and D4)
    ch_h = variant("_H", {1, 2, 3, 5, 9, 10, 11, 12, 13, 14})
    n = rmlib.export_w3d(os.path.join(out_w3d, "avtomahawk_d1.w3d"), "AVTOMAHAWK_D1", orig["AVTOMAHAWK_D1"].pivots,
                         truck("RM_Himars_D1", ch_h))
    report.append(("avtomahawk_d1", n))
    # debris of OCL_AmericaVehicleTomahawkDie: the crane (D2), the turntable with the cradle (D3), the module (D4;
    # without the caps, so the single mesh's shadow volume stays under 3960 indices)
    n = debris(os.path.join(out_w3d, "avtomahawk_d2.w3d"), "AVTOMAHAWK_D2", [by["CRANE"]], DEBRIS_D2, "RM_Himars_D1.tga")
    report.append(("avtomahawk_d2", n))
    n = debris(os.path.join(out_w3d, "avtomahawk_d3.w3d"), "AVTOMAHAWK_D3", [by["TURRET"]],
               DEBRIS_D3, "RM_Himars_D1.tga")
    report.append(("avtomahawk_d3", n))
    n = debris(os.path.join(out_w3d, "avtomahawk_d4.w3d"), "AVTOMAHAWK_D4",
               [by["TURRETEL"], by["HOUSECOLOR02"]], DEBRIS_D4, "RM_Himars_D1.tga")
    report.append(("avtomahawk_d4", n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-himars.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "himars.blend"))


main()
