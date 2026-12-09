"""AH-64E Apache Guardian for the realism mod: replaces the look of the USA Comanche (model AVComanche;
AmericaVehicleComanche, Lazr_, SupW_, CINE_ copies; the Airforce general's AirF_ Comanche uses AVComancheAG).

    blender -b --factory-startup --python apache.py -- --orig <dir with avcomanche*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avcomanche.w3d, avcomanche_d.w3d (REALLYDAMAGED / RUBBLE), avcomanche_d1.w3d (hulk),
avcomanche_d2.w3d (the rotor flying off: object ComancheBlades), avcomanche_d5.w3d (one broken blade:
OCL_HelicopterHitGround, every helicopter's crash), avcomancheag.w3d / avcomancheag_d.w3d (Airforce general: the same
helicopter, as EA's, whose AG model only had another rotor-blur texture; it also shares the cameo images, which
realunits.py renders from the AG model),
<out>/Art/Textures/RM_Apache*.dds, <out>/build-report-apache.txt and previews in <out>/preview-apache.

Bones: read from --orig and written back unchanged. The W3D files also carry their own rotor animation
(the INI plays <file>.<file>, e.g. AVComanche.AVComanche): it spins PROPELLER01 (main rotor hub, the blades on its
child AVCOMANCHE_PROP) and PROPELLER02 (tail rotor) about their local z. w3dwrite writes no animations, so this script
appends a generated one with the original's layout (pivots, frame count, rate, start angle and step per frame, all
pure rotations about the bone's z axis; the keys are computed here, not copied).

Built in metres (x forward, y left, z up, origin on the main rotor axis at the hub's height) and scaled by S game
units per metre: S = 2.62, the aircraft curve 2.80 * (D / 15) ** -0.4 for D = 17.7 m (length with the rotors
turning). The rotor is real (14.6 m across, 38 game units; the Comanche's disc was 50), the tail rotor 2.8 m. Game
size about 45 long (rotor tip to tail rotor tip) x 38 (disc) x 14 high; EA's Comanche 52 x 51 x 10.
At this scale the Comanche's bones sit far from the hub in metres: MUZZLE01 6.65 m ahead and 3.35 m under it, the
stores (WEAPONB) 3.17 m under it, at 1.75 / 2.70 m out, the tail rotor (PROPELLER02) 8.40 m behind and 2.31 m under
it. So the airframe is drawn in a design frame and fitted: its nose (ahead of x 2.7) is stretched 1.2x and its boom
(behind x -3.5) 1.4x along x (wx; the round parts are placed after that, at their real x, so they stay round), and
the whole airframe hangs 0.45 m lower under a taller mast (DZ). The pylons are lengthened down to the stores (0.5 m),
the wing runs out past the outer stations (span 6.2 m with the tips, real 5.2). The M230 sits on MUZZLE01's axis
with its barrel ending 0.6 m short of the bone: the flash starts at the barrel's end. The tail rotor turns on the
left of a ventral fin under the boom (the bone is under the boom; the real one is high on the fin); the stabilator
sits in front of the tail rotor disc. The rotor axis is the bone's (tilted 4.5 degrees forward). The ground (wheels)
is 4.05 m under the hub, 1.2 game units under the model's origin (EA's skids were at +0.5).

Sub-objects (names and bones as the original): CHASSIS (airframe, stub wings with the Hellfire launchers on the
outer stations, gun, Longbow radome: fixed, so it does not spin with the hub), PROPELLER01 (hub), AVCOMANCHE_PROP
(the four blades; hidden by RUBBLE SPECIAL_DAMAGED when the rotor flies off), PROPELLER02 (scissor tail rotor),
MISSILEUPGRADE (the M261 rocket pods on the inner stations, shown with Upgrade_ComancheRocketPods; the rockets
leave from the WEAPONB bones), TURRETFX01 (the gun's flash), HOUSECOLOR01 (fin cap, stabilator and wing tips, a
band round the boom, a stripe on the engine fairing, boards on the avionics bays). The original's NVBUGGY_M
mesh (a small leftover box at the root) is left out.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector, Quaternion  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import apache_paint  # noqa: E402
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


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


FILES = ("AVCOMANCHE", "AVCOMANCHE_D", "AVCOMANCHE_D1", "AVCOMANCHE_D2", "AVCOMANCHE_D5", "AVCOMANCHEAG",
         "AVCOMANCHEAG_D")
orig = {n: load(n) for n in FILES}
WP = {n: {p["name"]: p for p in w3dwrite.world_pivots([dict(p) for p in orig[n].pivots])} for n in FILES}
wp = WP["AVCOMANCHE"]

S = 2.62                                                  # aircraft curve: 2.80 * (17.7 / 15) ** -0.4
HUB = Vector(wp["PROPELLER01"]["wt"])                     # main rotor hub (game units)
M = Matrix.Translation((HUB.x, 0.0, HUB.z)) @ Matrix.Scale(S, 4)
G = -4.05                                                 # ground (wheels) in metres under the hub (real ~3.9)
DZ = -0.45                                                # the airframe hangs this much lower under the mast
NOSE_X0, NOSE_K = 2.70, 1.20                              # design frame -> real: the nose ahead of NOSE_X0 and
TAIL_X0, TAIL_K = -3.50, 1.40                             # the boom behind TAIL_X0 are stretched along x


def met(name, f="AVCOMANCHE"):
    v = Vector(WP[f][name]["wt"])
    return Vector(((v.x - HUB.x) / S, v.y / S, (v.z - HUB.z) / S))


def wx(x):
    """Design-frame x (the lofted airframe) to the real x it ends at after the nose / tail stretch."""
    if x > NOSE_X0:
        return NOSE_X0 + (x - NOSE_X0) * NOSE_K
    if x < TAIL_X0:
        return TAIL_X0 + (x - TAIL_X0) * TAIL_K
    return x


def warp(b):
    for v in b.bm.verts:
        v.co.x = wx(v.co.x)


MUZ = met("MUZZLE01")                                     # (6.65, 0, -3.35)
GUN_TIP = MUZ.x - 0.60                                    # the barrel ends here; the flash starts here (6.05)
TR = met("PROPELLER02")                                   # tail rotor hub (-8.40, 0, -2.31)
TR_Y = 0.42                                               # its disc on the left of the fin (along its axis)
TR_R = 1.40                                               # tail rotor radius (real 1.40)
WB_IN = abs(met("WEAPONB02").y)                           # inner stations (1.75 m)
WB_OUT = abs(met("WEAPONB01").y)                          # outer stations (2.70 m)
WB_Z = met("WEAPONB01").z                                 # store axis (-3.17)
WB_X = met("WEAPONB01").x                                 # rocket launch point (0.56)
SZ = WB_Z - DZ                                            # the store axis in the airframe's unshifted frame
_q = wp["PROPELLER01"]["wq"]
AXIS = Quaternion((_q[3], _q[0], _q[1], _q[2])) @ Vector((0, 0, 1))
TILT = math.atan2(AXIS.x, AXIS.z)                         # 4.5 degrees forward
R_ROT = 7.32                                              # main rotor radius (real 7.32)

# face groups
G_CANOPY, G_HF_L, G_HF_R, G_STAB_L, G_STAB_R, G_FIN, G_TAIL, G_GEAR, G_RADAR, G_SPON_R = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN, G_HC_STAB_L, G_HC_STAB_R, G_HC_BAND, G_HC_DOG, G_HC_SPON_L, G_HC_SPON_R = range(40, 49)
G_BLADE, G_BROKEN = 60, 64
G_POD_L, G_POD_R = 70, 71
BROKEN_OFF = Vector((0.0, 0.0, 40.0))                     # the loose blade piece is built (and baked) up here


# ============================================================================================ primitives
def sec(x, w, zt, zb, n=20, e=2.6):
    """Superellipse cross-section at x, half-width w, from zb to zt."""
    zc, h = (zt + zb) / 2, (zt - zb) / 2
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        pts.append((x, w * math.copysign(abs(ca) ** (2 / e), ca), zc + h * math.copysign(abs(sa) ** (2 / e), sa)))
    return pts


def foil(le, te, t, at, chord_dir, thick_dir):
    """Closed 8-point airfoil ring: leading edge at 'le', trailing edge at 'te' (scalars along chord_dir from 'at'),
    max thickness t along thick_dir."""
    at, cd, td = Vector(at), Vector(chord_dir), Vector(thick_dir)
    prof = [(0.0, 0.0), (0.06, 0.38), (0.28, 0.50), (0.65, 0.36), (1.0, 0.04), (1.0, -0.04), (0.65, -0.36),
            (0.28, -0.50), (0.06, -0.38)]
    out = []
    for f, d in prof:
        out.append(tuple(at + cd * (le + (te - le) * f) + td * (d * t)))
    return out


def ccw(pts):
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def tilt(p):
    """Point in the rotor's frame (axis z through the hub) to the model frame (the bone's forward tilt)."""
    return tuple(Matrix.Rotation(TILT, 3, "Y") @ Vector(p))


# ============================================================================================ airframe
FUSE = [  # x, half-width, top, bottom
    (4.66, 0.08, -1.98, -2.26), (4.48, 0.30, -1.66, -2.38), (4.05, 0.42, -1.48, -2.42), (3.30, 0.47, -1.36, -2.45),
    (2.50, 0.50, -1.18, -2.50), (1.50, 0.55, -0.98, -2.58), (0.50, 0.58, -0.92, -2.62), (-0.60, 0.58, -0.94, -2.58),
    (-1.70, 0.52, -1.05, -2.45), (-2.70, 0.40, -1.22, -2.25), (-3.50, 0.28, -1.34, -2.05), (-4.80, 0.22, -1.38, -1.92)]
BOOM = [(-4.75, 0.22, -1.38, -1.92), (-5.80, 0.19, -1.37, -1.83), (-6.90, 0.15, -1.33, -1.74), (-7.40, 0.07, -1.33, -1.62)]


def fuselage(b):
    """Three stages: (1) the lofted airframe in the design frame, then its nose and boom stretched along x (wx);
    (2) the round / bone-bound parts at their real x (so wheels and drums stay round), in the airframe's unshifted
    frame; (3) all of it lowered by DZ under the mast, then the mast and the radar in the real frame."""
    b.loft([sec(*r) for r in FUSE])
    b.group = G_TAIL
    b.loft([sec(*r) for r in BOOM])
    b.group = 0
    # wire cutters over the canopy and under the nose
    b.box((4.16, 0, -1.40), (0.30, 0.03, 0.10), PAINT_METAL)
    b.box((4.30, 0, -2.52), (0.30, 0.03, 0.12), PAINT_METAL)
    canopies(b)
    sponsons(b)
    tail(b)
    warp(b)
    # nose: TADS drum (its sensor windows face forward) and the PNVS ball on top
    xt, xp = wx(4.78), wx(4.60)
    b.cyl((xt, -0.44, -2.06), (xt, 0.44, -2.06), 0.31, seg=16)
    for s in (1, -1):
        b.box((xt + 0.30, s * 0.22, -2.06), (0.04, 0.24, 0.24), PAINT_GLASS)
        b.box((xt + 0.28, s * 0.22, -2.06), (0.06, 0.30, 0.30), PAINT_METAL)
    b.cyl((xp, 0, -1.70), (xp, 0, -1.50), 0.17, seg=12)
    b.box((xp + 0.16, 0, -1.58), (0.03, 0.16, 0.12), PAINT_GLASS)
    engines(b)
    # engine / transmission fairing ("doghouse")
    b.plan_z(ccw([(1.05, 0.0), (0.95, 0.42), (-1.70, 0.48), (-2.40, 0.25), (-2.40, -0.25), (-1.70, -0.48),
                  (0.95, -0.42)]), -1.02,
             ccw([(0.85, 0.0), (0.75, 0.32), (-1.55, 0.38), (-2.20, 0.18), (-2.20, -0.18), (-1.55, -0.38),
                  (0.75, -0.32)]), -0.50)
    wings(b)
    gun(b)
    tail_fittings(b)
    gear(b)
    b.bm.transform(Matrix.Translation((0, 0, DZ)))
    # the mast from the doghouse up to the hub
    b.cyl(tilt((0, 0, DZ - 0.54)), tilt((0, 0, -0.18)), 0.22, seg=14, paint=PAINT_METAL)
    b.cyl(tilt((0, 0, DZ - 0.54)), tilt((0, 0, DZ - 0.36)), 0.40, 0.26, seg=16)
    # Longbow fire control radar above the hub (on the fixed airframe: the real radome does not turn)
    b.group = G_RADAR
    b.cyl(tilt((0, 0, 0.12)), tilt((0, 0, 0.38)), 0.11, seg=10, paint=PAINT_METAL)
    rings = []
    for z, k in ((0.32, 0.55), (0.40, 0.88), (0.55, 1.0), (0.72, 0.95), (0.86, 0.72), (0.94, 0.38), (0.97, 0.05)):
        rings.append([tilt((0.50 * k * math.cos(2 * math.pi * i / 18), 0.70 * k * math.sin(2 * math.pi * i / 18), z))
                      for i in range(18)])
    b.loft(rings)
    b.group = 0


def canopies(b):
    """Stepped tandem canopy of flat panels: the gunner in front, the pilot higher behind."""
    def ring(x, wb, zs, wt, zt):
        return [(x, wb, zs - 0.12), (x, wt, zt), (x, -wt, zt), (x, -wb, zs - 0.12)]
    b.group = G_CANOPY
    b.loft([ring(4.18, 0.30, -1.62, 0.08, -1.56), ring(3.55, 0.45, -1.44, 0.25, -1.14), ring(2.66, 0.48, -1.26, 0.27, -1.08)],
           PAINT_GLASS)
    b.loft([ring(2.78, 0.48, -1.22, 0.24, -1.07), ring(2.40, 0.50, -1.16, 0.28, -0.72), ring(1.25, 0.53, -1.00, 0.29, -0.69)],
           PAINT_GLASS)
    b.group = 0
    # fairing behind the pilot (the frames between the panels are painted)
    b.loft([[(1.30, 0.53, -1.14), (1.30, 0.29, -0.70), (1.30, -0.29, -0.70), (1.30, -0.53, -1.14)],
            [(0.70, 0.50, -1.02), (0.70, 0.22, -0.84), (0.70, -0.22, -0.84), (0.70, -0.50, -1.02)]])


def sponsons(b):
    """The avionics bays along both sides under the cockpits (the Apache's 'cheeks')."""
    for s in (1, -1):
        b.group = 0 if s > 0 else G_SPON_R
        lo = [(3.45, 0.40), (3.15, 0.84), (2.60, 1.00), (-0.55, 1.00), (-0.95, 0.80), (-0.95, 0.40)]
        hi = [(3.30, 0.40), (3.05, 0.80), (2.55, 0.95), (-0.50, 0.95), (-0.85, 0.78), (-0.85, 0.40)]
        m = (lambda p: (p[0], s * p[1]))
        b.plan_z(ccw([m(p) for p in lo]), -2.74, ccw([m(p) for p in hi]), -1.78)
    b.group = 0


def engines(b):
    for s in (1, -1):
        y, z = s * 0.93, -1.22
        b.cyl((1.00, y, z), (-1.85, y, z), 0.41, 0.38, seg=16)
        b.cyl((1.06, y, z), (0.98, y, z), 0.43, seg=16, paint=PAINT_METAL, caps=(False, False))
        b.cyl((1.04, y, z), (0.96, y, z), 0.31, seg=12, paint=PAINT_BLACK)
        b.box((-0.40, s * 0.66, -1.20), (2.4, 0.30, 0.34))                          # pylon to the fuselage
        # "black hole" exhaust suppressor: turned out sideways, opening dark
        b.box((-2.15, s * 1.02, -1.18), (0.70, 0.30, 0.42), rot_z=s * math.radians(22))
        b.box((-2.40, s * 1.14, -1.18), (0.12, 0.26, 0.36), PAINT_BLACK, rot_z=s * math.radians(22))
        b.box((-0.60, s * 1.34, -1.20), (0.40, 0.02, 0.18), PAINT_GRILLE)         # nacelle vent


def wings(b):
    """Stub wings with four pylons (long enough to reach the stores on the WEAPONB bones' axis); the outer ones
    carry the M299 Hellfire launchers. The wing runs out to the outer stations (2.70 m: real 2.2)."""
    zw, zp = -1.98, SZ + 0.24                                                      # pylon top / bottom
    for s in (1, -1):
        b.loft([foil(-0.95, 0.45, 0.20, (0, s * 0.55, -1.95), (-1, 0, 0), (0, 0, 1)),
                foil(-0.82, 0.30, 0.16, (0, s * 2.90, -2.01), (-1, 0, 0), (0, 0, 1))])
        for y in (WB_IN, WB_OUT):
            b.box((0.10, s * y, (zw + zp) / 2), (0.95, 0.11, zw - zp))
        g = G_HF_L if s > 0 else G_HF_R
        b.group = g
        y = s * WB_OUT
        b.box((0.05, y, SZ + 0.23), (1.55, 0.50, 0.12))                            # launcher rails
        for dy in (0.15, -0.15):
            for dz in (0.09, -0.16):
                hellfire(b, y + dy, SZ + dz, 0.95)
        b.group = 0


def hellfire(b, y, z, nose):
    """AGM-114: body, nose cone and its seeker window, four small rear fins (TARP: the paint's missile class)."""
    b.cyl((nose - 0.20, y, z), (nose - 1.70, y, z), 0.095, seg=10, paint=PAINT_TARP)
    b.cyl((nose - 0.20, y, z), (nose - 0.02, y, z), 0.095, 0.05, seg=10, paint=PAINT_TARP, caps=(False, False))
    b.cyl((nose - 0.03, y, z), (nose + 0.01, y, z), 0.05, 0.02, seg=8, paint=PAINT_GLASS)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        size = (0.22, 0.10, 0.012) if k % 2 else (0.22, 0.012, 0.10)
        b.box((nose - 1.55, y + 0.12 * math.cos(a), z + 0.12 * math.sin(a)), size, PAINT_TARP)


def gun(b):
    """M230 30 mm chain gun on its turret under the gunner's seat, on MUZZLE01's axis; the barrel (1.65 m from the
    receiver) ends 0.6 m short of the bone, where the flash starts (muzzle_flash)."""
    gx, gz, tip = 3.95, MUZ.z - DZ, GUN_TIP
    b.cyl((gx, 0, -2.40), (gx, 0, -2.56), 0.28, seg=14, paint=PAINT_METAL)
    b.cyl((gx, 0, -2.56), (gx, 0, gz + 0.12), 0.18, seg=12, paint=PAINT_METAL)   # turret yoke
    b.box((gx + 0.05, 0, gz), (0.80, 0.30, 0.30), PAINT_METAL)
    b.box((gx - 0.05, 0.22, gz + 0.02), (0.50, 0.16, 0.24))                      # ammo feed
    b.cyl((gx + 0.45, 0, gz), (gx + 0.80, 0, gz), 0.10, seg=10, paint=PAINT_METAL)
    b.cyl((gx + 0.80, 0, gz), (tip - 0.16, 0, gz), 0.065, seg=8, paint=PAINT_METAL)
    b.cyl((tip - 0.16, 0, gz), (tip, 0, gz), 0.09, seg=8, paint=PAINT_METAL)
    b.cyl((tip - 0.005, 0, gz), (tip + 0.002, 0, gz), 0.05, seg=8, paint=PAINT_BLACK)


TW_X = wx(-6.20)                                          # tail wheel (real x -7.42)


def tail(b):
    """Design frame (stretched by wx): fin (the upper part is the team-colour cap), a ventral fin under the boom
    carrying the tail rotor gearbox (the bone sits under the boom), stabilators."""
    b.group = G_TAIL
    b.loft([foil(-5.95, -7.40, 0.22, (0, 0, -1.55), (1, 0, 0), (0, 1, 0)),
            foil(-6.55, -7.55, 0.16, (0, 0, -0.42), (1, 0, 0), (0, 1, 0))])
    b.loft([foil(-6.55, -7.45, 0.18, (0, 0, -1.55), (1, 0, 0), (0, 1, 0)),
            foil(-6.75, -7.40, 0.13, (0, 0, TR.z - DZ - 0.26), (1, 0, 0), (0, 1, 0))])
    for s, g in ((1, G_STAB_L), (-1, G_STAB_R)):
        b.group = g
        b.loft([foil(-4.40, -5.25, 0.09, (0, s * 0.18, -1.70), (1, 0, 0), (0, 0, 1)),
                foil(-4.52, -5.20, 0.07, (0, s * 1.30, -1.70), (1, 0, 0), (0, 0, 1))])
    b.group = 0


def tail_fittings(b):
    """Real x: the tail rotor gearbox on the fin's left side (on PROPELLER02), the tail wheel."""
    b.group = G_TAIL
    tz = TR.z - DZ
    b.cyl((TR.x, 0.05, tz), (TR.x, TR_Y - 0.12, tz), 0.20, 0.15, seg=12)
    b.cyl((TW_X + 0.15, 0, -1.76), (TW_X, 0, -3.22), 0.05, seg=6, paint=PAINT_METAL)
    b.cyl((TW_X, -0.09, -3.38), (TW_X, 0.09, -3.38), 0.22, seg=12, paint=PAINT_RUBBER)
    b.group = 0


def gear(b):
    b.group = G_GEAR
    for s in (1, -1):
        b.cyl((2.45, s * 0.80, -2.60), (2.05, s * 1.04, -3.24), 0.07, seg=8, paint=PAINT_METAL)
        b.cyl((2.65, s * 0.70, -2.62), (2.10, s * 1.00, -3.10), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((2.05, s * 1.04, -3.28), (2.05, s * 1.22, -3.28), 0.32, seg=14, paint=PAINT_RUBBER)
        b.cyl((2.05, s * 1.215, -3.28), (2.05, s * 1.235, -3.28), 0.17, seg=10, paint=PAINT_METAL)
    b.group = 0
    # nav lights on the wing tips and the boom, an IR jammer behind the doghouse
    for s in (1, -1):
        b.box((0.0, s * 3.13, -2.00), (0.10, 0.06, 0.06), PAINT_LIGHT)
    b.cyl((-2.30, 0, -0.95), (-2.30, 0, -0.50), 0.16, seg=10, paint=PAINT_METAL)
    b.cyl((-2.30, 0, -0.50), (-2.30, 0, -0.40), 0.16, 0.10, seg=10, paint=PAINT_BLACK)


# ============================================================================================ rotors
def blade(b, ang, r0, r1, chord, t, z=0.0, tip=0.45, sweep=0.22):
    """A rotor blade along angle ang (rotor frame), chord across it, swept tip."""
    d = Vector((math.cos(ang), math.sin(ang), 0))
    c = Vector((-math.sin(ang), math.cos(ang), 0))            # leading edge side (counter-clockwise rotor)
    def s(r, ch, back):
        at = d * r + Vector((0, 0, z))
        return foil(ch * 0.30 - back, -ch * 0.70 - back, t, at, c, (0, 0, 1))
    b.loft([s(r0, chord * 0.55, 0.0), s(r0 + 0.5, chord, 0.0), s(r1 - tip, chord, 0.0),
            s(r1, chord * 0.55, sweep)])


def rotor_parts():
    hub = Builder("PROPELLER01")
    hub.cyl((0, 0, -0.14), (0, 0, 0.10), 0.44, seg=16, paint=PAINT_METAL)
    hub.cyl((0, 0, 0.10), (0, 0, 0.16), 0.30, seg=14, paint=PAINT_METAL)
    for k in range(4):
        a = math.pi / 2 * k
        d = Vector((math.cos(a), math.sin(a), 0))
        hub.cyl(tuple(d * 0.35), tuple(d * 0.92), 0.10, 0.08, seg=8)
        hub.box(tuple(d * 0.55 + Vector((0, 0, 0.16))), (0.08, 0.08, 0.14), PAINT_METAL)
    bl = Builder("AVCOMANCHE_PROP")
    for k in range(4):
        bl.group = G_BLADE + k
        blade(bl, math.pi / 2 * k, 0.85, R_ROT, 0.62, 0.10, z=-0.02)
    # the broken blade debris (D5), built up out of the way
    br = Builder("BROKEN")
    br.group = G_BROKEN
    blade(br, 0.0, 0.0, 4.9, 0.62, 0.10, tip=0.0, sweep=0.0)
    br.bm.transform(Matrix.Translation(BROKEN_OFF))
    tr = Builder("PROPELLER02")
    tr.cyl((TR.x, TR_Y - 0.14, TR.z), (TR.x, TR_Y + 0.12, TR.z), 0.14, seg=12, paint=PAINT_METAL)
    for a in (0.0, 180.0, 55.0, 235.0):
        a = math.radians(a)
        yy = TR_Y + (0.0 if a in (0.0, math.pi) else 0.06)
        d = Vector((math.cos(a), 0, math.sin(a)))
        ch = Vector((-math.sin(a), 0, math.cos(a)))
        def s(r, w):
            return foil(w * 0.3, -w * 0.7, 0.05, Vector((TR.x, yy, TR.z)) + d * r, ch, (0, 1, 0))
        tr.loft([s(0.12, 0.20), s(0.30, 0.27), s(TR_R, 0.27)])
    return hub, bl, br, tr


def pods():
    """M261 19-tube rocket pods on the inner stations (MISSILEUPGRADE)."""
    b = Builder("MISSILEUPGRADE")
    for s, g in ((1, G_POD_L), (-1, G_POD_R)):
        b.group = g
        y, z = s * WB_IN, WB_Z
        x0 = WB_X + 0.10
        b.cyl((x0, y, z), (x0 - 1.45, y, z), 0.25, seg=16)
        b.cyl((x0 - 1.45, y, z), (x0 - 1.70, y, z), 0.25, 0.14, seg=16)
        b.cyl((x0 + 0.04, y, z), (x0, y, z), 0.26, seg=16, paint=PAINT_METAL)
        b.cyl((x0 - 0.25, y, z), (x0 - 0.33, y, z), 0.265, seg=16, paint=PAINT_METAL, caps=(False, False))
        b.box((x0 - 0.60, y, z + 0.28), (0.60, 0.10, 0.10), PAINT_METAL)
    b.group = 0
    return b


# ============================================================================================ team colour
def housecolor():
    h = Builder("HOUSECOLOR01")
    for s, g in ((1, G_HC_TIP_L), (-1, G_HC_TIP_R)):
        h.group = g
        h.loft([foil(-0.83, 0.31, 0.17, (0, s * 2.86, -2.008), (-1, 0, 0), (0, 0, 1)),
                foil(-0.78, 0.28, 0.15, (0, s * 3.10, -2.012), (-1, 0, 0), (0, 0, 1))])
    h.group = G_HC_FIN
    h.loft([foil(-6.52, -7.57, 0.19, (0, 0, -0.46), (1, 0, 0), (0, 1, 0)),
            foil(-7.00, -7.72, 0.14, (0, 0, 0.28), (1, 0, 0), (0, 1, 0))])
    for s, g in ((1, G_HC_STAB_L), (-1, G_HC_STAB_R)):
        h.group = g
        h.loft([foil(-4.50, -5.22, 0.09, (0, s * 1.28, -1.70), (1, 0, 0), (0, 0, 1)),
                foil(-4.62, -5.18, 0.08, (0, s * 1.80, -1.70), (1, 0, 0), (0, 0, 1))])
    h.group = G_HC_BAND
    h.loft([sec(-3.95, 0.265, -1.32, -2.00), sec(-4.55, 0.24, -1.33, -1.95)])
    h.group = G_HC_DOG
    h.plan_z(ccw([(0.70, 0.30), (-1.50, 0.36), (-1.50, -0.36), (0.70, -0.30)]), -0.54,
             ccw([(0.70, 0.30), (-1.50, 0.36), (-1.50, -0.36), (0.70, -0.30)]), -0.485)
    for s, g in ((1, G_HC_SPON_L), (-1, G_HC_SPON_R)):
        h.group = g
        y0, y1 = sorted((s * 0.995, s * 1.012))
        h.prism_y([(2.00, -2.30), (-0.50, -2.30), (-0.50, -2.06), (2.00, -2.06)], y0, y1)
    h.group = 0
    warp(h)                                                   # the same frame as the airframe (fuselage)
    h.bm.transform(Matrix.Translation((0, 0, DZ)))
    return h


# ============================================================================================ effects / animation
def muzzle_flash(pv):
    """Crossed quads (both sides) in TURRETFX01's own space (EA's EXTnkMzl01 texture, only referenced)."""
    pv = {p["name"]: p for p in pv}
    x0 = pv["MUZZLE01"]["t"][0] - pv["TURRETFX01"]["t"][0] - (MUZ.x - GUN_TIP) * S     # from the barrel's end
    x1, w = x0 + 4.6, 1.25
    quads = [[(x0, -w, 0), (x1, -w, 0), (x1, w, 0), (x0, w, 0)], [(x0, 0, -w), (x1, 0, -w), (x1, 0, w), (x0, 0, w)]]
    uv = [(0.0, 0.27), (1.0, 0.27), (1.0, 0.76), (0.0, 0.76)]
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for q in quads:
        n = (Vector(q[1]) - Vector(q[0])).cross(Vector(q[3]) - Vector(q[0])).normalized()
        for pts, nn, uu in ((q, n, uv), (q[::-1], -n, uv[::-1])):
            base = len(md["verts"])
            md["verts"] += pts
            md["normals"] += [tuple(nn)] * 4
            md["uvs"] += uu
            md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


def orig_anim(name):
    """The original's animation layout: (version, frames, rate, [(pivot, first, last, start angle, step)])."""
    d = orig[name].data if hasattr(orig[name], "data") else open(orig[name].path, "rb").read()
    off, res = 0, None
    while off < len(d):
        cid, sz = struct.unpack_from("<II", d, off)
        sz &= 0x7FFFFFFF
        if cid == 0x200:
            p, e, chans = off + 8, off + 8 + sz, []
            while p < e:
                c, s_ = struct.unpack_from("<II", d, p)
                s_ &= 0x7FFFFFFF
                if c == 0x201:
                    ver = struct.unpack_from("<I", d, p + 8)[0]
                    nf, fr = struct.unpack_from("<II", d, p + 8 + 36)
                elif c == 0x202:
                    ff, lf, vl, fl, pv, _ = struct.unpack_from("<6H", d, p + 8)
                    q = struct.unpack_from("<8f", d, p + 20)
                    a0 = 2 * math.atan2(q[2], q[3])
                    a1 = 2 * math.atan2(q[6], q[7])
                    step = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
                    chans.append((pv, ff, lf, a0, step))
                p += 8 + s_
            res = (ver, nf, fr, chans)
        off += 8 + sz
    return res


def append_anim(path, name, layout):
    """Appends a W3D animation chunk: pure rotations about each listed pivot's z, as the original's."""
    ver, nf, fr, chans = layout
    def chunk(cid, payload, cont=False):
        return struct.pack("<II", cid, len(payload) | (0x80000000 if cont else 0)) + payload
    nm = name.encode("latin-1")[:15]
    nm += b"\0" * (16 - len(nm))
    body = chunk(0x201, struct.pack("<I", ver) + nm + nm + struct.pack("<II", nf, fr))
    for pv, ff, lf, a0, step in chans:
        keys = b""
        for k in range(lf - ff + 1):
            a = a0 + step * k
            keys += struct.pack("<4f", 0.0, 0.0, math.sin(a / 2), math.cos(a / 2))
        body += chunk(0x202, struct.pack("<6H", ff, lf, 4, 6, pv, 0) + keys)
    with open(path, "ab") as f:
        f.write(chunk(0x200, body, True))


# ============================================================================================ main
def mat(p):
    q = p["wq"]
    return Matrix.Translation(p["wt"]) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()


def mesh(o, name, bone, kind, texture, transform=None, local=False):
    md = rmlib.mesh_data(o, transform)
    md.update(name=name, bone=bone, kind=kind, texture=texture, local=local)
    return md


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-apache")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    fuselage(ch)
    hub, bl, br, tr = rotor_parts()
    pu = pods()
    hc = housecolor()
    rot = M @ Matrix.Translation((0, wp["PROPELLER01"]["wt"][1] / S, 0)) @ Matrix.Rotation(TILT, 4, "Y")
    # bake order = apache_paint's OBJ_*: CHASSIS, PROPELLER01, AVCOMANCHE_PROP, PROPELLER02, MISSILEUPGRADE,
    # HOUSECOLOR01, BROKEN
    objs = [ch.to_object(M, cleanup=False), hub.to_object(rot, cleanup=False), bl.to_object(rot, cleanup=False),
            tr.to_object(M, cleanup=False), pu.to_object(M, cleanup=False), hc.to_object(M, cleanup=False),
            br.to_object(M, cleanup=False)]
    by = {o.name: o for o in objs}
    rmlib.atlas_unwrap(objs)
    # the turning parts and the upgrade pods are baked away from the airframe (no fixed shadows from them)
    away = {"PROPELLER01": (0, 0, 120), "AVCOMANCHE_PROP": (0, 0, 160), "PROPELLER02": (0, 90, 0),
            "MISSILEUPGRADE": (0, -90, 0)}
    for n, off in away.items():
        by[n].location = off
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=-12.0, zmax=14.0)
    for n in away:
        by[n].location = (0, 0, 0)
    bpy.context.view_layer.update()
    geo = dict(S=S, pivot=[HUB.x, 0.0, HUB.z], G=G, r_rot=R_ROT, tr=list(TR), tr_y=TR_Y, tr_r=TR_R, muz=list(MUZ),
               wb_in=WB_IN, wb_out=WB_OUT, wb_z=WB_Z, wb_x=WB_X, broken=list(BROKEN_OFF), dz=DZ,
               warp=[NOSE_X0, NOSE_K, TAIL_X0, TAIL_K])
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_HF_R, G_STAB_R, G_BROKEN], hulk=[G_TAIL, G_HF_L, G_HF_R, G_CANOPY])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {"RM_Apache": ("new", "army"), "RM_Apache_D": ("damaged", "army"), "RM_Apache_D1": ("hulk", "army"),
           "RM_ApacheHC": ("hc", "army"), "RM_ApacheHC_D": ("hc_damaged", "army")}
    for name, (var, sch) in tex.items():
        img = apache_paint.paint(maps, geo, var, sch)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(objs, 38.0)

    def copy(n, tag, drop):
        o = rmlib.copy_object(by[n], f"{n}_{tag}")
        rmlib.drop_groups(o, drop)
        return o

    def model(fname, tex_, hc_tex, drop):
        pv = orig[fname].pivots
        t = tex_ + ".tga"
        m = [mesh(copy("CHASSIS", fname, drop), "CHASSIS", "CHASSIS", "body", t),
             mesh(by["PROPELLER01"], "PROPELLER01", "PROPELLER01", "body", t),
             mesh(copy("AVCOMANCHE_PROP", fname, drop), "AVCOMANCHE_PROP", "AVCOMANCHE_PROP", "body", t),
             mesh(by["PROPELLER02"], "PROPELLER02", "PROPELLER02", "body", t),
             mesh(by["MISSILEUPGRADE"], "MISSILEUPGRADE", "MISSILEUPGRADE", "body", t),
             mesh(copy("HOUSECOLOR01", fname, drop), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_tex + ".tga"),
             dict(muzzle_flash(pv), name="TURRETFX01", bone="TURRETFX01", kind="fx", texture="EXTnkMzl01.tga",
                  local=True)]
        path = os.path.join(out_w3d, fname.lower() + ".w3d")
        n = w3dwrite.write(path, fname, pv, m)
        append_anim(path, fname, orig_anim(fname))
        return n

    dmg = {G_HF_R, G_STAB_R, G_HC_STAB_R, G_BROKEN}
    report = [("avcomanche", model("AVCOMANCHE", "RM_Apache", "RM_ApacheHC", {G_BROKEN})),
              ("avcomanche_d", model("AVCOMANCHE_D", "RM_Apache_D", "RM_ApacheHC_D", dmg)),
              ("avcomancheag", model("AVCOMANCHEAG", "RM_Apache", "RM_ApacheHC", {G_BROKEN})),
              ("avcomancheag_d", model("AVCOMANCHEAG_D", "RM_Apache_D", "RM_ApacheHC_D", dmg))]

    # hulk: burnt out, the rotor gone (it flew off), canopy blown, stores and gear gone, the tail broken off at the
    # boom band; laid like the original hulk (its CHASSIS bone is rolled 15 degrees): our airframe moved by the
    # difference between the two CHASSIS bones
    hulk = {G_CANOPY, G_HF_L, G_HF_R, G_TAIL, G_STAB_L, G_STAB_R, G_FIN, G_GEAR, G_RADAR, G_HC_FIN, G_HC_STAB_L,
            G_HC_STAB_R, G_BROKEN}
    T = mat(WP["AVCOMANCHE_D1"]["CHASSIS"]) @ mat(wp["CHASSIS"]).inverted()
    tx = "RM_Apache_D1.tga"
    h = [mesh(copy("CHASSIS", "h", hulk), "CHASSIS", "CHASSIS", "body", tx, T),
         mesh(copy("HOUSECOLOR01", "h", hulk), "HOUSECOLOR01", "HOUSECOLOR01", "body", tx, T),
         mesh(copy("MISSILEUPGRADE", "h", {G_POD_R}), "MISSILEUPGRADE", "MISSILEUPGRADE", "body", tx, T)]
    report.append(("avcomanche_d1", w3dwrite.write(os.path.join(out_w3d, "avcomanche_d1.w3d"), "AVCOMANCHE_D1",
                                                   orig["AVCOMANCHE_D1"].pivots, h)))
    # the rotor flying off (ComancheBlades): blades and hub round the origin, in the rotor's own plane
    unrot = Matrix.Translation((0, 0, 0.5)) @ Matrix.Scale(S, 4) @ rot.inverted()
    tx = "RM_Apache_D.tga"
    p2 = [mesh(copy("AVCOMANCHE_PROP", "d2", {G_BROKEN}), "PROPELLER01", "PROPELLER01", "body", tx, unrot)]
    hubm = mesh(by["PROPELLER01"], "HUB", "PROPELLER01", "body", tx, unrot)
    # one mesh per bone is enough: merge the hub into the blades' mesh
    b0 = len(p2[0]["verts"])
    for k in ("verts", "normals", "uvs"):
        p2[0][k] = p2[0][k] + hubm[k]
    p2[0]["tris"] = p2[0]["tris"] + [tuple(i + b0 for i in t) for t in hubm["tris"]]
    path = os.path.join(out_w3d, "avcomanche_d2.w3d")
    report.append(("avcomanche_d2", w3dwrite.write(path, "AVCOMANCHE_D2", orig["AVCOMANCHE_D2"].pivots, p2)))
    append_anim(path, "AVCOMANCHE_D2", orig_anim("AVCOMANCHE_D2"))
    # one broken blade (every helicopter's crash debris): root on the bone, along +x
    bt = Matrix.Translation(Vector(WP["AVCOMANCHE_D5"]["PROPELLER01"]["wt"])) @ Matrix.Scale(S, 4) \
        @ Matrix.Translation(-BROKEN_OFF) @ M.inverted()
    p5 = [mesh(by["BROKEN"], "PROPELLER01", "PROPELLER01", "body", tx, bt)]
    report.append(("avcomanche_d5", w3dwrite.write(os.path.join(out_w3d, "avcomanche_d5.w3d"), "AVCOMANCHE_D5",
                                                   orig["AVCOMANCHE_D5"].pivots, p5)))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-apache.txt"), "w") as f:
        f.write(f"AH-64E Apache for the Comanche: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "apache.blend"))


main()
