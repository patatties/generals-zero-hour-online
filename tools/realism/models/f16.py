"""F-16C Fighting Falcon (Block 50/52) for the realism mod: replaces the look of the USA Stealth fighter (the
F-117-like AVStealth). Until the jet swap it stood on the Aurora bomber; the F-35A took that place.

    blender -b --factory-startup --python f16.py -- --orig <dir with avstealth*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avstealth.w3d (AmericaJetStealthFighter and the AirF_ / CINE_ / Lazr_ / SupW_ copies),
avstealth_d.w3d (REALLYDAMAGED), avstealth_d1.w3d (RUBBLE and AmericaJetStealthFighterHulk), the textures
<out>/Art/Textures/RM_F16*.dds, <out>/build-report-f16.txt and previews plus the scene in <out>/preview-f16.
AVStealth_D2..D4 are in the archive but no INI or OCL uses them; AVStealth_M is the missile (WeaponObjects.ini): both
stay EA's. The W3D files keep the original names and bones (read from --orig at build time and written back
unchanged), so the contrails (WINGTIP01/02), afterburner sub-objects (BURNERFX03/04), lens flares (ENGINE01/02),
damage smoke (SMOKE01/02), the missile launch points (WEAPONA01/02) and the team colour (HOUSECOLOR01) work as before.
Visual only: no INI changes.

Built in metres (x forward, origin at the nose tip so the airframe runs to x = -15.0; y left; z up from the
engine axis) and scaled by S game units per metre:
    length 15.0 m with the pitot, span 9.96 m over the wingtip AIM-9s, 2.6 m from the axis to the fin tip.
S = 2.8 (the realism scale curve, anchored on this jet): 42 game units long, 27.9 wide, against the F-117's 38.9 x
24.8. The jet is centred on the F-117 (nose at x = 21.0, nozzle at -21.0); the contrail bones (x = -13, y = +-11) then
sit just behind the wing's trailing edge, 1 m inboard of the tips. The engine axis is at z = 3.0, so the intake's
lip is about at the original's lowest point (z = 0).
Load-out (the Stealth fighter fires missiles from WEAPONA01/02, under the wing roots at x = 2.3, y = +-4): four
AGM-65 Mavericks on LAU-117 rails on stations 3, 4, 6, 7 (the inner pair next to the launch bones), AIM-120 on 2 and
8, AIM-9 on the wingtips, a 300 gal centre-line tank, the Sniper targeting pod and the HTS pod on the intake cheeks.
The style ("style 2", models/style.py, as the F-22, F-35 and A-10): a little chunkier than real (thicker wings and
tail), USAF two-tone grey with soft blotches, bold panel lines, big decals (our emblem, tail code, a red / white
checked fin flash, NO STEP, rescue arrow), team colour on the outer wing panels, fin cap, stabiliser tips and a
spine panel.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import f16_paint  # noqa: E402
from rmlib import Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, PAINT_LIGHT  # noqa: E402
import w3d  # noqa: E402
import dds  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 2.8             # game units per metre
X_NOSE = 21.0       # game x of the pitot tip (centred on the F-117: its nose is at 19.4, its tail at -19.4)
Z_AXIS = 3.0        # game z of the engine axis (the intake lip near the F-117's lowest point, z = 0)
M = Matrix.Translation((X_NOSE, 0.0, Z_AXIS)) @ Matrix.Scale(S, 4)
NAMES = ("AVSTEALTH", "AVSTEALTH_D", "AVSTEALTH_D1")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}

# face groups (variants drop some of them)
G_WING_L, G_WING_R, G_STAB_L, G_STAB_R, G_FIN, G_VENTRAL, G_CANOPY = 1, 2, 3, 4, 5, 6, 7
G_AIM9_L, G_AIM9_R, G_AIM120_L, G_AIM120_R = 10, 11, 12, 13
G_AGM_3, G_AGM_7, G_AGM_4, G_AGM_6, G_TANK, G_SNIPER, G_HTS = 14, 15, 16, 17, 18, 19, 20
G_PYLON_L, G_PYLON_R = 31, 32
G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN, G_HC_STAB_L, G_HC_STAB_R, G_HC_SPINE = 40, 41, 42, 43, 44, 45
STORES = {}         # group -> (nose station, length, kind): the paint needs them


def st(s):
    """Station (metres aft of the pitot tip) to x."""
    return -s


# ============================================================================================ primitives
def sring(s, w, zt, zb, zw, n=28, et=2.3, eb=2.9):
    """Fuselage cross-section at station s: half-width w at height zw, top zt, bottom zb; superellipse halves
    (the bottom flatter). Starts at the bottom centre and runs up the left (+y) side."""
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


XC = (0.0, 0.025, 0.08, 0.18, 0.32, 0.5, 0.68, 0.84, 1.0)


def airfoil(le_s, chord, t, origin, thick):
    """Closed airfoil ring: leading edge at station le_s, chord aft, max thickness t (metres) along the unit
    vector thick, placed at origin (only its y, z are used)."""
    tc = t / chord
    up = [(xc, naca(tc, xc) * chord) for xc in XC]
    lo = [(xc, -naca(tc, xc) * chord) for xc in XC[-2:0:-1]]
    ox, oy, oz = origin
    return [(st(le_s + xc * chord), oy + thick[1] * d, oz + thick[2] * d) for xc, d in up + lo]


def surface(b, secs, paint=PAINT_BODY):
    """secs: list of (le station, chord, thickness, origin (x, y, z), thickness direction)."""
    b.loft([airfoil(*s_) for s_ in secs], paint)


def revolve(b, nose_s, y, z, profile, seg=14, paint=PAINT_BODY, phase=0.0):
    """Body of revolution along -x: profile [(metres aft of the nose, radius)]."""
    rings = []
    for off, r in profile:
        rings.append([(st(nose_s + off), y + r * math.cos(phase + 2 * math.pi * i / seg),
                       z + r * math.sin(phase + 2 * math.pi * i / seg)) for i in range(seg)])
    b.loft(rings, paint)


def plate(b, pts, t, paint=PAINT_BODY):
    """Flat quad (or polygon) given thickness t along its normal (fins)."""
    p = [Vector(v) for v in pts]
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized() * (t / 2)
    b.loft([[tuple(v - n) for v in p], [tuple(v + n) for v in p]], paint)


def fins_x(b, s0, s1, s2, y, z, r_root, span, t=0.012, ang0=45.0, paint=PAINT_BODY):
    """Four cruciform fins: root from station s0 to s2, tip from s1 to s2, standing out 'span' past r_root."""
    for k in range(4):
        a = math.radians(ang0 + 90 * k)
        d = Vector((0, math.cos(a), math.sin(a)))
        c = Vector((0, y, z))
        r0, r1 = c + d * r_root, c + d * (r_root + span)
        plate(b, [(st(s0), r0.y, r0.z), (st(s2), r0.y, r0.z), (st(s2), r1.y, r1.z), (st(s1), r1.y, r1.z)], t, paint)


def wing_le(y):
    return 6.19 + 0.839 * abs(y)      # 40 degree leading edge sweep; the trailing edge is straight at 11.22


WING_TE = 11.22


def wing_bottom(y):
    c = WING_TE - wing_le(y)
    return 0.05 - 0.5 * min(0.19, 0.05 * c)


def closed_loft(b, rings, paint=PAINT_BODY, start=None, end=None):
    """b.loft with both ends capped (a closed shell, so the stencil shadow has no open edge), the end faces in their
    own paint (None = the loft's): an intake mouth or a nozzle exit closed by a dark face."""
    vr = b.loft(rings, paint, cap_start=True, cap_end=True)
    for ring, p in ((vr[0], start), (vr[-1], end)):
        if p is None:
            continue
        ids = {v for v in ring if v.is_valid}
        for f in {f for v in ids for f in v.link_faces}:
            if all(v in ids for v in f.verts):
                f[b.paint] = float(p)
    return vr


def nozzle(b, profile_out, profile_in, z=0.0, seg=24, paint=PAINT_METAL, phase=0.0):
    """Closed nozzle shell: the outside (station, radius) front to back, then the inside back to front, joined into
    one closed ring of faces (no open edge); a dark disc closes the inside at its front."""
    def ring(s, r):
        return [(st(s), r * math.cos(phase + 2 * math.pi * i / seg), z + r * math.sin(phase + 2 * math.pi * i / seg))
                for i in range(seg)]
    rings = [ring(s, r) for s, r in profile_out] + [ring(s, r) for s, r in profile_in]
    b.loft(rings + [rings[0]], paint, cap_start=False, cap_end=False)
    s0, r0 = profile_in[-1]
    b.cyl((st(s0 - 0.04), 0, z), (st(s0 + 0.02), 0, z), r0 + 0.005, seg=seg, paint=PAINT_BLACK, phase=phase)


# ============================================================================================ airframe
FUSE = [  # station, half-width, top, bottom, height of the widest point
    (0.45, 0.025, 0.13, 0.07, 0.10), (0.75, 0.17, 0.27, -0.06, 0.09), (1.2, 0.30, 0.38, -0.18, 0.09),
    (1.8, 0.40, 0.48, -0.30, 0.08), (2.4, 0.47, 0.56, -0.38, 0.08), (3.0, 0.52, 0.62, -0.44, 0.08),
    (3.8, 0.55, 0.65, -0.47, 0.08), (4.6, 0.58, 0.66, -0.49, 0.08), (5.6, 0.62, 0.66, -0.51, 0.07),
    (6.6, 0.67, 0.67, -0.53, 0.07), (7.6, 0.72, 0.68, -0.56, 0.06), (8.8, 0.75, 0.63, -0.60, 0.06),
    (10.0, 0.74, 0.58, -0.62, 0.05), (11.2, 0.72, 0.53, -0.62, 0.04), (12.4, 0.69, 0.49, -0.61, 0.02),
    (13.4, 0.65, 0.46, -0.58, 0.0), (14.2, 0.61, 0.45, -0.55, -0.05),
]
NOZZLE_Z = -0.05


def fuselage(b):
    b.loft([sring(*r) for r in FUSE], cap_start=True, cap_end=True)
    # pitot and the two angle-of-attack probes
    b.cyl((st(0.0), 0, 0.10), (st(0.5), 0, 0.10), 0.018, 0.03, seg=6, paint=PAINT_METAL)
    for s_ in (1, -1):
        b.cyl((st(1.9), s_ * 0.40, 0.22), (st(2.05), s_ * 0.52, 0.22), 0.012, seg=5, paint=PAINT_METAL)
    # IFF "bird slicer" blades in front of the windscreen
    for dy in (-0.10, 0.10):
        b.box((st(2.55), dy, 0.62), (0.06, 0.012, 0.10), PAINT_METAL)
    # strakes (leading edge root extensions), flush into the wing root
    for s_ in (1, -1):
        secs = [(3.70, WING_TE - 3.70, 0.10, (0, s_ * 0.50, 0.06), (0, 0, 1)),
                (4.55, WING_TE - 4.55, 0.12, (0, s_ * 0.80, 0.06), (0, 0, 1)),
                (5.35, WING_TE - 5.35, 0.14, (0, s_ * 0.95, 0.06), (0, 0, 1)),
                (6.20, WING_TE - 6.20, 0.15, (0, s_ * 1.08, 0.06), (0, 0, 1)),
                (wing_le(1.22), WING_TE - wing_le(1.22), 0.16, (0, s_ * 1.22, 0.05), (0, 0, 1))]
        surface(b, secs)
    # intake under the forward fuselage: the mouth leans back (lower lip forward), lip, dark duct
    def iring(s, w, zt, zb, lean=0.0, n=20):
        pts = []
        for i in range(n):
            a = -math.pi / 2 + 2 * math.pi * i / n
            ca, sa = math.cos(a), math.sin(a)
            y = w * math.copysign(abs(ca) ** 0.55, ca)
            z = (zt + zb) / 2 + (zt - zb) / 2 * math.copysign(abs(sa) ** 0.55, sa)
            pts.append((st(s + lean * (z - zb) / (zt - zb)), y, z))
        return pts
    rings = [iring(4.75, 0.44, -0.48, -1.27, 0.30), iring(4.45, 0.52, -0.40, -1.36, 0.30),
             iring(5.5, 0.55, -0.40, -1.37), iring(7.0, 0.58, -0.42, -1.30), iring(8.5, 0.60, -0.44, -1.13),
             iring(10.0, 0.62, -0.48, -0.82), iring(11.0, 0.58, -0.50, -0.64)]
    closed_loft(b, rings, start=PAINT_BLACK)               # the mouth: a dark face (closed, for the shadow)
    closed_loft(b, [iring(4.95, 0.43, -0.49, -1.26, 0.30), iring(4.80, 0.44, -0.48, -1.27, 0.30)], PAINT_BLACK)
    # splitter plate / diverter between intake and fuselage
    b.box((st(5.1), 0, -0.44), (1.2, 0.50, 0.05), PAINT_METAL)
    # dorsal fairing behind the canopy
    def dring(s, w, zt, zs=0.56, n=14):
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.loft([dring(6.25, 0.33, 1.10), dring(7.0, 0.34, 0.93), dring(7.9, 0.36, 0.76), dring(8.8, 0.38, 0.64, 0.55)])
    # tail booms beside the nozzle (the stabiliser pivots and speed brakes)
    for s_ in (1, -1):
        b.prism_y([(st(11.6), -0.25), (st(12.4), NOZZLE_Z - 0.16), (st(14.55), NOZZLE_Z - 0.10),
                   (st(14.55), NOZZLE_Z + 0.10), (st(12.2), 0.20), (st(11.6), 0.08)],
                  *sorted((s_ * 0.62, s_ * 1.02)))
    # nozzle: convergent-divergent petals and the dark inside
    nozzle(b, [(14.15, 0.61), (14.45, 0.60), (15.0, 0.53)], [(15.0, 0.505), (14.6, 0.42)], z=NOZZLE_Z)
    # drag chute housing at the fin root, fin base fairing, antennas
    b.cyl((st(13.2), 0, 0.62), (st(14.75), 0, 0.62), 0.17, 0.15, seg=10)
    b.box((st(14.0), 0, 0.50), (1.4, 0.30, 0.16))
    b.box((st(9.3), 0, 0.58), (0.20, 0.03, 0.18), PAINT_METAL)          # UHF blade on the spine
    b.box((st(8.2), 0, -1.20), (0.25, 0.03, 0.16), PAINT_METAL)         # blade under the intake
    # navigation / formation lights
    for s_ in (1, -1):
        b.box((st(2.2), s_ * 0.44, 0.22), (0.10, 0.02, 0.05), PAINT_LIGHT)


def canopy(b):
    def cring(s, w, zt, zs=0.58, n=16):
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.group = G_CANOPY
    b.loft([cring(2.85, 0.06, 0.66), cring(3.3, 0.28, 0.98), cring(3.9, 0.38, 1.22), cring(4.6, 0.42, 1.35),
            cring(5.3, 0.41, 1.37), cring(5.9, 0.37, 1.28), cring(6.4, 0.30, 1.10)], PAINT_GLASS)
    b.group = 0
    # canopy sill rails
    for s_ in (1, -1):
        b.tube([(st(2.95), s_ * 0.14, 0.62), (st(4.0), s_ * 0.385, 0.61), (st(5.3), s_ * 0.415, 0.61),
                (st(6.4), s_ * 0.31, 0.61)], 0.02, paint=PAINT_BODY)


def wings(b):
    for s_, g in ((1, G_WING_L), (-1, G_WING_R)):
        b.group = g
        secs = []
        for y in (1.20, 2.4, 3.6, 4.0):
            c = WING_TE - wing_le(y)
            secs.append((wing_le(y), c, min(0.19, 0.05 * c), (0, s_ * y, 0.05), (0, 0, 1)))
        surface(b, secs)
    b.group = 0


def wingtips_hc(b):
    """Team colour: outer wing panels (with the launcher rail roots), the fin cap and the stabiliser tips."""
    for s_, g in ((1, G_HC_TIP_L), (-1, G_HC_TIP_R)):
        b.group = g
        secs = []
        for y in (4.0, 4.72):
            c = WING_TE - wing_le(y)
            secs.append((wing_le(y), c, 0.05 * c, (0, s_ * y, 0.05), (0, 0, 1)))
        surface(b, secs)
    b.group = G_HC_FIN
    surface(b, [fin_sec(2.15), fin_sec(2.62)])
    b.box((st(fin_le(2.62) + 0.6), 0, 2.66), (1.0, 0.09, 0.07))         # fin-tip antenna fairing
    for s_, g in ((1, G_HC_STAB_L), (-1, G_HC_STAB_R)):
        b.group = g
        surface(b, [stab_sec(s_, 2.25), stab_sec(s_, 2.79)])
    # spine panel: the top of the dorsal fairing behind the canopy, 1.5 cm proud (a closed shell)
    b.group = G_HC_SPINE
    rings = []
    for s0, w, zt, zs in ((6.55, 0.335, 1.03, 0.56), (7.0, 0.34, 0.93, 0.56), (7.45, 0.35, 0.845, 0.56),
                          (7.9, 0.36, 0.76, 0.56)):
        arc = []
        for i in range(9):
            a = math.pi / 2 + (i / 8.0 - 0.5) * 1.6
            y, z = w * math.cos(a), zs + (zt - zs) * math.sin(a)
            ny, nz = math.cos(a) / w, math.sin(a) / (zt - zs)
            k = 0.015 / math.hypot(ny, nz)
            arc.append((st(s0), y + ny * k, z + nz * k))
        inner = [(x, y * 0.97, z - 0.025) for x, y, z in arc[::-1]]
        rings.append(arc + inner)
    b.loft(rings)
    b.group = 0


def fin_le(z):
    return 10.3 + (z - 0.5) * 1.072          # 47 degree sweep


def fin_sec(z):
    t = (z - 0.5) / 2.12
    chord = 3.7 + (1.25 - 3.7) * t
    return (fin_le(z), chord, 0.25 + (0.09 - 0.25) * t, (0, 0, z), (0, 1, 0))


def stab_sec(s_, y):
    t = (y - 0.95) / 1.84
    le = 12.45 + (y - 0.95) * 0.839
    chord = 2.35 + (0.85 - 2.35) * t
    z = NOZZLE_Z - (y - 0.95) * math.tan(math.radians(10))
    return (le, chord, 0.05 * chord, (0, s_ * y, z), (0, 0, 1))


def tail(b):
    b.group = G_FIN
    surface(b, [fin_sec(0.40), fin_sec(1.2), fin_sec(2.15)])
    for s_, g in ((1, G_STAB_L), (-1, G_STAB_R)):
        b.group = g
        surface(b, [stab_sec(s_, 0.75), stab_sec(s_, 1.6), stab_sec(s_, 2.25)])
    # ventral fins, canted out 15 degrees
    b.group = G_VENTRAL
    for s_ in (1, -1):
        d = Vector((0, s_ * math.sin(math.radians(15)), -math.cos(math.radians(15))))
        n = Vector((0, math.cos(math.radians(15)), s_ * math.sin(math.radians(15))))
        r0 = Vector((0, s_ * 0.42, -0.52))
        r1 = r0 + d * 0.62
        surface(b, [(11.25, 1.35, 0.05, tuple(r0), tuple(n)), (11.75, 0.85, 0.03, tuple(r1), tuple(n))])
    b.group = 0


# ============================================================================================ stores
AIM9 = [(0.0, 0.0), (0.06, 0.045), (0.14, 0.064), (2.80, 0.064), (2.87, 0.04)]
AIM120 = [(0.0, 0.0), (0.12, 0.06), (0.32, 0.089), (3.60, 0.089), (3.65, 0.06)]
SNIPER = [(0.0, 0.0), (0.10, 0.10), (0.30, 0.152), (2.30, 0.152), (2.39, 0.10)]
HTS = [(0.0, 0.0), (0.10, 0.08), (0.25, 0.10), (1.35, 0.10), (1.42, 0.07)]


def pylon(b, s0, s1, y, z0, z1):
    """Wing pylon: a slim profile from the wing's underside (z0) down to the store (z1)."""
    ya, yb = sorted((y - 0.055, y + 0.055))
    b.prism_y([(st(s1), z1), (st(s1 - 0.15), z0), (st(s0 + 0.25), z0), (st(s0), z1 + 0.06), (st(s0 + 0.1), z1)][::-1], ya, yb)


AGM65 = [(0.0, 0.0), (0.05, 0.10), (0.16, 0.150), (0.30, 0.153), (2.40, 0.153), (2.49, 0.11)]
TANK = [(0.0, 0.02), (0.25, 0.14), (0.7, 0.26), (1.3, 0.30), (3.0, 0.30), (3.7, 0.24), (4.3, 0.10), (4.45, 0.02)]


def agm65(b, g, y, z, nose_s):
    """AGM-65 Maverick: blunt glass seeker dome, long-chord wings, small tail fins; LAU-117 rail on top."""
    b.group = g
    STORES[g] = (nose_s, 2.49, "agm65")
    revolve(b, nose_s, y, z, AGM65, seg=12)
    b.cyl((st(nose_s - 0.004), y, z), (st(nose_s + 0.10), y, z), 0.02, 0.13, seg=10, paint=PAINT_GLASS, caps=(True, True))
    fins_x(b, nose_s + 1.05, nose_s + 1.75, nose_s + 1.95, y, z, 0.153, 0.20, t=0.016)
    fins_x(b, nose_s + 2.20, nose_s + 2.32, nose_s + 2.47, y, z, 0.153, 0.10, t=0.014)
    b.box((st(nose_s + 1.25), y, z + 0.20), (1.9, 0.10, 0.08))          # LAU-117 launcher rail


def missile(b, g, profile, kind, y, z, nose_s, length, fins, canards):
    b.group = g
    STORES[g] = (nose_s, length, kind)
    revolve(b, nose_s, y, z, profile, seg=12)
    b.cyl((st(nose_s - 0.001), y, z), (st(nose_s + 0.07), y, z), 0.002, 0.045, seg=8, paint=PAINT_GLASS, caps=(True, True))
    r = profile[2][1]
    fins_x(b, nose_s + length - fins[0], nose_s + length - fins[1], nose_s + length - 0.02, y, z, r, fins[2])
    fins_x(b, nose_s + canards[0], nose_s + canards[1], nose_s + canards[2], y, z, r, canards[3])


def stores(b):
    for s_ in (1, -1):
        L = s_ > 0
        # wingtip AIM-9 on its launcher rail (the rail is part of the wing)
        b.group = G_PYLON_L if L else G_PYLON_R
        b.box((st(10.65), s_ * 4.80, 0.05), (2.2, 0.16, 0.10))
        missile(b, G_AIM9_L if L else G_AIM9_R, AIM9, "aim9", s_ * 4.93, -0.02, 9.40, 2.87, (0.45, 0.25, 0.21),
                (0.55, 0.65, 0.78, 0.12))
        # station 2/8: AIM-120 on a launcher
        y = 3.75
        b.group = G_PYLON_L if L else G_PYLON_R
        pylon(b, 9.45, 10.95, s_ * y, wing_bottom(y) + 0.02, -0.14)
        missile(b, G_AIM120_L if L else G_AIM120_R, AIM120, "aim120", s_ * y, -0.25, 8.65, 3.65, (0.42, 0.20, 0.16),
                (1.20, 1.38, 1.55, 0.13))
        # stations 3/7 and 4/6: AGM-65 on pylons with their LAU-117 rails (the inner pair next to WEAPONA01/02)
        for y, g, nose in ((2.85, G_AGM_3 if L else G_AGM_7, 8.25), (1.95, G_AGM_4 if L else G_AGM_6, 7.45)):
            b.group = G_PYLON_L if L else G_PYLON_R
            pylon(b, nose + 0.45, nose + 2.25, s_ * y, wing_bottom(y) + 0.02, -0.18)
            agm65(b, g, s_ * y, -0.44, nose)
    # centre-line 300 gal tank under the intake, on its pylon
    b.group = G_TANK
    STORES[G_TANK] = (6.6, 4.45, "tank")
    b.prism_y([(st(7.7), -1.25), (st(7.9), -1.05), (st(9.9), -0.92), (st(10.2), -1.25)][::-1], -0.05, 0.05)
    revolve(b, 6.6, 0.0, -1.52, TANK, seg=14)
    fins_x(b, 6.6 + 3.7, 6.6 + 4.0, 6.6 + 4.3, 0.0, -1.52, 0.18, 0.12, t=0.012)
    # intake cheek pods: Sniper (left, +y) and HTS (right)
    b.group = G_SNIPER
    STORES[G_SNIPER] = (4.9, 2.39, "sniper")
    b.box((st(6.0), 0.58, -0.98), (1.0, 0.10, 0.12))
    revolve(b, 4.9, 0.70, -1.10, SNIPER, seg=12)
    b.cyl((st(4.88), 0.70, -1.10), (st(5.05), 0.70, -1.10), 0.004, 0.07, seg=8, paint=PAINT_GLASS, caps=(True, True))
    b.group = G_HTS
    STORES[G_HTS] = (5.6, 1.42, "hts")
    b.box((st(6.3), -0.58, -0.98), (0.8, 0.10, 0.10))
    revolve(b, 5.6, -0.67, -1.08, HTS, seg=10)
    b.group = 0


# ============================================================================================ effects
def burner(name, roll, length, width):
    """Afterburner flame: crossed quads (both windings) behind the nozzle, EA's flash texture by name only, as
    the original's BURNERFX meshes (the INI shows them with JETAFTERBURNER)."""
    b = Builder(name)
    x0, x1 = st(14.95), st(14.95 + length)
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for a in (roll, roll + 90):
        ca, sa = math.cos(math.radians(a)) * width, math.sin(math.radians(a)) * width
        q = [(x0, -ca, NOZZLE_Z - sa), (x1, -ca, NOZZLE_Z - sa), (x1, ca, NOZZLE_Z + sa), (x0, ca, NOZZLE_Z + sa)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-f16")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    canopy(fu)
    wi = Builder("WINGS")
    wings(wi)
    tail(wi)
    sto = Builder("STORES")
    stores(sto)
    hc = Builder("HOUSECOLOR01")
    wingtips_hc(hc)
    body = [b.to_object(M, cleanup=False) for b in (fu, wi, sto, hc)]
    flames = [burner("BURNERFX03", 0, 2.6, 0.55).to_object(M, cleanup=False),
              burner("BURNERFX04", 45, 2.2, 0.48).to_object(M, cleanup=False)]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-4.0, zmax=9.0)
    geo = dict(S=S, pivot=[X_NOSE, 0.0, Z_AXIS], G=-4.2, stores={str(k): v for k, v in STORES.items()},
               wing_te=WING_TE, nozzle_z=NOZZLE_Z)
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engine
    eng = [-13.8, 0.0, NOZZLE_Z]
    geo["hits"] = dict(damaged=[G_STAB_R, G_AGM_3, G_AIM120_R, eng + [2.2]],
                       hulk=[G_WING_R, G_CANOPY, G_HC_FIN, G_STAB_R, eng + [3.0]])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_F16": "new", "RM_F16_D": "damaged", "RM_F16_D1": "hulk", "RM_F16HC": "hc",
                "RM_F16HC_D": "hc_damaged"}
    for name, var in variants.items():
        img = f16_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(body, 38.0)
    by = {o.name: o for o in body}

    def variant(tag, drop):
        objs = {}
        for n in ("FUSELAGE", "WINGS", "STORES", "HOUSECOLOR01"):
            o = rmlib.copy_object(by[n], f"{n}_{tag}")
            rmlib.drop_groups(o, drop)
            objs[n] = o
        return objs

    def parts(objs, tex, hc_tex, burners=True, hc_bone=True):
        p = [dict(object=objs[n], name=n, bone="CHASSIS", kind="body", texture=tex + ".tga")
             for n in ("FUSELAGE", "WINGS", "STORES") if len(objs[n].data.polygons)]
        if hc_bone:
            p.append(dict(object=objs["HOUSECOLOR01"], name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor",
                          texture=hc_tex + ".tga"))
        else:   # the hulk has no HOUSECOLOR01 bone: the tips stay, burnt, on the body
            p.append(dict(object=objs["HOUSECOLOR01"], name="TIPS", bone="CHASSIS", kind="body", texture=tex + ".tga"))
        if burners:
            for f in flames:
                p.append(dict(object=f, name=f.name, bone=f.name, kind="fx", texture="EXTnkMzl01.tga"))
        return p

    # damaged (REALLYDAMAGED): scorched, the right stabiliser and its tip gone, three stores already fired or lost
    dmg = {G_STAB_R, G_HC_STAB_R, G_AIM9_L, G_AGM_3, G_AIM120_R}
    # hulk (RUBBLE, AmericaJetStealthFighterHulk): the right wing broken off (the original hulk also loses its right
    # wing and the contrail bones), canopy gone, every store gone
    hulk = {G_WING_R, G_HC_TIP_R, G_PYLON_R, G_CANOPY, G_AIM9_L, G_AIM9_R, G_AIM120_L, G_AIM120_R,
            G_AGM_3, G_AGM_4, G_AGM_6, G_AGM_7, G_TANK, G_SNIPER, G_HTS}
    report = []
    jobs = [("avstealth", "AVSTEALTH", variant("n", set()), "RM_F16", "RM_F16HC", True, True),
            ("avstealth_d", "AVSTEALTH_D", variant("d", dmg), "RM_F16_D", "RM_F16HC_D", True, True),
            ("avstealth_d1", "AVSTEALTH_D1", variant("h", hulk), "RM_F16_D1", None, False, False)]
    for fname, model, objs, tex, hc_tex, burners, hc_bone in jobs:
        n = rmlib.export_w3d(os.path.join(out_w3d, fname + ".w3d"), model, orig[model].pivots,
                             parts(objs, tex, hc_tex, burners, hc_bone))
        report.append((fname, n, rmlib.triangles([objs["FUSELAGE"], objs["WINGS"], objs["STORES"], objs["HOUSECOLOR01"]])))
    for name, tris, body_tris in report:
        print(f"{name}: {tris} triangles ({body_tris} without the afterburner flames)")
    with open(os.path.join(args.out, "build-report-f16.txt"), "w") as f:
        f.write(f"F-16C for the Stealth fighter: {S} game units per metre\n")
        for name, tris, body_tris in report:
            f.write(f"{name} {tris} (airframe {body_tris})\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "f16.blend"))


main()
