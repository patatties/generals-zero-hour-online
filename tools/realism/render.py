"""Renders of an exported W3D model (Cycles on the CPU), as a check of the files the game loads:
the model is read back with the OpenSAGE W3D importer, not taken from the build scene.

    blender -b --factory-startup --python render.py -- <addon dir> <out prefix> <model.w3d> [<model2.w3d> ...]
            [--tex <dir>] [--team 0.15,0.35,0.85] [--views front34,side,rear34,top] [--size 1280x720] [--samples 32]
            [--ground <z> | auto]

Views are named (front34, side, rear34, top, front, rear, front34r, rear34r) or given as <azimuth>@<elevation>
in degrees (the model's front, the gun, points to azimuth 0). Each model is rendered alone and framed to fit:
one PNG per model and view (<prefix>[_<model>]_<view>.png, the view name burnt in at the bottom) and a sheet
with one row per model and one column per view (<prefix>_sheet.png). HOUSECOLOR meshes get the team colour
multiplied in as the game does; the muzzle flash and afterburner meshes are hidden. The ground plane is at z = 0
(--ground <z> moves it; auto puts it just under each model's lowest point, for aircraft whose belly is below 0).
"""
import math, os, shutil, sys, tempfile
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
addon_dir, prefix = argv[0], argv[1]
models, opts, i = [], {}, 2
while i < len(argv):
    if argv[i].startswith("--"):
        opts[argv[i][2:]] = argv[i + 1]
        i += 2
    else:
        models.append(argv[i])
        i += 1
team = tuple(float(v) for v in opts.get("team", "0.12,0.32,0.85").split(","))
w, h = (int(v) for v in opts.get("size", "1280x720").split("x"))
samples = int(opts.get("samples", "32"))

# (label, azimuth, elevation): azimuth 0 looks at the front, 90 at the left side (the model's +y)
NAMED = {
    "front34": ("front 3/4", 35, 24),
    "front34r": ("front 3/4 (right)", -35, 24),
    "side": ("side", 90, 6),
    "rear34": ("rear 3/4", -145, 24),
    "rear34r": ("rear 3/4 (left)", 145, 24),
    "front": ("front", 0, 10),
    "rear": ("rear", 180, 10),
    "top": ("top", -90, 89),
}
views = []
for v in opts.get("views", "front34,side,rear34,top").split(","):
    if v in NAMED:
        views.append((v,) + NAMED[v])
    else:
        az, el = (float(x) for x in v.split("@"))
        views.append((f"{int(az) % 360:03d}_{int(el):02d}", f"az {az:g} el {el:g}", az, el))

sys.path.insert(0, addon_dir)
import io_mesh_w3d  # noqa: E402
io_mesh_w3d.register()

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = samples
sc.cycles.use_denoising = True
sc.render.threads_mode = "FIXED"
sc.render.threads = os.cpu_count() or 4   # every core, at low priority
sc.render.resolution_x, sc.render.resolution_y = w, h
sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"
# the view name is burnt into each image (only the note, no other stamp fields)
r = sc.render
r.use_stamp = True
for f in ("date", "time", "render_time", "frame", "frame_range", "memory", "hostname", "camera", "lens",
          "scene", "marker", "filename", "sequencer_strip", "note"):
    if hasattr(r, "use_stamp_" + f):
        setattr(r, "use_stamp_" + f, False)
r.use_stamp_note = True
r.stamp_font_size = max(16, h // 22)
r.stamp_foreground = (1, 1, 1, 1)
r.stamp_background = (0, 0, 0, 0.6)



def is_fx(name):
    """Effect meshes the game shows only now and then (muzzle flash, afterburner flames, headlight beams): hidden."""
    return any(k in name for k in ("TURRETFX", "BURNERFX", "MUZZLEFX", "HEADLIGHT"))


tmp = tempfile.mkdtemp(prefix="rm_render_")
groups = []   # (name, [objects])
for k, path in enumerate(models):
    # the importer looks for textures next to the file
    d = os.path.join(tmp, str(k))
    os.makedirs(d)
    dst = os.path.join(d, os.path.basename(path))
    shutil.copy(path, dst)
    texdir = opts.get("tex", os.path.join(os.path.dirname(os.path.dirname(path)), "Textures"))
    for f in os.listdir(texdir):
        shutil.copy(os.path.join(texdir, f), d)
    before = set(bpy.data.objects)
    bpy.ops.import_mesh.westwood_w3d(filepath=dst)
    new = [o for o in bpy.data.objects if o not in before]
    groups.append((os.path.splitext(os.path.basename(path))[0].lower(), new))
    for o in new:
        if o.type != "MESH":
            continue
        name = o.name.upper()
        if is_fx(name):
            o.hide_render = True
            continue
        img = None
        for m in o.data.materials:
            if m and m.use_nodes:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        img = n.image
        mat = bpy.data.materials.new("r_" + o.name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.75
        if img:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            tn.interpolation = "Linear"
            col = tn.outputs["Color"]
            if "HOUSECOLOR" in name or ".HC" in name:
                mul = nt.nodes.new("ShaderNodeMix")
                mul.data_type = "RGBA"
                mul.blend_type = "MULTIPLY"
                mul.inputs["Factor"].default_value = 1.0
                nt.links.new(col, mul.inputs[6])
                mul.inputs[7].default_value = (*team, 1)
                col = mul.outputs[2]
            nt.links.new(col, bsdf.inputs["Base Color"])
            if "blur" in (tn.image.name or "").lower():     # rotor blur discs: alpha blended, as in the game
                tn.image.alpha_mode = "STRAIGHT"
                nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
                mat.blend_method = "BLEND"
                o.visible_shadow = False
        o.data.materials.clear()
        o.data.materials.append(mat)

# ground, light, sky
ground_opt = opts.get("ground", "0")
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0 if ground_opt == "auto" else float(ground_opt)))
g = bpy.context.object
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.36, 0.27, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
g.data.materials.append(gm)
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 4.0
sun.angle = math.radians(3)
so = bpy.data.objects.new("sun", sun)
so.rotation_euler = (math.radians(50), 0, math.radians(-35))
sc.collection.objects.link(so)
sc.world = bpy.data.worlds.new("sky")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.72, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.9

cam = bpy.data.cameras.new("cam")
cam.lens = 70
cam.clip_end = 2000
co = bpy.data.objects.new("cam", cam)
sc.collection.objects.link(co)
sc.camera = co


def corners(objs):
    pts = []
    for o in objs:
        if o.type == "MESH" and not o.hide_render:
            # every vertex, antennas included: the whole model must be in the picture, and nothing more
            pts += [o.matrix_world @ v.co for v in o.data.vertices]
    return pts


def place(pts, az, el, margin=0.08):
    """Camera on the view direction, at the distance where every corner is inside the frame (with margin)."""
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    target = (lo + hi) / 2
    a, e = math.radians(az), math.radians(el)
    dirv = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    dist = (hi - lo).length * 3
    for _ in range(6):
        co.location = target + dirv * dist
        co.rotation_euler = (target - co.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        ext = 0.0
        for p in pts:
            v = world_to_camera_view(sc, co, p)
            ext = max(ext, abs(v.x - 0.5) * 2, abs(v.y - 0.5) * 2)
        if abs(ext - (1 - margin)) < 0.01:
            break
        dist *= ext / (1 - margin)
    # centre the projected box in the frame
    vs = [world_to_camera_view(sc, co, p) for p in pts]
    cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2 - 0.5
    cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2 - 0.5
    cam.shift_x = cx
    cam.shift_y = cy * h / w


rows = []
for gname, objs in groups:
    # only this model in the picture (its muzzle flash stays hidden)
    for _, others in groups:
        for o in others:
            o.hide_render = others is not objs or is_fx(o.name.upper())
    pts = corners(objs)
    if ground_opt == "auto":    # just under this model's lowest point (aircraft: the belly shows)
        lo_z, hi_z = min(p.z for p in pts), max(p.z for p in pts)
        g.location.z = lo_z - 0.02 * max(hi_z - lo_z, 1.0)
    tag = "" if len(groups) == 1 else "_" + gname
    row = []
    for key, label, az, el in views:
        cam.shift_x = cam.shift_y = 0
        place(pts, az, el)
        r.stamp_note_text = f"{gname}  -  {label}"
        sc.render.filepath = f"{prefix}{tag}_{key}.png"
        bpy.ops.render.render(write_still=True)
        row.append(sc.render.filepath)
        print("rendered", sc.render.filepath, flush=True)
    rows.append(row)

# contact sheet: one row per model, one column per view (Blender images are stored bottom row first)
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
shutil.rmtree(tmp, ignore_errors=True)
