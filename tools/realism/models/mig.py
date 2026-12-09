"""J-10C "Vigorous Dragon" for the realism mod: replaces the look of the China MiG (ChinaJetMIG and the Boss_ /
Infa_ / Tank_ / CINE_ copies, ChinaJetMIGNapalmStriker) and the Nuke general's MiG (NVMigN).

    blender -b --factory-startup --python mig.py -- --orig <dir with nvmig*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvmig.w3d, nvmig_d.w3d (REALLYDAMAGED and RUBBLE), nvmig_d1.w3d (the hulk ChinaJetMIGHulk),
nvmig_d2/_d3/_d4.w3d (debris of OCL_MIGDeathInitial / OCL_MIGDeathHitGround: the fin, the right ventral fin, the right
canard), nvmign.w3d and nvmign_d.w3d (Nuke general: the same airframe in its own darker paint), the textures
<out>/Art/Textures/RM_J10C*.dds, <out>/build-report-mig.txt and previews in <out>/preview-mig. The W3D files keep the
original names and bones (read from --orig, written back unchanged): contrails (WINGTIP01/02), afterburners
(sub-objects BURNERFX01/02, hidden until JETAFTERBURNER), lens flares / exhaust (ENGINE01/02), damage smoke
(SMOKE01/02, the hulk's SMOKE01-03), the napalm missiles' launch points (WEAPONA01-04) and the team colour
(HOUSECOLOR01). No EA animation in these files and no INI animation: base pose only. Visual only: no INI changes.

Built in metres (x forward, origin at the nose tip, stations s = metres aft of it; y left; z up from the engine axis)
and scaled by S = 2.67 game units per metre (the aircraft curve 2.80 * (D/15)^-0.4 with D = 16.9 m): real length
16.9 m, span 9.75 m -> 45.1 x 26.0 units (EA's MiG 33.0 x 23.2). The airframe is scaled about the nozzle: its exit
(station 16.30) is on the BURNERFX bones (x -15.21), so the nose reaches x +28.3 and the drag-chute fairing x -16.8.
EA's MiG has in effect one engine position (ENGINE01/02 y +-0.77, BURNERFX01/02 y +-0.74): both burner bones lie inside
the J-10C's single nozzle (r 0.56 m = 1.5 units), and both flames hang centred behind it, like the F-35. The engine
axis is at z 2.40 (the bones at 1.70, 0.7 units under the axis, still inside the nozzle) so the belly is at about z 0
like EA's (the intake lip -0.7). The delta's tips reach y +-4.875 m; the contrail bones (x -9.13, y +-11.65 = station
14.0, y +-4.36 m) sit on the trailing edge 0.5 m inboard of the tips. WEAPONA01-04 (x -4.67, y +-4.92 / +-5.90, z
1.37 = station 12.35, y +-1.84 / +-2.21 m, 0.39 m under the axis) are the axes of four napalm missiles on twin rails
under one inner-wing pylon per side (the real inner wing pylon is at about y +-2.0 m). SMOKE01/02 lie in the spine.
The style ("style 2", models/style.py): a little chunkier than real (thicker wings and fin, bigger canards), PLAAF
blue-grey with dark blotches, bold red / yellow decals, team colour on the fin top, the wingtips, the canard tips and
a spine panel.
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
import mig_paint  # noqa: E402
from mig_paint import (G, MSL, MSL_NOSE, MSL_LEN, wing_le, wing_te, wing_z, WING_ROOT, WING_HC, WING_TIP, WING_TE,  # noqa: E402
                       can_le, can_te, CAN_ROOT, CAN_HC, CAN_TIP, CAN_Z, FIN_Z, FIN_H, FIN_HC, fin_le, fin_chord,
                       NOZZLE_S)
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

S = mig_paint.S
X_NOSE = mig_paint.X_NOSE
Z_AXIS = mig_paint.Z_AXIS
M = Matrix.Translation((X_NOSE, 0.0, Z_AXIS)) @ Matrix.Scale(S, 4)
FILES = ("NVMIG", "NVMIG_D", "NVMIG_D1", "NVMIG_D2", "NVMIG_D3", "NVMIG_D4", "NVMIGN", "NVMIGN_D")


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


orig = {n: load(n) for n in FILES}


def st(s):
    return -s


# ============================================================================================ primitives
def sring(s, w, zt, zb, zw, et=2.3, eb=2.6, n=28):
    """Cross-section at station s: half-width w at height zw, top zt, bottom zb; superellipse halves. Starts at the
    bottom centre and runs up the left (+y) side."""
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
    """Closed airfoil ring: leading edge at station le_s, chord aft, max thickness t along the unit vector thick at
    origin (y, z used). A blunt trailing edge (chunky)."""
    tc = t / chord
    up = [(xc, max(naca(tc, xc) * chord, 0.012 if xc > 0.5 else 0.0)) for xc in XC]
    lo = [(xc, -d) for xc, d in up[-1:0:-1]]
    ox, oy, oz = origin
    return [(st(le_s + xc * chord), oy + thick[1] * d, oz + thick[2] * d) for xc, d in up + lo]


def surface(b, secs, paint=PAINT_BODY):
    b.loft([airfoil(*s_) for s_ in secs], paint)


def revolve(b, nose_s, y, z, profile, seg=12, paint=PAINT_BODY, phase=0.0):
    rings = [[(st(nose_s + off), y + r * math.cos(phase + 2 * math.pi * i / seg),
               z + r * math.sin(phase + 2 * math.pi * i / seg)) for i in range(seg)] for off, r in profile]
    b.loft(rings, paint)


def plate(b, pts, t, paint=PAINT_BODY):
    p = [Vector(v) for v in pts]
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized() * (t / 2)
    b.loft([[tuple(v - n) for v in p], [tuple(v + n) for v in p]], paint)


def fins_x(b, s0, s1, s2, y, z, r_root, span, t=0.02, ang0=45.0):
    for k in range(4):
        a = math.radians(ang0 + 90 * k)
        d = Vector((0, math.cos(a), math.sin(a)))
        c = Vector((0, y, z))
        r0, r1 = c + d * r_root, c + d * (r_root + span)
        plate(b, [(st(s0), r0.y, r0.z), (st(s2), r0.y, r0.z), (st(s2), r1.y, r1.z), (st(s1), r1.y, r1.z)], t)


# ============================================================================================ airframe
FUSE = [  # station, half-width, top, bottom, mid height, top / bottom exponent
    (0.03, 0.03, 0.13, 0.07, 0.10, 2.0, 2.0),
    (0.45, 0.22, 0.32, -0.10, 0.10, 2.0, 2.0),
    (1.10, 0.40, 0.48, -0.27, 0.09, 2.0, 2.0),
    (1.90, 0.52, 0.58, -0.40, 0.07, 2.1, 2.1),
    (2.70, 0.61, 0.65, -0.49, 0.05, 2.2, 2.2),
    (3.70, 0.68, 0.70, -0.55, 0.03, 2.3, 2.3),
    (4.80, 0.74, 0.73, -0.58, 0.01, 2.4, 2.4),
    (6.00, 0.80, 0.78, -0.62, 0.0, 2.5, 2.5),
    (7.20, 0.86, 0.80, -0.68, 0.0, 2.6, 2.6),
    (8.60, 0.90, 0.79, -0.78, 0.0, 2.6, 2.6),
    (10.0, 0.90, 0.76, -0.80, 0.0, 2.6, 2.6),
    (11.5, 0.86, 0.71, -0.76, 0.0, 2.5, 2.5),
    (13.0, 0.78, 0.66, -0.68, 0.0, 2.4, 2.4),
    (14.4, 0.69, 0.62, -0.63, 0.0, 2.3, 2.3),
    (15.35, 0.64, 0.62, -0.62, 0.0, 2.1, 2.1),
]


def top_z(s):
    return float(np.interp(s, [r[0] for r in FUSE], [r[2] for r in FUSE]))


def dring(s, w, zt, zs, n=14):
    return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
            for i in range(n)]


SPINE = [(5.5, 0.30, 0.86), (6.3, 0.42, 0.98), (7.6, 0.46, 0.99), (8.8, 0.46, 0.95), (10.0, 0.40, 0.88),
         (11.2, 0.28, 0.80)]


def tring(s, hw, zt, zb, e=3.6, n=20, ds_bottom=0.0):
    """Intake trunk section: a boxy superellipse half-width hw from zt to zb. The bottom points are moved forward by
    ds_bottom (the raked mouth: the lower lip leads)."""
    zc, hh = 0.5 * (zt + zb), 0.5 * (zt - zb)
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        y = hw * math.copysign(abs(ca) ** (2 / e), ca)
        z = zc + hh * math.copysign(abs(sa) ** (2 / e), sa)
        f = (zt - z) / (zt - zb)
        pts.append((st(s - ds_bottom * f), y, z))
    return pts


def fuselage(b):
    st_ = np.concatenate([np.linspace(0.03, 1.9, 5), np.arange(2.3, 15.36, 0.45), [15.35]])
    st_ = np.unique(np.round(st_, 3))
    cols = np.array(FUSE).T
    rows = [[float(np.interp(s, cols[0], col)) for col in cols[1:]] for s in st_]
    b.loft([sring(float(s), *r) for s, r in zip(st_, rows)], cap_start=True, cap_end=True)
    # the dorsal spine from the canopy back to the fin
    b.loft([dring(s, w, zt, top_z(s) - 0.15) for s, w, zt in SPINE])
    # chin intake (DSI): a boxy trunk under the forward fuselage, the lower lip leading, a dark duct inside
    b.group = G["INTAKE"]
    b.loft([tring(4.55, 0.70, -0.28, -1.12, ds_bottom=0.35), tring(4.75, 0.72, -0.28, -1.13, ds_bottom=0.30),
            tring(6.0, 0.77, -0.28, -1.14), tring(8.0, 0.80, -0.30, -1.02), tring(9.8, 0.74, -0.32, -0.80)],
           cap_start=False, cap_end=True)
    b.group = 0
    b.loft([tring(4.70, 0.62, -0.36, -1.04, ds_bottom=0.30), tring(4.95, 0.62, -0.36, -1.04, ds_bottom=0.30)],
           PAINT_BLACK, cap_start=True, cap_end=True)
    # the DSI bump on the belly in front of the mouth
    rings = []
    for s0, r in ((3.75, 0.02), (4.05, 0.16), (4.35, 0.23), (4.6, 0.18), (4.8, 0.04)):
        rings.append([(st(s0), 0.95 * r * math.cos(t) * 1.6, -0.50 - r * math.sin(t))
                      for t in [math.pi * i / 9.0 for i in range(10)]])
    b.loft(rings)
    # gun fairing on the left of the trunk
    b.cyl((st(6.3), 0.74, -0.80), (st(7.6), 0.74, -0.80), 0.08, 0.10, seg=8)
    b.cyl((st(6.32), 0.74, -0.80), (st(6.25), 0.74, -0.80), 0.04, seg=6, paint=PAINT_BLACK)
    # dorsal fillet in front of the fin
    b.prism_y([(st(9.6), 0.82), (st(11.7), 0.76), (st(11.7), 1.20)], -0.07, 0.07)
    # drag-chute fairing at the fin base, over the nozzle
    b.cyl((st(14.4), 0, 0.70), (st(16.55), 0, 0.70), 0.22, 0.22, seg=12, caps=(True, False))
    b.cyl((st(16.55), 0, 0.70), (st(16.88), 0, 0.68), 0.22, 0.15, seg=12, caps=(False, True))
    # nozzle: a ring of petals, the dark inside
    b.group = G["NOZZLE"]
    b.cyl((st(15.30), 0, 0), (st(15.85), 0, 0), 0.65, 0.61, seg=20, paint=PAINT_METAL, caps=(False, False))
    b.cyl((st(15.85), 0, 0), (st(NOZZLE_S), 0, 0), 0.61, 0.56, seg=20, paint=PAINT_METAL, caps=(False, False),
          phase=0.16)
    b.cyl((st(NOZZLE_S - 0.02), 0, 0), (st(15.6), 0, 0), 0.54, 0.44, seg=20, paint=PAINT_BLACK, caps=(False, True))
    b.group = 0
    # nose pitot, antennas, formation lights
    b.cyl((st(-0.35), 0, 0.10), (st(0.10), 0, 0.10), 0.018, 0.03, seg=6, paint=PAINT_METAL)
    b.box((st(9.0), 0, -0.80 - 0.05), (0.30, 0.04, 0.12), PAINT_BODY)
    b.box((st(4.0), 0, -0.60), (0.24, 0.04, 0.10), PAINT_BODY)
    for s_ in (1, -1):
        b.box((st(7.3), s_ * 0.88, 0.20), (0.18, 0.03, 0.05), PAINT_LIGHT)


def canopy(b):
    def cring(s, w, zt, n=16):
        zs = top_z(s) - 0.10
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.group = G["CANOPY"]
    b.loft([cring(2.55, 0.06, top_z(2.55) - 0.04), cring(3.0, 0.34, 0.98), cring(3.6, 0.45, 1.15),
            cring(4.3, 0.48, 1.20), cring(5.0, 0.44, 1.14), cring(5.55, 0.32, 1.00), cring(5.9, 0.14, 0.92)],
           PAINT_GLASS)
    # IRST ball ahead of the windscreen, offset to the right
    revolve(b, 2.20, -0.20, top_z(2.3) + 0.02, [(0.0, 0.0), (0.06, 0.08), (0.16, 0.10), (0.26, 0.08), (0.32, 0.0)],
            seg=8, paint=PAINT_GLASS)
    b.group = 0


def wing_sec(s_, y, extra=0.0):
    le = wing_le(y)
    c = wing_te(y) - le
    return (le, c, max(0.07, 0.045 * c) + extra, (0, s_ * y, wing_z(y)), (0, 0, 1))


def can_sec(s_, y, extra=0.0):
    le = can_le(y)
    c = can_te(y) - le
    return (le, c, max(0.05, 0.06 * c) + extra, (0, s_ * y, CAN_Z), (0, 0, 1))


def fin_sec(h, extra=0.0):
    c = fin_chord(h)
    return (fin_le(h), c, max(0.07, 0.05 * c) + extra, (0, 0, FIN_Z + h), (0, 1, 0))


VENT_Y, VENT_Z, VENT_CANT, VENT_H = 0.45, -0.55, math.radians(22.0), 0.72


def vent_sec(s_, h):
    d = Vector((0, s_ * math.sin(VENT_CANT), -math.cos(VENT_CANT)))
    n = Vector((0, math.cos(VENT_CANT), s_ * math.sin(VENT_CANT)))
    o = Vector((0, s_ * VENT_Y, VENT_Z)) + d * h
    le = 12.7 + 0.55 * h
    c = 2.2 - 0.95 * max(h, 0.0) / VENT_H
    return (le, c, 0.06, tuple(o), tuple(n))


def wings(b):
    for s_, g in ((1, G["WING_L"]), (-1, G["WING_R"])):
        b.group = g
        surface(b, [wing_sec(s_, y) for y in (WING_ROOT, 1.8, 2.8, WING_HC)])
    for s_, g in ((1, G["CAN_L"]), (-1, G["CAN_R"])):
        b.group = g
        surface(b, [can_sec(s_, y) for y in (CAN_ROOT, 1.4, CAN_HC)])
    b.group = G["FIN"]
    surface(b, [fin_sec(h) for h in (-0.15, 0.6, 1.2, FIN_HC)])
    for s_, g in ((1, G["VENT_L"]), (-1, G["VENT_R"])):
        b.group = g
        surface(b, [vent_sec(s_, -0.12), vent_sec(s_, VENT_H)])
    b.group = 0


def housecolor(b):
    """Team colour, real geometry: the wingtips (outer 18 % of the span), the canard tips, the fin top third and a
    panel on the dorsal spine behind the canopy (1.5 cm proud)."""
    for s_, g in ((1, G["HC_TIP_L"]), (-1, G["HC_TIP_R"])):
        b.group = g
        surface(b, [wing_sec(s_, WING_HC), wing_sec(s_, WING_TIP)])
    for s_, g in ((1, G["HC_CAN_L"]), (-1, G["HC_CAN_R"])):
        b.group = g
        surface(b, [can_sec(s_, CAN_HC), can_sec(s_, CAN_TIP)])
    b.group = G["HC_FIN"]
    surface(b, [fin_sec(FIN_HC), fin_sec(FIN_H)])
    b.group = G["HC_SPINE"]
    sp = np.array(SPINE).T
    rings = []
    for s0 in (6.2, 6.9, 7.6, 8.3, 8.9):
        w = float(np.interp(s0, sp[0], sp[1]))
        zt = float(np.interp(s0, sp[0], sp[2]))
        zs = top_z(s0) - 0.15
        arc = []
        for i in range(9):
            t = math.pi / 2 + (i / 8.0 - 0.5) * 1.5
            y, z = w * math.cos(t), zs + (zt - zs) * math.sin(t)
            ny, nz = math.cos(t) / w, math.sin(t) / (zt - zs)
            k = 0.015 / math.hypot(ny, nz)
            arc.append((st(s0), y + ny * k, z + nz * k))
        inner = [(x, y * 0.97, z - 0.02) for x, y, z in arc[::-1]]
        rings.append(arc + inner)
    b.loft(rings)
    b.group = 0


# ============================================================================================ stores
MSL_Y = (1.84, 2.21)    # = WEAPONA01-04 (y +-4.92 / +-5.90 game units)
MSL_Z = -0.385          # = their z (1.366)
PYLON_Y = 2.025
MSL_PROFILE = [(0.0, 0.0), (0.08, 0.05), (0.30, 0.10), (MSL_LEN - 0.10, 0.10), (MSL_LEN, 0.075)]


def stores(b):
    """One inner-wing pylon per side with a twin-rail launcher and two chunky napalm missiles (the INI's napalm
    missiles leave from WEAPONA01-04: the missile axes)."""
    k = 0
    for s_ in (-1, 1):
        y = PYLON_Y
        zb = wing_z(y) - max(0.07, 0.045 * (wing_te(y) - wing_le(y))) / 2
        b.group = G["PYLON"]
        ya, yb = sorted((s_ * y - 0.07, s_ * y + 0.07))
        b.prism_y([(st(10.4), zb + 0.06), (st(10.7), -0.27), (st(12.9), -0.27), (st(13.2), zb + 0.06)][::-1], ya, yb)
        b.box((st(11.8), s_ * y, -0.275), (2.0, 0.50, 0.05))
        for ym in (MSL_Y if s_ < 0 else MSL_Y[::-1]):
            b.group = MSL[k]
            k += 1
            yy = s_ * ym
            revolve(b, MSL_NOSE, yy, MSL_Z, MSL_PROFILE, seg=10)
            fins_x(b, MSL_NOSE + MSL_LEN - 0.42, MSL_NOSE + MSL_LEN - 0.18, MSL_NOSE + MSL_LEN - 0.02, yy, MSL_Z,
                   0.10, 0.10)
            fins_x(b, MSL_NOSE + 0.55, MSL_NOSE + 0.70, MSL_NOSE + 0.88, yy, MSL_Z, 0.10, 0.07)
    b.group = 0


# ============================================================================================ effects
def burner(name, roll, length, width):
    """Afterburner flame: crossed quads (both windings) behind the one nozzle with EA's flash texture, as the
    original's BURNERFX meshes (shown with JETAFTERBURNER)."""
    b = Builder(name)
    x0, x1 = st(NOZZLE_S), st(NOZZLE_S + length)
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for a in (roll, roll + 90):
        ca, sa = math.cos(math.radians(a)) * width, math.sin(math.radians(a)) * width
        q = [(x0, -ca, -sa), (x1, -ca, -sa), (x1, ca, sa), (x0, ca, sa)]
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
    out_prev = os.path.join(args.out, "preview-mig")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    canopy(fu)
    wi = Builder("WINGS")
    wings(wi)
    sto = Builder("STORES")
    stores(sto)
    hc = Builder("HOUSECOLOR01")
    housecolor(hc)
    body = [b.to_object(M, cleanup=False) for b in (fu, wi, sto, hc)]      # = mig_paint's OBJ_* order
    by = {o.name: o for o in body}
    flames = [burner("BURNERFX01", 0, 3.0, 0.62).to_object(M, cleanup=False),
              burner("BURNERFX02", 45, 2.5, 0.54).to_object(M, cleanup=False)]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-3.0, zmax=12.0)
    geo = dict(S=S, pivot=[X_NOSE, 0.0, Z_AXIS], G=-2.6)
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engine
    geo["hits"] = dict(damaged=[G["HC_CAN_R"], [-15.4, 0.0, 0.0, 1.3]],
                       hulk=[[-12.6, 0.0, 0.75, 1.7], [-4.3, 0.0, 0.75, 1.4], [-6.4, -0.9, 0.1, 1.1],
                             [-15.2, 0.0, 0.0, 2.0]])    # fin root, cockpit, right canard root, engine
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_J10C": "new", "RM_J10C_D": "damaged", "RM_J10C_D1": "hulk", "RM_J10CHC": "hc",
                "RM_J10CHC_D": "hc_damaged", "RM_J10CN": "nuke", "RM_J10CN_D": "nuke_damaged"}
    for name, var in variants.items():
        img = mig_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body, 36.0)

    def variant(tag, drop=(), keep=None):
        objs = {}
        for n in ("FUSELAGE", "WINGS", "STORES", "HOUSECOLOR01"):
            o = rmlib.copy_object(by[n], f"{n}_{tag}")
            if keep is not None:
                keep_groups(o, keep)
            else:
                rmlib.drop_groups(o, set(drop))
            objs[n] = o
        return objs

    def model(fname, objs, tex, hc_tex):
        """hc_tex None: the hulk (no HOUSECOLOR01 or burner bones: the team-colour tips stay, burnt, on the body)."""
        m = [dict(rmlib.mesh_data(objs[n]), name=n, bone="CHASSIS", kind="body", texture=tex + ".tga")
             for n in ("FUSELAGE", "WINGS", "STORES")]
        if hc_tex:
            m.append(dict(rmlib.mesh_data(objs["HOUSECOLOR01"]), name="HOUSECOLOR01", bone="HOUSECOLOR01",
                          kind="housecolor", texture=hc_tex + ".tga"))
            for f in flames:
                m.append(dict(rmlib.mesh_data(f), name=f.name, bone=f.name, kind="fx", texture="EXTnkMzl01.tga"))
        else:
            m.append(dict(rmlib.mesh_data(objs["HOUSECOLOR01"]), name="TIPS", bone="CHASSIS", kind="body",
                          texture=tex + ".tga"))
        m = [q for q in m if q["tris"]]
        tris = w3dwrite.write(os.path.join(out_w3d, fname.lower() + ".w3d"), fname, orig[fname].pivots, m)
        return fname.lower(), tris

    def debris(fname, keep, offset):
        """A piece flung off by OCL_MIGDeath*: placed so that the OCL offset puts it back where it was on the jet."""
        objs = variant(fname, keep=keep)
        xf = Matrix.Translation(-Vector(offset))
        m = [dict(rmlib.mesh_data(objs[n], xf), name=nm, bone="CHASSIS", kind="body", texture="RM_J10C_D1.tga")
             for n, nm in (("WINGS", "CHASSIS"), ("HOUSECOLOR01", "TIP"))]
        m = [q for q in m if q["tris"]]
        return fname.lower(), w3dwrite.write(os.path.join(out_w3d, fname.lower() + ".w3d"), fname,
                                             orig[fname].pivots, m)

    # damaged (REALLYDAMAGED, RUBBLE): scorched, the right canard's tip shot away
    dmg = {G["HC_CAN_R"]}
    # hulk: the fin (D2), the right ventral fin (D3) and the right canard (D4) gone, the canopy gone, the missiles
    # fired or burnt
    hulk = {G["FIN"], G["HC_FIN"], G["VENT_R"], G["CAN_R"], G["HC_CAN_R"], G["CANOPY"], *MSL}
    report = [
        model("NVMIG", variant("n"), "RM_J10C", "RM_J10CHC"),
        model("NVMIG_D", variant("d", dmg), "RM_J10C_D", "RM_J10CHC_D"),
        model("NVMIG_D1", variant("h", hulk), "RM_J10C_D1", None),
        debris("NVMIG_D2", {G["FIN"], G["HC_FIN"]}, (-10.388, 3.573, 2.872)),
        debris("NVMIG_D3", {G["VENT_R"]}, (-9.536, 3.573, 1.334)),
        debris("NVMIG_D4", {G["CAN_R"], G["HC_CAN_R"]}, (7.027, -3.033, 3.008)),
        model("NVMIGN", variant("nn"), "RM_J10CN", "RM_J10CHC"),
        model("NVMIGN_D", variant("nd", dmg), "RM_J10CN_D", "RM_J10CHC_D"),
    ]
    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-mig.txt"), "w") as f:
        f.write(f"J-10C for the MiG: {S} game units per metre (nose x {X_NOSE}, engine axis z {Z_AXIS})\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "mig.blend"))


main()
