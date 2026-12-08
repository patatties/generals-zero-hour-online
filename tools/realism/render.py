"""Turntable renders of an exported W3D model (Cycles on the CPU), as a check of the files the game loads:
the model is read back with the OpenSAGE W3D importer, not taken from the build scene.

    blender -b --factory-startup --python render.py -- <addon dir> <out prefix> <model.w3d> [<model2.w3d> ...]
            [--tex <dir>] [--team 0.15,0.35,0.85] [--angles 35,90,215,300] [--size 1280x720] [--samples 32]

One PNG per angle (<prefix>_<angle>.png) and a sheet with all of them (<prefix>_sheet.png). Several models
are placed side by side along y (e.g. new and damaged). HOUSECOLOR meshes get the team colour multiplied in
as the game does; the muzzle flash mesh is hidden.
"""
import math, os, shutil, sys, tempfile
import bpy
import numpy as np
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
angles = [float(a) for a in opts.get("angles", "35,140,300").split(",")]
w, h = (int(v) for v in opts.get("size", "1280x720").split("x"))
samples = int(opts.get("samples", "32"))
elev = float(opts.get("elev", "24"))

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
sc.render.threads = max(2, (os.cpu_count() or 4) - 4)
sc.render.resolution_x, sc.render.resolution_y = w, h
sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"

tmp = tempfile.mkdtemp(prefix="rm_render_")
spacing = 24.0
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
    roots = [o for o in new if o.parent is None]
    for r in roots:
        r.location.y += (k - (len(models) - 1) / 2) * spacing
    for o in new:
        if o.type != "MESH":
            continue
        name = o.name.upper()
        if "TURRETFX" in name:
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
        o.data.materials.clear()
        o.data.materials.append(mat)

# ground, light, sky
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0))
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
co = bpy.data.objects.new("cam", cam)
sc.collection.objects.link(co)
sc.camera = co
target = Vector((4.0, 0, 5.0))
dist = 85.0 + 22.0 * (len(models) - 1)
files = []
for a in angles:
    r = math.radians(a)
    e = math.radians(elev)
    co.location = target + Vector((math.cos(r) * math.cos(e), math.sin(r) * math.cos(e), math.sin(e))) * dist
    co.rotation_euler = (target - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{prefix}_{int(a):03d}.png"
    bpy.ops.render.render(write_still=True)
    files.append(sc.render.filepath)
    print("rendered", sc.render.filepath, flush=True)

# contact sheet
imgs = []
for f in files:
    im = bpy.data.images.load(f)
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    imgs.append(a.reshape(h, w, 4))
sheet = np.concatenate(imgs, 1)
out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
out.pixels.foreach_set(sheet.ravel())
out.filepath_raw = f"{prefix}_sheet.png"
out.file_format = "PNG"
out.save()
print("sheet", out.filepath_raw)
shutil.rmtree(tmp, ignore_errors=True)
