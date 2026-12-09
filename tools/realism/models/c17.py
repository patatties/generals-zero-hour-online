"""C-17A Globemaster III for the realism mod: replaces the look of the USA cargo plane (model AVCargoPln:
AmericaJetCargoPlane and the AirF_, Lazr_, SupW_ and CINE_U04_ copies; it flies the paradrops, supply drops and
the other drop powers).

    blender -b --factory-startup --python c17.py -- --orig <dir with avcargopln*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avcargopln.w3d (flying), avcargopln_d.w3d (DAMAGED / REALLYDAMAGED), avcargopln_d1.w3d (RUBBLE
and the falling hulk AmericaJetCargoHulk), avcargopln_a2.w3d (the cargo ramp), <out>/Art/Textures/RM_C17*.dds,
<out>/build-report-c17.txt and previews in <out>/preview-c17. Bones: read from --orig, written back unchanged.

What the files are (EA's INI):
  * Two draw modules. ModuleTag_01 draws AVCargoPln (_D, _D1 when damaged) with the animation in the same file
    (AVCargoPln.AVCargoPln LOOP: EA's four propellers spin about their bones' x and the nav lights blink;
    AVCargoPln_D.AVCargoPln_D MANUAL, frame 0, also for _D1). ModuleTag_02 always draws AVCargoPln_A2, a separate
    model holding only the ramp (mesh DOOR01 on bone DOOR01, hinge at x = -28.0 on the belly) with its own animation
    AVCargoPln_A2.AVCargoPln_A2: ONCE on DOOR_1_OPENING, ONCE_BACKWARDS on DOOR_1_CLOSING (the drop: the payload
    leaves from WEAPONA01, over the ramp). It is a model, not only an animation, so it is rebuilt here: our ramp on
    DOOR01, and our own door animation (it swings 45 degrees down about the hinge).
  * w3dwrite writes no animations, so this script adds its own (keys computed here): in AVCARGOPLN / _D the four
    PROPELLER bones turn about their x (one turn a second; our turbofans' fan discs hang on them, so the fans turn) and
    the effect bones are carried, every frame, to where our airframe has them (EA's are laid out for a straight-wing
    turboprop): PROPELLER01-04 to our fan faces (the black engine trails start inside the nacelles), WINGTIP01/02
    (contrails) to the winglet tips, SMOKE01-03 (wing fires) onto our swept wing, SMOKE04/05 onto the skin. The
    hierarchy itself stays EA's (bonecheck); the airframe hangs on static bones. The engine binds an animation to a
    hierarchy by pivot index, and the hulk _D1 (14 pivots) plays AVCargoPln_D as EA's did: so every _D1 mesh hangs
    on CHASSIS (never animated) and only _D1's effect bones shift (see the build report).
  * AVCargoPln_D2.._D6 are not used by any INI: not replaced.

Built in metres (x forward; station s = metres aft of the radome tip; y left; z up from the cargo floor's belly
line) and scaled by S = 1.69 game units per metre (the aircraft curve 2.80 * (D/15)^-0.4 with D = 53.0 m, the real
length; span 51.75 m, height 16.8 m). The ramp hinge is at its real station (33 m) on DOOR01 (x = -28.0), which
puts the radome tip at x = 27.8 (EA's nose 35.9) and the tail cone at -54.4 (EA's -55.4): 82 game units long
(EA's 91), the span 87.5 units over the wingtips, 90 over the winglets (EA's 111.7, the contrail bones were at
+-55.9, now carried in to the winglet tips), the fin top at z = 25 (EA's 30). Shapes a little chunkier than real
(thicker winglets, fin and stabiliser edges, nacelles) for the Generals look.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import c17_paint  # noqa: E402
from rmlib import Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK  # noqa: E402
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

S = 1.69                    # game units per metre (aircraft curve, D = 53.0 m)
FILES = ("AVCARGOPLN", "AVCARGOPLN_D", "AVCARGOPLN_D1", "AVCARGOPLN_A2")


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in FILES}
_door = {p["name"].upper(): p for p in orig["AVCARGOPLN_A2"].pivots}["DOOR01"]
HINGE_S = 33.0                                   # ramp hinge station
X_N = _door["wt"][0] + HINGE_S * S               # game x of the radome tip (27.75)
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
WING_LE0, WING_LE_K = 17.6, 0.537      # leading edge s = WING_LE0 + k |y|  (28 degrees)
WING_TE0, WING_TE_K = 28.4, 0.252      # trailing edge
WING_Z0, WING_ANHEDRAL = 7.40, 0.035   # mid-plane at the root, 2 degrees anhedral
TIP_Y = 25.9
WING_BREAK = 11.2                      # outer wing panels (the hulk loses them) start here
HC_TIP_Y = 21.8                        # team-colour wingtips: the outer 15 %
ENGINES = (14.6, 8.2, -8.2, -14.6)     # nacelle y in G_NAC order
INTAKE = {8.2: 18.4, 14.6: 21.8}       # intake lip station
FAN_DS = 0.85                          # fan face behind the lip
NAC_R = 1.38
PROP_OF = {14.6: "PROPELLER04", 8.2: "PROPELLER03", -8.2: "PROPELLER01", -14.6: "PROPELLER02"}
FIN_ROOT_S, FIN_ROOT_C, FIN_Z0, FIN_TOP = 37.8, 9.8, 6.8, 14.6
STAB_Z, STAB_LE0, STAB_C0, STAB_LE_K, STAB_TIP, STAB_CT = 14.95, 44.6, 5.6, 0.58, 9.9, 2.4


def wing_le(ay):
    return WING_LE0 + WING_LE_K * ay


def wing_te(ay):
    return WING_TE0 + WING_TE_K * ay


def wing_z(ay):
    return WING_Z0 - WING_ANHEDRAL * ay


def wing_t(ay):
    return (wing_te(ay) - wing_le(ay)) * (0.13 - 0.035 * ay / TIP_Y)


def nac_z(ay):
    return wing_z(ay) - wing_t(ay) / 2 - 0.55 - NAC_R


# ============================================================================================ primitives
def sring(s, w, zt, zb, zw, n=28, et=3.0, eb=2.6, yc=0.0):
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
    (0.0, 0.18, 3.55, 2.95, 3.25), (0.5, 1.00, 4.35, 2.05, 3.20), (1.3, 1.75, 5.10, 1.20, 3.20),
    (2.4, 2.40, 5.80, 0.55, 3.20), (3.7, 2.90, 6.40, 0.20, 3.25), (5.2, 3.25, 6.85, 0.04, 3.30),
    (7.0, 3.40, 7.00, 0.00, 3.30), (33.0, 3.40, 7.00, 0.00, 3.30), (36.2, 3.30, 7.00, 0.95, 3.80),
    (39.5, 3.05, 6.95, 1.90, 4.40), (42.5, 2.55, 6.85, 3.00, 5.00), (45.0, 1.85, 6.70, 3.95, 5.40),
    (47.0, 1.00, 6.50, 4.80, 5.75), (48.3, 0.25, 6.20, 5.55, 5.90),
]
RAMP_END = 39.5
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


RAMP_STATIONS = (33.0, 34.6, 36.2, 37.85, 39.5)


def fuselage(b):
    b.group = G_FUSE
    front = [0.0, 0.5, 1.3, 2.4, 3.7, 5.2, 7.0, 9.0, 11.5, 14.0, 16.5, 19.0, 21.5, 24.0, 26.5, 29.0, 31.0, 33.0]
    b.loft([fring(s) for s in front])
    aft = [39.5, 41.0, 42.5, 43.8, 45.0, 46.0, 47.0, 47.8, 48.3]
    b.loft([fring(s) for s in aft])
    # ramp opening: the upper part of the ring over the ramp (open at the bottom), faces outwards
    rings = [fring(s) for s in RAMP_STATIONS]
    idx = list(range(OPEN_I, NRING - OPEN_I + 1))
    for ra, rb, sa, sb in zip(rings, rings[1:], RAMP_STATIONS, RAMP_STATIONS[1:]):
        c = (st((sa + sb) / 2), 0.0, fsec((sa + sb) / 2)[3])
        for i, j in zip(idx, idx[1:]):
            quad_facing(b, [ra[i], ra[j], rb[j], rb[i]], c, True)
    # the hold seen through the open ramp: a black liner inside the skin (faces inwards) and black bulkheads
    b.group = G_BAY
    lin = []
    for s in RAMP_STATIONS:
        w, zt, zb, zw = fsec(s)
        r = fring(s)
        out = []
        for p in r:
            v = Vector((0.0, p[1], p[2] - zw))
            k = max(0.0, 1 - 0.14 / max(v.length, 1e-3))
            out.append((p[0], p[1] * k, zw + (p[2] - zw) * k))
        lin.append(out)
    for ra, rb, sa, sb in zip(lin, lin[1:], RAMP_STATIONS, RAMP_STATIONS[1:]):
        c = (st((sa + sb) / 2), 0.0, fsec((sa + sb) / 2)[3])
        for i, j in zip(idx, idx[1:]):
            quad_facing(b, [ra[i], ra[j], rb[j], rb[i]], c, False, PAINT_BLACK)
    for s, facing in ((HINGE_S + 0.03, -1.0), (RAMP_END - 0.03, 1.0)):
        w, zt, zb, zw = fsec(s)
        r = sring(s, w * 0.97, zw + (zt - zw) * 0.97, zw - (zw - zb) * 0.97, zw, n=NRING)
        quad_facing(b, r, (st(s) - facing, 0.0, zw), True, PAINT_BLACK)
    b.group = G_FUSE

    # wing-to-body fairing over the top (the wing box sits on the fuselage), shoulders down to the wing roots
    shape = [(0.0, 4.6), (3.45, 4.2), (3.62, 6.4), (3.05, 7.6), (1.6, 8.02), (0.0, 8.12)]
    flat = [(0.0, 4.6), (3.30, 4.2), (2.85, 6.25), (2.05, 6.85), (1.05, 6.98), (0.0, 7.0)]
    b.group = G_FAIRING
    rings = []
    for s, k in ((15.6, 0.0), (16.6, 0.55), (18.0, 0.9), (19.5, 1.0), (28.5, 1.0), (31.0, 0.75), (32.6, 0.35), (33.6, 0.0)):
        half = [(fa[0] + (sh[0] - fa[0]) * k, fa[1] + (sh[1] - fa[1]) * k) for sh, fa in zip(shape, flat)]
        pts = half + [(-y, z) for y, z in reversed(half[1:-1])]
        rings.append([(st(s), y, z) for y, z in pts])
    b.loft(rings)
    # main-gear sponsons along the lower sides
    b.group = G_SPONSON
    for sg in (1, -1):
        rings = []
        for s, k in ((17.8, 0.0), (18.6, 0.6), (19.8, 0.95), (21.0, 1.0), (29.5, 1.0), (30.8, 0.75), (31.8, 0.3), (32.4, 0.0)):
            out = 3.35 + 1.15 * k
            pts = [(2.9, 0.12), (out - 0.25, 0.10 + 0.1 * (1 - k)), (out, 0.7), (out, 1.8), (out - 0.35, 2.55),
                   (3.15, 2.85 - 0.3 * (1 - k)), (2.9, 1.5)]
            rings.append([(st(s), sg * y, z) for y, z in pts])
        b.loft(rings)
    b.group = G_FUSE
    # nose: the radome's gear doors bulge, the refuelling receptacle hump on the spine, beacon, antennas
    b.box((st(8.5), 0, 0.02), (3.2, 1.3, 0.24))
    b.box((st(5.6), 0, 7.0), (1.4, 0.9, 0.22))
    b.cyl((st(14.0), 0, 8.0), (st(14.0), 0, 8.35), 0.22, 0.12, seg=8, paint=PAINT_METAL)
    for s in (11.0, 35.0):
        b.box((st(s), 0, 7.2 if s < 30 else 7.15), (0.6, 0.08, 0.55), PAINT_METAL)
    b.box((st(12.0), 0, -0.15), (0.5, 0.08, 0.35), PAINT_METAL)
    # tail cone: the APU exhaust / tail light
    revolve(b, 48.1, 0, 5.88, [(0.0, 0.32), (0.4, 0.22), (0.5, 0.0)], seg=10, paint=PAINT_METAL)
    b.group = 0


def nose_band(hc):
    """Team colour: a band round the fuselage behind the flight deck (3 cm proud)."""
    hc.group = G_HC_NOSE
    hc.loft([fring(s, 0.03) for s in (6.4, 7.3, 8.2)], cap_start=False, cap_end=False)
    hc.group = 0


# ============================================================================================ the ramp (AVCargoPln_A2)
def ramp(b):
    """The cargo ramp on the hinge: the bottom of the fuselage rings between the hinge and RAMP_END (points -3..3,
    3 cm wider), 0.3 m thick. Its outer face is the belly."""
    b.group = 0
    rings = []
    for s in RAMP_STATIONS:
        w, zt, zb, zw = fsec(s)
        r = sring(s, w + 0.03, zt, zb, zw, n=NRING)
        bottom = [r[i % NRING] for i in range(-OPEN_I, OPEN_I + 1)]
        top = [(p[0], p[1] * 0.97, p[2] + 0.30) for p in reversed(bottom)]
        rings.append(bottom + top)
    b.loft(rings)
    # ramp toes and the hinge fittings
    for sg in (1, -1):
        b.box((st(RAMP_END - 0.15), sg * 1.6, fsec(RAMP_END)[2] + 0.14), (0.3, 0.5, 0.2), PAINT_METAL)


# ============================================================================================ wings and engines
def wing_sec(sg, ay, grow=0.0):
    le, te = wing_le(ay), wing_te(ay)
    c = te - le
    return (le - grow, c + 2 * grow, wing_t(ay) + 2 * grow, (0, sg * ay, wing_z(ay)), (0, 0, 1))


def wings(b, hc):
    b.group = G_WING_C
    surface(b, [wing_sec(-1, WING_BREAK), wing_sec(-1, 8.2), wing_sec(-1, 3.5), wing_sec(1, 0.0),
                wing_sec(1, 3.5), wing_sec(1, 8.2), wing_sec(1, WING_BREAK)])
    for sg, g, gh in ((1, G_WING_L, G_HC_TIP_L), (-1, G_WING_R, G_HC_TIP_R)):
        b.group = g
        surface(b, [wing_sec(sg, WING_BREAK), wing_sec(sg, 14.6), wing_sec(sg, 18.5), wing_sec(sg, HC_TIP_Y)])
        # flap track fairings under the wing
        for ay in (5.5, 11.0, 17.5):
            le, te = wing_le(ay), wing_te(ay)
            zl = wing_z(ay) - wing_t(ay) * 0.35
            b.prism_y([(st(te + 1.1), zl + 0.05), (st(te + 1.1), zl - 0.08), (st(le + (te - le) * 0.55), zl - 0.45),
                       (st(le + (te - le) * 0.45), zl + 0.05)][::-1], sg * ay - 0.18, sg * ay + 0.18)
        # team-colour wingtip (outer 15 %) and the winglet
        hc.group = gh
        surface(hc, [wing_sec(sg, HC_TIP_Y, 0.012), wing_sec(sg, TIP_Y, 0.012)])
        le0 = wing_le(TIP_Y) + 0.15
        z0 = wing_z(TIP_Y)
        h, cant = 2.9, math.radians(15)
        secs = []
        for k in (0.0, 0.5, 1.0):
            chord = 3.0 + (1.15 - 3.0) * k
            le = le0 + 2.0 * k
            y = sg * (TIP_Y + h * k * math.sin(cant))
            z = z0 + h * k * math.cos(cant)
            secs.append((le, chord, max(0.18, 0.11 * chord), (0, y, z), (0, math.cos(cant), -sg * math.sin(cant) * 0)))
        surface(hc, secs)
    b.group = 0
    hc.group = 0


def nacelles(b):
    for k, y in enumerate(ENGINES):
        b.group = G_NAC[k]
        ay = abs(y)
        si = INTAKE[ay]
        za = nac_z(ay)
        # cowling: outer profile back to the fan exit, the lip and the duct in to the fan face (closed: the duct's
        # faces look inwards)
        prof = [(6.05, 1.06), (4.6, 1.30), (2.6, NAC_R), (0.9, NAC_R - 0.02), (0.25, NAC_R - 0.10), (0.0, 1.20),
                (0.10, 1.06), (0.45, 1.02), (FAN_DS + 0.05, 1.0), (FAN_DS + 0.05, 0.0)]
        revolve(b, si, y, za, prof, seg=18, caps=(True, False))
        # core nozzle and plug
        revolve(b, si + 5.9, y, za, [(0.0, 0.86), (0.9, 0.74), (1.3, 0.62), (1.35, 0.44), (2.0, 0.16), (2.15, 0.0)],
                seg=14, paint=PAINT_METAL, caps=(True, False))
        # pylon up to the wing's underside
        le, te = wing_le(ay), wing_te(ay)
        zl = wing_z(ay) - wing_t(ay) * 0.45
        top = za + NAC_R - 0.15
        prof = [(st(si + 1.2), top), (st(si + 5.4), top), (st(le + (te - le) * 0.62), zl + 0.2),
                (st(le - 0.2), zl + 0.2)]
        b.prism_y(prof[::-1], y - 0.22, y + 0.22)
    b.group = 0


def fan(name, y):
    """The fan face (spinner and disc) on its PROPELLER bone: it turns with the bone."""
    b = Builder(name)
    ay = abs(y)
    si = INTAKE[ay]
    za = nac_z(ay)
    revolve(b, si + 0.30, y, za, [(0.0, 0.0), (0.12, 0.13), (0.30, 0.26), (0.50, 0.33), (FAN_DS - 0.32, 0.34)],
            seg=14, paint=PAINT_METAL, caps=(False, True))
    b.cyl((st(si + FAN_DS - 0.02), y, za), (st(si + FAN_DS + 0.0), y, za), 0.985, seg=20, paint=PAINT_METAL)
    return b


# ============================================================================================ tail
def fin_le(z):
    return FIN_ROOT_S + (z - FIN_Z0) * 0.795


def fin_chord(z):
    return FIN_ROOT_C + (5.3 - FIN_ROOT_C) * (z - FIN_Z0) / (FIN_TOP - FIN_Z0)


def fin_sec(z):
    c = fin_chord(z)
    return (fin_le(z), c, max(0.32, 0.11 * c), (0, 0, z), (0, 1, 0))


def stab_sec(sg, ay):
    t = ay / STAB_TIP
    le = STAB_LE0 + STAB_LE_K * ay
    c = STAB_C0 + (STAB_CT - STAB_C0) * t
    return (le, c, max(0.22, 0.10 * c), (0, sg * ay, STAB_Z - 0.03 * ay), (0, 0, 1))


HC_FIN_Z = 12.6
HC_STAB_Y = 5.6


def tail(b, hc):
    b.group = G_FIN
    surface(b, [fin_sec(6.0), fin_sec(8.5), fin_sec(HC_FIN_Z)])
    # dorsal fillet in front of the fin
    b.loft([[(st(34.5), -0.3, 6.95), (st(38.5), -0.3, 6.95), (st(38.5), -0.3, 8.0)],
            [(st(34.5), 0.3, 6.95), (st(38.5), 0.3, 6.95), (st(38.5), 0.3, 8.0)]])
    b.group = G_STAB
    surface(b, [stab_sec(-1, HC_STAB_Y), stab_sec(-1, 2.5), stab_sec(1, 0.0), stab_sec(1, 2.5), stab_sec(1, HC_STAB_Y)])
    # the bullet fairing where the stabiliser meets the fin
    revolve(b, STAB_LE0 - 1.6, 0, STAB_Z, [(0.0, 0.0), (0.4, 0.3), (1.2, 0.52), (3.0, 0.58), (6.5, 0.52), (8.2, 0.2), (8.6, 0.0)],
            seg=12)
    hc.group = G_HC_FIN
    surface(hc, [fin_sec(HC_FIN_Z), fin_sec(FIN_TOP + 0.3)])
    for sg, g in ((1, G_HC_STAB_L), (-1, G_HC_STAB_R)):
        hc.group = g
        e = stab_sec(sg, STAB_TIP + 0.15)
        surface(hc, [stab_sec(sg, HC_STAB_Y), stab_sec(sg, STAB_TIP - 0.3),
                     (e[0] + 0.15, e[1] - 0.4, 0.16, e[3], e[4])])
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


def fan_centre(y):
    ay = abs(y)
    return game(INTAKE[ay] + FAN_DS, y, nac_z(ay))


def effect_targets():
    """Where the effect bones go (game units)."""
    t = {PROP_OF[y]: fan_centre(y) for y in ENGINES}
    wl = (wing_le(TIP_Y) + 0.15 + 2.0 + 1.0, TIP_Y + 2.9 * math.sin(math.radians(15)), wing_z(TIP_Y) + 2.8)
    t["WINGTIP01"] = game(wl[0], wl[1], wl[2])
    t["WINGTIP02"] = game(wl[0], -wl[1], wl[2])
    for name, ay, sg in (("SMOKE01", 11.84, 1), ("SMOKE02", 6.27, 1), ("SMOKE03", 16.39, -1)):
        le, te = wing_le(ay), wing_te(ay)
        t[name] = game(le + 0.45 * (te - le), sg * ay, wing_z(ay) + wing_t(ay) * 0.5)
    return t


def flight_anim(model, pivots, frames=30):
    """Our <model>.<model>: the fans turn (PROPELLER bones about their x, one turn per 30 frames), the effect bones are
    carried to our airframe (constant translation channels, in each bone's own frame)."""
    pv = w3dwrite.world_pivots([dict(p) for p in pivots])
    idx = {p["name"].upper(): i for i, p in enumerate(pv)}
    targets = effect_targets()
    # SMOKE04 / SMOKE05 (fuselage fires) only out onto the skin
    for name, ny, nz in (("SMOKE04", -3.55, None), ("SMOKE05", 3.9, 3.0)):
        p = pv[idx[name]]
        targets[name] = (p["wt"][0], ny * S, p["wt"][2] if nz is None else Z_B + nz * S)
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
    return anim_chunk(model, ch, frames), moved


def door_anim(model, frames=31, angle=-45.0):
    """AVCARGOPLN_A2.AVCARGOPLN_A2: DOOR01 swings down about its y (the hinge), eased."""
    vals = []
    for k in range(frames):
        t = k / (frames - 1)
        e = t * t * (3 - 2 * t)
        vals.append(_q_axis((0, 1, 0), math.radians(angle) * e))
    return anim_chunk(model, [(1, 6, vals)], frames)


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
    out_prev = os.path.join(args.out, "preview-c17")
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
    # bake order = c17_paint's OBJ_* ids
    builders = [fu, wi, hc, rp] + fans
    body = [b.to_object(M, cleanup=False) for b in builders]
    by = {o.name: o for o in body}

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-2.0 * S, zmax=20.0 * S)
    geo = dict(S=S, pivot=[X_N, 0.0, Z_B], G=-3.0, wing=[WING_LE0, WING_LE_K, WING_TE0, WING_TE_K, WING_Z0, WING_ANHEDRAL],
               tip_y=TIP_Y, hc_tip_y=HC_TIP_Y, engines=list(ENGINES), intake={str(k): v for k, v in INTAKE.items()},
               nac_z={str(abs(y)): nac_z(abs(y)) for y in ENGINES}, nac_r=NAC_R, fan_ds=FAN_DS,
               fin=[FIN_ROOT_S, FIN_ROOT_C, FIN_Z0, FIN_TOP], hc_fin_z=HC_FIN_Z,
               stab=[STAB_Z, STAB_LE0, STAB_C0, STAB_LE_K, STAB_TIP, STAB_CT], hinge=HINGE_S, ramp_end=RAMP_END,
               fuse=FUSE)
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_HC_TIP_R, G_NAC[2]], hulk=[G_WING_L, G_WING_R, G_NAC[1], G_NAC[2]])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_C17": "new", "RM_C17_D": "damaged", "RM_C17_D1": "hulk", "RM_C17HC": "hc", "RM_C17HC_D": "hc_damaged"}
    for name, var in variants.items():
        img = c17_paint.paint(maps, geo, var)[0]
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

    tgt = effect_targets()
    wl_y = TIP_Y - 0.35

    def flying(fname, tex, hc_tex, drop=(), tips=(1, -1)):
        pv = {p["name"].upper(): p for p in w3dwrite.world_pivots([dict(p) for p in orig[fname].pivots])}
        m = [mesh(part("FUSELAGE", drop=drop), "CHASSIS", "CHASSIS", "body", tex),
             mesh(part("WINGS", drop=drop), "WINGS", "CHASSIS", "body", tex),
             mesh(part("HOUSECOLOR01", drop=drop), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_tex)]
        # the fans: built in place, written where the bone is before the animation carries it to the fan face
        for y in ENGINES:
            bn = PROP_OF[y]
            off = Vector(pv[bn]["wt"]) - Vector(tgt[bn])
            m.append(mesh(by[bn], bn, bn, "body", tex, Matrix.Translation(off)))
        # nav lights: wingtips (LIGHT01, both on one bone, facing up) and the fin (LIGHT02 right, LIGHT03 left)
        tip = [game(wing_le(TIP_Y) - 0.1, sg * wl_y, wing_z(TIP_Y) + wing_t(TIP_Y) * 0.5 + 0.12) for sg in tips]
        m.append(dict(light_quads(tip, 1.2 * S, (0, 0, 1)), name="LIGHT01", bone="LIGHT01", kind="fx", texture="Coplight.tga"))
        for bn, sg in (("LIGHT02", -1), ("LIGHT03", 1)):
            p = pv[bn]["wt"]
            zf = (p[2] - Z_B) / S
            sf = (X_N - p[0]) / S
            half_t = fin_sec(zf)[2] * 0.5 * 0.9 + 0.06
            c = game(max(sf, fin_le(zf) + 0.5), sg * half_t, zf)
            m.append(dict(light_quads([c], 1.1 * S, (0, sg, 0)), name=bn, bone=bn, kind="fx", texture="Coplight.tga"))
        anim, moved = flight_anim(fname, orig[fname].pivots)
        moves[fname] = moved
        write(fname, m, anim)

    flying("AVCARGOPLN", "RM_C17", "RM_C17HC")
    # DAMAGED / REALLYDAMAGED: scorched, the right winglet and team-colour tip shot away
    flying("AVCARGOPLN_D", "RM_C17_D", "RM_C17HC_D", drop={G_HC_TIP_R}, tips=(1,))
    # the hulk (RUBBLE, AmericaJetCargoHulk): EA's hulk loses both outer wings; ours too (from WING_BREAK, with the
    # outboard nacelles, tips and winglets); the inner fans are gone (no PROPELLER bones), burnt out. Everything on
    # CHASSIS: the hulk plays AVCargoPln_D's animation by pivot index.
    hulk_drop = {G_WING_L, G_WING_R, G_NAC[0], G_NAC[3], G_HC_TIP_L, G_HC_TIP_R, G_HC_STAB_R}
    write("AVCARGOPLN_D1", [
        mesh(part("FUSELAGE", drop=hulk_drop), "CHASSIS", "CHASSIS", "body", "RM_C17_D1"),
        mesh(part("WINGS", drop=hulk_drop), "WINGS", "CHASSIS", "body", "RM_C17_D1"),
        mesh(part("HOUSECOLOR01", drop=hulk_drop), "HOUSECOLOR01", "CHASSIS", "housecolor", "RM_C17HC_D")])
    # the ramp, on DOOR01, with its own door animation
    write("AVCARGOPLN_A2", [mesh(by["DOOR01"], "DOOR01", "DOOR01", "body", "RM_C17")], door_anim("AVCARGOPLN_A2"))

    # what the hulk's effect bones do under AVCargoPln_D's channels (bound by index)
    d1 = w3dwrite.world_pivots([dict(p) for p in orig["AVCARGOPLN_D1"].pivots])
    dpv = w3dwrite.world_pivots([dict(p) for p in orig["AVCARGOPLN_D"].pivots])
    notes = []
    for i, p in enumerate(d1):
        if i < len(dpv) and dpv[i]["name"].upper() in moves["AVCARGOPLN_D"]:
            src = dpv[i]
            a, b_ = moves["AVCARGOPLN_D"][src["name"].upper()]
            q = src["wq"]
            dl = w3dwrite._qrot((-q[0], -q[1], -q[2], q[3]), tuple(b_[k] - a[k] for k in range(3)))
            dw = w3dwrite._qrot(p["wq"], dl)
            notes.append(f"  {p['name']} (index {i}, gets {src['name']}'s channel): "
                         f"{tuple(round(v, 1) for v in p['wt'])} -> {tuple(round(p['wt'][k] + dw[k], 1) for k in range(3))}")

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-c17.txt"), "w") as f:
        f.write(f"C-17A Globemaster III for the cargo plane: {S} game units per metre, radome tip at x = {X_N:.2f}\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
        f.write("effect bones carried by the animation (game units, from -> to):\n")
        for name, (a, b_) in moves["AVCARGOPLN"].items():
            f.write(f"  {name}: {tuple(round(v, 1) for v in a)} -> {tuple(round(v, 1) for v in b_)}\n")
        f.write("hulk (AVCargoPln_D1 under AVCargoPln_D's animation, by index):\n" + "\n".join(notes) + "\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "c17.blend"))


main()
