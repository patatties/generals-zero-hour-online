"""Stryker 8x8 with a Leonidas-style high-power-microwave (HPM) emitter for the realism mod: replaces the look of the
USA Microwave tank (model AVThundrblt: AmericaTankMicrowave, AirF_, Lazr_ and SupW_ all use it).

    blender -b --factory-startup --python leonidas.py -- --orig <dir with avthundrblt*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avthundrblt.w3d, avthundrblt_d.w3d (damaged), avthundrblt_d1.w3d (hulk), avthundrblt_d2.w3d
(the emitter array, debris), avthundrblt_d3.w3d (a stowage bin, debris), avthundrblt_d4.w3d (the power module,
debris) and <out>/Art/Textures/RM_Leonidas*.dds, plus previews in <out>/preview-leonidas. The W3D files keep the
original names and the original bones (read from --orig at build time and written back unchanged).

The Microwave tank has no turret: W3DTankDraw without Turret/Barrel, the whole vehicle turns to the target. Its
beam (MicrowaveDisableStream, LaserBoneName = WEAPON02) starts at WEAPON02 high on the rear, where EA's model has
its open "lid" emitter; PROJECTORGLOW09 carries a lens flare (MicrowaveLenzflare) on the front of the roof.
So the emitter here is fixed too: a flat phased-array panel on a training/elevating yoke on the rear roof, its face
centre exactly on WEAPON02 (the beam leaves the array), trained forward and elevated 5 degrees. A power module
(generator, radiator fans, exhaust) sits on the roof in front of it, an EO/IR sensor head with its lens on
PROJECTORGLOW09 (the lens flare shines from the sensor window).

Built in metres (x forward, y left, z up, origin = ground under the hull centre; the original's centre line is at
y = -0.742) and scaled by S game units per metre:
    Stryker hull 6.95 m long, 2.72 m wide over the tyres, roof at 2.15 m, 8 wheels (1200R20 tyres, 1.12 m),
    axles at 2.30 / 1.08 / -0.95 / -2.17 m; array panel 1.80 x 1.50 m, top at 4.15 m.
S = 4.2 makes the hull 29.2 units long (EA's tank: 28.7) and puts the array's top at 17.5 units (EA's lid: 17.7).

Wheels on a tracked unit's draw module: W3DTankDraw scrolls the U of meshes named TREADS*; it has no wheel bones to
spin. So the tyres' tread bands (all four tyres of a side) are the TREADSL / TREADSR meshes, on EA's TREADSL /
TREADSR bones, with U running around each tyre (an integer number of texture repeats per turn, so it wraps without
a seam): when the vehicle drives, the tread pattern runs round the tyres and the wheels look like they roll. The
sidewalls and hubs are static (part of the body), which is what a turning wheel looks like anyway.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import leonidas_paint  # noqa: E402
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

S = 4.2                     # game units per metre
NAMES = ("AVTHUNDRBLT", "AVTHUNDRBLT_D", "AVTHUNDRBLT_D1", "AVTHUNDRBLT_D2", "AVTHUNDRBLT_D3", "AVTHUNDRBLT_D4")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
piv = {p["name"]: p for p in orig["AVTHUNDRBLT"].pivots}
dpiv = {p["name"]: p for p in orig["AVTHUNDRBLT_D"].pivots}

ORIGIN = Vector((0.10, piv["BOX01"]["wt"][1], 0.0))     # hull centre on the ground, in game units
M = Matrix.Translation(ORIGIN) @ Matrix.Scale(S, 4)
G = 0.0                                                 # ground (m)


def metres(p):
    return (Vector(p) - ORIGIN) / S


BEAM = metres(piv["WEAPON02"]["wt"])            # the beam's start: centre of the array face
GLOW = metres(piv["PROJECTORGLOW09"]["wt"])     # the lens flare: the sensor window

# hull
ROOF = 2.15                 # hull roof
ZF = 1.24                   # bottom of the upper hull (fender line over the tyres)
LEN2 = 3.475                # half length
W_LOW = 1.36                # half width of the upper hull at the fender line (flush with the tyres)
W_TOP = 1.18                # ... at the roof (the sides slope in)
AXLES = (2.30, 1.08, -0.95, -2.17)
TYRE_R = 0.60               # a little over the real 1200R20 (0.565 m): chunkier, Generals-like
TS = TYRE_R / 0.565         # tyre profile scale
WZ = TYRE_R                 # wheel centre height
# emitter: face pitched up by PITCH; its trunnion axis 0.20 m behind the face centre
PITCH = math.radians(5.0)
PANEL_W, PANEL_H, PANEL_T = 1.90, 1.65, 0.22
N_FACE = Vector((math.cos(PITCH), 0.0, math.sin(PITCH)))
UP_FACE = Vector((-math.sin(PITCH), 0.0, math.cos(PITCH)))
YC = BEAM.y                 # the emitter and its mount are centred on the beam bone (7 cm left of the centre line)
TRUNNION = BEAM - 0.20 * N_FACE
# power module on the roof in front of the emitter
PWR_X0, PWR_X1, PWR_W, PWR_H = -1.42, 0.02, 0.72, 0.44
# the hulk sits on its burnt rims: hull DROP lower, rims of RIM_R on the ground
RIM_R = 0.32
DROP = WZ - RIM_R
RIM_OFF = 6.0               # the hulk's rims are baked 6 m to the side (out of the tyres' way), moved back on export
# side armour tiles: x edges (5 tiles a side), face groups 10..14 left, 20..24 right
TILE_X = (2.55, 1.55, 0.50, -0.55, -1.75, -3.05)
TILE_Z = (1.30, 2.08)
DROP_DAMAGED = {10, 23}
DROP_HULK = {10, 11, 13, 20, 21, 23}
TYRE_REPEATS = 4            # tyre texture repeats per turn of a tyre (U)


def side_y(z):
    """Half width of the upper hull's sloped side at height z."""
    return W_LOW - (z - ZF) * (W_LOW - W_TOP) / (ROOF - ZF)


SIDE_N = Vector((ROOF - ZF, W_LOW - W_TOP)).normalized()    # outward normal of the left side in (y, z)


# ============================================================================================ hull
def hull(b):
    # upper hull: plan outline at the fender line lofted to the roof outline; the front loft face is the long
    # upper glacis, the corners chamfered, the sides slope inwards
    lo = outline([(LEN2, 0.0), (LEN2, 0.78), (3.02, W_LOW), (-LEN2, W_LOW), (-LEN2, 0.0)])
    hi = outline([(1.95, 0.0), (1.95, 0.80), (1.82, W_TOP), (-3.42, W_TOP), (-3.42, 0.0)])
    b.plan_z(lo, ZF, hi, ROOF)
    # lower hull between the wheels, the nose's lower plate and the rear box
    b.prism_y([(-3.10, 0.55), (2.75, 0.55), (LEN2, ZF + 0.01), (-LEN2, ZF + 0.01), (-LEN2, 0.80)], -0.90, 0.90)
    b.prism_y([(2.88, 0.66), (LEN2, ZF + 0.005), (2.88, ZF + 0.005)], -1.22, 1.22)
    b.prism_y([(-LEN2, ZF + 0.005), (-LEN2, 0.80), (-3.18, 0.64), (-2.78, 0.64), (-2.78, ZF + 0.005)], -1.30, 1.30)
    # driver's hatch (left front) with periscopes, commander's hatch (right) with periscopes
    b.cyl((1.55, 0.62, ROOF - 0.01), (1.55, 0.62, ROOF + 0.10), 0.34, seg=12)
    b.box((1.55, 0.62, ROOF + 0.09), (0.36, 0.12, 0.04), PAINT_METAL)
    for dy in (-0.20, 0.0, 0.20):
        b.box((1.90, 0.62 + dy, ROOF + 0.04), (0.07, 0.15, 0.08), PAINT_GLASS)
    b.cyl((0.92, -0.58, ROOF - 0.01), (0.92, -0.58, ROOF + 0.12), 0.36, seg=12)
    b.cyl((0.92, -0.58, ROOF + 0.12), (0.92, -0.58, ROOF + 0.16), 0.29, seg=12)
    for a in (-0.4, 0.4, 1.2, 2.0, 2.8):
        b.box((0.92 + 0.36 * math.cos(a), -0.58 + 0.36 * math.sin(a), ROOF + 0.08), (0.08, 0.13, 0.08), PAINT_GLASS,
              rot_z=a)
    # glacis: engine access with the air intake grille on the right, the headlight groups with their guards
    gz = lambda x: ZF + (LEN2 - x) * (ROOF - ZF) / (LEN2 - 1.95)
    b.box((2.55, -0.62, gz(2.55) + 0.01), (0.60, 0.62, 0.05), PAINT_GRILLE, rot_y=math.atan2(ROOF - ZF, LEN2 - 1.95))
    for s in (1, -1):
        b.box((3.30, s * 0.82, ZF + 0.16), (0.14, 0.30, 0.15), PAINT_LIGHT)
        b.box((3.36, s * 0.82, ZF + 0.16), (0.03, 0.36, 0.22), PAINT_METAL)
        # tow eyes on the nose plate, the smoke grenade dischargers on the front corners of the roof
        b.box((3.30, s * 0.55, 0.90), (0.14, 0.12, 0.14), PAINT_METAL)
        b.box((1.72, s * 1.02, ROOF + 0.07), (0.34, 0.20, 0.14), PAINT_BODY, rot_z=s * 0.5)
        for k in range(4):
            px, py = 1.62 + 0.065 * k, s * (1.02 + 0.03 * k)
            b.cyl((px, py, ROOF + 0.10), (px + 0.08, py + s * 0.10, ROOF + 0.22), 0.032, seg=6, paint=PAINT_METAL)
    # exhaust outlet on the right side behind the front wheel
    b.box((1.78, -(side_y(1.55) + 0.05), 1.55), (0.42, 0.10, 0.26), PAINT_GRILLE)
    # rear: the ramp, tail lights, tow pintle, a step
    b.box((-LEN2 - 0.02, 0.0, 1.32), (0.04, 1.34, 1.08))
    b.box((-LEN2 - 0.045, 0.0, 1.32), (0.01, 1.10, 0.06), PAINT_METAL)
    for s in (1, -1):
        b.box((-LEN2 - 0.02, s * 1.04, 1.86), (0.04, 0.18, 0.12), PAINT_LIGHT)
        b.box((-LEN2 - 0.05, s * 0.85, 0.86), (0.10, 0.12, 0.12), PAINT_METAL)
        # antenna bases and whips on the rear roof corners
        b.cyl((-3.22, s * 1.00, ROOF), (-3.22, s * 1.00, ROOF + 0.20), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((-3.22, s * 1.00, ROOF + 0.20), (-3.22, s * 1.00, ROOF + 1.55), 0.009, seg=4, paint=PAINT_BLACK)
    b.box((-LEN2 - 0.10, 0.0, 0.74), (0.16, 0.24, 0.10), PAINT_METAL)
    # side armour tiles (the Stryker's bolt-on ceramic appliqué), and the hand rails along the roof edge
    for s in (1, -1):
        for k in range(5):
            b.group = (10 if s > 0 else 20) + k
            side_tile(b, TILE_X[k + 1] + 0.02, TILE_X[k] - 0.02, TILE_Z[0], TILE_Z[1], s, 0.07)
        b.group = 0
        b.tube([(1.20, s * (W_TOP - 0.06), ROOF + 0.10), (-0.60, s * (W_TOP - 0.06), ROOF + 0.10)], 0.018)


def side_tile(b, x0, x1, z0, z1, s, t, paint=PAINT_BODY):
    """A plate lying on the sloped hull side between x0..x1 and z0..z1, t thick (s = side)."""
    def pt(x, z, off):
        y = side_y(z) + off * SIDE_N.x
        return (x, s * y, z + off * SIDE_N.y)
    inner = [pt(x0, z0, 0.0), pt(x1, z0, 0.0), pt(x1, z1, 0.0), pt(x0, z1, 0.0)]
    outer = [pt(x0, z0, t), pt(x1, z0, t), pt(x1, z1, t), pt(x0, z1, t)]
    b.loft([inner, outer], paint)


# ============================================================================================ wheels
def _rings(x, s, profile, seg, phase=0.0):
    return [[(x + r * math.cos(phase + 2 * math.pi * i / seg), s * ya, WZ + r * math.sin(phase + 2 * math.pi * i / seg))
             for i in range(seg)] for r, ya in profile]


def wheels(b):
    """Tyre sidewalls (a closed ring around the tread band's inside) and the wheel hubs with the CTIS valve."""
    for x in AXLES:
        for s in (1, -1):
            prof = [(0.27 * TS, 1.305), (0.47 * TS, 1.375), (0.548 * TS, 1.33), (0.548 * TS, 0.99), (0.40 * TS, 0.95)]
            b.loft(_rings(x, s, prof, 16) + _rings(x, s, prof[:1], 16), PAINT_RUBBER, cap_start=False, cap_end=False)
            ya, yb = sorted((s * 1.20, s * 1.30))
            b.cyl((x, ya, WZ), (x, yb, WZ), 0.272 * TS, seg=16)                       # rim, its face at 1.30
            b.cyl((x, s * 1.30, WZ), (x, s * 1.355, WZ), 0.15, seg=10)          # hub
            b.cyl((x, s * 1.355, WZ), (x, s * 1.395, WZ), 0.075, seg=8, paint=PAINT_METAL)
            b.box((x + 0.09, s * 1.335, WZ + 0.09), (0.05, 0.05, 0.05), PAINT_METAL)   # CTIS valve


def tyre_band(name, s):
    """TREADSL / TREADSR: the tread bands of the four tyres of one side, U around the tyre (TYRE_REPEATS texture
    repeats per turn), V across the tread. U grows along the bottom towards the rear, as the Abrams' tracks."""
    b = Builder(name)
    seg = 16
    prof = [(0.535 * TS, 1.368), (TYRE_R, 1.33), (TYRE_R, 0.99), (0.535 * TS, 0.952)]
    vs = (0.0, 0.10, 0.90, 1.0)
    for x in AXLES:
        rings = _rings(x, s, prof, seg)
        for k in range(len(prof)):
            k2 = (k + 1) % len(prof)
            v0, v1 = vs[k], (vs[k2] if k2 else 0.0)
            for i in range(seg):
                j = (i + 1) % seg
                u0 = TYRE_REPEATS * (seg - i) / seg
                u1 = TYRE_REPEATS * (seg - i - 1) / seg
                b.poly([rings[k][i], rings[k][j], rings[k2][j], rings[k2][i]], PAINT_RUBBER,
                       [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    return b


def rims():
    """The hulk's wheels: burnt-out rims with a charred rubber remnant, on the ground (baked RIM_OFF to the side)."""
    b = Builder("RIMS")
    z = RIM_R
    for x in AXLES:
        for s in (1, -1):
            y0 = RIM_OFF + s * 0.98
            y1 = RIM_OFF + s * 1.30
            a, c = sorted((y0, y1))
            b.ring_tube((x, z), 0.255, RIM_R, a, c, seg=12, paint=PAINT_RUBBER, phase=0.3)
            ya, yb = sorted((RIM_OFF + s * 1.06, RIM_OFF + s * 1.28))
            b.cyl((x, ya, z), (x, yb, z), 0.265, seg=12, paint=PAINT_METAL)
            b.cyl((x, RIM_OFF + s * 1.28, z), (x, RIM_OFF + s * 1.33, z), 0.13, seg=8, paint=PAINT_METAL)
    return b


# ============================================================================================ HPM system
def face_point(a, b_, c):
    """Point of the emitter's own frame (a along the face normal, b_ to the left, c up the face) in model metres."""
    return BEAM + a * N_FACE + Vector((0.0, b_, 0.0)) + c * UP_FACE


def emitter():
    """The array: a flat square-ish panel (face = PAINT_BLACK, painted as the tiled aperture), a raised frame
    round it, the electronics housing behind with cooling grilles, trunnion hubs on both sides."""
    b = Builder("EMITTER")
    ry = -PITCH
    def box(a, b_, c, size, paint=PAINT_BODY):
        b.box(face_point(a, b_, c), size, paint, rot_y=ry)
    box(-PANEL_T / 2, 0.0, 0.0, (PANEL_T, PANEL_W, PANEL_H))                    # panel body
    box(0.006, 0.0, 0.0, (0.024, PANEL_W - 0.14, PANEL_H - 0.14), PAINT_BLACK)  # the radiating aperture
    hw, hh = PANEL_W / 2, PANEL_H / 2
    # electronics housing and its back
    box(-PANEL_T - 0.15, 0.0, 0.02, (0.30, 1.40, 1.12))
    box(-PANEL_T - 0.305, 0.0, -0.30, (0.012, 1.10, 0.34), PAINT_GRILLE)
    box(-PANEL_T - 0.15, 0.0, 0.60, (0.20, 1.10, 0.10))                         # top cable trunk
    # lifting eyes on the top edge, handles on the frame
    for bb in (-0.62, 0.62):
        box(-0.09, bb, hh + 0.04, (0.06, 0.04, 0.08), PAINT_METAL)
    # trunnion hubs on the panel sides
    for sgn in (1, -1):
        p0 = TRUNNION + Vector((0.0, sgn * (hw - 0.01), 0.0))
        p1 = TRUNNION + Vector((0.0, sgn * (hw + 0.08), 0.0))
        b.cyl(p0, p1, 0.13, seg=10, paint=PAINT_BODY)
    return b


def mount():
    """The training/elevating mount: armoured base box on the roof, turntable, a yoke (cross beam and two arms up to
    the trunnions), the elevation drive and its actuator, cable conduit from the power module."""
    b = Builder("MOUNT")
    xt, zt = TRUNNION.x, TRUNNION.z
    hw = PANEL_W / 2
    b.box((xt, YC, ROOF + 0.11), (0.92, 0.92, 0.22))
    b.cyl((xt, YC, ROOF + 0.22), (xt, YC, ROOF + 0.30), 0.50, seg=16, paint=PAINT_METAL)
    b.box((xt, YC, ROOF + 0.32), (0.44, PANEL_W + 0.40, 0.14))                            # yoke cross beam
    for s in (1, -1):
        y = YC + s * (hw + 0.14)
        b.box((xt, y, (ROOF + 0.32 + zt) / 2), (0.34, 0.14, zt - ROOF - 0.32 + 0.10))
        b.cyl((xt, YC + s * (hw + 0.08), zt), (xt, YC + s * (hw + 0.24), zt), 0.20, seg=12)
        b.cyl((xt, YC + s * (hw + 0.24), zt), (xt, YC + s * (hw + 0.27), zt), 0.10, seg=8, paint=PAINT_METAL)
    # elevation drive box on the left arm
    b.box((xt - 0.22, YC + hw + 0.14, zt - 0.10), (0.22, 0.16, 0.30))
    # elevation actuator: from the beam's rear to the housing's bottom
    hb = face_point(-PANEL_T - 0.25, 0.0, -0.53)
    b.cyl((xt - 0.12, YC, ROOF + 0.39), tuple(hb), 0.08, seg=8, paint=PAINT_METAL)
    # cable conduit from the power module's rear to the base
    b.tube([(PWR_X0 + 0.02, -0.40, ROOF + 0.12), (xt + 0.40, -0.40, ROOF + 0.12)], 0.05, seg=6, paint=PAINT_BLACK)
    return b


def power():
    """The power module (generator, batteries, cooling): a box on deck rails with louvred sides, two radiator fans on
    top and an exhaust stack."""
    b = Builder("POWER")
    x0, x1, w, h = PWR_X0, PWR_X1, PWR_W, PWR_H
    z0 = ROOF + 0.04
    for s in (1, -1):
        b.box(((x0 + x1) / 2, s * (w - 0.10), ROOF + 0.02), (x1 - x0 + 0.06, 0.10, 0.04), PAINT_METAL)   # rails
    box_out = outline([(x1, 0.0), (x1, w), (x0, w), (x0, 0.0)])
    top_out = outline([(x1 - 0.07, 0.0), (x1 - 0.07, w - 0.07), (x0 + 0.07, w - 0.07), (x0 + 0.07, 0.0)])
    b.plan_z(box_out, z0, box_out, z0 + h - 0.08)
    b.plan_z(box_out, z0 + h - 0.08, top_out, z0 + h, cap_bottom=False)
    # louvred grilles on both sides and the front
    for s in (1, -1):
        b.box(((x0 + x1) / 2 - 0.10, s * (w + 0.006), z0 + 0.19), (0.90, 0.012, 0.22), PAINT_GRILLE)
    b.box((x1 + 0.006, 0.25, z0 + 0.18), (0.012, 0.36, 0.20), PAINT_GRILLE)
    # top: two radiator fans in guards
    for fx in (x0 + 0.42, x0 + 0.98):
        b.cyl((fx, 0.12, z0 + h - 0.005), (fx, 0.12, z0 + h + 0.03), 0.26, seg=14, paint=PAINT_METAL)
        b.cyl((fx, 0.12, z0 + h + 0.03), (fx, 0.12, z0 + h + 0.035), 0.22, seg=14, paint=PAINT_GRILLE)
    # exhaust stack with rain cap, right rear corner
    ex, ey = x0 + 0.16, -(w - 0.16)
    b.cyl((ex, ey, z0 + h - 0.01), (ex, ey, z0 + h + 0.26), 0.055, seg=8, paint=PAINT_METAL)
    b.box((ex - 0.02, ey, z0 + h + 0.28), (0.16, 0.12, 0.03), PAINT_METAL, rot_y=0.25)
    # control box with a small door on the front left, lifting eyes on the corners
    b.box((x1 + 0.06, -0.38, z0 + 0.20), (0.12, 0.30, 0.24))
    for cx in (x0 + 0.10, x1 - 0.10):
        for s in (1, -1):
            b.box((cx, s * (w - 0.10), z0 + h + 0.03), (0.06, 0.03, 0.06), PAINT_METAL)
    return b


def sensor():
    """EO/IR sensor head on a short post: its window carries the lens flare (PROJECTORGLOW09)."""
    b = Builder("SENSOR")
    gx, gy, gz = GLOW.x, GLOW.y, GLOW.z
    hx = gx - 0.17
    b.box((hx + 0.02, gy, ROOF + 0.02), (0.30, 0.30, 0.04), PAINT_METAL)
    b.cyl((hx, gy, ROOF + 0.03), (hx, gy, gz - 0.10), 0.06, seg=8, paint=PAINT_METAL)
    b.box((hx, gy, gz), (0.34, 0.40, 0.26))
    b.box((hx - 0.02, gy, gz + 0.15), (0.38, 0.44, 0.04))                      # sun hood
    b.box((hx + 0.175, gy + 0.08, gz - 0.01), (0.012, 0.16, 0.14), PAINT_GLASS)
    b.box((hx + 0.175, gy - 0.10, gz - 0.01), (0.012, 0.10, 0.10), PAINT_GLASS)
    return b


def stowage_bin():
    """A stowage bin across the rear roof (right): the D3 debris."""
    b = Builder("BIN")
    b.box((-3.02, -0.62, ROOF + 0.24), (0.46, 1.00, 0.48))
    b.box((-3.02, -0.62, ROOF + 0.49), (0.50, 1.04, 0.03))
    for dy in (-0.30, 0.30):
        b.box((-3.26, -0.62 + dy, ROOF + 0.36), (0.03, 0.14, 0.04), PAINT_METAL)
    return b


# ============================================================================================ team colour
def housecolor_parts():
    """Meshes named HOUSECOLOR* get the team colour: big solid areas where EA's units have them, readable at RTS
    distance (style 2):
    HC01  = a large air-recognition panel strapped on the left front roof and a band round the power module,
    HC01B = the array's frame (the "muzzle" of this unit) and the ID panel on the back of its housing (they move
            with the array),
    HC02  = a stripe along each hull side, one segment on each armour tile (face groups as the tiles, so a lost
            tile takes its stripe with it), and a board on the glacis,
    HC03  = rolled tarps and bedrolls on the left rear roof."""
    hc01 = Builder("HOUSECOLOR01")
    hc01.box((0.48, 0.66, ROOF + 0.014), (0.80, 0.86, 0.028), PAINT_TARP)
    x0, x1, w = PWR_X0, PWR_X1, PWR_W
    zb0, zb1 = ROOF + 0.04 + 0.27, ROOF + 0.04 + 0.35
    band_o = outline([(x1 + 0.02, 0.0), (x1 + 0.02, w + 0.02), (x0 - 0.02, w + 0.02), (x0 - 0.02, 0.0)])
    hc01.plan_z(band_o, zb0, band_o, zb1)
    hc01b = Builder("HOUSECOLOR01B")
    ry = -PITCH
    hw, hh = PANEL_W / 2, PANEL_H / 2
    for c in (hh - 0.045, -hh + 0.045):                                         # the frame round the aperture
        hc01b.box(face_point(0.035, 0.0, c), (0.09, PANEL_W + 0.02, 0.09), PAINT_BODY, rot_y=ry)
    for bb in (hw - 0.045, -hw + 0.045):
        hc01b.box(face_point(0.035, bb, 0.0), (0.09, 0.09, PANEL_H - 0.18), PAINT_BODY, rot_y=ry)
    hc01b.box(face_point(-PANEL_T - 0.306, 0.0, 0.20), (0.012, 1.24, 0.60), PAINT_BODY, rot_y=ry)
    hc02 = Builder("HOUSECOLOR02")
    for s in (1, -1):
        for k in range(5):
            hc02.group = (10 if s > 0 else 20) + k
            side_tile(hc02, TILE_X[k + 1] + 0.03, TILE_X[k] - 0.03, 1.34, 1.58, s, 0.085)
        hc02.group = 0
    gz = lambda x: ZF + (LEN2 - x) * (ROOF - ZF) / (LEN2 - 1.95)
    hc02.box((2.95, 0.0, gz(2.95) + 0.02), (0.30, 1.60, 0.02), PAINT_BODY, rot_y=math.atan2(ROOF - ZF, LEN2 - 1.95))
    hc03 = Builder("HOUSECOLOR03")
    for x, r in ((-2.84, 0.14), (-3.14, 0.16)):
        hc03.cyl((x, 0.06, ROOF + r), (x, 1.08, ROOF + r), r, seg=10, paint=PAINT_TARP)
    return hc01, hc01b, hc02, hc03


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-leonidas")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    wh = Builder("WHEELS")
    wheels(wh)
    builders = [ch, wh, emitter(), mount(), power(), stowage_bin(), sensor(), rims()] + list(housecolor_parts())
    # bake order = leonidas_paint's OBJ_* ids
    body = [b.to_object(M, cleanup=False) for b in builders]
    treads = [tyre_band("TREADSL", 1).to_object(M), tyre_band("TREADSR", -1).to_object(M)]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=18.0)
    geo = dict(S=S, pivot=list(ORIGIN), G=G, roof=ROOF, zf=ZF, len2=LEN2, w_low=W_LOW, w_top=W_TOP, axles=list(AXLES),
               wz=WZ, tyre_r=TYRE_R, rim_r=RIM_R, rim_off=RIM_OFF, tile_x=list(TILE_X), tile_z=list(TILE_Z),
               beam=list(BEAM), pitch=PITCH, panel=[PANEL_W, PANEL_H, PANEL_T], yc=YC,
               pwr=[PWR_X0, PWR_X1, PWR_W, PWR_H])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_Leonidas": leonidas_paint.paint(maps, geo, "new")[0],
        "RM_Leonidas_D": leonidas_paint.paint(maps, geo, "damaged")[0],
        "RM_Leonidas_D1": leonidas_paint.paint(maps, geo, "hulk")[0],
        "RM_LeonidasHC": leonidas_paint.paint(maps, geo, "hc")[0],
        "RM_LeonidasHC_D": leonidas_paint.paint(maps, geo, "hc_damaged")[0],
        "RM_LeonidasTyre": leonidas_paint.tyre_texture(),
        "RM_LeonidasTyre_D": leonidas_paint.tyre_texture(damaged=True),
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask", "noise"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(body + treads, 35.0)
    by = {o.name: o for o in body + treads}

    # the damaged model's beam bone is 0.45 units lower and 0.2 further forward: the array sags on its mount
    w2, w2d = Vector(piv["WEAPON02"]["wt"]), Vector(dpiv["WEAPON02"]["wt"])
    # (pitched 9 degrees down about the face centre, the face centre moved onto the damaged bone)
    sag = Matrix.Translation(w2d) @ Matrix.Rotation(math.radians(9.0), 4, "Y") @ Matrix.Translation(-w2)

    hc02_d = rmlib.copy_object(by["HOUSECOLOR02"], "HOUSECOLOR02_D")
    rmlib.drop_groups(hc02_d, DROP_DAMAGED)

    def parts(texture, hc_texture, tyre_texture, chassis, body_bone, damaged=False):
        tx = texture + ".tga"
        em = dict(transform=sag) if damaged else {}
        p = [dict(object=chassis, name=body_bone, bone=body_bone, kind="body", texture=tx),
             dict(object=by["WHEELS"], name="WHEELS", bone=body_bone, kind="body", texture=tx),
             dict(object=by["EMITTER"], name="EMITTER", bone=body_bone, kind="body", texture=tx, **em),
             dict(object=by["MOUNT"], name="MOUNT", bone=body_bone, kind="body", texture=tx),
             dict(object=by["POWER"], name="POWER", bone=body_bone, kind="body", texture=tx),
             dict(object=by["BIN"], name="BIN", bone=body_bone, kind="body", texture=tx),
             dict(object=by["SENSOR"], name="SENSOR", bone=body_bone, kind="body", texture=tx),
             dict(object=by["TREADSL"], name="TREADSL", bone="TREADSL", kind="tread", texture=tyre_texture + ".tga"),
             dict(object=by["TREADSR"], name="TREADSR", bone="TREADSR", kind="tread", texture=tyre_texture + ".tga"),
             dict(object=by["HOUSECOLOR01"], name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor",
                  texture=hc_texture + ".tga"),
             dict(object=by["HOUSECOLOR01B"], name="HOUSECOLOR01B", bone="HOUSECOLOR01", kind="housecolor",
                  texture=hc_texture + ".tga", **em),
             dict(object=hc02_d if damaged else by["HOUSECOLOR02"], name="HOUSECOLOR02", bone="HOUSECOLOR02",
                  kind="housecolor",
                  texture=hc_texture + ".tga"),
             # the damaged model has no HOUSECOLOR03 bone: the tarps hang on HOUSECOLOR01 there
             dict(object=by["HOUSECOLOR03"], name="HOUSECOLOR03", bone="HOUSECOLOR01" if damaged else "HOUSECOLOR03",
                  kind="housecolor", texture=hc_texture + ".tga")]
        return p

    report = []
    # intact: the body parts on BOX01 (EA's body bone), tyre treads on TREADSL / TREADSR, team colour on its bones
    n = rmlib.export_w3d(os.path.join(out_w3d, "avthundrblt.w3d"), "AVTHUNDRBLT", orig["AVTHUNDRBLT"].pivots,
                         parts("RM_Leonidas", "RM_LeonidasHC", "RM_LeonidasTyre", by["CHASSIS"], "BOX01"))
    report.append(("avthundrblt", n))
    # damaged (REALLYDAMAGED and RUBBLE): scorched, two armour tiles gone, the array sagging (on CHASSIS here)
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, DROP_DAMAGED)
    n = rmlib.export_w3d(os.path.join(out_w3d, "avthundrblt_d.w3d"), "AVTHUNDRBLT_D", orig["AVTHUNDRBLT_D"].pivots,
                         parts("RM_Leonidas_D", "RM_LeonidasHC_D", "RM_LeonidasTyre_D", ch_d, "CHASSIS", damaged=True))
    report.append(("avthundrblt_d", n))
    # hulk (DeadMicrowaveHulk): burnt out, on its rims (DROP lower), most tiles, the array, power module and bin gone
    ch_h = rmlib.copy_object(by["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, DROP_HULK)
    down = Matrix.Translation((0.0, 0.0, -DROP * S))
    tx = "RM_Leonidas_D1.tga"
    hulk = [dict(object=ch_h, name="BOX01", bone="BOX01", kind="body", texture=tx, transform=down),
            dict(object=by["MOUNT"], name="MOUNT", bone="BOX01", kind="body", texture=tx, transform=down),
            dict(object=by["SENSOR"], name="SENSOR", bone="BOX01", kind="body", texture=tx, transform=down),
            dict(object=by["RIMS"], name="RIMS", bone="BOX01", kind="body", texture=tx,
                 transform=Matrix.Translation((0.0, -RIM_OFF * S, 0.0)))]
    n = rmlib.export_w3d(os.path.join(out_w3d, "avthundrblt_d1.w3d"), "AVTHUNDRBLT_D1", orig["AVTHUNDRBLT_D1"].pivots,
                         hulk)
    report.append(("avthundrblt_d1", n))

    # debris of OCL_MicrowaveTankDeath (all with bones, like EA's): D2 the array (EA's "LID"), lying face up, centred
    # on the LID bone; D3 the stowage bin on its BOX01 bone; D4 the power module on its BOX01 bone
    def to_point(obj_names, dst, rot=Matrix()):
        objs = [by[n_] for n_ in obj_names]
        lo = Vector((min(min((o.matrix_world @ v.co)[i] for v in o.data.vertices) for o in objs) for i in range(3)))
        hi = Vector((max(max((o.matrix_world @ v.co)[i] for v in o.data.vertices) for o in objs) for i in range(3)))
        return Matrix.Translation(dst) @ rot @ Matrix.Translation(-(lo + hi) / 2)

    d2p = {p["name"]: p for p in w3dwrite.world_pivots([dict(p) for p in orig["AVTHUNDRBLT_D2"].pivots])}
    rot = Matrix.Rotation(-(math.pi / 2 - PITCH), 4, "Y")      # face normal -> up
    t2 = to_point(["EMITTER", "HOUSECOLOR01B"], Vector(d2p["LID"]["wt"]), rot)
    deb = [dict(object=by["EMITTER"], name="LID", bone="LID", kind="body", texture=tx, transform=t2),
           dict(object=by["HOUSECOLOR01B"], name="LIDPANEL", bone="LID", kind="body", texture=tx, transform=t2)]
    n = rmlib.export_w3d(os.path.join(out_w3d, "avthundrblt_d2.w3d"), "AVTHUNDRBLT_D2", orig["AVTHUNDRBLT_D2"].pivots, deb)
    report.append(("avthundrblt_d2", n))
    for fname, model, obj in (("avthundrblt_d3", "AVTHUNDRBLT_D3", "BIN"), ("avthundrblt_d4", "AVTHUNDRBLT_D4", "POWER")):
        dp = {p["name"]: p for p in w3dwrite.world_pivots([dict(p) for p in orig[model].pivots])}
        t = to_point([obj], Vector(dp["BOX01"]["wt"]))
        deb = [dict(object=by[obj], name="BOX01", bone="BOX01", kind="body", texture=tx, transform=t)]
        n = rmlib.export_w3d(os.path.join(out_w3d, fname + ".w3d"), model, orig[model].pivots, deb)
        report.append((fname, n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-leonidas.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "leonidas.blend"))


main()
