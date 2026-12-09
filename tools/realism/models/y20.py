"""Y-20A Kunpeng for the realism mod: replaces the look of the China cargo plane (model NVCargoPln:
ChinaJetCargoPlane and the Infa_, Nuke_ and Tank_ copies; it flies the paradrops, cluster mines, EMP pulse and the
reinforcement-pad drops).

    blender -b --factory-startup --python y20.py -- --orig <dir with nvcargopln*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvcargopln.w3d (flying), nvcargopln_d.w3d (DAMAGED / REALLYDAMAGED), nvcargopln_d1.w3d (RUBBLE),
nvcargopln_a2.w3d (the cargo ramp; the H-6K carpet bomber draws the same file as its bomb-bay door),
<out>/Art/Textures/RM_Y20*.dds, <out>/build-report-y20.txt and previews in <out>/preview-y20. Bones: read from --orig,
written back unchanged. The pattern is c17.py's (the USA cargo plane).

What the files are (EA's INI):
  * ModuleTag_01 draws NVCargoPln with NVCargoPln.NVCargoPln (LOOP; EA's four propellers turn about their bones' x and
    the nav-light sprites blink), NVCargoPln_D with NVCargoPln_D.NVCargoPln_D (MANUAL, frame 0) in DAMAGED and
    REALLYDAMAGED, NVCargoPln_D1 in RUBBLE. RUBBLE has no Animation line, so (W3DModelDraw copies the default state into
    every ConditionState) the falling hulk plays NVCargoPln.NVCargoPln too, bound by pivot index. ModuleTag_02 always
    draws NVCargoPln_A2, the ramp (mesh DOOR01 on bone DOOR01, hinge x = -20.6 on the belly) with its own animation:
    MANUAL frame 0 closed, ONCE on DOOR_1_OPENING, ONCE_BACKWARDS on DOOR_1_CLOSING.
  * w3dwrite writes no animations, so this script adds its own (31 frames, 30 fps, as EA's):
      - NVCARGOPLN / _D: the Y-20 is a jet, so the PROPELLER01-04 bones carry the four D-30KP-2 fan faces (spinner and
        fan disc): they turn about the bone's x (01/02 one way, 03/04 the other, one turn per 31 frames) and are
        carried by constant translation channels from EA's propeller positions to our fan faces (the black engine
        trails then start inside the nacelles). WINGTIP01/02 (contrails) go to our wingtips (+-39.8, EA's +-55),
        SMOKE01 / SMOKE03 (wing fires) onto our wing between the engines, SMOKE04 (fuselage fire) onto the skin.
        SMOKE02 / SMOKE05 (no INI uses them) and SMOKE06 (already inside our fin) are not moved, which also keeps the
        hulk's SMOKE06 / WEAPONA01 / LIGHT04 (same pivot indices) still under that animation. Nav lights: visibility
        channels (0x203) as EA's timing: LIGHT01 (wingtip lights) shows on frames 0-2 only (a strobe), LIGHT02/03
        (fin-top beacons) and LIGHT04 (spine and tail beacons) go dark on frames 15-17.
      - NVCARGOPLN_A2: DOOR01 swings 45 degrees down about its y (the hinge), eased (EA's 70).
    The hierarchy stays EA's (bonecheck); the airframe hangs on static bones (CHASSIS, HOUSECOLOR01).
  * The hulk _D1 under NVCargoPln.NVCargoPln (by index): its SMOKE01-04 get the PROPELLER01-04 channels and SMOKE05 /
    LIGHT02 / LIGHT03 get SMOKE01 / 03 / 04's; every hulk mesh hangs on CHASSIS (never animated) and the hulk shows no
    nav lights, so only effect bones shift (listed in the build report).
  * NVCargoPln_D2.._D6 are not used by any INI: not replaced.

Built in metres (x forward; station s = metres aft of the nose tip; y left; z up from the belly line) and scaled by
S = 1.77 game units per metre (the aircraft curve 2.80 * (D/15)^-0.4 with D = 47.0 m, the real length; span 45.0 m,
height 15.0 m). The ramp hinge is at its real station (30 m) on DOOR01 (x = -20.6), which puts the nose at x = 32.5
(EA's 41.6) and the tail at -51.5 (EA's -54.2): 84 game units long, 79.7 wide (EA's 96 x 110). The ramp is narrower
than the real one (+-1.65 m = +-2.95 game units, real ~+-2 m) so it also fits under the H-6K's fuselage as its bay
door; its underside is plain paint. Shapes a little chunkier than real (nacelles, fin and stabiliser edges).
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import y20_paint  # noqa: E402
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

S = 1.77                    # game units per metre (aircraft curve, D = 47.0 m)
FILES = ("NVCARGOPLN", "NVCARGOPLN_D", "NVCARGOPLN_D1", "NVCARGOPLN_A2")
FRAMES = 31


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in FILES}
_door = {p["name"].upper(): p for p in orig["NVCARGOPLN_A2"].pivots}["DOOR01"]
HINGE_S = 30.0                                   # ramp hinge station
X_N = _door["wt"][0] + HINGE_S * S               # game x of the nose tip (32.5)
Z_B = _door["wt"][2]                             # game z of the belly line (the hinge's z)
M = Matrix.Translation((X_N, 0.0, Z_B)) @ Matrix.Scale(S, 4)


def st(s):
    return -s


def game(s, y, z):
    return (X_N - s * S, y * S, Z_B + z * S)


# face groups
G_FUSE, G_WING_C, G_WING_L, G_WING_R, G_FIN, G_STAB, G_SPONSON, G_FAIRING, G_BAY = 0, 1, 2, 3, 4, 5, 6, 7, 8
G_NAC = (11, 12, 13, 14)           # nacelles + pylons: left outboard, left inboard, right inboard, right outboard
G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN, G_HC_STAB_L, G_HC_STAB_R, G_HC_NOSE = range(40, 46)

# ------------------------------------------------------------------------------------------- dimensions (metres)
WING_LE0, WING_LE_K = 16.6, 0.52       # leading edge s = WING_LE0 + k |y|  (27.5 degrees)
WING_TE0, WING_TE_K = 26.6, 0.20       # trailing edge
WING_Z0, WING_ANHEDRAL = 6.05, 0.06    # mid-plane at the root, 3.4 degrees anhedral
TIP_Y = 22.5
WING_BREAK = 10.0                      # outer wing panels (the hulk loses them) start here
HC_TIP_Y = 18.5                        # team-colour wingtips: the outer 18 %
ENGINES = (13.2, 7.4, -7.4, -13.2)     # nacelle y in G_NAC order
INTAKE = {7.4: 16.8, 13.2: 19.9}       # intake lip station
FAN_DS = 0.75                          # fan face behind the lip
NAC_R = 1.0
PROP_OF = {13.2: "PROPELLER04", 7.4: "PROPELLER03", -7.4: "PROPELLER01", -13.2: "PROPELLER02"}
FIN_ROOT_S, FIN_ROOT_C, FIN_Z0, FIN_TOP, FIN_TOP_C = 35.0, 8.6, 5.0, 13.4, 4.6
STAB_Z, STAB_LE0, STAB_C0, STAB_LE_K, STAB_TIP, STAB_CT = 13.65, 40.6, 4.6, 0.62, 7.9, 1.9
RAMP_W = 1.65                          # ramp half-width (m): +-2.95 game units


def wing_le(ay):
    return WING_LE0 + WING_LE_K * ay


def wing_te(ay):
    return WING_TE0 + WING_TE_K * ay


def wing_z(ay):
    return WING_Z0 - WING_ANHEDRAL * ay


def wing_t(ay):
    return (wing_te(ay) - wing_le(ay)) * (0.14 - 0.04 * ay / TIP_Y)


def nac_z(ay):
    return wing_z(ay) - wing_t(ay) / 2 - 0.45 - NAC_R


# ============================================================================================ primitives
ET, EB = 2.4, 3.0           # fuselage superellipse exponents (top rounder, belly flatter)


def sring(s, w, zt, zb, zw, n=28, et=ET, eb=EB, yc=0.0, open_i=3, yopen=None):
    """Section (superellipse halves): half-width w at height zw, top zt, bottom zb. Starts at the bottom centre and
    runs up the left (+y) side. The bottom points -open_i..open_i lie within |y| <= yopen (the outer two exactly on
    it), so the ramp opening has straight edges at +-yopen."""
    yopen = min(RAMP_W if yopen is None else yopen, 0.75 * w)
    a_l = -math.acos(min(1.0, (yopen / w) ** (eb / 2)))
    a_r = math.pi - a_l
    k = open_i
    angs = []
    for i in range(n):
        if i <= k:
            a = -math.pi / 2 + (a_l + math.pi / 2) * i / k
        elif i < n - k:
            a = a_l + (a_r - a_l) * (i - k) / (n - 2 * k)
        else:
            a = a_r + (1.5 * math.pi - a_r) * (i - (n - k)) / k
        angs.append(a)
    pts = []
    for a in angs:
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


def quad_facing(b, pts, centre, outward=True, paint=PAINT_BODY):
    """A face with a chosen side: its normal points away from (outward) or towards the centre point."""
    p = [Vector(v) for v in pts]
    n = (p[1] - p[0]).cross(p[2] - p[0])
    mid = sum(p, Vector()) / len(p)
    if (n.dot(mid - Vector(centre)) > 0) != outward:
        pts = pts[::-1]
    b.poly(pts, paint)


# ============================================================================================ fuselage
# station, half-width, top, bottom, height of the widest point
FUSE = [
    (0.0, 0.15, 2.75, 2.25, 2.50), (0.5, 0.95, 3.55, 1.35, 2.50), (1.3, 1.65, 4.25, 0.65, 2.55),
    (2.4, 2.20, 4.90, 0.25, 2.65), (3.8, 2.60, 5.40, 0.06, 2.75), (5.5, 2.82, 5.68, 0.00, 2.85),
    (7.0, 2.85, 5.70, 0.00, 2.85), (30.0, 2.85, 5.70, 0.00, 2.85), (33.0, 2.75, 5.70, 0.95, 3.25),
    (36.0, 2.50, 5.65, 1.85, 3.70), (39.0, 2.10, 5.55, 2.75, 4.15), (42.0, 1.55, 5.40, 3.55, 4.50),
    (44.5, 0.95, 5.20, 4.15, 4.70), (46.4, 0.25, 4.95, 4.60, 4.80),
]
RAMP_END = 36.0
OPEN_I = 3          # the ramp takes the ring points -3..3 (bottom), the rest of the ring stays (n = 28)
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
    """z of the fuselage's upper surface at station s, lateral y."""
    w, zt, zb, zw = fsec(s)
    q = min(1.0, abs(y) / w)
    return zw + (zt - zw) * (1 - q ** ET) ** (1 / ET)


RAMP_STATIONS = (30.0, 31.5, 33.0, 34.5, 36.0)


def fuselage(b):
    b.group = G_FUSE
    front = [0.0, 0.5, 1.3, 2.4, 3.8, 5.5, 7.0, 9.0, 11.5, 14.0, 16.5, 19.0, 21.5, 24.0, 26.5, 28.5, 30.0]
    b.loft([fring(s) for s in front])
    aft = [36.0, 37.5, 39.0, 40.5, 42.0, 43.3, 44.5, 45.6, 46.4]
    b.loft([fring(s) for s in aft])
    # ramp opening: the upper part of the ring over the ramp (open at the bottom), faces outwards
    rings = [fring(s) for s in RAMP_STATIONS]
    idx = list(range(OPEN_I, NRING - OPEN_I + 1))
    for ra, rb, sa, sb in zip(rings, rings[1:], RAMP_STATIONS, RAMP_STATIONS[1:]):
        c = (st((sa + sb) / 2), 0.0, fsec((sa + sb) / 2)[3])
        for i, j in zip(idx, idx[1:]):
            quad_facing(b, [ra[i % NRING], ra[j % NRING], rb[j % NRING], rb[i % NRING]], c, True)
    # the hold seen through the open ramp: a black liner inside the skin (faces inwards) and black bulkheads
    b.group = G_BAY
    lin = []
    for s in RAMP_STATIONS:
        w, zt, zb, zw = fsec(s)
        out = []
        for p in fring(s):
            v = Vector((0.0, p[1], p[2] - zw))
            k = max(0.0, 1 - 0.14 / max(v.length, 1e-3))
            out.append((p[0], p[1] * k, zw + (p[2] - zw) * k))
        lin.append(out)
    for ra, rb, sa, sb in zip(lin, lin[1:], RAMP_STATIONS, RAMP_STATIONS[1:]):
        c = (st((sa + sb) / 2), 0.0, fsec((sa + sb) / 2)[3])
        for i, j in zip(idx, idx[1:]):
            quad_facing(b, [ra[i % NRING], ra[j % NRING], rb[j % NRING], rb[i % NRING]], c, False, PAINT_BLACK)
    for s, facing in ((HINGE_S + 0.03, -1.0), (RAMP_END - 0.03, 1.0)):
        w, zt, zb, zw = fsec(s)
        r = sring(s, w * 0.97, zw + (zt - zw) * 0.97, zw - (zw - zb) * 0.97, zw, n=NRING)
        quad_facing(b, r, (st(s) - facing, 0.0, zw), True, PAINT_BLACK)
    b.group = G_FUSE

    # wing-to-body fairing over the top (the wing box sits on the fuselage), shoulders down to the fuselage sides
    shape = [(0.0, 4.0), (2.75, 3.6), (2.95, 5.35), (2.6, 6.55), (1.4, 6.95), (0.0, 7.02)]
    flat = [(0.0, 4.0), (2.75, 3.6), (2.55, 4.85), (1.85, 5.38), (0.9, 5.64), (0.0, 5.70)]
    b.group = G_FAIRING
    rings = []
    for s, k in ((14.8, 0.0), (15.8, 0.55), (17.2, 0.9), (18.4, 1.0), (26.0, 1.0), (27.6, 0.75), (28.8, 0.35), (29.8, 0.0)):
        half = [(fa[0] + (sh[0] - fa[0]) * k, fa[1] + (sh[1] - fa[1]) * k) for sh, fa in zip(shape, flat)]
        pts = half + [(-y, z) for y, z in reversed(half[1:-1])]
        rings.append([(st(s), y, z) for y, z in pts])
    b.loft(rings)
    # main-gear sponsons along the lower sides (three gear legs a side on the real aircraft)
    b.group = G_SPONSON
    for sg in (1, -1):
        rings = []
        for s, k in ((16.6, 0.0), (17.4, 0.6), (18.6, 0.95), (19.8, 1.0), (26.6, 1.0), (27.7, 0.75), (28.5, 0.3), (29.0, 0.0)):
            out = 2.95 + 0.9 * k
            pts = [(1.6, 0.10), (out - 0.25, 0.10 + 0.1 * (1 - k)), (out, 0.6), (out, 1.7), (out - 0.35, 2.35),
                   (2.6, 2.75 - 0.3 * (1 - k)), (2.2, 1.0)]
            rings.append([(st(s), sg * y, z) for y, z in pts])
        b.loft(rings)
    b.group = G_FUSE
    # nose gear doors, spine antennas and the anti-collision beacon base, satcom fairing, APU exhaust in the tail cone
    b.box((st(5.6), 0, 0.02), (3.0, 1.1, 0.22))
    b.cyl((st(10.0), 0, 5.70), (st(10.0), 0, 6.05), 0.20, 0.12, seg=8, paint=PAINT_METAL)
    for s, h in ((12.5, 0.55), (32.0, 0.5)):
        b.box((st(s), 0, 5.70 + h / 2), (0.6, 0.08, h), PAINT_METAL)
    b.box((st(9.0), 0, -0.15), (0.5, 0.08, 0.35), PAINT_METAL)
    revolve(b, 31.5, 0, 5.62, [(0.0, 0.0), (0.4, 0.35), (1.6, 0.42), (2.4, 0.3), (2.8, 0.0)], seg=10)
    revolve(b, 46.25, 0, 4.80, [(0.0, 0.30), (0.4, 0.20), (0.5, 0.0)], seg=10, paint=PAINT_METAL)
    b.group = 0


def nose_band(hc):
    """Team colour: a band round the fuselage behind the flight deck and a stripe along the spine (2 cm proud)."""
    hc.group = G_HC_NOSE
    hc.loft([fring(s, 0.02) for s in (6.1, 7.0, 7.7)], cap_start=False, cap_end=False)
    ys = [-0.8, -0.4, 0.0, 0.4, 0.8]
    rings = []
    for s in (7.6, 9.5, 11.5, 13.5, 15.2):
        outer = [(st(s), y, ftop(s, y) + 0.025) for y in ys]
        inner = [(st(s), y, ftop(s, y) - 0.03) for y in reversed(ys)]
        rings.append(outer + inner)
    hc.loft(rings)
    hc.group = 0


# ============================================================================================ the ramp (NVCargoPln_A2)
def ramp(b):
    """The cargo ramp on the hinge: the bottom of the fuselage rings between the hinge and RAMP_END (points -3..3,
    within |y| <= RAMP_W, 2 cm outside the skin), 0.3 m thick. Its outer face is the belly."""
    b.group = 0
    rings = []
    for s in RAMP_STATIONS:
        w, zt, zb, zw = fsec(s)
        r = sring(s, w, zt, zb, zw, n=NRING)
        bottom = [r[i % NRING] for i in range(-OPEN_I, OPEN_I + 1)]
        bottom = [(p[0], p[1] * 1.01, p[2] - 0.02) for p in bottom]
        top = [(p[0], p[1] * 0.97, p[2] + 0.30) for p in reversed(bottom)]
        rings.append(bottom + top)
    b.loft(rings)
    # ramp toes and the hinge fittings (inside the width)
    for sg in (1, -1):
        b.box((st(RAMP_END - 0.15), sg * 1.1, fsec(RAMP_END)[2] + 0.14), (0.3, 0.45, 0.2), PAINT_METAL)
        b.box((st(HINGE_S + 0.2), sg * 1.3, 0.25), (0.4, 0.25, 0.25), PAINT_METAL)


# ============================================================================================ wings and engines
def wing_sec(sg, ay, grow=0.0):
    le, te = wing_le(ay), wing_te(ay)
    c = te - le
    return (le - grow, c + 2 * grow, wing_t(ay) + 2 * grow, (0, sg * ay, wing_z(ay)), (0, 0, 1))


def wings(b, hc):
    b.group = G_WING_C
    surface(b, [wing_sec(-1, WING_BREAK), wing_sec(-1, 7.4), wing_sec(-1, 3.2), wing_sec(1, 0.0),
                wing_sec(1, 3.2), wing_sec(1, 7.4), wing_sec(1, WING_BREAK)])
    for sg, g, gh in ((1, G_WING_L, G_HC_TIP_L), (-1, G_WING_R, G_HC_TIP_R)):
        b.group = g
        surface(b, [wing_sec(sg, WING_BREAK), wing_sec(sg, 13.2), wing_sec(sg, 16.0), wing_sec(sg, HC_TIP_Y)])
        # flap track fairings under the wing
        for ay in (4.8, 10.2, 15.8):
            le, te = wing_le(ay), wing_te(ay)
            zl = wing_z(ay) - wing_t(ay) * 0.35
            b.prism_y([(st(te + 1.0), zl + 0.05), (st(te + 1.0), zl - 0.08), (st(le + (te - le) * 0.55), zl - 0.42),
                       (st(le + (te - le) * 0.45), zl + 0.05)][::-1], sg * ay - 0.17, sg * ay + 0.17)
        # team-colour wingtip (outer 18 %), with a rounded tip cap
        hc.group = gh
        e = wing_sec(sg, TIP_Y + 0.25, 0.012)
        surface(hc, [wing_sec(sg, HC_TIP_Y, 0.012), wing_sec(sg, TIP_Y, 0.012),
                     (e[0] + 0.25, e[1] - 0.5, e[2] * 0.6, e[3], e[4])])
    b.group = 0
    hc.group = 0


def nacelles(b):
    for k, y in enumerate(ENGINES):
        b.group = G_NAC[k]
        ay = abs(y)
        si = INTAKE[ay]
        za = nac_z(ay)
        # D-30KP-2: a long straight cowling, the lip and the duct in to the fan face (closed: the duct's faces look
        # inwards), the mixer nozzle tapering at the back
        prof = [(6.0, 0.70), (5.4, 0.84), (4.6, NAC_R - 0.03), (1.0, NAC_R), (0.3, NAC_R - 0.07), (0.0, 0.86),
                (0.10, 0.75), (0.40, 0.73), (FAN_DS + 0.05, 0.72), (FAN_DS + 0.05, 0.0)]
        revolve(b, si, y, za, prof, seg=18, caps=(True, False))
        # thrust-reverser seam ring (a slightly proud band) and the exhaust cone
        revolve(b, si + 3.6, y, za, [(0.0, NAC_R + 0.01), (0.9, NAC_R + 0.01)], seg=18, caps=(False, False))
        revolve(b, si + 5.95, y, za, [(0.0, 0.62), (0.5, 0.52), (0.55, 0.30), (1.1, 0.0)],
                seg=14, paint=PAINT_METAL, caps=(True, False))
        # pylon up to the wing's underside
        le, te = wing_le(ay), wing_te(ay)
        zl = wing_z(ay) - wing_t(ay) * 0.45
        top = za + NAC_R - 0.12
        prof = [(st(si + 1.0), top), (st(si + 5.6), top), (st(le + (te - le) * 0.62), zl + 0.2),
                (st(le - 0.2), zl + 0.2)]
        b.prism_y(prof[::-1], y - 0.2, y + 0.2)
    b.group = 0


def fan(name, y):
    """The fan face (spinner and disc) on its PROPELLER bone: it turns with the bone."""
    b = Builder(name)
    ay = abs(y)
    si = INTAKE[ay]
    za = nac_z(ay)
    revolve(b, si + 0.25, y, za, [(0.0, 0.0), (0.10, 0.11), (0.25, 0.21), (0.40, 0.26), (FAN_DS - 0.27, 0.27)],
            seg=14, paint=PAINT_METAL, caps=(False, True))
    b.cyl((st(si + FAN_DS - 0.02), y, za), (st(si + FAN_DS + 0.0), y, za), 0.715, seg=20, paint=PAINT_METAL)
    return b


# ============================================================================================ tail
def fin_le(z):
    return FIN_ROOT_S + (z - FIN_Z0) * 0.85


def fin_chord(z):
    return FIN_ROOT_C + (FIN_TOP_C - FIN_ROOT_C) * (z - FIN_Z0) / (FIN_TOP - FIN_Z0)


def fin_sec(z):
    c = fin_chord(z)
    return (fin_le(z), c, max(0.30, 0.11 * c), (0, 0, z), (0, 1, 0))


def stab_sec(sg, ay):
    t = ay / STAB_TIP
    le = STAB_LE0 + STAB_LE_K * ay
    c = STAB_C0 + (STAB_CT - STAB_C0) * t
    return (le, c, max(0.20, 0.10 * c), (0, sg * ay, STAB_Z - 0.02 * ay), (0, 0, 1))


HC_FIN_Z = 10.6
HC_STAB_Y = 4.4


def tail(b, hc):
    b.group = G_FIN
    surface(b, [fin_sec(4.6), fin_sec(7.0), fin_sec(HC_FIN_Z)])
    # dorsal fillet in front of the fin
    b.loft([[(st(32.5), -0.28, 5.6), (st(35.6), -0.28, 5.6), (st(35.6), -0.28, 6.4)],
            [(st(32.5), 0.28, 5.6), (st(35.6), 0.28, 5.6), (st(35.6), 0.28, 6.4)]])
    b.group = G_STAB
    surface(b, [stab_sec(-1, HC_STAB_Y), stab_sec(-1, 2.0), stab_sec(1, 0.0), stab_sec(1, 2.0), stab_sec(1, HC_STAB_Y)])
    # the bullet fairing where the stabiliser meets the fin
    revolve(b, STAB_LE0 - 1.2, 0, STAB_Z, [(0.0, 0.0), (0.4, 0.3), (1.2, 0.5), (3.0, 0.56), (6.2, 0.5), (7.6, 0.2), (8.0, 0.0)],
            seg=12)
    hc.group = G_HC_FIN
    surface(hc, [fin_sec(HC_FIN_Z), fin_sec(FIN_TOP + 0.3)])
    for sg, g in ((1, G_HC_STAB_L), (-1, G_HC_STAB_R)):
        hc.group = g
        e = stab_sec(sg, STAB_TIP + 0.15)
        surface(hc, [stab_sec(sg, HC_STAB_Y), stab_sec(sg, STAB_TIP - 0.3),
                     (e[0] + 0.15, e[1] - 0.4, 0.15, e[3], e[4])])
    b.group = 0
    hc.group = 0


# ============================================================================================ lights (EA's light texture, by name)
def light_quads(centres, size, normal):
    """Quads (game units) facing 'normal', for the LIGHT bones."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    n = Vector(normal).normalized()
    a = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 0, 1))
    u = a.cross(n).normalized() * size / 2
    v = n.cross(u).normalized() * size / 2
    for c in centres:
        c = Vector(c)
        base = len(md["verts"])
        md["verts"] += [tuple(c - u - v), tuple(c + u - v), tuple(c + u + v), tuple(c - u + v)]
        md["normals"] += [tuple(n)] * 4
        md["uvs"] += [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        md["tris"] += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    return md


def merge_md(a, b):
    n = len(a["verts"])
    return dict(verts=a["verts"] + b["verts"], normals=a["normals"] + b["normals"], uvs=a["uvs"] + b["uvs"],
                tris=a["tris"] + [(i + n, j + n, k + n) for i, j, k in b["tris"]])


# ============================================================================================ animations
def _q_axis(axis, a):
    s_ = math.sin(a / 2)
    return tuple(axis[i] * s_ for i in range(3)) + (math.cos(a / 2),)


def anim_chunk(model, channels, bits, frames, rate=30):
    """channels: [(pivot index, channel type 0-2 = x/y/z, 6 = quaternion, [values per frame])];
    bits: [(pivot index, first frame, last frame, default visibility)]: hidden from first to last (0x203)."""
    body = w3dwrite._chunk(0x201, struct.pack("<I", 0x40001) + w3dwrite._name(model, 16) + w3dwrite._name(model, 16)
                           + struct.pack("<II", frames, rate))
    for piv, ct, vals in channels:
        vl = 4 if ct == 6 else 1
        flat = [c for v in vals for c in (v if vl == 4 else (v,))]
        data = struct.pack("<6H", 0, len(vals) - 1, vl, ct, piv, 0) + struct.pack(f"<{len(flat)}f", *flat)
        body += w3dwrite._chunk(0x202, data)
    for piv, first, last, default in bits:
        n = last - first + 1
        data = struct.pack("<4HB", first, last, 0, piv, default) + bytes((n + 7) // 8)
        body += w3dwrite._chunk(0x203, data)
    return w3dwrite._chunk(0x200, body, True)


def insert_anim(path, chunk):
    """The animation goes after the hierarchy (where EA's files have it)."""
    data = open(path, "rb").read()
    cid, size = struct.unpack_from("<II", data, 0)
    assert cid == 0x100
    end = 8 + (size & 0x7FFFFFFF)
    with open(path, "wb") as f:
        f.write(data[:end] + chunk + data[end:])


def fan_centre(y):
    ay = abs(y)
    return game(INTAKE[ay] + FAN_DS, y, nac_z(ay))


def effect_targets(pv):
    """Where the effect bones go (game units)."""
    t = {PROP_OF[y]: fan_centre(y) for y in ENGINES}
    tip = (wing_te(TIP_Y) - 0.4, TIP_Y + 0.1, wing_z(TIP_Y))
    t["WINGTIP01"] = game(tip[0], tip[1], tip[2])
    t["WINGTIP02"] = game(tip[0], -tip[1], tip[2])
    for name, ay, sg in (("SMOKE01", 10.3, 1), ("SMOKE03", 10.3, -1)):
        le, te = wing_le(ay), wing_te(ay)
        t[name] = game(le + 0.45 * (te - le), sg * ay, wing_z(ay) + wing_t(ay) * 0.5)
    # SMOKE04 (forward fuselage, right side): out onto the skin at EA's station and height
    p = pv["SMOKE04"]["wt"]
    s4, z4 = (X_N - p[0]) / S, (p[2] - Z_B) / S
    w, zt, zb, zw = fsec(s4)
    q = (abs(z4 - zw) / (zt - zw)) ** ET if z4 > zw else 0.0
    t["SMOKE04"] = (p[0], -w * (1 - q) ** (1 / ET) * S - 0.05, p[2])
    return t


def flight_anim(model, pivots, frames=FRAMES):
    """Our <model>.<model>: the fans turn (PROPELLER bones about their x), the effect bones are carried to our airframe
    (constant translation channels, in each bone's own frame), the nav lights blink (visibility)."""
    pv = w3dwrite.world_pivots([dict(p) for p in pivots])
    idx = {p["name"].upper(): i for i, p in enumerate(pv)}
    targets = effect_targets({p["name"].upper(): p for p in pv})
    ch, moved = [], {}
    for name, tgt in targets.items():
        p = pv[idx[name]]
        q = p["wq"]
        d = w3dwrite._qrot((-q[0], -q[1], -q[2], q[3]), tuple(tgt[i] - p["wt"][i] for i in range(3)))
        moved[name] = (tuple(p["wt"]), tuple(tgt))
        for c in range(3):
            ch.append((idx[name], c, [d[c]] * frames))
    for name in ("PROPELLER01", "PROPELLER02", "PROPELLER03", "PROPELLER04"):
        sign = 1.0 if name in ("PROPELLER03", "PROPELLER04") else -1.0
        ch.append((idx[name], 6, [_q_axis((1, 0, 0), sign * 2 * math.pi * k / frames) for k in range(frames)]))
    bits = [(idx["LIGHT01"], 3, frames - 1, 1)] + [(idx[n], 15, 17, 1) for n in ("LIGHT02", "LIGHT03", "LIGHT04")]
    return anim_chunk(model, ch, bits, frames), moved


def door_anim(model, frames=FRAMES, angle=-45.0):
    """NVCARGOPLN_A2.NVCARGOPLN_A2: DOOR01 swings down about its y (the hinge), eased."""
    vals = []
    for k in range(frames):
        t = k / (frames - 1)
        e = t * t * (3 - 2 * t)
        vals.append(_q_axis((0, 1, 0), math.radians(angle) * e))
    return anim_chunk(model, [(1, 6, vals)], [], frames)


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
    out_prev = os.path.join(args.out, "preview-y20")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    wi = Builder("WINGS")
    hc = Builder("HOUSECOLOR01")
    wings(wi, hc)
    nacelles(wi)
    tail(wi, hc)
    nose_band(hc)
    fans = [fan(PROP_OF[y], y) for y in ENGINES]
    rp = Builder("DOOR01")
    ramp(rp)
    # bake order = y20_paint's OBJ_* ids
    builders = [fu, wi, hc, rp] + fans
    body = [b.to_object(M, cleanup=False) for b in builders]
    by = {o.name: o for o in body}

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-2.0 * S, zmax=16.0 * S)
    geo = dict(S=S, pivot=[X_N, 0.0, Z_B], G=-3.0, wing=[WING_LE0, WING_LE_K, WING_TE0, WING_TE_K, WING_Z0, WING_ANHEDRAL],
               tip_y=TIP_Y, hc_tip_y=HC_TIP_Y, engines=list(ENGINES), intake={str(k): v for k, v in INTAKE.items()},
               nac_z={str(abs(y)): nac_z(abs(y)) for y in ENGINES}, nac_r=NAC_R, fan_ds=FAN_DS,
               fin=[FIN_ROOT_S, FIN_ROOT_C, FIN_Z0, FIN_TOP, FIN_TOP_C], hc_fin_z=HC_FIN_Z, hc_stab_y=HC_STAB_Y,
               stab=[STAB_Z, STAB_LE0, STAB_C0, STAB_LE_K, STAB_TIP, STAB_CT], hinge=HINGE_S, ramp_end=RAMP_END,
               ramp_w=RAMP_W, fuse=FUSE)
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_HC_TIP_R, G_NAC[2]], hulk=[G_WING_L, G_WING_R, G_NAC[1], G_NAC[2]])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_Y20": "new", "RM_Y20_D": "damaged", "RM_Y20_D1": "hulk", "RM_Y20HC": "hc", "RM_Y20HC_D": "hc_damaged"}
    for name, var in variants.items():
        img = y20_paint.paint(maps, geo, var)[0]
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

    def flying(fname, tex, hc_tex, drop=(), tips=(1, -1)):
        pv = {p["name"].upper(): p for p in w3dwrite.world_pivots([dict(p) for p in orig[fname].pivots])}
        tgt = effect_targets(pv)
        m = [mesh(part("FUSELAGE", drop=drop), "CHASSIS", "CHASSIS", "body", tex),
             mesh(part("WINGS", drop=drop), "WINGS", "CHASSIS", "body", tex),
             mesh(part("HOUSECOLOR01", drop=drop), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_tex)]
        # the fans: built in place, written where the bone is before the animation carries it to the fan face
        for y in ENGINES:
            bn = PROP_OF[y]
            off = Vector(pv[bn]["wt"]) - Vector(tgt[bn])
            m.append(mesh(by[bn], bn, bn, "body", tex, Matrix.Translation(off)))
        # nav lights: wingtips (LIGHT01, both on one bone, facing up), fin-top beacons on the bullet fairing (LIGHT02
        # right, LIGHT03 left), spine beacon and tail-cone light (LIGHT04)
        tip = [game(wing_le(TIP_Y) + 0.5, sg * (TIP_Y - 0.2), wing_z(TIP_Y) + wing_t(TIP_Y) * 0.5 + 0.1) for sg in tips]
        m.append(dict(light_quads(tip, 1.3 * S, (0, 0, 1)), name="LIGHT01", bone="LIGHT01", kind="fx", texture="Coplight.tga"))
        for bn, sg in (("LIGHT02", -1), ("LIGHT03", 1)):
            c = game(STAB_LE0 + 2.6, sg * 0.62, STAB_Z + 0.25)
            m.append(dict(light_quads([c], 1.1 * S, (0, sg * 0.7, 0.7)), name=bn, bone=bn, kind="fx", texture="Coplight.tga"))
        l4 = merge_md(light_quads([game(20.5, 0.0, 7.08)], 1.1 * S, (0, 0, 1)),
                      light_quads([game(46.5, 0.0, 4.95)], 0.9 * S, (-0.6, 0, 0.8)))
        m.append(dict(l4, name="LIGHT04", bone="LIGHT04", kind="fx", texture="Coplight.tga"))
        anim, moved = flight_anim(fname, orig[fname].pivots)
        moves[fname] = moved
        write(fname, m, anim)

    flying("NVCARGOPLN", "RM_Y20", "RM_Y20HC")
    # DAMAGED / REALLYDAMAGED: scorched, the right team-colour wingtip shot away
    flying("NVCARGOPLN_D", "RM_Y20_D", "RM_Y20HC_D", drop={G_HC_TIP_R}, tips=(1,))
    # the hulk (RUBBLE): EA's hulk loses both outer wings; ours too (from WING_BREAK, with the outboard nacelles and
    # the tips), the right stabiliser tip gone; the nav lights dead. Everything on CHASSIS.
    hulk_drop = {G_WING_L, G_WING_R, G_NAC[0], G_NAC[3], G_HC_TIP_L, G_HC_TIP_R, G_HC_STAB_R}
    write("NVCARGOPLN_D1", [
        mesh(part("FUSELAGE", drop=hulk_drop), "CHASSIS", "CHASSIS", "body", "RM_Y20_D1"),
        mesh(part("WINGS", drop=hulk_drop), "WINGS", "CHASSIS", "body", "RM_Y20_D1"),
        mesh(part("HOUSECOLOR01", drop=hulk_drop), "HOUSECOLOR01", "CHASSIS", "housecolor", "RM_Y20HC_D")])
    # the ramp, on DOOR01, with its own door animation
    write("NVCARGOPLN_A2", [mesh(by["DOOR01"], "DOOR01", "DOOR01", "body", "RM_Y20")], door_anim("NVCARGOPLN_A2"))

    # what the hulk's effect bones do under NVCargoPln's channels (RUBBLE inherits the default animation; by index)
    d1 = w3dwrite.world_pivots([dict(p) for p in orig["NVCARGOPLN_D1"].pivots])
    mpv = w3dwrite.world_pivots([dict(p) for p in orig["NVCARGOPLN"].pivots])
    notes = []
    for i, p in enumerate(d1):
        if i < len(mpv) and mpv[i]["name"].upper() in moves["NVCARGOPLN"]:
            src = mpv[i]
            a, b_ = moves["NVCARGOPLN"][src["name"].upper()]
            q = src["wq"]
            dl = w3dwrite._qrot((-q[0], -q[1], -q[2], q[3]), tuple(b_[k] - a[k] for k in range(3)))
            dw = w3dwrite._qrot(p["wq"], dl)
            notes.append(f"  {p['name']} (index {i}, gets {src['name']}'s channel): "
                         f"{tuple(round(v, 1) for v in p['wt'])} -> {tuple(round(p['wt'][k] + dw[k], 1) for k in range(3))}")

    # the ramp's extent (for the H-6K, which draws this file as its bomb-bay door)
    rv = [by["DOOR01"].matrix_world @ v.co for v in by["DOOR01"].data.vertices]
    ext = [(min(v[k] for v in rv), max(v[k] for v in rv)) for k in range(3)]

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-y20.txt"), "w") as f:
        f.write(f"Y-20A Kunpeng for the China cargo plane: {S} game units per metre, nose tip at x = {X_N:.2f}, "
                f"tail at x = {X_N - 46.4 * S:.2f} (stabiliser tips {X_N - (STAB_LE0 + STAB_LE_K * STAB_TIP + STAB_CT) * S:.2f}), "
                f"span +-{(TIP_Y + 0.25) * S:.1f}\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
        f.write("ramp DOOR01 (game units, closed): x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f; opens 45 degrees down\n"
                % (ext[0][0], ext[0][1], ext[1][0], ext[1][1], ext[2][0], ext[2][1]))
        f.write("effect bones carried by the animation (game units, from -> to):\n")
        for name, (a, b_) in moves["NVCARGOPLN"].items():
            f.write(f"  {name}: {tuple(round(v, 1) for v in a)} -> {tuple(round(v, 1) for v in b_)}\n")
        f.write("hulk (NVCargoPln_D1 under NVCargoPln's animation, by index):\n" + "\n".join(notes) + "\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "y20.blend"))


main()
