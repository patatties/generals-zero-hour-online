"""Rough-terrain forklift ("heftruck") for the realism mod: replaces the look of the China Dozer (model NVCONSTDOZ_A for
ChinaVehicleDozer and the Infa_, Nuke_ and Tank_ dozers; EA's nvconstdoz / nvconstdoz_d are unused). Owner's brief:
"the Chinese builder: make it a kind of fork-lift truck", recognisably a real industrial forklift but chunky and
comic like the vanilla Generals art.

    blender -b --factory-startup --python forklift.py -- --orig <dir with nvconstdoz*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvconstdoz_a.w3d, nvconstdoz_ad.w3d (REALLYDAMAGED and RUBBLE), nvconstdoz_d1.w3d (the hulk
ChinaDeadDozerHulk), nvconstdoz_d2.w3d (the fork carriage), _d3 (the right front mudguard), _d4 (the right rear
mudguard): the debris of OCL_ChinaDozerExplode; <out>/Art/Textures/RM_Forklift*.dds, <out>/build-report-forklift.txt
and previews (texture PNGs, bake.npz, forklift.blend) in <out>/preview-forklift. The W3D files keep the original
names and bones (read from --orig at build time and written back unchanged). Visual only: no INI change.

What the China Dozer does with its model (all four templates the same): W3DTankDraw without a turret; TREADSL01 /
TREADSR01 scroll; EXHAUST01 carries the DozerSmokeLight / DozerSmokeHeavy particles; when it builds or repairs
(FIRING_A MOVING PREATTACK_A) the file's own animation NVCONSTDOZ_A.NVCONSTDOZ_A (NVCONSTDOZ_AD in _AD) plays ONCE and
DIRTFX01 drops DozerDirtFall. EA's animation turns ARMS and BUCKET about y over 151 frames at 30 fps; DIRTFX01/02 are
children of BUCKET. HEADLIGHT01 is the night beam. HOUSECOLOR01 is a bone at the chassis origin. TransitionDamageFX
smokes from SMOKE01-05; TREADFX01/02 make dust.

The forklift: a 7-tonne class military rough-terrain forklift (diesel, four big off-road tyres, closed ROPS cab on
the left, engine hood on the right, a heavy cast counterweight at the rear, a two-stage mast at the front with a fork
carriage, load backrest and two forks). ARMS = the mast (it tilts), BUCKET = the fork carriage with the forks (it
rides up and down the mast). Built in metres, x forward, y left, z up, origin on the ground at the model origin
(world = S * metres). Wheelbase 2.80 m, tyres 1.28 m, track 2.00 m, 2.56 m wide over the tyres, cab roof 2.62 m,
mast 3.04 m; 5.0 m long without the forks (6.3 m with them).

S = 5.0 game units per metre: the realism scale rule for ground vehicles, S = 4.57 * (D / 7) ^ -0.3 with D = 5.0 m
(curve 5.05). Bones are kept and the mesh is built around them: the tread bones carry the tyres' tread bands (U runs
round each tyre, a whole number of texture repeats per turn, so the tyres look like they roll when W3DTankDraw
scrolls them; the sidewalls and rims are static, as on the Leonidas); EXHAUST01 (-0.18, -0.21, 3.07 m) is the top of
the exhaust stack beside the cab's right wall; HEADLIGHT01 the beams of the work lights on the cab roof; DIRTFX01/02
(3.38, +-1.71, 0.46 m at rest) fall 1.2 m outboard of the fork tips (EA's bucket was wider), so the "dirt" drops
beside the forks. The work animation is ours (same name, 151 frames, 30 fps; rotation + translation channels on ARMS
and BUCKET): the mast tilts forward and the forks drop to the ground, slide in, then the mast tilts back and the
carriage lifts the load 1.2 m, holds, lowers and returns. FLAG (2.46 m up over the counterweight) carries nothing.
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
import forklift_paint  # noqa: E402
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

S = 5.0                     # game units per metre (see the docstring)
M = Matrix.Scale(S, 4)

NAMES = ("NVCONSTDOZ_A", "NVCONSTDOZ_AD", "NVCONSTDOZ_D1", "NVCONSTDOZ_D2", "NVCONSTDOZ_D3", "NVCONSTDOZ_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["NVCONSTDOZ_A"].pivots}


def bone_m(name):
    return Vector(piv[name]["wt"]) / S


EXH = bone_m("EXHAUST01")           # exhaust stack top (-0.18, -0.21, 3.07)

# face groups (variants drop some; debris keeps some)
G_FENDER = {(1, 1): 1, (1, -1): 2, (-1, 1): 3, (-1, -1): 4}     # (front +1 / rear -1, left +1 / right -1)
G_BEACON, G_MIRROR_L, G_MIRROR_R, G_LIGHTS, G_INTAKE, G_STEP, G_HAZ = 5, 6, 7, 8, 9, 10, 11
G_TILT_L, G_TILT_R = 20, 21
G_WHEEL = {(1, 1): 30, (1, -1): 31, (-1, 1): 32, (-1, -1): 33}
G_FORK_L, G_FORK_R, G_BACKREST = 40, 41, 42

# ============================================================================================ dimensions (metres)
R_TYRE = 0.64               # 17.5-25 class off-road tyre (1.28 m)
R_SIDE = 0.585              # where the sidewall meets the tread band
R_RIM = 0.37
X_FRONT, X_REAR = 0.95, -1.85       # axles (wheelbase 2.80)
WZ = R_TYRE                          # axle height
TY0, TY1 = 0.72, 1.28                # tyre faces |y| (track 2.00 m, 0.56 m wide)
TYRE_REPEATS = 5                     # tread texture repeats per turn (U)
SEG = 20                             # tyre segments

FRAME_Y = 0.64              # main frame half width (between the tyres)
FRAME_Z0, DECK = 0.36, 1.05
FRAME_X0, FRAME_X1 = -2.00, 1.50

# counterweight (rear, full width), side profile (x, z)
CW_Y = 1.26
CW_PROF = [(-1.92, 0.44), (-2.78, 0.44), (-2.98, 0.68), (-2.98, 1.56), (-2.84, 1.80), (-1.92, 1.80)]
CW_X1 = -2.58               # the full-width part: behind the rear tyres (x < CW_X1) and over them (z > CW_Z_UP)
CW_Z_UP = 1.46

# engine hood (right), cab (left)
HOOD_X0, HOOD_X1, HOOD_Y0, HOOD_Y1, HOOD_Z = -1.92, 0.58, -0.10, -1.22, 1.80
CAB_X0, CAB_X1, CAB_YR, CAB_YL, CAB_Z1 = 0.56, -0.82, -0.02, 1.22, 2.55
CAB_ROOF = CAB_Z1 + 0.07
LAMPS = [(0.55, 0.24, CAB_ROOF + 0.10), (0.55, 0.96, CAB_ROOF + 0.10)]     # work lights on the roof's front edge

# mast (ARMS) and carriage (BUCKET)
MAST_X = 1.62                # outer rails' centre
MAST_Y = 0.50
MAST_Z0, MAST_Z1 = 0.28, 3.04
MAST_PIVOT = Vector((1.56, 0.0, 0.52))       # tilt pins at the mast foot
TILT_BASE = Vector((0.96, 0.0, 1.12))        # tilt cylinder barrel mounts on the frame (y +-TILT_Y)
TILT_PIN = Vector((1.55, 0.0, 1.50))         # rod eyes on the outer rails
TILT_Y = 0.62
CAR_X = 1.76                 # carriage plates' centre (in front of the rails)
CAR_Y = 0.80
FORK_Y = 0.45
FORK_X0, FORK_X1 = 1.82, 3.32
FORK_Z0 = 0.12               # fork underside at rest (carried just off the ground)


# ============================================================================================ helpers
def arc_prism(b, xc, zc, r0, r1, a0, a1, y0, y1, n=10, paint=PAINT_BODY):
    """A curved plate (mudguard): the annulus sector r0..r1, angles a0..a1 (degrees, 0 = +x, 90 = up) in the x-z plane
    around (xc, zc), extruded from y0 to y1."""
    outer = [(xc + r1 * math.cos(math.radians(a0 + (a1 - a0) * k / n)), zc + r1 * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
             for k in range(n + 1)]
    inner = [(xc + r0 * math.cos(math.radians(a1 - (a1 - a0) * k / n)), zc + r0 * math.sin(math.radians(a1 - (a1 - a0) * k / n)))
             for k in range(n + 1)]
    b.prism_y(outer + inner, y0, y1, paint)


def yy(s, a, c):
    return tuple(sorted((s * a, s * c)))


# ============================================================================================ body
def body(b):
    """Frame, counterweight, engine hood, mudguards, axles, steps, lights, the hydraulic tank, exhaust stack."""
    # main frame between the tyres; nose plate between the front tyres (the mast's foot brackets bolt onto it)
    b.prism_y([(FRAME_X0, FRAME_Z0 + 0.10), (FRAME_X0 + 0.15, FRAME_Z0), (FRAME_X1 - 0.12, FRAME_Z0),
               (FRAME_X1, FRAME_Z0 + 0.14), (FRAME_X1, DECK - 0.05), (FRAME_X0, DECK - 0.05)], -FRAME_Y, FRAME_Y)
    # deck plate over the frame, a little wider (the cab and hood stand on it)
    b.box(((FRAME_X0 + 0.58) / 2, 0.0, DECK - 0.04), (0.58 - FRAME_X0, 2.46, 0.08))
    # axles (visible between the tyres)
    for x in (X_FRONT, X_REAR):
        b.cyl((x, -TY0 - 0.02, WZ), (x, TY0 + 0.02, WZ), 0.11, seg=10, paint=PAINT_METAL)
        b.box((x, 0.0, WZ + 0.02), (0.36, 0.70, 0.30))           # differential housing
    # counterweight: a heavy cast block behind the rear tyres (full width), over them (full width, above the
    # mudguards) and between them (frame width); the tow pin housing, tail lights, lifting eyes
    b.prism_y(CW_PROF, -FRAME_Y, FRAME_Y)
    b.prism_y([(CW_X1, CW_PROF[1][1]), (CW_PROF[2][0], CW_PROF[2][1]), (CW_PROF[3][0], CW_PROF[3][1]),
               (CW_PROF[4][0], CW_PROF[4][1]), (CW_X1, CW_PROF[5][1])], -CW_Y, CW_Y)
    b.prism_y([(CW_PROF[0][0], CW_Z_UP), (CW_X1 + 0.02, CW_Z_UP), (CW_X1 + 0.02, CW_PROF[5][1]),
               (CW_PROF[5][0], CW_PROF[5][1])], -CW_Y, CW_Y)
    b.box((-3.02, 0.0, 0.66), (0.14, 0.50, 0.26), PAINT_METAL)     # tow pin housing
    b.cyl((-3.06, 0.0, 0.58), (-3.06, 0.0, 0.84), 0.05, seg=8, paint=PAINT_METAL)
    for s in (1, -1):
        b.box((-2.985, s * 0.98, 1.42), (0.03, 0.22, 0.12), PAINT_LIGHT)
        b.box((-2.975, s * 0.98, 1.42), (0.025, 0.28, 0.18))
        b.cyl((-2.40, s * 0.90, 1.80), (-2.40, s * 0.90, 1.92), 0.07, seg=8, paint=PAINT_METAL)   # lifting eye
    # engine hood (right): chamfered box, side grille, the air pre-cleaner and the exhaust stack
    def hring(x, z1=HOOD_Z):
        return [(x, HOOD_Y0, DECK), (x, HOOD_Y1, DECK), (x, HOOD_Y1, z1 - 0.18), (x, HOOD_Y1 + 0.14, z1), (x, HOOD_Y0, z1)]
    b.loft([hring(HOOD_X0), hring(HOOD_X1 - 0.12), hring(HOOD_X1, HOOD_Z - 0.10)])
    b.box((-0.80, HOOD_Y1 - 0.012, 1.42), (1.30, 0.03, 0.34), PAINT_GRILLE)
    b.box((-0.80, HOOD_Y1 - 0.004, 1.42), (1.42, 0.02, 0.44))             # grille frame
    b.group = G_INTAKE
    b.cyl((-1.35, -0.85, HOOD_Z), (-1.35, -0.85, HOOD_Z + 0.36), 0.10, seg=10, paint=PAINT_METAL)
    b.cyl((-1.35, -0.85, HOOD_Z + 0.36), (-1.35, -0.85, HOOD_Z + 0.48), 0.14, seg=10)
    b.group = 0
    ex, ey = EXH.x, EXH.y
    b.cyl((ex, ey, HOOD_Z), (ex, ey, EXH.z - 0.04), 0.065, seg=10, paint=PAINT_METAL)
    b.cyl((ex, ey, 2.05), (ex, ey, 2.75), 0.095, seg=10)                  # heat shield
    b.box((ex - 0.02, ey, EXH.z - 0.02), (0.20, 0.17, 0.025), PAINT_METAL, rot_y=0.4)   # rain cap
    for zc in (2.20, 2.65):
        b.box((ex, (ey + CAB_YR) / 2 + 0.01, zc), (0.07, abs(ey - CAB_YR) + 0.01, 0.06), PAINT_METAL)
    # hydraulic tank and fuel tank behind the cab (left), the filler caps
    b.box((-1.37, 0.60, DECK + 0.30), (1.06, 1.20, 0.60))
    for x in (-1.10, -1.62):
        b.cyl((x, 0.95, DECK + 0.60), (x, 0.95, DECK + 0.66), 0.08, seg=8, paint=PAINT_METAL)
    # mudguards over the four tyres (chunky, with a flat top), the front ones carry the driving lights
    for (f, s), g in G_FENDER.items():
        b.group = g
        x = X_FRONT if f > 0 else X_REAR
        y0, y1 = yy(s, TY0 - 0.04, TY1 + 0.06)
        a1 = 165 if f > 0 else 108          # the rear ones end under the counterweight
        arc_prism(b, x, WZ, R_TYRE + 0.06, R_TYRE + 0.13, 15, a1, y0, y1)
        b.box((x, s * (TY0 - 0.06), WZ + 0.55), (0.30, 0.06, 0.40))      # bracket to the frame
        if f > 0:
            b.box((x + 0.42, s * 1.05, WZ + 0.66), (0.16, 0.22, 0.14))
            b.box((x + 0.505, s * 1.05, WZ + 0.66), (0.012, 0.16, 0.09), PAINT_LIGHT)
        b.group = 0
    # steps up to the cab door (left)
    b.group = G_STEP
    for k, z in enumerate((0.42, 0.74)):
        b.box((-0.30, 1.30 + 0.02 * k, z), (0.44, 0.20, 0.04), PAINT_GRILLE)
    for x in (-0.50, -0.10):
        b.box((x, 1.31, 0.62), (0.04, 0.18, 0.52), PAINT_METAL)
    b.group = 0
    # mast foot brackets and tilt-cylinder barrels (the rods are on ARMS)
    for s in (1, -1):
        b.box((MAST_PIVOT.x - 0.08, s * MAST_Y, MAST_PIVOT.z), (0.26, 0.20, 0.30), PAINT_METAL)
        lo, hi = yy(s, MAST_Y - 0.14, MAST_Y + 0.14)
        b.cyl((MAST_PIVOT.x, lo, MAST_PIVOT.z), (MAST_PIVOT.x, hi, MAST_PIVOT.z), 0.06, seg=8, paint=PAINT_METAL)
        p0 = Vector((TILT_BASE.x, s * TILT_Y, TILT_BASE.z))
        d = (Vector((TILT_PIN.x, s * TILT_Y, TILT_PIN.z)) - p0).normalized()
        b.box((TILT_BASE.x - 0.05, s * TILT_Y, TILT_BASE.z - 0.06), (0.18, 0.14, 0.14), PAINT_METAL)
        b.cyl(p0, p0 + d * 0.38, 0.075, seg=10)


def cab(b):
    """The closed ROPS cab on the left: glass all round in heavy frames, a roof with overhang, the door, work lights,
    the beacon, mirrors, a whip antenna."""
    bot = [(CAB_X1, CAB_YR), (CAB_X0, CAB_YR), (CAB_X0, CAB_YL), (CAB_X1, CAB_YL)]
    top = [(CAB_X1 + 0.03, CAB_YR + 0.03), (CAB_X0 - 0.06, CAB_YR + 0.03), (CAB_X0 - 0.06, CAB_YL - 0.03),
           (CAB_X1 + 0.03, CAB_YL - 0.03)]
    b.plan_z(bot, DECK - 0.01, top, CAB_Z1)
    yc = (CAB_YR + CAB_YL) / 2
    b.box(((CAB_X0 + CAB_X1) / 2 + 0.03, yc, CAB_Z1 + 0.035), (CAB_X0 - CAB_X1 + 0.18, CAB_YL - CAB_YR + 0.14, 0.07))
    lean_f = 0.06 / (CAB_Z1 - DECK)

    def xf(z):
        return CAB_X0 - lean_f * (z - DECK)
    # front: a big upper pane and a lower pane, rubber-edged
    for z0, z1 in ((1.62, 2.43), (1.14, 1.48)):
        zc = (z0 + z1) / 2
        ang = math.atan(lean_f)
        b.box((xf(zc) + 0.012, yc, zc), (0.03, 1.04, z1 - z0 + 0.06), PAINT_BLACK, rot_y=-ang)
        b.box((xf(zc) + 0.025, yc, zc), (0.02, 0.96, z1 - z0), PAINT_GLASS, rot_y=-ang)
    # sides: the door window (left), the window over the hood (right); rear window
    for s, yw, x0, x1, z0 in ((1, CAB_YL, -0.62, 0.38, 1.62), (-1, CAB_YR, -0.62, 0.38, 1.90)):
        xc, zc = (x0 + x1) / 2, (z0 + 2.43) / 2
        b.box((xc, yw + s * 0.006, zc), (x1 - x0 + 0.06, 0.03, 2.43 - z0 + 0.06), PAINT_BLACK)
        b.box((xc, yw + s * 0.019, zc), (x1 - x0, 0.02, 2.43 - z0), PAINT_GLASS)
    b.box((CAB_X1 - 0.006, yc, 2.10), (0.03, 0.98, 0.72), PAINT_BLACK)
    b.box((CAB_X1 - 0.019, yc, 2.10), (0.02, 0.90, 0.64), PAINT_GLASS)
    # door handle and hinges, grab handle beside the door
    b.box((0.30, CAB_YL + 0.03, 1.55), (0.12, 0.04, 0.04), PAINT_METAL)
    for z in (1.30, 2.20):
        b.box((-0.66, CAB_YL + 0.03, z), (0.08, 0.05, 0.12), PAINT_METAL)
    b.tube([(0.50, CAB_YL + 0.02, 1.30), (0.50, CAB_YL + 0.08, 1.35), (0.50, CAB_YL + 0.08, 2.10),
            (0.50, CAB_YL + 0.02, 2.15)], 0.022)
    # roof: work-light bar, beacon, antenna
    b.group = G_LIGHTS
    b.box((0.50, 0.60, CAB_ROOF + 0.02), (0.08, 1.00, 0.05), PAINT_METAL)
    for lx, ly, lz in LAMPS:
        b.box((lx - 0.04, ly, lz), (0.14, 0.26, 0.16))
        b.box((lx + 0.035, ly, lz), (0.012, 0.21, 0.11), PAINT_LIGHT)
    b.group = G_BEACON
    b.cyl((-0.55, 0.96, CAB_ROOF), (-0.55, 0.96, CAB_ROOF + 0.05), 0.11, seg=12, paint=PAINT_METAL)
    b.cyl((-0.55, 0.96, CAB_ROOF + 0.05), (-0.55, 0.96, CAB_ROOF + 0.21), 0.085, 0.07, seg=12)
    b.group = 0
    b.cyl((-0.70, 0.10, CAB_ROOF), (-0.70, 0.10, CAB_ROOF + 0.07), 0.04, seg=6, paint=PAINT_BLACK)
    b.cyl((-0.70, 0.10, CAB_ROOF + 0.07), (-0.80, 0.10, CAB_ROOF + 1.10), 0.014, 0.007, seg=4, paint=PAINT_BLACK)
    # mirrors on arms off the cab's front corners
    for s, g, ycab in ((1, G_MIRROR_L, CAB_YL), (-1, G_MIRROR_R, CAB_YR)):
        b.group = g
        out = ycab + s * 0.32 if s > 0 else HOOD_Y1 - 0.18
        b.tube([(CAB_X0 - 0.02, ycab, 2.28), (CAB_X0 + 0.10, out, 2.30)], 0.02)
        b.box((CAB_X0 + 0.10, out, 2.20), (0.04, 0.16, 0.24), PAINT_BLACK)
        b.box((CAB_X0 + 0.085, out, 2.20), (0.012, 0.12, 0.19), PAINT_GLASS)
    b.group = 0


# ============================================================================================ tyres
def tyres(b):
    """Static wheels: the rubber sidewalls (closed annulus inside the tread band) and the rims with hub and nut circle."""
    for (f, s), g in G_WHEEL.items():
        b.group = g
        x = X_FRONT if f > 0 else X_REAR
        y0, y1 = yy(s, TY0 + 0.02, TY1 - 0.02)
        b.ring_tube((x, WZ), R_RIM - 0.01, R_SIDE + 0.01, y0, y1, seg=SEG, paint=PAINT_RUBBER)
        ra, rb = yy(s, TY0 + 0.08, TY1 - 0.08)
        b.cyl((x, ra, WZ), (x, rb, WZ), R_RIM, seg=SEG)                  # rim (painted)
        b.cyl((x, s * (TY1 - 0.08), WZ), (x, s * (TY1 - 0.02), WZ), 0.16, seg=12, paint=PAINT_METAL)   # hub
        b.cyl((x, s * (TY1 - 0.02), WZ), (x, s * (TY1 + 0.01), WZ), 0.08, seg=8, paint=PAINT_METAL)
    b.group = 0


def tyre_band(name, s):
    """TREADSL01 / TREADSR01: the tread bands of the two tyres of one side, U around the tyre (TYRE_REPEATS texture
    repeats per turn), V across the tread. A closed ring with a rounded shoulder section."""
    b = Builder(name)
    prof = [(R_SIDE, TY1 + 0.005), (R_TYRE - 0.02, TY1), (R_TYRE, TY1 - 0.05), (R_TYRE, TY0 + 0.05),
            (R_TYRE - 0.02, TY0), (R_SIDE, TY0 - 0.005)]
    vs = (0.0, 0.06, 0.12, 0.88, 0.94, 1.0)
    for x in (X_FRONT, X_REAR):
        rings = [[(x + r * math.cos(2 * math.pi * i / SEG), s * ya, WZ + r * math.sin(2 * math.pi * i / SEG))
                  for i in range(SEG)] for r, ya in prof]
        n = len(prof)
        for k in range(n):
            k2 = (k + 1) % n
            v0, v1 = vs[k], (vs[k2] if k2 else 0.0)
            for i in range(SEG):
                j = (i + 1) % SEG
                u0 = TYRE_REPEATS * (SEG - i) / SEG
                u1 = TYRE_REPEATS * (SEG - i - 1) / SEG
                b.poly([rings[k][i], rings[k][j], rings[k2][j], rings[k2][i]], PAINT_RUBBER,
                       [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    return b


# ============================================================================================ mast and carriage
def mast():
    """ARMS: the two-stage mast (outer and inner channel rails, cross members, the lift cylinder and chains, the
    chain sheaves) and the tilt-cylinder rods."""
    b = Builder("ARMS")
    for s in (1, -1):
        b.box((MAST_X, s * MAST_Y, (MAST_Z0 + MAST_Z1) / 2), (0.14, 0.13, MAST_Z1 - MAST_Z0))          # outer rail
        b.box((MAST_X + 0.02, s * (MAST_Y - 0.12), (MAST_Z0 + 0.06 + MAST_Z1 - 0.04) / 2),
              (0.11, 0.10, MAST_Z1 - MAST_Z0 - 0.10))                                                   # inner rail
        b.box((MAST_X + 0.085, s * MAST_Y, (MAST_Z0 + MAST_Z1) / 2), (0.03, 0.06, MAST_Z1 - MAST_Z0 - 0.2),
              PAINT_METAL)                                                                              # roller track
        lo, hi = yy(s, MAST_Y - 0.10, MAST_Y + 0.10)
        b.cyl((MAST_PIVOT.x, lo, MAST_PIVOT.z), (MAST_PIVOT.x, hi, MAST_PIVOT.z), 0.10, seg=10)         # foot eye
    b.box((MAST_X - 0.01, 0.0, MAST_Z1 - 0.07), (0.17, 2 * MAST_Y + 0.13, 0.14))                         # top beam
    b.box((MAST_X - 0.02, 0.0, 1.78), (0.12, 2 * MAST_Y, 0.10))
    b.box((MAST_X - 0.02, 0.0, MAST_Z0 + 0.10), (0.14, 2 * MAST_Y, 0.16))
    # free-lift cylinder in the middle, its crosshead and sheaves, the chains down to the carriage
    b.cyl((MAST_X - 0.09, 0.0, MAST_Z0 + 0.15), (MAST_X - 0.09, 0.0, 2.55), 0.085, seg=12)
    b.cyl((MAST_X - 0.09, 0.0, 2.55), (MAST_X - 0.09, 0.0, MAST_Z1 - 0.15), 0.05, seg=10, paint=PAINT_METAL)
    b.box((MAST_X - 0.04, 0.0, MAST_Z1 - 0.18), (0.14, 0.56, 0.08), PAINT_METAL)
    for s in (1, -1):
        b.cyl((MAST_X + 0.02, s * 0.18, MAST_Z1 - 0.10), (MAST_X + 0.02, s * 0.30, MAST_Z1 - 0.10), 0.09, seg=10,
              paint=PAINT_METAL)
        b.box((MAST_X + 0.10, s * 0.24, 2.10), (0.03, 0.06, 1.70), PAINT_BLACK)                       # chain
    # tilt-cylinder rods (the barrels are on the frame)
    for s, g in ((1, G_TILT_L), (-1, G_TILT_R)):
        b.group = g
        p0 = Vector((TILT_BASE.x, s * TILT_Y, TILT_BASE.z))
        p1 = Vector((TILT_PIN.x, s * TILT_Y, TILT_PIN.z))
        d = (p1 - p0).normalized()
        b.cyl(p0 + d * 0.30, p1, 0.04, seg=8, paint=PAINT_METAL)
        lo, hi = yy(s, TILT_Y - 0.08, TILT_Y + 0.08)
        b.cyl((p1.x, lo, p1.z), (p1.x, hi, p1.z), 0.055, seg=8)
        b.box(((p1.x + MAST_X) / 2, s * (TILT_Y + MAST_Y) / 2, p1.z), (0.12, TILT_Y - MAST_Y + 0.06, 0.10))
    b.group = 0
    return b


def carriage():
    """BUCKET: the fork carriage (two fork bars between side plates), the load backrest, the two forks."""
    b = Builder("BUCKET")
    for z in (0.30, 0.72):
        b.box((CAR_X, 0.0, z), (0.08, 2 * CAR_Y, 0.16))                 # fork bars
    for s in (1, -1):
        b.box((CAR_X - 0.04, s * (CAR_Y - 0.04), 0.52), (0.10, 0.06, 0.62))   # side plates
        b.box((CAR_X - 0.10, s * 0.38, 0.52), (0.06, 0.10, 0.40), PAINT_METAL)   # rollers' housings
    b.group = G_BACKREST
    for s in (1, -1):
        b.box((CAR_X, s * (CAR_Y - 0.03), 1.22), (0.06, 0.06, 0.84))     # backrest posts
    b.box((CAR_X, 0.0, 1.62), (0.07, 2 * CAR_Y, 0.08))                   # top rail (team colour board on it)
    b.box((CAR_X, 0.0, 1.20), (0.05, 2 * CAR_Y - 0.06, 0.05))
    for k in range(-3, 4):
        b.box((CAR_X, 0.20 * k, 1.21), (0.04, 0.035, 0.78))
    b.group = 0
    for s, g in ((1, G_FORK_L), (-1, G_FORK_R)):
        b.group = g
        y = s * FORK_Y
        b.box((FORK_X0 - 0.02, y, 0.55), (0.07, 0.15, 0.86))             # shank (hangs on the bars)
        b.box((FORK_X0 - 0.07, y, 0.73), (0.06, 0.15, 0.10))             # hook
        b.prism_y([(FORK_X0 - 0.055, FORK_Z0), (FORK_X1 - 0.18, FORK_Z0), (FORK_X1, FORK_Z0 + 0.015),
                   (FORK_X1, FORK_Z0 + 0.035), (FORK_X1 - 0.30, FORK_Z0 + 0.075), (FORK_X0 + 0.10, FORK_Z0 + 0.075),
                   (FORK_X0 + 0.015, FORK_Z0 + 0.16), (FORK_X0 - 0.055, FORK_Z0 + 0.16)], y - 0.075, y + 0.075)
    b.group = 0
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour, big and solid. HOUSECOLOR01 (its bone at the chassis origin): a band along both body sides (the
    cab's lower side on the left, the hood side on the right), the counterweight's sides and a panel on the cab roof.
    HOUSECOLOR02 (our own, on the BUCKET bone, so it rides with the forks): a board on the backrest's top rail."""
    hc01 = Builder("HOUSECOLOR01")
    z0, z1 = DECK + 0.07, DECK + 0.33
    style.hc_board(hc01, CAB_X1 + 0.05, CAB_X0 - 0.05, z0, z1, CAB_YL, t=0.014, side=(1,))
    style.hc_board(hc01, HOOD_X0 + 0.05, -1.55, z0, z1, -HOOD_Y1, t=0.014, side=(-1,))
    style.hc_board(hc01, -0.05, HOOD_X1 - 0.06, z0, z1, -HOOD_Y1, t=0.014, side=(-1,))
    style.hc_board(hc01, -2.90, -1.98, 1.50, 1.74, CW_Y, t=0.014)
    hc01.box((-0.12, (CAB_YR + CAB_YL) / 2, CAB_ROOF + 0.008), (0.90, 0.90, 0.016), PAINT_TARP)
    hc02 = Builder("HOUSECOLOR02")
    hc02.box((CAR_X + 0.045, 0.0, 1.55), (0.016, 2 * CAR_Y - 0.10, 0.22))
    return hc01, hc02


# ============================================================================================ night beams
w3dwrite.KINDS.setdefault("beam", (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\xff\xff\xff\x00",
                                   b"\xff\xff\xff\x00", 0.0, "", bytes.fromhex("03000005020100020100000200000002")))


def beams():
    """HEADLIGHT01: four planes through each work light's axis, fanning to the ground ahead (game units)."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for lx, ly, lz in LAMPS:
        o = Vector((lx + 0.04, ly, lz)) * S
        far = Vector((lx + 7.0, ly + (ly - 0.60) * 0.6, 0.0)) * S
        ax = (far - o).normalized()
        side = ax.cross(Vector((0, 0, 1))).normalized()
        up = side.cross(ax).normalized()
        for k in range(4):
            a = math.pi * k / 4
            e = side * math.cos(a) + up * math.sin(a)
            pts = [o - e * 0.16 * S, far - e * 1.6 * S, far + e * 1.6 * S, o + e * 0.16 * S]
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


# mast tilt about the foot pins (degrees, positive: the mast's top leans forward) and the carriage's lift along the
# mast (metres, in the mast's bind frame): forks down to the ground and in, tilt back, lift the load, hold, lower,
# return. (Frame 0 and 150 are the rest pose: the animation plays ONCE and the model then shows its bind pose.)
TILT_KEYS = [(0, 0.0), (16, 4.0), (40, 4.0), (60, -6.0), (112, -6.0), (138, 0.0), (150, 0.0)]
LIFT_KEYS = [(0, 0.0), (16, -0.11), (40, -0.11), (92, 1.20), (112, 1.20), (140, 0.0), (150, 0.0)]


def rot_about(c, deg):
    """Model-space (game units) rotation about the y-parallel axis through c (metres); positive: the top goes forward."""
    cg = c * S
    return Matrix.Translation(cg) @ Matrix.Rotation(math.radians(deg), 4, "Y") @ Matrix.Translation(-cg)


def bind_world(p):
    q = p["wq"]
    return Matrix.Translation(p["wt"]) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()


def append_work(path, name, pivots):
    """The work animation: channels on ARMS and BUCKET over all 151 frames, x/y/z translation (types 0/1/2) and the
    quaternion (type 6). Each is the bone's local delta D: the engine composes parent * base * T(t) * R(q), so for
    the mast D = Wa^-1 * A * Wa (A = the tilt in model space) and for the carriage (a child of ARMS, which already
    carries A) D = Wb^-1 * L * Wb (L = the lift along the mast in the bind pose)."""
    names = [p["name"].upper() for p in pivots]

    def chunk(cid, payload, cont=False):
        return struct.pack("<II", cid, len(payload) | (0x80000000 if cont else 0)) + payload
    nm = name.encode("latin-1")[:15]
    nm += b"\0" * (16 - len(nm))
    body = chunk(0x201, struct.pack("<I", 0x40001) + nm + nm + struct.pack("<II", FRAMES, FPS))
    motion = {"ARMS": lambda f: rot_about(MAST_PIVOT, _keys(f, TILT_KEYS)),
              "BUCKET": lambda f: Matrix.Translation((0.0, 0.0, _keys(f, LIFT_KEYS) * S))}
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
        for k in ("attr", "shadow"):
            if k in p:
                md[k] = p[k]
        meshes.append(md)
    return w3dwrite.write(path, name, pivots, meshes)


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-forklift")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    body(ch)
    cab(ch)
    wh = Builder("WHEELS")
    tyres(wh)
    hc01, hc02 = housecolor_parts()
    # bake order = forklift_paint's OBJ_* ids
    builders = (ch, wh, mast(), carriage(), hc01, hc02)
    parts_obj = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tyre_band("TREADSL01", 1).to_object(M), tyre_band("TREADSR01", -1).to_object(M)]

    rmlib.atlas_unwrap(parts_obj)
    maps = rmlib.bake(parts_obj, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, deck=DECK, frame_y=FRAME_Y,
               axles=[X_FRONT, X_REAR], wz=WZ, r_tyre=R_TYRE, r_rim=R_RIM, ty=[TY0, TY1],
               cw_y=CW_Y, cw_prof=CW_PROF, hood=[HOOD_X0, HOOD_X1, HOOD_Y0, HOOD_Y1, HOOD_Z],
               cab=[CAB_X0, CAB_X1, CAB_YR, CAB_YL, CAB_Z1, CAB_ROOF], mast=[MAST_X, MAST_Y, MAST_Z0, MAST_Z1],
               car=[CAR_X, CAR_Y], fork=[FORK_Y, FORK_X0, FORK_X1, FORK_Z0], exh=list(EXH),
               groups=dict(beacon=G_BEACON, backrest=G_BACKREST, forks=[G_FORK_L, G_FORK_R],
                           fenders=list(G_FENDER.values()), wheels=list(G_WHEEL.values())),
               hits={"damaged": [[-0.55, 0.96, 2.70, 0.45], [-2.6, -0.9, 1.6, 0.5]],
                     "hulk": [[0.0, 0.6, 2.0, 1.0], [-1.0, -0.7, 1.6, 0.9], [-2.5, 0.0, 1.4, 0.8]]})
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Forklift": forklift_paint.paint(maps, geo, "new")[0],
        "RM_Forklift_D": forklift_paint.paint(maps, geo, "damaged")[0],
        "RM_Forklift_D1": forklift_paint.paint(maps, geo, "hulk")[0],
        "RM_ForkliftHC": forklift_paint.paint(maps, geo, "hc")[0],
        "RM_ForkliftHC_D": forklift_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_ForkliftTyre": forklift_paint.tyre_texture(),
        "RM_ForkliftTyre_D": forklift_paint.tyre_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(parts_obj + treads, 35.0)
    by = {o.name: o for o in parts_obj + treads}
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

    def parts(t, chassis, wheels, arms, hc01_o):
        body_t, hc_t, tyre_t = t
        return [part(chassis, "CHASSIS", "CHASSIS", "body", body_t),
                part(wheels, "WHEELS", "CHASSIS", "body", body_t),
                part(arms, "ARMS", "ARMS", "body", body_t),
                part(by["BUCKET"], "BUCKET", "BUCKET", "body", body_t),
                part(hc01_o, "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_t),
                part(by["HOUSECOLOR02"], "HOUSECOLOR02", "BUCKET", "housecolor", hc_t),
                part(by["TREADSL01"], "TREADSL01", "TREADSL01", "tread", tyre_t),
                part(by["TREADSR01"], "TREADSR01", "TREADSR01", "tread", tyre_t),
                dict(mesh=beam_md, name="HEADLIGHT01", bone="HEADLIGHT01", kind="beam", texture="Lightbeam.tga",
                     attr=0x2000, shadow=False)]

    report = []

    def export(fname, model, plist, anim=False):
        path = os.path.join(out_w3d, fname + ".w3d")
        write_model(path, model, orig[model].pivots, plist)
        if anim:
            append_work(path, model, orig[model].pivots)
        report.append((fname, sum(len(rmlib.mesh_data(p["object"], p.get("transform"))["tris"])
                                  for p in plist if "object" in p)))

    # intact
    export("nvconstdoz_a", "NVCONSTDOZ_A",
           parts(("RM_Forklift", "RM_ForkliftHC", "RM_ForkliftTyre"), by["CHASSIS"], by["WHEELS"], by["ARMS"],
                 by["HOUSECOLOR01"]), anim=True)

    # damaged (REALLYDAMAGED and RUBBLE): scorched, the beacon, the left mirror, the work lights and the air intake gone
    lost = {G_BEACON, G_MIRROR_L, G_LIGHTS, G_INTAKE}
    export("nvconstdoz_ad", "NVCONSTDOZ_AD",
           parts(("RM_Forklift_D", "RM_ForkliftHC_D", "RM_ForkliftTyre_D"), copy("CHASSIS", "CHASSIS_D", drop=lost),
                 by["WHEELS"], by["ARMS"], by["HOUSECOLOR01"]), anim=True)

    # hulk (ChinaDeadDozerHulk: created 6.62 units behind the dozer's origin, its CHASSIS bone at its own origin, so
    # our model moves 6.62 forward). The carriage (_D2) and the right mudguards (_D3, _D4) are gone, the mast has
    # slumped forward on its pins with the right tilt rod broken, the cab's fittings are shot away; burnt out; the
    # tyre treads are static meshes; the team-colour boards are burnt plain paint.
    sh = Matrix.Translation((-piv["CHASSIS"]["wt"][0], 0.0, 0.0))
    lost_h = {G_BEACON, G_MIRROR_L, G_MIRROR_R, G_LIGHTS, G_INTAKE, G_FENDER[(1, -1)], G_FENDER[(-1, -1)]}
    hulk = [part(copy("CHASSIS", "CHASSIS_H", drop=lost_h), "CHASSIS", "CHASSIS", "body", "RM_Forklift_D1", sh),
            part(by["WHEELS"], "WHEELS", "CHASSIS", "body", "RM_Forklift_D1", sh),
            part(copy("ARMS", "ARMS_H", drop={G_TILT_R}), "ARMS", "CHASSIS", "body", "RM_Forklift_D1",
                 sh @ rot_about(MAST_PIVOT, 14.0)),
            part(copy("TREADSL01", "TYREL_H"), "TYRESL", "CHASSIS", "body", "RM_ForkliftTyre_D", sh),
            part(copy("TREADSR01", "TYRER_H"), "TYRESR", "CHASSIS", "body", "RM_ForkliftTyre_D", sh),
            part(copy("HOUSECOLOR01", "HC01_H"), "BOARDS", "CHASSIS", "body", "RM_Forklift_D1", sh)]
    export("nvconstdoz_d1", "NVCONSTDOZ_D1", hulk)

    # debris (OCL_ChinaDozerExplode): each piece starts where it was on the forklift (its file origin = the OCL offset)
    def at(x, y, z):
        return Matrix.Translation((-x, -y, -z))
    export("nvconstdoz_d2", "NVCONSTDOZ_D2",
           [part(by["BUCKET"], "BUCKET", "BUCKET", "body", "RM_Forklift_D1", at(8.93, 0.0, 4.13)),
            part(by["HOUSECOLOR02"], "BOARDS", "BUCKET", "body", "RM_Forklift_D1", at(8.93, 0.0, 4.13))])
    export("nvconstdoz_d3", "NVCONSTDOZ_D3",
           [part(copy("CHASSIS", "FENDER_FR", keep={G_FENDER[(1, -1)]}), "CHASSIS", "ARMS", "body", "RM_Forklift_D1",
                 at(5.224, -3.613, 10.611))])
    export("nvconstdoz_d4", "NVCONSTDOZ_D4",
           [part(copy("CHASSIS", "FENDER_RR", keep={G_FENDER[(-1, -1)]}), "CHASSIS", "CHASSIS", "body",
                 "RM_Forklift_D1", at(-2.588, -9.683, 3.87))])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-forklift.txt"), "w") as f:
        f.write(f"Rough-terrain forklift for the China Dozer: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "forklift.blend"))


main()
