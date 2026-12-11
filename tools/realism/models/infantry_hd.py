"""Real-units infantry: EA's soldiers refined in high detail (realism mod, Real-units on; the owner's choice "EA
verfijnd", proposal A of the 2026-12-10 review):

    blender -b --factory-startup --python infantry_hd.py -- --unit <ranger|...|mob1..5> --orig <dir with EA's models>
            [--eatex <EA texture dirs;...>, default <orig>/../Textures] [--hdtex <mod/hdtex's 4x upscales>]
            --out <dir> [--size 1024] [--samples 32] [--levels 2] [--mix 0.65]

The soldier stays EA's: EA's own skin mesh (its silhouette, proportions, UV layout and painted texture, team colour
where EA puts it), on EA's skeleton with EA's PICKBOX, every other EA sub-object kept as it is (flags, packs, the
Toxin tanks, the mob's pistols, AKs, molotovs and rocks). What changes:
  * geometry: EA's low-poly skin subdivided (Catmull-Clark mixed with a plain split, --mix, so the volumes keep
    EA's size instead of shrinking), each new vertex on the bone that weighs most; hands, feet and props (cases,
    boxes) take the plain split only, so they keep EA's shape instead of turning to points and blobs;
  * texture: EA's 64 x 64 texture at 512 x 512 from mod/hdtex's 4x AI upscale (Real-ESRGAN), with a fine fabric
    grain and sharpening; the team colour covers exactly EA's team texels (EA's mask, smooth edges);
  * weapon: where the unit has one, EA's box-shaped weapon parts (the triangles on the gun bones) give way to a real
    weapon of the kit (M16A2, Javelin, Barrett M82A1, M4, QBZ-95, PF-89, microgun, AK-47, RPG-7, SA-7, SVD), built,
    baked and painted as for the 2003 set, with its own texture and muzzle flash.

Output: <out>/Art/W3D/<skn>.w3d, <out>/Art/Textures/ZHCA_HD_<EA texture>.tga (body, 512; units sharing an EA texture
share it) and ZHCA_HD_<Unit>W.tga (weapon, 256), <out>/build-report-hd-<unit>.txt.
"""
import argparse, importlib, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
import rmlib  # noqa: E402
import soldier as so  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import infantry  # noqa: E402
import infantry_paint as ip  # noqa: E402
import w3dskin  # noqa: E402

BODY_TEX = 512
GUN_TEX = 256

# per unit: the 2003 unit script (for EA's models, skeletons, attack animation and the palette) and the weapon
WEAPONS = {
    "ranger": lambda sk, rig: kit.rifle_m16a2(sk, rig),
    "missiledefender": lambda sk, rig: kit.launcher_javelin_2003(sk, rig),
    "redguard": lambda sk, rig: kit.rifle_qbz95(sk, rig, bayonet=True),
    "tankhunter": lambda sk, rig: kit.launcher_pf89(sk, rig),
    "rebel": lambda sk, rig: gla.ak47(sk, rig),
    "rpgtrooper": lambda sk, rig: gla.rpg7(sk, rig),
    "pathfinder": lambda sk, rig: kit.rifle_m82a1(sk, rig),
    "burton": lambda sk, rig: kit.carbine_m4(sk, rig),
    "minigunner": lambda sk, rig: kit.microgun(sk, rig),
    "stinger": lambda sk, rig: gla.sa7(sk, rig),
    "jarmenkell": lambda sk, rig: gla.svd(sk, rig),
    "partisan2": lambda sk, rig: gla.ak47(sk, rig),
    "partisan3": lambda sk, rig: gla.ak47(sk, rig),
}
# EA's other soldier models, without a 2003 unit script of their own: EA's whole, or with the kit's weapon above
# (painted with the palette of the unit named). rigid_joints: see subdivide()
EXTRA = {
    # the Technical's gunner (its machine gun, cannon and RPG are the vehicle's: kept as EA made them) and the crew
    # man thrown out when it dies
    "technical": dict(rigid_joints=True, models=[dict(skn="UITECH_SKN", skl="UITECH_SKL"),
                                                 dict(skn="UITECH_MAN_SKN", skl="UITECH_MAN_SKL")]),
    # the Combat Cycle's terrorist rider (EA keeps it in W3DEnglishZH.big: Data/English/Art/W3D)
    "bikerider": dict(rigid_joints=True, models=[dict(skn="UITER_LOCAL_SKN", skl="UITER_LOCAL_SKL")]),
    # the partisans (Partisan01..03: the militia of the maps and the campaign); the first keeps EA's two small
    # submachine guns, the two with a rifle carry the Rebel's AK-47
    "partisan1": dict(rigid_joints=True, models=[dict(skn="UIPART_SKN", skl="UIPART_SKL")]),
    "partisan2": dict(rigid_joints=True, attack="UIPART2_ATA", skip_unused=True, palette="rebel",
                      models=[dict(skn="UIPART2_SKN", skl="UIPART2_SKL")]),
    "partisan3": dict(rigid_joints=True, attack="UIPRTSN3_ATA", skip_unused=True, palette="rebel",
                      models=[dict(skn="UIPRTSN3_SKN", skl="UIPRTSN3_SKL")]),
}
# units without a weapon of their own (EA's model whole: its props, cases and the mob's pistols, AKs, molotovs and
# rocks stay EA's): pilot, hacker, blacklotus, terrorist, hijacker, saboteur, worker, mob1..5
# EA's sub-objects the kit's weapon replaces (besides the gun-bone triangles of the skin and EA's MUZZLEFX01)
DROP = {"redguard": ("BAYONETTE",), "minigunner": ("MINI01", "BAYONETTE")}
# vertices that keep EA's shape when subdivided (no Catmull-Clark rounding): hands, feet and EA's props (cases,
# packs, the worker's box: everything on a BONE_* bone), so fingers, toes and boxes don't turn to points and blobs
HARD = ("HAND", "FOOT", "TOE", "FINGER")


def hard_bone(name):
    n = name.upper()
    return n.startswith("BONE") or any(h in n for h in HARD)
# EA's weapon parts: triangles with a vertex on one of these bones go (the kit's weapon replaces them)
GUN_BONES = ("BONE-GUN", "BONE_GUN", "BONE_WARHEAD", "BONE_GUNCLIP", "BONE_CLIP", "BONE-CLIP")


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", required=True)
    ap.add_argument("--orig", required=True)
    ap.add_argument("--hdtex", default=os.path.join(os.path.expanduser("~"), "GeneralsBuild", "hdtex", "work",
                                                    "up-realesrgan-x4plus"),
                    help="the 4x upscales of mod/hdtex (build-hdtex.ps1 -Upscaler ...: its work folder)")
    ap.add_argument("--eatex", default="", help="EA's texture folders, ';'-separated; default <orig>/../Textures "
                                                "(build.ps1 extracts them there)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--levels", type=int, default=2)
    ap.add_argument("--mix", type=float, default=0.65)
    return ap.parse_args(argv)


# ------------------------------------------------------------------------------------------- texture
def _load_rgba(path):
    import bpy as _b
    img = _b.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)[::-1]     # top row first
    _b.data.images.remove(img)
    return px


def _resize(a, w, h):
    """Bicubic-ish resize of a float image (Blender's scale, Cubic)."""
    hh, ww = a.shape[:2]
    img = bpy.data.images.new("_rs", ww, hh, alpha=True, float_buffer=True)
    img.pixels[:] = a[::-1].ravel()
    img.scale(w, h)
    out = np.array(img.pixels[:], np.float32).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    return out


def _blur(a, r):
    k = np.exp(-0.5 * (np.arange(-3 * r, 3 * r + 1) / r) ** 2)
    k /= k.sum()
    out = a
    for ax in (0, 1):
        out = np.apply_along_axis(lambda m: np.convolve(np.pad(m, 3 * r, mode="wrap"), k, "valid"), ax, out)
    return out


def hd_texture(ea_tga, up_png, size=BODY_TEX, seed=1):
    """EA's texture at size x size: the 4x upscale (8 px padding at 64 -> 32 px cut), resized, a fine fabric grain
    (luminance only) and an unsharp mask; alpha (team colour) is EA's mask scaled up, kept binary as EA's."""
    ea = _load_rgba(ea_tga)
    up = _load_rgba(up_png)
    eh = ea.shape[0]
    pad = (up.shape[0] - eh * 4) // 2
    up = up[pad:pad + eh * 4, pad:pad + eh * 4] if pad > 0 else up
    rgb = _resize(up, size, size)[..., :3]
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    blur = _blur(lum, max(1, size // 256))
    rgb = rgb + (lum - blur)[..., None] * 0.6                       # unsharp
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    weave = 0.5 * np.sin(xx * math.pi * 0.5) * np.sin(yy * math.pi * 0.5)   # 2 px twill
    grain = rng.normal(0, 1, (size, size)).astype(np.float32)
    grain = 0.6 * grain + 0.4 * _blur(grain, 2) * 3
    rgb *= (1 + 0.035 * weave + 0.03 * grain)[..., None]
    rgb = np.clip(rgb, 0, 1)
    t0 = (ea[..., 3:4] < 0.985).astype(np.float32)                 # EA's team texels
    team = _resize(np.repeat(t0, 4, -1), size, size)[..., 0] > 0.5    # the same area, smooth edges
    alpha = np.where(team, 0.1, 1.0).astype(np.float32)
    return np.concatenate([rgb, alpha[..., None]], -1), float(team.mean())


# ------------------------------------------------------------------------------------------- EA's body
def ea_body(skn, skl, name, strip_gun=True, weld=True):
    """EA's skin of <skn> at the bind pose of <skl>, without its weapon parts, as a Blender object: positions
    welded, raw (D3D) UVs per corner, a vertex group per bone. Returns (object, texture name, mesh name).
    weld=False: welded only within a bone, EA's joints left as EA splits them (for rigid_joints)."""
    hier, piv = w3dskin.read_skeleton(skl)
    bind = w3dskin.pose(piv)
    names = [p["name"].upper() for p in piv]
    meshes, _ = w3dskin.read_meshes(skn)
    skins = [m for m in meshes if m.get("inf")]
    m = max(skins, key=lambda m: len(m.get("tris", [])))
    vs, _ = w3dskin.to_model(m["verts"], None, m["inf"], bind)
    gun = {i for i, n in enumerate(names) if n in GUN_BONES} if strip_gun else set()
    tris = [t for t in m["tris"] if not any(m["inf"][i] in gun for i in t)]
    bm = bmesh.new()
    key, vmap, vbone = {}, {}, {}
    for i, p in enumerate(vs):
        k = (round(p[0], 3), round(p[1], 3), round(p[2], 3), m["inf"][i])
        if k not in key:
            key[k] = bm.verts.new(p)
            vbone[key[k]] = m["inf"][i]
        vmap[i] = key[k]
    uvl = bm.loops.layers.uv.new("UVMap")
    for t in tris:
        vv = [vmap[i] for i in t]
        if len(set(vv)) < 3:
            continue
        try:
            f = bm.faces.new(vv)
        except ValueError:
            continue
        for l, i in zip(f.loops, t):
            l[uvl].uv = m["uv"][i]
    # weld across bones too (EA splits a joint's ring by bone): same position -> one vertex, keep the first bone
    if weld:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    own = [vbone.get(v) for v in bm.verts]          # (unwelded: each vertex's own bone)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    # vertex groups from the nearest original vertex's bone
    from mathutils.kdtree import KDTree
    kd = KDTree(len(vs))
    for i, p in enumerate(vs):
        kd.insert(p, i)
    kd.balance()
    groups = {}
    for v in me.vertices:
        _, i, _ = kd.find(v.co)
        b = m["inf"][i] if weld or own[v.index] is None else own[v.index]
        if b not in groups:
            groups[b] = ob.vertex_groups.new(name=names[b])
        groups[b].add([v.index], 1.0, "REPLACE")
    bm.free()
    return ob, m["tex"][0], m["name"], names, [x["name"] for x in meshes if x is not m]


def _vertex_bones(bm, ob):
    dl = bm.verts.layers.deform.active
    gname = {g.index: g.name for g in ob.vertex_groups}
    return {v: gname[max(v[dl].items(), key=lambda kv: kv[1])[0]] for v in bm.verts if v[dl]}


JOINT_LIMIT = 25.0     # degrees: a joint that bends further from the bind pose keeps EA's faces (subdivide)


def joint_bend(skl_path, names):
    """How far each pair of bones turns against each other from the bind pose in the skeleton's animations (every
    animation of EA's beside it with this skeleton): {frozenset((bone a, bone b)): degrees, the most}."""
    hier, piv = w3dskin.read_skeleton(skl_path)
    bind = w3dskin.pose(piv)
    d = os.path.dirname(skl_path)
    poses = []
    for f in os.listdir(d):
        if not f.lower().endswith(".w3d") or f.lower().endswith(("_skn.w3d", "_skl.w3d")):
            continue
        an = w3dskin.read_anim(os.path.join(d, f))
        if not an or an.get("unsupported") or an["hier"].upper() != hier.upper():
            continue
        for fr in range(0, an["frames"], 2):
            poses.append(w3dskin.pose(piv, an, fr))
    from mathutils import Quaternion as Q

    def q(p):
        return Q((p[3], p[0], p[1], p[2]))
    out = {}
    n = len(names)
    rel0 = {(a, b): q(bind[a][1]).rotation_difference(q(bind[b][1])) for a in range(n) for b in range(a + 1, n)}
    for ps in poses:
        for (a, b), r0 in rel0.items():
            r = q(ps[a][1]).rotation_difference(q(ps[b][1]))
            ang = math.degrees(r0.rotation_difference(r).angle)
            ang = min(ang, 360 - ang)
            k = frozenset((names[a], names[b]))
            if ang > out.get(k, 0.0):
                out[k] = ang
    return out


def subdivide(ob, levels, mix, rigid_joints=None):
    """Catmull-Clark mixed with a plain split (mix = share of Catmull-Clark): rounder, EA's volumes kept. Vertices
    on hands, feet and props (hard_bone) take the plain split only: EA's shape exactly.
    rigid_joints (joint_bend()): EA's skins are rigid (one bone a vertex); its faces between two bones (a knee's long
    triangle from the thigh to the foot, a shoulder's) stretch as the joint turns. Subdivided, their new vertices
    would each follow one bone and break into steps and flaps wherever an animation bends the joint far from the
    bind pose (the partisans' T-pose arms, a crouch). So the faces across a joint bending more than JOINT_LIMIT stay
    EA's: only their edges shared with subdivided faces are split (as the plain split splits them, each new point
    on the nearer end's bone), and the rest rounds off up to EA's edges there."""
    import bpy as _b
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uvl = bm.loops.layers.uv.active
    bridges = []
    if rigid_joints:
        vb = _vertex_bones(bm, ob)

        def bends(f):
            bs = sorted({vb.get(v) for v in f.verts})
            return any(rigid_joints.get(frozenset((x, y)), 0.0) > JOINT_LIMIT for i, x in enumerate(bs) for y in bs[i + 1:])
        bf = [f for f in bm.faces if bends(f)]
        raw = set(bf)
        bridges = [[(l.vert.co.copy(), l[uvl].uv.copy(), vb.get(l.vert),
                     not all(g in raw for g in l.edge.link_faces)) for l in f.loops] for f in bf]
        bmesh.ops.delete(bm, geom=bf, context="FACES_ONLY")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # quads where two triangles of one UV island make one (cleaner subdivision)
    bmesh.ops.join_triangles(bm, faces=bm.faces, angle_face_threshold=math.radians(40),
                             angle_shape_threshold=math.radians(60), cmp_uvs=True)
    bm.to_mesh(ob.data)
    bm.free()
    out = []
    for kind in ("CATMULL_CLARK", "SIMPLE"):
        o2 = ob.copy()
        o2.data = ob.data.copy()
        _b.context.scene.collection.objects.link(o2)
        md = o2.modifiers.new("sub", "SUBSURF")
        md.subdivision_type = kind
        md.levels = md.render_levels = levels
        md.uv_smooth = "PRESERVE_BOUNDARIES"
        md.boundary_smooth = "ALL"
        dg = _b.context.evaluated_depsgraph_get()
        me = _b.data.meshes.new_from_object(o2.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        _b.data.objects.remove(o2)
        out.append(me)
    cc, sm = out
    if len(cc.vertices) == len(sm.vertices):
        a = np.empty(len(cc.vertices) * 3, np.float32)
        b = np.empty_like(a)
        cc.vertices.foreach_get("co", a)
        sm.vertices.foreach_get("co", b)
        gname = {g.index: g.name for g in ob.vertex_groups}
        w = np.full(len(cc.vertices), mix, np.float32)
        edge = set()
        if rigid_joints:                # open edges (EA's joints) stay on EA's edges, where the joint faces meet them
            cnt = {}
            for p in cc.polygons:
                for ek in p.edge_keys:
                    cnt[ek] = cnt.get(ek, 0) + 1
            edge = {i for ek, c in cnt.items() if c == 1 for i in ek}
        for v in cc.vertices:
            best = max(v.groups, key=lambda g: g.weight, default=None)
            if (best is not None and hard_bone(gname.get(best.group, ""))) or v.index in edge:
                w[v.index] = 0.0
        w = np.repeat(w, 3)
        cc.vertices.foreach_set("co", w * a + (1 - w) * b)
    else:
        print("subdivide: topology differs, Catmull-Clark only", flush=True)
    cc.update()
    old = ob.data
    ob.data = cc
    _b.data.meshes.remove(old)
    _b.data.meshes.remove(sm)
    if bridges:
        _add_joint_faces(ob, bridges, 2 ** levels)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _add_joint_faces(ob, bridges, n):
    """EA's faces across bending joints (subdivide(rigid_joints)), back in: each edge shared with a subdivided face
    split in n as the plain split splits it (so they meet), the others whole."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uvl = bm.loops.layers.uv.active
    dl = bm.verts.layers.deform.verify()
    gidx = {g.name: g.index for g in ob.vertex_groups}
    vb = _vertex_bones(bm, ob)
    at, anyb = {}, {}
    for v in bm.verts:
        p = (round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4))
        at[p + (vb.get(v),)] = v
        anyb.setdefault(p, v)

    def vert(co, bone, corner=True):
        p = (round(co.x, 4), round(co.y, 4), round(co.z, 4))
        v = at.get(p + (bone,)) or (None if corner else anyb.get(p))
        if v is None:
            v = at[p + (bone,)] = bm.verts.new(co)
            anyb.setdefault(p, v)
            if bone in gidx:
                v[dl][gidx[bone]] = 1.0
        return v
    made = []
    for corners in bridges:
        ring = []
        for i, (co, uv, b, split) in enumerate(corners):
            co2, uv2, b2, _ = corners[(i + 1) % len(corners)]
            ring.append((vert(co, b), uv))
            if split:
                for k in range(1, n):
                    t = k / n
                    ring.append((vert(co.lerp(co2, t), b if t <= 0.5 else b2, corner=False), uv.lerp(uv2, t)))
        vs = [r[0] for r in ring]
        if len(set(vs)) < 3:
            continue
        try:
            f = bm.faces.new(vs)
        except ValueError:
            continue
        for l, (_, uv) in zip(f.loops, ring):
            l[uvl].uv = uv
        made.append(f)
    bmesh.ops.triangulate(bm, faces=made, quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(ob.data)
    bm.free()


def body_data(ob, names):
    """Triangles of the body (model space), normals per corner, raw UVs, the heaviest bone per vertex."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    cn = me.corner_normals
    uvl = me.uv_layers.active.data
    gidx = {g.index: names.index(g.name) for g in ob.vertex_groups}
    vb = []
    for v in me.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        vb.append(gidx[best.group] if best is not None else 0)
    key_index, verts, normals, uvs, tris, bones = {}, [], [], [], [], []
    for lt in me.loop_triangles:
        tri = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            n = Vector(cn[li].vector).normalized()
            uv = tuple(uvl[li].uv)
            k = (vi, round(n.x, 4), round(n.y, 4), round(n.z, 4), round(uv[0], 5), round(uv[1], 5))
            idx = key_index.get(k)
            if idx is None:
                idx = key_index[k] = len(verts)
                p = me.vertices[vi].co
                verts.append((p.x, p.y, p.z))
                normals.append((n.x, n.y, n.z))
                uvs.append(uv)
                bones.append(vb[vi])
            tri.append(idx)
        tris.append(tuple(tri))
    ob.evaluated_get(dg).to_mesh_clear()
    return dict(verts=verts, normals=normals, uvs=uvs, tris=tris, bones=bones)


# ------------------------------------------------------------------------------------------- run
def run():
    a = args()
    unit = a.unit
    if unit.startswith("mob") and unit[3:].isdigit():          # the Angry Mob's members: inf_mob.spec(n)
        spec = importlib.import_module("inf_mob").spec(int(unit[3:]))
    elif unit in EXTRA:
        spec = dict(EXTRA[unit])
        if isinstance(spec.get("palette"), str):
            spec["palette"] = importlib.import_module("inf_" + spec["palette"]).PALETTE
    else:
        spec = importlib.import_module("inf_" + unit).SPEC
    Unit = "".join(w.capitalize() for w in unit.split("_"))[:10]
    gun_tex = f"ZHCA_HD_{Unit}W.tga"
    w3d_dir = os.path.join(a.out, "Art", "W3D")
    tex_dir = os.path.join(a.out, "Art", "Textures")
    prev = os.path.join(a.out, "preview-hd-" + unit)
    for d in (w3d_dir, tex_dir, prev):
        os.makedirs(d, exist_ok=True)
    def find(d, name):
        # EA's localised models (W3DEnglishZH.big: Data/English/Art/W3D) sit beside <orig>/Art/W3D, not in it
        try:
            return infantry.find(d, name)
        except FileNotFoundError:
            root = os.path.dirname(os.path.dirname(os.path.normpath(d)))
            if os.path.normcase(os.path.normpath(d)) != os.path.normcase(os.path.normpath(a.orig)) or \
                    not os.path.isdir(os.path.join(root, "Data")):
                raise
            return infantry.find(os.path.join(root, "Data"), name)
    rmlib.reset_scene()
    report = []

    # the weapon, as the 2003 set builds it (on the first model's skeleton), baked and painted alone
    first = spec["models"][0]
    attack = find(a.orig, spec["attack"] + ".w3d") if spec.get("attack") else None
    skip = so.unused_bones(find(a.orig, first["skn"] + ".w3d"), find(a.orig, first["skl"] + ".w3d")) \
        if spec.get("skip_unused") else ()
    skip = tuple(dict.fromkeys(skip + tuple(spec.get("skip", ()))))
    rig = so.Rig(find(a.orig, first["skl"] + ".w3d"), attack, skip=skip)
    gun = gob = sk = None
    if unit in WEAPONS:
        sk = so.Skin(unit + "_gun", rig)
        gun = WEAPONS[unit](sk, rig)
        gob = so.to_object(sk)
        infantry.drop_buried(gob, rig.S)
        rmlib.smooth_by_angle([gob], 40)
        infantry.unwrap(gob, {})
        bake = max(512, a.size // 2)
        maps = rmlib.bake([gob], bake, samples=a.samples, scale=rig.S * 0.22, zmin=0.0, zmax=16.0,
                          passes=("coverage", "ao", "aoshort", "light", "mask", "pos", "nrm", "ids"))
        grgba = ip.paint(maps, spec["palette"], dict(S=rig.S))
        grgba = ip.downsample(grgba, bake // GUN_TEX)
        grgba[..., 3] = 1.0                       # no team colour on the weapon
        ip.write_tga(os.path.join(tex_dir, gun_tex.lower()), grgba)
        rmlib.save_png(os.path.join(prev, "weapon.png"), grgba[..., :3])
        gob.hide_render = True
        report.append(f"weapon scale {gun.k / rig.S:.2f} x the soldier's; muzzle {gun.short:+.2f} units short of MUZZLE01")
    eatex = a.eatex or os.path.join(os.path.dirname(os.path.normpath(a.orig)), "Textures")

    # the body texture (one per EA texture; every model of a unit shares EA's)
    done_tex = {}
    for mdl in spec["models"]:
        skn_p = find(a.orig, mdl["skn"] + ".w3d")
        skl_p = find(a.orig, mdl["skl"] + ".w3d")
        r = rig if mdl["skl"] == first["skl"] else so.Rig(skl_p, skip=skip)
        ob, ea_tex, mesh_name, names, others = ea_body(skn_p, skl_p, mdl["skn"] + "_hd", strip_gun=gun is not None,
                                                       weld=not spec.get("rigid_joints", True))
        n0 = len(ob.data.polygons)
        subdivide(ob, a.levels, a.mix, rigid_joints=joint_bend(skl_p, names) if spec.get("rigid_joints", True) else None)
        if ea_tex.lower() not in done_tex:
            base = os.path.splitext(ea_tex)[0].lower()
            up = os.path.join(a.hdtex, f"Art~Textures~{base}.tga.rgb.png")
            src = None
            for d in eatex.split(";"):
                try:
                    src = find(d, base + ".tga")
                    break
                except FileNotFoundError:
                    pass
            if src is None:
                raise FileNotFoundError(f"EA's texture {base}.tga not in {eatex}")
            if not os.path.exists(up):
                raise FileNotFoundError(f"no 4x upscale of {base} in {a.hdtex} (mod/hdtex/build-hdtex.ps1 -Upscaler)")
            rgba, team = hd_texture(src, up)
            # named after EA's texture: units sharing one (the mob) share ours
            tname = "ZHCA_HD_" + os.path.splitext(ea_tex)[0][5 if ea_tex.upper().startswith("ZHCA_") else 0:] + ".tga"
            ip.write_tga(os.path.join(tex_dir, tname.lower()), rgba)
            rmlib.save_png(os.path.join(prev, f"{os.path.splitext(tname)[0].lower()}.png"), rgba[..., :3])
            for nm, t in (("blue", (0.12, 0.32, 0.85)), ("red", (0.85, 0.12, 0.10))):
                rmlib.save_png(os.path.join(prev, f"{os.path.splitext(tname)[0].lower()}_{nm}.png"),
                               ip.team_preview(rgba, t))
            done_tex[ea_tex.lower()] = tname
            report.append(f"{tname}: from {ea_tex} ({BODY_TEX}x{BODY_TEX}, team area {team * 100:.1f} %)")
        bd = body_data(ob, names)
        bd.update(name=mesh_name[:15], texture=done_tex[ea_tex.lower()])
        parts, rigid = [bd], []
        if gun is not None:
            sd = so.skin_data(gob, r, sk.ctxs)
            sd.update(name="HDARMS", texture=gun_tex)
            parts.append(sd)
            if spec.get("own_flash", True):
                g2 = kit.Gun.__new__(kit.Gun)
                g2.__dict__.update(gun.__dict__)
                g2.rig = r
                rigid.append(kit.muzzle_flash(r, g2, spec.get("flash", 1.0)))
        # every other EA sub-object stays EA's, as it is (flags, packs, the Toxin tanks, the mob's props, EA's
        # muzzle flashes where the weapon is EA's), except what the kit's weapon replaces
        drop = set(DROP.get(unit, ())) | ({"MUZZLEFX01"} if gun is not None and spec.get("own_flash", True) else set())
        keepn = [n.split(".")[-1] for n in others if n.split(".")[-1].upper() not in drop]
        boxes = w3dskin.read_boxes(skn_p)
        keep = w3dskin.read_raw_meshes(skn_p, keepn)
        path = os.path.join(w3d_dir, mdl["skn"].lower() + ".w3d")
        n = w3dskin.write_skin(path, mdl["skn"].upper(), r.hier, r.piv, parts, rigid, boxes=boxes, raw=keep)
        report.append(f"{mdl['skn']}: {n} triangles (body {len(bd['tris'])} from EA's {n0} faces, weapon "
                      f"{len(parts[1]['tris']) if gun is not None else 'EA'}; EA's {', '.join(keepn) or '-'})"
                      f"{'' if boxes else ', NO PICKBOX'}")
        bpy.data.objects.remove(ob)
    with open(os.path.join(a.out, f"build-report-hd-{unit}.txt"), "w") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report), flush=True)


if __name__ == "__main__":
    run()
