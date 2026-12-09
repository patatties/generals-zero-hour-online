"""Infantry portraits for cameos: a close-up render of a skinned soldier, posed by one of EA's animations, lit like
EA's portrait photographs (a large soft key light from the front, a fill and a rim light), on a transparent ground.
portrait_comp.py then puts it into EA's picture (EA's backdrop and crop, graded and grained like the photo).

    blender -b --factory-startup --python portrait.py -- <skin.w3d> <dir with EA's _SKL and anims> <out.png>
        --tex <dir>[;<dir>...] [--hires ZHCA_RM_X.tga=<paint at bake size>] [--anim AIRNGR_IDA:0] [--yaw -35]
        [--pitch 4] [--team 0.25,0.38,0.62] [--crop 0.45] [--top 0.04] [--x 0] [--lens 85] [--size 960x768]
        [--samples 128] [--key 40]

The frame: the head's top sits --top below the upper edge, the frame's lower edge is --crop of the soldier's height
below that top (0.45: head to belt), the soldier's middle (above that edge) at --x (frame fractions, +x right).
"""
import math, os, sys
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w3dskin  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
skin_path, orig_dir, out_path = argv[:3]
opt = {argv[i][2:]: argv[i + 1] for i in range(3, len(argv) - 1, 2)}
W, H = (int(v) for v in opt.get("size", "960x768").split("x"))
team = tuple(float(v) for v in opt.get("team", "0.25,0.38,0.62").split(","))
yaw, pitch = float(opt.get("yaw", -35)), float(opt.get("pitch", 4))
crop, top, fx = float(opt.get("crop", 0.45)), float(opt.get("top", 0.04)), float(opt.get("x", 0))
lens = float(opt.get("lens", 85))
tex_dirs = [d for d in opt.get("tex", "").split(";") if d]
hires = dict(kv.split("=", 1) for kv in opt.get("hires", "").split(",") if "=" in kv)


def find(d, name):
    for f in os.listdir(d):
        if f.lower() == name.lower():
            return os.path.join(d, f)
    return None


def texture(name):
    for k, v in hires.items():
        if os.path.splitext(k)[0].lower() == os.path.splitext(name)[0].lower():
            return v
    base = os.path.splitext(name)[0].lower()
    for d in tex_dirs:
        for f in os.listdir(d):
            if os.path.splitext(f)[0].lower() == base:
                return os.path.join(d, f)
    return None


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = int(opt.get("samples", 128))
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"

ms, h = w3dskin.read_meshes(skin_path)
hier, piv = w3dskin.read_skeleton(find(orig_dir, h["hier"] + ".w3d"))
anim, frame = None, 0
if opt.get("anim"):
    an, _, fr = opt["anim"].partition(":")
    anim = w3dskin.read_anim(find(orig_dir, an + ".w3d"))
    frame = anim["frames"] // 2 if fr == "mid" else int(fr or 0)
posed = w3dskin.pose(piv, anim, frame)
sub_bone = {n.split(".", 1)[-1].upper(): b for b, n in h["subs"]}
pts = []
for m in ms:
    if "MUZZLEFX" in m["name"].upper():
        continue
    inf = m["inf"] or [sub_bone.get(m["name"].upper(), 0)] * len(m["verts"])
    vs, ns = w3dskin.to_model(m["verts"], m.get("normals"), inf, posed)
    tris = [t for t in m["tris"] if min(vs[i][2] for i in t) > -60.0]
    if not tris:
        continue
    pts += [vs[i] for t in tris for i in t]
    me = bpy.data.meshes.new(m["name"])
    me.from_pydata(vs, [], [tuple(t) for t in tris])
    if m["uv"]:
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                uvl.data[li].uv = m["uv"][me.loops[li].vertex_index]
    for poly in me.polygons:
        poly.use_smooth = True
    if ns:
        me.normals_split_custom_set_from_vertices([tuple(n) for n in ns])
    mat = bpy.data.materials.new("m_" + m["name"])
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.78
    tex = (m.get("tex") or [None])[0]
    path = texture(tex) if tex else None
    if path:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(path)
        tn.interpolation = "Cubic"
        if tex.upper().startswith("ZHC"):
            # ZHCA: colour = a * team + (1 - a) * texture, a = 1 - alpha (as the engine recolours)
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            inv = nt.nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            nt.links.new(tn.outputs["Alpha"], inv.inputs[1])
            nt.links.new(inv.outputs[0], mix.inputs["Factor"])
            nt.links.new(tn.outputs["Color"], mix.inputs[6])
            mix.inputs[7].default_value = (*team, 1)
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
            if tn.image.channels == 4:
                nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
    me.materials.append(mat)
    ob = bpy.data.objects.new(m["name"], me)
    sc.collection.objects.link(ob)

# camera: yaw 0 looks at the soldier's front (+x), 90 at his left side
zmax = max(p[2] for p in pts)
zmin = max(min(p[2] for p in pts), 0.0)
height = zmax - zmin
cut = zmax - crop * height
upper = [p for p in pts if p[2] >= cut]
cx = sum(p[0] for p in upper) / len(upper)
cy = sum(p[1] for p in upper) / len(upper)
a, e = math.radians(yaw), math.radians(pitch)
d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = lens
cam_data.sensor_fit = "HORIZONTAL"
cam = bpy.data.objects.new("cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
target = Vector((cx, cy, cut + (zmax - cut) * 0.5))
dist = 400.0
cam.location = target + d * dist
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.view_layer.update()
# fit: zmax at `top` below the upper edge, `cut` at the lower edge (vertical span of the frame)
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
for _ in range(6):
    vs_ = [world_to_camera_view(sc, cam, Vector(p)) for p in upper]
    ytop = max(v.y for v in vs_)
    ybot = world_to_camera_view(sc, cam, Vector((cx, cy, cut))).y
    want = 1.0 - top
    span = ytop - ybot
    dist *= span / want
    cam.location = target + d * dist
    bpy.context.view_layer.update()
    vs_ = [world_to_camera_view(sc, cam, Vector(p)) for p in upper]
    ytop = max(v.y for v in vs_)
    xm = (min(v.x for v in vs_) + max(v.x for v in vs_)) / 2
    # shift the camera (lens shift) so the top lands at `want` and the middle at 0.5 + fx
    cam_data.shift_y += (ytop - want) * (H / max(W, H))
    cam_data.shift_x += (xm - (0.5 + fx)) * (W / max(W, H))
    bpy.context.view_layer.update()

# light: EA's portraits are studio photographs, a large soft key from the front (upper left of the camera),
# a fill from the other side and a rim from behind
def area(name, az, el, power, size, col=(1, 1, 1)):
    L = bpy.data.lights.new(name, "AREA")
    L.energy, L.size, L.color = power, size, col
    o = bpy.data.objects.new(name, L)
    sc.collection.objects.link(o)
    aa = a + math.radians(az)
    ee = math.radians(el)
    o.location = target + Vector((math.cos(ee) * math.cos(aa), math.cos(ee) * math.sin(aa), math.sin(ee))) * 120
    o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()


k = float(opt.get("key", 40))
area("key", k, 18, 110000, 90, (1.0, 0.97, 0.92))
area("fill", -60, 5, 45000, 120, (0.92, 0.95, 1.0))
area("rim", 160, 30, 70000, 40, (1.0, 0.98, 0.95))
wd = bpy.data.worlds.new("w")
wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.55, 0.56, 1)
wd.node_tree.nodes["Background"].inputs[1].default_value = 0.6
sc.world = wd
sc.render.filepath = out_path
bpy.ops.render.render(write_still=True)
print(f"portrait: {out_path} ({W}x{H}, {len(pts) // 3} triangles, yaw {yaw}, crop {crop})")
