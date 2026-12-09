"""Real-units cameos: the build-button picture and the selection portrait of a unit, rendered from its new W3D model
(read back with the OpenSAGE W3D importer, as the game would load it) in the look of Zero Hour's own cameos: the
unit big and close, slightly from below for a vehicle, in warm hazy desert light, a pale sky with a sandy ground (a
vehicle) or desert far below (an aircraft). Everything is generated here: no picture is copied.

    blender -b --factory-startup --python cameo.py -- <addon dir> <cameo-jobs.json> <W3D dir> <textures dir> <out dir>
            [--samples 64] [--only <texture>]

<cameo-jobs.json> comes from realunits.py: [{"unit", "model", "texture", "camera": {...}}]. Camera keys (all optional):
  kind      ground | air                 a vehicle on the ground, or an aircraft in flight (default ground)
  yaw       degrees around the unit, 0 looks at its front, 90 at its left side (default -50 ground, -30 air)
  pitch     camera elevation in degrees (default 5 ground, 16 air)
  lens      focal length in mm (36 mm film; default 50)
  fit       height | width: what fill measures (default height on the ground, so a long gun can't shrink a
            tank; width in the air)
  fill      the unit's picture height (or width) over the frame's; above 1 crops it (default 0.8 ground, 1.0 air)
  buttonFill  the same for the build button, which is smaller and wants the unit bigger (default fill * 1.08)
  x, y      where the middle of the unit's picture goes, in frame fractions from the centre (+x right, +y up;
            default y -0.08 on the ground: the unit a little low, sky above it)
  bank      aircraft: roll in degrees (default 30); climb: nose up in degrees (default -8, a shallow dive)
  sun       sun azimuth relative to the camera, degrees (default 60)
  sunHeight sun elevation (default 40)
  team      r,g,b the HOUSECOLOR meshes are multiplied with (default a light khaki)
  hide      comma list of mesh names not drawn (sub-objects the INI shows only with an upgrade, e.g. TURRETUP01). As
            in the game (W3DModelDraw::doHideShowBoneSubObjs), hiding a mesh also hides the meshes on its bone's
            descendant bones, but not other meshes on the same bone
  extra     list of more models drawn with the unit at the same origin, e.g. ["nvloutpost_b"] (a second W3DModelDraw
            of the same object: the Listening outpost's radar mast); they count for the framing too
Output: <out dir>\\Art\\Textures\\<texture>.tga (512 x 256: portrait 240 x 192 at 0,0, button 120 x 96 at 256,0; the INI
declares half that, see realunits.py) and <out dir>\\cameo-preview\\<texture>_{portrait,button}.png at game size.
"""
import json, math, os, re, shutil, sys, tempfile
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
addon_dir, jobs_path, w3d_dir, tex_dir, out_dir = argv[:5]
opts = {argv[i][2:]: argv[i + 1] for i in range(5, len(argv) - 1, 2) if argv[i].startswith("--")}
samples = int(opts.get("samples", "64"))
only = opts.get("only")
jobs = json.load(open(jobs_path, encoding="utf-8-sig"))

sys.path.insert(0, addon_dir)
import io_mesh_w3d  # noqa: E402
io_mesh_w3d.register()

RW, RH = 480, 384          # render size: 4x the game's portrait (120 x 96), 2x the texture's
tex_out = os.path.join(out_dir, "Art", "Textures")
prev_out = os.path.join(out_dir, "cameo-preview")
os.makedirs(tex_out, exist_ok=True)
os.makedirs(prev_out, exist_ok=True)


def is_fx(name):
    # effect meshes the game shows only now and then (muzzle flash, afterburner flames, night headlight beams)
    return any(k in name for k in ("TURRETFX", "BURNERFX", "MUZZLEFX", "HEADLIGHT"))


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.threads_mode = "FIXED"
    sc.render.threads = max(2, (os.cpu_count() or 4) - 4)
    sc.render.resolution_x, sc.render.resolution_y = RW, RH
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    return sc


def base_name(o):
    """A mesh's W3D name: without the container prefix and Blender's .001 suffix for a second model's duplicates."""
    return re.sub(r"\.\d{3}$", "", o.name.upper()).split(".")[-1]


def hidden_meshes(objs, hide):
    """The meshes Hide takes away: those named, and those on a descendant bone of a named mesh's bone (the engine
    hides a sub-object with the bones under it)."""
    named = [o for o in objs if o.type == "MESH" and base_name(o) in hide]
    gone = set(named)
    for o in named:
        arm = o.parent
        if not (arm and arm.type == "ARMATURE" and o.parent_type == "BONE" and o.parent_bone in arm.data.bones):
            continue
        below = {b.name for b in arm.data.bones[o.parent_bone].children_recursive}
        gone |= {m for m in objs if m.type == "MESH" and m.parent == arm and m.parent_type == "BONE" and m.parent_bone in below}
    return gone


def import_model(path, team, hide=()):
    tmp = tempfile.mkdtemp(prefix="rm_cameo_")
    dst = os.path.join(tmp, os.path.basename(path))
    shutil.copy(path, dst)
    for f in os.listdir(tex_dir):
        shutil.copy(os.path.join(tex_dir, f), tmp)
    before = set(bpy.data.objects)
    bpy.ops.import_mesh.westwood_w3d(filepath=dst)
    new = [o for o in bpy.data.objects if o not in before]
    gone = hidden_meshes(new, hide)
    for o in new:
        if o.type != "MESH":
            continue
        name = o.name.upper()
        if is_fx(name) or o in gone:
            o.hide_render = True
            continue
        img = None
        for m in o.data.materials:
            if m and m.use_nodes:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        img = n.image
        mat = bpy.data.materials.new("c_" + o.name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.7
        if img:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            tn.interpolation = "Cubic"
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
    return new, tmp


def ground_material(scale, haze_dist, haze):
    """Sand with soft blotches and ripples, fading into the haze with distance from the camera."""
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    out = n["Material Output"]
    bsdf = n["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    tc = n.new("ShaderNodeTexCoord")
    big = n.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 0.6 / scale
    big.inputs["Detail"].default_value = 6
    L.new(tc.outputs["Object"], big.inputs["Vector"])
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 9.0 / scale
    fine.inputs["Detail"].default_value = 3
    L.new(tc.outputs["Object"], fine.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.40
    ramp.color_ramp.elements[0].color = (0.40, 0.29, 0.19, 1)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (0.84, 0.72, 0.54, 1)
    mix = n.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.25
    L.new(big.outputs["Fac"], mix.inputs[2])
    L.new(fine.outputs["Fac"], mix.inputs[3])
    L.new(mix.outputs[0], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    # haze: 1 - exp(-distance / haze_dist)
    cam = n.new("ShaderNodeCameraData")
    div = n.new("ShaderNodeMath")
    div.operation = "DIVIDE"
    div.inputs[1].default_value = -haze_dist
    L.new(cam.outputs["View Distance"], div.inputs[0])
    ex = n.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    L.new(div.outputs[0], ex.inputs[0])
    inv = n.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(ex.outputs[0], inv.inputs[1])
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*haze, 1)
    ms = n.new("ShaderNodeMixShader")
    L.new(inv.outputs[0], ms.inputs[0])
    L.new(bsdf.outputs[0], ms.inputs[1])
    L.new(em.outputs[0], ms.inputs[2])
    L.new(ms.outputs[0], out.inputs["Surface"])
    return m


def world(sc, kind, haze):
    """What the camera sees: a pale sky over a warm hazy horizon (clouds for an aircraft). What lights the unit:
    an even sky light. The two are split with the camera-ray switch."""
    w = bpy.data.worlds.new("sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    n, L = nt.nodes, nt.links
    bg = n["Background"]
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = n.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.0
    e[0].color = (*haze, 1)
    e[1].position = 0.32
    e[1].color = (0.52, 0.66, 0.84, 1)
    mid = e.new(0.05)
    mid.color = (0.86, 0.85, 0.80, 1)
    L.new(sep.outputs["Z"], ramp.inputs["Fac"])
    col = ramp.outputs["Color"]
    if kind == "air":
        cl = n.new("ShaderNodeTexNoise")
        cl.inputs["Scale"].default_value = 3.0
        cl.inputs["Detail"].default_value = 8
        cl.inputs["Roughness"].default_value = 0.6
        L.new(tc.outputs["Generated"], cl.inputs["Vector"])
        cr = n.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].position = 0.52
        cr.color_ramp.elements[0].color = (0, 0, 0, 1)
        cr.color_ramp.elements[1].position = 0.72
        cr.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1)
        L.new(cl.outputs["Fac"], cr.inputs["Fac"])
        mx = n.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "SCREEN"
        L.new(cr.outputs["Color"], mx.inputs[0])
        L.new(col, mx.inputs[6])
        mx.inputs[7].default_value = (1.0, 0.98, 0.95, 1)
        col = mx.outputs[2]
    light = n.new("ShaderNodeBackground")
    light.inputs["Color"].default_value = (0.72, 0.76, 0.82, 1)
    light.inputs["Strength"].default_value = 0.6
    seen = n.new("ShaderNodeBackground")
    L.new(col, seen.inputs["Color"])
    seen.inputs["Strength"].default_value = 1.0
    lp = n.new("ShaderNodeLightPath")
    ms = n.new("ShaderNodeMixShader")
    L.new(lp.outputs["Is Camera Ray"], ms.inputs[0])
    L.new(light.outputs[0], ms.inputs[1])
    L.new(seen.outputs[0], ms.inputs[2])
    L.new(ms.outputs[0], n["World Output"].inputs["Surface"])
    n.remove(bg)


def model_points(objs):
    """The drawn meshes' vertices in world space, as rendered: the evaluated mesh (modifiers, skinning) through the
    object's world matrix (its bone's rest transform for the importer's bone-parented meshes)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type == "MESH" and not o.hide_render:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            pts += [ev.matrix_world @ v.co for v in me.vertices]
            ev.to_mesh_clear()
    return pts


def frame(sc, co, cam, pts, target, yaw, pitch, fill, fx, fy, fit):
    """Camera looking at target from (yaw, pitch), at the distance where the unit's projected size is fill x the frame
    (fit "height": its height over the frame height, so a long gun can't shrink a tank; "width": its width over the
    frame width), then shifted so the middle of its picture lands at (fx, fy). The horizontal middle is the median of
    the projected vertices, so it sits on the body, not halfway along the gun."""
    a, e = math.radians(yaw), math.radians(pitch)
    dirv = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    dist = 200.0
    cam.shift_x = cam.shift_y = 0
    for _ in range(10):
        co.location = target + dirv * dist
        co.rotation_euler = (target - co.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        vs = [world_to_camera_view(sc, co, p) for p in pts]
        if fit == "height":
            ext = max(v.y for v in vs) - min(v.y for v in vs)
        else:
            ext = max(v.x for v in vs) - min(v.x for v in vs)
        if abs(ext - fill) < 0.002:
            break
        dist *= ext / fill
    vs = [world_to_camera_view(sc, co, p) for p in pts]
    cx = float(np.median([v.x for v in vs])) - 0.5
    cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2 - 0.5
    cam.shift_x = cx - fx
    cam.shift_y = (cy - fy) * RH / RW


def render(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return grade(a.reshape(RH, RW, 4)[::-1, :, :3])        # top row first


def grade(a):
    """Zero Hour's cameos are warm and punchy: a gentle S curve and a warm tint."""
    a = np.clip(a, 0, 1)
    s = a * a * (3 - 2 * a)                     # smoothstep: the S curve
    a = a + 0.35 * (s - a)
    return np.clip(a * np.array([1.04, 1.0, 0.90], np.float32), 0, 1)


def box(a, f):
    h, w, c = a.shape
    return a.reshape(h // f, f, w // f, f, c).mean(axis=(1, 3))


def sharpen(a, amount):
    """Unsharp mask with a 3x3 blur, so small details stay readable at button size."""
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    blur = sum(p[y:y + a.shape[0], x:x + a.shape[1]] for y in range(3) for x in range(3)) / 9.0
    return np.clip(a + amount * (a - blur), 0, 1)


def save_rgb(a, path, fmt):
    h, w, _ = a.shape
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    rgba = np.concatenate([a[::-1], np.ones((h, w, 1), np.float32)], axis=2)
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = fmt
    im.save()
    bpy.data.images.remove(im)


for job in jobs:
    if only and job["texture"].lower() != only.lower():
        continue
    c = job.get("camera") or {}
    kind = c.get("kind", "ground")
    yaw = float(c.get("yaw", -50 if kind == "ground" else -30))
    pitch = float(c.get("pitch", 16 if kind == "air" else 5))
    fit = c.get("fit", "width" if kind == "air" else "height")
    fill = float(c.get("fill", 1.0 if kind == "air" else 0.8))
    bfill = float(c.get("buttonFill", fill * 1.08))
    fx, fy = float(c.get("x", 0.0)), float(c.get("y", 0.0 if kind == "air" else -0.08))
    team = tuple(float(v) for v in str(c.get("team", "0.78,0.74,0.62")).split(","))
    haze = (0.88, 0.84, 0.76)

    sc = setup_scene()
    hide = [h.strip().upper() for h in str(c.get("hide", "")).split(",") if h.strip()]
    tmps = []
    objs, tmp = import_model(os.path.join(w3d_dir, job["model"] + ".w3d"), team, hide)
    extra = c.get("extra") or []
    for m in ([extra] if isinstance(extra, str) else extra):
        more, tmp2 = import_model(os.path.join(w3d_dir, m + ".w3d"), team, hide)
        objs += more
        tmps.append(tmp2)
    if kind == "air":
        # bank and climb: the imported objects that have no parent turn about the model's origin
        piv = bpy.data.objects.new("pivot", None)
        sc.collection.objects.link(piv)
        for o in objs:
            if o.parent is None:
                o.parent = piv
        piv.rotation_euler = Euler((math.radians(float(c.get("bank", 30))), -math.radians(float(c.get("climb", -8))), 0), "XYZ")
        bpy.context.view_layer.update()
    pts = model_points(objs)
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    size = (hi - lo).length
    target = (lo + hi) / 2

    # the ground: under the tracks, or far below the aircraft
    gz = lo.z if kind == "ground" else lo.z - size * 6
    bpy.ops.mesh.primitive_plane_add(size=size * 400, location=(target.x, target.y, gz))
    g = bpy.context.object
    g.data.materials.append(ground_material(size * (1.0 if kind == "ground" else 4.0), size * (12.0 if kind == "ground" else 25.0), haze))
    world(sc, kind, haze)

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 5.0
    sun.color = (1.0, 0.94, 0.84)
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    sa = math.radians(yaw + float(c.get("sun", 60)))
    sh = math.radians(float(c.get("sunHeight", 40)))
    # a sun lamp shines along its -Z: point -Z from the sun's direction towards the unit
    so.rotation_euler = (-Vector((math.cos(sa) * math.cos(sh), math.sin(sa) * math.cos(sh), math.sin(sh)))).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(so)

    cam = bpy.data.cameras.new("cam")
    cam.lens = float(c.get("lens", 50))
    cam.sensor_fit = "HORIZONTAL"
    cam.clip_start = 0.5
    cam.clip_end = size * 400
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co

    work = os.path.join(tmp, "r")
    os.makedirs(work)
    frame(sc, co, cam, pts, target, yaw, pitch, fill, fx, fy, fit)
    portrait = box(render(sc, os.path.join(work, "portrait.png")), 2)          # 240 x 192
    frame(sc, co, cam, pts, target, yaw, pitch, bfill, fx, fy, fit)
    button = sharpen(box(render(sc, os.path.join(work, "button.png")), 4), 0.35)   # 120 x 96

    # 512 x 256 texture; each picture's edge is repeated into the gap so filtering never pulls in a dark seam
    tex = np.zeros((256, 512, 3), np.float32)
    tex[:192, :240] = portrait
    tex[:192, 240:256] = portrait[:, -1:]
    tex[192:, :256] = tex[191:192, :256]
    tex[:96, 256:376] = button
    tex[:96, 376:] = button[:, -1:]
    tex[96:, 256:] = tex[95:96, 256:]
    save_rgb(tex, os.path.join(tex_out, job["texture"] + ".tga"), "TARGA_RAW")
    save_rgb(box(portrait, 2), os.path.join(prev_out, job["texture"] + "_portrait.png"), "PNG")
    save_rgb(box(button, 2), os.path.join(prev_out, job["texture"] + "_button.png"), "PNG")
    save_rgb(portrait, os.path.join(prev_out, job["texture"] + "_portrait2x.png"), "PNG")
    save_rgb(button, os.path.join(prev_out, job["texture"] + "_button2x.png"), "PNG")
    print("cameo", job["texture"], "from", job["model"], flush=True)
    for t in [tmp] + tmps:
        shutil.rmtree(t, ignore_errors=True)
