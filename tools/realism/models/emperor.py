"""Type 99A Command (ZTZ-99A command tank, the comic twin-gun way) for the realism mod: replaces the look of the Tank
general's Emperor Overlord (Tank_ChinaTankEmperor, W3DOverlordTankDraw).

    blender -b --factory-startup --python emperor.py -- --orig <dir with nvovrlrdt*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/:
    nvovrlrdt.w3d      the tank (NONE), with its looping animation NVOVRLRDT (REDLIGHT01 blinks, frames 15-59)
    nvovrlrdt_d.w3d    REALLYDAMAGED (animation NVOVRLRDT_D, the same blink)
    nvovrlrdt_d1.w3d   RUBBLE: sunk and burnt out, the turret dropped onto the hull (its bone is 0.9 m lower), the
                       left gun broken off, the right gun drooping, the command mast snapped
<out>/Art/Textures/RM_Type99ACmd*.dds (one atlas: hull, turret, command module), RM_Type99ACmdTrack*.dds and
<out>/build-report-emperor.txt. Previews and the scene in <out>/preview-emperor.
The hulk and the debris are the Overlord's files (nvovrlrd_d1..d4, OCL_ChinaTankOverlordDebris): built by overlord.py.

SAME TANK AS THE OVERLORD: the hull, skirts, running gear and tracks are overlord.py's (imported; the chassis and
tread bones of NVOvrlrdT are the Overlord's), S = 4.95 game units per metre as the Overlord (curve 4.51 for the
7.3 m hull, +9.8 %, inside the band; EA's gun bones are high). The Emperor's own bones decide the rest:
  * TURRET01 is 1.18 m behind the Overlord's (x = -5.85 units), so the turret is centred there and its bustle is
    shorter (0.63 m past the hull rear); all turret meshes hang on HANK (child of TURRET01), as EA's;
  * the guns lie on the MUZZLE bones' axes, wider apart than the Overlord's: left y = +1.73 m (BARREL01, MUZZLE02,
    HOUSECOLOR06), right y = -1.93 m (BARREL02, MUZZLE01, HOUSECOLOR05), z = 2.49 m. They sit in armoured outboard
    gun pods along the turret sides (EA's Emperor has such pods), 7.8 m from the ring to the muzzle;
  * FIREPOINT01 (where the Overlord's gattling add-on nvovrlrd_g attaches) is on the turret front, 3.20 m up: an
    armoured weapon-station plinth on the arrowhead armour carries it (empty, it reads as a remote-station ring);
  * SPEAKER01 (built in, always shown) is the command module on the bustle: an armoured shelter with amplifier
    vents, a satcom dish, four whips and a telescopic mast with two rings of horn loudspeakers, team-colour banners
    and the red beacon (REDLIGHT01, 6.9 m above the ground, where EA's is);
  * command fit on the turret: satcom dome, two long whips at the rear corners, a commander's cupola with the HMG.
Team colour: HOUSECOLOR05/06 (gun ends, on EA's bones), HOUSECOLOR03 (skirt stripe, CHASSIS01), HOUSECOLOR02 (pod
and bustle bands, HANK), HOUSECOLOR01 (mast banners and module band, SPEAKER01). Generic markings only.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
import rmlib  # noqa: E402
from rmlib import Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, \
    PAINT_GRILLE, PAINT_LIGHT  # noqa: E402
import w3d  # noqa: E402
import dds  # noqa: E402
import w3dwrite  # noqa: E402
import abrams_paint  # noqa: E402
import overlord as ov  # noqa: E402
import emperor_paint  # noqa: E402
from overlord import box_from, ycyl, mesh_of, keep_groups, append_anim  # noqa: E402

S = ov.S
M = Matrix.Scale(S, 4)
# ---- the Emperor's bones (world, metres)
TX = -5.850 / S                                   # TURRET01 x (turret frame origin)
GL_Y, GR_Y = 8.563 / S, -9.563 / S                # left (BARREL01 / MUZZLE02), right (BARREL02 / MUZZLE01) gun axes
GZ = 12.322 / S
MZ_L = 32.599 / S - TX                            # muzzle, turret frame
FP = Vector((0.193 / S - TX, 0.0, 15.857 / S))    # FIREPOINT01, turret frame
SPK = Vector((-13.212 / S, 0.038 / S, 13.538 / S))    # SPEAKER01, world
RED = Vector((-16.195 / S, 0.161 / S, 34.132 / S))    # REDLIGHT01, world
D1_DROP = (8.312 - 3.870) / S                     # RUBBLE: TURRET01 is this much lower

T_Z0, T_Z1 = ov.T_Z0, ov.T_Z1
BUSTLE_Z0, BUSTLE_Z1 = ov.BUSTLE_Z0, ov.BUSTLE_Z1
PLINTH_X, PLINTH_R = FP.x + 0.42, 0.90

# face groups (beyond overlord's)
G_ANT_T = 60
G_DOME = 61
G_HMG_E = 62
G_POD_ERA = {1: 63, -1: 64}
G_MAST_HI = 65
G_HORN_E = [66, 67, 68, 69]
G_DISH = 70
G_WHIP = 71
G_BEACON_E = 72
G_SMOKE_E = {1: 73, -1: 74}


def gy(s):
    return GL_Y if s > 0 else GR_Y


# ============================================================================================ turret (turret frame)
def cmd_turret(b):
    b.cyl((0.0, 0.0, ov.ROOF - 0.01), (0.0, 0.0, T_Z0 + 0.04), 1.30, seg=16, paint=PAINT_METAL)
    b.plan_z(outline([(1.40, 0.0), (1.40, 1.00), (1.12, 1.72), (-1.85, 1.72), (-1.95, 0.0)]), T_Z0,
             outline([(1.20, 0.0), (1.20, 0.95), (0.96, 1.62), (-1.80, 1.62), (-1.90, 0.0)]), T_Z1)
    b.plan_z(outline([(-1.50, 0.0), (-1.50, 1.55), (-2.85, 1.42), (-3.05, 1.10), (-3.05, 0.0)]), BUSTLE_Z0,
             outline([(-1.50, 0.0), (-1.50, 1.50), (-2.80, 1.38), (-3.00, 1.05), (-3.00, 0.0)]), BUSTLE_Z1)
    # the 99A's arrowhead wedge armour (oversized)
    b.plan_z([(1.30, -1.02), (2.40, 0.0), (1.30, 1.02)], T_Z0 + 0.06,
             [(1.15, -0.96), (2.12, 0.0), (1.15, 0.96)], T_Z1 - 0.04)
    # outboard gun pods: long armoured housings along the turret sides, tapered mantlets, ERA on top
    for s in (1, -1):
        y = gy(s)

        def ring(x, hy, hz):
            return [(x, y - hy, GZ - hz), (x, y + hy, GZ - hz), (x, y + hy, GZ + hz), (x, y - hy, GZ + hz)]
        b.loft([ring(-1.55, 0.30, 0.30), ring(-1.30, 0.40, 0.42), ring(1.00, 0.40, 0.42), ring(1.60, 0.32, 0.34),
                ring(1.95, 0.21, 0.23)])
        # the pod's mounting block under it, down to the turret base
        box_from(b, -1.00, 0.80, y - 0.34, y + 0.34, T_Z0 + 0.10, GZ - 0.40)
        b.group = G_POD_ERA[s]
        for k in range(4):
            x = 0.65 - k * 0.52
            b.box((x, y, GZ + 0.48), (0.44, 0.58, 0.12))
        b.group = G_SMOKE_E[s]
        box_from(b, -0.95, -1.45, y + 0.40 * s, y + 0.50 * s, GZ - 0.05, GZ + 0.12, PAINT_METAL)
        for k in range(3):
            x = -1.05 - k * 0.17
            b.cyl((x, y + 0.48 * s, GZ + 0.12), (x + 0.10, y + 0.60 * s, GZ + 0.30), 0.06, seg=5)
        b.group = 0
    # roof: commander's cupola with the HMG, gunner's and commander's sights
    zr = T_Z1
    cx, cy = -0.25, -0.95
    b.cyl((cx, cy, zr), (cx, cy, zr + 0.16), 0.40, seg=10)
    b.cyl((cx, cy, zr + 0.16), (cx, cy, zr + 0.22), 0.32, seg=10, paint=PAINT_METAL)
    for k in range(5):
        a = math.pi * 0.25 + k * math.pi * 0.30
        b.box((cx + 0.38 * math.cos(a), cy + 0.38 * math.sin(a), zr + 0.10), (0.08, 0.08, 0.07), PAINT_GLASS)
    b.group = G_HMG_E
    b.box((cx, cy, zr + 0.36), (0.12, 0.12, 0.28), PAINT_METAL)
    b.box((cx + 0.10, cy, zr + 0.52), (0.62, 0.16, 0.16))
    b.box((cx - 0.02, cy + 0.18, zr + 0.48), (0.30, 0.18, 0.22))
    b.cyl((cx + 0.40, cy, zr + 0.52), (cx + 1.30, cy, zr + 0.52), 0.035, seg=8, paint=PAINT_METAL)
    b.cyl((cx + 1.10, cy, zr + 0.52), (cx + 1.33, cy, zr + 0.52), 0.055, seg=8, paint=PAINT_BLACK)
    b.group = 0
    b.box((0.45, 0.95, zr + 0.14), (0.42, 0.36, 0.28))
    b.box((0.665, 0.95, zr + 0.16), (0.02, 0.28, 0.16), PAINT_GLASS)
    b.cyl((0.50, -0.45, zr), (0.50, -0.45, zr + 0.30), 0.15, seg=12)
    b.box((0.50, -0.45, zr + 0.40), (0.30, 0.28, 0.20))
    b.box((0.655, -0.45, zr + 0.40), (0.02, 0.22, 0.12), PAINT_GLASS)
    # weapon-station plinth at FIREPOINT01 (the gattling add-on sits on it): armoured octagon, bolted flange
    oc = lambda r: [(PLINTH_X + r * math.cos(a), r * math.sin(a))
                    for a in [math.pi / 8 + k * math.pi / 4 for k in range(8)]]
    b.plan_z(oc(PLINTH_R), zr - 0.06, oc(PLINTH_R - 0.08), FP.z - 0.05)
    b.cyl((FP.x + 0.48, 0.0, FP.z - 0.05), (FP.x + 0.48, 0.0, FP.z - 0.005), 0.66, seg=12, paint=PAINT_METAL)
    b.cyl((FP.x + 0.48, 0.0, FP.z - 0.006), (FP.x + 0.48, 0.0, FP.z - 0.002), 0.40, seg=8)
    # satcom dome and the long command whips at the rear corners
    b.group = G_DOME
    b.cyl((-1.25, 0.85, zr), (-1.25, 0.85, zr + 0.10), 0.34, seg=10)
    b.cyl((-1.25, 0.85, zr + 0.10), (-1.25, 0.85, zr + 0.34), 0.30, 0.12, seg=10)
    b.group = G_ANT_T
    for s in (1, -1):
        b.cyl((-1.65, s * 1.45, zr), (-1.65, s * 1.45, zr + 0.14), 0.06, seg=8, paint=PAINT_METAL)
        b.cyl((-1.65, s * 1.45, zr + 0.14), (-1.75, s * 1.52, zr + 2.40), 0.013, seg=4, paint=PAINT_BLACK)
    b.group = 0
    # bustle: rear rack and the stowage tube
    b.tube([(-3.05, -1.0, BUSTLE_Z0 + 0.05), (-3.15, -1.0, BUSTLE_Z0 + 0.10), (-3.15, 1.0, BUSTLE_Z0 + 0.10),
            (-3.05, 1.0, BUSTLE_Z0 + 0.05)], 0.025)
    b.cyl((-3.08, -0.55, BUSTLE_Z0 + 0.15), (-3.08, 0.55, BUSTLE_Z0 + 0.15), 0.10, seg=8)


def gun_e(b, y):
    """One 125 mm gun on its axis (turret frame): collar, thermal sleeve with clamps, fume extractor, muzzle;
    faces ahead of x = 4.4 are ov.G_GUNF (the rubble's broken-off part)."""
    z = GZ

    def seg(x0, x1, r0, r1=None, paint=PAINT_BODY, s=9):
        b.group = ov.G_GUNF if (x0 + x1) / 2 > 4.4 else 0
        caps = (x0 < 2.0 or x0 == 7.10 or paint != PAINT_BODY, x1 > MZ_L - 0.01 or paint != PAINT_BODY)
        b.cyl((x0, y, z), (x1, y, z), r0, r1, seg=s, paint=paint, caps=caps)
    seg(1.90, 2.60, 0.17)
    seg(2.60, 4.00, 0.125)
    for x in (2.95, 3.55):
        seg(x - 0.04, x + 0.04, 0.145, paint=PAINT_METAL)
    seg(4.00, 4.15, 0.125, 0.21)
    seg(4.15, 4.70, 0.21)
    seg(4.70, 4.85, 0.21, 0.12)
    seg(4.85, 7.10, 0.12)
    seg(7.10, MZ_L, 0.135)
    seg(MZ_L - 0.002, MZ_L + 0.002, 0.10, paint=PAINT_BLACK)
    b.group = ov.G_GUNF
    b.box((7.30, y, z + 0.17), (0.14, 0.10, 0.08), PAINT_METAL)
    b.group = 0


def gun_hc(y):
    b = Builder("HCGUN")
    b.group = ov.G_GUNF
    b.cyl((6.20, y, GZ), (7.05, y, GZ), 0.14, seg=9)
    b.cyl((7.25, y, GZ), (7.60, y, GZ), 0.15, seg=9)
    b.group = 0
    return b


def hc_turret():
    """HOUSECOLOR02 (HANK): bands on the gun pods' outer faces and on the bustle sides."""
    b = Builder("HC02")
    for s in (1, -1):
        y = gy(s) + s * 0.40
        box_from(b, -1.25, 0.95, y, y + s * 0.02, GZ + 0.16, GZ + 0.38)
        box_from(b, -1.60, -2.75, s * 1.56, s * 1.58, 2.30, 2.55)
    return b


# ============================================================================================ command module (world)
def W(x, y, z):
    """SPEAKER01-local metres -> world metres."""
    return (SPK.x + x, SPK.y + y, SPK.z + z)


MAST_X = RED.x - SPK.x


def command_module():
    b = Builder("SPEAKER")
    bb = outline([(0.85, 0.0), (0.85, 0.95), (0.65, 1.15), (-1.05, 1.15), (-1.15, 0.0)])
    bt = outline([(0.70, 0.0), (0.70, 0.85), (0.55, 1.02), (-0.95, 1.02), (-1.05, 0.0)])
    b.plan_z([W(x, y, 0)[:2] for x, y in bb], SPK.z, [W(x, y, 0)[:2] for x, y in bt], SPK.z + 0.66)
    for s in (1, -1):        # amplifier vents and side bins
        b.box(W(-0.15, s * 1.12, 0.30), (0.90, 0.08, 0.24), PAINT_GRILLE)
        b.box(W(0.30, s * 1.05, 0.22), (0.30, 0.18, 0.30))
    b.box(W(-1.10, 0.0, 0.33), (0.08, 1.20, 0.30), PAINT_GRILLE)
    # telescopic mast up to the beacon
    mx, my = MAST_X, RED.y - SPK.y
    b.cyl(W(mx, my, 0.64), W(mx, my, 0.78), 0.32, seg=10)
    b.cyl(W(mx, my, 0.78), W(mx, my, 2.00), 0.14, seg=8)
    b.cyl(W(mx, my, 1.98), W(mx, my, 2.06), 0.17, seg=8, paint=PAINT_METAL)
    b.group = G_MAST_HI
    b.cyl(W(mx, my, 2.06), W(mx, my, 3.20), 0.10, seg=8)
    b.cyl(W(mx, my, 3.18), W(mx, my, 3.24), 0.13, seg=8, paint=PAINT_METAL)
    b.cyl(W(mx, my, 3.24), W(mx, my, RED.z - SPK.z - 0.12), 0.075, seg=6)
    b.group = 0
    for s in (1, -1):        # braces
        b.cyl(W(mx + 0.60 * s, my, 0.66), W(mx, my, 1.40), 0.03, seg=4, paint=PAINT_METAL)
        b.cyl(W(mx, my + 0.60 * s, 0.66), W(mx, my, 1.40), 0.03, seg=4, paint=PAINT_METAL)
    # two rings of horn loudspeakers (big ones high, smaller ones turned 45 degrees lower)
    for ri, (zh, r0, r1, ln, a0) in enumerate(((3.55, 0.13, 0.38, 0.68, 0.0), (2.70, 0.10, 0.28, 0.52, 45.0))):
        for k in range(4):
            b.group = G_HORN_E[k] if ri == 0 else G_MAST_HI
            a = math.radians(a0 + 90 * k)
            d = Vector((math.cos(a), math.sin(a), -0.10)).normalized()
            p0 = Vector(W(mx, my, zh))
            b.cyl(tuple(p0 + d * 0.10), tuple(p0 + d * ln), r0, r1, seg=8, caps=(False, False))
            b.cyl(tuple(p0 + d * (ln - 0.01)), tuple(p0 + d * (ln + 0.005)), r1 * 0.85, seg=8, paint=PAINT_BLACK)
        b.group = G_MAST_HI
        b.box(W(mx, my, zh), (0.32, 0.32, 0.28))
    b.group = G_BEACON_E
    rz = RED.z - SPK.z
    b.cyl(W(mx, my, rz - 0.14), W(mx, my, rz - 0.08), 0.12, seg=8, paint=PAINT_METAL)
    b.cyl(W(mx, my, rz - 0.08), W(mx, my, rz + 0.10), 0.09, seg=8, paint=PAINT_LIGHT)
    b.cyl(W(mx, my, rz + 0.10), W(mx, my, rz + 0.14), 0.10, seg=8, paint=PAINT_METAL)
    b.group = 0
    # banner frames (left and right of the mast)
    for s in (1, -1):
        b.cyl(W(mx, my, 1.70), W(mx, my + s * 1.00, 1.70), 0.025, seg=4, paint=PAINT_METAL)
        b.cyl(W(mx, my + s * 1.00, 1.70), W(mx, my + s * 1.00, 1.10), 0.025, seg=4, paint=PAINT_METAL)
    # satcom dish on the module front, tilted up
    b.group = G_DISH
    p = Vector(W(0.30, -0.45, 0.66))
    d = Vector((0.55, -0.25, 0.80)).normalized()
    b.cyl(tuple(p), tuple(p + Vector((0, 0, 0.18))), 0.06, seg=8, paint=PAINT_METAL)
    q = p + Vector((0, 0, 0.20))
    b.cyl(tuple(q), tuple(q + d * 0.18), 0.05, 0.46, seg=10)
    b.cyl(tuple(q + d * 0.18), tuple(q + d * 0.45), 0.02, seg=6, paint=PAINT_METAL)
    # four whips on the module corners
    b.group = G_WHIP
    for sx, sy_ in ((0.55, 0.85), (0.55, -0.85), (-0.85, 0.85), (-0.85, -0.85)):
        b.cyl(W(sx, sy_, 0.66), W(sx, sy_, 0.78), 0.05, seg=8, paint=PAINT_METAL)
        b.cyl(W(sx, sy_, 0.78), W(sx * 1.04, sy_ * 1.04, 2.70), 0.012, seg=4, paint=PAINT_BLACK)
    b.group = 0
    return b


def hc_module():
    """HOUSECOLOR01 (SPEAKER01): the two mast banners and a band round the module's sides."""
    b = Builder("HC01")
    mx, my = MAST_X, RED.y - SPK.y
    b.group = G_MAST_HI
    for s in (1, -1):
        box_from(b, SPK.x + mx - 0.015, SPK.x + mx + 0.015, SPK.y + my + s * 0.17, SPK.y + my + s * 0.98,
                 SPK.z + 1.12, SPK.z + 1.66)
    b.group = 0
    for s in (1, -1):
        box_from(b, SPK.x + 0.55, SPK.x - 0.95, SPK.y + s * 1.03, SPK.y + s * 1.05, SPK.z + 0.48, SPK.z + 0.62)
    return b


def muzzle_flash(x, y, z):
    b = Builder("FLASH")
    x0, x1, h = x * S, (x + 3.2) * S, 0.9 * S
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for d in ((0, 1, 0), (0, 0, 1)):
        q = [(x0, y * S - d[1] * h * 0.4, z * S - d[2] * h * 0.4), (x1, y * S - d[1] * h, z * S - d[2] * h),
             (x1, y * S + d[1] * h, z * S + d[2] * h), (x0, y * S + d[1] * h * 0.4, z * S + d[2] * h * 0.4)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


def redlight_glow():
    b = Builder("GLOW")
    c = RED * S
    h = 0.40 * S
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for ax in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        a = Vector(ax)
        u = Vector((0, 0, 1)) if ax != (0, 0, 1) else Vector((1, 0, 0))
        v = a.cross(u)
        q = [tuple(c - u * h - v * h), tuple(c + u * h - v * h), tuple(c + u * h + v * h), tuple(c - u * h + v * h)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ main
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--samples", type=int, default=48)
    args = ap.parse_args(argv)

    names = ("NVOVRLRDT", "NVOVRLRDT_D", "NVOVRLRDT_D1")
    orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in names}
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-emperor")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    # ---------------------------------------------------------------- geometry (bake order = emperor_paint ids)
    ch = Builder("CHASSIS")
    ov.hull(ch)
    ov.skirts(ch)
    ov.running_gear(ch)
    tu = Builder("TURRET")
    cmd_turret(tu)
    gb = Builder("GUN")
    gun_e(gb, GR_Y)
    MT = M @ Matrix.Translation((TX, 0.0, 0.0))          # turret frame -> world game units
    objs = [ch.to_object(M, cleanup=False), tu.to_object(MT, cleanup=False), gb.to_object(MT, cleanup=False),
            command_module().to_object(M, cleanup=False), hc_turret().to_object(MT, cleanup=False),
            ov.housecolor_hull().to_object(M, cleanup=False), gun_hc(GR_Y).to_object(MT, cleanup=False),
            hc_module().to_object(M, cleanup=False)]
    O = {o.name: o for o in objs}
    trk = {}
    for s in (1, -1):
        f, r = ov.treads(s)
        trk[(s, "F")] = f.to_object(M)
        trk[(s, "R")] = r.to_object(M)
    flash_r = muzzle_flash(32.708 / S, -9.585 / S, 12.333 / S).to_object(Matrix(), cleanup=False)
    flash_l = muzzle_flash(32.708 / S, 8.545 / S, 12.333 / S).to_object(Matrix(), cleanup=False)
    glow = redlight_glow().to_object(Matrix(), cleanup=False)

    # ---------------------------------------------------------------- bake and paint
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, tx=TX, gl_y=GL_Y, gr_y=GR_Y, gz=GZ, muzzle_x=MZ_L + TX, roof=ov.ROOF, t_z1=T_Z1,
               hull_f=ov.HULL_F, hull_r=ov.HULL_R, skirt=[ov.SKIRT_Y0, ov.SKIRT_Z0, ov.SKIRT_Z1], spk=list(SPK),
               red=list(RED), mast_x=MAST_X, fp=list(FP), plinth=[PLINTH_X, PLINTH_R])
    bpy.ops.object.select_all(action="DESELECT")
    rmlib.atlas_unwrap(objs)
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=36.0)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    prefix = "RM_Type99ACmd"
    for suffix, var in (("", "new"), ("_D", "damaged"), ("_D1", "hulk"), ("HC", "hc"), ("HC_D", "hc_damaged")):
        img = emperor_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, prefix + suffix + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, prefix + suffix + ".png"), img)
    for k in ("ao", "light"):
        rmlib.save_png(os.path.join(out_prev, f"bake_{k}.png"), np.clip(maps[k], 0, 1))
    for name, dmg in ((prefix + "Track", False), (prefix + "Track_D", True)):
        img = abrams_paint.track_texture(damaged=dmg)
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(objs + list(trk.values()), 35.0)
    I = Matrix()
    across = Matrix.Translation((0.0, (GL_Y - GR_Y) * S, 0.0))     # right gun -> left gun
    report = []

    def write(fname, model, meshes):
        path = os.path.join(out_w3d, fname + ".w3d")
        w3dwrite.write(path, model, orig[model].pivots, meshes)
        report.append((fname, sum(len(m["tris"]) for m in meshes if m["kind"] != "fx")))
        return path

    def blink(path, model):
        pv = orig[model].pivots
        ri = next(i for i, p in enumerate(pv) if p["name"] == "REDLIGHT01")
        # EA's: on at frames 0-14, off 15-29, on 30-44, off 45-59 (bit channel 15..59, default on)
        append_anim(path, model, 61, vis=[(ri, 15, 59, [1 if 30 <= f <= 44 else 0 for f in range(15, 60)], 1)])

    def tank(model, tex, hc, trk_tex, chassis, turret_o, module, hc03):
        pv = orig[model].pivots
        m = [mesh_of([(chassis, I)], "CHASSIS01", "CHASSIS01", "body", tex),
             mesh_of([(turret_o, I)], "HANK", "HANK", "body", tex),
             mesh_of([(module, I)], "SPEAKER01", "SPEAKER01", "body", tex),
             mesh_of([(O["GUN"], across)], "BARREL01", "BARREL01", "body", tex),
             mesh_of([(O["GUN"], I)], "BARREL02", "BARREL02", "body", tex),
             mesh_of([(O["HCGUN"], across)], "HOUSECOLOR06", "HOUSECOLOR06", "housecolor", hc),
             mesh_of([(O["HCGUN"], I)], "HOUSECOLOR05", "HOUSECOLOR05", "housecolor", hc),
             mesh_of([(O["HC02"], I)], "HOUSECOLOR02", "HANK", "housecolor", hc),
             mesh_of([(hc03, I)], "HOUSECOLOR03", "CHASSIS01", "housecolor", hc),
             mesh_of([(O["HC01"], I)], "HOUSECOLOR01", "SPEAKER01", "housecolor", hc),
             mesh_of([(glow, I)], "REDLIGHT01", "REDLIGHT01", "fx", "PMredlight.tga"),
             mesh_of([(flash_r, I)], "MUZZLEFX01", "MUZZLEFX01", "fx", "EXTnkMzl01.tga"),
             mesh_of([(flash_l, I)], "MUZZLEFX02", "MUZZLEFX02", "fx", "EXTnkMzl01.tga")]
        for (side, half), want in (((1, "F"), "TREADSL03"), ((1, "R"), "TREADSL04"),
                                   ((-1, "F"), "TREADSR01\t01"), ((-1, "R"), "TREADSR02\t01")):
            bn = next(p["name"] for p in pv if p["name"] == want)
            m.append(mesh_of([(trk[(side, half)], I)], bn, bn, "tread", trk_tex))
        return m

    p = write("nvovrlrdt", "NVOVRLRDT", tank("NVOVRLRDT", prefix + ".tga", prefix + "HC.tga", prefix + "Track.tga",
                                             O["CHASSIS"], O["TURRET"], O["SPEAKER"], O["HC03"]))
    blink(p, "NVOVRLRDT")

    # ---------------------------------------------------------------- REALLYDAMAGED: panels, whips, a horn gone
    ch_d = rmlib.copy_object(O["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {ov.G_SKIRT[1][2], ov.G_SKIRT[-1][5], ov.G_DRUMS})
    hc03_d = rmlib.copy_object(O["HC03"], "HC03_D")
    rmlib.drop_groups(hc03_d, {ov.G_SKIRT[1][2], ov.G_SKIRT[-1][5]})
    tu_d = rmlib.copy_object(O["TURRET"], "TURRET_D")
    rmlib.drop_groups(tu_d, {G_ANT_T, G_POD_ERA[-1], G_SMOKE_E[1]})
    md_d = rmlib.copy_object(O["SPEAKER"], "SPEAKER_D")
    rmlib.drop_groups(md_d, {G_HORN_E[1], G_WHIP, G_DISH})
    p = write("nvovrlrdt_d", "NVOVRLRDT_D", tank("NVOVRLRDT_D", prefix + "_D.tga", prefix + "HC_D.tga",
                                                 prefix + "Track_D.tga", ch_d, tu_d, md_d, hc03_d))
    blink(p, "NVOVRLRDT_D")

    # ---------------------------------------------------------------- RUBBLE: sunk, turret dropped, mast snapped
    tex_h = prefix + "_D1.tga"
    drop = {ov.G_SKIRT[1][0], ov.G_SKIRT[1][3], ov.G_SKIRT[1][4], ov.G_SKIRT[-1][1], ov.G_SKIRT[-1][2],
            ov.G_SKIRT[-1][5], ov.G_DRUMS, ov.G_ERA_GLACIS}
    ch_h = rmlib.copy_object(O["CHASSIS"], "CHASSIS_H")
    rmlib.drop_groups(ch_h, drop)
    hc03_h = rmlib.copy_object(O["HC03"], "HC03_H")
    rmlib.drop_groups(hc03_h, drop)
    sink = Matrix.Translation((0.0, 0.0, -0.70 * S)) @ Matrix.Rotation(math.radians(2.5), 4, "X") \
        @ Matrix.Rotation(math.radians(-1.5), 4, "Y")
    tu_h = rmlib.copy_object(O["TURRET"], "TURRET_H")
    rmlib.drop_groups(tu_h, {G_ANT_T, G_HMG_E, G_DOME, G_POD_ERA[1], G_SMOKE_E[1], G_SMOKE_E[-1]})
    c = Vector((TX, 0.0, T_Z0)) * S
    knock = (Matrix.Translation(c + Vector((0.0, 0.0, -D1_DROP)) * S) @ Matrix.Rotation(math.radians(-9), 4, "Z")
             @ Matrix.Rotation(math.radians(3), 4, "X") @ Matrix.Rotation(math.radians(-2), 4, "Y")
             @ Matrix.Translation(-c))
    stub = rmlib.copy_object(O["GUN"], "GUN_STUB")
    rmlib.drop_groups(stub, {ov.G_GUNF})
    pivot = Vector((TX + 1.9, GR_Y, GZ)) * S
    droop = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(7), 4, "Y") @ Matrix.Translation(-pivot)
    md_h = rmlib.copy_object(O["SPEAKER"], "SPEAKER_H")
    rmlib.drop_groups(md_h, {G_MAST_HI, G_BEACON_E, G_WHIP, G_DISH} | set(G_HORN_E))
    write("nvovrlrdt_d1", "NVOVRLRDT_D1", [
        mesh_of([(ch_h, sink), (hc03_h, sink)], "CHASSIS", "CHASSIS", "body", tex_h),
        mesh_of([(o, sink) for o in trk.values()], "TRACKS", "CHASSIS", "body", prefix + "Track_D.tga"),
        mesh_of([(tu_h, knock), (O["HC02"], knock), (stub, knock @ across)], "HANK", "HANK", "body", tex_h),
        mesh_of([(md_h, knock)], "SPEAKER01", "SPEAKER01", "body", tex_h),
        mesh_of([(O["GUN"], knock @ droop)], "BARREL02", "BARREL02", "body", tex_h),
        mesh_of([(O["HCGUN"], knock @ droop)], "HOUSECOLOR05", "HOUSECOLOR05", "housecolor", prefix + "HC_D.tga")])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-emperor.txt"), "w") as f:
        f.write(f"Type 99A Command (twin-gun) on the Emperor Overlord: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "emperor.blend"))


if __name__ == "__main__":
    main()
