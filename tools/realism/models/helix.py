"""Mi-17 (Mi-8MTV / Mi-171 family) for the realism mod: replaces the look of the China Helix and its three add-ons
(gattling cannon, propaganda speaker, battle bunker).

    blender -b --factory-startup --python helix.py -- --orig <dir with nvhelix*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvhelix.w3d (ChinaVehicleHelix, Boss_, Infa_, Nuke_, Tank_), nvhelix_d.w3d (REALLYDAMAGED,
RUBBLE), nvhelix_d2.w3d (the crashed hull HelixRubbleHull), nvhelix_prop.w3d (the main rotor flying off:
HelixBlades), nvhelix_g.w3d / _gd.w3d (ChinaHelixGattlingCannon), nvhelix_s.w3d / _sd.w3d (ChinaHelixPropagandaTower),
nvhelix_b.w3d / _bd.w3d (ChinaHelixBattleBunker), <out>/Art/Textures/RM_Mi17*.dds, <out>/build-report-helix.txt and
previews in <out>/preview-helix (bake, texture PNGs, helix.blend, and posed W3D files for checking: the rotors where
the animation puts them and the add-ons together with the helicopter; never packed).

The Mi-17 as modelled: the Mi-8MTV / Mi-171 airframe (the PLA flies Mi-171s and Mi-17s): five-blade main rotor
turning clockwise seen from above, three-blade tail rotor on the LEFT of the tail pylon (the Mi-17's, the early Mi-8
has it on the right), twin TV3-117 engines over the cabin with the round dust filters (PZU) in front of the intakes
and the exhausts turned out to the sides, the oil-cooler fan intake behind the gearbox, an IR jammer pot on the rear
cowling, round cabin windows, the sliding door at the left front, clamshell rear doors under the tail boom, external
fuel tanks low on both cabin sides (the heater in front of the right one), the tripod main gear and twin nose wheels,
a flexible machine gun in the lower nose glazing (EA's minigun), the stub-wing outriggers of the armed versions
(EA's napalm "BombWing": two pylons a side, a rocket pod inboard and the napalm canister on WEAPONA01/02).

What the game does with these files (EA's INI):
  * W3DOverlordAircraftDraw: DefaultConditionState Model NVHELIX, Animation NVHELIX.NVHELIX LOOP (MOVING inherits it:
    ParticleSysBone SMOKE01/02 HelixExhaust, ParticlesAttachedToAnimatedBones = Yes); REALLYDAMAGED and RUBBLE
    NVHELIX_D with NVHELIX_D.NVHELIX_D LOOP; RUBBLE SPECIAL_DAMAGED (the wreck burning on the ground for about a
    second) shows NVHELIX_D and plays the default loop copied in (checked in game with the Z-8). WeaponFireFXBone
    Muzzle03, WeaponMuzzleFlash TurretFX03 (the minigun), HideSubObject BombWing (ShowSubObjects BombWing with
    Upgrade_HelixNapalmBomb: outriggers, bombs leave from WEAPONA01/02). The add-ons are separate objects
    (W3DDependencyModelDraw, AttachToBoneInContainer CHASSISBONE, the origin): they are built in the helicopter's
    model space.
  * EA's Helix is a coaxial design: PROPELLER01 (lower hub, z 20.1) and PROPELLER02 (upper, z 23.9, upside down) spin
    about their own z in EA's 16-frame loop. w3dwrite writes no animations, so this script adds its own NVHELIX /
    NVHELIX_D (keys computed here, nothing copied): every frame the main rotor is carried onto the Mi-17's mast and turns
    about it (one turn per 16 frames, clockwise from above as the real rotor); the tail rotor is carried to the hub on
    the left of the pylon, turned to face sideways, and spins about its shaft (two turns per 16 frames). SYNC: the
    animated bones are the CHILD bones NVHELIX_PROPS01 (main rotor head and blades) and NVHELIX_PROPS02 (tail rotor);
    PROPELLER01 / PROPELLER02 carry no mesh and are never animated. The engine computes "pristine" bone positions with
    the animation at frame 0, and HelicopterSlowDeathBehavior (logic) spawns the flying blades HelixBlades at
    BladeBoneName = Propeller01: moving that bone would change where the blades are created and break sync with
    players without the mod (a cross-played replay showed it). So PROPELLER01's frame-0 position stays EA's.
    SMOKE01/02 (engine exhaust smoke) are carried to the two exhausts, and in _D SMOKE03-06 onto the airframe too.
    The hierarchy stays EA's (bonecheck); the meshes are written so that the animation's frame 0 shows them in place.
  * NVHELIX_PROP (HelixBlades): one bone PROPELLER02 (upside down at the origin), its own loop spinning it: the main
    rotor head with five broken blades. NVHELIX_D2 (HelixRubbleHull): the crashed hull on bone HULL (EA's hull is the
    airframe re-hung on a tilted bone; ours too, the tail boom broken off), no animation. NVHELIX_G/_GD: a chin turret
    (TURRET01 yaw, TURRETEL pitch) with twin six-barrel gattlings; BARREL01/02 spin about their x in our
    NVHELIX_G(_GD) loop, HOUSECOLORUP01/02 team-colour clamp rings on the barrels, MUZZLEFX01/02 flashes.
    NVHELIX_S/_SD: loudspeaker arrays on posts beside the cabin (SPEAKERUP01/02) with red beacons (REDLIGHT05/06,
    blinking: our loop hides them frames 8-14 as EA's). NVHELIX_B/_BD: armoured fighting compartments with firing
    slits on both cabin sides (BUNKER01).

Built in metres: x forward with 0 on the main rotor axis, y left, z up from the ground (the wheels stand on z = 0,
game z -2.0). S = 4.27 game units per metre: NOT the aircraft curve (2.27 for D = 25.3 m, rotors turning) but EA's Helix size, by
the owner's decision: the main rotor (21.3 m) is 91.0 units across, EA's coaxial blades sweep ~91. The rotor axis is at
game x +3.0 (EA's hub at -0.75): the nose (stretched 1.08x ahead of the cockpit bulkhead) then reaches EA's minigun
bone (game x 27.1), the machine gun sits in a ball in the lower nose glazing, the gattling turret under the chin. The
outrigger tips (WEAPONA01/02, x -2.9 m) are behind the main gear, the speaker posts just ahead of it, the bunker's
bone on the cabin side (compartments over the fuel tanks).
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

S = 4.27                     # game units per metre: EA's Helix size (owner), main rotor 91.0 (EA's ~91)
X0 = 3.0                     # game x of the main rotor axis (the nose over EA's gun bones)
G0 = -2.0                    # game z of the ground (the wheels)
M = Matrix.Translation((X0, 0.0, G0)) @ Matrix.Scale(S, 4)
NOSE_X0, NOSE_K = 2.2, 1.08  # the cockpit ahead of x 2.2 stretched 1.08x (to reach EA's minigun bone)
BROKEN_Z = -60.0             # the broken rotor is baked this far under the origin
HUB = Vector((0.0, 0.0, 4.45))           # main rotor hub
TILT = math.radians(4.5)                 # the mast leans forward 4.5 degrees (real)
R_MAIN, R_TAIL = 10.65, 1.95             # rotor radii (real: 21.29 m and 3.91 m)
NBLADE, NTAIL = 5, 3
TR = Vector((-12.60, 0.48, 3.80))        # tail rotor hub (left of the pylon)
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
(G_TANK_L, G_TANK_R, G_GEAR_L, G_GEAR_R, G_GEAR_N, G_STAB, G_FIN, G_BOOM_AFT, G_ANT, G_NOSE, G_PZU,
 G_JAM, G_EXH) = range(1, 14)
G_BLADE = 20                                             # + blade (5)
G_HC_FAIR, G_HC_TANK_L, G_HC_TANK_R, G_HC_BAND, G_HC_FIN = range(40, 45)
G_SPK_L, G_SPK_R, G_BK, G_BK_PLATE, G_SPK_HORN, G_WING_L, G_WING_R, G_GAT_SHROUD, G_POD = range(50, 59)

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


def revolve(b, p0, axis, prof, seg=14, paint=PAINT_BODY, caps=(True, True)):
    """A round body along 'axis' from p0: prof = [(distance along the axis, radius)] (domes, tanks, pods)."""
    p0, ax = Vector(p0), Vector(axis).normalized()
    rot = Vector((0, 0, 1)).rotation_difference(ax).to_matrix()
    rings = []
    for d, r in prof:
        c = p0 + ax * d
        rings.append([tuple(c + rot @ Vector((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg),
                                                0))) for i in range(seg)])
    b.loft(rings, paint, cap_start=caps[0], cap_end=caps[1])


# fuselage (design frame: the nose ahead of NOSE_X0 is stretched afterwards): x, half-width, bottom, top, exponent
FUSE = [(5.30, 0.16, 1.18, 1.72, 2.2), (5.18, 0.50, 0.98, 2.10, 2.4), (4.92, 0.82, 0.82, 2.48, 2.8),
        (4.50, 1.03, 0.74, 2.76, 3.2), (3.90, 1.15, 0.71, 2.94, 3.8), (3.10, 1.20, 0.70, 3.00, 4.5),
        (2.20, 1.22, 0.70, 3.00, 5.0), (-3.30, 1.22, 0.70, 3.00, 5.0), (-4.10, 1.18, 0.86, 3.00, 4.8),
        (-4.90, 1.00, 1.42, 3.00, 4.2), (-5.70, 0.72, 2.02, 3.00, 3.4)]
BOOM = [(-5.70, 0.72, 2.02, 3.00, 3.4), (-6.40, 0.54, 2.14, 3.00, 2.6), (-9.00, 0.40, 2.42, 3.02, 2.4),
        (-11.90, 0.26, 2.66, 3.08, 2.3)]
# engine cowling on the cabin roof: x, half-width, bottom, top (dust filters in front, gearbox hump, fan housing)
FAIR = [(3.30, 0.80, 2.94, 3.55), (3.12, 1.00, 2.94, 3.74), (1.60, 1.05, 2.94, 3.80), (0.75, 1.06, 2.94, 3.98),
        (-0.70, 1.06, 2.94, 3.98), (-1.30, 1.02, 2.94, 3.86), (-2.90, 0.92, 2.94, 3.78), (-3.55, 0.62, 2.94, 3.46),
        (-4.10, 0.28, 2.94, 3.08)]
E_FAIR = 3.5
TANK_Y, TANK_R, TANK_Z = 1.56, 0.44, 1.14
TANKS = {1: (1.30, -1.25), -1: (2.35, -1.25)}           # front / rear x (the left tank behind the sliding door)
GEAR_M, GEAR_N = -1.40, 2.90             # main gear x, nose gear x (design)
WR_M, WR_N = 0.43, 0.30                  # wheel radii (865 x 280 mm main, 595 x 185 nose)
TRACK = 2.25                             # main wheel y (track 4.5 m)
CAB = (1.22, 0.70, 3.00)
SMOKE_T = {"SMOKE01": (-1.12, 1.40, 3.26), "SMOKE02": (-1.12, -1.40, 3.26)}


def fuselage(b):
    """(1) the lofted airframe in the design frame, its nose stretched (warp); (2) the round parts at their real x."""
    b.loft([se_ring(x, W, zb, zt, 26, e) for x, W, zb, zt, e in FUSE])
    b.group = G_BOOM_AFT
    b.loft([se_ring(x, W, zb, zt, 20, e) for x, W, zb, zt, e in BOOM])
    b.group = 0
    b.loft([se_ring(x, W, zb, zt, 20, E_FAIR) for x, W, zb, zt in FAIR])
    # cockpit side blisters (bulged sliding windows)
    for s in (1, -1):
        b.box((3.95, s * 1.15, 2.40), (0.78, 0.08, 0.46), PAINT_GLASS)
    warp(b)
    engines(b)
    # mast from the hump up to the hub (on the airframe: it does not turn with the head)
    def tilt(p):
        return tuple(HUB + Matrix.Rotation(TILT, 3, "Y") @ Vector(p))
    b.cyl(tilt((0, 0, -0.62)), tilt((0, 0, -0.30)), 0.24, 0.20, seg=14, paint=PAINT_METAL)
    tanks(b)
    tail(b)
    gear(b)
    nose_parts(b)
    # antennas, beacons, steps, flare dispensers
    b.group = G_ANT
    b.box((-6.8, 0, 3.10), (0.50, 0.04, 0.26), PAINT_METAL)            # whip antenna fairing on the boom
    b.box((-2.6, -0.6, 0.62), (0.30, 0.03, 0.16), PAINT_METAL)          # belly antenna
    b.cyl((-1.9, 0, 0.70), (-1.9, 0, 0.58), 0.10, seg=8, paint=PAINT_LIGHT)   # belly beacon
    b.cyl((-4.9, 0, 3.00), (-4.9, 0, 3.14), 0.08, seg=8, paint=PAINT_LIGHT)   # top beacon
    b.group = 0
    for s in (1, -1):
        b.box((wx(3.4), s * 1.21, 0.95), (0.32, 0.10, 0.05), PAINT_METAL)     # cockpit step
        b.group = G_BOOM_AFT
        b.box((-7.4, s * 0.50, 2.55), (0.55, 0.10, 0.26))                     # flare dispenser on the boom side
        b.box((-7.4, s * 0.56, 2.55), (0.48, 0.03, 0.20), PAINT_BLACK)
        b.group = 0
    # sliding door rail (left), hoist arm over the door
    b.box((1.9, 1.235, 2.78), (2.1, 0.03, 0.05), PAINT_METAL)
    b.box((2.55, 1.30, 3.06), (0.60, 0.22, 0.14))
    b.cyl((2.75, 1.45, 3.00), (2.75, 1.45, 2.86), 0.06, seg=8, paint=PAINT_METAL)


def engines(b):
    """Twin TV3-117 under the cowling: round dust filters (PZU) in front of the intakes, the exhausts turned out to
    the sides, the oil-cooler fan intake behind the gearbox, the IR jammer pot, the APU exhaust."""
    b.group = G_PZU
    for s in (1, -1):
        y, z = s * 0.50, 3.36
        revolve(b, (3.22, y, z), (1, 0, 0), [(0.0, 0.30), (0.06, 0.40), (0.42, 0.41), (0.56, 0.36), (0.68, 0.24),
                                             (0.74, 0.08)], seg=14)
        b.cyl((3.18, y, z), (3.30, y, z), 0.34, seg=14, paint=PAINT_BLACK, caps=(True, False))            # the air gap behind
    b.group = G_EXH
    for s in (1, -1):
        ex = Vector(SMOKE_T["SMOKE01" if s > 0 else "SMOKE02"])
        b.cyl((-0.25, s * 0.86, 3.38), (-0.70, s * 1.12, 3.32), 0.27, 0.28, seg=12, caps=(True, False))
        b.cyl((-0.70, s * 1.12, 3.32), (ex.x, ex.y, ex.z), 0.28, 0.29, seg=12, caps=(False, False))
        b.cyl((ex.x + 0.01, ex.y - s * 0.01, ex.z), (ex.x - 0.02, ex.y + s * 0.02, ex.z), 0.25, seg=12,
              paint=PAINT_BLACK)
        b.box((1.4, s * 1.03, 3.42), (1.2, 0.04, 0.22), PAINT_GRILLE)                # cowling side louvres
    b.group = 0
    # oil-cooler fan intake: a round grille facing forward-up behind the gearbox
    b.cyl((-1.28, 0, 3.86), (-1.18, 0, 3.98), 0.48, seg=14, paint=PAINT_GRILLE)
    b.cyl((-1.32, 0, 3.80), (-1.28, 0, 3.86), 0.52, 0.48, seg=14, paint=PAINT_METAL, caps=(False, False))
    # IR jammer pot (Lipa-style) on the rear cowling
    b.group = G_JAM
    b.cyl((-3.10, 0, 3.66), (-3.10, 0, 3.92), 0.22, seg=12, paint=PAINT_METAL)
    b.cyl((-3.10, 0, 3.92), (-3.10, 0, 4.28), 0.30, 0.26, seg=14, paint=PAINT_GLASS)
    b.cyl((-3.10, 0, 4.28), (-3.10, 0, 4.34), 0.26, 0.12, seg=14, paint=PAINT_METAL)
    b.group = 0
    # APU exhaust on the right of the rear cowling
    b.cyl((-2.6, -0.85, 3.30), (-2.9, -1.0, 3.28), 0.10, seg=8, paint=PAINT_BLACK)


def tanks(b):
    """External fuel tanks low on the cabin sides; the heater in front of the right one."""
    for s, g in ((1, G_TANK_L), (-1, G_TANK_R)):
        b.group = g
        x0, x1 = TANKS[s]
        L = x0 - x1
        revolve(b, (x0, s * TANK_Y, TANK_Z), (-1, 0, 0),
                [(0.0, 0.06), (0.10, 0.26), (0.28, 0.40), (0.50, TANK_R), (L - 0.50, TANK_R), (L - 0.22, 0.36),
                 (L - 0.06, 0.18), (L, 0.04)], seg=12)
        for xs in (x0 - 0.55, x1 + 0.55):                                          # straps
            b.box((xs, s * (TANK_Y - 0.05), TANK_Z), (0.08, 0.86, 0.90), PAINT_METAL)
    b.group = G_TANK_R
    revolve(b, (3.05, -1.48, 1.18), (-1, 0, 0), [(0.0, 0.10), (0.12, 0.26), (0.62, 0.28), (0.70, 0.20)], seg=12)
    b.cyl((3.06, -1.48, 1.18), (3.10, -1.48, 1.18), 0.09, seg=8, paint=PAINT_BLACK)
    b.group = 0


def tail(b):
    """Tail pylon (swept, the tail rotor gearbox on its left), the stabiliser through the boom, the tail bumper."""
    b.group = G_FIN
    b.loft([foil(-10.95, -12.40, 0.40, (0, 0, 2.86), (1, 0, 0), (0, 1, 0)),
            foil(-12.00, -13.10, 0.34, (0, 0, 3.80), (1, 0, 0), (0, 1, 0)),
            foil(-12.62, -13.38, 0.22, (0, 0, 4.62), (1, 0, 0), (0, 1, 0))])
    b.cyl((TR.x, 0.10, TR.z), (TR.x, TR.y - 0.12, TR.z), 0.24, 0.17, seg=12)
    b.cyl((-13.30, 0, 4.50), (-13.38, 0, 4.58), 0.06, seg=8, paint=PAINT_LIGHT)
    b.group = G_STAB
    for s in (1, -1):
        b.loft([foil(-10.25, -11.15, 0.12, (0, s * 0.10, 2.72), (1, 0, 0), (0, 0, 1)),
                foil(-10.55, -11.15, 0.08, (0, s * 1.45, 2.72), (1, 0, 0), (0, 0, 1))])
    b.group = G_BOOM_AFT
    # tail bumper strut and skid
    b.cyl((-10.6, 0, 2.62), (-10.9, 0, 1.72), 0.06, seg=6, paint=PAINT_METAL)
    b.cyl((-11.5, 0, 2.70), (-10.95, 0, 1.72), 0.05, seg=6, paint=PAINT_METAL)
    b.box((-10.95, 0, 1.68), (0.40, 0.14, 0.07), PAINT_METAL)
    b.group = 0


def gear(b):
    """Tripod main gear (oleo from the cabin side, a V of struts to the belly) with one big wheel; twin nose wheels."""
    for s, g in ((1, G_GEAR_L), (-1, G_GEAR_R)):
        b.group = g
        y = s * TRACK
        b.cyl((GEAR_M + 0.10, s * 1.22, 1.95), (GEAR_M, y - s * 0.16, WR_M + 0.08), 0.09, 0.08, seg=8,
              paint=PAINT_METAL)                                                     # oleo
        for dx in (0.55, -0.45):
            b.cyl((GEAR_M + dx, s * 0.85, 0.74), (GEAR_M, y - s * 0.16, WR_M), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((GEAR_M, y - s * 0.20, WR_M), (GEAR_M, y + s * 0.02, WR_M), 0.06, seg=8, paint=PAINT_METAL)
        wheel(b, GEAR_M, y, 0.28, WR_M)
    b.group = G_GEAR_N
    b.cyl((GEAR_N + 0.12, 0, 0.74), (GEAR_N, 0, WR_N), 0.07, seg=8, paint=PAINT_METAL)
    b.cyl((GEAR_N, -0.24, WR_N), (GEAR_N, 0.24, WR_N), 0.045, seg=8, paint=PAINT_METAL)
    for dy in (-0.15, 0.15):
        wheel(b, GEAR_N, dy, 0.18, WR_N)
    b.group = 0


def wheel(b, x, y, w, r):
    b.ring_tube((x, r), r * 0.55, r, y - w / 2, y + w / 2, seg=12, paint=PAINT_RUBBER)
    b.cyl((x, y - w * 0.42, r), (x, y + w * 0.42, r), r * 0.56, seg=10, paint=PAINT_METAL)


MG = met(WP["NVHELIX"]["MINIGUN"]["wt"])                 # minigun pivot (metres)
MUZ = met(WP["NVHELIX"]["MUZZLE03"]["wt"])               # its muzzle
BALL = Vector((5.50, 0.0, 1.30))                         # the ball mount in the lower nose glazing


def nose_parts(b):
    """The gun's ball mount in the lower nose (the gun itself is MINIGUN), pitot tubes, a landing light."""
    b.group = G_NOSE
    b.cyl((BALL.x - 0.26, 0, BALL.z), (BALL.x - 0.02, 0, BALL.z), 0.20, 0.22, seg=16)
    b.group = 0
    for s in (1, -1):
        b.cyl((wx(4.9), s * 0.78, 2.55), (wx(4.9) + 0.70, s * 0.78, 2.55), 0.025, 0.012, seg=6, paint=PAINT_METAL)
        b.cyl((wx(4.6), s * 0.55, 0.76), (wx(4.6), s * 0.55, 0.68), 0.11, seg=10, paint=PAINT_LIGHT)


def minigun():
    """MINIGUN (on its bone): the ball and a gun from the ball to MUZZLE03 (pointing forward-down)."""
    g = Builder("MINIGUN")
    d = (MUZ - BALL).normalized()
    g.cyl(tuple(BALL - d * 0.18), tuple(BALL + d * 0.04), 0.17, 0.17, seg=16, paint=PAINT_METAL)
    g.cyl(tuple(BALL + d * 0.04), tuple(BALL + d * 0.22), 0.10, 0.08, seg=12, paint=PAINT_METAL)
    side = Vector((0, 1, 0))
    up = d.cross(side).normalized()
    L = (MUZ - BALL).length + 0.10
    for k in range(6):
        a = 2 * math.pi * k / 6
        o = side * (0.05 * math.cos(a)) + up * (0.05 * math.sin(a))
        g.cyl(tuple(BALL + d * 0.20 + o), tuple(BALL + d * L + o), 0.020, seg=6, paint=PAINT_BLACK)
    g.cyl(tuple(BALL + d * (L - 0.12)), tuple(BALL + d * (L - 0.06)), 0.085, seg=10, paint=PAINT_METAL)
    g.cyl(tuple(BALL + d * 0.30), tuple(BALL + d * 0.36), 0.085, seg=10, paint=PAINT_METAL)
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


def main_blades(b, lengths=None, phase=0.0, droop=0.12):
    """Five blades (NVHELIX_PROPS01, rotor frame), 0.66 m chord (real 0.52: a little chunkier)."""
    for k in range(NBLADE):
        b.group = G_BLADE + k
        L = R_MAIN if lengths is None else lengths[k]
        if L <= 0:
            continue
        a = math.radians(phase + 360 / NBLADE * k)
        dr = droop if lengths is None else droop * (2.5 if L < R_MAIN * 0.6 else 1.0)
        rings, last = [], 0.0
        for r, ch, tw in ((0.95, 0.40, 8), (1.55, 0.66, 7), (L * 0.55, 0.66, 4), (L - 0.30, 0.66, 1), (L, 0.56, 0)):
            if r > L or r < last + 0.1:
                continue
            last = r
            rings.append(blade_ring(r, a, ch, 0.12 if r > 1.4 else 0.17, 0.05 - dr * (r / R_MAIN) ** 2, tw))
        b.loft(rings)
    b.group = 0


def main_head(b):
    """The five-arm rotor head (PROPELLER01, rotor frame: hub at the origin, axis z): hub, arms with the drag dampers,
    swashplate, the spinner cap."""
    b.cyl((0, 0, -0.16), (0, 0, 0.16), 0.48, seg=16, paint=PAINT_METAL)
    b.cyl((0, 0, 0.16), (0, 0, 0.34), 0.30, 0.18, seg=14)
    b.cyl((0, 0, -0.30), (0, 0, -0.16), 0.24, seg=14, paint=PAINT_METAL)
    b.cyl((0, 0, -0.48), (0, 0, -0.38), 0.44, 0.42, seg=14, paint=PAINT_METAL)       # swashplate
    for k in range(NBLADE):
        a = math.radians(360 / NBLADE * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        p = Vector((-math.sin(a), math.cos(a), 0))
        b.cyl(tuple(d * 0.38), tuple(d * 1.05 + Vector((0, 0, 0.03))), 0.12, 0.10, seg=8)
        b.cyl(tuple(d * 0.45 + p * 0.20 + Vector((0, 0, 0.10))), tuple(d * 0.95 + p * 0.10 + Vector((0, 0, 0.08))),
              0.06, seg=6, paint=PAINT_METAL)                                                     # damper
        q = d * 0.52 - p * 0.18
        b.cyl((q.x, q.y, -0.42), (q.x, q.y, 0.02), 0.03, seg=5, paint=PAINT_METAL)                    # pitch link


def tail_rotor(b, blades=True):
    """The hub and (blades) three blades (PROPELLER02, rotor frame: axis z = the tail rotor shaft, out to +y). In the
    game models the blades are the blur disc (blur_disc) and only the hub is solid."""
    b.cyl((0, 0, -0.16), (0, 0, 0.12), 0.18, seg=12, paint=PAINT_METAL)
    b.cyl((0, 0, 0.12), (0, 0, 0.24), 0.18, 0.07, seg=12, paint=PAINT_METAL)
    for k in (range(NTAIL) if blades else ()):
        a = math.radians(360 / NTAIL * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = Vector((-math.sin(a), math.cos(a), 0))
        def s(r, w):
            return foil(w * 0.3, -w * 0.7, 0.06, d * r, c, (0, 0, 1))
        b.loft([s(0.16, 0.20), s(0.38, 0.34), s(R_TAIL - 0.12, 0.34), s(R_TAIL, 0.24)])


# ============================================================================================ rotor blur
# EA's Helix draws its turning blades as wide translucent blur sectors (NVHELIX_PROPS01/02: three wedges each,
# AVComanche_p.tga, alpha blended): in the game a spinning rotor reads as a soft disc with mass, never as sticks.
# Ours the same way: per blade a sector from the blade (its leading edge: the dark, nearly opaque core of the texture)
# back against the turn, fading out (RM_Mi17Blur: u across the sector, leading edge at u 0; v along the radius,
# hub at v 0); both faces. The main rotor turns clockwise from above (the trailing side is at larger angles in the
# rotor frame), the tail rotor the other way in its own frame.
BLUR_MAIN = 34.0             # degrees of smear behind each main blade (5 blades: about half the disc)
BLUR_TAIL = 52.0             # behind each tail blade (3 blades)


def blur_disc(n, R, r0, span, sign, lengths=None, droop=0.0, seg=(3, 4)):
    """Mesh dict (rotor frame, metres): n sectors from r0 to R (or lengths[k]; 0 = no blade), span degrees behind
    each blade (sign: +1 = trailing side at larger angles), droop: the tips this much lower (as the solid blades)."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    nr, na = seg
    for k in range(n):
        L = R if lengths is None else lengths[k]
        if L <= r0 + 0.2:
            continue
        a0 = math.radians(360.0 / n * k)
        grid = []
        for i in range(nr + 1):
            r = r0 + (L - r0) * i / nr
            z = 0.05 - droop * (r / R) ** 2
            v = r / R
            grid.append([((r * math.cos(a0 + sign * math.radians(span) * j / na),
                           r * math.sin(a0 + sign * math.radians(span) * j / na), z), (0.04 + 0.92 * j / na, v))
                         for j in range(na + 1)])
        for face in (1, -1):
            base = len(md["verts"])
            for row in grid:
                for (p, uv) in row:
                    md["verts"].append(p)
                    md["normals"].append((0.0, 0.0, float(face)))
                    md["uvs"].append(uv)
            w = na + 1
            for i in range(nr):
                for j in range(na):
                    a, b_, c, d = base + i * w + j, base + i * w + j + 1, base + (i + 1) * w + j + 1, base + (i + 1) * w + j
                    if (face > 0) == (sign > 0):
                        md["tris"] += [(a, b_, c), (a, c, d)]
                    else:
                        md["tris"] += [(a, c, b_), (a, d, c)]
    return md


def blur_texture(h=256, w=64, tip=(0.93, 0.975), seed=5):
    """RM_Mi17Blur (RGBA, top row = v 0 = the hub): dark blade grey, the leading edge nearly opaque, the smear fading
    behind it; faint streaks along the turn; the painted tip band (yellow, then the white end) as a blurred ring."""
    rng = np.random.default_rng(seed)
    v = (np.arange(h)[:, None] + 0.5) / h
    u = (np.arange(w)[None, :] + 0.5) / w
    # the sector's u runs 0.04 .. 0.96 (blade .. end of the smear); both texture edges stay clear, so the wrapping
    # bilinear filter never draws the opaque core along the far edge of a sector
    uu = np.clip((u - 0.04) / 0.92, 0, 1)
    core = np.clip(1.0 - (uu - 0.05) / 0.06, 0, 1)                      # the blade itself
    smear = 0.58 * np.exp(-uu * 2.0) * (1.0 - uu) ** 0.5
    a = np.maximum(core * 0.86, smear)
    a *= np.clip((u - 0.02) / 0.02, 0, 1) * np.clip((0.98 - u) / 0.02, 0, 1)
    streak = 1.0 + 0.22 * (rng.standard_normal((h, 1)).repeat(w, 1))
    streak = np.clip(np.convolve(streak[:, 0], np.ones(5) / 5, "same"), 0.6, 1.4)[:, None]
    a = a * streak
    a *= np.clip((v - 0.05) / 0.08, 0, 1)                               # fades in from the hub
    a *= np.clip((1.0 - v) / 0.012, 0, 1)                               # a soft tip
    col = np.zeros((h, w, 3)) + np.array([0.11, 0.115, 0.11])
    col += 0.05 * (rng.standard_normal((h, 1)) * np.ones((1, w)))[..., None] * 0.5
    band = (v >= tip[0]) & (v < tip[1])
    end = v >= tip[1]
    col = np.where(band[..., None], np.array([0.86, 0.68, 0.10]), col)
    col = np.where(end[..., None], np.array([0.90, 0.90, 0.86]), col)
    a = np.where(band | end, np.maximum(a, 0.6 * np.exp(-uu * 1.6) * np.clip((0.98 - u) / 0.02, 0, 1)
                                        * np.clip((u - 0.02) / 0.02, 0, 1)), a)
    a = np.where(v < 0.05, 0.0, a)
    img = np.concatenate([np.clip(col, 0, 1), np.clip(a, 0, 1)[..., None]], -1)
    return img.astype(np.float32)


def blur_mesh(md, T, name, bone_, texture="RM_Mi17Blur.tga"):
    """The blur dict moved into model space by T (rotor frame metres -> game units at the bone's base pose)."""
    R3 = T.to_3x3()
    out = dict(name=name, bone=bone_, kind="blur", texture=texture, uvs=list(md["uvs"]), tris=list(md["tris"]),
               shadow=False)
    out["verts"] = [tuple(T @ Vector(p)) for p in md["verts"]]
    out["normals"] = [tuple((R3 @ Vector(nv)).normalized()) for nv in md["normals"]]
    return out


# ============================================================================================ add-ons (metres)
WA = met(WP["NVHELIX"]["WEAPONA01"]["wt"])               # bomb release point, left (x -2.86, y 3.18, z 2.19)


def bombwing():
    """BOMBWING (napalm upgrade): the armed Mi-8's outriggers from the cabin sides (behind the main gear), a
    diagonal strut from the lower cabin side, two pylons a side: a rocket pod inboard, the napalm canister outboard
    (centred on WEAPONA01/02)."""
    b = Builder("BOMBWING")
    for s, g in ((1, G_WING_L), (-1, G_WING_R)):
        b.group = g
        ya = abs(WA.y) + (0.0 if s > 0 else -0.1)
        tip = Vector((WA.x, s * (ya + 0.25), WA.z + 0.46))
        b.loft([foil(WA.x + 0.70, WA.x - 0.75, 0.22, (0, s * 1.15, 2.50), (1, 0, 0), (0, 0, 1)),
                foil(tip.x + 0.48, tip.x - 0.48, 0.16, (0, tip.y, tip.z), (1, 0, 0), (0, 0, 1))])
        b.cyl((WA.x - 0.05, s * 1.20, 1.05), (WA.x - 0.05, s * (ya - 0.75), tip.z - 0.05), 0.055, seg=8,
              paint=PAINT_METAL)
        # pylons
        for yp in (ya, ya - 0.95):
            b.box((WA.x, s * yp, WA.z + 0.33), (0.80, 0.10, 0.18), PAINT_METAL)
        # napalm canister on WEAPONA (tank shape, red bands painted, fins at the back)
        cx = Vector((WA.x, s * ya, WA.z))
        b.group = g
        revolve(b, (cx.x + 1.15, cx.y, cx.z), (-1, 0, 0), [(0.0, 0.05), (0.15, 0.17), (0.45, 0.24), (1.55, 0.24),
                                                             (1.85, 0.15), (1.95, 0.05)], seg=12, paint=PAINT_TARP)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            size = (0.34, 0.03, 0.30) if k % 2 else (0.34, 0.30, 0.03)
            b.box((cx.x - 0.70, cx.y + 0.16 * math.cos(a), cx.z + 0.16 * math.sin(a)), size, PAINT_TARP)
        # rocket pod inboard (UB-32 style: a round pod with a blunt front full of tubes)
        b.group = G_POD
        pc = Vector((WA.x, s * (ya - 0.95), WA.z + 0.02))
        revolve(b, (pc.x + 0.85, pc.y, pc.z), (-1, 0, 0), [(0.0, 0.20), (0.06, 0.24), (1.45, 0.24), (1.70, 0.12),
                                                            (1.78, 0.03)], seg=12)
        b.cyl((pc.x + 0.86, pc.y, pc.z), (pc.x + 0.84, pc.y, pc.z), 0.19, seg=12, paint=PAINT_BLACK)
    b.group = 0
    return b


SPK = {1: met(WP["NVHELIX_S"]["SPEAKERUP01"]["wt"]), -1: met(WP["NVHELIX_S"]["SPEAKERUP02"]["wt"])}
LAMP = {1: met(WP["NVHELIX_S"]["REDLIGHT05"]["wt"]), -1: met(WP["NVHELIX_S"]["REDLIGHT06"]["wt"])}


def speakers(hc):
    """Loudspeaker arrays (SPEAKERUP01 left, 02 right) beside the cabin, just ahead of the main gear: an amplifier
    box on the cabin wall over the fuel tank, a beam out to a post, four horns facing out in two rows under the red
    beacon on the post top (its sprite is REDLIGHT05/06); team colour on the amplifier box."""
    b = Builder("SPEAKERS")
    W = CAB[0]
    for s, g in ((1, G_SPK_L), (-1, G_SPK_R)):
        b.group = g
        lp = LAMP[s]
        x, yp = lp.x, lp.y
        ay = abs(yp)
        bx = s * (W + 0.27)
        b.box((x, bx, 2.10), (0.70, 0.50, 0.46))                                      # amplifier box
        b.box((x, s * (W + 0.52 + ay) / 2, 2.12), (0.18, ay - W - 0.50, 0.14), PAINT_METAL)   # beam
        b.cyl((x, s * (W + 0.02), 2.75), (x, yp - s * 0.05, lp.z - 0.18), 0.035, seg=8, paint=PAINT_METAL)  # brace
        b.cyl((x, yp, 1.02), (x, yp, lp.z - 0.12), 0.06, seg=8, paint=PAINT_METAL)   # post
        n = 0
        for z in (lp.z - 0.36, lp.z - 0.74):
            for dx in (0.21, -0.21):
                n += 1
                if n == 3 and s < 0:
                    b.group = G_SPK_HORN
                xx = x + dx
                b.cyl((xx, yp - s * 0.12, z), (xx, yp + s * 0.08, z), 0.12, 0.11, seg=12)             # driver
                b.cyl((xx, yp + s * 0.08, z), (xx, yp + s * 0.46, z - 0.03), 0.08, 0.20, seg=14, caps=(False, False))
                b.cyl((xx, yp + s * 0.44, z - 0.03), (xx, yp + s * 0.46, z - 0.03), 0.19, seg=14, paint=PAINT_BLACK,
                      caps=(False, True))
                b.cyl((xx, yp + s * 0.08, z), (xx, yp + s * 0.42, z - 0.03), 0.06, 0.17, seg=14, paint=PAINT_BLACK,
                      caps=(False, False))
                b.group = g
        b.cyl((x, yp, lp.z - 0.14), (x, yp, lp.z - 0.06), 0.11, seg=10, paint=PAINT_METAL)
        b.cyl((x, yp, lp.z - 0.06), (x, yp, lp.z + 0.08), 0.08, 0.06, seg=10, paint=PAINT_LIGHT)
        # team colour: a board on the amplifier box's top and one on its outer face
        hc.group = g
        hc.box((x, bx, 2.33 + 0.012 + 0.015), (0.64, 0.44, 0.03))
        hc.box((x, bx + s * (0.25 + 0.012 + 0.01), 2.08), (0.60, 0.02, 0.34))
    b.group = 0
    hc.group = 0
    return b


BK = met(WP["NVHELIX_B"]["BUNKER01"]["wt"])
BKX0, BKX1 = min(BK.x + 2.30, 2.15), BK.x - 2.35          # the compartments end where the cockpit narrows
BKM = (BKX0 + BKX1) / 2
BKZ0 = 1.68                                              # above the fuel tanks


def bunker(hc):
    """BUNKER01: armoured fighting compartments bolted to both cabin sides (over the fuel tanks), three firing slits
    with gun barrels each, a sloped top plate; team colour on the top plates."""
    b = Builder("BUNKER")
    W = CAB[0]
    x0, x1 = BKX0, BKX1
    zm = (BKZ0 + 2.72) / 2
    for s in (1, -1):
        b.group = G_BK
        y0, y1 = sorted((s * (W - 0.03), s * (W + 0.48)))
        b.prism_y([(x0, BKZ0), (x1, BKZ0), (x1 - 0.22, zm), (x1, 2.72), (x0, 2.72), (x0 + 0.22, zm)], y0, y1)
        ym = s * (W + 0.24)
        b.loft([[(x0 - 0.05, s * (W - 0.02), 2.70), (x1 + 0.05, s * (W - 0.02), 2.70),
                 (x1 + 0.05, s * (W - 0.02), 2.98), (x0 - 0.05, s * (W - 0.02), 2.98)],
                [(x0 - 0.05, ym + s * 0.25, 2.70), (x1 + 0.05, ym + s * 0.25, 2.70),
                 (x1 + 0.05, ym + s * 0.25, 2.78), (x0 - 0.05, ym + s * 0.25, 2.78)]])
        b.group = G_BK_PLATE if s < 0 else G_BK
        b.box((BKM, s * (W + 0.52), BKZ0 + 0.16), ((x0 - x1) * 0.92, 0.06, 0.30))   # skirt plate
        b.group = G_BK
        for xc in (BKM + 1.05, BKM, BKM - 1.05):
            b.box((xc, s * (W + 0.485), 2.28), (0.62, 0.04, 0.15), PAINT_BLACK)    # firing slit
            b.box((xc, s * (W + 0.52), 2.42), (0.76, 0.09, 0.05), PAINT_METAL)     # visor
            b.cyl((xc + 0.15, s * (W + 0.45), 2.28), (xc + 0.15, s * (W + 0.85), 2.26), 0.035, seg=6,
                  paint=PAINT_BLACK)
        hc.group = G_BK
        a0, a1 = s * (W + 0.02), s * (W + 0.44)
        za, zb_ = 2.995 + 0.012, 2.80 + 0.012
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
    # TURRET01 is upright at (25.7, 0, 3.5), the Mi-17's chin is at game z ~2.0-3.0 there: a fairing up into it
    t01.cyl((0, 0, 0.30), (0, 0, -1.78), 1.00, 1.15, seg=20)
    t01.cyl((0, 0, -1.78), (0, 0, -2.35), 1.30, 1.22, seg=20)
    t01.cyl((0, 0, -2.35), (0, 0, -2.55), 1.10, 0.95, seg=20, paint=PAINT_METAL)
    pe = F["TURRET01"].inverted() @ F["TURRETEL"].translation          # the pitch axis (local)
    for s in (1, -1):
        t01.loft([[(0.55, s * 0.80, -2.4), (-0.55, s * 0.80, -2.4), (-0.55, s * 0.98, -2.4), (0.55, s * 0.98, -2.4)],
                  [(pe.x + 0.45, s * 0.80, pe.z), (pe.x - 0.45, s * 0.80, pe.z), (pe.x - 0.45, s * 0.98, pe.z),
                   (pe.x + 0.45, s * 0.98, pe.z)]])
        t01.cyl((pe.x, s * 0.98, pe.z), (pe.x, s * 1.12, pe.z), 0.36, seg=12, paint=PAINT_METAL)   # pivot cap
    el = Builder("TURRETEL")
    el.box((-0.6, 0, 0.35), (3.4, 1.50, 1.30))
    el.box((-0.4, 0, -0.45), (2.4, 1.10, 0.40), PAINT_METAL)                  # feed cover (on top: local -z)
    for s in (1, -1):
        el.cyl((-0.2, s * 0.70, 0.55), (-0.2, s * 1.30, 0.55), 0.42, seg=12)  # trunnions to the gun housings
        el.box((-1.9, s * 1.0, 0.30), (1.4, 0.55, 0.95))                      # ammo boxes behind
    el.cyl((0.0, -0.80, 0.0), (0.0, 0.80, 0.0), 0.30, seg=12, paint=PAINT_METAL)   # pitch shaft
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
    """HOUSECOLOR01: the cowling's top panel, the fuel tanks' tops, a band round the tail boom, the pylon cap."""
    h = Builder("HOUSECOLOR01")
    h.group = G_HC_FAIR
    zs = 3.62
    shell_top(h, [(x, W, zb, zt) for x, W, zb, zt in FAIR if zt > zs + 0.10 and x < 2.9], zs, E_FAIR)
    for s, g in ((1, G_HC_TANK_L), (-1, G_HC_TANK_R)):
        h.group = g
        x0, x1 = TANKS[s]
        rings = []
        for x in (x0 - 0.62, x1 + 0.62):
            r = TANK_R + 0.014
            rings.append([(x, s * TANK_Y + r * math.cos(a), TANK_Z + r * math.sin(a))
                          for a in [math.radians(20 + 140 * i / 10) for i in range(11)]]
                         + [(x, s * TANK_Y + (r + 0.02) * math.cos(a), TANK_Z + (r + 0.02) * math.sin(a))
                            for a in [math.radians(160 - 140 * i / 10) for i in range(11)]])
        h.loft(rings)
    h.group = G_HC_BAND
    rings = []
    for x in (-8.10, -8.85):
        W, zb, zt, e = sec_at(BOOM, x)
        rings.append(se_ring(x, W + 0.028, zb - 0.028, zt + 0.028, 24, e))
    h.loft(rings)
    h.group = G_HC_FIN
    h.loft([foil(-12.30, -13.24, 0.30, (0, 0, 4.15), (1, 0, 0), (0, 1, 0)),
            foil(-12.60, -13.42, 0.25, (0, 0, 4.64), (1, 0, 0), (0, 1, 0))])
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
    return {"NVHELIX_PROPS01": main, "NVHELIX_PROPS02": tailr}


def smoke_targets(fname):
    t = {n: game(p) for n, p in SMOKE_T.items()}
    if fname == "NVHELIX_D":
        t["SMOKE03"] = game((-11.6, 0.0, 3.10))        # the tail
        t["SMOKE04"] = game((-0.2, 1.62, 1.50))        # left fuel tank
        t["SMOKE05"] = game((0.9, 0.70, 3.92))         # cowling top
        t["SMOKE06"] = game((wx(3.9), 0.40, 2.98))     # cockpit roof
    return t


def helix_anim(fname):
    """Our NVHELIX / NVHELIX_D: the rotors carried and spun (translation + quaternion keys every frame, relative to
    each bone's base transform: world = base @ T(t) @ R(q)), the exhaust / smoke bones carried (translation)."""
    pv = orig[fname].pivots
    idx = {p["name"].upper(): i for i, p in enumerate(pv)}
    ch, pose0 = [], {}
    for name, target in rot_targets().items():
        p = WP[fname][name]
        B = bmat(p)                       # its base world matrix (the parent PROPELLER0x is never animated)
        ts, qs = [], []
        for f in range(FRAMES):
            d = B.inverted() @ target(f)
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
    main_blades(bl)                 # the solid blades: previews only; the game models draw the blur disc
    tail_rotor(tr_, blades=False)
    hc = housecolour()
    bw = bombwing()
    mg = minigun()
    hc2 = Builder("HC2")
    sp = speakers(hc2)
    bk = bunker(hc2)
    F, t01, el, br, hcup = gattling_parts()
    broken = Builder("BROKEN")
    main_head(broken)
    main_blades(broken, lengths=[7.2, 2.3, 9.0, 0.0, 4.8], phase=10.0, droop=0.35)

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
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=G0 - 0.17 * S, zmax=G0 + 6.0 * S)
    for n in away:
        by[n].location = (0, 0, 0)
    bpy.context.view_layer.update()
    geo = dict(S=S, pivot=[X0, 0.0, G0], G=0.0, hub=list(HUB), tr=list(TR), r_main=R_MAIN, r_tail=R_TAIL,
               nose=[NOSE_X0, NOSE_K], fuse=FUSE, boom=BOOM, fair=FAIR, cab=list(CAB),
               tank=[TANK_Y, TANK_R, TANK_Z], tanks={str(k): v for k, v in TANKS.items()}, gear=[GEAR_M, GEAR_N],
               smoke=[list(v) for v in SMOKE_T.values()], ball=list(BALL), bk=[BKM, BK.y, BK.z],
               lamp=list(LAMP[1]), wa=list(WA), broken_z=BROKEN_Z / S)
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_STAB, [-1.0, 0.7, 3.6, 1.2], [-0.2, -1.6, 1.3, 0.9]],
                       hulk=[[-1.0, 0.0, 3.5, 1.7], [2.0, -1.0, 2.0, 1.4], [-6.5, 0.0, 2.6, 1.3], G_TANK_R])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {"RM_Mi17": "new", "RM_Mi17_D": "damaged", "RM_Mi17_D1": "hulk", "RM_Mi17HC": "hc", "RM_Mi17HC_D": "hc_damaged"}
    for name, var in tex.items():
        img = helix_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    blur = blur_texture()
    dds.save_dxt5(os.path.join(out_tex, "RM_Mi17Blur.dds"), blur)
    rmlib.save_png(os.path.join(out_prev, "RM_Mi17Blur.png"), blur[..., :3] * blur[..., 3:] + 0.5 * (1 - blur[..., 3:]))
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
                (by["PROPELLER01"], "PROPELLER01", "NVHELIX_PROPS01", "body", tx, at("NVHELIX_PROPS01")),
                (by["PROPELLER02"], "PROPELLER02", "NVHELIX_PROPS02", "body", tx, at("NVHELIX_PROPS02"))]
        m = [mesh(o, n, b_, k, t, T) for o, n, b_, k, t, T in body]
        # the turning blades: blur discs on the rotor bones (EA's mesh names), the broken blade missing in _D
        lengths = [0.0 if G_BLADE + k in drop else R_MAIN for k in range(NBLADE)]
        m.append(blur_mesh(blur_disc(NBLADE, R_MAIN, 0.75, BLUR_MAIN, 1, lengths, droop=0.12),
                           at("NVHELIX_PROPS01") @ rmain, "NVHELIX_PROPS01", "NVHELIX_PROPS01"))
        m.append(blur_mesh(blur_disc(NTAIL, R_TAIL, 0.20, BLUR_TAIL, -1, seg=(2, 4)),
                           at("NVHELIX_PROPS02") @ rtail, "NVHELIX_PROPS02", "NVHELIX_PROPS02"))
        m.append(dict(flash_quads(muz, fxb - muz, 4.2, 1.1), name="TURRETFX03", bone="TURRETFX03", kind="fx",
                      texture="EXTnkMzl01.tga"))
        pv = [mesh(o, n, "ROOTTRANSFORM", k, t) for o, n, b_, k, t, T in body if n != "BOMBWING"]
        pv += [blur_mesh(blur_disc(NBLADE, R_MAIN, 0.75, BLUR_MAIN, 1, lengths, droop=0.12), rmain, "BLUR01",
                         "ROOTTRANSFORM"),
               blur_mesh(blur_disc(NTAIL, R_TAIL, 0.20, BLUR_TAIL, -1, seg=(2, 4)), rtail, "BLUR02", "ROOTTRANSFORM")]
        write(fname, m, anim, pv)
        moved = {n: (tuple(round(v, 2) for v in bmat(WP[fname][n]).translation),
                     tuple(round(v, 2) for v in pose0[n].translation)) for n in pose0}
        notes.append((fname, moved))

    helicopter("NVHELIX", "RM_Mi17", "RM_Mi17HC")
    # damaged: scorched, the stabiliser and antennas shot away, one blade broken off
    dmg = {G_STAB, G_ANT, G_JAM, G_BLADE + 3}
    helicopter("NVHELIX_D", "RM_Mi17_D", "RM_Mi17HC_D", dmg)

    # ---------------------------------------------------------------- the crashed hull (HelixRubbleHull)
    # EA's hull is its airframe re-hung on the tilted HULL bone: ours moved by the same CHASSIS -> HULL difference,
    # settled into the ground; the tail boom broken off, right and nose gear gone, the team colour burnt
    T = bmat(WP["NVHELIX_D2"]["HULL"]) @ bmat(WP["NVHELIX"]["CHASSIS"]).inverted()
    hdrop = {G_BOOM_AFT, G_FIN, G_STAB, G_GEAR_R, G_GEAR_N, G_ANT, G_HC_BAND, G_HC_FIN, G_NOSE, G_JAM}
    hull_objs = [part("CHASSIS", hdrop), part("HOUSECOLOR01", hdrop)]
    zmin = min((T @ o.matrix_world @ v.co).z for o in hull_objs for v in o.data.vertices)
    T = Matrix.Translation((0, 0, -zmin - 0.45)) @ T
    hm = [mesh(o, "HULL", "HULL", "body", "RM_Mi17_D1", T) for o in hull_objs]
    write("NVHELIX_D2", [merge(hm, "HULL", "HULL", "body", "RM_Mi17_D1.tga")])
    notes.append(("NVHELIX_D2", {"settled": (round(-zmin - 0.45, 2), 0)}))

    # ---------------------------------------------------------------- the flying rotor (HelixBlades)
    # built BROKEN_Z units under the origin (baked there), written round the origin in the rotor plane
    pm = [mesh(by["BROKEN"], "PROPELLER02", "PROPELLER02", "body", "RM_Mi17_D1", Matrix.Translation((0, 0, -BROKEN_Z)))]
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

    gattling("NVHELIX_G", "RM_Mi17", "RM_Mi17HC")
    gattling("NVHELIX_GD", "RM_Mi17_D", "RM_Mi17HC_D", {G_GAT_SHROUD})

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

    speaker("NVHELIX_S", "RM_Mi17", "RM_Mi17HC")
    speaker("NVHELIX_SD", "RM_Mi17_D", "RM_Mi17HC_D", {G_SPK_HORN})

    # ---------------------------------------------------------------- battle bunker
    def bunker_file(fname, tx, hctx, drop=()):
        m = [mesh(part("BUNKER", drop), "BUNKER01", "BUNKER01", "body", tx),
             mesh(part("HC2", keep={G_BK}), "HOUSECOLOR01", "BUNKER01", "housecolor", hctx)]
        write(fname, m, None, [dict(q, bone="ROOTTRANSFORM") for q in m])

    bunker_file("NVHELIX_B", "RM_Mi17", "RM_Mi17HC")
    bunker_file("NVHELIX_BD", "RM_Mi17_D", "RM_Mi17HC_D", {G_BK_PLATE})

    # ---------------------------------------------------------------- posed previews (never packed)
    # the helicopter at frame 0 of its animation, alone, with the bomb wing, and with each add-on
    pvn = orig["NVHELIX"].pivots
    def pwrite(name, meshes):
        w3dwrite.write(os.path.join(out_posed, name + ".w3d"), "NVHELIX", pvn,
                       [m for m in meshes if m["tris"]])
    heli = previews["NVHELIX"]
    wing = [mesh(by["BOMBWING"], "BOMBWING", "ROOTTRANSFORM", "body", "RM_Mi17")]
    pwrite("mi17_posed", heli)
    pwrite("mi17d_posed", previews["NVHELIX_D"])
    pwrite("mi17_bombwing", heli + wing)
    pwrite("mi17_gattling", heli + previews["NVHELIX_G"])
    pwrite("mi17_speaker", heli + previews["NVHELIX_S"])
    pwrite("mi17_bunker", heli + previews["NVHELIX_B"])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-helix.txt"), "w") as f:
        f.write(f"Mi-17 for the Helix: {S} game units per metre, rotor axis at game x {X0}, ground at z {G0}; "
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
