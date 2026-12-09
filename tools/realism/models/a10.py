"""A-10C Thunderbolt II for the realism mod: replaces the look of the USA A-10 of the A-10 strike general power
(AmericaJetA10Thunderbolt and the AirF_, Lazr_, SupW_ copies; the hulk AmericaJetA10Hulk; the debris of
OCL_A10DeathHitGround).

    blender -b --factory-startup --python a10.py -- --orig <dir with avwarthog*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avwarthog.w3d, avwarthog_d.w3d (REALLYDAMAGED and RUBBLE), avwarthog_d1.w3d (the hulk),
avwarthog_d2.w3d (a wing that rips off), avwarthog_d3.w3d (an engine that rips off), <out>/Art/Textures/RM_A10*.dds
and <out>/build-report-a10.txt. avwarthog_m (the Maverick the strike fires) is not touched. The files keep the
original names and bones (read from --orig, written back unchanged): the gun's flash and shot origin (MUZZLEFX01
sub-object, MUZZLE01), smoke trails (ENGINE01/02), contrails (WINGTIP01/02), damage smoke (SMOKE01/02), the missile
launch points (WEAPONA01-06), the six missiles (MISSILE01-06 sub-objects on their bones, as the original) with their
team-colour tails (HOUSECOLOR02-07) and the team colour HOUSECOLOR01. No animation in the originals.

Built in metres (x forward, origin at the GAU-8's muzzle, stations s = metres aft of it; y left; z up from the gun
axis) and scaled by S game units per metre: real length 16.26 m (with the gun), span 17.53 m. S = 2.5 puts the
muzzle on MUZZLE01, the wingtips on the contrail bones (y +-8.84 m, the original's span 44 units), the engine
exhausts on the EXHAUST bones (station 11.86, y +-1.43 m, 1.40 m over the gun axis: just where the TF34 pods sit on
the real jet) and the Mavericks on the MISSILE bones under the outer wing (stations 3/9 .. 1/11, y 4.3 to 7.5 m).
The bones need the wing about 0.4 m higher over the belly than the real low wing (the missiles hang 0.45 m under
the wing plane) and give the outer panels 5 degrees of dihedral (real 7); the drooped tips come down to the
contrail bones. The tail is 1.3 units longer than EA's (real proportions). Load-out: six AGM-65 on LAU-117 rails,
two GBU-12 inboard (stations 4/8), the gear pods with the main wheels showing.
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
import a10_paint  # noqa: E402
from rmlib import Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, PAINT_RUBBER, PAINT_LIGHT  # noqa: E402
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

S = 2.5             # game units per metre
X0 = 20.234         # game x of the muzzle (MUZZLE01)
Z0 = -0.079         # game z of the gun axis
M = Matrix.Translation((X0, 0.0, Z0)) @ Matrix.Scale(S, 4)
FILES = ("AVWARTHOG", "AVWARTHOG_D", "AVWARTHOG_D1", "AVWARTHOG_D2", "AVWARTHOG_D3")


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in FILES}
BONES = {p["name"]: p["wt"] for p in orig["AVWARTHOG"].pivots}


def bone_m(name):
    """A bone's position in our metres: (station, y, z)."""
    x, y, z = BONES[name]
    return (-(x - X0) / S, y / S, (z - Z0) / S)


# face groups
G_WING_L, G_WING_R, G_FIN_L, G_FIN_R, G_STAB, G_CANOPY, G_NAC_L, G_NAC_R, G_GUN, G_ROOT = range(1, 11)
G_PYL_L, G_PYL_R, G_NPYL = 13, 14, 15
G_MSL = tuple(range(21, 27))        # MISSILE01..06
G_BOMB_L, G_BOMB_R = 27, 28
G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN_L, G_HC_FIN_R, G_HC_LIP_L, G_HC_LIP_R = range(40, 46)
G_HC_MSL = tuple(range(51, 57))     # HOUSECOLOR02..07 (the missiles' tails)
STORES = {}                         # group -> (nose station, length, kind) for the paint

GUN_Y = 0.09                        # the GAU-8 sits a little left of the centre line (as the real one)
NAC_Y, NAC_Z, NAC_S0, NAC_S1 = 1.43, 1.40, 8.25, 11.86


def st(s):
    return -s


# ============================================================================================ primitives
def sring(s, w, zt, zb, zw, n=28, et=2.6, eb=2.8):
    """Fuselage section (superellipse halves, boxy as the A-10's): half-width w at height zw, top zt, bottom zb.
    Starts at the bottom centre and runs up the left (+y) side."""
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        y = w * math.copysign(abs(ca) ** (2 / (et if sa > 0 else eb)), ca)
        z = zw + ((zt - zw) * abs(sa) ** (2 / et) if sa > 0 else -(zw - zb) * abs(sa) ** (2 / eb))
        pts.append((st(s), y, z))
    return pts


def naca(t_c, xc):
    return 5 * t_c * (0.2969 * math.sqrt(xc) - 0.126 * xc - 0.3516 * xc ** 2 + 0.2843 * xc ** 3 - 0.1015 * xc ** 4)


XC = (0.0, 0.02, 0.07, 0.15, 0.28, 0.44, 0.60, 0.76, 0.90, 1.0)


def airfoil(le_s, chord, t, origin, thick):
    tc = t / chord
    up = [(xc, naca(tc, xc) * chord) for xc in XC]
    lo = [(xc, -naca(tc, xc) * chord) for xc in XC[-2:0:-1]]
    return [(st(le_s + xc * chord), origin[1] + thick[1] * d, origin[2] + thick[2] * d) for xc, d in up + lo]


def surface(b, secs, paint=PAINT_BODY):
    b.loft([airfoil(*s_) for s_ in secs], paint)


def revolve(b, nose_s, y, z, profile, seg=12, paint=PAINT_BODY, caps=(True, True)):
    rings = [[(st(nose_s + off), y + r * math.cos(2 * math.pi * i / seg), z + r * math.sin(2 * math.pi * i / seg))
              for i in range(seg)] for off, r in profile]
    b.loft(rings, paint, cap_start=caps[0], cap_end=caps[1])


def plate(b, pts, t, paint=PAINT_BODY):
    p = [Vector(v) for v in pts]
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized() * (t / 2)
    b.loft([[tuple(v - n) for v in p], [tuple(v + n) for v in p]], paint)


def fins_x(b, s0, s1, s2, y, z, r_root, span, t=0.025, ang0=45.0, paint=PAINT_BODY):
    """Four cruciform fins: root from station s0 to s2, tip from s1 to s2."""
    for k in range(4):
        a = math.radians(ang0 + 90 * k)
        d = Vector((0, math.cos(a), math.sin(a)))
        c = Vector((0, y, z))
        r0, r1 = c + d * r_root, c + d * (r_root + span)
        plate(b, [(st(s0), r0.y, r0.z), (st(s2), r0.y, r0.z), (st(s2), r1.y, r1.z), (st(s1), r1.y, r1.z)], t, paint)


# ============================================================================================ airframe
FUSE = [  # station, half-width, top, bottom, height of the widest point
    (0.55, 0.12, 0.26, -0.20, 0.03), (0.85, 0.36, 0.52, -0.30, 0.08), (1.35, 0.54, 0.80, -0.38, 0.14),
    (2.0, 0.65, 1.00, -0.42, 0.20), (2.8, 0.72, 1.16, -0.44, 0.25), (3.8, 0.75, 1.24, -0.44, 0.28),
    (5.0, 0.77, 1.29, -0.42, 0.30), (6.2, 0.78, 1.31, -0.36, 0.32), (7.4, 0.78, 1.30, -0.28, 0.34),
    (8.6, 0.73, 1.27, -0.18, 0.38), (9.8, 0.64, 1.22, -0.02, 0.44), (11.0, 0.54, 1.18, 0.16, 0.52),
    (12.3, 0.44, 1.15, 0.37, 0.64), (13.6, 0.36, 1.13, 0.56, 0.78), (14.8, 0.28, 1.12, 0.72, 0.90),
    (15.8, 0.18, 1.10, 0.86, 0.97), (16.25, 0.06, 1.04, 0.93, 0.98),
]


def top_z(s):
    return float(np.interp(s, [r[0] for r in FUSE], [r[2] for r in FUSE]))


def fuselage(b):
    b.loft([sring(*r) for r in FUSE], cap_start=True, cap_end=True)
    # spine hump behind the canopy, down to the fuselage top
    def dring(s, w, zt, n=14):
        zs = top_z(s) - 0.06
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.loft([dring(4.7, 0.46, 1.78), dring(5.4, 0.44, 1.62), dring(6.3, 0.38, 1.45), dring(7.3, 0.28, 1.34)])
    # blade antennas, the refuelling receptacle housing on the nose, IFF / UHF blades under the belly
    b.box((st(6.4), 0, 1.50), (0.30, 0.04, 0.20), PAINT_METAL)
    b.box((st(10.6), 0, 1.30), (0.26, 0.04, 0.18), PAINT_METAL)
    b.box((st(7.9), 0, -0.36), (0.30, 0.04, 0.16), PAINT_METAL)
    # nacelle pylons (stay on the hulk when the engines rip off)
    b.group = G_NPYL
    for s_ in (1, -1):
        ya, yb = sorted((s_ * 0.30, s_ * (NAC_Y - 0.25)))
        b.prism_y([(st(9.0), 1.08), (st(9.6), 1.26), (st(11.3), 1.24), (st(11.7), 1.08)], ya, yb)
    b.group = 0
    # GAU-8: seven chunky barrels in a ring, the muzzle clamp, the nose ring around them
    b.group = G_GUN
    for k in range(7):
        a = 2 * math.pi * k / 7
        yy, zz = GUN_Y + 0.105 * math.cos(a), 0.105 * math.sin(a)
        b.cyl((st(0.0), yy, zz), (st(0.85), yy, zz), 0.040, seg=6, paint=PAINT_METAL)
    b.cyl((st(0.02), GUN_Y, 0.0), (st(0.14), GUN_Y, 0.0), 0.165, seg=14, paint=PAINT_METAL)
    b.cyl((st(0.50), GUN_Y, 0.0), (st(0.72), GUN_Y, 0.0), 0.19, 0.21, seg=14, paint=PAINT_METAL)
    b.group = 0
    # position lights on the nose sides, the APU exhaust under the tail
    for s_ in (1, -1):
        b.box((st(2.3), s_ * 0.66, 0.55), (0.12, 0.03, 0.06), PAINT_LIGHT)
    b.cyl((st(14.6), 0, 0.70), (st(14.9), 0, 0.68), 0.08, seg=8, paint=PAINT_BLACK)


def nacelles(b):
    """The TF34 pods high on the rear fuselage: intake lip, a dark fan with a spinner, a dark exhaust with its cone."""
    for s_, g in ((1, G_NAC_L), (-1, G_NAC_R)):
        b.group = g
        y = s_ * NAC_Y
        L = NAC_S1 - NAC_S0
        revolve(b, NAC_S0, y, NAC_Z, [(0.12, 0.50), (0.0, 0.58), (0.06, 0.65), (0.35, 0.68), (1.8, 0.69),
                                      (2.7, 0.64), (L - 0.25, 0.55), (L, 0.50)], seg=20, caps=(False, False))
        b.cyl((st(NAC_S0 + 0.12), y, NAC_Z), (st(NAC_S0 + 0.16), y, NAC_Z), 0.505, seg=20, paint=PAINT_BLACK)
        b.cyl((st(NAC_S0 + 0.12), y, NAC_Z), (st(NAC_S0 - 0.02), y, NAC_Z), 0.17, 0.03, seg=10, paint=PAINT_METAL)
        b.cyl((st(NAC_S1 - 0.06), y, NAC_Z), (st(NAC_S1), y, NAC_Z), 0.505, seg=20, paint=PAINT_BLACK)
        b.cyl((st(NAC_S1 - 0.04), y, NAC_Z), (st(NAC_S1 + 0.30), y, NAC_Z), 0.25, 0.06, seg=10, paint=PAINT_METAL)
    b.group = 0


def canopy(b):
    def cring(s, w, zt, n=18):
        zs = top_z(s) - 0.10
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.group = G_CANOPY
    b.loft([cring(2.35, 0.10, top_z(2.35) + 0.05), cring(2.85, 0.44, 1.62), cring(3.5, 0.52, 1.92),
            cring(4.2, 0.52, 1.98), cring(4.85, 0.47, 1.86), cring(5.2, 0.38, 1.70)], PAINT_GLASS)
    # windscreen frame and the canopy bow
    for s in (2.85, 4.2):
        zs = top_z(s) - 0.08
        b.tube([(st(s), 0.46 * math.cos(math.pi * i / 8), zs + ((1.64 if s < 3 else 2.0) - zs) * math.sin(math.pi * i / 8))
                for i in range(9)], 0.028, seg=5, paint=PAINT_BODY)
    b.group = 0


# wing: a straight centre section, tapered outer panels with 5 degrees of dihedral, drooped tips
Y_CS, Y_OUT, Y_HC, Y_TIP = 3.1, 8.30, 7.55, 8.84


def wing_le(y):
    y = abs(y)
    return 6.65 if y <= Y_CS else 6.65 + (y - Y_CS) * 0.096


def wing_te(y):
    y = abs(y)
    return 9.75 if y <= Y_CS else 9.75 - (y - Y_CS) * 0.115


def wing_z(y):
    y = abs(y)
    z = 0.40 if y <= Y_CS else 0.40 + (min(y, Y_OUT) - Y_CS) * 0.0875
    if y > Y_OUT:
        z -= (y - Y_OUT) / (Y_TIP - Y_OUT) * 0.32
    return z


def wing_t(y):
    return (wing_te(y) - wing_le(y)) * (0.16 - 0.03 * min(abs(y), Y_OUT) / Y_OUT)


def wing_sec(s_, y, extra=0.0):
    le, te = wing_le(y), wing_te(y)
    return (le, te - le, wing_t(y) + extra, (0, s_ * y, wing_z(y)), (0, 0, 1))


def wing_bottom(y):
    return wing_z(y) - wing_t(y) / 2


def wings(b):
    b.group = G_ROOT
    surface(b, [wing_sec(1, 0.0), wing_sec(1, 1.4)])
    surface(b, [wing_sec(-1, 0.0), wing_sec(-1, 1.4)])
    for s_, g in ((1, G_WING_L), (-1, G_WING_R)):
        b.group = g
        surface(b, [wing_sec(s_, y) for y in (1.4, Y_CS, 5.2, Y_HC)])
        # main gear pod at the leading edge, the wheel showing under it
        y = s_ * 2.1
        revolve(b, 5.45, y, 0.12, [(0.0, 0.02), (0.12, 0.20), (0.45, 0.31), (2.6, 0.32), (3.9, 0.16)], seg=12)
        b.cyl((st(6.45), y - 0.13, -0.02), (st(6.45), y + 0.13, -0.02), 0.40, seg=14, paint=PAINT_RUBBER)
    b.group = 0


def fin_sec(s_, z, extra=0.0):
    le = 13.45 + (z - 0.5) * 0.14
    chord = 2.30 - (z - 0.5) * 0.18
    if z > 2.9:
        k = (z - 2.9) / 0.4                       # rounded top
        le += 0.30 * k * k
        chord -= 0.75 * k * k
    return (le, chord, 0.17 + extra, (0, s_ * 2.88, z), (0, 1, 0))


Z_FIN_HC, Z_FIN = 2.45, 3.30


def tail(b):
    b.group = G_STAB
    for s_ in (1, -1):
        surface(b, [(13.95, 1.95, 0.17, (0, 0.0, 1.0), (0, 0, 1)), (14.05, 1.85, 0.15, (0, s_ * 2.95, 1.0), (0, 0, 1))])
    for s_, g in ((1, G_FIN_L), (-1, G_FIN_R)):
        b.group = g
        surface(b, [fin_sec(s_, z) for z in (0.45, 1.45, Z_FIN_HC)])
    b.group = 0


def pylons(b):
    """Wing pylons with LAU-117 rails over the Mavericks (on the MISSILE bones) and the GBU-12 pylons."""
    for k in range(6):
        s, y, z = bone_m(f"MISSILE0{k + 1}")
        b.group = G_PYL_L if y > 0 else G_PYL_R
        zw = wing_bottom(y) + 0.04
        ya, yb = y - 0.06, y + 0.06
        b.prism_y([(st(s - 0.75), zw), (st(s + 0.95), zw), (st(s + 0.80), z + 0.27), (st(s - 0.55), z + 0.27)], ya, yb)
        b.box((st(s - 0.05), y, z + 0.23), (1.75, 0.15, 0.09), PAINT_METAL)      # LAU-117 rail
    for s_ in (1, -1):
        b.group = G_PYL_L if s_ > 0 else G_PYL_R
        y = s_ * 2.95
        zw = wing_bottom(y) + 0.04
        b.prism_y([(st(6.9), zw), (st(8.9), zw), (st(8.6), -0.02), (st(7.2), -0.02)], y - 0.06, y + 0.06)
    b.group = 0


# ============================================================================================ stores
MAV = [(0.0, 0.02), (0.05, 0.11), (0.16, 0.17), (2.45, 0.17), (2.6, 0.13)]
GBU = [(0.0, 0.03), (0.10, 0.08), (0.75, 0.09), (0.85, 0.12), (1.05, 0.15), (2.45, 0.15), (2.75, 0.11), (3.25, 0.08)]


def maverick(b, hc, k):
    """AGM-65 centred on its MISSILE bone (as EA's missiles): glass seeker, long-chord wings; the tail control fins
    and a band round the tail are the team-colour part on the HOUSECOLOR bone behind it."""
    s, y, z = bone_m(f"MISSILE0{k + 1}")
    nose = s - 1.30
    b.group = G_MSL[k]
    STORES[G_MSL[k]] = (nose, 2.6, "mav")
    revolve(b, nose + 0.06, y, z, MAV[1:], seg=12)
    b.cyl((st(nose), y, z), (st(nose + 0.07), y, z), 0.03, 0.11, seg=10, paint=PAINT_GLASS, caps=(True, False))
    fins_x(b, nose + 0.95, nose + 1.25, nose + 2.15, y, z, 0.17, 0.20)
    hc.group = G_HC_MSL[k]
    hc.cyl((st(nose + 2.12), y, z), (st(nose + 2.47), y, z), 0.185, 0.185, seg=12)
    fins_x(hc, nose + 2.20, nose + 2.40, nose + 2.62, y, z, 0.17, 0.17, t=0.03)


def gbu12(b, g, y, z, nose):
    b.group = g
    STORES[g] = (nose, 3.25, "gbu")
    revolve(b, nose, y, z, GBU, seg=12)
    fins_x(b, nose + 0.12, nose + 0.32, nose + 0.55, y, z, 0.08, 0.13, ang0=0.0)       # canards
    fins_x(b, nose + 2.55, nose + 2.95, nose + 3.25, y, z, 0.10, 0.24, ang0=45.0)      # tail kit wings
    b.cyl((st(nose - 0.06), y, z), (st(nose + 0.01), y, z), 0.012, seg=5, paint=PAINT_METAL)


def stores(b, hc):
    for k in range(6):
        maverick(b, hc, k)
    gbu12(b, G_BOMB_L, 2.95, -0.17, 6.30)
    gbu12(b, G_BOMB_R, -2.95, -0.17, 6.30)
    b.group = hc.group = 0


# ============================================================================================ team colour
def housecolor(b):
    """Team colour, real geometry: the outer wing panels with the drooped tips, the fin tops, the intake lips."""
    for s_, gw, gf, gl in ((1, G_HC_TIP_L, G_HC_FIN_L, G_HC_LIP_L), (-1, G_HC_TIP_R, G_HC_FIN_R, G_HC_LIP_R)):
        b.group = gw
        surface(b, [wing_sec(s_, Y_HC, 0.012), wing_sec(s_, Y_OUT, 0.012), wing_sec(s_, Y_TIP, 0.012)])
        b.group = gf
        surface(b, [fin_sec(s_, Z_FIN_HC, 0.012), fin_sec(s_, 2.9, 0.012), fin_sec(s_, 3.12, 0.012),
                    fin_sec(s_, Z_FIN, 0.012)])
        b.group = gl
        y = s_ * NAC_Y
        b.cyl((st(NAC_S0 + 0.10), y, NAC_Z), (st(NAC_S0 + 0.55), y, NAC_Z), 0.695, seg=20, caps=(False, False))
    b.group = 0


# ============================================================================================ effects
def muzzle_flash():
    """The gun's flash: crossed quads (both windings) ahead of the muzzle, EA's flash texture by name only, as the
    original MUZZLEFX01 (the INI shows it when the gun fires)."""
    b = Builder("MUZZLEFX01")
    x0, x1 = st(0.0), st(-1.6)
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for a in (0, 90):
        ca, sa = math.cos(math.radians(a)) * 0.45, math.sin(math.radians(a)) * 0.45
        q = [(x0, GUN_Y - ca, -sa), (x1, GUN_Y - ca, -sa), (x1, GUN_Y + ca, sa), (x0, GUN_Y + ca, sa)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


def keep_groups(ob, keep):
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
    out_prev = os.path.join(args.out, "preview-a10")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    nacelles(fu)
    canopy(fu)
    wi = Builder("WINGS")
    wings(wi)
    tail(wi)
    pylons(wi)
    sto = Builder("STORES")
    hc = Builder("HOUSECOLOR01")
    stores(sto, hc)
    housecolor(hc)
    # bake order = a10_paint's OBJ_* ids
    body = [b.to_object(M, cleanup=False) for b in (fu, wi, sto, hc)]
    by = {o.name: o for o in body}
    flash = muzzle_flash().to_object(M, cleanup=False)

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-4.0, zmax=9.0)
    geo = dict(S=S, pivot=[X0, 0.0, Z0], G=-3.0, stores={str(k): v for k, v in STORES.items()},
               gun_y=GUN_Y, nac=[NAC_Y, NAC_Z, NAC_S0, NAC_S1])
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_HC_FIN_R, G_BOMB_R, G_NAC_R], hulk=[G_WING_L, G_WING_R, G_NAC_L, G_NAC_R, G_CANOPY])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_A10": "new", "RM_A10_D": "damaged", "RM_A10_D1": "hulk", "RM_A10HC": "hc",
                "RM_A10HC_D": "hc_damaged"}
    for name, var in variants.items():
        img = a10_paint.paint(maps, geo, var)[0]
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

    def mesh(o, name, bone, kind, tex, xf=None):
        return dict(rmlib.mesh_data(o, xf), name=name, bone=bone, kind=kind, texture=tex + ".tga")

    def write(fname, meshes):
        meshes = [q for q in meshes if q["tris"]]
        return fname.lower(), w3dwrite.write(os.path.join(out_w3d, fname.lower() + ".w3d"), fname,
                                             orig[fname].pivots, meshes)

    hc_main = {G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN_L, G_HC_FIN_R, G_HC_LIP_L, G_HC_LIP_R}

    def flying(fname, tex, hc_tex, drop=()):
        drop = set(drop)
        bones = {p["name"] for p in orig[fname].pivots}
        m = [mesh(part("FUSELAGE", drop=drop), "FUSELAGE", "CHASSIS", "body", tex),
             mesh(part("WINGS", drop=drop), "WINGS", "CHASSIS", "body", tex),
             mesh(part("STORES", keep={G_BOMB_L, G_BOMB_R} - drop), "STORES", "CHASSIS", "body", tex),
             mesh(part("HOUSECOLOR01", keep=hc_main - drop), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_tex)]
        for k in range(6):
            if G_MSL[k] in drop:
                continue
            m.append(mesh(part("STORES", keep={G_MSL[k]}), f"MISSILE0{k + 1}", f"MISSILE0{k + 1}", "body", tex))
            # _D has no HOUSECOLOR02-07 bones: there the missile tails hang on the missile's own bone
            hb = f"HOUSECOLOR0{k + 2}" if f"HOUSECOLOR0{k + 2}" in bones else f"MISSILE0{k + 1}"
            m.append(mesh(part("HOUSECOLOR01", keep={G_HC_MSL[k]}), f"HOUSECOLOR0{k + 2}", hb, "housecolor", hc_tex))
        m.append(mesh(flash, "MUZZLEFX01", "MUZZLEFX01", "fx", "EXTnkMzl01"))
        return write(fname, m)

    def centred(objs):
        """Translation that puts the pieces' bounding-box centre on the model origin (debris)."""
        pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        return Matrix.Translation(-(lo + hi) / 2)

    report = [
        flying("AVWARTHOG", "RM_A10", "RM_A10HC"),
        # REALLYDAMAGED / RUBBLE: scorched, the right fin top and the right GBU-12 gone
        flying("AVWARTHOG_D", "RM_A10_D", "RM_A10HC_D", drop={G_HC_FIN_R, G_BOMB_R}),
    ]
    # the hulk (AmericaJetA10Hulk): the wings and both engines have ripped off (they fly as _D2 / _D3); the
    # fuselage, the stub of the centre section, the tail and the engine pylons stay; burnt out, no canopy
    fh = part("FUSELAGE", drop={G_CANOPY, G_NAC_L, G_NAC_R})
    wh = part("WINGS", keep={G_ROOT, G_STAB, G_FIN_L, G_FIN_R})
    th = part("HOUSECOLOR01", keep={G_HC_FIN_L, G_HC_FIN_R})
    report.append(write("AVWARTHOG_D1", [mesh(fh, "FUSELAGE", "CHASSIS", "body", "RM_A10_D1"),
                                         mesh(wh, "WINGS", "CHASSIS", "body", "RM_A10_D1"),
                                         mesh(th, "TIPS", "CHASSIS", "body", "RM_A10_D1")]))
    # debris: the left wing (with its gear pod, pylons and tip) and the left engine, centred on the origin
    w2 = part("WINGS", keep={G_WING_L, G_PYL_L})
    t2 = part("HOUSECOLOR01", keep={G_HC_TIP_L})
    xf = centred([w2, t2])
    report.append(write("AVWARTHOG_D2", [mesh(w2, "WING01", "WING01", "body", "RM_A10_D", xf),
                                         mesh(t2, "TIP", "WING01", "body", "RM_A10_D", xf)]))
    e3 = part("FUSELAGE", keep={G_NAC_L})
    l3 = part("HOUSECOLOR01", keep={G_HC_LIP_L})
    xf = centred([e3, l3])
    report.append(write("AVWARTHOG_D3", [mesh(e3, "ENGINE01", "ENGINE01", "body", "RM_A10_D", xf),
                                         mesh(l3, "LIP", "ENGINE01", "body", "RM_A10_D", xf)]))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-a10.txt"), "w") as f:
        f.write(f"A-10C for the A-10 Thunderbolt: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "a10.blend"))


main()
