"""M997 HMMWV ambulance (maxi-ambulance) for the realism mod: replaces the look of the USA Ambulance (model
AVAmbulance; AmericaVehicleMedic and the generals' AirF_, Lazr_ and SupW_ versions use the same files).

    blender -b --factory-startup --python m997.py -- --orig <dir with avambulance*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avambulance.w3d, avambulance_d.w3d (damaged), avambulance_d1.w3d (hulk), avambulance_d2.w3d
(tyre debris), avambulance_d3.w3d (door debris) and <out>/Art/Textures/RM_M997*.dds, plus previews in
<out>/preview-m997. The W3D files keep the original names and bones (read from --orig at build time and written
back unchanged), so W3DTruckDraw's spinning tyres, the decontamination spray turret, the exit paths, the night
headlight beams and the smoke bones work as before. Visual only.

Built from dimensions in metres (x forward, y left, z up; origin = the model origin on the ground) and scaled by
S game units per metre. S comes from the wheel bones: the original's wheelbase (TIRE01 to TIRE03, 17.5 units) is
the HMMWV's 3.30 m, so S = 5.30. The real track (1.82 m) is narrower than the bones' (2.15 m): the tyre meshes sit
0.16 m inboard of their bones along the axle (the axis they spin about), so they still turn true. The bones put
the wheel centres 0.547 m over the ground; the tyres are 0.52 m in radius (a 37-inch tyre is 0.47 m): 10 % larger
than real, so they stand on the ground instead of floating.

The Ambulance's gimmick is a decontamination sprayer (CleanupHazardUpdate) on a turret: TURRET (yaw) and TURRETEL
(pitch) are 2.33 m up near the box front, the spray leaves from WEAPONA01 just ahead of the box. No M997 has
one; here it is a small spray monitor on a turntable on the front of the box roof, its nozzle tip over WEAPONA01.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import m997_paint  # noqa: E402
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
    for n in (name, name.lower(), name.upper()):
        for ext in (".w3d", ".W3D"):
            p = os.path.join(args.orig, n + ext)
            if os.path.exists(p):
                return w3d.W3D(p)
    # case-insensitive fallback
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in ("avambulance", "avambulance_d", "avambulance_d1", "avambulance_d2", "avambulance_d3")}
piv = {p["name"]: p for p in orig["avambulance"].pivots}
dpiv = {p["name"]: p for p in orig["avambulance_d"].pivots}

WHEELBASE = 3.30                                          # HMMWV wheelbase (m)
S = (piv["TIRE01"]["wt"][0] - piv["TIRE03"]["wt"][0]) / WHEELBASE   # game units per metre (5.30)
XF = piv["TIRE01"]["wt"][0] / S                           # front axle (m)
XR = piv["TIRE03"]["wt"][0] / S                           # rear axle
WZ = piv["TIRE01"]["wt"][2] / S                           # wheel centre height (0.547 m)
TY = piv["TIRE01"]["wt"][1] / S                          # half track at the bones (1.07 m; real 0.91)
YS = 1.15                                                 # body width stretch (Generals-style chunky)
TWS = 1.25                                                # tyre width factor (0.40 m tread)
TR = 0.52                                                 # tyre radius
M = Matrix.Scale(S, 4)
M_BODY = M @ Matrix.Diagonal((1.0, YS, 1.0, 1.0))   # body parts: built in real metres, widened
TURRET = Vector(piv["TURRET"]["wt"]) / S
WEAPON = Vector(piv["WEAPONA01"]["wt"]) / S
ROOF = 2.59                                               # box roof
BOX_REAR = -2.20
BOX_W = 1.08
WHEELS = {"TIRE01": (XF, TY), "TIRE02": (XF, -TY), "TIRE03": (XR, TY), "TIRE04": (XR, -TY)}

# face groups (variants drop them): crew doors, mirrors, antenna
G_DOOR_L, G_DOOR_R, G_MIRROR_L, G_ANTENNA = 5, 6, 7, 8


def hood_z(x):
    """Top line of the hood: 1.24 m at the cowl (x = 1.50) falling to 1.12 m at the front."""
    return 1.24 - (x - 1.50) * (0.12 / 1.12)


# ============================================================================================ body
def lower_body(b):
    # hood, front fenders and the lower cab in one side profile, with the front wheel arch (trapezoid, like the
    # HMMWV's)
    b.prism_y([(0.60, 0.60), (XF - 0.64, 0.60), (XF - 0.52, 1.10), (XF + 0.50, 1.10), (XF + 0.58, 0.76),
               (2.80, 0.76), (2.80, 0.84), (2.63, 1.12), (1.50, 1.24), (0.60, 1.22)], -1.06, 1.06)
    # raised centre section of the hood
    b.prism_y([(1.54, hood_z(1.54) - 0.02), (2.56, hood_z(2.56) - 0.02), (2.56, hood_z(2.56) + 0.03),
               (1.54, hood_z(1.54) + 0.04)], -0.44, 0.44)
    # grille (sloped, the HMMWV's vertical slots are painted) and the headlights in it
    ang = math.atan2(-0.17, 0.28)                          # tilt of the grille face (its z axis leans back)
    b.box((2.715, 0.0, 0.98), (0.02, 1.30, 0.30), PAINT_GRILLE, rot_y=ang)
    nx, nz = math.cos(-ang), math.sin(-ang)                # outward normal of the grille face
    for s in (1, -1):
        px, pz = 2.745, 0.93
        b.cyl((px - 0.01 * nx, s * 0.62, pz - 0.01 * nz), (px + 0.035 * nx, s * 0.62, pz + 0.035 * nz), 0.11, seg=10,
              paint=PAINT_LIGHT)
        b.cyl((px + 0.02 * nx, s * 0.62, pz + 0.02 * nz), (px + 0.05 * nx, s * 0.62, pz + 0.05 * nz), 0.125, 0.125, seg=10,
              paint=PAINT_BLACK, caps=(True, False))
        # turn signal / blackout marker lights at the fender corners
        b.box((2.69, s * 0.93, 0.90), (0.06, 0.12, 0.08), PAINT_LIGHT)
        # hood latches (rubber T-handles) on the fender sides
        b.box((2.20, s * 1.065, 1.04), (0.10, 0.02, 0.05), PAINT_BLACK)
        b.box((1.70, s * 1.065, 1.10), (0.10, 0.02, 0.05), PAINT_BLACK)
    # front bumper, tow eyes and the lifting shackles
    # (the front bumper is team coloured: HOUSECOLOR01)
    for s in (1, -1):
        b.box((2.95, s * 0.48, 0.60), (0.08, 0.06, 0.10), PAINT_METAL)
        b.box((2.62, s * 0.80, hood_z(2.62) + 0.03), (0.08, 0.05, 0.06), PAINT_METAL)
    # windscreen wipers
    for s in (1, -1):
        b.box((1.50, s * 0.45, 1.27), (0.03, 0.55, 0.02), PAINT_BLACK)


def cab(b):
    # greenhouse: raked split windscreen, door window frames, roof under the box overhang
    b.prism_y([(0.60, 1.22), (1.50, 1.22), (1.47, 1.26), (1.20, 1.86), (0.60, 1.86)], -1.02, 1.02)
    tilt = math.atan2(-0.27, 0.60)
    nx, nz = math.cos(-tilt), math.sin(-tilt)
    for s in (1, -1):
        cx, cz = 1.335 + nx * 0.006, 1.56 + nz * 0.006
        b.box((cx, s * 0.48, cz), (0.012, 0.86, 0.54), PAINT_GLASS, rot_y=tilt)
    b.box((1.335 + nx * 0.01, 0.0, 1.56 + nz * 0.01), (0.02, 0.07, 0.62), PAINT_BODY, rot_y=tilt)   # centre post
    for s in (1, -1):
        # crew doors: lower panel and the window frame with its glass (groups: the door flies off in the OCL)
        b.group = G_DOOR_L if s > 0 else G_DOOR_R
        ya, yb = sorted((s * 1.06, s * 1.076))
        b.prism_y([(0.64, 0.64), (1.30, 0.64), (1.36, 0.72), (1.36, 1.21), (0.64, 1.21)], ya, yb)
        ya, yb = sorted((s * 1.02, s * 1.034))
        b.prism_y([(0.64, 1.21), (1.36, 1.21), (1.36, 1.27), (1.17, 1.80), (0.64, 1.80)], ya, yb)
        b.box((0.93, s * 1.036, 1.50), (0.48, 0.006, 0.44), PAINT_GLASS)
        b.box((0.80, s * 1.082, 1.10), (0.12, 0.012, 0.035), PAINT_METAL)          # door handle
        b.box((1.33, s * 1.08, 0.98), (0.05, 0.012, 0.18), PAINT_METAL)             # hinge strap
        b.group = 0
        # rear-view mirrors on arms off the windscreen pillars
        b.group = G_MIRROR_L if s > 0 else 0
        b.tube([(1.42, s * 1.02, 1.30), (1.44, s * 1.20, 1.38)], 0.02, paint=PAINT_METAL)
        b.box((1.44, s * 1.25, 1.48), (0.04, 0.20, 0.30), PAINT_BLACK)
        b.group = 0


def box_body(b):
    """The M997's insulated aluminium patient box: down to the bed, cut out over the rear wheels, and reaching
    forward over the cab roof."""
    b.prism_y([(BOX_REAR, 0.66), (XR - 0.64, 0.66), (XR - 0.52, 1.10), (XR + 0.52, 1.10), (XR + 0.64, 0.66),
               (0.60, 0.66), (0.60, 1.89), (0.95, 1.90), (0.98, 1.94), (0.98, 2.53), (0.93, ROOF),
               (BOX_REAR + 0.05, ROOF), (BOX_REAR, ROOF - 0.05)], -BOX_W, BOX_W)
    # rear-wheel fender flares and mud flaps
    for s in (1, -1):
        ya, yb = sorted((s * BOX_W, s * (BOX_W + 0.03)))
        b.prism_y([(XR - 0.66, 0.64), (XR - 0.54, 1.12), (XR + 0.54, 1.12), (XR + 0.66, 0.64),
                   (XR + 0.60, 0.64), (XR + 0.50, 1.08), (XR - 0.50, 1.08), (XR - 0.60, 0.64)], ya, yb)
        b.box((XR - 0.68, s * 0.92, 0.45), (0.015, 0.30, 0.34), PAINT_BLACK)
        b.box((XF - 0.68, s * 0.92, 0.45), (0.015, 0.30, 0.30), PAINT_BLACK)
    # drip rail around the roof
    for s in (1, -1):
        b.box(((BOX_REAR + 0.98) / 2, s * (BOX_W + 0.012), ROOF - 0.06), (0.98 - BOX_REAR, 0.024, 0.03), PAINT_METAL)
    # side stowage compartment (left, ahead of the rear wheel) and the oxygen bottle locker (right)
    for s in (1, -1):
        b.box((-0.30, s * (BOX_W + 0.008), 0.91), (0.80, 0.016, 0.38))
        # marker lights at the top corners
        b.box((0.90, s * (BOX_W + 0.01), 2.48), (0.06, 0.02, 0.05), PAINT_LIGHT)
        b.box((BOX_REAR + 0.06, s * (BOX_W + 0.01), 2.48), (0.06, 0.02, 0.05), PAINT_LIGHT)
        # grab handle at the rear corner
        b.tube([(BOX_REAR + 0.10, s * (BOX_W + 0.01), 1.10), (BOX_REAR + 0.10, s * (BOX_W + 0.05), 1.15),
                (BOX_REAR + 0.10, s * (BOX_W + 0.05), 1.75), (BOX_REAR + 0.10, s * (BOX_W + 0.01), 1.80)], 0.014)
    # roof: environmental control unit (heater / air conditioner) at the rear, its grille, and two vents
    b.box((-1.85, 0.0, ROOF + 0.09), (0.55, 1.40, 0.18))
    b.box((-1.85, 0.0, ROOF + 0.181), (0.42, 1.20, 0.004), PAINT_GRILLE)
    for s in (1, -1):
        b.cyl((-1.20, s * 0.85, ROOF - 0.01), (-1.20, s * 0.85, ROOF + 0.07), 0.09, seg=8, paint=PAINT_METAL)
        b.cyl((-1.20, s * 0.85, ROOF + 0.07), (-1.20, s * 0.85, ROOF + 0.10), 0.12, seg=8, paint=PAINT_METAL)
    # rear: tail lights, bumperettes, folding step under the door, the door's hinges are on the door
    for s in (1, -1):
        b.box((BOX_REAR - 0.025, s * 0.90, 0.80), (0.05, 0.22, 0.16), PAINT_LIGHT)
        b.box((BOX_REAR - 0.06, s * 0.86, 0.60), (0.14, 0.26, 0.12), PAINT_METAL)
    b.box((BOX_REAR - 0.18, 0.0, 0.52), (0.26, 1.00, 0.04), PAINT_METAL)
    for s in (1, -1):
        b.box((BOX_REAR - 0.10, s * 0.46, 0.60), (0.20, 0.04, 0.14), PAINT_METAL)
    # whip antenna on the box front corner
    b.group = G_ANTENNA
    b.cyl((0.80, 0.95, ROOF - 0.01), (0.80, 0.95, ROOF + 0.14), 0.05, seg=6, paint=PAINT_METAL)
    b.cyl((0.80, 0.95, ROOF + 0.12), (0.80, 0.95, ROOF + 1.40), 0.016, seg=4, paint=PAINT_BLACK)
    b.group = 0


def underbody(b):
    for s in (1, -1):
        b.box((0.25, s * 0.40, 0.50), (4.40, 0.10, 0.16), PAINT_METAL)       # frame rails
    for x in (XF, XR):
        b.box((x, 0.0, 0.46), (0.36, 0.42, 0.26), PAINT_METAL)               # differentials
        for s in (1, -1):
            b.cyl((x, s * 0.20, 0.56), (x, s * 0.80, 0.58), 0.05, seg=6, paint=PAINT_METAL)   # half shafts
            b.box((x, s * 0.62, 0.66), (0.42, 0.30, 0.06), PAINT_METAL)                     # upper A-arms
    b.box((-0.25, -0.62, 0.52), (0.70, 0.30, 0.20), PAINT_METAL)             # fuel tank
    b.cyl((0.70, -0.55, 0.44), (BOX_REAR - 0.05, -0.55, 0.44), 0.04, seg=6, paint=PAINT_BLACK)   # exhaust


def tyre(name, wheel):
    """37x12.5R16.5 style tyre on the two-piece steel rim with the geared hub; built at its place (model metres)."""
    b = Builder(name)
    cx, ty = WHEELS[wheel]
    s = 1 if ty > 0 else -1
    seg = 16
    prof = [(r, dy * TWS) for r, dy in ((0.30, 0.150), (0.44, 0.160), (0.50, 0.152), (TR, 0.118), (TR, -0.118),
                                        (0.50, -0.152), (0.44, -0.160), (0.30, -0.150))]

    def ring(r, dy):
        return [(cx + r * math.cos(2 * math.pi * i / seg), ty + s * dy, WZ + r * math.sin(2 * math.pi * i / seg))
                for i in range(seg)]
    b.loft([ring(r, dy) for r, dy in prof] + [ring(*prof[0])], PAINT_RUBBER, cap_start=False, cap_end=False)
    # rim (body colour), recessed in the tyre, the geared hub and its cap
    b.cyl((cx, ty - s * 0.14 * TWS, WZ), (cx, ty + s * 0.115 * TWS, WZ), 0.305, seg=seg, paint=PAINT_BODY)
    b.cyl((cx, ty + s * 0.11 * TWS, WZ), (cx, ty + s * 0.15 * TWS + 0.02, WZ), 0.15, seg=10, paint=PAINT_METAL)
    b.cyl((cx, ty + s * (0.15 * TWS + 0.02), WZ), (cx, ty + s * (0.15 * TWS + 0.06), WZ), 0.075, seg=8, paint=PAINT_METAL)
    return b


# ============================================================================================ turret
def spray_turret():
    """Decontamination spray monitor (the game's cleanup weapon): a turntable on the box roof (TURRET, yaws) and
    the nozzle with its yoke (TURRETEL, pitches), the nozzle tip over WEAPONA01."""
    t = Builder("TURRET")
    x, z = TURRET.x, ROOF
    t.cyl((x, 0, z - 0.01), (x, 0, z + 0.07), 0.24, seg=12, paint=PAINT_METAL)
    t.cyl((x, 0, z + 0.07), (x, 0, z + 0.12), 0.19, seg=12)
    for s in (1, -1):
        t.box((x, s * 0.13, z + 0.18), (0.14, 0.05, 0.16))                 # yoke cheeks
    e = Builder("TURRETEL")
    zt = z + 0.20
    e.cyl((x - 0.10, -0.11, zt), (x - 0.10, 0.11, zt), 0.07, seg=8, paint=PAINT_METAL)     # trunnion
    tip = (WEAPON.x - 0.03, 0.0, z + 0.07)
    e.cyl((x - 0.18, 0, zt + 0.01), (x + 0.14, 0, zt), 0.10, 0.085, seg=10)                  # body
    e.cyl((x + 0.14, 0, zt), tip, 0.06, 0.048, seg=8, paint=PAINT_METAL)                    # barrel
    e.cyl(tip, (tip[0] + 0.07, 0, tip[2] - 0.01), 0.065, 0.085, seg=8, paint=PAINT_BLACK)     # nozzle head
    e.box((x - 0.10, 0.0, zt - 0.08), (0.10, 0.10, 0.10), PAINT_METAL)                       # hose swivel
    return t, e


# ============================================================================================ rear door
def rear_door():
    """BACKDOOR01: the box's rear door, hinged on its right edge at the bone (the damaged model's bone is turned
    5 degrees: the door hangs open a little)."""
    b = Builder("BACKDOOR01")
    x0 = BOX_REAR - 0.002
    b.box((x0 - 0.02, 0.0, 1.55), (0.04, 1.20, 1.50))
    for zz in (1.00, 2.10):                                                  # hinges, right edge
        b.box((x0 - 0.03, -0.60, zz), (0.05, 0.08, 0.12), PAINT_METAL)
    b.box((x0 - 0.05, 0.50, 1.45), (0.03, 0.04, 0.20), PAINT_METAL)          # handle
    b.box((x0 - 0.045, 0.0, 2.15), (0.01, 0.50, 0.16), PAINT_GLASS)           # small window
    return b


# ============================================================================================ team colour
def housecolor():
    """HOUSECOLOR01 (on the HOUSECOLOR01 bone, at the origin), big solid areas that read at RTS distance, where the
    original has its own (front bumper, a stripe along the sides, a panel on the roof): the front bumper, an air
    identification panel over the hood's centre section, a broad band round the top of the box and a stripe round
    its lower part above the rear wheels, and a marker panel across the roof behind the spray turret."""
    b = Builder("HOUSECOLOR01")
    # front bumper
    b.box((2.85, 0.0, 0.62), (0.14, 2.02, 0.18), PAINT_BODY)
    # VS-17 style panel on the hood (follows the hood's slope)
    x0, x1 = 1.60, 2.52
    b.prism_y([(x0, hood_z(x0) + 0.042), (x1, hood_z(x1) + 0.032), (x1, hood_z(x1) + 0.048), (x0, hood_z(x0) + 0.058)],
              -0.52, 0.52, PAINT_TARP)

    def band(zb0, zb1, xf0, xf1):
        """A band round the box, proud of its walls; xf0 / xf1: outer / inner front x."""
        pl = outline([(xf0, 0.0), (xf0, BOX_W + 0.008), (BOX_REAR - 0.008, BOX_W + 0.008), (BOX_REAR - 0.008, 0.0)])
        pi = outline([(xf1, 0.0), (xf1, BOX_W - 0.006), (BOX_REAR + 0.006, BOX_W - 0.006), (BOX_REAR + 0.006, 0.0)])
        rings = [[(x, y, zz) for x, y in pts] for pts, zz in ((pl, zb0), (pl, zb1), (pi, zb1), (pi, zb0))]
        b.loft(rings + [rings[0]], PAINT_BODY, cap_start=False, cap_end=False)
    band(2.26, 2.50, 0.99, 0.975)       # round the top of the box (sides, front overhang, rear)
    band(1.14, 1.30, 0.61, 0.585)       # round the lower box, over the rear wheel arches
    # roof marker panel, full width
    b.box((0.12, 0.0, ROOF + 0.006), (0.36, 2.04, 0.012), PAINT_TARP)
    return b


def headlight_beam(name, side):
    """Night headlight cone (HEADLIGHT01 left / 02 right; the engine shows meshes named HEADLIGHT* at night only):
    four crossed quads from the headlamp forward, game's Lightbeam texture, additive and two-sided like EA's."""
    b = Builder(name)
    p0 = Vector((2.79, side * 0.62 * YS, 0.95)) * S
    p1 = p0 + Vector((39.0, side * 0.6, -0.8))
    r0, r1 = 0.45, 8.4
    for k in range(4):
        a = math.pi * k / 4
        d = Vector((0.0, math.cos(a), math.sin(a)))
        q = [p0 - d * r0, p0 + d * r0, p1 + d * r1, p1 - d * r1]
        uv = [(0.0, 0.004), (1.0, 0.004), (1.0, 0.996), (0.0, 0.996)]
        b.poly([tuple(v) for v in q], PAINT_BODY, uv)
    return b


# ============================================================================================ export helpers
w3dwrite.KINDS.setdefault("beam", (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\xff\xff\xff\x00",
                                   b"\xff\xff\xff\x00", 0.0, "", bytes.fromhex("03000005020100020100000200000002")))


def write_model(path, name, pivots, parts):
    """rmlib.export_w3d with per-mesh attributes (the beams are two-sided)."""
    meshes = []
    for p in parts:
        md = rmlib.mesh_data(p["object"], p.get("transform"))
        md.update(name=p["name"], bone=p["bone"], kind=p["kind"], texture=p["texture"], local=p.get("local", False))
        if "attr" in p:
            md["attr"] = p["attr"]
        meshes.append(md)
    return w3dwrite.write(path, name, pivots, meshes)


def keep_groups(ob, groups):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    kill = [f for f in bm.faces if f[gl] not in groups]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def debris(path, name, mesh_name, bone_pivots, objs, origin, texture):
    """One mesh on the debris model's single bone (at the origin), centred on origin (game units)."""
    tr = Matrix.Translation(-origin)
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o in objs:
        d = rmlib.mesh_data(o, tr)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name=mesh_name, bone=bone_pivots[1]["name"], kind="body", texture=texture, local=True)
    return w3dwrite.write(path, name, bone_pivots, [md])


def centre(obs):
    vs = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return (lo + hi) / 2


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-m997")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    lower_body(ch)
    cab(ch)
    box_body(ch)
    underbody(ch)
    tu, te = spray_turret()
    bd = rear_door()
    hc = housecolor()
    tyres = [tyre(n, n) for n in ("TIRE01", "TIRE02", "TIRE03", "TIRE04")]
    # bake order = m997_paint's OBJ_* ids
    body = ([b.to_object(M_BODY, cleanup=False) for b in (ch,)] + [b.to_object(M, cleanup=False) for b in (tu, te)]
            + [b.to_object(M_BODY, cleanup=False) for b in (bd, hc)] + [b.to_object(M, cleanup=False) for b in tyres])

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=15.0)
    # the beams only after the bakes (they would shade the front)
    beams = {n: headlight_beam(n, s).to_object(Matrix(), cleanup=False) for n, s in (("HEADLIGHT01", 1), ("HEADLIGHT02", -1))}
    geo = dict(S=S, ys=YS, tws=TWS, pivot=[0.0, 0.0, 0.0], G=0.0, wz=WZ, tr=TR, wheels=[list(WHEELS[n]) for n in sorted(WHEELS)],
               box_rear=BOX_REAR, box_w=BOX_W, roof=ROOF, xf=XF, xr=XR)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_M997": m997_paint.paint(maps, geo, "new")[0],
        "RM_M997_D": m997_paint.paint(maps, geo, "damaged")[0],
        "RM_M997_D1": m997_paint.paint(maps, geo, "hulk")[0],
        "RM_M997HC": m997_paint.paint(maps, geo, "hc")[0],
        "RM_M997HC_D": m997_paint.paint(maps, geo, "hc_damaged")[0],
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body, 35.0)
    by = {o.name: o for o in body}

    def bone_tr(pv, bone):
        return Matrix.Translation(-Vector(pv[bone]["wt"]))

    def parts(texture, hc_texture, chassis, pv, beams_on):
        p = [dict(object=chassis, name="CHASSIS", bone="CHASSIS", kind="body", texture=texture + ".tga"),
             dict(object=by["TURRET"], name="TURRET", bone="TURRET", kind="body", texture=texture + ".tga"),
             dict(object=by["TURRETEL"], name="TURRETEL", bone="TURRETEL", kind="body", texture=texture + ".tga"),
             # the door in the bone's own space (built against the intact bone), so the damaged model's turned
             # bone swings it open
             dict(object=by["BACKDOOR01"], name="BACKDOOR01", bone="BACKDOOR01", kind="body", texture=texture + ".tga",
                  transform=bone_tr(piv, "BACKDOOR01"), local=True),
             dict(object=by["HOUSECOLOR01"], name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor",
                  texture=hc_texture + ".tga")]
        for n in ("TIRE01", "TIRE02", "TIRE03", "TIRE04"):
            # in the tyre bone's space: W3DTruckDraw spins them about the bone's axle
            p.append(dict(object=by[n], name=n, bone=n, kind="body", texture=texture + ".tga",
                          transform=bone_tr(pv, n), local=True))
        for n in beams_on:
            p.append(dict(object=beams[n], name=n, bone=n, kind="beam", texture="Lightbeam.tga", attr=0x2000))
        return p

    report = []
    n = write_model(os.path.join(out_w3d, "avambulance.w3d"), "AVAMBULANCE", orig["avambulance"].pivots,
                    parts("RM_M997", "RM_M997HC", by["CHASSIS"], piv, ("HEADLIGHT01", "HEADLIGHT02")))
    report.append(("avambulance", n))
    # damaged (REALLYDAMAGED and RUBBLE): scorched, left mirror and antenna gone, the rear door ajar (bone); EA's
    # damaged model has no HEADLIGHT02 bone, so only the left lamp still shines
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {G_MIRROR_L, G_ANTENNA})
    n = write_model(os.path.join(out_w3d, "avambulance_d.w3d"), "AVAMBULANCE_D", orig["avambulance_d"].pivots,
                    parts("RM_M997_D", "RM_M997HC_D", ch_d, dpiv, ("HEADLIGHT01",)))
    report.append(("avambulance_d", n))
    # hulk (AmericaVehicleAmbulanceDeadHull): burnt out, the left crew door, a front tyre (they are the debris),
    # mirror and antenna gone, settled on its rims; everything on CHASSIS (6 bones: CHASSIS, SMOKE01-04)
    ch_h = rmlib.copy_object(by["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, {G_DOOR_L, G_MIRROR_L, G_ANTENNA})
    sink = Matrix.Translation((0.0, 0.0, -0.25))
    hulk = [dict(object=ch_h, name="CHASSIS", bone="CHASSIS", kind="body", texture="RM_M997_D1.tga", transform=sink)]
    for o in ("TURRET", "TURRETEL", "BACKDOOR01", "TIRE01", "TIRE03", "TIRE04"):
        hulk.append(dict(object=by[o], name=o, bone="CHASSIS", kind="body", texture="RM_M997_D1.tga", transform=sink))
    n = write_model(os.path.join(out_w3d, "avambulance_d1.w3d"), "AVAMBULANCE_D1", orig["avambulance_d1"].pivots, hulk)
    report.append(("avambulance_d1", n))
    # debris. OCL_FinalAmbulanceDebris throws _D2 from the tyre positions and _D3 from the crew doors (y +-6.73), and
    # its comments call them tyre and door, while EA's files have them the other way round (_D2 holds BACKDOOR01,
    # _D3 a tyre on a TIRE02 bone). Bones are kept as EA's; the contents follow the OCL: _D2 a tyre, _D3 a door.
    tyre_o = by["TIRE01"]
    n = debris(os.path.join(out_w3d, "avambulance_d2.w3d"), "AVAMBULANCE_D2", "BACKDOOR01",
               orig["avambulance_d2"].pivots, [tyre_o], Vector((XF * S, TY * S, WZ * S)), "RM_M997_D1.tga")
    report.append(("avambulance_d2", n))
    door = rmlib.copy_object(by["CHASSIS"], "DOOR_L")
    keep_groups(door, {G_DOOR_L})
    n = debris(os.path.join(out_w3d, "avambulance_d3.w3d"), "AVAMBULANCE_D3", "TIRE02",
               orig["avambulance_d3"].pivots, [door], centre([door]), "RM_M997_D1.tga")
    report.append(("avambulance_d3", n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-m997.txt"), "w") as f:
        f.write(f"m997: S = {S:.4f} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "m997.blend"))


main()
