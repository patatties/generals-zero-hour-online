"""HD remaster of an EA soldier (alternative to the 2003 redesign; realism mod, Real-units on):

    blender -b --factory-startup --python infantry_hd.py -- --unit <ranger|...> --orig <dir with EA's files> --eatex <EA texture dirs;...>
            --hdtex <dir with the 4x upscaled EA textures (hdtex up-realesrgan-x4plus)> --out <dir>
            [--size 1024] [--samples 32] [--levels 2] [--mix 0.65]

The soldier stays EA's: EA's own skin mesh (its silhouette, proportions, UV layout and painted texture, team colour
where EA puts it), on EA's skeleton with EA's PICKBOX. What changes:
  * geometry: EA's low-poly skin subdivided (Catmull-Clark mixed with a plain split, --mix, so the volumes keep
    EA's size instead of shrinking), each new vertex on the bone that weighs most;
  * texture: EA's 64 x 64 texture at 512 x 512 from the 4x upscale (hdtex), with a fine fabric grain and
    sharpening; the team-colour mask (alpha) is EA's, scaled up;
  * weapon: EA's box-shaped weapon parts (the triangles on the gun bones) give way to a real weapon of the kit
    (M16A2, Javelin, QBZ-95, PF-89, AK-47, RPG-7), built, baked and painted as for the 2003 set, with its own
    texture and muzzle flash. EA's named sub-objects (the RPG's warhead, the Toxin tanks) stay EA's.

Output: <out>/Art/W3D/<skn>.w3d, <out>/Art/Textures/ZHCA_HD_<Unit>.tga (body, 512) and ZHCA_HD_<Unit>W.tga (weapon,
256), <out>/build-report-hd-<unit>.txt.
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
}
# EA's weapon parts: triangles with a vertex on one of these bones go (the kit's weapon replaces them)
GUN_BONES = ("BONE-GUN", "BONE_GUN", "BONE_WARHEAD", "BONE_GUNCLIP", "BONE_CLIP", "BONE-CLIP")


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", required=True)
    ap.add_argument("--orig", required=True)
    ap.add_argument("--hdtex", required=True)
    ap.add_argument("--eatex", required=True, help="EA's texture folders, ';'-separated (for the team mask)")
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
    a = _resize(np.repeat(ea[..., 3:4], 4, -1), size, size)[..., 0]
    team = a < 0.985
    alpha = np.where(team, 0.1, 1.0).astype(np.float32)
    return np.concatenate([rgb, alpha[..., None]], -1), float(team.mean())


# ------------------------------------------------------------------------------------------- EA's body
def ea_body(skn, skl, name):
    """EA's skin of <skn> at the bind pose of <skl>, without its weapon parts, as a Blender object: positions
    welded, raw (D3D) UVs per corner, a vertex group per bone. Returns (object, texture name, mesh name)."""
    hier, piv = w3dskin.read_skeleton(skl)
    bind = w3dskin.pose(piv)
    names = [p["name"].upper() for p in piv]
    meshes, _ = w3dskin.read_meshes(skn)
    skins = [m for m in meshes if m.get("inf")]
    m = max(skins, key=lambda m: len(m.get("tris", [])))
    vs, _ = w3dskin.to_model(m["verts"], None, m["inf"], bind)
    gun = {i for i, n in enumerate(names) if n in GUN_BONES}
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
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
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
        b = m["inf"][i]
        if b not in groups:
            groups[b] = ob.vertex_groups.new(name=names[b])
        groups[b].add([v.index], 1.0, "REPLACE")
    bm.free()
    return ob, m["tex"][0], m["name"], names


def subdivide(ob, levels, mix):
    """Catmull-Clark mixed with a plain split (mix = share of Catmull-Clark): rounder, EA's volumes kept."""
    import bpy as _b
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uvl = bm.loops.layers.uv.active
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
        cc.vertices.foreach_set("co", mix * a + (1 - mix) * b)
    else:
        print("subdivide: topology differs, Catmull-Clark only", flush=True)
    cc.update()
    old = ob.data
    ob.data = cc
    _b.data.meshes.remove(old)
    _b.data.meshes.remove(sm)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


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
    mod = importlib.import_module("inf_" + unit)
    spec = mod.SPEC
    Unit = "".join(w.capitalize() for w in unit.split("_"))[:10]
    body_tex = f"ZHCA_HD_{Unit}.tga"
    gun_tex = f"ZHCA_HD_{Unit}W.tga"
    w3d_dir = os.path.join(a.out, "Art", "W3D")
    tex_dir = os.path.join(a.out, "Art", "Textures")
    prev = os.path.join(a.out, "preview-hd-" + unit)
    for d in (w3d_dir, tex_dir, prev):
        os.makedirs(d, exist_ok=True)
    find = infantry.find
    rmlib.reset_scene()
    report = []

    # the weapon, as the 2003 set builds it (on the first model's skeleton), baked and painted alone
    first = spec["models"][0]
    attack = find(a.orig, spec["attack"] + ".w3d") if spec.get("attack") else None
    skip = so.unused_bones(find(a.orig, first["skn"] + ".w3d"), find(a.orig, first["skl"] + ".w3d")) \
        if spec.get("skip_unused") else ()
    skip = tuple(dict.fromkeys(skip + tuple(spec.get("skip", ()))))
    rig = so.Rig(find(a.orig, first["skl"] + ".w3d"), attack, skip=skip)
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

    # the body texture (one per EA texture; every model of a unit shares EA's)
    done_tex = {}
    for mdl in spec["models"]:
        skn_p = find(a.orig, mdl["skn"] + ".w3d")
        skl_p = find(a.orig, mdl["skl"] + ".w3d")
        r = rig if mdl["skl"] == first["skl"] else so.Rig(skl_p, skip=skip)
        ob, ea_tex, mesh_name, names = ea_body(skn_p, skl_p, mdl["skn"] + "_hd")
        n0 = len(ob.data.polygons)
        subdivide(ob, a.levels, a.mix)
        if ea_tex.lower() not in done_tex:
            base = os.path.splitext(ea_tex)[0].lower()
            up = os.path.join(a.hdtex, f"Art~Textures~{base}.tga.rgb.png")
            src = None
            for d in a.eatex.split(";"):
                try:
                    src = find(d, base + ".tga")
                    break
                except FileNotFoundError:
                    pass
            rgba, team = hd_texture(src, up)
            tname = body_tex if not done_tex else body_tex.replace(".tga", f"{len(done_tex)}.tga")
            ip.write_tga(os.path.join(tex_dir, tname.lower()), rgba)
            rmlib.save_png(os.path.join(prev, f"{os.path.splitext(tname)[0].lower()}.png"), rgba[..., :3])
            for nm, t in (("blue", (0.12, 0.32, 0.85)), ("red", (0.85, 0.12, 0.10))):
                rmlib.save_png(os.path.join(prev, f"{os.path.splitext(tname)[0].lower()}_{nm}.png"),
                               ip.team_preview(rgba, t))
            done_tex[ea_tex.lower()] = tname
            report.append(f"{tname}: from {ea_tex} ({BODY_TEX}x{BODY_TEX}, team area {team * 100:.1f} %)")
        bd = body_data(ob, names)
        bd.update(name=mesh_name[:15], texture=done_tex[ea_tex.lower()])
        sd = so.skin_data(gob, r, sk.ctxs)
        sd.update(name="HDARMS", texture=gun_tex)
        rigid = []
        if spec.get("own_flash", True):
            g2 = kit.Gun.__new__(kit.Gun)
            g2.__dict__.update(gun.__dict__)
            g2.rig = r
            rigid.append(kit.muzzle_flash(r, g2, spec.get("flash", 1.0)))
        if mdl.get("flag"):
            rigid += kit.flag_parts(r, mdl["flag"], mdl.get("pole", "ATpanelroof.tga"))
        boxes = w3dskin.read_boxes(skn_p)
        keep = w3dskin.read_raw_meshes(skn_p, mdl.get("keep", ()))
        path = os.path.join(w3d_dir, mdl["skn"].lower() + ".w3d")
        n = w3dskin.write_skin(path, mdl["skn"].upper(), r.hier, r.piv, [bd, sd], rigid, boxes=boxes, raw=keep)
        report.append(f"{mdl['skn']}: {n} triangles (body {len(bd['tris'])} from EA's {n0} faces, weapon "
                      f"{len(sd['tris'])}){'' if boxes else ', NO PICKBOX'}")
        bpy.data.objects.remove(ob)
    with open(os.path.join(a.out, f"build-report-hd-{unit}.txt"), "w") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report), flush=True)


if __name__ == "__main__":
    run()
