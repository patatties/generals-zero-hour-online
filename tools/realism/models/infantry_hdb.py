"""HD proposal B: EA's infantry design rebuilt at the 2003 set's detail (realism mod, alternative proposal):

    blender -b --factory-startup --python infantry_hdb.py -- --unit <ranger|...> --orig <dir> --out <dir>
            [--size 2048] [--samples 48]

Where infantry_hd.py keeps EA's own low-poly skin and texture, this builds each soldier anew with the 2003 set's
body and kit (hands, face, vest, pouches, straps, boots; infantry.py), but dressed as EA dressed him: EA's colours,
EA's headgear and EA's team-colour places, with the same real weapon as the 2003 set. EA's models, skeletons,
attack animation and PICKBOX as in the unit's 2003 script (inf_<unit>.py); texture ZHCA_HB_<Unit>.tga.
"""
import importlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import infantry  # noqa: E402
import infantry_paint as ip  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import us_palette, pla_palette  # noqa: E402
from soldier import *  # noqa: E402,F401,F403


def _band(P):
    return (np.floor(P[..., 2] / 0.14) % 4).astype(int)


def camo_eastripes(P):
    """The RPG trooper's suit: EA's bands round the body, yellow, black, team colour, black."""
    cols = np.array([(0.80, 0.66, 0.10), (0.09, 0.08, 0.07), (0.80, 0.20, 0.15), (0.09, 0.08, 0.07)], np.float32)
    return cols[_band(P)]


def team_eastripes(P):
    return _band(P) == 2


ip.CAMO["eastripes"] = camo_eastripes

SILVER = dict(col=(0.70, 0.72, 0.76), gloss=0.55)
VISOR = dict(col=(0.10, 0.42, 0.48), gloss=0.9)


# ------------------------------------------------------------------------------------------- EA's paint
# the materials that take EA's paint (clothes, gear, headgear); skin, soles, weapons and props keep the palette
TRANSFER = (MAT_UNIFORM, MAT_TEAM, MAT_TEAM2, MAT_GEAR, MAT_STRAP, MAT_HELMET, MAT_PAD, MAT_GLOVE, MAT_BOOT, MAT_CLOTH)
GUN_BONES = ("BONE-GUN", "BONE_GUN", "BONE_WARHEAD", "BONE_GUNCLIP", "BONE_CLIP", "BONE-CLIP")


def _ea_surface(skn, skl):
    """EA's model at its bind pose (model space): triangles, their UVs, EA's bone per triangle and the texture
    name per triangle; skin and rigid sub-objects, without muzzle flashes, hidden parts and the weapon."""
    import w3dskin
    hier, piv = w3dskin.read_skeleton(skl)
    bind = w3dskin.pose(piv)
    names = [p["name"].upper() for p in piv]
    meshes, hlod = w3dskin.read_meshes(skn)
    sub_bone = {n.split(".", 1)[-1].upper(): b for b, n in (hlod["subs"] if hlod else [])}
    V, UV, T, B, TX = [], [], [], [], []
    for m in meshes:
        nm = m["name"].upper()
        if "MUZZLEFX" in nm or m.get("attr", 0) & 0x1000 or not m.get("tex") or not m.get("uv") or not m.get("tris"):
            continue
        inf = m["inf"] or [sub_bone.get(nm, 0)] * len(m["verts"])
        vs, _ = w3dskin.to_model(m["verts"], None, inf, bind)
        o = len(V)
        V += vs
        UV += m["uv"]
        for t in m["tris"]:
            if any(names[inf[i]] in GUN_BONES for i in t):
                continue
            T.append(tuple(o + i for i in t))
            B.append(inf[t[0]])
            TX.append(m["tex"][0])
    return V, UV, T, B, TX


def _load_tex(name, dirs):
    import bpy
    base = os.path.splitext(name)[0].lower()
    for d in dirs:
        for root, _, files in os.walk(d):
            for f in files:
                b, e = os.path.splitext(f)
                if b.lower() == base and e.lower() in (".tga", ".dds"):
                    img = bpy.data.images.load(os.path.join(root, f))
                    w, h = img.size
                    px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)
                    bpy.data.images.remove(img)
                    return px                       # bottom row first, as Blender's UVs read it
    print("EA texture not found:", name, flush=True)
    return None


def _kmeans(x, k, it=10):
    c = x[np.linspace(0, len(x) - 1, k).astype(int)].copy()
    for _ in range(it):
        lab = np.argmin(((x[:, None] - c[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if (lab == j).any():
                c[j] = np.median(x[lab == j], 0)
    return c, lab


def ea_paint_hook(skn, skl, texdirs, mats=TRANSFER, k=3):
    """geo_hook for infantry.run: every texel of the given materials takes EA's paint at the nearest point of
    EA's own model (its texture through its UVs; alpha below 1 = team colour), then, per material and EA bone,
    the colours are reduced to k flat tones (EA's shading painted into its texture goes; ours comes from the bake)."""
    def hook(maps, rig, a):
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        from mathutils.geometry import barycentric_transform
        V, UV, T, B, TX = _ea_surface(skn, skl)
        tex = {n: _load_tex(n, texdirs) for n in set(TX)}
        tree = BVHTree.FromPolygons([Vector(v) for v in V], T)
        cov = maps["coverage"][..., 0] > 0.5
        mat = np.clip(np.rint(maps["ids"][..., 1] * 64), 0, 63).astype(int)
        sel = cov & np.isin(mat, list(mats))
        pos = maps["pos"]
        ys, xs = np.nonzero(sel)
        cols = np.zeros((len(ys), 3), np.float32)
        team = np.zeros(len(ys), bool)
        bone = np.zeros(len(ys), int)
        for n, (y, x) in enumerate(zip(ys, xs)):
            p = Vector(pos[y, x])
            loc, _, fi, _ = tree.find_nearest(p)
            if loc is None:
                continue
            t = T[fi]
            uv = barycentric_transform(loc, Vector(V[t[0]]), Vector(V[t[1]]), Vector(V[t[2]]),
                                       Vector((*UV[t[0]], 0)), Vector((*UV[t[1]], 0)), Vector((*UV[t[2]], 0)))
            img = tex[TX[fi]]
            if img is None:
                continue
            h, w = img.shape[:2]
            px = img[int(uv.y * h) % h, int(uv.x * w) % w]
            cols[n] = px[:3]
            team[n] = px[3] < 0.99
            bone[n] = B[fi]
        out = np.zeros(pos.shape[:2] + (3,), np.float32)
        tout = np.zeros(pos.shape[:2], bool)
        m_of = mat[ys, xs]
        for key in set(zip(m_of.tolist(), bone.tolist())):
            g = (m_of == key[0]) & (bone == key[1])
            x = cols[g]
            kk = min(k, max(1, len(x) // 40))
            c, lab = _kmeans(x, kk)
            tm = np.array([team[g][lab == j].mean() > 0.5 if (lab == j).any() else False for j in range(kk)])
            out[ys[g], xs[g]] = c[lab]
            tout[ys[g], xs[g]] = tm[lab]
        print(f"EA paint: {len(ys)} texels from {skn}, {tout.sum()} team", flush=True)
        return dict(base_over=out, team_over=tout, over_sel=sel)
    return hook


# ------------------------------------------------------------------------------------------- EA's headgear
def hood(sk, info, mat=MAT_CLOTH):
    """EA's open hood: over the crown, the ears and the back of the neck, the face free."""
    H = info["H"]
    hc = info["head_c"]
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(hc + Vector((-0.022 * H, 0, 0.026 * H)), 0.128 * H, 0.122 * H, 0.138 * H, seg=14, rings=7, z0=-0.45,
                 z1=1.0, squash_top=0.92)
    sk.ellipsoid(hc + Vector((-0.050 * H, 0, -0.085 * H)), 0.092 * H, 0.118 * H, 0.105 * H, seg=12, rings=5)
    sk.on(bone="chest")
    nz = info["sh_z"] + (hc.z - info["sh_z"]) * 0.22
    sk.ellipsoid(Vector((info["cx"](nz) - 0.01 * H, 0, nz)), 0.12 * H, 0.16 * H, 0.06 * H, seg=14, rings=3)
    sk.on(bone="head")


def closed_helmet(sk, info, mat=MAT_HELMET, visor=MAT_OPTIC):
    """EA's Ranger / Missile Defender helmet: a closed shell down to the jaw, a dark visor across the eyes."""
    H = info["H"]
    hc = info["head_c"]
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(hc + Vector((-0.010 * H, 0, 0.018 * H)), 0.132 * H, 0.118 * H, 0.146 * H, seg=16, rings=8, z0=-0.62,
                 z1=1.0, squash_top=0.94, front=0.04)
    sk.group = visor
    sk.ellipsoid(hc + Vector((0.030 * H, 0, 0.012 * H)), 0.112 * H, 0.112 * H, 0.042 * H, seg=16, rings=3, front=0.10)


def ushanka(sk, info, mat=MAT_TEAM):
    """EA's Red Guard cap: a fur winter cap with the front turned up and the ear flaps down."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.008 * H, 0, 0.050 * H))
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(c, 0.132 * H, 0.122 * H, 0.118 * H, seg=14, rings=6, z0=-0.30, z1=1.0, squash_top=0.80)
    sk.ellipsoid(c + Vector((0.040 * H, 0, -0.010 * H)), 0.112 * H, 0.130 * H, 0.045 * H, seg=14, rings=2, front=0.12)
    for side in (1, -1):
        sk.ellipsoid(c + Vector((-0.010 * H, side * 0.118 * H, -0.085 * H)), 0.050 * H, 0.022 * H, 0.075 * H, seg=8,
                     rings=4)


# ------------------------------------------------------------------------------------------- USA
def ranger(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    closed_helmet(sk, info)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR)
    kit.elbow_pads(sk, body, rig, mat=MAT_PAD)
    info["gun"] = kit.rifle_m16a2(sk, rig)
    return info


RANGER = us_palette(skin=(0.70, 0.52, 0.40),
                    uniform=(0.15, 0.42, 0.52),            # EA's blue-green
                    MAT_HELMET=SILVER, MAT_OPTIC=VISOR,
                    MAT_GLOVE=dict(col=(0.80, 0.52, 0.22)),   # EA's tan gloves
                    MAT_BOOT=dict(col=(0.34, 0.19, 0.13)),
                    MAT_GEAR=dict(col=(0.46, 0.30, 0.17), tint=0.1),   # brown pouches
                    MAT_STRAP=dict(col=(0.30, 0.20, 0.13)),
                    MAT_PAD=dict(col=(0.62, 0.63, 0.66)))


def missiledefender(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    closed_helmet(sk, info)
    kit.knee_pads(sk, body, rig, mat=MAT_TEAM)
    kit.shoulder_patch(sk, body, rig, "l", mat=MAT_TEAM2)
    kit.shoulder_patch(sk, body, rig, "r", mat=MAT_TEAM2)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR)
    kit.prop_box(sk, rig, "BONE_PACK", (0.1, -1.3, -1.0), (0.9, 1.1, 0.9), MAT_GEAR, grow=1.35)
    kit.prop_box(sk, rig, "BONE_SIDEBAG", (-0.4, -1.0, -1.2), (0.6, 1.0, 1.1), MAT_GEAR, grow=1.1)
    info["gun"] = kit.launcher_javelin_2003(sk, rig)
    return info


MISSILEDEFENDER = us_palette(skin=(0.62, 0.45, 0.34),
                             uniform=(0.27, 0.45, 0.19),   # EA's green suit
                             MAT_HELMET=SILVER, MAT_OPTIC=VISOR,
                             MAT_GLOVE=dict(col=(0.22, 0.30, 0.15)),
                             MAT_BOOT=dict(col=(0.30, 0.24, 0.14)),
                             MAT_GEAR=dict(col=(0.40, 0.29, 0.18), tint=0.1),
                             MAT_STRAP=dict(col=(0.18, 0.20, 0.12)))


# ------------------------------------------------------------------------------------------- China
def redguard(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    ushanka(sk, info, mat=MAT_TEAM)                             # EA's team-coloured winter cap
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_TEAM2, size=0.7, bedroll=True)
    info["gun"] = kit.rifle_qbz95(sk, rig, bayonet=True)
    return info


REDGUARD = pla_palette(uniform=(0.34, 0.53, 0.20),             # EA's bright green
                       MAT_GLOVE=dict(team=True),              # EA's team-coloured hands
                       MAT_BOOT=dict(col=(0.16, 0.30, 0.48)),   # EA's blue boots
                       MAT_GEAR=dict(col=(0.20, 0.22, 0.16), tint=0.1),
                       MAT_STRAP=dict(col=(0.14, 0.15, 0.12)))


def tankhunter(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_pants=MAT_TEAM, sleeves="full", gloves=True)
    hood(sk, info, mat=MAT_TEAM2)                               # EA's team-coloured hood
    kit.eyepro(sk, info, mat=MAT_OPTIC)                         # and its pale goggles
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=1.2)
    info["gun"] = kit.launcher_pf89(sk, rig)
    return info


TANKHUNTER = pla_palette(uniform=(0.40, 0.56, 0.17),           # EA's green jacket
                         MAT_GLOVE=dict(col=(0.30, 0.22, 0.14)),
                         MAT_BOOT=dict(col=(0.30, 0.40, 0.16)),
                         MAT_OPTIC=dict(col=(0.45, 0.62, 0.78), gloss=0.8),
                         MAT_GEAR=dict(col=(0.38, 0.27, 0.16), tint=0.1),
                         MAT_STRAP=dict(col=(0.16, 0.16, 0.12)))


# ------------------------------------------------------------------------------------------- GLA
def rebel(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_UNIFORM, sleeves="full", gloves=True,
                         boot_h=0.18)
    gla.balaclava(sk, info, mat=MAT_TEAM)                       # EA's team-coloured hood
    gla.chest_rig(sk, body, info, mat=MAT_CLOTH, pouches=3, straps=MAT_CLOTH)   # EA's yellow
    kit.belt(sk, body, info, mat=MAT_CLOTH, pouches=MAT_GEAR, ifak=False)
    info["gun"] = gla.ak47(sk, rig)
    return info


def _gla(base, **over):
    p = dict(base)
    for k, v in over.items():
        p[globals()[k]] = v
    return p


def rebel_palette():
    base = importlib.import_module("inf_rebel").PALETTE
    return _gla(base, MAT_UNIFORM=dict(col=(0.10, 0.10, 0.11), tint=0.1),   # EA's black suit
                MAT_CLOTH=dict(col=(0.80, 0.68, 0.10), tint=0.08),           # EA's yellow
                MAT_GLOVE=dict(team=True), MAT_BOOT=dict(team=True),
                MAT_GEAR=dict(col=(0.22, 0.20, 0.16)))


def rpgtrooper(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_UNIFORM, sleeves="full", gloves=False,
                         boot_h=0.18)
    gla.shemagh(sk, info, mat=MAT_CLOTH, style="turban")       # EA's cream turban
    kit.hair(sk, info, style="beard")
    gla.chest_rig(sk, body, info, mat=MAT_TEAM2, pouches=2, straps=MAT_TEAM2)
    gla.rocket_bag(sk, body, info, mat=MAT_GEAR, n=2)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    info["gun"] = gla.rpg7(sk, rig)
    return info


def rpg_palette():
    base = importlib.import_module("inf_rpgtrooper").PALETTE
    return _gla(base, MAT_UNIFORM=dict(camo="eastripes", teamfn=team_eastripes),
                MAT_CLOTH=dict(col=(0.86, 0.80, 0.66), tint=0.1),
                MAT_GEAR=dict(col=(0.30, 0.22, 0.15), tint=0.1),
                MAT_BOOT=dict(col=(0.34, 0.20, 0.13)))


UNITS = {
    "ranger": (ranger, lambda: RANGER),
    "missiledefender": (missiledefender, lambda: MISSILEDEFENDER),
    "redguard": (redguard, lambda: REDGUARD),
    "tankhunter": (tankhunter, lambda: TANKHUNTER),
    "rebel": (rebel, rebel_palette),
    "rpgtrooper": (rpgtrooper, rpg_palette),
}


def _pop(argv, flag, default=None):
    if flag not in argv:
        return default
    i = argv.index(flag)
    v = argv[i + 1]
    del argv[i:i + 2]
    return v


# ------------------------------------------------------------------------------------------- the rest: EA's paint
# (the 2003 build where it fits EA's design; here the ones whose headgear or garments differ from EA's)
MAT_PANTS = MAT_HELMET     # as the GLA scripts: no helmet, its slot carries the trousers
MAT_COAT = MAT_HELMET


def b_pilot(sk, rig):
    body = so.Body(rig, bulk=0.97)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.flight_helmet(sk, info, mat=MAT_HELMET, visor=MAT_GLASS)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.handheld_radio(sk, rig, "BONE_RDO", (-0.5, -0.2, -1.1), (0.5, 0.4, 1.5))
    return info


def b_burton(sk, rig):
    body = so.Body(rig, bulk=1.05)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.plate_carrier(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, front_mags=3, radio=True)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, holster=True)
    kit.prop_box(sk, rig, "BONE_BOMBPACK", (-0.7, -0.9, 0.0), (0.7, 1.0, 0.9), MAT_GEAR, grow=1.5)
    kit.knife(sk, rig, "BONE_KNIFE", (-3.2, -0.4, 0.1), (2.8, 0.4, 0.3))
    info["gun"] = kit.carbine_m4(sk, rig)
    return info


def b_hacker(sk, rig):
    body = so.Body(rig, bulk=0.94)
    info = so.build_body(sk, body, sleeves="full", gloves=False)
    hood(sk, info, mat=MAT_CLOTH)
    kit.eyepro(sk, info)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=0.9)
    kit.rugged_laptop(sk, rig, "BONE_CASE_MAIN", "BONE_CASE_LID", (-2.7, -1.4, -0.5), (2.7, 1.3, 0.4),
                      (-2.8, 0.0, 0.0), (2.7, 2.7, 0.0), mat=MAT_FURN)
    kit.whip_antenna(sk, rig, "BONE_ANT_BOT", "BONE_ANT_TOP")
    kit.flat_panel_antenna(sk, rig, "BONE_SATCOM", (-0.3, -1.6, -2.7), (0.7, 1.4, 2.9))
    return info


def b_blacklotus(sk, rig):
    body = so.Body(rig, bulk=0.90)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    hood(sk, info, mat=MAT_CLOTH)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=2, radio=False)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, holster=True, ifak=False)
    kit.rugged_laptop(sk, rig, "BONE_CASE", "BONE_CASELID", (-2.9, -1.6, -0.7), (2.9, 1.6, 0.4),
                      (-3.1, 0.0, 0.0), (2.8, 3.2, 0.0), mat=MAT_BLACK)
    kit.dish_on_mast(sk, rig, "BONE_COMSAT", (-0.2, -1.5, -0.2), (0.7, 1.5, 5.5))
    return info


def b_terrorist(sk, rig):
    body = so.Body(rig, bulk=0.95)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="full", gloves=False, boot_h=0.12)
    gla.balaclava(sk, info, mat=MAT_CLOTH)
    gla.explosive_vest(sk, body, info, mat=MAT_TEAM, charges=MAT_TUBE, wires=MAT_BLACK)
    return info


def b_hijacker(sk, rig):
    body = so.Body(rig, bulk=0.94)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="full", gloves=True, boot_h=0.10)
    kit.cap(sk, info, mat=MAT_CLOTH, style="ball")
    gla.shemagh(sk, info, mat=MAT_CLOTH, style="scarf")
    gla.long_coat(sk, body, rig, info, mat=MAT_UNIFORM, length=0.45)
    gla.satchel(sk, body, info, mat=MAT_GEAR, side=-1, size=1.2)
    return info


def b_jarmenkell(sk, rig):
    body = so.Body(rig, bulk=0.97)
    info = so.build_body(sk, body, mat_shirt=MAT_COAT, mat_pants=MAT_UNIFORM, sleeves="full", gloves=True, boot_h=0.24)
    hood(sk, info, mat=MAT_CLOTH)
    kit.hair(sk, info, style="beard")
    gla.bandolier(sk, body, info, mat=MAT_TEAM, side=1)
    gla.long_coat(sk, body, rig, info, mat=MAT_COAT, length=0.42)
    gla.scarf_tail(sk, body, rig, info, mat=MAT_TEAM2)
    info["gun"] = gla.svd(sk, rig)
    return info


def b_worker(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="rolled", gloves=True, boot_h=0.20)
    hood(sk, info, mat=MAT_CLOTH)
    gla.waistcoat(sk, body, info, mat=MAT_TEAM, open_front=True)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    return info


BUILDS = dict(pilot=b_pilot, burton=b_burton, hacker=b_hacker, blacklotus=b_blacklotus, terrorist=b_terrorist,
              hijacker=b_hijacker, jarmenkell=b_jarmenkell, worker=b_worker)
# palette entries the EA paint does not reach (props): {unit: {MAT: spec}}
PAL_OVER = dict(hacker={MAT_FURN: dict(col=(0.98, 0.80, 0.22), tint=0.0, gloss=0.4)},   # EA's yellow case
                pilot={MAT_GLASS: dict(col=(0.08, 0.08, 0.10), gloss=0.9)})



def main():
    """--unit <u> [--eatex <EA texture dirs;...>, default <orig>/../Textures] [--ea 0|1]: units of UNITS use their own build and palette
    (EA's colours by hand); any other unit uses its 2003 build with EA's paint transferred (--ea 1, the default
    for them), which needs --eatex."""
    argv = sys.argv
    unit = _pop(argv, "--unit")
    eatex = _pop(argv, "--eatex", "")
    ea = _pop(argv, "--ea", None)
    orig = argv[argv.index("--orig") + 1]
    if not eatex:                           # build.ps1 extracts EA's textures beside the models (<orig>\..\Textures)
        eatex = os.path.join(os.path.dirname(os.path.normpath(orig)), "Textures")
    if unit.startswith("mob") and unit[3:].isdigit():
        spec = dict(importlib.import_module("inf_mob").spec(int(unit[3:])))
    else:
        spec = dict(importlib.import_module("inf_" + unit).SPEC)
    if unit in UNITS:
        build, pal = UNITS[unit]
        spec.update(build=build, palette=pal())
    if unit in BUILDS:                      # EA's paint, our own build (headgear as EA's)
        spec.update(build=BUILDS[unit])
    if unit in PAL_OVER:
        spec["palette"] = {**spec["palette"], **PAL_OVER[unit]}
    if (ea == "1") or (ea is None and unit not in UNITS):
        first = spec["models"][0]
        spec["geo_hook"] = ea_paint_hook(infantry.find(orig, first["skn"] + ".w3d"),
                                         infantry.find(orig, first["skl"] + ".w3d"), [d for d in eatex.split(";") if d])
    if "geo_hook" in spec:                  # every material the EA paint covers must be known to the palette
        spec["palette"] = {**{m: dict(col=(0.5, 0.5, 0.5)) for m in TRANSFER}, **spec["palette"]}
    Unit = "".join(w.capitalize() for w in unit.split("_"))[:10]
    spec.update(unit="hb_" + unit, texture=f"ZHCA_HB_{Unit}.tga")
    infantry.run(spec)


if __name__ == "__main__":
    main()
