"""F-22A Raptor for the realism mod: replaces the look of the USA Raptor (AmericaJetRaptor, CINE_, Lazr_, SupW_,
Boss_) and the Airforce general's King Raptor (AirF_AmericaJetRaptor, AVRaptorAG).

    blender -b --factory-startup --python f22.py -- --orig <dir with avraptor*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avraptor.w3d, avraptor_d.w3d (REALLYDAMAGED), avraptor_d1b.w3d (RUBBLE: falling, the left wing
gone), avraptor_d1.w3d (the hulk AmericaJetRaptorHulk), avraptor_d2/_d3/_d4.w3d (debris of OCL_RaptorDeath*: the
left fin, the right stabilator, the left wing), avraptorag.w3d and avraptorag_d.w3d (the King Raptor),
<out>/Art/Textures/RM_F22*.dds and <out>/build-report-f22.txt. avraptor_m (the missile) is not touched. The W3D
files keep the original names and bones (read from --orig, written back unchanged): contrails (WINGTIP01/02),
afterburners (sub-objects BURNERFX01/02 on their bones, shown with JETAFTERBURNER), lens flares (ENGINE01/02),
smoke (SMOKE01/02), the missile launch point (WEAPONA01) and the team colour (HOUSECOLOR01).

Built in metres (x forward, origin at the nose tip, stations s = metres aft of it; y left; z up from the engine
axis) and scaled by S game units per metre: real length 18.92 m, span 13.56 m. S = 2.55 (the common aircraft
curve S = 2.80 * (D/15)^-0.4 with D = 18.9 m) makes it 48.2 units long and 34.6 wide (the Raptor: 35.6 x 26.3).
The airframe is scaled about the nozzles: the nozzle exits (station 17.70) stay on the BURNERFX bones (x -14.47), so
the nose reaches x 30.7 (EA's 19.1). The contrail bones (WINGTIP01/02, x -7.2, y +-13.1 = station 14.9, y +-5.15 m)
are now 1.6 m inboard of the tips, just behind the trailing edge; the flames sit at y +-1.58 (the bones +-1.1).
WEAPONA01 is just under the main bay. The debris pieces are cut from the same airframe and placed so that the OCL
offset puts them back where they were on it (no longer centred on their pivots).
The King Raptor (AVRaptorAG) is EA's same model scaled 1.097 about its chassis bone: ours is too (the same airframe
times K_AG), with four AIM-120 on external pylons, a darker scheme and checker fin bands.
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
import f22_paint  # noqa: E402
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

S = 2.55            # game units per metre (the aircraft curve 2.80 * (18.9/15)^-0.4)
X_BURNER = -14.47   # game x of the BURNERFX bones: the nozzle exits (station 17.70) sit on them
X_NOSE = round(X_BURNER + 17.70 * S, 2)   # game x of the nose tip: 30.67 (the Raptor's nose is at 19.07)
Z_AXIS = -0.05      # game z of the engine axis (the BURNERFX bones are at -0.056)
M = Matrix.Translation((X_NOSE, 0.0, Z_AXIS)) @ Matrix.Scale(S, 4)
# King Raptor: EA's AVRaptorAG is AVRaptor scaled K_AG about the chassis bone (moved from C_N to C_AG)
K_AG = 1.0968
C_N, C_AG = Vector((0.153, -0.033, -0.020)), Vector((0.533, -0.028, -0.010))
M_AG = Matrix.Translation(C_AG) @ Matrix.Scale(K_AG, 4) @ Matrix.Translation(-C_N)


def load(name):
    for f in os.listdir(args.orig):
        if f.lower() == name.lower() + ".w3d":
            return w3d.W3D(os.path.join(args.orig, f))
    raise FileNotFoundError(name)


FILES = ("AVRAPTOR", "AVRAPTOR_D", "AVRAPTOR_D1", "AVRAPTOR_D1B", "AVRAPTOR_D2", "AVRAPTOR_D3", "AVRAPTOR_D4",
         "AVRAPTORAG", "AVRAPTORAG_D")
orig = {n: load(n) for n in FILES}

# face groups
G_WING_L, G_WING_R, G_FIN_L, G_FIN_R, G_STAB_L, G_STAB_R, G_CANOPY, G_INTAKE, G_NOZZLE = 1, 2, 3, 4, 5, 6, 7, 8, 9
G_HC_TIP_L, G_HC_TIP_R, G_HC_FIN_L, G_HC_FIN_R, G_HC_STAB_L, G_HC_STAB_R = 40, 41, 42, 43, 44, 45
G_AG_PYLON = 20
G_AG_MSL = (21, 22, 23, 24)          # AIM-120: left outer, left inner, right inner, right outer
AG_ALL = {G_AG_PYLON, *G_AG_MSL}
STORES = {}
CANT = math.radians(28)              # the fins lean out 28 degrees


def st(s):
    return -s


# ============================================================================================ primitives
def bsec(s, w, zc, zt, zb, wt, wb):
    """Faceted body section: flat-ish bottom (half-width wb), a sharp chine (half-width w at height zc), sloped
    upper sides to a crown (half-width wt, top zt). Starts at the bottom centre, runs up the left (+y) side."""
    wl = 0.5 * (w + wb) + 0.12 * (w - wb)
    half = [(wb * 0.5, zb), (wb, zb + 0.06 * (zc - zb)), (wl, zb + 0.55 * (zc - zb)), (w, zc),
            (0.78 * w + 0.22 * wt, zc + 0.35 * (zt - zc)), (wt, zt - 0.07 * (zt - zc)), (wt * 0.5, zt)]
    pts = [(0.0, zb)] + half + [(0.0, zt)] + [(-y, z) for y, z in reversed(half)]
    return [(st(s), y, z) for y, z in pts]


def naca(t_c, xc):
    return 5 * t_c * (0.2969 * math.sqrt(xc) - 0.126 * xc - 0.3516 * xc ** 2 + 0.2843 * xc ** 3 - 0.1015 * xc ** 4)


XC = (0.0, 0.015, 0.05, 0.11, 0.20, 0.32, 0.45, 0.58, 0.71, 0.84, 0.94, 1.0)


def airfoil(le_s, chord, t, origin, thick):
    tc = t / chord
    up = [(xc, naca(tc, xc) * chord) for xc in XC]
    lo = [(xc, -naca(tc, xc) * chord) for xc in XC[-2:0:-1]]
    return [(st(le_s + xc * chord), origin[1] + thick[1] * d, origin[2] + thick[2] * d) for xc, d in up + lo]


def surface(b, secs, paint=PAINT_BODY):
    b.loft([airfoil(*s_) for s_ in secs], paint)


def revolve(b, nose_s, y, z, profile, seg=12, paint=PAINT_BODY):
    rings = [[(st(nose_s + off), y + r * math.cos(2 * math.pi * i / seg), z + r * math.sin(2 * math.pi * i / seg))
              for i in range(seg)] for off, r in profile]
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
FUSE = [  # station, chine half-width, chine z, top z, bottom z, crown half-width, bottom half-width
    (0.00, 0.03, 0.12, 0.15, 0.09, 0.02, 0.02), (0.6, 0.22, 0.10, 0.32, -0.08, 0.12, 0.10),
    (1.4, 0.42, 0.10, 0.52, -0.26, 0.22, 0.20), (2.4, 0.58, 0.12, 0.70, -0.42, 0.30, 0.28),
    (3.4, 0.70, 0.15, 0.82, -0.54, 0.34, 0.36), (4.4, 0.80, 0.18, 0.88, -0.62, 0.38, 0.42),
    (5.2, 0.92, 0.20, 0.92, -0.66, 0.42, 0.46), (6.0, 1.22, 0.22, 0.97, -0.70, 0.46, 0.55),
    (7.0, 1.56, 0.24, 1.00, -0.74, 0.50, 0.62), (8.2, 1.84, 0.24, 0.95, -0.76, 0.55, 0.70),
    (9.6, 1.92, 0.24, 0.87, -0.77, 0.62, 0.80), (11.0, 1.92, 0.22, 0.79, -0.75, 0.72, 0.90),
    (12.6, 1.87, 0.20, 0.69, -0.69, 0.85, 1.05), (14.2, 1.77, 0.16, 0.57, -0.59, 0.95, 1.20),
    (15.6, 1.68, 0.12, 0.45, -0.49, 1.05, 1.30), (16.6, 1.62, 0.08, 0.37, -0.41, 1.10, 1.32),
]
NOZ_Y = 0.62
NOZ_EXIT = 17.70    # (X_NOSE puts it on the BURNERFX bones)


def top_z(s):
    return float(np.interp(s, [r[0] for r in FUSE], [r[3] for r in FUSE]))


def fuselage(b):
    st_ = np.concatenate([np.linspace(0.0, 1.4, 5), np.arange(1.75, 16.61, 0.35)])
    cols = np.array(FUSE).T
    rows = [[float(np.interp(s, cols[0], col)) for col in cols[1:]] for s in st_]
    b.loft([bsec(float(s), *r) for s, r in zip(st_, rows)], cap_start=True, cap_end=True)
    # caret intakes under the chine (the leading-edge root extension overhangs them); raked mouth: the top outer
    # corner leads, the bottom and the inner edge trail
    def iring(s, yi, yot, yob, zt, zb, rake=0.0, inset=0.0):
        pts = [(yi + inset, zt - inset), (0.5 * (yi + yot), zt - inset), (yot - inset, zt - inset),
               (0.5 * (yot + yob) - inset, 0.5 * (zt + zb)), (yob - inset, zb + inset), (yi + inset, zb + inset)]
        out = []
        for y, z in pts:
            lag = rake * (0.55 * (zt - z) / (zt - zb) + 0.30 * (yot - y) / (yot - yi))
            out.append((s + lag, y, z))
        return out
    for s_ in (1, -1):
        b.group = G_INTAKE
        rings = [iring(5.25, 0.60, 1.48, 1.26, 0.13, -0.84, 0.9), iring(6.4, 0.60, 1.58, 1.33, 0.17, -0.86, 0.4),
                 iring(8.3, 0.60, 1.62, 1.36, 0.19, -0.84), iring(10.2, 0.60, 1.45, 1.22, 0.17, -0.74)]
        rings = [[(st(s), s_ * y, z) for s, y, z in r] for r in rings]
        b.loft(rings, cap_start=False, cap_end=True)
        # the dark duct: a plug set back behind the lip, with the same rake
        plug = [[(st(s + d), s_ * y, z) for s, y, z in iring(5.25, 0.60, 1.48, 1.26, 0.13, -0.84, 0.9, 0.07)]
                for d in (0.18, 0.55)]
        b.loft(plug, PAINT_BLACK)
        b.group = 0
    # tail booms beside the nozzles (the stabilator pivots)
    for s_ in (1, -1):
        b.prism_y([(st(14.8), -0.36), (st(17.3), -0.20), (st(17.45), 0.0), (st(17.3), 0.20), (st(14.8), 0.34)],
                  *sorted((s_ * 1.14, s_ * 1.62)))
    # 2-D thrust-vectoring nozzles: square-cut flaps, a dark throat
    def rect(s, y, hw, hh, ch=0.10):
        p = [(hw - ch, -hh), (hw, -hh + ch), (hw, hh - ch), (hw - ch, hh), (-hw + ch, hh), (-hw, hh - ch),
             (-hw, -hh + ch), (-hw + ch, -hh)]
        return [(st(s), y + a, b_) for a, b_ in p]
    b.group = G_NOZZLE
    for s_ in (1, -1):
        y = s_ * NOZ_Y
        b.loft([rect(16.2, y, 0.52, 0.40), rect(16.9, y, 0.52, 0.37), rect(NOZ_EXIT, y, 0.49, 0.25)], PAINT_METAL,
               cap_start=True, cap_end=False)
        b.loft([rect(NOZ_EXIT - 0.06, y, 0.43, 0.19, 0.06), rect(17.2, y, 0.43, 0.19, 0.06)], PAINT_BLACK)
    b.group = 0
    b.box((st(17.0), 0, 0.0), (1.0, 0.20, 0.30))                           # the keel between the nozzles
    # small antennas and probes
    for s_ in (1, -1):
        b.cyl((st(1.5), s_ * 0.40, 0.14), (st(1.62), s_ * 0.53, 0.14), 0.014, seg=5, paint=PAINT_METAL)
    b.box((st(10.4), 0, top_z(10.4) + 0.06), (0.35, 0.04, 0.14), PAINT_METAL)
    b.box((st(9.0), 0, -0.85), (0.30, 0.04, 0.12), PAINT_METAL)


def canopy(b):
    def cring(s, w, zt, n=20):
        zs = top_z(s) - 0.12
        return [(st(s), w * math.cos(math.pi * i / (n - 1)), zs + (zt - zs) * math.sin(math.pi * i / (n - 1)))
                for i in range(n)]
    b.group = G_CANOPY
    b.loft([cring(2.45, 0.05, top_z(2.45) - 0.06), cring(3.0, 0.30, 1.04), cring(3.7, 0.43, 1.28),
            cring(4.5, 0.47, 1.40), cring(5.3, 0.46, 1.40), cring(6.0, 0.41, 1.28), cring(6.7, 0.29, 1.10),
            cring(7.3, 0.08, 1.00)], PAINT_GLASS)
    b.group = 0


# wing planform: 42 degree leading edge, forward-swept trailing edge, clipped tips
def wing_le(y):
    return 8.0 + (abs(y) - 1.7) * 0.90


def wing_te(y):
    return 15.4 - (abs(y) - 1.7) * 0.30


def wing_z(y):
    return 0.20 - (abs(y) - 1.6) * 0.055


def wing_sec(s_, y, extra=0.0):
    le, te = wing_le(y), wing_te(y)
    c = te - le
    return (le, c, min(0.32, 0.05 * c) + extra, (0, s_ * y, wing_z(y)), (0, 0, 1))


Y_TIP_HC, Y_TIP = 5.75, 6.78


def wings(b):
    for s_, g in ((1, G_WING_L), (-1, G_WING_R)):
        b.group = g
        surface(b, [wing_sec(s_, y) for y in (1.5, 2.2, 2.9, 3.6, 4.3, 5.0, Y_TIP_HC)])
    b.group = 0


def fin_sec(s_, h):
    """Canted fin section h metres up the fin from its root on the body."""
    d = Vector((0, s_ * math.sin(CANT), math.cos(CANT)))
    n = Vector((0, s_ * math.cos(CANT), -math.sin(CANT)))
    o = Vector((0, s_ * 1.45, 0.42)) + d * h
    t = h / 2.6
    chord = 3.6 + (1.45 - 3.6) * t
    return (12.7 + h * 0.42, chord, 0.05 * chord, tuple(o), tuple(n))


H_FIN_HC, H_FIN = 1.80, 2.6


def stab_sec(s_, y, extra=0.0):
    le = 15.2 + (y - 1.55) * 0.84
    te = 18.85 - (y - 1.55) * 0.14
    c = te - le
    return (le, c, 0.05 * c + extra, (0, s_ * y, 0.0), (0, 0, 1))


Y_STAB_HC, Y_STAB = 3.70, 4.42


def tail(b):
    for s_, gf, gs in ((1, G_FIN_L, G_STAB_L), (-1, G_FIN_R, G_STAB_R)):
        b.group = gf
        surface(b, [fin_sec(s_, h) for h in (-0.15, 0.5, 1.15, H_FIN_HC)])
        b.group = gs
        surface(b, [stab_sec(s_, y) for y in (1.30, 1.9, 2.5, 3.1, Y_STAB_HC)])
    b.group = 0


def housecolor(b):
    """Team colour, real geometry: the outer wing panels, the fin tops (the top third) and the stabilator tips."""
    for s_, gw, gf, gs in ((1, G_HC_TIP_L, G_HC_FIN_L, G_HC_STAB_L), (-1, G_HC_TIP_R, G_HC_FIN_R, G_HC_STAB_R)):
        b.group = gw
        surface(b, [wing_sec(s_, Y_TIP_HC, 0.01), wing_sec(s_, Y_TIP, 0.01)])
        b.group = gf
        surface(b, [fin_sec(s_, H_FIN_HC), fin_sec(s_, H_FIN)])
        b.group = gs
        surface(b, [stab_sec(s_, Y_STAB_HC, 0.008), stab_sec(s_, Y_STAB, 0.008)])
    b.group = 0


# ============================================================================================ King Raptor stores
AIM120 = [(0.0, 0.0), (0.06, 0.06), (0.16, 0.095), (0.36, 0.125), (3.60, 0.125), (3.65, 0.08)]


def ag_stores(b):
    """Four AIM-120 on external pylons (the F-22's four wing hardpoints), chunky."""
    k = 0
    for s_ in (1, -1):
        for y in ((4.3, 2.9) if s_ > 0 else (2.9, 4.3)):
            le = wing_le(y)
            zb = wing_z(y) - min(0.32, 0.05 * (wing_te(y) - le)) / 2
            b.group = G_AG_PYLON
            ya, yb = sorted((s_ * y - 0.07, s_ * y + 0.07))
            b.prism_y([(st(le - 0.1), zb + 0.05), (st(le - 0.45), zb - 0.24), (st(le + 2.0), zb - 0.24),
                       (st(le + 2.4), zb + 0.05)][::-1], ya, yb)
            g = G_AG_MSL[k]
            k += 1
            b.group = g
            nose, z = le - 1.25, zb - 0.38
            STORES[g] = (nose, 3.65)
            revolve(b, nose, s_ * y, z, AIM120)
            fins_x(b, nose + 3.65 - 0.50, nose + 3.65 - 0.24, nose + 3.63, s_ * y, z, 0.125, 0.22)
            fins_x(b, nose + 1.25, nose + 1.45, nose + 1.68, s_ * y, z, 0.125, 0.17)
    b.group = 0


# ============================================================================================ effects
def burner(name, y, length, width):
    b = Builder(name)
    x0, x1 = st(NOZ_EXIT), st(NOZ_EXIT + length)
    uv = [(0.0, 0.287), (1.0, 0.287), (1.0, 0.763), (0.0, 0.763)]
    for a in (0, 90):
        ca, sa = math.cos(math.radians(a)) * width, math.sin(math.radians(a)) * width
        q = [(x0, y - ca, -sa), (x1, y - ca, -sa), (x1, y + ca, sa), (x0, y + ca, sa)]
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
    out_prev = os.path.join(args.out, "preview-f22")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    fu = Builder("FUSELAGE")
    fuselage(fu)
    canopy(fu)
    wi = Builder("WINGS")
    wings(wi)
    tail(wi)
    sto = Builder("STORES")
    ag_stores(sto)
    hc = Builder("HOUSECOLOR01")
    housecolor(hc)
    # bake order = f22_paint's OBJ_* ids
    body = [b.to_object(M, cleanup=False) for b in (fu, wi, sto, hc)]
    by = {o.name: o for o in body}
    flames = {n: burner(n, y, 2.4, 0.42).to_object(M, cleanup=False)
              for n, y in (("BURNERFX01", -NOZ_Y), ("BURNERFX02", NOZ_Y))}

    rmlib.atlas_unwrap(body)
    by["STORES"].location = (0, 0, -80)          # the King Raptor's stores: no shadows on the plain Raptor's wings
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=-4.0, zmax=8.0)
    by["STORES"].location = (0, 0, 0)
    bpy.context.view_layer.update()
    geo = dict(S=S, pivot=[X_NOSE, 0.0, Z_AXIS], G=-2.0, stores={str(k): v for k, v in STORES.items()},
               noz_y=NOZ_Y, noz_exit=NOZ_EXIT, cant=math.degrees(CANT))
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_HC_STAB_R, G_NOZZLE], hulk=[G_WING_L, G_FIN_L, G_STAB_R, G_CANOPY, G_NOZZLE])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    variants = {"RM_F22": "new", "RM_F22_D": "damaged", "RM_F22_D1": "hulk", "RM_F22HC": "hc",
                "RM_F22HC_D": "hc_damaged", "RM_F22AG": "ag", "RM_F22AG_D": "ag_damaged"}
    for name, var in variants.items():
        img = f22_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(body, 30.0)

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

    def model(fname, objs, tex, hc_tex, burners, xf=None, ag=False):
        pv = orig[fname].pivots
        names = [p["name"] for p in pv]
        bone = "CHASSIS01" if "CHASSIS01" in names else "CHASSIS"
        parts = ["FUSELAGE", "WINGS"] + (["STORES"] if ag else [])
        m = [dict(rmlib.mesh_data(objs[n], xf), name=n, bone=bone, kind="body", texture=tex + ".tga") for n in parts]
        m.append(dict(rmlib.mesh_data(objs["HOUSECOLOR01"], xf), name="HOUSECOLOR01", bone="HOUSECOLOR01",
                      kind="housecolor", texture=hc_tex + ".tga"))
        if burners:
            for n, f in flames.items():
                m.append(dict(rmlib.mesh_data(f, xf), name=n, bone=n, kind="fx", texture="EXTnkMzl01.tga"))
        m = [q for q in m if q["tris"]]
        tris = w3dwrite.write(os.path.join(out_w3d, fname.lower() + ".w3d"), fname, pv, m)
        return fname.lower(), tris

    def debris(fname, bone, keep, offset):
        """A piece flung off by OCL_RaptorDeath*: centred on the model origin so the OCL offset puts it back."""
        objs = variant(fname, keep=keep)
        xf = Matrix.Translation(-Vector(offset))
        m = [dict(rmlib.mesh_data(objs[n], xf), name=nm, bone=bone, kind="body", texture="RM_F22_D1.tga")
             for n, nm in (("WINGS", bone), ("HOUSECOLOR01", "TIP"))]
        m = [q for q in m if q["tris"]]
        return fname.lower(), w3dwrite.write(os.path.join(out_w3d, fname.lower() + ".w3d"), fname,
                                             orig[fname].pivots, m)

    report = [
        model("AVRAPTOR", variant("n", AG_ALL), "RM_F22", "RM_F22HC", True),
        # damaged: scorched, the right stabilator tip shot away
        model("AVRAPTOR_D", variant("d", AG_ALL | {G_HC_STAB_R}), "RM_F22_D", "RM_F22HC_D", True),
        # RUBBLE (falling): the left wing is gone (it flies off as AVRaptor_D4); no burner or WINGTIP01 bones
        model("AVRAPTOR_D1B", variant("r", AG_ALL | {G_WING_L, G_HC_TIP_L}), "RM_F22_D", "RM_F22HC_D", False),
        # hulk: also without the left fin (D2), the right stabilator (D3) and the canopy; burnt out
        model("AVRAPTOR_D1", variant("h", AG_ALL | {G_WING_L, G_HC_TIP_L, G_FIN_L, G_HC_FIN_L, G_STAB_R,
                                                    G_HC_STAB_R, G_CANOPY}), "RM_F22_D1", "RM_F22HC_D", False),
        debris("AVRAPTOR_D2", "VERTICALSTABILI", {G_FIN_L, G_HC_FIN_L}, (-7.999, 4.314, 2.86)),
        debris("AVRAPTOR_D3", "HORIZONTALSTABI", {G_STAB_R, G_HC_STAB_R}, (-12.822, -6.425, 0.234)),
        debris("AVRAPTOR_D4", "LEFTWING", {G_WING_L, G_HC_TIP_L}, (-5.598, 8.188, 0.04)),
        model("AVRAPTORAG", variant("ag"), "RM_F22AG", "RM_F22HC", True, M_AG, ag=True),
        # King Raptor damaged: the right stabilator tip and the left outer AIM-120 gone
        model("AVRAPTORAG_D", variant("agd", {G_HC_STAB_R, G_AG_MSL[0]}), "RM_F22AG_D", "RM_F22HC_D", True,
              M_AG, ag=True),
    ]
    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-f22.txt"), "w") as f:
        f.write(f"F-22A for the Raptor: {S} game units per metre (King Raptor x{K_AG})\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "f22.blend"))


main()
