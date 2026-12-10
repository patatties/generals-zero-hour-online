"""The build of one realism soldier (called by the unit scripts inf_<unit>.py, inside Blender):

    blender -b --factory-startup --python inf_<unit>.py -- --orig <dir with EA's _SKL/_SKN and animations>
            --out <dir> [--size 2048] [--samples 48]

The unit script gives a spec: the models to write (each EA skin name and the skeleton it rides), the attack animation
that says which way the weapon's up is, the build function (body and kit on a soldier.Skin), the palette and the
texture name. Steps: build on the first model's skeleton, one UV atlas, bake (Cycles CPU) at --size / 4 (at least
512), paint (infantry_paint.py) and shrink to the final 256 x 256 ZHCA texture, then write every model: the same
geometry, skinned to that model's skeleton (bones by name; EA's flag-raising skeletons have more bones in the same
places), with our muzzle flash and, for the flag-raising models, our flag and pole.

Output: <out>/Art/W3D/<skn>.w3d, <out>/Art/Textures/<texture>, <out>/build-report-<unit>.txt and
<out>/preview-<unit>/ (texture PNGs: as painted and with two team colours; bake.npz; <unit>.blend).
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import rmlib  # noqa: E402
import soldier as so  # noqa: E402
import kit  # noqa: E402
import infantry_paint as ip  # noqa: E402
import w3dskin  # noqa: E402

TEX_SIZE = 256


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--samples", type=int, default=48)
    return ap.parse_args(argv)


def find(dirname, name):
    """A file of EA's in the extracted tree (any case, any sub folder)."""
    want = name.lower()
    hits = []
    for root, _, files in os.walk(dirname):
        for f in files:
            if f.lower() == want:
                hits.append(os.path.join(root, f))
    if not hits:
        raise FileNotFoundError(f"{name} not in {dirname}")
    # Zero Hour's own archives (W3DZH.big: a folder named zh / W3DZH) override Generals' (W3D.big)
    hits.sort(key=lambda p: 0 if any(part.lower() in ("zh", "w3dzh", "textureszh") for part in p.replace("\\", "/").split("/")) else 1)
    return hits[0]


# relative texel density per material: EA spends its few pixels on the face and the team-coloured parts
TEXEL = {so.MAT_SKIN: 2.2, so.MAT_TEAM: 1.2, so.MAT_TEAM2: 1.4, so.MAT_EYES: 2.0, so.MAT_GLOVE: 1.3,
         so.MAT_SOLE: 0.4, so.MAT_BOOT: 0.8, so.MAT_STRAP: 0.8, so.MAT_PAD: 0.8, so.MAT_BLACK: 0.7,
         so.MAT_METAL: 0.7}


def drop_buried(ob, S, depth=0.12):
    """Delete faces that sit inside another part (a sleeve end inside a glove, a strap inside the vest): the
    ray along the face normal meets, within depth metres, a surface facing the same way, so the face looks out
    from inside a closed volume. Saves triangles and atlas space. Returns how many faces went."""
    import bmesh
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    dead = []
    for f in bm.faces:
        n = f.normal
        if n.length < 0.5:
            continue
        pts = [f.calc_center_median()] + [v.co.lerp(f.calc_center_median(), 0.25) for v in f.verts]
        inside = 0
        for c in pts:
            loc, hn, idx, dist = tree.ray_cast(c + n * 1e-3, n, depth * S)
            if loc is not None and idx != f.index and hn.dot(n) > 0.2:
                inside += 1
        if inside == len(pts):
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES_ONLY")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    return len(dead)


def unwrap(ob, texel):
    """Smart-project islands, weighted by material (texel), packed tightly into one 0..1 square."""
    import bmesh
    from bpy_extras.bmesh_utils import bmesh_linked_uv_islands
    rmlib.atlas_unwrap([ob], margin=0.004)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    gl = bm.faces.layers.int.get("group")
    for isl in bmesh_linked_uv_islands(bm, uv):
        counts = {}
        for f in isl:
            counts[f[gl]] = counts.get(f[gl], 0) + f.calc_area()
        k = texel.get(max(counts, key=counts.get), 1.0)
        if abs(k - 1.0) < 1e-3:
            continue
        cs = [l[uv].uv.copy() for f in isl for l in f.loops]
        c = sum(cs, cs[0] * 0) / len(cs)
        for f in isl:
            for l in f.loops:
                l[uv].uv = c + (l[uv].uv - c) * k
    bm.to_mesh(ob.data)
    bm.free()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", scale=True, margin_method="FRACTION",
                            margin=0.006, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")


def run(spec):
    a = args()
    unit = spec["unit"]
    w3d_dir = os.path.join(a.out, "Art", "W3D")
    tex_dir = os.path.join(a.out, "Art", "Textures")
    prev = os.path.join(a.out, "preview-" + unit)
    for d in (w3d_dir, tex_dir, prev):
        os.makedirs(d, exist_ok=True)
    rmlib.reset_scene()
    first = spec["models"][0]
    attack = find(a.orig, spec["attack"] + ".w3d") if spec.get("attack") else None
    # spec skip_unused: treat the bones EA's skin leaves unused as absent (GLA: calves, clavicles, pelvis, neck)
    skip = so.unused_bones(find(a.orig, first["skn"] + ".w3d"), find(a.orig, first["skl"] + ".w3d")) \
        if spec.get("skip_unused") else ()
    # spec skip: more of them to build without (a forearm EA's animations do not keep at the hand: the forearm then
    # stretches from the upper arm to the hand)
    skip = tuple(dict.fromkeys(skip + tuple(spec.get("skip", ()))))
    rig = so.Rig(find(a.orig, first["skl"] + ".w3d"), attack, skip=skip)
    sk = so.Skin(unit, rig)
    info = spec["build"](sk, rig)
    ob = so.to_object(sk)
    dropped = drop_buried(ob, rig.S)
    rmlib.smooth_by_angle([ob], spec.get("smooth", 50))
    unwrap(ob, spec.get("texel", TEXEL))
    bake = max(512, a.size // 4)
    maps = rmlib.bake([ob], bake, samples=a.samples, scale=rig.S * 0.22, zmin=0.0, zmax=16.0,
                      passes=("coverage", "ao", "aoshort", "light", "mask", "pos", "nrm", "ids"))
    np.savez_compressed(os.path.join(prev, "bake.npz"), **maps)
    geo = dict(S=rig.S, head_c=tuple(info["head_c"]), H=info["H"], stubble=spec.get("stubble", 0.9))
    if spec.get("geo_hook"):        # extra paint input (infantry_hdb: EA's paint transferred per texel)
        geo.update(spec["geo_hook"](maps, rig, a))
    rgba = ip.paint(maps, spec["palette"], geo)
    # the paint at bake resolution, for close-up portraits (cameos) only; never packed
    ip.write_tga(os.path.join(prev, "portrait_" + spec["texture"].lower()), rgba)
    rgba = ip.downsample(rgba, bake // TEX_SIZE)
    tex = spec["texture"]
    ip.write_tga(os.path.join(tex_dir, tex.lower()), rgba)
    rmlib.save_png(os.path.join(prev, "texture.png"), rgba[..., :3])
    for name, t in (("team_blue", (0.12, 0.32, 0.85)), ("team_red", (0.85, 0.12, 0.10))):
        rmlib.save_png(os.path.join(prev, f"texture_{name}.png"), ip.team_preview(rgba, t))
    rmlib.save_png(os.path.join(prev, "team_mask.png"), np.repeat(1 - rgba[..., 3:4], 3, -1))

    if skip:
        print(f"{unit}: EA's skin leaves {', '.join(skip)} unused: built without them", flush=True)
    report = [f"{unit}: S = {rig.S:.2f} game units per metre, texture {tex} {TEX_SIZE}x{TEX_SIZE} (team area "
              f"{float((rgba[..., 3] < 0.99).mean()) * 100:.1f} %, atlas filled {float(maps['coverage'][..., 0].mean()) * 100:.0f} %); "
              f"{dropped} buried faces removed"]
    gun = info.get("gun")
    if gun is not None:
        report.append(f"weapon scale {gun.k / rig.S:.2f} x the soldier's; muzzle {gun.short:+.2f} units short of MUZZLE01")
    for mdl in spec["models"]:
        r = rig if mdl["skl"] == first["skl"] else so.Rig(find(a.orig, mdl["skl"] + ".w3d"), skip=skip)
        sd = so.skin_data(ob, r, sk.ctxs)
        sd.update(name=mdl.get("mesh", mdl["skn"].upper() + "_SKIN")[:15], texture=tex)
        rigid = []
        if gun is not None and spec.get("own_flash", True):
            g2 = kit.Gun.__new__(kit.Gun)
            g2.__dict__.update(gun.__dict__)
            g2.rig = r
            rigid.append(kit.muzzle_flash(r, g2, spec.get("flash", 1.0)))
        if mdl.get("flag"):
            rigid += kit.flag_parts(r, mdl["flag"], mdl.get("pole", "ATpanelroof.tga"))
        rigid += [p(r, info) for p in mdl.get("extra", [])]
        path = os.path.join(w3d_dir, mdl["skn"].lower() + ".w3d")
        # EA's PICKBOX (the box a click hits), so the soldier is as easy to select as EA's
        boxes = w3dskin.read_boxes(find(a.orig, mdl["skn"] + ".w3d"))
        # EA sub-objects the game shows and hides by name (the mob's weapons, the worker's box), kept as they are
        keep = w3dskin.read_raw_meshes(find(a.orig, mdl["skn"] + ".w3d"), mdl.get("keep", ()))
        if len(keep) != len(mdl.get("keep", ())):
            raise RuntimeError(f"{mdl['skn']}: keep {mdl.get('keep')} found only {[k[2] for k in keep]}")
        n = w3dskin.write_skin(path, mdl["skn"].upper(), r.hier, r.piv, [sd], rigid, boxes=boxes, raw=keep)
        if not boxes:
            report.append(f"{mdl['skn']}: EA's model has no PICKBOX")
        used = sorted({r.piv[b]["name"] for b in sd["bones"]})
        report.append(f"{mdl['skn']}: {n} triangles ({len(sd['tris'])} skin), {len(sd['verts'])} vertices on "
                      f"{len(used)} of {len(r.piv)} bones of {r.hier}: {', '.join(used)}")
    with open(os.path.join(a.out, f"build-report-{unit}.txt"), "w") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(prev, unit + ".blend"))
