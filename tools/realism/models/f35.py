"""F-35A Lightning II for the realism mod: replaces the look of the USA Aurora bomber (and the Superweapon general's
Alpha Aurora). Until the jet swap it stood on the Stealth fighter; the F-16C took that place.

    blender -b --factory-startup --python f35.py -- --orig <dir with avaurora*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avaurora.w3d (AmericaJetAurora and the AirF_ / Lazr_ / Boss_ copies), avaurora_d.w3d
(REALLYDAMAGED), avaurora_d1.w3d (RUBBLE and AmericaJetAuroraHulk, also the SupW_ jet's rubble), avaurorasw.w3d and
avaurorasw_d.w3d (SupW_AmericaJetAurora, the Alpha Aurora), the textures <out>/Art/Textures/RM_F35*.dds,
<out>/build-report-f35.txt and previews plus the scene in <out>/preview-f35. AVAuroraAG(_D) and AVAurora_D2..D4 are
in the archives but no INI uses them: left alone. The W3D files keep the original names and bones (read from --orig
and written back unchanged), so the contrails (WINGTIP01/02), afterburners (sub-objects BURNERFX03/04, hidden until
JETAFTERBURNER), lens flares (ENGINE01/02), damage smoke (SMOKE01/02), the bomb release point (WEAPONA01) and the team
colour (HOUSECOLOR01) work as before. Visual only: no INI changes.

Built in metres (x forward, origin at the nose tip so the airframe runs to x = -15.67; y left; z up from the engine
axis) and scaled by S game units per metre:
    length 15.67 m (nose to stabiliser trailing edge), span 10.7 m, fin tips 2.4 m over the axis.
S = 2.75 (the realism scale curve for D = 15.7 m): 43.1 game units long, 29.4 wide, against the Aurora's 41.2 x 33.4.
The nose sits where the Aurora's nose was (x = 22.0), so the wingtips' trailing edges come out at the contrail bones'
x (-7.5); the bones are 1.7 units outside the tips. The engine axis is at z = 0.9 (the Aurora's engines at 0.84).
The Aurora drops its bombs from WEAPONA01 on the centre line under the forward fuselage (x = 9.45, z = 0.53): on the
F-35 that is 4.6 m behind the nose, just in front of the weapon bays, which stand open (doors hanging, a GBU-31 in
each bay): the bombs fall from the open-bay area as from a bomber. Bomber load-out (the F-35's "beast mode"): two
more GBU-31 JDAMs on the inner wing pylons (stations 3 / 9) and AIM-9X on the outer ones (1 / 11). The Alpha Aurora
(avaurorasw) carries thermobaric bombs (other paint, same shapes) and yellow / black check fin bands.
The style ("style 2", models/style.py): a little chunkier than real (thicker wings and fins, oversized intake lips),
dark grey with the lighter grey RAM edges and sawtooth panels, bold decals, team colour on the fin tops, wingtips,
stabiliser tips and a spine panel.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import f35_paint  # noqa: E402
from f35_paint import (wing_le, wing_te, WING_Z, WING_ROOT, WING_HC, WING_TIP, stab_le, stab_te, STAB_Z, STAB_ROOT,  # noqa: E402
                       STAB_HC, STAB_TIP, FIN_Y, FIN_Z, FIN_CANT, FIN_H, FIN_HC, fin_le, fin_chord, NOZZLE_S)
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

S = f35_paint.S     # 2.75 game units per metre
X_NOSE = f35_paint.X_NOSE
Z_AXIS = f35_paint.Z_AXIS
M = Matrix.Translation((X_NOSE, 0.0, Z_AXIS)) @ Matrix.Scale(S, 4)
NAMES = ("AVAURORA", "AVAURORA_D", "AVAURORA_D1", "AVAURORASW", "AVAURORASW_D")


def find_orig(n):
    for f in os.listdir(args.orig):
        if f.lower() == n.lower() + ".w3d":
            return os.path.join(args.orig, f)
    raise FileNotFoundError(n)


orig = {n: w3d.W3D(find_orig(n)) for n in NAMES}

# face groups (variants drop some of them); f35_paint reads them too
G = f35_paint.G


def st(s):
    """Station (metres aft of the nose tip) to x."""
    return -s


# ============================================================================================ primitives
def sring(s, w, zt, zb, zw, et=2.3, eb=2.6, n=36):
    """Cross-section at station s: half-width w at height zw (the chine), top zt, bottom zb; superellipse halves
    (exponent below 2 = a sharper chine). Starts at the bottom centre and runs up the left (+y) side."""
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        e = et if sa > 0 else eb
        y = w * math.copysign(abs(ca) ** (2 / e), ca)
        z = zw + ((zt - zw) * abs(sa) ** (2 / et) if sa > 0 else -(zw - zb) * abs(sa) ** (2 / eb))
        pts.append((st(s), y, z))
    return pts


def naca(t_c, xc):
    return 5 * t_c * (0.2969 * math.sqrt(xc) - 0.126 * xc - 0.3516 * xc ** 2 + 0.2843 * xc ** 3 - 0.1015 * xc ** 4)


XC = (0.0, 0.02, 0.07, 0.16, 0.30, 0.48, 0.66, 0.83, 1.0)


def airfoil(le_s, chord, t, origin, thick):
    """Closed airfoil ring: leading edge at station le_s, chord aft, max thickness t (metres) along the unit vector
    thick, at origin (only its y, z are used). A blunt trailing edge (chunky)."""
    tc = t / chord
    up = [(xc, max(naca(tc, xc) * chord, 0.012 if xc > 0.5 else 0.0)) for xc in XC]
    lo = [(xc, -d) for xc, d in up[-1:0:-1]]
    ox, oy, oz = origin
    return [(st(le_s + xc * chord), oy + thick[1] * d, oz + thick[2] * d) for xc, d in up + lo]


def surface(b, secs, paint=PAINT_BODY):
    """secs: list of (le station, chord, thickness, origin (x, y, z), thickness direction)."""
    b.loft([airfoil(*s_) for s_ in secs], paint)


def revolve(b, nose_s, y, z, profile, seg=14, paint=PAINT_BODY, phase=0.0, sz=1.0):
    rings = []
    for off, r in profile:
        rings.append([(st(nose_s + off), y + r * math.cos(phase + 2 * math.pi * i / seg),
                       z + sz * r * math.sin(phase + 2 * math.pi * i / seg)) for i in range(seg)])
    b.loft(rings, paint)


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
FUSE = [  # station, half-width, top, bottom, chine height, top / bottom exponent
    (0.02, 0.025, 0.00, -0.07, -0.04, 1.4, 1.6),
    (0.45, 0.22, 0.15, -0.21, -0.05, 1.4, 1.6),
    (1.05, 0.40, 0.31, -0.37, -0.06, 1.45, 1.7),
    (1.75, 0.55, 0.45, -0.50, -0.06, 1.5, 1.8),
    (2.55, 0.67, 0.56, -0.60, -0.05, 1.6, 1.9),
    (3.45, 0.77, 0.63, -0.67, -0.05, 1.7, 2.0),
    (4.35, 0.85, 0.68, -0.72, -0.05, 1.8, 2.1),
    (5.35, 1.22, 0.74, -0.76, -0.05, 2.0, 2.3),
    (6.35, 1.52, 0.78, -0.78, -0.04, 2.3, 2.6),
    (7.4, 1.62, 0.77, -0.78, -0.03, 2.5, 2.9),
    (8.6, 1.68, 0.71, -0.78, -0.03, 2.5, 2.9),
    (9.8, 1.64, 0.65, -0.75, -0.03, 2.5, 2.9),
    (11.0, 1.52, 0.59, -0.69, -0.03, 2.4, 2.8),
    (12.2, 1.33, 0.53, -0.63, -0.02, 2.3, 2.6),
    (13.3, 1.09, 0.49, -0.57, -0.01, 2.2, 2.4),
    (14.2, 0.88, 0.45, -0.51, 0.0, 2.1, 2.2),
    (14.75, 0.74, 0.40, -0.45, 0.0, 2.0, 2.0),
]


def fuselage(b):
    b.loft([sring(*r) for r in FUSE], cap_start=True, cap_end=True)
    # intakes (caret mouths: the outer edge swept back), oversized a little, a dark duct behind the lip
    for s_ in (1, -1):
        def iring(s, yi, yo, zt, zc, zb, lean=0.0):
            """Intake section: the top slopes from the fuselage down to the chine at zc (outer edge yo)."""
            pts = [(yi, zb), (yo - 0.10, zb + 0.04), (yo, zc - 0.12), (yo - 0.02, zc + 0.03), (yi + 0.28, zt - 0.03),
                   (yi, zt)]
            out = []
            for y, z in pts:
                f = (y - yi) / max(yo - yi, 1e-3)
                out.append((st(s + lean * f), s_ * y, z))
            return out if s_ > 0 else out[::-1]
        rings = [iring(4.25, 0.80, 1.58, 0.44, 0.02, -0.60, 0.55), iring(4.55, 0.80, 1.62, 0.46, 0.02, -0.62, 0.55),
                 iring(5.6, 0.82, 1.65, 0.50, 0.0, -0.64, 0.20), iring(6.8, 0.82, 1.67, 0.46, -0.02, -0.62),
                 iring(7.8, 0.82, 1.62, 0.36, -0.03, -0.56)]
        closed_loft(b, rings, start=PAINT_BLACK)           # the mouth: a dark face (closed, for the shadow)
        closed_loft(b, [iring(4.75, 0.86, 1.50, 0.38, 0.02, -0.54, 0.55), iring(4.40, 0.86, 1.50, 0.38, 0.02, -0.54, 0.55)],
                    PAINT_BLACK)
        # lip: the mouth's rim (separate thin ring so the RAM edge paint has its own band)
        closed_loft(b, [iring(4.22, 0.79, 1.60, 0.45, 0.02, -0.61, 0.55), iring(4.40, 0.85, 1.53, 0.39, 0.02, -0.55, 0.55)])
        # DSI bump on the fuselage side in front of the mouth
        rings = []
        for s0, r in ((3.55, 0.02), (3.9, 0.17), (4.3, 0.25), (4.7, 0.20), (5.0, 0.05)):
            rings.append([(st(s0), s_ * (0.80 + r * 0.9 * max(0.0, math.cos(t))), -0.05 + r * 1.3 * math.sin(t))
                          for t in [math.pi * (i / 9.0 - 0.5) for i in range(10)]])
        b.loft(rings)
    # dorsal fairing behind the canopy (the F-35's fat spine)
    b.loft([dring(5.6, 0.50, 0.92), dring(6.6, 0.62, 0.96), dring(8.0, 0.66, 0.88), dring(9.6, 0.60, 0.74),
            dring(11.0, 0.50, 0.62, 0.55)])
    # gun fairing (GAU-22) on the left shoulder, a dark muzzle door
    b.group = G["GUN"]
    revolve(b, 6.2, 1.12, 0.52, [(0.0, 0.0), (0.35, 0.10), (0.9, 0.14), (2.2, 0.14), (2.6, 0.0)], seg=10, sz=0.8)
    b.group = 0
    b.box((st(6.45), 1.12, 0.56), (0.20, 0.10, 0.06), PAINT_BLACK)
    # EOTS: the faceted sapphire window under the nose
    b.loft([[(st(1.40), y, z) for y, z in ((0.0, -0.30), (0.04, -0.31), (0.0, -0.32), (-0.04, -0.31))],
            [(st(1.62), y, z) for y, z in ((0.0, -0.36), (0.13, -0.41), (0.0, -0.52), (-0.13, -0.41))],
            [(st(2.00), y, z) for y, z in ((0.0, -0.42), (0.14, -0.47), (0.0, -0.58), (-0.14, -0.47))],
            [(st(2.25), y, z) for y, z in ((0.0, -0.50), (0.10, -0.51), (0.0, -0.53), (-0.10, -0.51))]], PAINT_GLASS)
    # tail booms beside the nozzle (stabiliser actuator fairings)
    for s_ in (1, -1):
        b.prism_y([(st(12.0), -0.20), (st(12.8), -0.26), (st(15.35), -0.18), (st(15.35), 0.14), (st(12.6), 0.24),
                   (st(12.0), 0.10)], *sorted((s_ * 0.80, s_ * 1.12)))
    # nozzle: the ceramic-coated petals with a serrated end, the dark inside
    nozzle(b, [(14.55, 0.70), (15.05, 0.66), (15.45, 0.60)], [(15.45, 0.575), (14.9, 0.48)])
    # antennas and blades
    b.box((st(9.0), 0, 0.73), (0.30, 0.04, 0.12), PAINT_BODY)          # spine blade
    b.box((st(7.6), 0, -0.84), (0.30, 0.04, 0.10), PAINT_BODY)         # belly blade
    b.cyl((st(0.0), 0, -0.05), (st(0.25), 0, -0.05), 0.012, 0.03, seg=6, paint=PAINT_METAL)  # nose tip probe
    # formation / navigation lights on the intake tops
    for s_ in (1, -1):
        b.box((st(5.2), s_ * 1.58, 0.30), (0.14, 0.03, 0.05), PAINT_LIGHT)


def dring(s, w, zt, zs=0.50, n=16):
    return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
            for i in range(n)]


def canopy(b):
    def cring(s, w, zt, zs=0.48, n=18):
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.group = G["CANOPY"]
    b.loft([cring(2.35, 0.08, 0.58), cring(2.9, 0.36, 0.86), cring(3.6, 0.48, 1.07), cring(4.4, 0.52, 1.16),
            cring(5.2, 0.50, 1.14), cring(5.8, 0.42, 1.04), cring(6.2, 0.28, 0.92)], PAINT_GLASS)
    b.group = 0
    # canopy sill rails and the frame bow
    for s_ in (1, -1):
        b.tube([(st(2.45), s_ * 0.16, 0.60), (st(3.6), s_ * 0.47, 0.64), (st(5.2), s_ * 0.49, 0.66),
                (st(6.15), s_ * 0.29, 0.66)], 0.035, seg=6, paint=PAINT_BODY)


def wings(b):
    for s_, g in ((1, G["WING_L"]), (-1, G["WING_R"])):
        b.group = g
        secs = []
        for y in (WING_ROOT, 2.6, 3.7, WING_HC):
            c = wing_te(y) - wing_le(y)
            secs.append((wing_le(y), c, max(0.07, 0.058 * c), (0, s_ * y, WING_Z), (0, 0, 1)))
        surface(b, secs)
    b.group = 0


def fin_sec(s_, h):
    d = Vector((0, s_ * math.sin(FIN_CANT), math.cos(FIN_CANT)))
    n = Vector((0, math.cos(FIN_CANT), -s_ * math.sin(FIN_CANT)))
    o = Vector((0, s_ * FIN_Y, FIN_Z)) + d * h
    t = max(0.07, 0.065 * fin_chord(h))
    return (fin_le(h), fin_chord(h), t, tuple(o), tuple(n))


def stab_sec(s_, y):
    c = stab_te(y) - stab_le(y)
    return (stab_le(y), c, max(0.05, 0.05 * c), (0, s_ * y, STAB_Z), (0, 0, 1))


def tail(b):
    for s_, g in ((1, G["FIN_L"]), (-1, G["FIN_R"])):
        b.group = g
        surface(b, [fin_sec(s_, -0.25), fin_sec(s_, 0.7), fin_sec(s_, FIN_HC)])
    for s_, g in ((1, G["STAB_L"]), (-1, G["STAB_R"])):
        b.group = g
        surface(b, [stab_sec(s_, STAB_ROOT), stab_sec(s_, 2.0), stab_sec(s_, STAB_HC)])
    b.group = 0


def housecolor(b):
    """Team colour, real geometry: the wingtips (outer 14 % of the span), the fin tops (upper third), the stabiliser
    tips and a panel on the spine behind the canopy (1.5 cm proud of the fairing)."""
    for s_, g in ((1, G["HC_TIP_L"]), (-1, G["HC_TIP_R"])):
        b.group = g
        secs = []
        for y in (WING_HC, WING_TIP):
            c = wing_te(y) - wing_le(y)
            secs.append((wing_le(y), c, max(0.07, 0.058 * c), (0, s_ * y, WING_Z), (0, 0, 1)))
        surface(b, secs)
    for s_, g in ((1, G["HC_FIN_L"]), (-1, G["HC_FIN_R"])):
        b.group = g
        surface(b, [fin_sec(s_, FIN_HC), fin_sec(s_, FIN_H)])
    for s_, g in ((1, G["HC_STAB_L"]), (-1, G["HC_STAB_R"])):
        b.group = g
        surface(b, [stab_sec(s_, STAB_HC), stab_sec(s_, STAB_TIP)])
    # spine panel: the top arc of the dorsal fairing, offset outwards
    b.group = G["HC_SPINE"]
    rings = []
    for s0, w, zt, zs in ((6.3, 0.60, 0.95, 0.50), (7.2, 0.645, 0.93, 0.50), (8.0, 0.66, 0.88, 0.50),
                          (8.8, 0.64, 0.81, 0.50)):
        arc = []
        for i in range(9):
            t = math.pi / 2 + (i / 8.0 - 0.5) * 1.25
            y, z = w * math.cos(t), zs + (zt - zs) * math.sin(t)
            nz, ny = (zt - zs) * math.sin(t) / (zt - zs) ** 2, math.cos(t) / w
            k = 0.015 / math.hypot(ny, nz)
            arc.append((st(s0), y + ny * k, z + nz * k))
        inner = [(x, y * 0.97, z - 0.02) for x, y, z in arc[::-1]]
        rings.append(arc + inner)
    b.loft(rings)
    b.group = 0


# ============================================================================================ stores
STORES = {}         # group -> (nose station, length, kind): f35_paint colours them
GBU31 = [(0.0, 0.03), (0.12, 0.10), (0.35, 0.17), (0.7, 0.215), (1.0, 0.23), (2.3, 0.23), (2.75, 0.21), (3.3, 0.15),
         (3.85, 0.13), (3.88, 0.0)]
AIM9X = [(0.0, 0.0), (0.06, 0.045), (0.14, 0.064), (2.95, 0.064), (3.02, 0.0)]


def plate(b, pts, t, paint=PAINT_BODY):
    """Flat polygon given thickness t along its normal (fins, bay doors): a closed slab."""
    p = [Vector(v) for v in pts]
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized() * (t / 2)
    b.loft([[tuple(v - n) for v in p], [tuple(v + n) for v in p]], paint)


def fins_x(b, s0, s1, s2, y, z, r_root, span, t=0.02, ang0=45.0, paint=PAINT_BODY):
    """Four cruciform fins: root from station s0 to s2, tip from s1 to s2, standing out 'span' past r_root."""
    for k in range(4):
        a = math.radians(ang0 + 90 * k)
        d = Vector((0, math.cos(a), math.sin(a)))
        c = Vector((0, y, z))
        r0, r1 = c + d * (r_root - 0.01), c + d * (r_root + span)
        plate(b, [(st(s0), r0.y, r0.z), (st(s2), r0.y, r0.z), (st(s2), r1.y, r1.z), (st(s1), r1.y, r1.z)], t, paint)


def gbu31(b, g, y, z, nose_s):
    """GBU-31 JDAM: a Mk 84 body with the tail kit (cone and four fins) and the mid-body strakes."""
    b.group = g
    STORES[g] = (nose_s, 3.88, "gbu31")
    revolve(b, nose_s, y, z, GBU31, seg=14)
    fins_x(b, nose_s + 3.15, nose_s + 3.45, nose_s + 3.86, y, z, 0.14, 0.24)
    fins_x(b, nose_s + 1.15, nose_s + 1.30, nose_s + 2.15, y, z, 0.23, 0.05, t=0.016, ang0=0.0)
    b.cyl((st(nose_s - 0.06), y, z), (st(nose_s + 0.02), y, z), 0.014, seg=5, paint=PAINT_METAL)   # fuze


def aim9x(b, g, y, z, nose_s):
    b.group = g
    STORES[g] = (nose_s, 3.02, "aim9x")
    revolve(b, nose_s, y, z, AIM9X, seg=10)
    fins_x(b, nose_s + 2.55, nose_s + 2.80, nose_s + 3.0, y, z, 0.064, 0.13, t=0.014)
    fins_x(b, nose_s + 0.55, nose_s + 0.62, nose_s + 0.80, y, z, 0.064, 0.05, t=0.012)


def wing_bottom(y):
    c = float(wing_te(y) - wing_le(y))
    return WING_Z - 0.40 * max(0.07, 0.058 * c)


def pylon(b, s0, s1, y, z0, z1):
    """Wing pylon: a slim profile from inside the wing's underside (z0) down to the store's top (z1)."""
    ya, yb = sorted((y - 0.06, y + 0.06))
    b.prism_y([(st(s1), z1), (st(s1 - 0.20), z0), (st(s0 + 0.25), z0), (st(s0), z1 + 0.06), (st(s0 + 0.1), z1)][::-1], ya, yb)


def belly_z(s0, y):
    """Lowest z of the fuselage section at station s0 and half-width position y (FUSE's superellipse bottom)."""
    rows = [r for r in FUSE if r[0] <= s0][-1]
    _, w, zt, zb, zw, et, eb = rows
    f = min(abs(y) / w, 0.999)
    ca = f ** (eb / 2)
    sa = math.sqrt(max(0.0, 1 - ca * ca))
    return zw - (zw - zb) * sa ** (2 / eb)


def stores(b):
    """Open weapon bays (doors hanging down) with a GBU-31 in each; GBU-31 on stations 3 / 9, AIM-9X on 1 / 11."""
    for s_ in (1, -1):
        L = s_ > 0
        # bay doors: the outer one hinged at the bay's outer edge, the inner one at the centre-line keel, both
        # hanging nearly straight down (a little outwards)
        b.group = G["DOOR_L"] if L else G["DOOR_R"]
        for yh, depth, lean in ((1.02, 0.62, 0.20), (0.20, 0.42, -0.06)):
            zh = belly_z(8.6, yh) + 0.02
            yl = s_ * (yh + lean)
            plate(b, [(st(6.6), s_ * yh, zh), (st(10.5), s_ * yh, zh), (st(10.4), yl, zh - depth),
                      (st(6.7), yl, zh - depth)], 0.035)
        # the bay's GBU-31, half out of the belly
        gbu31(b, G["BOMB_BL"] if L else G["BOMB_BR"], s_ * 0.60, belly_z(8.6, 0.6) - 0.10, 6.75)
        # station 3 / 9: GBU-31 on a pylon
        y = 2.55
        b.group = G["PYLON_L"] if L else G["PYLON_R"]
        pylon(b, 8.05, 10.45, s_ * y, wing_bottom(y), -0.36)
        b.box((st(8.6), s_ * y, -0.37), (0.08, 0.30, 0.04), PAINT_METAL)      # sway braces
        b.box((st(9.9), s_ * y, -0.37), (0.08, 0.30, 0.04), PAINT_METAL)
        gbu31(b, G["BOMB_3"] if L else G["BOMB_9"], s_ * y, -0.60, 7.45)
        # station 1 / 11: AIM-9X
        y = 4.42
        b.group = G["PYLON_L"] if L else G["PYLON_R"]
        pylon(b, 8.95, 10.55, s_ * y, wing_bottom(y), -0.20)
        aim9x(b, G["AIM9_L"] if L else G["AIM9_R"], s_ * y, -0.27, 8.45)
    b.group = 0


# ============================================================================================ effects
def burner(name, roll, length, width):
    """Afterburner flame: crossed quads (both windings) behind the nozzle with EA's flash texture by name, as the
    original's BURNERFX meshes (the INI shows them with JETAFTERBURNER). Both hang behind the one nozzle."""
    b = Builder(name)
    x0, x1 = st(NOZZLE_S), st(NOZZLE_S + length)
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for a in (roll, roll + 90):
        ca, sa = math.cos(math.radians(a)) * width, math.sin(math.radians(a)) * width
        q = [(x0, -ca, -sa), (x1, -ca, -sa), (x1, ca, sa), (x0, ca, sa)]
        b.poly(q, PAINT_BODY, uv)
        b.poly(q[::-1], PAINT_BODY, uv[::-1])
    return b


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-f35")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    canopy(fu)
    wi = Builder("WINGS")
    wings(wi)
    tail(wi)
    hc = Builder("HOUSECOLOR01")
    housecolor(hc)
    sto = Builder("STORES")
    stores(sto)
    body = [b.to_object(M, cleanup=False) for b in (fu, wi, hc, sto)]      # = f35_paint's OBJ_* order
    flames = [burner("BURNERFX03", 0, 2.8, 0.62).to_object(M, cleanup=False),
              burner("BURNERFX04", 45, 2.3, 0.54).to_object(M, cleanup=False)]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-4.0, zmax=9.0)
    geo = dict(S=S, pivot=[X_NOSE, 0.0, Z_AXIS], G=-3.5, bays_open=True,
               stores={str(k): v for k, v in STORES.items()})
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    eng = [-14.8, 0.0, 0.0]
    geo["hits"] = dict(damaged=[G["STAB_R"], G["HC_FIN_R"], G["BOMB_9"], eng + [2.4]],
                       hulk=[G["WING_L"], G["CANOPY"], G["HC_FIN_R"], G["STAB_R"], eng + [3.0]])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_F35": "new", "RM_F35_D": "damaged", "RM_F35_D1": "hulk", "RM_F35HC": "hc",
                "RM_F35HC_D": "hc_damaged", "RM_F35SW": "sw", "RM_F35SW_D": "sw_damaged"}
    for name, var in variants.items():
        img = f35_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(body, 38.0)
    by = {o.name: o for o in body}
    NAMES_B = ("FUSELAGE", "WINGS", "STORES", "HOUSECOLOR01")

    def variant(tag, drop):
        objs = {}
        for n in NAMES_B:
            o = rmlib.copy_object(by[n], f"{n}_{tag}")
            rmlib.drop_groups(o, drop)
            objs[n] = o
        return objs

    def parts(objs, tex, hc_tex, full=True):
        p = [dict(object=objs[n], name=n, bone="MESH01", kind="body", texture=tex + ".tga")
             for n in ("FUSELAGE", "WINGS", "STORES") if len(objs[n].data.polygons)]
        if full:
            p.append(dict(object=objs["HOUSECOLOR01"], name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor",
                          texture=hc_tex + ".tga"))
            for f in flames:
                p.append(dict(object=f, name=f.name, bone=f.name, kind="fx", texture="EXTnkMzl01.tga"))
        else:   # the hulk has no HOUSECOLOR01 or burner bones: the tips stay, burnt, on the body
            p.append(dict(object=objs["HOUSECOLOR01"], name="TIPS", bone="MESH01", kind="body", texture=tex + ".tga"))
        return p

    # damaged (REALLYDAMAGED): scorched, the right stabiliser and the right fin's top gone, two stores already lost
    dmg = {G["STAB_R"], G["HC_STAB_R"], G["HC_FIN_R"], G["BOMB_9"], G["AIM9_L"]}
    # hulk (RUBBLE, AmericaJetAuroraHulk): the left wing broken off (the original hulk also loses its left wing and the
    # WINGTIP01 bone), the canopy, the right fin's top and the right stabiliser gone, every store and door gone
    hulk = {G["WING_L"], G["HC_TIP_L"], G["CANOPY"], G["HC_FIN_R"], G["STAB_R"], G["HC_STAB_R"], G["DOOR_L"],
            G["DOOR_R"], G["BOMB_BL"], G["BOMB_BR"], G["BOMB_3"], G["BOMB_9"], G["AIM9_L"], G["AIM9_R"],
            G["PYLON_L"], G["PYLON_R"]}
    report = []
    jobs = [("avaurora", "AVAURORA", variant("n", set()), "RM_F35", "RM_F35HC", True),
            ("avaurora_d", "AVAURORA_D", variant("d", dmg), "RM_F35_D", "RM_F35HC_D", True),
            ("avaurora_d1", "AVAURORA_D1", variant("h", hulk), "RM_F35_D1", None, False),
            ("avaurorasw", "AVAURORASW", variant("sw", set()), "RM_F35SW", "RM_F35HC", True),
            ("avaurorasw_d", "AVAURORASW_D", variant("swd", dmg), "RM_F35SW_D", "RM_F35HC_D", True)]
    for fname, model, objs, tex, hc_tex, full in jobs:
        n = rmlib.export_w3d(os.path.join(out_w3d, fname + ".w3d"), model, orig[model].pivots,
                             parts(objs, tex, hc_tex, full))
        report.append((fname, n, rmlib.triangles([objs[k] for k in NAMES_B])))
    for name, tris, body_tris in report:
        print(f"{name}: {tris} triangles ({body_tris} without the afterburner flames)")
    with open(os.path.join(args.out, "build-report-f35.txt"), "w") as f:
        f.write(f"F-35A for the Aurora: {S} game units per metre\n")
        for name, tris, body_tris in report:
            f.write(f"{name} {tris} (airframe {body_tris})\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "f35.blend"))


main()
