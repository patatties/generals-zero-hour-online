"""Renders infantry skins (EA's or ours) posed by an animation frame, as the game would place them, with the
team colour put in the way the engine does it for ZHCA textures (W3DAssetManager.cpp, DO_HUE_SHIFT: a texel with
alpha below 255 takes the team's hue, its saturation times the team's, its own value). Cycles on the CPU.

    blender -b --factory-startup --python infrender.py -- <out prefix> <model> [<model> ...]
            [--tex <dir>;<dir>...] [--team 0.85,0.12,0.10] [--views front34,side,rear34,front]
            [--size 512x640] [--samples 24] [--same-scale 1]

A <model> is  label=<skn.w3d>@<skl.w3d>[@<anim.w3d>:<frame>]  (frame may be 'mid' or 'last'). One PNG per
model and view (<prefix>_<label>_<view>.png) and a sheet (<prefix>_sheet.png), one row per model. With
--same-scale 1 (default) every model of a view is framed with the same camera, so sizes compare.
The skins are read by w3dskin.py, not by an importer: what is drawn is exactly what the files hold.
"""
import math, os, sys
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w3dskin  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
prefix = argv[0]
models, opts, i = [], {}, 1
while i < len(argv):
    if argv[i].startswith("--"):
        opts[argv[i][2:]] = argv[i + 1]
        i += 2
    else:
        models.append(argv[i])
        i += 1
team = tuple(float(v) for v in opts.get("team", "0.85,0.12,0.10").split(","))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "models"))
from infantry_paint import house_colour  # noqa: E402
w, h = (int(v) for v in opts.get("size", "512x640").split("x"))
samples = int(opts.get("samples", "24"))
texdirs = [d for d in opts.get("tex", "").split(";") if d]
same = opts.get("same-scale", "1") == "1"
FLIPV = opts.get("flipv", "1") == "1"
ground_col = tuple(float(v) for v in opts.get("ground", "0.42,0.36,0.27").split(","))

NAMED = {
    "front34": ("front 3/4", 35, 18), "front34r": ("front 3/4 right", -35, 18), "side": ("left side", 90, 5),
    "rside": ("right side", -90, 5), "rear34": ("rear 3/4", -145, 18), "front": ("front", 0, 5),
    "rear": ("rear", 180, 5), "game": ("game view", 30, 48), "top": ("top", -90, 89),
}
views = []
for v in opts.get("views", "front34,side,rear34,front").split(","):
    if v in NAMED:
        views.append((v,) + NAMED[v])
    else:
        az, el = (float(x) for x in v.split("@"))
        views.append((f"{int(az) % 360:03d}_{int(el):02d}", f"az {az:g} el {el:g}", az, el))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = samples
sc.cycles.use_denoising = True
sc.render.threads_mode = "FIXED"
sc.render.threads = max(2, (os.cpu_count() or 4) - 4)
sc.render.resolution_x, sc.render.resolution_y = w, h
sc.view_settings.view_transform = "Standard"
r = sc.render
r.use_stamp = True
for f in ("date", "time", "render_time", "frame", "frame_range", "memory", "hostname", "camera", "lens",
          "scene", "marker", "filename", "sequencer_strip", "note"):
    if hasattr(r, "use_stamp_" + f):
        setattr(r, "use_stamp_" + f, False)
r.use_stamp_note = True
r.stamp_font_size = max(14, h // 30)
r.stamp_foreground = (1, 1, 1, 1)
r.stamp_background = (0, 0, 0, 0.6)

_images = {}


def find_tex(name):
    base = os.path.splitext(name)[0].lower()
    for d in texdirs:
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            b, e = os.path.splitext(f)
            if b.lower() == base and e.lower() in (".tga", ".dds", ".png"):
                return os.path.join(d, f)
    return None


def material(texname):
    key = texname.lower()
    if key in _images:
        return _images[key]
    mat = bpy.data.materials.new("m_" + texname)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.8
    path = find_tex(texname)
    if path:
        img = bpy.data.images.load(path)
        img.alpha_mode = "CHANNEL_PACKED"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        tn.interpolation = "Linear"
        col = tn.outputs["Color"]
        if texname.lower().startswith("zhc"):     # the engine's house colour, on the texels (see house_colour)
            import numpy as np
            px = np.array(img.pixels[:], np.float32).reshape(-1, 4)
            px[:, :3] = house_colour(px, team)
            px[:, 3] = 1.0
            img2 = bpy.data.images.new(texname + "_team", img.size[0], img.size[1], alpha=False)
            img2.colorspace_settings.name = img.colorspace_settings.name
            img2.pixels[:] = px.ravel()
            tn.image = img2
        nt.links.new(col, bsdf.inputs["Base Color"])
    else:
        print("texture not found:", texname, flush=True)
        bsdf.inputs["Base Color"].default_value = (0.8, 0.0, 0.8, 1)
    _images[key] = mat
    return mat


def load(spec):
    label, rest = spec.split("=", 1)
    parts = rest.split("@")
    skn, skl = parts[0], parts[1]
    hier, piv = w3dskin.read_skeleton(skl)
    anim, frame = None, 0
    if len(parts) > 2:
        ap, fr = parts[2].rsplit(":", 1)
        anim = w3dskin.read_anim(ap)
        frame = {"mid": anim["frames"] // 2, "last": anim["frames"] - 1}.get(fr, None)
        frame = int(fr) if frame is None else frame
    posed = w3dskin.pose(piv, anim, frame)
    meshes, hlod = w3dskin.read_meshes(skn)
    sub_bone = {n.split(".", 1)[-1].upper(): b for b, n in (hlod["subs"] if hlod else [])}
    objs = []
    for m in meshes:
        nm = m["name"].upper()
        if "MUZZLEFX" in nm or m["attr"] & 0x1000 or not m.get("tex"):
            continue
        if m["inf"]:
            vs, ns = w3dskin.to_model(m["verts"], m.get("normals"), m["inf"], posed)
        else:
            b = sub_bone.get(nm, 0)
            vs, ns = w3dskin.to_model(m["verts"], m.get("normals"), [b] * len(m["verts"]), posed)
        me = bpy.data.meshes.new(label + "_" + m["name"])
        me.from_pydata(vs, [], [tuple(t) for t in m["tris"]])
        if m["uv"]:
            uvl = me.uv_layers.new(name="UVMap")
            for poly in me.polygons:
                for li in poly.loop_indices:
                    u, v = m["uv"][me.loops[li].vertex_index]
                    uvl.data[li].uv = (u, v if FLIPV else 1.0 - v)
        for p in me.polygons:
            p.use_smooth = True
        if ns:      # the stored vertex normals, as the engine lights them (split vertices are not hard edges)
            me.normals_split_custom_set_from_vertices([tuple(n) for n in ns])
        me.materials.append(material(m["tex"][0]))
        ob = bpy.data.objects.new(me.name, me)
        sc.collection.objects.link(ob)
        objs.append(ob)
    return label, objs


groups = [load(s) for s in models]

# ground, sun, sky (the light of render.py)
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0))
g = bpy.context.object
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*ground_col, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
g.data.materials.append(gm)
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 4.0
sun.angle = math.radians(3)
so = bpy.data.objects.new("sun", sun)
so.rotation_euler = (math.radians(45), 0, math.radians(-35))
sc.collection.objects.link(so)
sc.world = bpy.data.worlds.new("sky")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.72, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
cam = bpy.data.cameras.new("cam")
cam.lens = 85
cam.clip_end = 2000
co = bpy.data.objects.new("cam", cam)
sc.collection.objects.link(co)
sc.camera = co


def pts_of(objs):
    # EA hides a prop by sinking its bone thousands of units underground: leave those out of the framing
    return [p for p in (o.matrix_world @ v.co for o in objs for v in o.data.vertices) if p.z > -60 and p.length < 200]


def place(pts, az, el, margin=0.10):
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    target = (lo + hi) / 2
    a, e = math.radians(az), math.radians(el)
    dirv = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    dist = (hi - lo).length * 3
    cam.shift_x = cam.shift_y = 0
    for _ in range(6):
        co.location = target + dirv * dist
        co.rotation_euler = (target - co.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        ext = 0.0
        for p in pts:
            v = world_to_camera_view(sc, co, p)
            ext = max(ext, abs(v.x - 0.5) * 2 * w / max(w, h), abs(v.y - 0.5) * 2 * h / max(w, h))
        if abs(ext - (1 - margin)) < 0.01:
            break
        dist *= ext / (1 - margin)
    return co.location.copy(), co.rotation_euler.copy()


allpts = pts_of([o for _, objs in groups for o in objs])
rows = []
for label, objs in groups:
    for _, others in groups:
        for o in others:
            o.hide_render = others is not objs
    row = []
    for key, vlabel, az, el in views:
        place(allpts if same else pts_of(objs), az, el)
        r.stamp_note_text = f"{label} - {vlabel}"
        sc.render.filepath = f"{prefix}_{label}_{key}.png"
        bpy.ops.render.render(write_still=True)
        row.append(sc.render.filepath)
        print("rendered", sc.render.filepath, flush=True)
    rows.append(row)

sheet_rows = []
for row in rows:
    imgs = []
    for f in row:
        im = bpy.data.images.load(f)
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        imgs.append(a.reshape(im.size[1], im.size[0], 4))
    sheet_rows.append(np.concatenate(imgs, 1))
sheet = np.concatenate(sheet_rows[::-1], 0)
out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
out.pixels.foreach_set(sheet.ravel())
out.filepath_raw = f"{prefix}_sheet.png"
out.file_format = "PNG"
out.save()
print("sheet", out.filepath_raw)
