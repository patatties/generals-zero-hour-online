"""H-6K for the realism mod: replaces the look of the China carpet bomber (model NVCBomber: ChinaJetCarpetBomber in
SpecialPowerObjects.ini, the carpet-bomb power of China and the Nuke general; IGNORED_IN_GUI, no name or cameo).

    blender -b --factory-startup --python h6k.py -- --orig <dir with nvcbomber*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvcbomber.w3d (flying), nvcbomber_d.w3d (DAMAGED / REALLYDAMAGED), nvcbomber_d1.w3d (RUBBLE),
<out>/Art/Textures/RM_H6K*.dds, <out>/build-report-h6k.txt and previews in <out>/preview-h6k. Bones: read from --orig,
written back unchanged.

What the files are (EA's INI):
  * Two draw modules. ModuleTag_01 draws NVCBomber (no animation), NVCBomber_D with NVCBomber_D.NVCBomber_D (MANUAL,
    frame 0) in DAMAGED / REALLYDAMAGED, NVCBomber_D1 in RUBBLE (no animation). ModuleTag_02 always draws
    NVCargoPln_A2, the cargo plane's ramp (the y20 entry builds it: hinge DOOR01 at x -20.61, panel aft to -31.23,
    +-2.95 wide, underside from z 0 rising to ~3.3, opening 45 degrees down on DOOR_1_OPENING): EA uses it as the
    bomb-bay door. So our bomb bay sits exactly under that panel: a bay fairing (meshes DOOR01 / DOOR02 on EA's
    DOOR01 / DOOR02 bones, the left and right halves) whose bottom runs just inside the ramp's skin from the hinge
    to the ramp's end, painted black (the open bay) where the panel covers it. The bombs leave from WEAPONA01
    (x -23.0, z 4.3), inside our fuselage over the bay.
  * The healthy bomber plays NO animation: every W3DModelDraw ConditionState starts as a copy of the
    DefaultConditionState (W3DModelDraw.cpp, PARSE_NORMAL / ANIMS_COPIED_FROM_DEFAULT_STATE), and the bomber's
    DefaultConditionState has no Animation line, so nothing is copied and nothing plays; WW3D never starts an
    animation by itself. The engine trails (ENGINE01-04 at x +7.0 / -4.7, y +-20.7 / +-40) and the contrails
    (WINGTIP01/02 at x -28.5, y +-65) therefore start at EA's positions when healthy. At EA's size (S 3.90) the
    contrail bones are at our wingtips' span (+-65.3) but 1.5 m ahead of the tip's leading edge; the engine-trail
    bones are 2.6-3 m ahead of the wing's leading edge and ~1 m under it, between the pylons, not at our two nozzles
    (y +-8.6). Not fixable inside the rules (bonecheck); reported.
  * NVCBOMBER_D (EA's file has none; the INI asks for it, MANUAL frame 0): our own animation, constant translation
    channels that carry ENGINE01-04 (the damaged states inherit the default state's engine trails and contrails:
    ParticleSysBone lines are copied too) into our two nozzles, WINGTIP01/02 to our wingtips and SMOKE01 (the INI's
    JetFireLarge / JetSmokeLarge) onto our right wing. The hierarchy stays EA's.
  * NVCBomber_D1 (RUBBLE): no animation, base pose; our hulk with the outer wings gone, everything on CHASSIS.
  * NVCBomber_D2.._D4 are not used by any INI: not replaced.

Built in metres (x forward; station s = metres aft of the radome tip; y left; z up from the ramp hinge's z) and
scaled by S = 3.90 game units per metre: NOT the aircraft curve (2.00 for D = 34.8 m) but EA's bomber size, by the
owner's decision: span 33.0 m -> 130.6 units (EA's 130.3), length 34.8 m -> 135.7 (EA's 121). The radome tip at
x = +60.0 and the tail at -75.7 centre it on EA's (+52.6 / -68.6). The ramp (bay door, 10.6 units = 2.7 m here) then
hinges on station 20.7, just behind the wing root's trailing edge between the jet pipes: the bay is the aft part of
the Tu-16's (the flat belly runs on to station 23.4 to carry it); the Y-20's ramp file is unchanged. Tu-16 airframe with the H-6K's solid radome nose, the enlarged D-30KP-2
intakes, no gun turrets, six underwing pylons with chunky cruise missiles (CJ-20 style), the main-gear pods behind
the wing. A little chunkier than real (fuselage, nacelles, missiles, fin and stabiliser edges) for the Generals look.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import h6k_paint  # noqa: E402
from rmlib import Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK  # noqa: E402,F401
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

S = 3.90                    # game units per metre: EA's bomber size (owner), span 130.6 (EA's 130.3)
FILES = ("NVCBOMBER", "NVCBOMBER_D", "NVCBOMBER_D1")
FRAMES = 30


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in FILES}
# the y20's ramp (NVCargoPln_A2, our bay door): hinge (game units) and its closed underside, converted to our metres
RAMP_HINGE = (-20.608, 0.024)                    # x, z of the A2 file's DOOR01
RAMP_LEN = 10.62                                 # game units, aft of the hinge
RAMP_HALF_W = 2.95                               # game units
X_N = 60.0                                       # game x of the radome tip: centred on EA's (+52.6 .. -68.6)
HINGE_S = (X_N - RAMP_HINGE[0]) / S              # bay door hinge station (m): 20.67
Z_B = RAMP_HINGE[1]
M = Matrix.Translation((X_N, 0.0, Z_B)) @ Matrix.Scale(S, 4)
BAY_END = HINGE_S + RAMP_LEN / S                 # 23.39
BAY_W = RAMP_HALF_W / S                          # 0.756
# the ramp's underside (centre line) along its length: game units over the hinge (y20.py), in our metres
DOOR_Z = [(HINGE_S, -0.036 / S), ((HINGE_S + BAY_END) / 2, 1.646 / S), (BAY_END, 3.24 / S)]
KEEL_IN = 0.20 / S                               # the bay fairing's bottom this far inside the ramp's underside


def door_z(s):
    for (a, za), (b, zb) in zip(DOOR_Z, DOOR_Z[1:]):
        if a <= s <= b:
            return za + (zb - za) * (s - a) / (b - a)
    return DOOR_Z[0][1] if s < DOOR_Z[0][0] else DOOR_Z[-1][1]


def st(s):
    return -s


def game(s, y, z):
    return (X_N - s * S, y * S, Z_B + z * S)


# face groups
G_FUSE, G_WING_C, G_WING_L, G_WING_R, G_FIN, G_STAB, G_POD_L, G_POD_R, G_CANOPY = 0, 1, 2, 3, 4, 5, 6, 7, 8
G_NAC_L, G_NAC_R = 11, 12
G_BAY_L, G_BAY_R = 15, 16
G_MSL = {(1, 0): 20, (1, 1): 21, (1, 2): 22, (-1, 0): 23, (-1, 1): 24, (-1, 2): 25}   # (side, pylon) -> group
G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN, G_HC_STAB_L, G_HC_STAB_R, G_HC_NOSE = range(40, 46)

# ------------------------------------------------------------------------------------------- dimensions (metres)
WING_LE0, WING_LE_K = 12.4, 0.72       # leading edge s = WING_LE0 + k |y|  (36 degrees)
WING_TE0, WING_TE_K = 19.6, 0.43       # trailing edge
WING_Z0, WING_ANHEDRAL = 2.05, 0.05    # mid-plane at the root (mid wing), 3 degrees anhedral
TIP_Y = 16.5
WING_BREAK = 7.6                       # outer wing panels (the hulk loses them) start here
HC_TIP_Y = 13.8                        # team-colour wingtips: the outer ~16 %
NAC_Y, NAC_Z, NAC_R = 2.2, 1.72, 0.95  # engine nacelles in the wing roots (D-30KP-2, enlarged intakes)
INTAKE_S, NOZZLE_S = 8.9, 22.6
POD_Y, POD_R, POD_S0, POD_S1 = 6.2, 0.62, 16.4, 25.8      # main-gear pods behind the wing
PYLONS = (4.4, 8.7, 11.2)              # underwing pylons (|y|)
MSL_L, MSL_R = 5.0, 0.36               # cruise missile length and body radius (chunky)
FIN_ROOT_S, FIN_ROOT_C, FIN_Z0, FIN_TOP, FIN_TOP_C, FIN_K = 24.6, 7.0, 3.30, 8.70, 2.5, 0.95
STAB_Z, STAB_LE0, STAB_C0, STAB_LE_K, STAB_TIP, STAB_CT = 3.0, 28.4, 3.7, 0.80, 5.9, 1.45
HC_FIN_Z = 6.85
HC_STAB_Y = 4.3


def wing_le(ay):
    return WING_LE0 + WING_LE_K * ay


def wing_te(ay):
    return WING_TE0 + WING_TE_K * ay


def wing_z(ay):
    return WING_Z0 - WING_ANHEDRAL * ay


def wing_t(ay):
    return (wing_te(ay) - wing_le(ay)) * (0.13 - 0.045 * ay / TIP_Y)


def wing_low(ay):
    return wing_z(ay) - wing_t(ay) * 0.45


# ============================================================================================ primitives
ET, EB = 2.3, 2.5           # fuselage superellipse exponents


def sring(s, w, zt, zb, zw, n=28, et=ET, eb=EB, yc=0.0):
    """Section (superellipse halves): half-width w at height zw, top zt, bottom zb. Starts at the bottom centre and
    runs up the left (+y) side."""
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        y = w * math.copysign(abs(ca) ** (2 / (et if sa > 0 else eb)), ca)
        z = zw + ((zt - zw) * abs(sa) ** (2 / et) if sa > 0 else -(zw - zb) * abs(sa) ** (2 / eb))
        pts.append((st(s), yc + y, z))
    return pts


def naca(t_c, xc):
    return 5 * t_c * (0.2969 * math.sqrt(xc) - 0.126 * xc - 0.3516 * xc ** 2 + 0.2843 * xc ** 3 - 0.1015 * xc ** 4)


XC = (0.0, 0.025, 0.08, 0.18, 0.32, 0.5, 0.68, 0.84, 1.0)


def airfoil(le_s, chord, t, origin, thick):
    tc = t / chord
    up = [(xc, naca(tc, xc) * chord) for xc in XC]
    lo = [(xc, -naca(tc, xc) * chord) for xc in XC[-2:0:-1]]
    return [(st(le_s + xc * chord), origin[1] + thick[1] * d, origin[2] + thick[2] * d) for xc, d in up + lo]


def surface(b, secs, paint=PAINT_BODY):
    b.loft([airfoil(*s_) for s_ in secs], paint)


def revolve(b, nose_s, y, z, profile, seg=16, paint=PAINT_BODY, caps=(True, True)):
    rings = [[(st(nose_s + off), y + r * math.cos(2 * math.pi * i / seg), z + r * math.sin(2 * math.pi * i / seg))
              for i in range(seg)] for off, r in profile]
    b.loft(rings, paint, cap_start=caps[0], cap_end=caps[1])


# ============================================================================================ fuselage
# station, half-width, top, bottom, height of the widest point
FUSE = [
    (0.0, 0.10, 2.06, 1.86, 1.96), (0.7, 0.50, 2.42, 1.45, 1.96), (1.6, 0.86, 2.80, 1.10, 2.00),
    (2.7, 1.14, 3.18, 0.92, 2.08), (3.9, 1.30, 3.45, 0.85, 2.15), (23.4, 1.30, 3.45, 0.85, 2.15),
    (26.0, 1.18, 3.42, 1.70, 2.55), (30.0, 0.90, 3.36, 2.40, 2.85),
    (33.0, 0.55, 3.22, 2.62, 2.92), (34.8, 0.10, 3.02, 2.84, 2.93),
]
NRING = 28


def fsec(s):
    for a, b in zip(FUSE, FUSE[1:]):
        if a[0] <= s <= b[0]:
            t = (s - a[0]) / (b[0] - a[0])
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(1, 5))
    return FUSE[-1][1:]


def fring(s, grow=0.0):
    w, zt, zb, zw = fsec(s)
    return sring(s, w + grow, zt + grow, zb - grow, zw, n=NRING)


def ftop(s, y):
    w, zt, zb, zw = fsec(s)
    q = min(1.0, abs(y) / w)
    return zw + (zt - zw) * (1 - q ** ET) ** (1 / ET)


def fuselage(b):
    b.group = G_FUSE
    sts = [0.0, 0.35, 0.7, 1.15, 1.6, 2.15, 2.7, 3.3, 3.9, 5.5, 7.5, 10.0, 12.5, 15.0, 17.0, 19.0, 20.6, 22.0,
           23.4, 24.7, 26.0, 28.0, 30.0, 31.6, 33.0, 34.0, 34.8]
    b.loft([fring(s) for s in sts])
    # the stepped flight deck: a glazed hump over the forward fuselage (the H-6K's canopy), blended aft
    b.group = G_CANOPY
    rings = []
    for s, h, w in ((2.55, 0.0, 0.55), (3.0, 0.22, 0.78), (3.7, 0.42, 0.92), (4.6, 0.50, 0.95), (5.6, 0.46, 0.92),
                    (6.6, 0.30, 0.82), (7.6, 0.08, 0.6), (8.2, 0.0, 0.45)):
        ws, zt, zb, zw = fsec(s)
        ring = []
        for i in range(9):
            a = math.pi * i / 8
            yy = w * math.cos(a)
            zz = ftop(s, min(abs(yy), ws * 0.98)) - 0.05 + (h + 0.05) * math.sin(a) ** 0.6
            ring.append((st(s), yy, zz))
        rings.append(ring)
    b.loft(rings)
    b.group = G_FUSE
    # spine: satcom / ECM fairing and blade antennas, a ventral blade, the tail cone's ECM fairing (no tail turret)
    revolve(b, 11.0, 0, 3.40, [(0.0, 0.0), (0.5, 0.32), (1.6, 0.42), (2.6, 0.36), (3.3, 0.0)], seg=10)
    for s, h in ((8.8, 0.55), (16.0, 0.5)):
        b.box((st(s), 0, 3.45 + h / 2), (0.6, 0.08, h), PAINT_METAL)
    b.box((st(9.5), 0, 0.72), (0.5, 0.08, 0.4), PAINT_METAL)
    revolve(b, 34.3, 0, 2.93, [(0.0, 0.26), (0.6, 0.22), (1.0, 0.0)], seg=10, paint=PAINT_METAL)
    # nose-gear doors under the flight deck
    b.box((st(5.8), 0, 0.84), (3.2, 0.9, 0.12))
    b.group = 0


def nose_band(hc):
    """Team colour: a band round the fuselage behind the flight deck (2 cm proud)."""
    hc.group = G_HC_NOSE
    hc.loft([fring(s, 0.02) for s in (8.4, 9.2, 10.0)], cap_start=False, cap_end=False)
    hc.group = 0


# ============================================================================================ the bomb bay
KEEL_N = 7


def keel_half(s, w, zb, zt, sg):
    """One half (sg = +1 left, -1 right) of the bay fairing's section: a flat-bottomed box with rounded corners,
    from the bottom centre round the side up to the top centre (inside the fuselage)."""
    zc = zb + 0.55
    pts = [(st(s), 0.0, zb)]
    for i in range(KEEL_N):
        a = -math.pi / 2 + math.pi * (i + 1) / (KEEL_N + 1)
        ca, sa = math.cos(a), math.sin(a)
        y = w * abs(ca) ** (2 / 6.0)
        z = zc + (zt - zc if sa > 0 else zc - zb) * math.copysign(abs(sa) ** (2 / 6.0), sa)
        pts.append((st(s), sg * y, z))
    pts.append((st(s), 0.0, zt))
    return pts


def bay(b):
    """The bay fairing under the fuselage between the nacelles: its bottom comes down to the ramp's hinge, runs just
    inside the ramp (NVCargoPln_A2) over the bay and rises into the belly at the ramp's end."""
    H, E, FB = HINGE_S, BAY_END, FUSE[5][3]
    W = BAY_W + 0.12 / S
    sec = [(H - 3.4, 0.30, FB + 0.07), (H - 2.4, W * 0.80, FB * 0.62), (H - 1.4, W, FB * 0.25), (H - 0.5, W, 0.03),
           (H - 0.03, W, -0.01)]
    for k in range(5):
        s = H + 0.03 + (E - 0.12 - H - 0.03) * k / 4
        sec.append((s, W, door_z(s) + KEEL_IN))
    sec += [(E + 0.12, W * 0.92, FB + 0.04), (E + 0.4, W * 0.7, FB + 0.10)]
    for sg, g in ((1, G_BAY_L), (-1, G_BAY_R)):
        b.group = g
        b.loft([keel_half(s, w, zb, 2.05, sg) for s, w, zb in sec])
    b.group = 0


# ============================================================================================ wings, nacelles, pods
def wing_sec(sg, ay, grow=0.0):
    le, te = wing_le(ay), wing_te(ay)
    c = te - le
    return (le - grow, c + 2 * grow, wing_t(ay) + 2 * grow, (0, sg * ay, wing_z(ay)), (0, 0, 1))


def wings(b, hc):
    b.group = G_WING_C
    surface(b, [wing_sec(-1, WING_BREAK), wing_sec(-1, 4.4), wing_sec(-1, 1.4), wing_sec(1, 0.0),
                wing_sec(1, 1.4), wing_sec(1, 4.4), wing_sec(1, WING_BREAK)])
    for sg, g, gh in ((1, G_WING_L, G_HC_TIP_L), (-1, G_WING_R, G_HC_TIP_R)):
        b.group = g
        surface(b, [wing_sec(sg, WING_BREAK), wing_sec(sg, 10.5), wing_sec(sg, HC_TIP_Y)])
        # wing fences (the Tu-16 has two a side over the upper surface)
        for ay in (9.6, 12.6):
            le, te = wing_le(ay), wing_te(ay)
            zu = wing_z(ay) + wing_t(ay) * 0.3
            b.prism_y([(st(le - 0.15), zu - 0.1), (st(te - 0.3), zu - 0.1), (st(te - 0.5), zu + 0.12),
                       (st(le + 0.4), zu + 0.28), (st(le - 0.05), zu + 0.1)][::-1], sg * ay - 0.03, sg * ay + 0.03)
        # team-colour wingtip, with a rounded tip cap
        hc.group = gh
        e = wing_sec(sg, TIP_Y + 0.25, 0.012)
        surface(hc, [wing_sec(sg, HC_TIP_Y, 0.012), wing_sec(sg, TIP_Y, 0.012),
                     (e[0] + 0.25, e[1] - 0.5, e[2] * 0.6, e[3], e[4])])
    b.group = 0
    hc.group = 0


def nacelles(b):
    """The engines in the wing roots, beside the fuselage: the H-6K's enlarged intakes reach far ahead of the wing,
    the jet pipes end in nozzles behind the trailing edge, either side of the bay."""
    L = NOZZLE_S - INTAKE_S
    for sg, g in ((1, G_NAC_L), (-1, G_NAC_R)):
        b.group = g
        y = sg * NAC_Y
        prof = [(L, 0.58), (L - 1.0, 0.70), (L - 2.6, 0.86), (L - 5.5, NAC_R), (2.0, NAC_R), (0.6, NAC_R - 0.04),
                (0.0, 0.86), (0.12, 0.74), (0.45, 0.70), (0.80, 0.69), (0.82, 0.0)]
        revolve(b, INTAKE_S, y, NAC_Z, prof, seg=18, caps=(True, False))
        # intake splitter lip ring (slightly proud) and the jet pipe
        revolve(b, INTAKE_S + 1.3, y, NAC_Z, [(0.0, NAC_R + 0.015), (0.5, NAC_R + 0.015)], seg=18, caps=(False, False))
        revolve(b, NOZZLE_S - 0.1, y, NAC_Z, [(0.0, 0.56), (0.45, 0.52), (0.47, 0.42), (0.50, 0.0)], seg=14,
                paint=PAINT_METAL, caps=(True, False))
    b.group = 0


def pods(b):
    """Main-gear pods behind the wing (the Tupolev trademark), on the wing's underside."""
    for sg, g in ((1, G_POD_L), (-1, G_POD_R)):
        b.group = g
        y = sg * POD_Y
        zc = wing_low(POD_Y) + 0.05
        L = POD_S1 - POD_S0
        revolve(b, POD_S0, y, zc, [(0.0, 0.0), (0.4, 0.34), (1.2, 0.55), (2.4, POD_R), (L - 3.4, POD_R),
                                   (L - 1.6, 0.46), (L - 0.4, 0.22), (L, 0.0)], seg=14)
        # gear-door seams are painted; a fairing strake joins the pod to the wing
        le, te = wing_le(POD_Y), wing_te(POD_Y)
        b.prism_y([(st(POD_S0 + 1.0), zc + 0.3), (st(POD_S1 - 2.0), zc + 0.3), (st(te), wing_z(POD_Y)),
                   (st(le + 0.6), wing_z(POD_Y))][::-1], y - 0.18, y + 0.18)
    b.group = 0


def stores(b):
    """Six underwing pylons with chunky cruise missiles (CJ-20 style): ogive nose, folded wings, cruciform tail."""
    for sg in (1, -1):
        for k, ay in enumerate(PYLONS):
            b.group = G_MSL[(sg, k)]
            y = sg * ay
            le, te = wing_le(ay), wing_te(ay)
            zl = wing_low(ay)
            mid = le + 0.45 * (te - le)
            s0 = mid - MSL_L * 0.55
            zc = zl - 0.32 - MSL_R
            # pylon
            b.prism_y([(st(mid - 1.5), zl + 0.15), (st(mid + 1.6), zl + 0.15), (st(mid + 1.2), zc + MSL_R - 0.02),
                       (st(mid - 1.2), zc + MSL_R - 0.02)][::-1], y - 0.09, y + 0.09)
            # missile body
            revolve(b, s0, y, zc, [(0.0, 0.0), (0.25, 0.17), (0.6, 0.29), (1.0, MSL_R), (MSL_L - 0.5, MSL_R),
                                   (MSL_L - 0.15, 0.28), (MSL_L, 0.20)], seg=12)
            revolve(b, s0 + MSL_L, y, zc, [(0.0, 0.17), (0.12, 0.0)], seg=10, paint=PAINT_BLACK, caps=(False, True))
            # folded mid wings (stubs) and the cruciform tail
            b.prism_y([(st(s0 + 2.0), zc - 0.02), (st(s0 + 3.0), zc - 0.02), (st(s0 + 3.0), zc + 0.04),
                       (st(s0 + 2.0), zc + 0.04)][::-1], y - 0.62, y + 0.62)
            for ang in (0.25, 0.75, 1.25, 1.75):
                a = math.pi * ang
                d = (math.cos(a), math.sin(a))
                r0, r1 = MSL_R - 0.03, MSL_R + 0.38
                q = [(s0 + MSL_L - 0.75, r0), (s0 + MSL_L - 0.12, r0), (s0 + MSL_L - 0.15, r1), (s0 + MSL_L - 0.45, r1)]
                n = (-d[1], d[0])
                ring_a = [(st(ss), y + d[0] * rr + n[0] * 0.03, zc + d[1] * rr + n[1] * 0.03) for ss, rr in q]
                ring_b = [(st(ss), y + d[0] * rr - n[0] * 0.03, zc + d[1] * rr - n[1] * 0.03) for ss, rr in q]
                b.loft([ring_a, ring_b])
    b.group = 0


# ============================================================================================ tail
def fin_le(z):
    return FIN_ROOT_S + (z - FIN_Z0) * FIN_K


def fin_chord(z):
    return FIN_ROOT_C + (FIN_TOP_C - FIN_ROOT_C) * (z - FIN_Z0) / (FIN_TOP - FIN_Z0)


def fin_sec(z):
    c = fin_chord(z)
    return (fin_le(z), c, max(0.30, 0.11 * c), (0, 0, z), (0, 1, 0))


def stab_sec(sg, ay):
    t = ay / STAB_TIP
    le = STAB_LE0 + STAB_LE_K * ay
    c = STAB_C0 + (STAB_CT - STAB_C0) * t
    return (le, c, max(0.20, 0.10 * c), (0, sg * ay, STAB_Z + 0.02 * ay), (0, 0, 1))


def tail(b, hc):
    b.group = G_FIN
    surface(b, [fin_sec(2.9), fin_sec(4.6), fin_sec(HC_FIN_Z)])
    # dorsal fillet in front of the fin
    b.loft([[(st(21.5), -0.25, 3.40), (st(25.0), -0.25, 3.40), (st(25.0), -0.25, 3.80)],
            [(st(21.5), 0.25, 3.40), (st(25.0), 0.25, 3.40), (st(25.0), 0.25, 3.80)]])
    b.group = G_STAB
    surface(b, [stab_sec(-1, HC_STAB_Y), stab_sec(-1, 1.6), stab_sec(1, 0.0), stab_sec(1, 1.6), stab_sec(1, HC_STAB_Y)])
    hc.group = G_HC_FIN
    surface(hc, [fin_sec(HC_FIN_Z), fin_sec(FIN_TOP + 0.25)])
    for sg, g in ((1, G_HC_STAB_L), (-1, G_HC_STAB_R)):
        hc.group = g
        e = stab_sec(sg, STAB_TIP + 0.15)
        surface(hc, [stab_sec(sg, HC_STAB_Y), stab_sec(sg, STAB_TIP - 0.3),
                     (e[0] + 0.15, e[1] - 0.4, 0.15, e[3], e[4])])
    b.group = 0
    hc.group = 0


# ============================================================================================ animations
def _q_axis(axis, a):
    s_ = math.sin(a / 2)
    return tuple(axis[i] * s_ for i in range(3)) + (math.cos(a / 2),)


def anim_chunk(model, channels, frames, rate=30):
    """channels: [(pivot index, channel type 0-2 = x/y/z, 6 = quaternion, [values per frame])]."""
    body = w3dwrite._chunk(0x201, struct.pack("<I", 0x40001) + w3dwrite._name(model, 16) + w3dwrite._name(model, 16)
                           + struct.pack("<II", frames, rate))
    for piv, ct, vals in channels:
        vl = 4 if ct == 6 else 1
        flat = [c for v in vals for c in (v if vl == 4 else (v,))]
        data = struct.pack("<6H", 0, len(vals) - 1, vl, ct, piv, 0) + struct.pack(f"<{len(flat)}f", *flat)
        body += w3dwrite._chunk(0x202, data)
    return w3dwrite._chunk(0x200, body, True)


def insert_anim(path, chunk):
    """The animation goes after the hierarchy (where EA's files have it)."""
    data = open(path, "rb").read()
    cid, size = struct.unpack_from("<II", data, 0)
    assert cid == 0x100
    end = 8 + (size & 0x7FFFFFFF)
    with open(path, "wb") as f:
        f.write(data[:end] + chunk + data[end:])


def effect_targets():
    """Where our airframe has the effect bones (game units)."""
    t = {}
    # ENGINE01 (+y outer) / ENGINE02 (+y inner) both in the left nozzle, ENGINE03 / 04 in the right one
    for name, sg, dy in (("ENGINE01", 1, 0.18), ("ENGINE02", 1, -0.18), ("ENGINE03", -1, 0.18), ("ENGINE04", -1, -0.18)):
        t[name] = game(NOZZLE_S + 0.3, sg * NAC_Y + dy, NAC_Z)
    tip = (wing_te(TIP_Y) - 0.5, TIP_Y + 0.1, wing_z(TIP_Y))
    t["WINGTIP01"] = game(tip[0], tip[1], tip[2])
    t["WINGTIP02"] = game(tip[0], -tip[1], tip[2])
    # SMOKE01 (the damaged states' wing fire): on top of our right wing, at EA's span
    ay = 10.0
    t["SMOKE01"] = game(wing_le(ay) + 0.4 * (wing_te(ay) - wing_le(ay)), -ay, wing_z(ay) + wing_t(ay) * 0.5)
    return t


def damaged_anim(model, pivots, frames=FRAMES):
    """NVCBOMBER_D.NVCBOMBER_D (played MANUAL, frame 0): constant translation channels, in each bone's own frame,
    that carry the effect bones from EA's places to ours."""
    pv = w3dwrite.world_pivots([dict(p) for p in pivots])
    idx = {p["name"].strip().upper(): i for i, p in enumerate(pv)}
    ch, moved = [], {}
    for name, tgt in effect_targets().items():
        p = pv[idx[name]]
        q = p["wq"]
        d = w3dwrite._qrot((-q[0], -q[1], -q[2], q[3]), tuple(tgt[i] - p["wt"][i] for i in range(3)))
        moved[name] = (tuple(p["wt"]), tuple(tgt))
        for c in range(3):
            ch.append((idx[name], c, [d[c]] * frames))
    return anim_chunk(model, ch, frames), moved


def keep_groups(ob, keep):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[gl] not in keep], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-h6k")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    wi = Builder("WINGS")
    hc = Builder("HOUSECOLOR01")
    wings(wi, hc)
    nacelles(wi)
    pods(wi)
    tail(wi, hc)
    nose_band(hc)
    by_ = Builder("BAY")
    bay(by_)
    sx = Builder("STORES")
    stores(sx)
    # bake order = h6k_paint's OBJ_* ids
    builders = [fu, wi, hc, by_, sx]
    body = [b.to_object(M, cleanup=False) for b in builders]
    by = {o.name: o for o in body}

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-1.0 * S, zmax=10.0 * S)
    geo = dict(S=S, pivot=[X_N, 0.0, Z_B], G=-2.5, wing=[WING_LE0, WING_LE_K, WING_TE0, WING_TE_K, WING_Z0, WING_ANHEDRAL],
               tip_y=TIP_Y, hc_tip_y=HC_TIP_Y, nac=[NAC_Y, NAC_Z, NAC_R, INTAKE_S, NOZZLE_S],
               pod=[POD_Y, POD_R, POD_S0, POD_S1], pylons=list(PYLONS), msl=[MSL_L, MSL_R],
               fin=[FIN_ROOT_S, FIN_ROOT_C, FIN_Z0, FIN_TOP, FIN_TOP_C, FIN_K], hc_fin_z=HC_FIN_Z, hc_stab_y=HC_STAB_Y,
               stab=[STAB_Z, STAB_LE0, STAB_C0, STAB_LE_K, STAB_TIP, STAB_CT], hinge=HINGE_S, bay_end=BAY_END,
               bay_w=BAY_W, door_z=DOOR_Z, fuse=FUSE)
    # where the damaged and hulk textures burn (style.damage): the right wing and nacelle, the hulk's broken wings
    geo["hits"] = dict(damaged=[G_NAC_R, G_HC_TIP_R, [-19.0, -10.0, 1.9, 2.2]],
                       hulk=[G_WING_L, G_WING_R, G_NAC_L, G_NAC_R, [-28.0, 0.0, 3.0, 2.5]])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_H6K": "new", "RM_H6K_D": "damaged", "RM_H6K_D1": "hulk", "RM_H6KHC": "hc", "RM_H6KHC_D": "hc_damaged"}
    for name, var in variants.items():
        img = h6k_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body, 35.0)
    counter = [0]

    def part(name, keep=None, drop=()):
        counter[0] += 1
        o = rmlib.copy_object(by[name], f"{name}_{counter[0]}")
        if keep is not None:
            keep_groups(o, set(keep))
        else:
            rmlib.drop_groups(o, set(drop))
        return o

    def mesh(o, name, bone, kind, tex, transform=None):
        return dict(rmlib.mesh_data(o, transform), name=name, bone=bone, kind=kind, texture=tex + ".tga")

    report, moves = [], {}

    def write(fname, meshes, anim=None):
        meshes = [q for q in meshes if q["tris"]]
        path = os.path.join(out_w3d, fname.lower() + ".w3d")
        n = w3dwrite.write(path, fname, orig[fname].pivots, meshes)
        if anim is not None:
            insert_anim(path, anim)
        report.append((fname.lower(), n))

    def bomber(fname, tex, hc_tex, drop=(), chassis_only=False):
        bl, br = ("CHASSIS", "CHASSIS") if chassis_only else ("DOOR01", "DOOR02")
        return [mesh(part("FUSELAGE", drop=drop), "CHASSIS", "CHASSIS", "body", tex),
                mesh(part("WINGS", drop=drop), "WINGS", "CHASSIS", "body", tex),
                mesh(part("STORES", drop=drop), "STORES", "CHASSIS", "body", tex),
                mesh(part("BAY", keep={G_BAY_L}), "DOOR01", bl, "body", tex),
                mesh(part("BAY", keep={G_BAY_R}), "DOOR02", br, "body", tex),
                mesh(part("HOUSECOLOR01", drop=drop), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_tex)]

    write("NVCBOMBER", bomber("NVCBOMBER", "RM_H6K", "RM_H6KHC"))
    # DAMAGED / REALLYDAMAGED: scorched, the right team-colour wingtip and the right outer missile gone
    anim, moved = damaged_anim("NVCBOMBER_D", orig["NVCBOMBER_D"].pivots)
    moves["NVCBOMBER_D"] = moved
    write("NVCBOMBER_D", bomber("NVCBOMBER_D", "RM_H6K_D", "RM_H6KHC_D", drop={G_HC_TIP_R, G_MSL[(-1, 2)]}), anim)
    # the hulk (RUBBLE): EA's hulk loses both outer wings (its CHASSIS ends at +-19); ours too (from WING_BREAK, with
    # the wingtips and the outer missiles), the right stabiliser tip gone, no stores left. Base pose, no animation.
    hulk_drop = {G_WING_L, G_WING_R, G_HC_TIP_L, G_HC_TIP_R, G_HC_STAB_R} | set(G_MSL.values())
    write("NVCBOMBER_D1", bomber("NVCBOMBER_D1", "RM_H6K_D1", "RM_H6KHC_D", drop=hulk_drop))

    # extents (game units)
    def ext(names):
        vs = [by[n].matrix_world @ v.co for n in names for v in by[n].data.vertices]
        return [(min(v[k] for v in vs), max(v[k] for v in vs)) for k in range(3)]
    e_all = ext(["FUSELAGE", "WINGS", "HOUSECOLOR01", "BAY", "STORES"])
    e_bay = ext(["BAY"])
    hpv = {p["name"].strip().upper(): p for p in w3dwrite.world_pivots([dict(p) for p in orig["NVCBOMBER"].pivots])}
    tg = effect_targets()

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-h6k.txt"), "w") as f:
        f.write(f"H-6K for the China carpet bomber: {S} game units per metre, radome tip at x = {X_N:.2f}, tail at "
                f"x = {X_N - 34.8 * S:.2f}, span +-{(TIP_Y + 0.25) * S:.1f}\n")
        f.write("model extents (game units): x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f\n" % tuple(v for p in e_all for v in p))
        f.write("bay fairing (DOOR01/02): x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f; the A2 ramp: x %.2f..%.2f, y +-%.2f\n"
                % (tuple(v for p in e_bay for v in p) + (RAMP_HINGE[0] - RAMP_LEN, RAMP_HINGE[0], RAMP_HALF_W)))
        for name, tris in report:
            f.write(f"{name} {tris}\n")
        f.write("healthy NVCBomber (no animation): effect bones stay at EA's places; where our airframe has them:\n")
        for name, t in tg.items():
            f.write(f"  {name}: EA {tuple(round(v, 1) for v in hpv[name]['wt'])}  ours {tuple(round(v, 1) for v in t)}\n")
        f.write("NVCBomber_D: effect bones carried by NVCBOMBER_D (game units, from -> to):\n")
        for name, (a, b_) in moves["NVCBOMBER_D"].items():
            f.write(f"  {name}: {tuple(round(v, 1) for v in a)} -> {tuple(round(v, 1) for v in b_)}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "h6k.blend"))


main()
