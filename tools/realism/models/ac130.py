"""AC-130J Ghostrider for the realism mod: replaces the look of the USA Spectre gunship of the general power
(AmericaJetSpectreGunship and the AirF_ 1-3, Boss_, Lazr_, SupW_ copies, all on model AVSGunship; the hulk
SpectreHulk; the 30 mm gun SpectreGunshipGattlingCannon on AVSGunship_Gun).

    blender -b --factory-startup --python ac130.py -- --orig <dir with avsgunship*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avsgunship.w3d (flying), avsgunship_d.w3d (DAMAGED / REALLYDAMAGED), avsgunship_d1.w3d (RUBBLE
and the falling hulk SpectreHulk), avsgunship_gun.w3d (the 30 mm gun), <out>/Art/Textures/RM_AC130*.dds,
<out>/build-report-ac130.txt and previews in <out>/preview-ac130. The files keep the original names and bones (read
from --orig at build time, written back unchanged).

What the files are (EA's INI and engine):
  * AVSGunship / _D carry an animation in the same file (AVSGunship.AVSGunship, 31 frames at 30 fps): the INI plays
    it ONCE on DOOR_1_OPENING (transit: SpectreGunshipUpdate sets it with the afterburner) and ONCE_BACKWARDS on
    DOOR_1_CLOSING (in the orbit). EA's fantasy jet swings its wings (WING01/02 and the WINGTIP, LIGHT and SMOKE01
    bones under them). The C-130 has fixed wings, so our files carry our own animation of the same name and length
    in which nothing turns: only the bones the effects use are carried, every frame, to where our airframe has them:
    WINGTIP01/02 (the contrails) to our real wingtips' trailing edges, SMOKE01 (damage fire) to the left outboard
    nacelle. The bones in the hierarchy stay EA's (bonecheck); the mesh hangs on static bones, so the plane looks
    the same with or without the animation.
  * AVSGunship_Gun: the gun object rides in the gunship (HelixContain) and W3DDependencyModelDraw draws it at the
    container's bone "CHASIS", which no gunship file has, so the engine falls back to the gunship's own transform:
    the gun file is in gunship model space. TURRETEL01 at (18.6, 6.8, -4.0) is the pitch pivot (TurretPitch; no
    Turret yaw in the INI), the barrels point to +y (out of the left side). Here: the GAU-23/A 30 mm on a ball mount
    whose pitching part (cradle, ball, barrel, muzzle brake) hangs on TURRETEL01; the fairing it sits in is part of
    the fuselage. Its animation (barrels spinning) is not used by the INI (no Animation line) and is not written.
  * AVSGunship_GHow (SpectreGunshipHowitzer objects) is never created (the gunship fires SpectreHowitzerGun itself
    from its MUZZLE01/02 bones); _A and _D2.._D6 are not referenced by any INI. None of them is replaced.

Built in metres (x forward; station s = metres aft of the radome tip; y left; z up from the fuselage axis) and
scaled by S game units per metre: real length 29.8 m, span 40.4 m, height 11.8 m. S = 1.89 is the common
aircraft scale (S = 2.80 * (D / 15)^-0.4 with D = the 40.4 m span; it was 2.4). The radome tip is at x = 30.9, so
the GAU-23's pitch pivot TURRETEL01 is 6.5 m aft of the nose (just behind the crew door, as on the real J) and the
M102 105 mm (behind the left main-gear sponson) at s 18.4, between EA's two 105 muzzle bones (s 18.2 and 20.1; the
guns are 11 m apart on the real aircraft, 12.6 m here). The airframe is then 56 units long (EA's 87), spans 76
(EA's 51..79) and stands 22 high. EA's gun bones lie well outside our skin at this scale: the 30 mm pivot is 3.6 m
from the axis (the fuselage is 2.15 m wide each side), so the gun's ball sits on a faired blister out of the side;
the 30 mm barrel is lengthened to 4.1 m from the pivot so its muzzle is on the gun file's MUZZLEFX bones (y 7.7 m).
The 105's muzzle bones lie 8.2 and 10.7 m out: our barrel ends 3.9 m out from the skin (its real length past the
port), the flash quads start at our muzzle and reach over both bones, the shells still leave from EA's bones (the
same 4 game units gap as at S = 2.4). The flashes keep their game size. The engine flare bones ENGINE01/02
(x = -44.7) would be 19 units behind our tail cone: the animation carries them to the tail cone too.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import ac130_paint  # noqa: E402
from rmlib import Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, PAINT_LIGHT  # noqa: E402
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

S = 1.89            # game units per metre (aircraft curve, D = 40.4 m span; was 2.4)
X_N = 30.9          # game x of the radome tip (puts TURRETEL01 6.5 m aft of it)
Z_AX = -2.5         # game z of the fuselage axis
M = Matrix.Translation((X_N, 0.0, Z_AX)) @ Matrix.Scale(S, 4)
FILES = ("AVSGUNSHIP", "AVSGUNSHIP_D", "AVSGUNSHIP_D1", "AVSGUNSHIP_GUN")


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in FILES}


def bone_m(model, name):
    """A bone's base position in our metres: (station, y, z)."""
    p = {q["name"]: q for q in orig[model].pivots}[name]
    x, y, z = p["wt"]
    return (-(x - X_N) / S, y / S, (z - Z_AX) / S)


def st(s):
    return -s


# the guns, from the bones
G30 = bone_m("AVSGUNSHIP_GUN", "TURRETEL01")      # pitch pivot of the 30 mm (s 6.50, y 3.58, z -0.80)
B105 = bone_m("AVSGUNSHIP", "BARREL01")           # the 105's barrel bone (s 20.65, y 2.25, z -1.38)
S105 = 18.4                                        # station of our 105 axis (EA's muzzles are at s 18.2 and 20.1)
Z105 = round(bone_m("AVSGUNSHIP", "MUZZLEFX01")[2], 3)   # the muzzle bones' height (-1.27)
Y105_MUZZLE = 6.05                                 # the 105's muzzle (metres left of the axis; MUZZLEFX01 at 8.19)
Y30_MUZZLE = bone_m("AVSGUNSHIP_GUN", "MUZZLEFX01")[1]   # the 30 mm's muzzle, on the gun's flash bones (7.68)
FX = 2.4 / S                                       # flash quads keep their game size of S = 2.4

# face groups
G_FUSE, G_WING_C, G_WING_L, G_WING_R, G_FIN, G_STAB = 0, 1, 2, 3, 4, 5
G_NAC = (11, 12, 13, 14)          # nacelles: left outboard, left inboard, right inboard, right outboard
G_PROP = (21, 22, 23, 24)
G_TANK_L, G_TANK_R, G_SDB_L, G_SDB_R = 31, 32, 33, 34
G_SENSOR, G_MOUNT = 35, 36
G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN, G_HC_STAB_L, G_HC_STAB_R, G_HC_NOSE = range(40, 46)
STORES = {}

ENGINES = (10.2, 5.2, -5.2, -10.2)                # nacelle y, in G_NAC order
PROP_S = 7.25                                      # propeller plane
PROP_R = 2.05                                      # six-blade Dowty R391, 4.11 m
WING_Z = 2.25                                      # wing mid-plane at the root
DIHEDRAL = math.tan(math.radians(2.5))
TIP_Y = 20.2


# ============================================================================================ primitives
def sring(s, w, zt, zb, zw, n=24, et=2.4, eb=3.0, yc=0.0, zc=0.0):
    """Section (superellipse halves, the bottom flatter): half-width w at height zw, top zt, bottom zb. Starts at
    the bottom centre and runs up the left (+y) side."""
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        y = w * math.copysign(abs(ca) ** (2 / (et if sa > 0 else eb)), ca)
        z = zw + ((zt - zw) * abs(sa) ** (2 / et) if sa > 0 else -(zw - zb) * abs(sa) ** (2 / eb))
        pts.append((st(s), yc + y, zc + z))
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


def revolve(b, nose_s, y, z, profile, seg=12, paint=PAINT_BODY, caps=(True, True)):
    rings = [[(st(nose_s + off), y + r * math.cos(2 * math.pi * i / seg), z + r * math.sin(2 * math.pi * i / seg))
              for i in range(seg)] for off, r in profile]
    b.loft(rings, paint, cap_start=caps[0], cap_end=caps[1])


def ball_y(b, c, r, seg=12, rings_=7, paint=PAINT_BODY):
    """A ball (its poles on the y axis)."""
    rings = []
    for k in range(1, rings_):
        a = -math.pi / 2 + math.pi * k / rings_
        rr, yy = r * math.cos(a), r * math.sin(a)
        rings.append([(c[0] + rr * math.cos(2 * math.pi * i / seg), c[1] + yy, c[2] + rr * math.sin(2 * math.pi * i / seg))
                      for i in range(seg)])
    b.loft(rings, paint)


def ball_z(b, c, r, seg=12, rings_=6, paint=PAINT_BODY, half=False):
    """A ball (poles on z); half: only the lower half (a sensor turret hanging under the skin)."""
    rings = []
    k0, k1 = (1, rings_ // 2 + 1) if half else (1, rings_)
    for k in range(k0, k1):
        a = -math.pi / 2 + math.pi * k / rings_
        rr, zz = r * math.cos(a), r * math.sin(a)
        rings.append([(c[0] + rr * math.cos(2 * math.pi * i / seg), c[1] + rr * math.sin(2 * math.pi * i / seg), c[2] + zz)
                      for i in range(seg)])
    b.loft(rings, paint)


# ============================================================================================ fuselage
# station, half-width, top, bottom, height of the widest point
FUSE = [
    (0.0, 0.10, -0.18, -0.42, -0.30), (0.35, 0.62, 0.25, -0.95, -0.35), (0.9, 1.02, 0.62, -1.42, -0.38),
    (1.6, 1.38, 1.00, -1.78, -0.35), (2.3, 1.70, 1.50, -1.98, -0.25), (3.1, 1.96, 1.98, -2.10, -0.15),
    (4.0, 2.10, 2.17, -2.15, -0.05), (5.2, 2.15, 2.18, -2.15, 0.0), (19.4, 2.15, 2.18, -2.15, 0.0),
    (21.2, 2.12, 2.18, -1.70, 0.05), (23.0, 2.00, 2.16, -0.95, 0.2), (24.8, 1.70, 2.12, -0.10, 0.45),
    (26.6, 1.25, 2.05, 0.65, 0.85), (28.2, 0.80, 1.95, 1.15, 1.25), (29.3, 0.40, 1.85, 1.45, 1.55),
    (29.8, 0.12, 1.74, 1.58, 1.62),
]


def fsec(s):
    """The fuselage's section parameters at station s (interpolated)."""
    for a, b in zip(FUSE, FUSE[1:]):
        if a[0] <= s <= b[0]:
            t = (s - a[0]) / (b[0] - a[0])
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(1, 5))
    return FUSE[-1][1:]


def fuselage(b):
    rings = []
    stations = sorted({r[0] for r in FUSE} | {7.0, 9.0, 11.0, 13.0, 15.0, 17.0})
    for s in stations:
        rings.append(sring(s, *fsec(s)))
    b.loft(rings)
    # main-gear sponsons on both sides of the lower fuselage, rounded ends
    for sg in (1, -1):
        rings = []
        for s, k in ((10.0, 0.0), (10.5, 0.55), (11.3, 0.9), (12.5, 1.0), (15.0, 1.0), (15.8, 0.8), (16.4, 0.35), (16.7, 0.0)):
            out = 2.0 + 0.62 * k
            pts = [(1.55, -2.08), (out - 0.15, -2.08 + 0.02 * k), (out, -1.6), (out, -0.85), (out - 0.25, -0.25 - 0.1 * (1 - k)),
                   (1.70, -0.15), (1.55, -1.0)]
            rings.append([(st(s), sg * y, z) for y, z in pts])
        b.loft(rings)
    # wing-to-body fairing on the top, the SATCOM dome, blade antennas, LAIRCM turrets
    rings = []
    for s, w, h in ((9.2, 0.3, 2.20), (10.2, 1.2, 2.45), (12.5, 1.35, 2.62), (15.0, 1.30, 2.62), (16.8, 1.0, 2.45), (18.2, 0.3, 2.20)):
        rings.append([(st(s), w * math.cos(math.pi * i / 11), 2.05 + (h - 2.05) * math.sin(math.pi * i / 11)) for i in range(12)])
    b.loft(rings)
    ball_z(b, (st(8.0), 0.0, 2.15), 0.55, seg=12, rings_=6)
    for s, z in ((5.6, 2.18), (19.0, 2.18)):
        b.box((st(s), 0, z + 0.18), (0.35, 0.05, 0.36), PAINT_METAL)
    b.box((st(6.5), 0, -2.30), (0.35, 0.05, 0.30), PAINT_METAL)
    for s, y, z in ((18.0, 0.9, 2.05), (18.0, -0.9, 2.05), (2.9, 1.55, -1.55), (2.9, -1.55, -1.55)):
        ball_z(b, (st(s), y, z), 0.24, seg=10, rings_=6)
    # in-flight refuelling receptacle fairing on the spine behind the flight deck
    b.box((st(4.6), 0, 2.22), (0.9, 0.55, 0.12))
    # the nose-gear doors' bulge and the ramp hinge fairings
    b.box((st(4.0), 0, -2.18), (2.2, 0.95, 0.12))
    # sensor turrets: the AN/AAQ-38 ball under the left forward fuselage and the second one ahead of the left sponson
    b.group = G_SENSOR
    for s, y, z in ((3.7, 0.95, -2.02), (9.7, 2.10, -1.95)):
        b.cyl((st(s), y, z + 0.15), (st(s), y, z - 0.18), 0.30, seg=10)
        ball_y(b, (st(s), y, z - 0.42), 0.40, seg=12, rings_=7)
        b.cyl((st(s - 0.30), y + 0.08, z - 0.48), (st(s - 0.42), y + 0.10, z - 0.52), 0.17, seg=10, paint=PAINT_GLASS)
    b.group = G_FUSE
    # gun mounts on the left side: the 30 mm's ball fairing, the 105's armoured port and recoil sleeve
    b.group = G_MOUNT
    s30, y30, z30 = G30
    # the pivot is 1.4 m outside the skin at this scale: a faired blister carries the ball (rounded ends)
    out30 = y30 - 0.38
    rings = []
    for ds, k in ((-0.85, 0.0), (-0.75, 0.5), (-0.55, 0.85), (-0.3, 1.0), (0.35, 1.0), (0.65, 0.8), (0.85, 0.4), (0.95, 0.0)):
        w = 1.9 + (out30 - 1.9) * k
        hz = 0.25 + 0.42 * k
        pts = [(1.85, z30 - 0.75), (w - 0.12, z30 - hz), (w, z30 - hz + 0.1), (w, z30 + hz - 0.1), (w - 0.12, z30 + hz),
               (1.85, z30 + 0.75)]
        rings.append([(st(s30 + ds), y, z) for y, z in pts])
    b.loft(rings)
    b.cyl((st(s30), out30 - 0.02, z30), (st(s30), out30 + 0.04, z30), 0.56, 0.50, seg=14, paint=PAINT_BLACK)
    b.box((st(S105), 2.02, Z105), (1.6, 0.20, 1.5))
    b.cyl((st(S105), 2.0, Z105), (st(S105), 2.95, Z105), 0.40, 0.34, seg=12, paint=PAINT_METAL)
    b.group = G_FUSE
    # formation / position lights
    for sg in (1, -1):
        b.box((st(3.2), sg * 1.98, 1.30), (0.12, 0.04, 0.06), PAINT_LIGHT)


def gun105(b):
    """The M102 barrel, out of the left side behind the sponson (on BARREL01): barrel, bore evacuator, muzzle brake."""
    y0 = 2.9
    b.cyl((st(S105), y0, Z105), (st(S105), Y105_MUZZLE - 0.42, Z105), 0.15, 0.13, seg=12, paint=PAINT_METAL)
    b.cyl((st(S105), 3.8, Z105), (st(S105), 4.3, Z105), 0.20, 0.20, seg=12, paint=PAINT_METAL)
    b.cyl((st(S105), Y105_MUZZLE - 0.42, Z105), (st(S105), Y105_MUZZLE, Z105), 0.21, 0.21, seg=12, paint=PAINT_METAL)
    b.cyl((st(S105), Y105_MUZZLE - 0.01, Z105), (st(S105), Y105_MUZZLE + 0.01, Z105), 0.10, 0.10, seg=10, paint=PAINT_BLACK)


def gun30(b, hc):
    """The GAU-23/A on its ball mount: everything here pitches with TURRETEL01 (the pivot is the ball's centre)."""
    s, y, z = G30
    ball_y(b, (st(s), y, z), 0.56, seg=14, rings_=8)
    b.box((st(s), y + 0.55, z + 0.10), (0.48, 0.55, 0.42))                    # cradle / feed chute housing
    b.cyl((st(s), y + 0.5, z), (st(s), Y30_MUZZLE - 0.32, z), 0.10, 0.085, seg=10, paint=PAINT_METAL)
    b.cyl((st(s), y + 0.75, z), (st(s), y + 1.60, z), 0.16, 0.16, seg=10, paint=PAINT_METAL)   # barrel jacket
    b.cyl((st(s), Y30_MUZZLE - 0.32, z), (st(s), Y30_MUZZLE, z), 0.15, 0.15, seg=10, paint=PAINT_METAL)
    hc.cyl((st(s), y + 1.80, z), (st(s), y + 2.30, z), 0.125, 0.115, seg=10)


# ============================================================================================ wings, engines, tail
def wing_le(ay):
    return 10.6 + 0.04 * max(0.0, ay - 5.2)


def wing_te(ay):
    return 15.48 - 0.106 * max(0.0, ay - 5.2)


def wing_sec(sg, ay):
    le, te = wing_le(ay), wing_te(ay)
    c = te - le
    t = c * (0.17 - 0.05 * min(1.0, ay / TIP_Y))
    return (le, c, t, (0, sg * ay, WING_Z + ay * DIHEDRAL), (0, 0, 1))


def wing_z(ay):
    return WING_Z + ay * DIHEDRAL


def wings(b, hc):
    b.group = G_WING_C
    surface(b, [wing_sec(-1, 7.6), wing_sec(-1, 5.2), wing_sec(-1, 2.15), wing_sec(1, 0.0), wing_sec(1, 2.15),
                wing_sec(1, 5.2), wing_sec(1, 7.6)])
    for sg, g, gh in ((1, G_WING_L, G_HC_TIP_L), (-1, G_WING_R, G_HC_TIP_R)):
        b.group = g
        surface(b, [wing_sec(sg, 7.6), wing_sec(sg, 10.2), wing_sec(sg, 14.0), wing_sec(sg, 17.3)])
        hc.group = gh
        # team-colour wingtip: the outer 15 % of the span, a rounded tip cap
        surface(hc, [wing_sec(sg, 17.3), wing_sec(sg, 19.6), (wing_le(20.15) + 0.08, wing_te(20.15) - wing_le(20.15) - 0.2,
                                                             0.12, (0, sg * 20.15, wing_z(20.15)), (0, 0, 1))])
    b.group = 0
    hc.group = 0


def nacelles(b):
    for k, y in enumerate(ENGINES):
        b.group = G_NAC[k]
        zc = wing_z(abs(y)) - 0.28
        te = wing_te(abs(y))
        secs = [(7.45, 0.50, 0.46, 0.50), (7.9, 0.60, 0.56, 0.72), (9.0, 0.64, 0.62, 0.90), (10.6, 0.66, 0.66, 0.92),
                (12.4, 0.64, 0.66, 0.82), (te - 0.3, 0.52, 0.58, 0.58), (te + 1.3, 0.30, 0.40, 0.22), (te + 2.0, 0.10, 0.20, 0.0)]
        b.loft([sring(s, w, zc + zt, zc - zb, zc, n=14, et=2.2, eb=2.6, yc=y) for s, w, zt, zb in secs])
        # oil cooler scoop under the cowling
        b.box((st(8.6), y, zc - 0.95), (0.7, 0.42, 0.18), PAINT_BLACK)
        # exhaust stub on the inboard top of the nacelle
        sgi = -1 if y > 0 else 1
        b.cyl((st(12.0), y + sgi * 0.35, zc + 0.55), (st(12.9), y + sgi * 0.38, zc + 0.62), 0.16, 0.18, seg=8, paint=PAINT_METAL)
    b.group = 0


def props(b):
    """Six scimitar blades and a spinner per engine (static: the files have no propeller bones)."""
    for k, y in enumerate(ENGINES):
        b.group = G_PROP[k]
        zc = wing_z(abs(y)) - 0.28
        revolve(b, PROP_S - 0.85, y, zc, [(0.0, 0.0), (0.18, 0.20), (0.45, 0.36), (0.75, 0.46), (0.95, 0.50)], seg=12)
        for j in range(6):
            a = math.radians(15 + 60 * j + (8 if y < 0 else 0))
            d = Vector((0, math.cos(a), math.sin(a)))
            t = Vector((0, -math.sin(a), math.cos(a)))
            x = Vector((1, 0, 0))
            hub = Vector((st(PROP_S), y, zc))
            rings = []
            for r, chord, th, beta in ((0.42, 0.36, 0.11, 58), (0.9, 0.44, 0.09, 42), (1.45, 0.38, 0.06, 30), (2.05, 0.20, 0.035, 22)):
                sweep = -0.32 * ((r - 0.42) / 1.63) ** 2
                c = hub + d * r + t * sweep
                cv = (t * math.cos(math.radians(beta)) + x * math.sin(math.radians(beta))).normalized()
                nv = d.cross(cv).normalized()
                rings.append([tuple(c + cv * chord / 2), tuple(c + nv * th / 2), tuple(c - cv * chord / 2), tuple(c - nv * th / 2)])
            b.loft(rings, PAINT_BLACK)
    b.group = 0


def fin_le(z):
    return 21.7 + (z - 1.9) * 0.62


def fin_te(z):
    return 29.2 - (z - 1.9) * 0.12


def fin_sec(z):
    c = fin_te(z) - fin_le(z)
    return (fin_le(z), c, max(0.14, 0.12 * c), (0, 0, z), (0, 1, 0))


FIN_TOP = 8.6
STAB_Z = 1.45


def stab_sec(sg, ay):
    le = 24.4 + (ay - 0.4) * 0.27
    te = 28.7 - (ay - 0.4) * 0.03
    return (le, te - le, 0.11 * (te - le), (0, sg * ay, STAB_Z), (0, 0, 1))


def tail(b, hc):
    b.group = G_FIN
    surface(b, [fin_sec(1.6), fin_sec(3.5), fin_sec(6.4)])
    # dorsal fillet
    b.loft([[(st(19.0), -0.12, 2.12), (st(22.4), -0.12, 2.12), (st(22.4), -0.12, 3.0)],
            [(st(19.0), 0.12, 2.12), (st(22.4), 0.12, 2.12), (st(22.4), 0.12, 3.0)]])
    b.group = G_STAB
    surface(b, [stab_sec(-1, 6.6), stab_sec(-1, 3.0), stab_sec(-1, 0.4), stab_sec(1, 0.4), stab_sec(1, 3.0), stab_sec(1, 6.6)])
    hc.group = G_HC_FIN
    surface(hc, [fin_sec(6.4), fin_sec(8.2), (fin_le(FIN_TOP) + 0.1, fin_te(FIN_TOP) - fin_le(FIN_TOP) - 0.2, 0.14,
                                              (0, 0, FIN_TOP), (0, 1, 0))])
    for sg, g in ((1, G_HC_STAB_L), (-1, G_HC_STAB_R)):
        hc.group = g
        surface(hc, [stab_sec(sg, 6.6), stab_sec(sg, 7.75), (stab_sec(sg, 8.0)[0] + 0.1, stab_sec(sg, 8.0)[1] - 0.2,
                                                              0.12, (0, sg * 8.0, STAB_Z), (0, 0, 1))])
    b.group = 0
    hc.group = 0


def nose_band(hc):
    """Team colour: a band round the fuselage behind the radome joint (2 cm proud)."""
    hc.group = G_HC_NOSE
    rings = []
    for s in (1.95, 2.25, 2.55):
        w, zt, zb, zw = fsec(s)
        rings.append(sring(s, w + 0.025, zt + 0.025, zb - 0.025, zw))
    hc.loft(rings, cap_start=False, cap_end=False)
    hc.group = 0


def stores(b):
    """External fuel tanks between the engines; a BRU-61 with four GBU-39 under each outer wing."""
    for sg, gt, gs in ((1, G_TANK_L, G_SDB_L), (-1, G_TANK_R, G_SDB_R)):
        b.group = gt
        y = sg * 7.7
        zt = wing_z(7.7) - 1.15
        STORES[gt] = (8.4, 7.2, "tank")
        revolve(b, 8.4, y, zt, [(0.0, 0.0), (0.25, 0.24), (0.8, 0.46), (1.8, 0.56), (5.2, 0.56), (6.4, 0.42), (7.2, 0.0)], seg=12)
        b.box((st(11.8), y, zt + 0.72), (3.6, 0.16, 0.5))
        b.group = gs
        y = sg * 14.0
        zp = wing_z(14.0) - 0.30
        b.box((st(12.2), y, zp - 0.25), (2.0, 0.18, 0.5))                     # pylon
        b.box((st(12.2), y, zp - 0.62), (2.4, 0.42, 0.25), PAINT_METAL)       # BRU-61 carriage
        STORES[gs] = (10.6, 1.8, "sdb")
        for dy, dz in ((-0.15, -0.88), (0.15, -0.88), (-0.15, -1.16), (0.15, -1.16)):
            revolve(b, 10.6, y + dy, zp + dz, [(0.0, 0.0), (0.12, 0.08), (0.3, 0.095), (1.7, 0.095), (1.8, 0.05)], seg=6)
    b.group = 0


# ============================================================================================ effects
def flash(name, s, y0, z, length, width):
    """Muzzle flash: crossed quads (both windings) out of a muzzle to +y, EA's flash texture by name only."""
    b = Builder(name)
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for a in (0, 90):
        cx, cz = math.cos(math.radians(a)) * width, math.sin(math.radians(a)) * width
        q = [(st(s) - cx, y0, z - cz), (st(s) - cx, y0 + length, z - cz), (st(s) + cx, y0 + length, z + cz),
             (st(s) + cx, y0, z + cz)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


def anim_chunk(model, pivots, frames=31, rate=30):
    """Our own <model>.<model> animation (EA's name and length: the INI plays it ONCE / ONCE_BACKWARDS): constant
    translation channels that carry the effect bones to our airframe, nothing turns."""
    pv = w3dwrite.world_pivots([dict(p) for p in pivots])
    idx = {p["name"].upper(): i for i, p in enumerate(pv)}
    tip_s = wing_te(TIP_Y) - 0.3
    targets = {
        "WINGTIP01": (tip_s, TIP_Y, wing_z(TIP_Y)),
        "WINGTIP02": (tip_s, -TIP_Y, wing_z(TIP_Y)),
        "SMOKE01": (13.6, 10.2, wing_z(10.2) + 0.25),
        # the transit afterburner trail: from the tail cone (EA's bones are 19 units behind it at this scale)
        "ENGINE01": (29.9, 0.35, 1.66),
        "ENGINE02": (29.9, -0.35, 1.66),
    }
    body = w3dwrite._chunk(0x201, struct.pack("<I", 0x40001) + w3dwrite._name(model, 16) + w3dwrite._name(model, 16)
                           + struct.pack("<II", frames, rate))
    for name, (s, y, z) in targets.items():
        if name not in idx:
            continue
        p = pv[idx[name]]
        target = (X_N - s * S, y * S, Z_AX + z * S)
        q = p["wq"]
        inv = (-q[0], -q[1], -q[2], q[3])
        d = w3dwrite._qrot(inv, tuple(target[i] - p["wt"][i] for i in range(3)))
        for ct in range(3):
            data = struct.pack("<6H", 0, frames - 1, 1, ct, idx[name], 0) + struct.pack(f"<{frames}f", *([d[ct]] * frames))
            body += w3dwrite._chunk(0x202, data)
    return w3dwrite._chunk(0x200, body, True)


def add_animation(path, model, pivots):
    """Inserts the animation chunk after the hierarchy (where EA's file has it)."""
    data = open(path, "rb").read()
    cid, size = struct.unpack_from("<II", data, 0)
    assert cid == 0x100
    end = 8 + (size & 0x7FFFFFFF)
    with open(path, "wb") as f:
        f.write(data[:end] + anim_chunk(model, pivots) + data[end:])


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
    out_prev = os.path.join(args.out, "preview-ac130")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    wi = Builder("WINGS")
    hc = Builder("HOUSECOLOR02")
    wings(wi, hc)
    nacelles(wi)
    tail(wi, hc)
    stores(wi)
    nose_band(hc)
    pr = Builder("PROPS")
    props(pr)
    g105 = Builder("BARREL01")
    gun105(g105)
    g30 = Builder("GUN30")
    hcg = Builder("HCGUN")
    gun30(g30, hcg)
    hc105 = Builder("HOUSECOLOR01")
    hc105.cyl((st(S105), Y105_MUZZLE - 0.80, Z105), (st(S105), Y105_MUZZLE - 0.45, Z105), 0.165, 0.155, seg=12)
    # bake order = ac130_paint's OBJ_* ids
    body = [b.to_object(M, cleanup=False) for b in (fu, wi, pr, g105, g30, hc, hc105, hcg)]
    by = {o.name: o for o in body}
    flashes = {
        "105": [("MUZZLEFX01", flash("FX105A", S105, Y105_MUZZLE, Z105, 3.4 * FX, 0.95 * FX).to_object(M, cleanup=False)),
                ("MUZZLEFX02", flash("FX105B", S105, Y105_MUZZLE, Z105, 3.0 * FX, 0.80 * FX).to_object(M, cleanup=False))],
        "30": [("MUZZLEFX01", flash("FX30A", G30[0], Y30_MUZZLE, G30[2], 2.2 * FX, 0.55 * FX).to_object(M, cleanup=False)),
               ("MUZZLEFX02", flash("FX30B", G30[0], Y30_MUZZLE, G30[2], 1.9 * FX, 0.48 * FX).to_object(M, cleanup=False))],
    }

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=Z_AX - 3.1 * S, zmax=Z_AX + 10.2 * S)
    geo = dict(S=S, pivot=[X_N, 0.0, Z_AX], G=-3.0, stores={str(k): v for k, v in STORES.items()},
               engines=list(ENGINES), prop_s=PROP_S, prop_r=PROP_R, wing_z=WING_Z, dihedral=DIHEDRAL, tip_y=TIP_Y,
               g30=list(G30), s105=S105, z105=Z105, y105=Y105_MUZZLE, y30=Y30_MUZZLE, fin_top=FIN_TOP)
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_PROP[3], G_NAC[3], G_TANK_L, G_SDB_R], hulk=[G_WING_L, G_WING_R, G_NAC[1], G_NAC[2], G_SENSOR])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_AC130": "new", "RM_AC130_D": "damaged", "RM_AC130_D1": "hulk", "RM_AC130HC": "hc",
                "RM_AC130HC_D": "hc_damaged"}
    for name, var in variants.items():
        img = ac130_paint.paint(maps, geo, var)[0]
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

    def mesh(o, name, bone, kind, tex):
        return dict(rmlib.mesh_data(o), name=name, bone=bone, kind=kind, texture=tex + ".tga")

    def write(fname, meshes, anim=False):
        meshes = [q for q in meshes if q["tris"]]
        path = os.path.join(out_w3d, fname.lower() + ".w3d")
        n = w3dwrite.write(path, fname, orig[fname].pivots, meshes)
        if anim:
            add_animation(path, fname, orig[fname].pivots)
        return fname.lower(), n

    def flying(fname, tex, hc_tex, drop=()):
        drop = set(drop)
        m = [mesh(part("FUSELAGE", drop=drop), "CHASIS02", "CHASIS02", "body", tex),
             mesh(part("WINGS", drop=drop), "WINGS", "CHASIS02", "body", tex),
             mesh(part("PROPS", drop=drop), "PROPS", "CHASIS02", "body", tex),
             mesh(part("BARREL01"), "BARREL01", "BARREL01", "body", tex),
             mesh(part("HOUSECOLOR02", drop=drop), "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", hc_tex),
             mesh(part("HOUSECOLOR01"), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_tex)]
        for fn, f in flashes["105"]:
            m.append(mesh(f, fn, fn, "fx", "EXTnkMzl01"))
        if fname == "AVSGUNSHIP":
            # review copy (preview dir, never packed): the gunship with its 30 mm in place, as the game draws them
            gun = [mesh(by["GUN30"], "GUN", "CHASIS02", "body", tex), mesh(by["HCGUN"], "HOUSECOLOR03", "CHASIS02", "housecolor", hc_tex)]
            w3dwrite.write(os.path.join(out_prev, "avsgunship_full.w3d"), fname, orig[fname].pivots,
                           [q for q in m if not q["name"].startswith("MUZZLEFX")] + gun)
        return write(fname, m, anim=True)

    report = [
        flying("AVSGUNSHIP", "RM_AC130", "RM_AC130HC"),
        # DAMAGED / REALLYDAMAGED: scorched, the right outboard propeller shot away, the left tank and the right
        # bomb rack gone, the right stabiliser tip missing
        flying("AVSGUNSHIP_D", "RM_AC130_D", "RM_AC130HC_D", drop={G_PROP[3], G_TANK_L, G_SDB_R, G_HC_STAB_R}),
    ]
    # the hulk (RUBBLE, SpectreHulk): EA's hulk loses its outer wings and guns; ours too: the outer wings with their
    # nacelles and tips, every propeller, the stores and the guns are gone, the sensor balls torn off; burnt out
    hulk_drop = {G_WING_L, G_WING_R, G_NAC[0], G_NAC[3], G_TANK_L, G_TANK_R, G_SDB_L, G_SDB_R, G_SENSOR,
                 G_HC_TIP_L, G_HC_TIP_R, G_HC_STAB_R}
    report.append(write("AVSGUNSHIP_D1", [
        mesh(part("FUSELAGE", drop=hulk_drop), "CHASIS02", "CHASIS02", "body", "RM_AC130_D1"),
        mesh(part("WINGS", drop=hulk_drop), "WINGS", "CHASIS02", "body", "RM_AC130_D1"),
        mesh(part("HOUSECOLOR02", drop=hulk_drop), "HOUSECOLOR02", "HOUSECOLOR02", "housecolor", "RM_AC130HC_D")]))
    # the 30 mm gun (in gunship model space): the pitching part on TURRETEL01, its flashes on the MUZZLEFX bones
    gm = [mesh(by["GUN30"], "GUN", "TURRETEL01", "body", "RM_AC130"),
          mesh(by["HCGUN"], "HOUSECOLOR01", "TURRETEL01", "housecolor", "RM_AC130HC")]
    for fn, f in flashes["30"]:
        gm.append(mesh(f, fn, fn, "fx", "EXTnkMzl01"))
    report.append(write("AVSGUNSHIP_GUN", gm))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-ac130.txt"), "w") as f:
        f.write(f"AC-130J Ghostrider for the Spectre gunship: {S} game units per metre\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "ac130.blend"))


main()
