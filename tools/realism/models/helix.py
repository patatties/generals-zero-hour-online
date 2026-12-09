"""Z-8 (Changhe Z-8, the Chinese SA 321 Super Frelon family) for the realism mod: replaces the look of the China Helix
and its three add-ons (gattling cannon, propaganda speaker, battle bunker).

    blender -b --factory-startup --python helix.py -- --orig <dir with nvhelix*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvhelix.w3d (ChinaVehicleHelix, Boss_, Infa_, Nuke_, Tank_), nvhelix_d.w3d (REALLYDAMAGED,
RUBBLE), nvhelix_d2.w3d (the crashed hull HelixRubbleHull), nvhelix_prop.w3d (the main rotor flying off:
HelixBlades), nvhelix_g.w3d / _gd.w3d (ChinaHelixGattlingCannon), nvhelix_s.w3d / _sd.w3d (ChinaHelixPropagandaTower),
nvhelix_b.w3d / _bd.w3d (ChinaHelixBattleBunker), <out>/Art/Textures/RM_Z8*.dds, <out>/build-report-helix.txt and
previews in <out>/preview-helix (bake, texture PNGs, helix.blend, and posed W3D files for checking: the rotors where
the animation puts them and the add-ons together with the helicopter; never packed).

What the game does with these files (EA's INI):
  * W3DOverlordAircraftDraw: DefaultConditionState Model NVHELIX, Animation NVHELIX.NVHELIX LOOP (MOVING inherits it:
    ParticleSysBone SMOKE01/02 HelixExhaust, ParticlesAttachedToAnimatedBones = Yes); REALLYDAMAGED and RUBBLE
    NVHELIX_D with NVHELIX_D.NVHELIX_D LOOP; only RUBBLE SPECIAL_DAMAGED (the wreck burning on the ground for about a
    second) shows NVHELIX_D in its base pose. WeaponFireFXBone Muzzle03, WeaponMuzzleFlash TurretFX03 (the minigun),
    HideSubObject BombWing (ShowSubObjects BombWing with Upgrade_HelixNapalmBomb: stub wings, bombs leave from
    WEAPONA01/02). The add-ons are separate objects (W3DDependencyModelDraw, AttachToBoneInContainer CHASSISBONE, the
    origin): they are built in the helicopter's model space.
  * EA's Helix is a coaxial (Ka-29 like) design: PROPELLER01 (lower hub, z 20.1) and PROPELLER02 (upper, z 23.9,
    turned upside down) spin about their own z in EA's 16-frame loop. The Z-8 has one six-blade main rotor and a
    five-blade tail rotor; its hub is 1.4 units over EA's lower hub and 8.3 behind it. w3dwrite writes no
    animations, so this script adds its own NVHELIX / NVHELIX_D (keys computed here, nothing copied): every frame
    PROPELLER01 is carried down onto the Z-8's mast and turns about the mast (one turn per 16 frames, clockwise from
    above as the real rotor); PROPELLER02 is carried to the tail rotor hub on the left of the fin, turned to face
    sideways and spins about the tail rotor shaft (two turns per 16 frames). The blades hang on the child bones
    (NVHELIX_PROPS01: main blades; the tail blades are on PROPELLER02 with its hub). SMOKE01/02 (engine exhaust
    smoke) are carried to the two front engines' exhausts, and in _D SMOKE03-06 onto the airframe too. The hierarchy
    stays EA's (bonecheck); the meshes are written so that the animation's frame 0 shows them in place. A state or
    tool without the animation (render.py, cameo.py, RUBBLE SPECIAL_DAMAGED) shows the rotor hub 9.6 units above the
    mast and the tail rotor lying flat above it (see the build report).
  * NVHELIX_PROP (HelixBlades): one bone PROPELLER02 (upside down at the origin), its own loop spinning it: the main
    rotor head with six broken blades. NVHELIX_D2 (HelixRubbleHull): the crashed hull on bone HULL (EA's hull is the
    airframe re-hung on a tilted bone; ours too: the airframe moved by the CHASSIS -> HULL difference, the tail boom
    broken off), no animation. NVHELIX_G/_GD: a chin turret (TURRET01 yaw, TURRETEL pitch) with twin six-barrel
    gattlings; BARREL01/02 spin about their x in our NVHELIX_G(_GD) loop (11.25 degrees a frame, opposite senses; the
    INI plays it slowed down while firing), HOUSECOLORUP01/02 team-colour clamp rings on the barrels, MUZZLEFX01/02
    flashes. NVHELIX_S/_SD: loudspeaker arrays on outriggers from the sponsons (SPEAKERUP01/02) with red beacons
    (REDLIGHT05/06, blinking: our NVHELIX_S(_SD) loop hides them frames 8-14 as EA's). NVHELIX_B/_BD: armoured
    fighting compartments with firing slits on both cabin sides (BUNKER01). Speakers: three horns facing out on a
    post beside the front cabin, under the beacon, the amplifier box between post and cabin wall.

Built in metres: x forward with 0 on the main rotor axis, y left, z up from the ground (the wheels stand on z = 0,
game z -2.0). S = 4.80 game units per metre: NOT the aircraft curve (2.36 for D = 23.0 m) but EA's Helix size, by the
owner's decision: the main rotor (18.9 m) is 90.7 units across, EA's coaxial blades sweep ~91-97; the airframe
(fuselage 19.4 m) is 93 units long (EA's 71 body + its rotor disc ~92 overall; ours 110 with the tail rotor). The
rotor axis is at game x -9.0 (EA's hub at -0.75), which puts the nose front over EA's gun bones (minigun x 27.1,
gattling turret x 25.7): the minigun in a ball low on the nose front, the gattlings in a chin turret under it (its
fairing reaches up into the chin); no nose stretch. The bomb-wing tips (WEAPONA01/02, x -9.2) are just ahead of the
sponsons: stub wings from the cabin sides over the windows. The speakers' bones are beside the front cabin (post on
an outrigger), the bunker's bone on the cabin side ahead of the sponsons (compartments 0.9..4.15 m).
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
import helix_paint  # noqa: E402
from rmlib import (Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, PAINT_RUBBER, PAINT_LIGHT,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP)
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

FILES = ("NVHELIX", "NVHELIX_D", "NVHELIX_D2", "NVHELIX_PROP", "NVHELIX_G", "NVHELIX_GD", "NVHELIX_S", "NVHELIX_SD",
         "NVHELIX_B", "NVHELIX_BD")


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in FILES}
WP = {n: {p["name"].upper(): p for p in w3dwrite.world_pivots([dict(p) for p in orig[n].pivots])} for n in FILES}

S = 4.80                     # game units per metre: EA's Helix size (owner), main rotor 90.7 (EA's ~91)
X0 = -9.0                    # game x of the main rotor axis (the nose front over EA's gun bones)
G0 = -2.0                    # game z of the ground (the wheels)
M = Matrix.Translation((X0, 0.0, G0)) @ Matrix.Scale(S, 4)
NOSE_X0, NOSE_K = 3.6, 1.0   # (no nose stretch at this size)
BROKEN_Z = -60.0             # the broken rotor is baked this far under the origin
HUB = Vector((0.0, 0.0, 4.70))           # main rotor hub (real: 4.94 m to the top of the head)
TILT = math.radians(3.0)                 # the mast leans forward
R_MAIN, R_TAIL = 9.45, 2.0               # rotor radii
TR = Vector((-11.60, 0.42, 4.66))        # tail rotor hub (left of the fin)
FRAMES = 16


def game(p):
    return Vector((X0 + p[0] * S, p[1] * S, G0 + p[2] * S))


def met(v):
    return Vector(((v[0] - X0) / S, v[1] / S, (v[2] - G0) / S))


def bone(f, name):
    return Vector(WP[f][name]["wt"])


def wx(x):
    return NOSE_X0 + (x - NOSE_X0) * NOSE_K if x > NOSE_X0 else x


def warp(b):
    for v in b.bm.verts:
        v.co.x = wx(v.co.x)


def bmat(p):
    q = p["wq"]
    return Matrix.Translation(p["wt"]) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()


def lmat(p):
    q = p["q"]
    return Matrix.Translation(p["t"]) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()


# face groups (< 64: the ids bake stores group / 64)
G_SPON_L, G_SPON_R, G_GEAR_L, G_GEAR_R, G_GEAR_N, G_STAB, G_FIN, G_BOOM_AFT, G_ANT, G_NOSE = range(1, 11)
G_BLADE = 20                                             # + blade (6)
G_HC_FAIR, G_HC_SPON_L, G_HC_SPON_R, G_HC_BAND, G_HC_FIN = range(40, 45)
G_SPK_L, G_SPK_R, G_BK, G_BK_PLATE, G_SPK_HORN, G_WING_L, G_WING_R, G_GAT_SHROUD = range(50, 58)

# bake order = helix_paint's OBJ_* ids
OBJ_NAMES = ("CHASSIS", "PROPELLER01", "NVHELIX_PROPS01", "PROPELLER02", "HOUSECOLOR01", "BOMBWING", "MINIGUN",
             "TURRET01", "TURRETEL", "BARREL", "HCUP", "SPEAKERS", "BUNKER", "BROKEN", "HC2")


# ============================================================================================ shapes
def se_ring(x, W, zb, zt, n=32, e=5.0, yc=0.0):
    pts = []
    zc, H = (zt + zb) / 2, (zt - zb) / 2
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        pts.append((x, yc + W * math.copysign(abs(ca) ** (2 / e), ca), zc + H * math.copysign(abs(sa) ** (2 / e), sa)))
    return pts


def se_point(a, W, zb, zt, e):
    ca, sa = math.cos(a), math.sin(a)
    zc, H = (zt + zb) / 2, (zt - zb) / 2
    return W * math.copysign(abs(ca) ** (2 / e), ca), zc + H * math.copysign(abs(sa) ** (2 / e), sa)


def a_of_z(z, zb, zt, e):
    zc, H = (zt + zb) / 2, (zt - zb) / 2
    t = max(-1.0, min(1.0, (z - zc) / H))
    return math.asin(math.copysign(abs(t) ** (e / 2), t))


def shell_top(b, secs, zs, e, k=14, off=0.012, t=0.02):
    """A thin solid over the top of superellipse sections (x, W, zb, zt) from height zs on the left to zs on the
    right, standing off..off+t proud (team-colour panels)."""
    rings = []
    for x, W, zb, zt in secs:
        a0 = a_of_z(zs, zb, zt, e)
        out, inn = [], []
        for i in range(k + 1):
            a = a0 + (math.pi - 2 * a0) * i / k
            ca, sa = math.cos(a), math.sin(a)
            y, z = se_point(a, W, zb, zt, e)
            ny = math.copysign(abs(ca) ** (2 / e - 1), ca) / W if abs(ca) > 1e-6 else 0.0
            nz = math.copysign(abs(sa) ** (2 / e - 1), sa) / ((zt - zb) / 2) if abs(sa) > 1e-6 else 0.0
            ln = math.hypot(ny, nz) or 1.0
            ny, nz = ny / ln, nz / ln
            inn.append((x, y + ny * off, z + nz * off))
            out.append((x, y + ny * (off + t), z + nz * (off + t)))
        rings.append(out + inn[::-1])
    b.loft(rings)


def foil(le, te, t, at, chord_dir, thick_dir):
    """Closed airfoil ring: leading edge at 'le', trailing edge at 'te' (along chord_dir from 'at'), thickness t."""
    at, cd, td = Vector(at), Vector(chord_dir), Vector(thick_dir)
    prof = [(0.0, 0.0), (0.06, 0.38), (0.28, 0.50), (0.65, 0.36), (1.0, 0.04), (1.0, -0.04), (0.65, -0.36),
            (0.28, -0.50), (0.06, -0.38)]
    return [tuple(at + cd * (le + (te - le) * f) + td * (d * t)) for f, d in prof]


def sec_at(secs, x):
    for a, b in zip(secs, secs[1:]):
        if b[0] <= x <= a[0]:
            t = (a[0] - x) / (a[0] - b[0])
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(1, len(a)))
    return secs[-1][1:] if x < secs[-1][0] else secs[0][1:]


# fuselage (design frame: the nose ahead of NOSE_X0 is stretched afterwards): x, half-width, bottom, top, exponent
FUSE = [(7.42, 0.10, 1.40, 1.70, 2.2), (7.32, 0.42, 1.12, 2.05, 2.5), (7.05, 0.72, 0.90, 2.40, 3.0),
        (6.60, 0.95, 0.74, 2.72, 3.5), (6.00, 1.08, 0.66, 2.93, 4.0), (5.20, 1.14, 0.62, 3.00, 4.5),
        (4.20, 1.16, 0.60, 3.02, 5.0), (-3.70, 1.16, 0.60, 3.02, 5.0), (-4.50, 1.13, 0.78, 3.02, 5.0),
        (-5.40, 1.02, 1.32, 3.00, 4.6), (-6.40, 0.80, 1.95, 3.02, 4.0), (-7.50, 0.56, 2.48, 3.12, 3.5)]
BOOM = [(-7.50, 0.56, 2.48, 3.12, 3.5), (-9.00, 0.42, 2.88, 3.36, 3.0), (-10.30, 0.33, 3.18, 3.66, 3.0),
        (-10.95, 0.24, 3.34, 3.88, 3.0)]
FAIR = [(3.25, 0.40, 2.88, 3.02), (3.00, 0.74, 2.88, 3.50), (2.55, 0.86, 2.88, 3.80), (0.90, 0.90, 2.88, 3.90),
        (-1.60, 0.90, 2.88, 3.90), (-2.80, 0.80, 2.88, 3.72), (-3.60, 0.56, 2.88, 3.36), (-4.15, 0.28, 2.88, 3.04)]
E_FAIR = 3.5
SPON_Y, SPON_W, SPON_ZB, SPON_ZT = 1.62, 0.48, 0.58, 1.40
SPON = [(-0.15, 0.25), (-0.45, 0.75), (-0.90, 1.0), (-3.10, 1.0), (-3.60, 0.72), (-3.95, 0.28)]
GEAR_M, GEAR_N = -1.60, 5.30             # main gear x, nose gear x (real, after the stretch)
WR_M, WR_N = 0.33, 0.30
CAB = (1.16, 0.60, 3.02)
SMOKE_T = {"SMOKE01": (-0.95, 1.02, 3.42), "SMOKE02": (-0.95, -1.02, 3.42)}


def fuselage(b):
    """(1) the lofted airframe in the design frame, its nose stretched (warp); (2) the round parts at their real x."""
    b.loft([se_ring(x, W, zb, zt, 32, e) for x, W, zb, zt, e in FUSE])
    b.group = G_BOOM_AFT
    b.loft([se_ring(x, W, zb, zt, 32, e) for x, W, zb, zt, e in BOOM])
    b.group = 0
    # engine and gearbox fairing on the cabin roof
    b.loft([se_ring(x, W, zb, zt, 24, E_FAIR) for x, W, zb, zt in FAIR])
    # cockpit roof hump and the windscreen frame centre post
    b.box((5.0, 0, 3.02), (1.4, 0.9, 0.06))
    warp(b)
    # front engines: intakes (dark, a metal lip, a grille) on the fairing's sloped front
    for s in (1, -1):
        y = s * 0.42
        b.cyl((3.02, y, 3.36), (2.70, y, 3.36), 0.22, seg=14, paint=PAINT_METAL, caps=(False, True))
        b.cyl((3.03, y, 3.36), (2.85, y, 3.36), 0.17, seg=12, paint=PAINT_BLACK)
        # exhausts on the fairing's sides (SMOKE01/02), turned out and a little down
        ex = Vector(SMOKE_T["SMOKE01" if s > 0 else "SMOKE02"])
        b.cyl((ex.x, s * 0.80, ex.z + 0.04), (ex.x - 0.05, s * 1.05, ex.z), 0.17, 0.19, seg=12, caps=(True, False))
        b.cyl((ex.x - 0.05, s * 1.04, ex.z), (ex.x - 0.05, s * 1.06, ex.z), 0.15, seg=12, paint=PAINT_BLACK)
        # the fairing's side vents
        b.box((1.4, s * 0.90, 3.40), (0.9, 0.03, 0.22), PAINT_GRILLE)
    # rear engine exhaust (third engine, behind the gearbox) and the oil cooler grille on top
    b.cyl((-3.35, 0, 3.40), (-3.95, 0, 3.58), 0.20, 0.22, seg=12, caps=(True, False))
    b.cyl((-3.93, 0, 3.575), (-3.97, 0, 3.585), 0.18, seg=12, paint=PAINT_BLACK)
    b.box((-1.9, 0, 3.90), (0.9, 0.60, 0.05), PAINT_GRILLE)
    # mast from the fairing up to the hub (on the airframe: it does not turn with the head)
    def tilt(p):
        return tuple(HUB + Matrix.Rotation(TILT, 3, "Y") @ Vector(p))
    b.cyl(tilt((0, 0, -0.92)), tilt((0, 0, -0.62)), 0.40, 0.24, seg=16)
    b.cyl(tilt((0, 0, -0.70)), tilt((0, 0, -0.20)), 0.17, seg=12, paint=PAINT_METAL)
    sponsons(b)
    tail(b)
    gear(b)
    nose_parts(b)
    # antennas, beacon, steps
    b.group = G_ANT
    b.box((-5.6, 0, 3.10), (0.40, 0.04, 0.30), PAINT_METAL)
    b.box((-2.0, 0.5, 0.56), (0.25, 0.03, 0.14), PAINT_METAL)
    b.cyl((-4.6, 0, 3.0), (-4.6, 0, 3.14), 0.08, seg=8, paint=PAINT_LIGHT)
    b.group = 0
    # rescue hoist over the sliding door (right front), door rail
    b.box((2.85, -1.26, 2.86), (0.60, 0.26, 0.24))
    b.cyl((2.85, -1.38, 2.72), (2.85, -1.38, 2.60), 0.07, seg=8, paint=PAINT_METAL)
    b.box((1.6, -1.17, 2.35), (2.6, 0.03, 0.05), PAINT_METAL)
    for s in (1, -1):
        b.box((wx(5.6), s * 1.13, 0.95), (0.30, 0.10, 0.05), PAINT_METAL)     # cockpit steps
        b.box((-3.9, s * 1.15, 2.75), (0.10, 0.05, 0.06), PAINT_LIGHT)        # formation light


def sponsons(b):
    """Sponsons at the rear of the cabin carrying the main gear."""
    for s, g in ((1, G_SPON_L), (-1, G_SPON_R)):
        b.group = g
        rings = []
        for x, k in SPON:
            zb = SPON_ZB + (SPON_ZT - SPON_ZB) * (1 - k) * 0.30
            zt = SPON_ZT - (SPON_ZT - SPON_ZB) * (1 - k) * 0.45
            rings.append(se_ring(x, SPON_W * k, zb, zt, 16, 3.0, s * (SPON_Y - SPON_W * (1 - k) * 0.8)))
        b.loft(rings)
    b.group = 0


def tail(b):
    """Fin (tail rotor pylon), the tail rotor gearbox on its left, the stabiliser on its right."""
    b.group = G_FIN
    b.loft([foil(-10.00, -12.05, 0.34, (0, 0, 3.30), (1, 0, 0), (0, 1, 0)),
            foil(-10.85, -12.15, 0.30, (0, 0, 4.66), (1, 0, 0), (0, 1, 0)),
            foil(-11.55, -12.45, 0.22, (0, 0, 6.28), (1, 0, 0), (0, 1, 0))])
    b.cyl((TR.x, 0.08, TR.z), (TR.x, TR.y - 0.12, TR.z), 0.24, 0.18, seg=12)
    b.cyl((-11.0, 0.10, 5.85), (-11.0, 0.10, 5.95), 0.07, seg=8, paint=PAINT_LIGHT)
    b.group = G_STAB
    b.loft([foil(-10.95, -11.75, 0.11, (0, -0.10, 4.30), (1, 0, 0), (0, 0, 1)),
            foil(-11.10, -11.70, 0.08, (0, -1.90, 4.30), (1, 0, 0), (0, 0, 1))])
    b.group = G_BOOM_AFT
    # tail skid / bumper under the boom
    b.cyl((-9.6, 0, 2.95), (-10.0, 0, 2.55), 0.05, seg=6, paint=PAINT_METAL)
    b.box((-10.05, 0, 2.52), (0.40, 0.12, 0.06), PAINT_METAL)
    b.group = 0


def gear(b):
    for s, g in ((1, G_GEAR_L), (-1, G_GEAR_R)):
        b.group = g
        y = s * 2.12
        b.cyl((GEAR_M + 0.15, s * 1.80, 0.70), (GEAR_M, y, WR_M), 0.08, seg=8, paint=PAINT_METAL)     # oleo
        b.cyl((GEAR_M, y - 0.22, WR_M), (GEAR_M, y + 0.22, WR_M), 0.05, seg=8, paint=PAINT_METAL)     # axle
        for dy in (-0.14, 0.14):
            wheel(b, GEAR_M, y + dy, 0.20, WR_M)
    b.group = G_GEAR_N
    b.cyl((GEAR_N + 0.1, 0, 0.66), (GEAR_N, 0, WR_N), 0.07, seg=8, paint=PAINT_METAL)
    b.cyl((GEAR_N, -0.22, WR_N), (GEAR_N, 0.22, WR_N), 0.045, seg=8, paint=PAINT_METAL)
    for dy in (-0.13, 0.13):
        wheel(b, GEAR_N, dy, 0.15, WR_N)
    b.group = 0


def wheel(b, x, y, w, r):
    b.ring_tube((x, r), r * 0.55, r, y - w / 2, y + w / 2, seg=16, paint=PAINT_RUBBER)
    b.cyl((x, y - w * 0.42, r), (x, y + w * 0.42, r), r * 0.56, seg=12, paint=PAINT_METAL)


MG = met(WP["NVHELIX"]["MINIGUN"]["wt"])                 # minigun pivot (metres)
MUZ = met(WP["NVHELIX"]["MUZZLE03"]["wt"])               # its muzzle
BALL = Vector((7.28, 0.0, 1.18))                         # the ball mount low on the nose front


def nose_parts(b):
    """The minigun's ball mount in the nose front (the gun itself is MINIGUN), a pitot pair, a nose light."""
    b.group = G_NOSE
    b.cyl((BALL.x - 0.24, 0, BALL.z), (BALL.x - 0.02, 0, BALL.z), 0.20, 0.22, seg=16)
    b.group = 0
    for s in (1, -1):
        b.cyl((wx(6.9), s * 0.62, 2.30), (wx(6.9) + 0.55, s * 0.62, 2.30), 0.025, 0.012, seg=6, paint=PAINT_METAL)
    b.cyl((wx(7.0), 0, 0.92), (wx(7.0), 0, 0.84), 0.12, seg=10, paint=PAINT_LIGHT)


def minigun():
    """MINIGUN (on its bone): the ball and a six-barrel gun from the ball to MUZZLE03 (pointing forward-down)."""
    g = Builder("MINIGUN")
    d = (MUZ - BALL).normalized()
    g.cyl(tuple(BALL - d * 0.18), tuple(BALL + d * 0.04), 0.18, 0.18, seg=16, paint=PAINT_METAL)
    g.cyl(tuple(BALL + d * 0.04), tuple(BALL + d * 0.22), 0.11, 0.09, seg=12, paint=PAINT_METAL)
    side = Vector((0, 1, 0))
    up = d.cross(side).normalized()
    L = (MUZ - BALL).length
    for k in range(6):
        a = 2 * math.pi * k / 6
        o = side * (0.055 * math.cos(a)) + up * (0.055 * math.sin(a))
        g.cyl(tuple(BALL + d * 0.20 + o), tuple(BALL + d * L + o), 0.022, seg=6, paint=PAINT_BLACK)
    g.cyl(tuple(BALL + d * (L - 0.14)), tuple(BALL + d * (L - 0.08)), 0.095, seg=10, paint=PAINT_METAL)
    g.cyl(tuple(BALL + d * 0.32), tuple(BALL + d * 0.38), 0.095, seg=10, paint=PAINT_METAL)
    return g


# ============================================================================================ rotors
def blade_ring(r, ang, chord, t, z, tw):
    """Section of a main blade at radius r (rotor frame; the rotor turns clockwise seen from above, so the leading
    edge is on the -angle side)."""
    d = Vector((math.cos(ang), math.sin(ang), 0))
    lead = -Vector((-math.sin(ang), math.cos(ang), 0))
    out = []
    th = math.radians(tw)
    for u, v in ((0.5, 0.0), (0.25, 0.55), (-0.20, 0.45), (-0.5, 0.0), (-0.20, -0.30), (0.25, -0.40)):
        cu, cv = u * chord, v * t
        cu, cv = cu * math.cos(th) - cv * math.sin(th), cu * math.sin(th) + cv * math.cos(th)
        out.append(tuple(d * r + lead * cu + Vector((0, 0, z + cv))))
    return out


def main_blades(b, lengths=None, phase=0.0, droop=0.10):
    """Six blades (NVHELIX_PROPS01, rotor frame), 0.60 m chord (real 0.52: a little chunkier)."""
    for k in range(6):
        b.group = G_BLADE + k
        L = R_MAIN if lengths is None else lengths[k]
        if L <= 0:
            continue
        a = math.radians(phase + 60 * k)
        dr = droop if lengths is None else droop * (2.5 if L < R_MAIN * 0.6 else 1.0)
        rings, last = [], 0.0
        for r, ch, tw in ((0.80, 0.40, 8), (1.30, 0.60, 7), (L * 0.55, 0.60, 4), (L - 0.30, 0.60, 1), (L, 0.50, 0)):
            if r > L or r < last + 0.1:
                continue
            last = r
            rings.append(blade_ring(r, a, ch, 0.11 if r > 1.2 else 0.16, 0.04 - dr * (r / R_MAIN) ** 2, tw))
        b.loft(rings)
    b.group = 0


def main_head(b):
    """The six-arm rotor head (PROPELLER01, rotor frame: hub at the origin, axis z)."""
    b.cyl((0, 0, -0.14), (0, 0, 0.16), 0.44, seg=18, paint=PAINT_METAL)
    b.cyl((0, 0, 0.16), (0, 0, 0.30), 0.26, 0.16, seg=14)
    b.cyl((0, 0, -0.52), (0, 0, -0.42), 0.40, 0.38, seg=16, paint=PAINT_METAL)       # swashplate
    for k in range(6):
        a = math.radians(60 * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        p = Vector((-math.sin(a), math.cos(a), 0))
        b.cyl(tuple(d * 0.35), tuple(d * 0.90 + Vector((0, 0, 0.03))), 0.11, 0.09, seg=8)
        b.box(tuple(d * 0.62 + p * 0.16 + Vector((0, 0, 0.12))), (0.10, 0.10, 0.16), PAINT_METAL)   # damper
        q = d * 0.50 - p * 0.16
        b.cyl((q.x, q.y, -0.44), (q.x, q.y, 0.02), 0.028, seg=5, paint=PAINT_METAL)                    # pitch link


def tail_rotor(b):
    """Five blades and the hub (PROPELLER02, rotor frame: axis z = the tail rotor shaft, pointing out to +y)."""
    b.cyl((0, 0, -0.14), (0, 0, 0.12), 0.16, seg=12, paint=PAINT_METAL)
    b.cyl((0, 0, 0.12), (0, 0, 0.20), 0.16, 0.08, seg=12, paint=PAINT_METAL)
    for k in range(5):
        a = math.radians(72 * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = Vector((-math.sin(a), math.cos(a), 0))
        def s(r, w):
            return foil(w * 0.3, -w * 0.7, 0.05, d * r, c, (0, 0, 1))
        b.loft([s(0.14, 0.18), s(0.35, 0.28), s(R_TAIL - 0.12, 0.28), s(R_TAIL, 0.20)])


# ============================================================================================ add-ons (metres)
WA = met(WP["NVHELIX"]["WEAPONA01"]["wt"])               # bomb release point, left (x -6.9, y 5.7, z 3.4)


def bombwing():
    """BOMBWING (napalm upgrade): stub wings from the cabin sides over the windows out to the WEAPONA bones (just
    ahead of the sponsons), a bomb rack and a napalm canister under each tip, a strut from the lower cabin side."""
    b = Builder("BOMBWING")
    for s, g in ((1, G_WING_L), (-1, G_WING_R)):
        b.group = g
        tip = Vector((WA.x, s * abs(WA.y), WA.z + 0.42))
        b.loft([foil(WA.x + 0.75, WA.x - 0.85, 0.20, (0, s * 1.05, 2.55), (1, 0, 0), (0, 0, 1)),
                foil(tip.x + 0.50, tip.x - 0.42, 0.15, (0, tip.y + s * 0.25, tip.z), (1, 0, 0), (0, 0, 1))])
        # strut from the lower cabin side up to mid wing
        mid = Vector((WA.x - 0.10, s * (abs(WA.y) - 0.55), tip.z + 0.05))
        b.cyl((WA.x - 0.30, s * 1.14, 1.15), tuple(mid), 0.05, seg=8, paint=PAINT_METAL)
        # rack and the canister (centre on WEAPONA)
        b.box((tip.x, tip.y, tip.z - 0.17), (0.80, 0.10, 0.18), PAINT_METAL)
        cx = Vector((WA.x, s * abs(WA.y), WA.z))
        b.cyl((cx.x + 0.95, cx.y, cx.z), (cx.x - 0.75, cx.y, cx.z), 0.23, seg=14, paint=PAINT_TARP)
        b.cyl((cx.x + 0.95, cx.y, cx.z), (cx.x + 1.25, cx.y, cx.z), 0.23, 0.06, seg=14, paint=PAINT_TARP)
        b.cyl((cx.x - 0.75, cx.y, cx.z), (cx.x - 0.95, cx.y, cx.z), 0.23, 0.15, seg=14, paint=PAINT_TARP)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            size = (0.34, 0.03, 0.30) if k % 2 else (0.34, 0.30, 0.03)
            b.box((cx.x - 0.82, cx.y + 0.17 * math.cos(a), cx.z + 0.17 * math.sin(a)), size, PAINT_TARP)
    b.group = 0
    return b


SPK = {1: met(WP["NVHELIX_S"]["SPEAKERUP01"]["wt"]), -1: met(WP["NVHELIX_S"]["SPEAKERUP02"]["wt"])}
LAMP = {1: met(WP["NVHELIX_S"]["REDLIGHT05"]["wt"]), -1: met(WP["NVHELIX_S"]["REDLIGHT06"]["wt"])}


def speakers(hc):
    """Loudspeaker arrays (SPEAKERUP01 left, 02 right) beside the front cabin: an outrigger from the cabin floor out
    to a post, three horns facing out stacked under the red beacon on the post top (its sprite is REDLIGHT05/06), an
    amplifier box between the cabin wall and the post; team colour on the amplifier box."""
    b = Builder("SPEAKERS")
    W = CAB[0]
    for s, g in ((1, G_SPK_L), (-1, G_SPK_R)):
        b.group = g
        lp = LAMP[s]
        x, yp = lp.x, lp.y
        ay = abs(yp)
        # outrigger beam from the cabin floor, a brace from the cabin side up to the post
        b.box((x, s * (W + ay) / 2, 0.72), (0.20, ay - W + 0.10, 0.14), PAINT_METAL)
        b.cyl((x, s * (W + 0.01), 2.30), (x, yp - s * 0.06, lp.z - 0.30), 0.04, seg=8, paint=PAINT_METAL)
        # post and the amplifier box
        b.cyl((x, yp, 0.66), (x, yp, lp.z - 0.12), 0.06, seg=8, paint=PAINT_METAL)
        b.box((x, s * (W + 0.30), 1.00), (0.62, 0.52, 0.44))
        for i, z in enumerate((lp.z - 0.34, lp.z - 0.66, lp.z - 0.98)):
            if i == 1 and s < 0:
                b.group = G_SPK_HORN
            b.cyl((x, yp - s * 0.14, z), (x, yp + s * 0.10, z), 0.13, 0.12, seg=12)                 # driver
            b.cyl((x, yp + s * 0.10, z), (x, yp + s * 0.48, z - 0.04), 0.09, 0.22, seg=14, caps=(False, False))
            b.cyl((x, yp + s * 0.46, z - 0.04), (x, yp + s * 0.48, z - 0.04), 0.21, seg=14, paint=PAINT_BLACK,
                  caps=(False, True))
            b.cyl((x, yp + s * 0.10, z), (x, yp + s * 0.44, z - 0.04), 0.07, 0.19, seg=14, paint=PAINT_BLACK,
                  caps=(False, False))
            b.group = g
        b.cyl((x, yp, lp.z - 0.14), (x, yp, lp.z - 0.06), 0.11, seg=10, paint=PAINT_METAL)
        b.cyl((x, yp, lp.z - 0.06), (x, yp, lp.z + 0.08), 0.08, 0.06, seg=10, paint=PAINT_LIGHT)
        # team colour: a board on the amplifier box's top and one on its front
        hc.group = g
        hc.box((x, s * (W + 0.30), 1.22 + 0.012 + 0.015), (0.56, 0.46, 0.03))
        hc.box((x + 0.31 + 0.012 + 0.01, s * (W + 0.30), 1.00), (0.02, 0.44, 0.34))
    b.group = 0
    hc.group = 0
    return b


BK = met(WP["NVHELIX_B"]["BUNKER01"]["wt"])
BKX0, BKX1 = min(BK.x + 2.30, 4.15), BK.x - 2.35          # the compartments end where the cockpit narrows
BKM = (BKX0 + BKX1) / 2


def bunker(hc):
    """BUNKER01: armoured fighting compartments bolted to both cabin sides (over the sponsons' front), three firing
    slits with gun barrels each, a sloped top plate; team colour on the top plates."""
    b = Builder("BUNKER")
    W = CAB[0]
    x0, x1 = BKX0, BKX1
    for s in (1, -1):
        b.group = G_BK
        y0, y1 = sorted((s * (W - 0.03), s * (W + 0.48)))
        b.prism_y([(x0, 1.45), (x1, 1.45), (x1 - 0.25, 2.10), (x1, 2.72), (x0, 2.72), (x0 + 0.25, 2.10)], y0, y1)
        ym = s * (W + 0.24)
        b.loft([[(x0 - 0.05, s * (W - 0.02), 2.70), (x1 + 0.05, s * (W - 0.02), 2.70),
                 (x1 + 0.05, s * (W - 0.02), 2.98), (x0 - 0.05, s * (W - 0.02), 2.98)],
                [(x0 - 0.05, ym + s * 0.25, 2.70), (x1 + 0.05, ym + s * 0.25, 2.70),
                 (x1 + 0.05, ym + s * 0.25, 2.78), (x0 - 0.05, ym + s * 0.25, 2.78)]])
        b.group = G_BK_PLATE if s < 0 else G_BK
        b.box((BKM, s * (W + 0.52), 1.62), ((x0 - x1) * 0.92, 0.06, 0.32))        # skirt plate
        b.group = G_BK
        for xc in (BKM + 1.05, BKM, BKM - 1.05):
            b.box((xc, s * (W + 0.485), 2.20), (0.62, 0.04, 0.15), PAINT_BLACK)    # firing slit
            b.box((xc, s * (W + 0.52), 2.34), (0.76, 0.09, 0.05), PAINT_METAL)     # visor
            b.cyl((xc + 0.15, s * (W + 0.45), 2.20), (xc + 0.15, s * (W + 0.85), 2.18), 0.035, seg=6,
                  paint=PAINT_BLACK)
        # team colour board on the sloped top plate
        hc.group = G_BK
        a0, a1 = s * (W + 0.02), s * (W + 0.44)
        za, zb_ = 2.995 + 0.012 - 0.0, 2.80 + 0.012
        hc.loft([[(x0 - 0.30, a0, za), (x1 + 0.30, a0, za), (x1 + 0.30, a1, zb_), (x0 - 0.30, a1, zb_)],
                 [(x0 - 0.30, a0, za + 0.02), (x1 + 0.30, a0, za + 0.02), (x1 + 0.30, a1, zb_ + 0.02),
                  (x0 - 0.30, a1, zb_ + 0.02)]])
    b.group = 0
    hc.group = 0
    return b


# ============================================================================================ gattling (game units)
def gat_frames(f="NVHELIX_G"):
    return {n: bmat(WP[f][n]) for n in ("TURRET01", "TURRETEL", "BARREL01", "BARREL02", "HOUSECOLORUP01",
                                       "HOUSECOLORUP02", "MUZZLEFX01", "MUZZLEFX02")}


def gattling_parts():
    """Built in the bones' own frames (game units), placed by the bones' base matrices: TURRET01 (the yaw ring under
    the chin and a fork down to the pitch axis), TURRETEL (the cradle between the guns, ammo boxes), BARREL (one
    six-barrel gattling with its motor housing, centred on its bone's x axis so it spins in place; used for both),
    HCUP (a team-colour clamp ring on the barrels: HOUSECOLORUP01/02)."""
    F = gat_frames()
    t01 = Builder("TURRET01")
    # TURRET01 is upright at (25.7, 0, 3.5): the ring under the nose (game z 1.0 .. 1.7)
    t01.cyl((0, 0, -0.55), (0, 0, -1.78), 1.00, 1.15, seg=20)                  # fairing up into the chin
    t01.cyl((0, 0, -1.78), (0, 0, -2.35), 1.30, 1.22, seg=20)
    t01.cyl((0, 0, -2.35), (0, 0, -2.55), 1.10, 0.95, seg=20, paint=PAINT_METAL)
    pe = F["TURRET01"].inverted() @ F["TURRETEL"].translation          # the pitch axis (local)
    for s in (1, -1):
        t01.loft([[(0.55, s * 0.80, -2.4), (-0.55, s * 0.80, -2.4), (-0.55, s * 0.98, -2.4), (0.55, s * 0.98, -2.4)],
                  [(pe.x + 0.45, s * 0.80, pe.z), (pe.x - 0.45, s * 0.80, pe.z), (pe.x - 0.45, s * 0.98, pe.z),
                   (pe.x + 0.45, s * 0.98, pe.z)]])
        t01.cyl((pe.x, s * 0.98, pe.z), (pe.x, s * 1.12, pe.z), 0.36, seg=12, paint=PAINT_METAL)   # pivot cap
    # TURRETEL: its local x along the barrels (forward-down), y to the right, z down: built in that frame
    el = Builder("TURRETEL")
    el.box((-0.6, 0, 0.35), (3.4, 1.50, 1.30))
    el.box((-0.4, 0, -0.45), (2.4, 1.10, 0.40), PAINT_METAL)                  # feed cover (on top: local -z)
    for s in (1, -1):
        el.cyl((-0.2, s * 0.70, 0.55), (-0.2, s * 1.30, 0.55), 0.42, seg=12)  # trunnions to the gun housings
        el.box((-1.9, s * 1.0, 0.30), (1.4, 0.55, 0.95))                      # ammo boxes behind
    el.cyl((0.0, -0.80, 0.0), (0.0, 0.80, 0.0), 0.30, seg=12, paint=PAINT_METAL)   # pitch shaft
    # BARREL01: x along the barrel
    br = Builder("BARREL")
    br.group = G_GAT_SHROUD
    br.cyl((-0.70, 0, 0), (2.30, 0, 0), 0.86, 0.80, seg=16)                   # motor / breech housing
    br.group = 0
    br.cyl((2.30, 0, 0), (2.70, 0, 0), 0.62, 0.55, seg=16, paint=PAINT_METAL)
    for k in range(6):
        a = 2 * math.pi * k / 6
        y, z = 0.40 * math.cos(a), 0.40 * math.sin(a)
        br.cyl((2.60, y, z), (7.85, y, z), 0.13, seg=8, paint=PAINT_BLACK)
    for xc in (4.60, 7.35):
        br.cyl((xc - 0.18, 0, 0), (xc + 0.18, 0, 0), 0.60, seg=16, paint=PAINT_METAL)     # clamps
    br.cyl((7.85, 0, 0), (7.80, 0, 0), 0.10, seg=8, paint=PAINT_BLACK)
    hcup = Builder("HCUP")
    hcup.cyl((5.55, 0, 0), (6.45, 0, 0), 0.62, seg=16)
    return F, t01, el, br, hcup


# ============================================================================================ team colour
def housecolour():
    """HOUSECOLOR01: the engine fairing's top panel, the sponson tops, a band round the tail boom, the fin cap."""
    h = Builder("HOUSECOLOR01")
    h.group = G_HC_FAIR
    zs = 3.58
    shell_top(h, [(x, W, zb, zt) for x, W, zb, zt in FAIR if zt > zs + 0.12], zs, E_FAIR)
    for s, g in ((1, G_HC_SPON_L), (-1, G_HC_SPON_R)):
        h.group = g
        y0, y1 = sorted((s * (SPON_Y - 0.10), s * (SPON_Y + 0.24)))
        h.box((-2.0, (y0 + y1) / 2, SPON_ZT + 0.012), (2.5, y1 - y0, 0.034))
    h.group = G_HC_BAND
    rings = []
    for x in (-8.20, -8.95):
        W, zb, zt, e = sec_at(BOOM, x)
        rings.append(se_ring(x, W + 0.028, zb - 0.028, zt + 0.028, 32, e))
    h.loft(rings)
    h.group = G_HC_FIN
    h.loft([foil(-11.12, -12.30, 0.28, (0, 0, 5.45), (1, 0, 0), (0, 1, 0)),
            foil(-11.53, -12.48, 0.25, (0, 0, 6.31), (1, 0, 0), (0, 1, 0))])
    h.group = 0
    return h


# ============================================================================================ animation
def q_xyzw(q):
    return (q.x, q.y, q.z, q.w)


def anim_chunk(model, channels, bits=(), frames=FRAMES, rate=30):
    """channels: [(pivot, type 0-2 = x/y/z, 6 = quaternion, [values per frame])]; bits: [(pivot, first, last,
    default, data bytes)] visibility channels."""
    body = w3dwrite._chunk(0x201, struct.pack("<I", 0x40001) + w3dwrite._name(model, 16) + w3dwrite._name(model, 16)
                           + struct.pack("<II", frames, rate))
    for piv, ct, vals in channels:
        vl = 4 if ct == 6 else 1
        flat = [c for v in vals for c in (v if vl == 4 else (v,))]
        body += w3dwrite._chunk(0x202, struct.pack("<6H", 0, len(vals) - 1, vl, ct, piv, 0)
                                + struct.pack(f"<{len(flat)}f", *flat))
    for piv, ff, lf, dv, data in bits:
        body += w3dwrite._chunk(0x203, struct.pack("<HHHHB", ff, lf, 0, piv, dv) + bytes(data))
    return w3dwrite._chunk(0x200, body, True)


def insert_anim(path, chunk):
    """The animation goes after the hierarchy (where EA's files have it)."""
    data = open(path, "rb").read()
    cid, size = struct.unpack_from("<II", data, 0)
    assert cid == 0x100
    end = 8 + (size & 0x7FFFFFFF)
    with open(path, "wb") as f:
        f.write(data[:end] + chunk + data[end:])


def rot_targets():
    """World matrices (game units, rigid) of the rotors at frame f: the main rotor on the mast, the tail rotor on its
    shaft (local z = world +y)."""
    hub = game(HUB)
    tr = game(TR)
    def main(f):
        return Matrix.Translation(hub) @ Matrix.Rotation(TILT, 4, "Y") @ \
            Matrix.Rotation(-2 * math.pi * f / FRAMES, 4, "Z")
    def tailr(f):
        return Matrix.Translation(tr) @ Matrix.Rotation(-math.pi / 2, 4, "X") @ \
            Matrix.Rotation(2 * 2 * math.pi * f / FRAMES, 4, "Z")
    return {"PROPELLER01": main, "PROPELLER02": tailr}


def smoke_targets(fname):
    t = {n: game(p) for n, p in SMOKE_T.items()}
    if fname == "NVHELIX_D":
        t["SMOKE03"] = game((-10.4, 0.0, 3.75))        # the tail
        t["SMOKE04"] = game((-3.4, 1.95, 1.20))        # left sponson
        t["SMOKE05"] = game((0.6, 0.70, 3.95))         # fairing top
        t["SMOKE06"] = game((wx(5.4), 0.40, 3.05))     # cockpit roof
    return t


def helix_anim(fname):
    """Our NVHELIX / NVHELIX_D: the rotors carried and spun (translation + quaternion keys every frame, relative to
    each bone's base transform: world = base @ T(t) @ R(q)), the exhaust / smoke bones carried (translation)."""
    pv = orig[fname].pivots
    idx = {p["name"].upper(): i for i, p in enumerate(pv)}
    ch, pose0 = [], {}
    for name, target in rot_targets().items():
        p = WP[fname][name]
        L = lmat(p)                       # parent is the root (identity)
        ts, qs = [], []
        for f in range(FRAMES):
            d = L.inverted() @ target(f)
            q = d.to_quaternion()
            if qs and (q.x * qs[-1][0] + q.y * qs[-1][1] + q.z * qs[-1][2] + q.w * qs[-1][3]) < 0:
                q = -q
            ts.append(d.translation)
            qs.append(q_xyzw(q))
        for c in range(3):
            ch.append((idx[name], c, [t[c] for t in ts]))
        ch.append((idx[name], 6, qs))
        pose0[name] = target(0)
    for name, tgt in smoke_targets(fname).items():
        p = WP[fname][name]
        q = p["wq"]
        d = w3dwrite._qrot((-q[0], -q[1], -q[2], q[3]), tuple(tgt[i] - p["wt"][i] for i in range(3)))
        for c in range(3):
            ch.append((idx[name], c, [d[c]] * FRAMES))
        pose0[name] = Matrix.Translation(tgt) @ bmat(p).to_quaternion().to_matrix().to_4x4()
    return anim_chunk(fname, ch), pose0


def spin_anim(fname, bones_signs, step):
    """Pure spins about each listed bone's own axis ('x' or 'z'), step radians a frame."""
    idx = {p["name"].upper(): i for i, p in enumerate(orig[fname].pivots)}
    ch = []
    for name, axis, sign in bones_signs:
        ax = {"x": (1, 0, 0), "z": (0, 0, 1)}[axis]
        qs = []
        for f in range(FRAMES):
            a = sign * step * f
            qs.append(tuple(ax[i] * math.sin(a / 2) for i in range(3)) + (math.cos(a / 2),))
        ch.append((idx[name], 6, qs))
    return anim_chunk(fname, ch)


def posed(fname, pose0, name):
    """World matrix of a bone at frame 0 of our animation (children of animated bones follow their parent)."""
    p = WP[fname][name]
    if name in pose0:
        return pose0[name]
    if p["parent"] > 0:
        par = orig[fname].pivots[p["parent"]]["name"].upper()
        if par in pose0:
            return pose0[par] @ lmat(p)
    return bmat(p)


# ============================================================================================ effects
def flash_quads(origin, direction, length, w):
    """Crossed quads (both faces) from origin along direction (model space, game units): a muzzle flash using EA's
    EXTnkMzl01.tga (only referenced)."""
    d = Vector(direction).normalized()
    a = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((0, 0, 1))
    u = d.cross(a).normalized() * w
    v = d.cross(u).normalized() * w
    o, e = Vector(origin), Vector(origin) + d * length
    quads = [[o - u, e - u, e + u, o + u], [o - v, e - v, e + v, o + v]]
    uv = [(0.0, 0.27), (1.0, 0.27), (1.0, 0.76), (0.0, 0.76)]
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for q in quads:
        n = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
        for pts, nn, uu in ((q, n, uv), (q[::-1], -n, uv[::-1])):
            base = len(md["verts"])
            md["verts"] += [tuple(p) for p in pts]
            md["normals"] += [tuple(nn)] * 4
            md["uvs"] += uu
            md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


def local_flash(length=4.6, w=1.25):
    """Crossed quads along the bone's own +x (MUZZLEFX01/02, as EA's)."""
    return flash_quads((0, 0, 0), (1, 0, 0), length, w)


def lamp_quads(size):
    """Crossed quads round the bone (REDLIGHT05/06 sprites, EA's PMredlight.tga only referenced), local."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    h = size / 2
    for q in ([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [(-h, 0, -h), (h, 0, -h), (h, 0, h), (-h, 0, h)],
              [(0, -h, -h), (0, h, -h), (0, h, h), (0, -h, h)]):
        q = [Vector(p) for p in q]
        n = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
        for pts, nn, uu in ((q, n, [(0, 1), (1, 1), (1, 0), (0, 0)]), (q[::-1], -n, [(0, 0), (1, 0), (1, 1), (0, 1)])):
            base = len(md["verts"])
            md["verts"] += [tuple(p) for p in pts]
            md["normals"] += [tuple(nn)] * 4
            md["uvs"] += [tuple(map(float, u)) for u in uu]
            md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


# ============================================================================================ main
def keep_groups(ob, keep):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[gl] not in keep], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def merge(meshes, name, bone_, kind, tex):
    out = dict(verts=[], normals=[], uvs=[], tris=[], name=name, bone=bone_, kind=kind, texture=tex)
    for m in meshes:
        b0 = len(out["verts"])
        for k in ("verts", "normals", "uvs"):
            out[k] = out[k] + m[k]
        out["tris"] = out["tris"] + [tuple(i + b0 for i in t) for t in m["tris"]]
    return out


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-helix")
    out_posed = os.path.join(out_prev, "posed")
    for d in (out_w3d, out_tex, out_prev, out_posed):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    fuselage(ch)
    hub, bl, tr_ = Builder("PROPELLER01"), Builder("NVHELIX_PROPS01"), Builder("PROPELLER02")
    main_head(hub)
    main_blades(bl)
    tail_rotor(tr_)
    hc = housecolour()
    bw = bombwing()
    mg = minigun()
    hc2 = Builder("HC2")
    sp = speakers(hc2)
    bk = bunker(hc2)
    F, t01, el, br, hcup = gattling_parts()
    broken = Builder("BROKEN")
    main_head(broken)
    main_blades(broken, lengths=[6.4, 2.1, 8.2, 3.3, 0.0, 4.6], phase=10.0, droop=0.35)

    rmain = M @ Matrix.Translation(HUB) @ Matrix.Rotation(TILT, 4, "Y")
    rtail = M @ Matrix.Translation(TR) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    tf = {"PROPELLER01": rmain, "NVHELIX_PROPS01": rmain, "PROPELLER02": rtail, "TURRET01": F["TURRET01"],
          "TURRETEL": F["TURRETEL"], "BARREL": F["BARREL01"], "HCUP": F["BARREL01"],
          "BROKEN": Matrix.Translation((0, 0, BROKEN_Z)) @ Matrix.Scale(S, 4)}
    builders = {"CHASSIS": ch, "PROPELLER01": hub, "NVHELIX_PROPS01": bl, "PROPELLER02": tr_, "HOUSECOLOR01": hc,
                "BOMBWING": bw, "MINIGUN": mg, "TURRET01": t01, "TURRETEL": el, "BARREL": br, "HCUP": hcup,
                "SPEAKERS": sp, "BUNKER": bk, "BROKEN": broken, "HC2": hc2}
    objs = [builders[n].to_object(tf.get(n, M), cleanup=False) for n in OBJ_NAMES]
    by = {o.name: o for o in objs}

    rmlib.atlas_unwrap(objs)
    away = {"PROPELLER01": (0, 0, 90), "NVHELIX_PROPS01": (0, 0, 130), "PROPELLER02": (0, 90, 0),
            "BOMBWING": (0, -90, 0), "TURRET01": (90, 0, 0), "TURRETEL": (120, 0, 0), "BARREL": (150, 0, 0),
            "HCUP": (180, 0, 0), "SPEAKERS": (0, 0, -120), "BUNKER": (-90, 0, 0), "HC2": (-90, 0, 0)}
    for n, off in away.items():
        by[n].location = off
    bpy.context.view_layer.update()
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=G0 - 0.17 * S, zmax=G0 + 7.46 * S)
    for n in away:
        by[n].location = (0, 0, 0)
    bpy.context.view_layer.update()
    geo = dict(S=S, pivot=[X0, 0.0, G0], G=0.0, hub=list(HUB), tr=list(TR), r_main=R_MAIN, r_tail=R_TAIL,
               nose=[NOSE_X0, NOSE_K], fuse=FUSE, boom=BOOM, fair=FAIR, cab=list(CAB),
               spon=[SPON_Y, SPON_W, SPON_ZB, SPON_ZT], gear=[GEAR_M, GEAR_N], bk=[BKM, BK.y, BK.z],
               lamp=list(LAMP[1]), wa=list(WA), broken_z=BROKEN_Z / S)
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_STAB, [-1.0, 0.6, 3.6, 1.1], [-2.6, -1.6, 1.2, 0.9]],
                       hulk=[[-1.0, 0.0, 3.5, 1.6], [2.0, -1.0, 2.0, 1.4], [-6.5, 0.0, 2.6, 1.3], G_SPON_R])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {"RM_Z8": "new", "RM_Z8_D": "damaged", "RM_Z8_D1": "hulk", "RM_Z8HC": "hc", "RM_Z8HC_D": "hc_damaged"}
    for name, var in tex.items():
        img = helix_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "light"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(objs, 35.0)
    counter = [0]

    def part(name, drop=(), keep=None):
        counter[0] += 1
        o = rmlib.copy_object(by[name], f"{name}_{counter[0]}")
        if keep is not None:
            keep_groups(o, set(keep))
        elif drop:
            rmlib.drop_groups(o, set(drop))
        return o

    def mesh(o, name, bone_, kind, tex_, transform=None):
        return dict(rmlib.mesh_data(o, transform), name=name, bone=bone_, kind=kind, texture=tex_ + ".tga")

    report, notes = [], []
    previews = {}

    def write(fname, meshes, anim=None, preview=None):
        meshes = [m for m in meshes if m["tris"]]
        path = os.path.join(out_w3d, fname.lower() + ".w3d")
        n = w3dwrite.write(path, fname, orig[fname].pivots, meshes)
        if anim is not None:
            insert_anim(path, anim)
        report.append((fname.lower(), n))
        if preview is not None:
            previews[fname] = preview

    # ---------------------------------------------------------------- the helicopter (and its damaged model)
    def helicopter(fname, tx, hctx, drop=()):
        anim, pose0 = helix_anim(fname)
        def at(n):
            # mesh in its posed place -> where the base pose must hold it
            return bmat(WP[fname][n]) @ posed(fname, pose0, n).inverted()
        fxb = bone(fname, "TURRETFX03")
        muz = game(MUZ)
        body = [(part("CHASSIS", drop), "CHASSIS", "CHASSIS", "body", tx, None),
                (part("HOUSECOLOR01", drop), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hctx, None),
                (part("BOMBWING", drop), "BOMBWING", "BOMBWING", "body", tx, None),
                (part("MINIGUN"), "MINIGUN", "MINIGUN", "body", tx, None),
                (by["PROPELLER01"], "PROPELLER01", "PROPELLER01", "body", tx, at("PROPELLER01")),
                (part("NVHELIX_PROPS01", drop), "NVHELIX_PROPS01", "NVHELIX_PROPS01", "body", tx,
                 at("NVHELIX_PROPS01")),
                (by["PROPELLER02"], "PROPELLER02", "PROPELLER02", "body", tx, at("PROPELLER02"))]
        m = [mesh(o, n, b_, k, t, T) for o, n, b_, k, t, T in body]
        m.append(dict(flash_quads(muz, fxb - muz, 4.2, 1.1), name="TURRETFX03", bone="TURRETFX03", kind="fx",
                      texture="EXTnkMzl01.tga"))
        pv = [mesh(o, n, "ROOTTRANSFORM", k, t) for o, n, b_, k, t, T in body if n != "BOMBWING"]
        write(fname, m, anim, pv)
        moved = {n: (tuple(round(v, 2) for v in bmat(WP[fname][n]).translation),
                     tuple(round(v, 2) for v in pose0[n].translation)) for n in pose0}
        notes.append((fname, moved))

    helicopter("NVHELIX", "RM_Z8", "RM_Z8HC")
    # damaged: scorched, the stabiliser and antennas shot away, one blade broken off
    dmg = {G_STAB, G_ANT, G_BLADE + 3}
    helicopter("NVHELIX_D", "RM_Z8_D", "RM_Z8HC_D", dmg)

    # ---------------------------------------------------------------- the crashed hull (HelixRubbleHull)
    # EA's hull is its airframe re-hung on the tilted HULL bone: ours moved by the same CHASSIS -> HULL difference,
    # settled into the ground; the tail boom broken off, right and nose gear gone, the team colour burnt
    T = bmat(WP["NVHELIX_D2"]["HULL"]) @ bmat(WP["NVHELIX"]["CHASSIS"]).inverted()
    hdrop = {G_BOOM_AFT, G_FIN, G_STAB, G_GEAR_R, G_GEAR_N, G_ANT, G_HC_BAND, G_HC_FIN, G_NOSE}
    hull_objs = [part("CHASSIS", hdrop), part("HOUSECOLOR01", hdrop)]
    zmin = min((T @ o.matrix_world @ v.co).z for o in hull_objs for v in o.data.vertices)
    T = Matrix.Translation((0, 0, -zmin - 0.45)) @ T
    hm = [mesh(o, "HULL", "HULL", "body", "RM_Z8_D1", T) for o in hull_objs]
    write("NVHELIX_D2", [merge(hm, "HULL", "HULL", "body", "RM_Z8_D1.tga")])
    notes.append(("NVHELIX_D2", {"settled": (round(-zmin - 0.45, 2), 0)}))

    # ---------------------------------------------------------------- the flying rotor (HelixBlades)
    # built BROKEN_Z units under the origin (baked there), written round the origin in the rotor plane
    pm = [mesh(by["BROKEN"], "PROPELLER02", "PROPELLER02", "body", "RM_Z8_D1", Matrix.Translation((0, 0, -BROKEN_Z)))]
    write("NVHELIX_PROP", pm, spin_anim("NVHELIX_PROP", [("PROPELLER02", "z", -1)], 2 * math.pi / FRAMES))

    # ---------------------------------------------------------------- gattling cannon
    def gattling(fname, tx, hctx, drop=()):
        Fg = gat_frames(fname)
        def to(n, src):
            return Fg[n] @ F[src].inverted()
        m = [mesh(by["TURRET01"], "TURRET01", "TURRET01", "body", tx, to("TURRET01", "TURRET01")),
             mesh(by["TURRETEL"], "TURRETEL", "TURRETEL", "body", tx, to("TURRETEL", "TURRETEL"))]
        for k in ("01", "02"):
            m.append(mesh(part("BARREL", drop if k == "02" else ()), "BARREL" + k, "BARREL" + k, "body", tx,
                          to("BARREL" + k, "BARREL01")))
            m.append(mesh(by["HCUP"], "HOUSECOLORUP" + k, "HOUSECOLORUP" + k, "housecolor", hctx,
                          to("BARREL" + k, "BARREL01")))
            m.append(dict(local_flash(), name="MUZZLEFX" + k, bone="MUZZLEFX" + k, kind="fx",
                          texture="EXTnkMzl01.tga", local=True))
        anim = spin_anim(fname, [("BARREL01", "x", -1), ("BARREL02", "x", 1)], math.radians(11.25))
        write(fname, m, anim, [dict(q, bone="ROOTTRANSFORM") for q in m if q["name"][:8] != "MUZZLEFX"])

    gattling("NVHELIX_G", "RM_Z8", "RM_Z8HC")
    gattling("NVHELIX_GD", "RM_Z8_D", "RM_Z8HC_D", {G_GAT_SHROUD})

    # ---------------------------------------------------------------- propaganda speakers
    def speaker(fname, tx, hctx, drop=()):
        idx = {p["name"].upper(): i for i, p in enumerate(orig[fname].pivots)}
        m = []
        # the right array's middle horn is its own group: the damaged model loses it
        for k, keep in (("01", {G_SPK_L}), ("02", {G_SPK_R} | ({G_SPK_HORN} - set(drop)))):
            g = G_SPK_L if k == "01" else G_SPK_R
            m.append(mesh(part("SPEAKERS", keep=keep), "SPEAKERUP" + k, "SPEAKERUP" + k, "body", tx))
            m.append(mesh(part("HC2", keep={g}), "HOUSECOLOR" + k, "SPEAKERUP" + k, "housecolor", hctx))
        for k in ("05", "06"):
            m.append(dict(lamp_quads(2.2), name="REDLIGHT" + k, bone="REDLIGHT" + k, kind="fx",
                          texture="PMredlight.tga", local=True))
        bits = [(idx["REDLIGHT05"], 8, 14, 1, [0]), (idx["REDLIGHT06"], 8, 14, 1, [0])]
        write(fname, m, anim_chunk(fname, [], bits), [dict(q, bone="ROOTTRANSFORM") for q in m
                                                       if not q["name"].startswith("REDLIGHT")])

    speaker("NVHELIX_S", "RM_Z8", "RM_Z8HC")
    speaker("NVHELIX_SD", "RM_Z8_D", "RM_Z8HC_D", {G_SPK_HORN})

    # ---------------------------------------------------------------- battle bunker
    def bunker_file(fname, tx, hctx, drop=()):
        m = [mesh(part("BUNKER", drop), "BUNKER01", "BUNKER01", "body", tx),
             mesh(part("HC2", keep={G_BK}), "HOUSECOLOR01", "BUNKER01", "housecolor", hctx)]
        write(fname, m, None, [dict(q, bone="ROOTTRANSFORM") for q in m])

    bunker_file("NVHELIX_B", "RM_Z8", "RM_Z8HC")
    bunker_file("NVHELIX_BD", "RM_Z8_D", "RM_Z8HC_D", {G_BK_PLATE})

    # ---------------------------------------------------------------- posed previews (never packed)
    # the helicopter at frame 0 of its animation, alone, with the bomb wing, and with each add-on
    pvn = orig["NVHELIX"].pivots
    def pwrite(name, meshes):
        w3dwrite.write(os.path.join(out_posed, name + ".w3d"), "NVHELIX", pvn,
                       [m for m in meshes if m["tris"]])
    heli = previews["NVHELIX"]
    wing = [mesh(by["BOMBWING"], "BOMBWING", "ROOTTRANSFORM", "body", "RM_Z8")]
    pwrite("z8_posed", heli)
    pwrite("z8d_posed", previews["NVHELIX_D"])
    pwrite("z8_bombwing", heli + wing)
    pwrite("z8_gattling", heli + previews["NVHELIX_G"])
    pwrite("z8_speaker", heli + previews["NVHELIX_S"])
    pwrite("z8_bunker", heli + previews["NVHELIX_B"])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-helix.txt"), "w") as f:
        f.write(f"Z-8 for the Helix: {S} game units per metre, rotor axis at game x {X0}, ground at z {G0}; "
                f"EA's size by owner decision (main rotor {2 * R_MAIN * S:.1f} units across)\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
        f.write("bones carried by the animations at frame 0 (game units, base -> posed):\n")
        for fname, moved in notes:
            for n, (a, b_) in moved.items():
                f.write(f"  {fname} {n}: {a} -> {b_}\n")
        f.write("cameo.py / render.py (OpenSAGE importer) apply the in-file animation: they show frame 0, rotors in "
                "place; static posed previews in preview-helix\\posed\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "helix.blend"))


main()
