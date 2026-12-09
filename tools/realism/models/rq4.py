"""RQ-4 Global Hawk for the realism mod: replaces the look of the USA Spy Drone (AmericaVehicleSpyDrone and the Air
Force, Laser and Superweapon generals' copies, all drawing with AVSpyDrone).

    blender -b --factory-startup --python rq4.py -- --orig <dir with avspydrone.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avspydrone.w3d, <out>/Art/Textures/RM_RQ4.dds and RM_RQ4HC.dds, <out>/build-report-rq4.txt and
previews plus the scene in <out>/preview-rq4. The INI uses only AVSpyDrone (its AVSpyDrone_d state is commented out
and no such file exists), with Animation = AVSpyDrone.AVSpyDrone in a LOOP: the file holds its own animation
(chunk 0x200, 91 frames at 30 fps) that flies the CHASSIS bone round a circle of radius 7.4 game units centred on the
object (translation, turn and bank) and spins the PROPELLER bone about the drone's long axis. w3dwrite writes no
animations, so this script writes its own chunk (after the hierarchy, where EA's file has it): the CHASSIS turn and
bank with the original's values, read like the bone table, its circle widened ORBIT times about the circle's own
centre (so the much bigger airframe still visibly flies round the object instead of pivoting on its wing; the
translation channels then cover every frame, 0..90, so the loop has no jump at the frames EA's channels left out),
and the PROPELLER spin as an even turn with the original's start and step. The PROPELLER mesh is the engine's fan in
the intake (it spins on the same axis, the bone's axis, which the engine axis is put on).

Built in metres (origin at the nose tip on the fuselage axis, x forward, y left, z up) and scaled by S game units per
metre into the CHASSIS bone's own frame (the bone is turned and banked in the model's frame: the original's mesh is
authored level in that frame, so ours is too, and w3dwrite converts it back).
    S = 0.4725, a quarter of the common aircraft scale (2.80 * (D/15)^-0.4 = 1.89 with D = the 39.9 m span): an
    owner decision (scale.md, exceptions). At 1.89 the Global Hawk was as big as the AC-130 (27.4 units long, 75.4
    span) and, flying as low as the game's Spy Drone does, it looked ridiculous. Now the airframe is 14.5 m = 6.9 game
    units long (the Predator-like original: 9.6) with an 18.9 unit span (original 12.8). The model is centred
    lengthwise where the original is (the airframe's middle at x = -0.23 in the CHASSIS frame). The engine axis lies
    on the PROPELLER bone's axis (z = 1.44 in the bone frame), so the fuselage hangs just below the bone. The effect
    bones stay where EA put them.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import rq4_paint  # noqa: E402
from rmlib import Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, PAINT_LIGHT  # noqa: E402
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

S = 1.89 / 4        # game units per metre: a quarter of the aircraft curve (D = 39.9 m span), owner decision
NAC = 1.05          # engine axis above the fuselage axis (metres)
Z_PROP = 1.44       # the PROPELLER bone's height in the CHASSIS frame (game units)
X_NOSE = -0.23 + 14.52 * S / 2   # nose tip x in the CHASSIS frame: the airframe's middle at the original's (-0.23)
ORBIT = 1.5         # the original's circle (radius 7.4 game units) widened this many times about its centre
                    # (11.1: a bit more than the half span, so the drone flies round instead of pivoting on a wing)
Z_AX = Z_PROP - NAC * S
M = Matrix.Translation((X_NOSE, 0.0, Z_AX)) @ Matrix.Scale(S, 4)
NAME = "AVSPYDRONE"


def find_orig(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return os.path.join(args.orig, f)
    raise FileNotFoundError(name)


ORIG_PATH = find_orig(NAME)
orig = w3d.W3D(ORIG_PATH)

# face groups (paint)
G_FUSE, G_WING, G_TAIL, G_NAC, G_FAIRING, G_NOSEBAND = 0, 1, 2, 3, 4, 5
OBJ_BODY, OBJ_FAN, OBJ_HC = 0, 1, 2


def st(s):
    return -s


# ============================================================================================ primitives
def sring(s, w, zt, zb, zw, n=32, et=2.2, eb=2.6):
    """Fuselage cross-section at station s (superellipse halves, the bottom flatter); bottom centre first."""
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


XC = (0.0, 0.02, 0.07, 0.16, 0.30, 0.48, 0.66, 0.83, 1.0)


def airfoil(le_s, chord, t, origin, thick):
    tc = t / chord
    up = [(xc, naca(tc, xc) * chord) for xc in XC]
    lo = [(xc, -naca(tc, xc) * chord) for xc in XC[-2:0:-1]]
    ox, oy, oz = origin
    return [(st(le_s + xc * chord), oy + thick[1] * d, oz + thick[2] * d) for xc, d in up + lo]


def surface(b, secs, paint=PAINT_BODY):
    b.loft([airfoil(*s_) for s_ in secs], paint)


def ring_x(s, r, z=0.0, y=0.0, seg=24, sz=1.0):
    return [(st(s), y + r * math.cos(2 * math.pi * i / seg), z + r * sz * math.sin(2 * math.pi * i / seg))
            for i in range(seg)]


def plate(b, pts, t, paint=PAINT_BODY):
    p = [Vector(v) for v in pts]
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized() * (t / 2)
    b.loft([[tuple(v - n) for v in p], [tuple(v + n) for v in p]], paint)


# ============================================================================================ airframe
FUSE = [  # station, half-width, top, bottom, height of the widest point
    (0.00, 0.10, 0.10, -0.12, -0.02), (0.08, 0.30, 0.30, -0.30, -0.03), (0.25, 0.46, 0.50, -0.43, -0.04),
    (0.6, 0.60, 0.72, -0.53, -0.03), (1.2, 0.70, 0.92, -0.60, 0.0), (2.0, 0.76, 1.06, -0.63, 0.03), (2.8, 0.78, 1.10, -0.64, 0.05),
    (3.7, 0.78, 1.04, -0.63, 0.05), (4.8, 0.75, 0.92, -0.60, 0.05), (6.0, 0.70, 0.78, -0.55, 0.05),
    (7.2, 0.64, 0.68, -0.50, 0.05), (8.5, 0.57, 0.63, -0.43, 0.06), (9.8, 0.50, 0.60, -0.34, 0.08),
    (11.0, 0.42, 0.57, -0.23, 0.10), (12.2, 0.34, 0.53, -0.09, 0.14), (13.3, 0.25, 0.49, 0.06, 0.22),
    (14.1, 0.16, 0.45, 0.17, 0.28), (14.5, 0.05, 0.40, 0.25, 0.32),
]
WING_Z = 0.74
WING_ROOT_LE, WING_ROOT_C, WING_TIP_Y, WING_TIP_C = 5.35, 2.35, 19.95, 0.72
WING_HC_Y = 15.6                      # team colour outboard of this
NAC_LIP, NAC_END = 7.55, 13.95
FAN_S = 8.05
TAIL_DIH = 48.0                       # V-tail panels' angle above the horizontal
TAIL_LEN = 3.0
TAIL_HC = 1.95                        # team colour beyond this distance along the panel


def wing_le(y):
    return WING_ROOT_LE + 0.040 * abs(y)


def wing_c(y):
    t = abs(y) / WING_TIP_Y
    return WING_ROOT_C + (WING_TIP_C - WING_ROOT_C) * (t ** 0.85)


def wing_t(y):
    return 0.40 * (wing_c(y) / WING_ROOT_C) ** 1.1 + 0.03


def wing_zc(y):
    return WING_Z + abs(y) * math.tan(math.radians(1.6))


def wing_sec(s_, y):
    return (wing_le(y), wing_c(y), wing_t(y), (0, s_ * y, wing_zc(y)), (0, 0, 1))


def tail_frame(s_):
    a = math.radians(TAIL_DIH)
    d = Vector((0, s_ * math.cos(a), math.sin(a)))
    n = Vector((0, -s_ * math.sin(a), math.cos(a)))
    root = Vector((0, s_ * 0.22, 0.52))
    return root, d, n


def tail_sec(s_, r):
    root, d, n = tail_frame(s_)
    t = r / TAIL_LEN
    le = 12.05 + r * math.tan(math.radians(32))
    chord = 1.95 + (0.95 - 1.95) * t
    o = root + d * r
    return (le, chord, 0.13 * (1 - 0.4 * t), (0, o.y, o.z), tuple(n))


def fuselage(b):
    b.group = G_FUSE
    b.loft([sring(*r) for r in FUSE], cap_start=True, cap_end=True)
    # belly sensor fairing (EO/IR and SAR) under the forward fuselage, and its window
    rings = []
    for off, r in ((0.0, 0.05), (0.25, 0.22), (0.7, 0.33), (1.6, 0.36), (2.6, 0.33), (3.3, 0.18), (3.6, 0.04)):
        rings.append(ring_x(2.0 + off, r * 1.25, z=-0.50, seg=18, sz=0.62))
    b.loft(rings)
    b.cyl((st(2.12), 0, -0.53), (st(2.32), 0, -0.53), 0.17, 0.22, seg=14, paint=PAINT_GLASS, caps=(True, False))
    # antennas: UHF/GPS blades on the spine and under the belly, the satcom fairing's small domes
    b.box((st(4.9), 0, 0.97), (0.34, 0.05, 0.22), PAINT_METAL)
    b.box((st(9.0), 0, -0.47), (0.30, 0.05, 0.22), PAINT_METAL)
    b.box((st(11.0), 0, -0.30), (0.26, 0.05, 0.18), PAINT_METAL)
    # nose-gear and main-gear doors as shallow blisters (closed)
    b.box((st(3.3), 0, -0.64), (0.9, 0.36, 0.06))
    for s_ in (1, -1):
        b.box((st(7.0), s_ * 0.42, -0.52), (1.1, 0.30, 0.08))
    # strobe / position lights
    b.box((st(5.6), 0, -0.60), (0.12, 0.10, 0.06), PAINT_LIGHT)
    b.box((st(14.35), 0, 0.42), (0.10, 0.08, 0.08), PAINT_LIGHT)


def nacelle(b):
    """AE3007H engine on top of the rear fuselage: lip, dark duct, the nacelle, nozzle, and the fairing under it."""
    b.group = G_NAC
    z = NAC
    # duct (dark) ending in the fan face's back wall
    b.loft([ring_x(NAC_LIP + 0.95, 0.38, z), ring_x(NAC_LIP + 0.05, 0.43, z)], PAINT_BLACK, cap_start=True, cap_end=False)
    prof = [(0.05, 0.43), (0.0, 0.47), (0.06, 0.52), (0.30, 0.57), (1.0, 0.61), (2.2, 0.62), (3.6, 0.59),
            (4.8, 0.52), (5.8, 0.43), (6.4, 0.37)]
    b.loft([ring_x(NAC_LIP + o, r, z) for o, r in prof], cap_start=False, cap_end=False)
    # nozzle: a metal lip and the dark inside
    b.loft([ring_x(NAC_LIP + 6.4, 0.37, z), ring_x(NAC_LIP + 6.42, 0.31, z)], PAINT_METAL, cap_start=False, cap_end=False)
    b.loft([ring_x(NAC_LIP + 6.42, 0.31, z), ring_x(NAC_LIP + 5.9, 0.28, z)], PAINT_BLACK, cap_start=False, cap_end=True)
    # exhaust cone
    b.loft([ring_x(NAC_LIP + 6.0, 0.16, z, seg=12), ring_x(NAC_LIP + 6.5, 0.05, z, seg=12)], PAINT_METAL)
    # the hump that carries the nacelle on the fuselage
    b.group = G_FAIRING
    def hring(s, w, z0, z1, n=12):
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), z0 + (z1 - z0) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)][::-1] + [(st(s), -w * 0.9, z0 - 0.15), (st(s), w * 0.9, z0 - 0.15)][::-1]
    b.loft([hring(7.9, 0.08, 0.60, 0.70), hring(8.6, 0.36, 0.55, 0.85), hring(10.5, 0.40, 0.50, 0.95),
            hring(12.4, 0.34, 0.44, 0.90), hring(13.6, 0.22, 0.40, 0.85)])
    b.group = 0


def wings(b):
    b.group = G_WING
    for s_ in (1, -1):
        surface(b, [wing_sec(s_, y) for y in (0.0, 0.8, 4.0, 8.0, 12.0, WING_HC_Y)])
    # wing-to-fuselage fairing on the spine
    def fr(s, w, zt, n=12):
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), WING_Z - 0.10 + (zt - WING_Z + 0.10) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.loft([fr(4.9, 0.25, 0.95), fr(5.6, 0.62, 1.02), fr(6.8, 0.70, 1.02), fr(7.9, 0.55, 0.92), fr(8.6, 0.10, 0.78)])
    b.group = 0


def tail(b):
    b.group = G_TAIL
    for s_ in (1, -1):
        surface(b, [tail_sec(s_, r) for r in (-0.25, 0.6, 1.3, TAIL_HC)])
    b.group = 0


def housecolor(b):
    """Team colour: the outer wing panels (with their tip caps), the V-tail's outer third and a band round the
    nacelle, all real geometry (no coplanar decals)."""
    b.group = G_WING
    for s_ in (1, -1):
        surface(b, [wing_sec(s_, WING_HC_Y), wing_sec(s_, 18.0), wing_sec(s_, WING_TIP_Y)])
    b.group = G_TAIL
    for s_ in (1, -1):
        surface(b, [tail_sec(s_, TAIL_HC), tail_sec(s_, 2.5), tail_sec(s_, TAIL_LEN)])
    b.group = G_NAC
    b.loft([ring_x(NAC_LIP + o, r + 0.025, NAC) for o, r in ((1.45, 0.615), (2.1, 0.62), (2.75, 0.615))],
           cap_start=False, cap_end=False)
    b.group = 0


def fan(b):
    """The fan face in the intake (mesh PROPELLER: the original's animation spins this bone about the long axis)."""
    z = NAC
    b.loft([ring_x(FAN_S - 0.22, 0.02, z, seg=12), ring_x(FAN_S - 0.12, 0.10, z, seg=12),
            ring_x(FAN_S + 0.05, 0.15, z, seg=12)], PAINT_METAL, cap_start=True, cap_end=True)
    nb = 16
    for k in range(nb):
        a = 2 * math.pi * k / nb
        ca, sa = math.cos(a), math.sin(a)
        r0, r1 = 0.13, 0.385
        tw = 0.10    # blade twist: chord along x leans, so the face reads as a fan
        pts = [(st(FAN_S - tw), r0 * ca - 0.05 * sa, z + r0 * sa + 0.05 * ca),
               (st(FAN_S + tw), r0 * ca + 0.05 * sa, z + r0 * sa - 0.05 * ca),
               (st(FAN_S + tw * 0.6), r1 * ca + 0.09 * sa, z + r1 * sa - 0.09 * ca),
               (st(FAN_S - tw * 0.6), r1 * ca - 0.09 * sa, z + r1 * sa + 0.09 * ca)]
        plate(b, pts, 0.025, PAINT_METAL)


# ============================================================================================ export helpers
def chassis_matrix():
    """CHASSIS bone frame -> model frame (the meshes are built in the bone's frame)."""
    piv = w3dwrite.world_pivots([dict(p) for p in orig.pivots])
    c = next(p for p in piv if p["name"].upper() == "CHASSIS")
    q = c["wq"]
    return Matrix.Translation(c["wt"]) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()


def _chunk(cid, payload, cont=False):
    return struct.pack("<II", cid, len(payload) | (0x80000000 if cont else 0)) + payload


def orig_anim():
    """The original's animation, read like its bone table: (version, frames, rate, channels), channels =
    [(pivot, type, first, last, vector length, keys)]."""
    d = open(ORIG_PATH, "rb").read()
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
                    n = (lf - ff + 1) * vl          # EA's chunks carry a few padding bytes after the keys
                    chans.append((pv, fl, ff, lf, vl, list(struct.unpack_from(f"<{n}f", d, p + 20))))
                p += 8 + s_
            res = (ver, nf, fr, chans)
        off += 8 + sz
    return res


def build_anim():
    """Our animation chunk (0x200) with the original's motion: the CHASSIS orbit (translation and turn, taken over
    as read, like the bones, its translation widened ORBIT times about the circle's centre) and the PROPELLER spin,
    written again as an even turn about the bone's z (the fan)."""
    ver, nf, fr, chans = orig_anim()
    nm = NAME.encode("latin-1") + b"\0" * (16 - len(NAME))
    body = _chunk(0x201, struct.pack("<I", ver) + nm + nm + struct.pack("<II", nf, fr))
    prop = next(i for i, p in enumerate(orig.pivots) if p["name"].upper() == "PROPELLER")
    for pv, fl, ff, lf, vl, keys in chans:
        if pv == prop and fl == 6:
            a0 = 2 * math.atan2(keys[2], keys[3])
            a1 = 2 * math.atan2(keys[6], keys[7])
            step = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            keys = []
            for k in range(lf - ff + 1):
                a = a0 + step * k
                keys += [0.0, 0.0, math.sin(a / 2), math.cos(a / 2)]
        elif fl <= 2 and ORBIT != 1.0:
            # a frame outside a channel's range is at the bind pose (offset 0): fill those frames in, then scale the
            # whole loop about the middle of its range (the circle's centre on this axis)
            full = [keys[f - ff] if ff <= f <= lf else 0.0 for f in range(nf)]
            c = (max(full) + min(full)) / 2
            keys = [c + ORBIT * (v - c) for v in full]
            ff, lf = 0, nf - 1
        body += _chunk(0x202, struct.pack("<6H", ff, lf, vl, fl, pv, 0) + struct.pack(f"<{len(keys)}f", *keys))
    return [_chunk(0x200, body, True)]


def copy_animation(path):
    """Puts the animation into our file right after the hierarchy (0x100), where EA's file has it (the loader needs
    the hierarchy before the animation)."""
    anims = build_anim()
    data = open(path, "rb").read()
    cid, sz = struct.unpack_from("<II", data, 0)
    assert cid == 0x100, "hierarchy first"
    n = 8 + (sz & 0x7FFFFFFF)
    with open(path, "wb") as f:
        f.write(data[:n] + b"".join(anims) + data[n:])
    return len(anims)


# ============================================================================================ main
def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-rq4")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    bo = Builder("CHASSIS")
    fuselage(bo)
    nacelle(bo)
    wings(bo)
    tail(bo)
    fa = Builder("PROPELLER")
    fan(fa)
    hc = Builder("HOUSECOLOR01")
    housecolor(hc)
    objs = [b.to_object(M, cleanup=False) for b in (bo, fa, hc)]

    rmlib.atlas_unwrap(objs)
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=Z_AX - 2.9 * S, zmax=Z_AX + 5.2 * S)
    geo = dict(S=S, pivot=[X_NOSE, 0.0, Z_AX], G=-4.0, nac=NAC, nac_lip=NAC_LIP, nac_end=NAC_END,
               wing_le=[WING_ROOT_LE, 0.040], wing_c=[WING_ROOT_C, WING_TIP_C, WING_TIP_Y], wing_z=WING_Z,
               wing_hc=WING_HC_Y, tail_dih=TAIL_DIH, tail_len=TAIL_LEN, fan_s=FAN_S)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    for name, var in {"RM_RQ4": "new", "RM_RQ4HC": "hc"}.items():
        img = rq4_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(objs, 38.0)
    cm = chassis_matrix()
    parts = [dict(object=objs[0], name="CHASSIS", bone="CHASSIS", kind="body", texture="RM_RQ4.tga", transform=cm),
             dict(object=objs[1], name="PROPELLER", bone="PROPELLER", kind="body", texture="RM_RQ4.tga", transform=cm),
             dict(object=objs[2], name="HOUSECOLOR01", bone="HOUSECOLOR01", kind="housecolor", texture="RM_RQ4HC.tga",
                  transform=cm)]
    path = os.path.join(out_w3d, "avspydrone.w3d")
    n = rmlib.export_w3d(path, NAME, orig.pivots, parts)
    na = copy_animation(path)
    per = {o.name: rmlib.triangles([o]) for o in objs}
    print(f"avspydrone: {n} triangles {per}, {na} animation(s) copied")
    with open(os.path.join(args.out, "build-report-rq4.txt"), "w") as f:
        f.write(f"RQ-4 Global Hawk for the Spy Drone: {S} game units per metre, orbit widened {ORBIT}x\n")
        f.write(f"avspydrone {n} (" + ", ".join(f"{k} {v}" for k, v in per.items()) + f"); animation chunks copied: {na}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "rq4.blend"))


main()
