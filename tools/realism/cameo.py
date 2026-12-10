"""Real-units cameos: the build-button picture and the selection portrait of a unit, rendered from its new W3D model
(read back with the OpenSAGE W3D importer, as the game would load it).

THE RULE (the owner's): a new cameo looks like EA's original cameo of that unit (art style, background, camera angle,
framing and crop, the unit's size and place in the frame, light direction, colour grading, border); the only
difference is that the vehicle shown is the new unit. So by default ("match" mode) a cameo is EA's own picture with the
new unit put in the place of the old one:

  1. EA's picture (portrait 120 x 96 and build button 60 x 48) is read from the player's own install at build time
     (realunits.py finds the images, build.ps1 extracts EA's UI textures; nothing of it is committed to git).
  2. EA's ORIGINAL model (the W3D the new one replaces, also read at build time) is posed with the Cameo camera keys,
     which describe EA's picture: Yaw/Pitch/Bank/Climb = how EA's picture sees the unit; X/Y/Fill/Fit = where the
     original unit's box sits in EA's portrait and how big it is. Its silhouette is where the old unit was.
  3. The new model is posed the same way and framed so that its box has the same centre and size (Fit: area by
     default, or height / width) as the original's: same angle, same place, same scale in the frame.
  4. The old unit is cut out of EA's picture (its silhouette, grown by Pad pixels) and the hole filled from the
     picture around it (exemplar inpainting, camfill.py); the new unit (with its ground shadow for a vehicle) goes on top, its
     brightness, contrast and saturation pulled towards those of EA's unit (Grade), sharpened like EA's paintings.
  5. More units in EA's picture (an A-10 formation, the second Comanche) are Copies: each its own camera keys.
  6. The build button: EA's button is (nearly always) the same painting, zoomed and cropped differently. cameo.py
     finds that crop automatically (image registration of the button on the portrait) and draws the same units into
     EA's button at the same places. ButtonView = 'x,y,s' overrides it. EA's bevelled button edge is kept.

When the keys X/Y/Fill are missing, the fit runs at build time: the original model's silhouette is fitted to EA's
picture (edges and contrast), starting from Yaw/Pitch (Bank/Climb); the log prints the keys it found
("cameo-fit: ..."), to put into build.ps1 so the result no longer depends on the fit. --fit 1 runs that fit for every
job even when the keys are given (to derive or check them) and writes cameo-preview\\<texture>_fit.png (EA's portrait
x4 with the original model's outline as the keys put it, red, and as the fit found it, green).

    blender -b --factory-startup --python cameo.py -- <addon dir> <cameo-jobs.json> <W3D dir> <textures dir> <out dir>
            [--samples 64] [--only <texture>] [--orig <EA W3D dir>] [--ea <dir with EA's UI textures>] [--fit 1]

<cameo-jobs.json> comes from realunits.py: [{"unit", "model", "texture", "orig": {"portrait"|"button": {"image",
"texture", "coords"}}, "camera": {...}}]. Camera keys (all optional):
  match     true | false: EA's picture as above (default true when EA's picture and original model are found); false
            draws the old look (v1): a generated desert backdrop, the unit framed by the keys below
  kind      ground | air                 a vehicle on the ground, or an aircraft in flight (default ground)
  yaw       degrees around the unit, 0 looks at its front, 90 at its left side (default -50 ground, -30 air)
  pitch     camera elevation in degrees (default 5 ground, 16 air)
  lens      focal length in mm (36 mm film; default 50)
  bank      aircraft: roll in degrees (default 30); climb: nose up in degrees (default -8, a shallow dive)
  fit       height | width | area: what fill measures (match: default area = the root of width x height; v1:
            default height on the ground, width in the air)
  fill      match: the ORIGINAL unit's size in EA's portrait (fraction of the frame); v1: the unit's picture height
            (or width) over the frame's; above 1 crops it
  x, y      match: the centre of the ORIGINAL unit's box in EA's portrait; v1: where the middle of the unit's picture
            goes. Frame fractions from the centre (+x right, +y up)
  turn      match: degrees the new unit is turned by on top of Yaw, when its model faces another way than EA's
            (the Pion's gun fires over the rear: Turn = 180 points it where EA's Nuke Cannon points)
  copies    match: more units in EA's picture, a list of {yaw, pitch, bank, climb, x, y, fill} (missing keys: the
            unit's), drawn behind the main one
  buttonView  match: 'x,y,s' EA's button in the portrait's frame: its centre and its size (1 = the same framing);
            default: found automatically
  grade     match: 0..1, how far the new unit's brightness and contrast go towards EA's unit (default 0.5; its own
            hues stay, saturation is only raised)
  fitSolid  match: frame both units by their solid meshes, not their alpha-blended ones (rotor blur discs)
  sunEnergy match: the sun's strength (default 6.5; the sky light is 0.45)
  grain     match: 0..1, the background's grain (sand, gravel) put back into the filled hole (default 0: smooth fill;
            use it with a big Erase, where a smooth patch shows)
  pad       match: pixels (at 240 x 192) the old unit's cut-out grows (default 6, and camfill takes 2 more)
  sky       match: frame height (portrait fractions from the centre, +y up) above which EA's picture is a plain sky:
            the hole there is rebuilt from a smooth fit of the sky around it (no smear), e.g. Sky = 0.1
  texture   match: 0..1, how much of the fill's detail is copied from patches of EA's picture nearby (default 0.35;
            0 where those patches are a fence or a pattern that must not repeat: grain only)
  erase     match: more of EA's picture to cut out and fill: 'x0,y0,x1,y1[;...]' rectangles in the portrait's frame
            fractions (+y up), for parts of the old unit its model does not cover (a raised gun, a painted shadow)
  buttonFill  v1: the same for the build button, which is smaller and wants the unit bigger (default fill * 1.08)
  sun       sun azimuth relative to the camera, degrees (default 60; match: put it where EA's light comes from)
  sunHeight sun elevation (default 40)
  team      r,g,b the HOUSECOLOR meshes are multiplied with (default a light khaki)
  hide      comma list of mesh names not drawn (sub-objects the INI shows only with an upgrade, e.g. TURRETUP01). As
            in the game (W3DModelDraw::doHideShowBoneSubObjs), hiding a mesh also hides the meshes on its bone's
            descendant bones, but not other meshes on the same bone. Hides the original model's too
  anim      skinned infantry only: '<ANIM>:<frame|mid>' (an animation file of the unit's skeleton, in --orig) that
            poses the original and the new model alike (default: the skeleton's bind pose). A skin (a model whose
            HLOD names an external skeleton, <X>_SKL.w3d in --orig) is read with w3dskin.py instead of the importer;
            its ZHC* textures mix the team colour in by their alpha, as the engine does
  extra     list of more models drawn with the unit at the same origin, e.g. ["nvloutpost_b"] (a second W3DModelDraw
            of the same object: the Listening outpost's radar mast); they count for the framing too
Output: <out dir>\\Art\\Textures\\<texture>.tga (512 x 256: portrait 240 x 192 at 0,0, button 120 x 96 at 256,0; the INI
declares half that, see realunits.py) and <out dir>\\cameo-preview\\<texture>_{portrait,button}.png at game size, the
2x pictures, and in match mode EA's pictures <texture>_ea_{portrait,button}.png.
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
orig_dir = opts.get("orig")
ea_dir = opts.get("ea")
fit_all = opts.get("fit", "0") in ("1", "only", "keys")
fit_only = opts.get("fit") in ("only", "keys")    # the fit and its outline pictures only, no renders
fit_none = opts.get("fit") == "keys"              # no search: the outline of the keys as given (and the points, for tools)
bigs = [b for b in opts.get("bigs", "").split(";") if b]    # EA's texture archives, for the original model's colours
jobs = json.load(open(jobs_path, encoding="utf-8-sig"))

sys.path.insert(0, addon_dir)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import io_mesh_w3d  # noqa: E402
import bigtool  # noqa: E402
import camfill  # noqa: E402
io_mesh_w3d.register()

RW, RH = 480, 384          # render size: 4x the game's portrait (120 x 96), 2x the texture's
PW, PH = 240, 192          # portrait in the texture
BW, BH = 120, 96           # button in the texture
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
    sc.render.threads = os.cpu_count() or 4   # every core, at low priority
    sc.render.resolution_x, sc.render.resolution_y = RW, RH
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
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


BIG_INDEX = None
BLENDED = set()     # object names whose W3D shader blends (dest blend not zero): rotor blur discs, glows
OBJ_IMAGES = {}     # object name -> the texture image of each material slot (as imported)


def ea_textures(w3d_path, dst):
    """Copies the textures an original W3D file names out of EA's archives (--bigs) next to it."""
    global BIG_INDEX
    if BIG_INDEX is None:
        BIG_INDEX = {}
        for b in bigs:
            if os.path.exists(b):
                for name, off, size in bigtool.read_index(b):
                    BIG_INDEX.setdefault(os.path.basename(name).lower(), (b, off, size))
    data = open(w3d_path, "rb").read()
    for m in set(re.findall(rb"([A-Za-z0-9_\-]+)\.(?:tga|dds|TGA|DDS)", data)):
        stem = m.decode("latin-1").lower()
        for ext in (".dds", ".tga"):
            hit = BIG_INDEX.get(stem + ext)
            if hit:
                with open(hit[0], "rb") as f:
                    f.seek(hit[1])
                    open(os.path.join(dst, stem + ext), "wb").write(f.read(hit[2]))
                break


SKIN_ANIM = None    # the job's Anim key ('<ANIM>:<frame|mid>'), for skinned infantry


def skin_model(path):
    """(meshes, hlod) when the file is a skin on an external skeleton (EA's infantry), else None (the importer)."""
    import w3dskin
    try:
        ms, h = w3dskin.read_meshes(path)
    except Exception:
        return None
    if not h or not any(m["inf"] for m in ms):
        return None
    return ms, h


def _orig_file(name):
    for d in (orig_dir, w3d_dir):
        if d and os.path.isdir(d):
            for f in os.listdir(d):
                if f.lower() == name.lower() + ".w3d":
                    return os.path.join(d, f)
    raise FileNotFoundError(f"cameo: {name}.w3d not in {orig_dir}")


def build_skin(skin, tex_dir_):
    """Blender meshes of a skin, posed by SKIN_ANIM on its skeleton (as the game draws it). Meshes of bones the
    animation hides (EA sinks a prop's bone far underground) are left out. Each gets a material with its texture
    (from tex_dir_) for import_model's material pass, and the 'rm_skin' mark."""
    import w3dskin
    ms, h = skin
    hier, piv = w3dskin.read_skeleton(_orig_file(h["hier"]))
    anim, frame_ = None, 0
    if SKIN_ANIM:
        name, _, fr = SKIN_ANIM.partition(":")
        anim = w3dskin.read_anim(_orig_file(name))
        frame_ = anim["frames"] // 2 if fr == "mid" else int(fr or 0)
    posed = w3dskin.pose(piv, anim, frame_) if anim else w3dskin.pose(piv)
    sub_bone = {n.split(".", 1)[-1].upper(): b for b, n in h["subs"]}
    for m in ms:
        inf = m["inf"] or [sub_bone.get(m["name"].upper(), 0)] * len(m["verts"])
        vs, ns = w3dskin.to_model(m["verts"], m.get("normals"), inf, posed)
        tris = [t for t in m["tris"] if min(vs[i][2] for i in t) > -60.0]
        if not tris:
            continue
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
        tex = (m.get("tex") or [None])[0]
        if tex:
            mat = bpy.data.materials.new("s_" + m["name"])
            mat.use_nodes = True
            tn = mat.node_tree.nodes.new("ShaderNodeTexImage")
            for f in os.listdir(tex_dir_):
                if os.path.splitext(f)[0].lower() == os.path.splitext(tex)[0].lower():
                    tn.image = bpy.data.images.load(os.path.join(tex_dir_, f))
                    break
            me.materials.append(mat)
        ob = bpy.data.objects.new(m["name"], me)
        ob["rm_skin"] = True
        bpy.context.scene.collection.objects.link(ob)


def import_model(path, team, hide=(), textures=True):
    """Imports a W3D file; returns (all new objects, the meshes that are drawn, temp dir). textures: True = ours (the
    textures dir), "ea" = EA's (from the archives), False = none."""
    tmp = tempfile.mkdtemp(prefix="rm_cameo_")
    dst = os.path.join(tmp, os.path.basename(path))
    shutil.copy(path, dst)
    if textures == "ea":
        ea_textures(path, tmp)
    elif textures:
        for f in os.listdir(tex_dir):
            shutil.copy(os.path.join(tex_dir, f), tmp)
    before = set(bpy.data.objects)
    skin = skin_model(path)
    if skin is not None:
        build_skin(skin, tmp)
    else:
        bpy.ops.import_mesh.westwood_w3d(filepath=dst)
    new = [o for o in bpy.data.objects if o not in before]
    # The W3D importer reuses any armature already in the scene with the hierarchy's name: the original model (same
    # hierarchy name as ours) would then hang on our skeleton and be posed by our animation (the Mi-17's rotors carried
    # to new bones put EA's upper rotor at the tail). A unique name makes the next import build its own skeleton.
    for o in new:
        if o.type == "ARMATURE":
            o.name = o.name + "~" + os.path.basename(tmp)
    gone = hidden_meshes(new, hide)
    drawn = []
    for o in new:
        if o.type != "MESH":
            continue
        name = o.name.upper()
        if is_fx(name) or o in gone or o.display_type in ("WIRE", "BOUNDS") or o.hide_get():   # boxes, hidden meshes
            o.hide_render = True
            continue
        drawn.append(o)
        img = None
        slots = []
        for m in o.data.materials:
            si = None
            if m is not None and str(getattr(getattr(m, "shader", None), "dest_blend", "0")) not in ("0", ""):
                BLENDED.add(o.name)
            if m and m.use_nodes:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        img = si = n.image
            slots.append(si)
        OBJ_IMAGES[o.name] = slots
        mat = bpy.data.materials.new("c_" + o.name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.7
        if img and textures is True:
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
            if o.get("rm_skin") and img.name.lower().startswith("zhc"):
                # ZHCA: colour = a * team + (1 - a) * texture, a = 1 - alpha (W3DAssetManager's recolouring)
                img.alpha_mode = "CHANNEL_PACKED"
                inv = nt.nodes.new("ShaderNodeMath")
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1.0
                nt.links.new(tn.outputs["Alpha"], inv.inputs[1])
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                nt.links.new(inv.outputs[0], mix.inputs["Factor"])
                nt.links.new(col, mix.inputs[6])
                mix.inputs[7].default_value = (*team, 1)
                col = mix.outputs[2]
            nt.links.new(col, bsdf.inputs["Base Color"])
            if "blur" in (tn.image.name or "").lower():     # rotor blur discs: alpha blended, as in the game
                tn.image.alpha_mode = "STRAIGHT"
                nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
                mat.blend_method = "BLEND"
                o.visible_shadow = False
        o.data.materials.clear()
        o.data.materials.append(mat)
    return new, drawn, tmp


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
    """v1 framing. Camera looking at target from (yaw, pitch), at the distance where the unit's projected size is fill x
    the frame (fit "height": its height over the frame height, so a long gun can't shrink a tank; "width": its width over
    the frame width), then shifted so the middle of its picture lands at (fx, fy). The horizontal middle is the median of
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


def render(sc, path, alpha=False):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(RH, RW, 4)[::-1]          # top row first
    return a if alpha else grade(a[:, :, :3])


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


def load_rgb(path):
    im = bpy.data.images.load(path)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1, :, :3].copy()


def save_texture(job, portrait, button):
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


# ---------------------------------------------------------------------------------------------------------------------
# image helpers (numpy, H x W [x C], top row first)

def shift_or(m, dy, dx):
    h, w = m.shape
    out = np.zeros_like(m)
    out[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = m[max(0, -dy):h + min(0, -dy), max(0, -dx):w + min(0, -dx)]
    return out


def dilate(m, r):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dy * dy + dx * dx <= r * r + r:
                out |= shift_or(m, dy, dx)
    return out


def erode(m, r):
    return ~dilate(~m, r)


def resize(a, w, h):
    """Bilinear resize (pixel centres), for EA's pictures to the texture's size."""
    H, W = a.shape[:2]
    ys = np.clip((np.arange(h) + 0.5) * H / h - 0.5, 0, H - 1)
    xs = np.clip((np.arange(w) + 0.5) * W / w - 0.5, 0, W - 1)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    y1, x1 = np.minimum(y0 + 1, H - 1), np.minimum(x0 + 1, W - 1)
    fy, fx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
    a = a if a.ndim == 3 else a[:, :, None]
    out = (a[y0][:, x0] * (1 - fy) * (1 - fx) + a[y0][:, x1] * (1 - fy) * fx + a[y1][:, x0] * fy * (1 - fx) + a[y1][:, x1] * fy * fx)
    return out


def pull_push(img, hole):
    """Fills the hole from the pixels around it: an image pyramid of the known pixels, the coarse levels filling the
    fine ones' holes."""
    c, w = img * (~hole)[:, :, None], (~hole).astype(np.float32)
    levels = []
    while True:
        levels.append((c, w))
        h_, w_ = w.shape
        if min(h_, w_) <= 2:
            break
        ph, pw = h_ % 2, w_ % 2
        c2 = np.pad(c, ((0, ph), (0, pw), (0, 0)), mode="edge")
        w2 = np.pad(w, ((0, ph), (0, pw)), mode="edge")
        c = c2.reshape(c2.shape[0] // 2, 2, c2.shape[1] // 2, 2, 3).sum(axis=(1, 3))
        w = w2.reshape(w2.shape[0] // 2, 2, w2.shape[1] // 2, 2).sum(axis=(1, 3))
    c, w = levels[-1]
    v = c / np.maximum(w, 1e-6)[:, :, None]
    for c, w in reversed(levels[:-1]):
        up = resize(v, w.shape[1], w.shape[0])
        a = np.clip(w, 0, 1)[:, :, None]
        v = a * (c / np.maximum(w, 1e-6)[:, :, None]) + (1 - a) * up
    return np.where(hole[:, :, None], v, img)


def regrain(img, filled, hole, amount=1.0, seed=1):
    """Puts the grain of the picture (its fine detail: sand, gravel) back into a pull-push fill, which is smooth: the
    hole gets the high-pass of known pixels a few shifts away (several shifts, so every hole pixel finds one)."""
    h, w = hole.shape
    p = np.pad(img, ((2, 2), (2, 2), (0, 0)), mode="edge")
    low = sum(p[y:y + h, x:x + w] for y in range(5) for x in range(5)) / 25.0
    hi = img - low
    known = ~dilate(hole, 1)
    add = np.zeros_like(img)
    todo = hole.copy()
    rng = np.random.default_rng(seed)
    for _ in range(400):
        if not todo.any():
            break
        dy, dx = (int(v) for v in rng.integers(-max(h, w) // 2, max(h, w) // 2 + 1, 2))
        ys, xs = np.nonzero(todo)
        sy, sx = ys + dy, xs + dx
        ok = (sy >= 0) & (sy < h) & (sx >= 0) & (sx < w)
        ys, xs, sy, sx = ys[ok], xs[ok], sy[ok], sx[ok]
        ok = known[sy, sx]
        add[ys[ok], xs[ok]] = hi[sy[ok], sx[ok]]
        todo[ys[ok], xs[ok]] = False
    return np.where(hole[:, :, None], filled + amount * add, filled)


def lum(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def match_tone(rgb, sel, ref, g):
    """Pulls the new unit's brightness and contrast (pixels sel) towards EA's unit's (ref: N x 3), its highlights no
    brighter than EA's, and its colour no greyer: the unit keeps its own hues and paint (camouflage, team colour),
    saturation is only ever raised towards EA's."""
    if g <= 0 or sel.sum() < 20 or len(ref) < 20:
        return rgb
    L = lum(rgb)
    Le = lum(ref)
    mn, sn = L[sel].mean(), L[sel].std() + 1e-4
    me, se = Le.mean(), Le.std() + 1e-4
    k = float(np.clip(1 + g * (se / sn - 1), 0.8, 1.35))
    L2 = (L - mn) * k + mn + float(np.clip(0.6 * g * (me - mn), -0.12, 0.12))
    # highlights: a soft knee above the unit's mean so its brightest paint is no whiter than EA's brightest
    qn, qe = float(np.percentile(L2[sel], 98)), float(np.percentile(Le, 98))
    m2 = float(L2[sel].mean())
    if qn > qe + 0.02 and qn > m2 + 0.05:
        s_ = float(np.clip((qe + 0.02 - m2) / (qn - m2), 0.6, 1.0))
        L2 = np.where(L2 > m2, m2 + (L2 - m2) * s_, L2)
    out = rgb * (L2 / np.maximum(L, 1e-4))[:, :, None]          # same hue and chroma ratio, new brightness
    sat_n = (out[sel].max(axis=1) - out[sel].min(axis=1)).mean() + 1e-4
    sat_e = (ref.max(axis=1) - ref.min(axis=1)).mean() + 1e-4
    ks = float(np.clip(1 + g * (sat_e / sat_n - 1), 1.0, 1.4))
    out = L2[:, :, None] + (out - L2[:, :, None]) * ks
    return np.clip(out, 0, 1)


# ---------------------------------------------------------------------------------------------------------------------
# the camera in numpy: the same projection as the Blender camera set by set_camera (checked at the first use)

IMG_CACHE = {}


def image_array(img):
    if img.name not in IMG_CACHE:
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        if w and h:
            img.pixels.foreach_get(a)
        IMG_CACHE[img.name] = a.reshape(h, w, 4)[:, :, :3] if w and h else None
    return IMG_CACHE[img.name]


def surface_points(objs, n=40000, colours=False):
    """Points on the drawn meshes' surfaces in world space (area-weighted, fixed seed) plus every vertex; with
    colours, also each point's texture colour (N x 3, NaN for the vertices and untextured faces)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    V, T, UV, MI, OI = [], [], [], [], []
    imgs = []
    off = 0
    for oi, o in enumerate(objs):
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(ev.matrix_world, np.float32)
        co = co @ M[:3, :3].T + M[:3, 3]
        nt = len(me.loop_triangles)
        tri = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tri)
        if colours:
            lps = np.empty(nt * 3, np.int32)
            me.loop_triangles.foreach_get("loops", lps)
            mi = np.empty(nt, np.int32)
            me.loop_triangles.foreach_get("material_index", mi)
            if me.uv_layers.active:
                uvl = np.empty(len(me.loops) * 2, np.float32)
                me.uv_layers.active.data.foreach_get("uv", uvl)
                UV.append(uvl.reshape(-1, 2)[lps.reshape(-1, 3)])
            else:
                UV.append(np.full((nt, 3, 2), np.nan, np.float32))
            slots = OBJ_IMAGES.get(o.name, [])
            MI.append(np.array([len(imgs) + k if k < len(slots) else -1 for k in mi], np.int32))
            imgs += slots
        V.append(co)
        T.append(tri.reshape(-1, 3) + off)
        off += len(co)
        ev.to_mesh_clear()
    if not V:
        return (np.zeros((0, 3)), np.zeros((0, 3))) if colours else np.zeros((0, 3))
    V, T = np.concatenate(V), np.concatenate(T)
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rng = np.random.default_rng(1)
    pick = rng.choice(len(T), size=n, p=area / area.sum()) if area.sum() > 0 else np.zeros(0, int)
    u, v = rng.random(len(pick)), rng.random(len(pick))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    pts = a[pick] + (b[pick] - a[pick]) * u[:, None] + (c[pick] - a[pick]) * v[:, None]
    P = np.concatenate([V, pts]).astype(np.float64)
    if not colours:
        return P
    UV, MI = np.concatenate(UV), np.concatenate(MI)
    uv = UV[pick, 0] + (UV[pick, 1] - UV[pick, 0]) * u[:, None] + (UV[pick, 2] - UV[pick, 0]) * v[:, None]
    col = np.full((len(pick), 3), np.nan, np.float32)
    mi = MI[pick]
    for k, img in enumerate(imgs):
        sel = (mi == k) & np.isfinite(uv[:, 0])
        arr = image_array(img) if img is not None and sel.any() else None
        if arr is None:
            continue
        h, w = arr.shape[:2]
        x = (np.floor((uv[sel, 0] % 1.0) * w).astype(int)) % w
        y = (np.floor((uv[sel, 1] % 1.0) * h).astype(int)) % h
        col[sel] = arr[y, x]
    C = np.concatenate([np.full((len(V), 3), np.nan, np.float32), col])
    return P, C


class Cam:
    def __init__(self, yaw, pitch, lens, target, dist=200.0, sx=0.0, sy=0.0):
        self.yaw, self.pitch, self.lens, self.target = yaw, pitch, lens, np.array(target, float)
        self.dist, self.sx, self.sy = dist, sx, sy

    def basis(self):
        a, e = math.radians(self.yaw), math.radians(self.pitch)
        d = np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)])
        loc = self.target + d * self.dist
        f = -d
        r = np.cross(f, [0, 0, 1.0])
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        return loc, r, u, f

    def project(self, P):
        """View coordinates as world_to_camera_view: x, y in 0..1 over the frame (y up)."""
        loc, r, u, f = self.basis()
        d = P - loc
        z = d @ f
        k = self.lens / 36.0
        x = 0.5 + k * (d @ r) / z - self.sx
        y = 0.5 + k * (d @ u) / z * (RW / RH) - self.sy * (RW / RH)
        self.depth = z
        return x, y


def measure(x, y, fit):
    w, h = x.max() - x.min(), y.max() - y.min()
    return h if fit == "height" else w if fit == "width" else math.sqrt(w * h)


def place(P, yaw, pitch, lens, X, Y, F, fit):
    """The camera from (yaw, pitch) at which the points' box has size F (fit measure) and its centre at (X, Y)."""
    lo, hi = P.min(axis=0), P.max(axis=0)
    cam = Cam(yaw, pitch, lens, (lo + hi) / 2, dist=float(np.linalg.norm(hi - lo)) * 3)
    for _ in range(20):
        x, y = cam.project(P)
        ext = measure(x, y, fit)
        if abs(ext - F) < 0.0005:
            break
        cam.dist *= ext / F
    x, y = cam.project(P)
    cam.sx = (x.min() + x.max()) / 2 - 0.5 - X
    cam.sy = ((y.min() + y.max()) / 2 - 0.5 - Y) * RH / RW
    return cam


def set_camera(sc, co, cd, cam):
    loc, r, u, f = cam.basis()
    co.location = Vector(loc)
    co.rotation_euler = Vector(-(loc - cam.target)).to_track_quat("-Z", "Y").to_euler()
    cd.lens = cam.lens
    cd.shift_x, cd.shift_y = cam.sx, cam.sy
    bpy.context.view_layer.update()


def splat(x, y, w, h):
    """A silhouette from projected surface points: the pixels they hit, closed."""
    c = np.floor(x * w).astype(int)
    r = np.floor((1 - y) * h).astype(int)
    ok = (c >= -2) & (c < w + 2) & (r >= -2) & (r < h + 2)
    m = np.zeros((h + 4, w + 4), bool)
    m[r[ok] + 2, c[ok] + 2] = True
    m = erode(dilate(m, 1), 1)
    return m[2:-2, 2:-2]


# ---------------------------------------------------------------------------------------------------------------------
# the fit: the original model's silhouette on EA's portrait

def rotate(P, bank, climb):
    """The points of the model posed at bank 0, climb 0, turned as the pivot turns them (Euler XYZ (bank, -climb, 0))."""
    b, c = math.radians(bank), -math.radians(climb)
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    Ry = np.array([[math.cos(c), 0, math.sin(c)], [0, 1, 0], [-math.sin(c), 0, math.cos(c)]])
    return P @ (Ry @ Rx).T


def colour_splat(x, y, z, C, w, h):
    """The original model's texture colours seen through the camera (nearest point wins), and where it has any."""
    ok = np.isfinite(C[:, 0])
    c = np.floor(x[ok] * w).astype(int)
    r = np.floor((1 - y[ok]) * h).astype(int)
    zz, cc = z[ok], C[ok]
    inside = (c >= 0) & (c < w) & (r >= 0) & (r < h)
    c, r, zz, cc = c[inside], r[inside], zz[inside], cc[inside]
    order = np.argsort(-zz)          # far first: the near points overwrite them
    img = np.zeros((h, w, 3), np.float32)
    has = np.zeros((h, w), bool)
    img[r[order], c[order]] = cc[order]
    has[r[order], c[order]] = True
    return img, has


def fit_score(P, C, cam, G, img):
    """How well the original model, seen through cam, lies on EA's picture: its outline on the picture's edges, its
    inside unlike the ring around it, and its texture's light and dark where the picture's are."""
    h, w = G.shape
    x, y = cam.project(P)
    S = splat(x, y, w, h)
    if S.sum() < 30:
        return -1.0
    edge = (S & ~erode(S, 1)) | (dilate(S, 1) & ~S)
    edge[:1, :] = edge[-1:, :] = False
    edge[:, :1] = edge[:, -1:] = False
    e = G[edge].mean() if edge.any() else 0.0
    inner = erode(S, 1)
    ring = dilate(S, 3) & ~S
    con = 0.0
    if inner.sum() >= 10 and ring.sum() >= 10:
        con = min(np.abs(img[inner].mean(axis=0) - img[ring].mean(axis=0)).sum() / 0.3, 1.0)
    ncc = 0.0
    if C is not None:
        col, has = colour_splat(x, y, cam.depth, C, w, h)
        has &= S
        if has.sum() > 40:
            a, b = lum(col)[has], lum(img)[has]
            a, b = a - a.mean(), b - b.mean()
            ncc = float((a * b).sum() / math.sqrt((a * a).sum() * (b * b).sum() + 1e-9))
    return float(e + 0.3 * con + 0.6 * ncc)


def fit_unit(P0, C0, ea, k, kind, wide=True):
    """Search over yaw, pitch (bank, climb for aircraft), x, y and log size, from the keys k (several starts around
    them when wide, then coordinate descent). P0, C0: the original model's points and colours at bank 0, climb 0.
    Returns the improved keys and the score."""
    gray = lum(ea)
    p = np.pad(gray, 1, mode="edge")
    blur = sum(p[y:y + gray.shape[0], x:x + gray.shape[1]] for y in range(3) for x in range(3)) / 9.0
    gy, gx = np.gradient(blur)
    G = np.hypot(gx, gy)
    G = np.clip(G / (np.percentile(G, 95) + 1e-6), 0, 1)
    names = ["yaw", "pitch", "x", "y", "lf"] + (["bank", "climb"] if kind == "air" else [])
    cache = {}

    def score(c):
        key = tuple(round(c[n], 4) for n in names)
        if key not in cache:
            P = rotate(P0, c.get("bank", 0), c.get("climb", 0)) if kind == "air" else P0
            cam = place(P, c["yaw"], c["pitch"], c["lens"], c["x"], c["y"], math.exp(c["lf"]), c["fit"])
            cache[key] = fit_score(P, C0, cam, G, ea)
        return cache[key]

    def descend(cur, big):
        steps = {"yaw": 8.0, "pitch": 6.0, "x": 0.04, "y": 0.04, "lf": 0.08, "bank": 8.0, "climb": 6.0}
        if not big:
            steps = {n: v * 0.5 for n, v in steps.items()}
        best = score(cur)
        while steps["x"] > 0.003:
            better = False
            for n in names:
                for sgn in (1, -1):
                    c = dict(cur)
                    c[n] = cur[n] + sgn * steps[n]
                    if n == "pitch":
                        c[n] = float(np.clip(c[n], -10, 85))
                    s = score(c)
                    if s > best + 1e-5:
                        best, cur, better = s, c, True
            if not better:
                steps = {n: v * 0.5 for n, v in steps.items()}
        return cur, best

    start = dict(k, lf=math.log(k["fill"]))
    starts = [start]
    if wide:
        starts += [dict(start, yaw=start["yaw"] + dy, pitch=float(np.clip(start["pitch"] + dp, -5, 80)))
                   for dy in (-24, 0, 24) for dp in (-12, 0, 12) if (dy, dp) != (0, 0)]
    best = (-9, None)
    for st in starts:
        cur, sc = descend(st, wide)
        if sc > best[0]:
            best = (sc, cur)
    cur = dict(best[1])
    cur["fill"] = math.exp(cur.pop("lf"))
    return cur, best[0]


def outline_png(ea, cams_colors, path, k=4):
    """EA's portrait x k with outlines of the original model as each camera puts it: [(points, camera, colour)]."""
    h, w = ea.shape[:2]
    big = np.repeat(np.repeat(ea, k, axis=0), k, axis=1)
    for P, cam, col in cams_colors:
        x, y = cam.project(P)
        S = erode(dilate(splat(x, y, w * k, h * k), 2), 2)
        edge = S & ~erode(S, 1)
        big[S] = big[S] * 0.6 + np.array(col, np.float32) * 0.4
        big[edge] = col
    save_rgb(big, path, "PNG")


# ---------------------------------------------------------------------------------------------------------------------
# EA's button on its portrait

def register(P, B):
    """Where EA's button picture sits in its portrait's frame: (x, y, s) = its centre (frame fractions from the
    portrait's centre, +y up) and its size relative to the portrait's frame. Normalised cross-correlation of the
    overlap, coarse grid then fine. Returns (x, y, s, score)."""
    gp, gb = lum(P), lum(B)
    hb, wb = gb.shape

    def sample(img, X, Y):     # X, Y: frame fractions (-0.5..0.5, +y up) -> bilinear sample, valid mask
        h, w = img.shape
        c = (X + 0.5) * w - 0.5
        r = (0.5 - Y) * h - 0.5
        ok = (c >= 0) & (c <= w - 1) & (r >= 0) & (r <= h - 1)
        c, r = np.clip(c, 0, w - 1), np.clip(r, 0, h - 1)
        c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
        c1, r1 = np.minimum(c0 + 1, w - 1), np.minimum(r0 + 1, h - 1)
        fc, fr = c - c0, r - r0
        v = img[r0, c0] * (1 - fr) * (1 - fc) + img[r0, c1] * (1 - fr) * fc + img[r1, c0] * fr * (1 - fc) + img[r1, c1] * fr * fc
        return v, ok

    # button pixel centres (inside its 2 px bevel) in its own frame fractions
    ys, xs = np.mgrid[2:hb - 2, 2:wb - 2]
    u = (xs + 0.5) / wb - 0.5
    v = 0.5 - (ys + 0.5) / hb
    b = gb[2:hb - 2, 2:wb - 2].ravel()
    u, v = u.ravel(), v.ravel()

    def ncc(x, y, s):
        X = x[:, None] + s[:, None] * u[None]
        Y = y[:, None] + s[:, None] * v[None]
        val, ok = sample(gp, X, Y)
        n = ok.sum(axis=1)
        okf = ok.astype(np.float32)
        mv = (val * okf).sum(axis=1) / np.maximum(n, 1)
        mb = (b[None] * okf).sum(axis=1) / np.maximum(n, 1)
        dv, db = (val - mv[:, None]) * okf, (b[None] - mb[:, None]) * okf
        sc = (dv * db).sum(axis=1) / np.sqrt((dv * dv).sum(axis=1) * (db * db).sum(axis=1) + 1e-9)
        return np.where(n >= 0.45 * len(b), sc, -1)

    best = (-2, 0, 0, 1)
    for s in np.exp(np.linspace(math.log(0.45), math.log(1.8), 28)):
        g = np.arange(-0.7, 0.7001, 0.02)
        xg, yg = np.meshgrid(g, g)
        xg, yg = xg.ravel(), yg.ravel()
        sc = ncc(xg, yg, np.full(len(xg), s))
        i = int(np.argmax(sc))
        if sc[i] > best[0]:
            best = (float(sc[i]), float(xg[i]), float(yg[i]), float(s))
    sc, x, y, s = best
    step = [0.01, 0.01, 0.03]
    for _ in range(4):
        g = np.linspace(-1, 1, 7)
        X, Y, S = np.meshgrid(x + g * step[0], y + g * step[1], s * np.exp(g * step[2]))
        r = ncc(X.ravel(), Y.ravel(), S.ravel())
        i = int(np.argmax(r))
        if r[i] > sc:
            sc, x, y, s = float(r[i]), float(X.ravel()[i]), float(Y.ravel()[i]), float(S.ravel()[i])
        step = [t * 0.4 for t in step]
    return x, y, s, sc


# ---------------------------------------------------------------------------------------------------------------------

def ea_picture(info):
    """EA's picture (H x W x 3) from its UI texture and MappedImage coordinates (Texture* sizes as declared)."""
    if not (info and ea_dir):
        return None
    path = None
    for d in (os.path.join(ea_dir, "Data", "English", "Art", "Textures"), os.path.join(ea_dir, "Art", "Textures"), ea_dir):
        for f in (os.listdir(d) if os.path.isdir(d) else []):
            if f.lower() == info["texture"].lower():
                path = os.path.join(d, f)
    if not path:
        return None
    a = load_rgb(path)
    sw, sh = info.get("size", [512, 512])
    fx, fy = a.shape[1] / sw, a.shape[0] / sh
    l, t, r, b = info["coords"]
    return a[int(t * fy):int(b * fy), int(l * fx):int(r * fx)]


def num_keys(c, kind):
    k = {"yaw": float(c.get("yaw", -50 if kind == "ground" else -30)),
         "pitch": float(c.get("pitch", 16 if kind == "air" else 5)),
         "lens": float(c.get("lens", 50)),
         "bank": float(c.get("bank", 30)) if kind == "air" else 0.0,
         "climb": float(c.get("climb", -8)) if kind == "air" else 0.0,
         "x": float(c.get("x", 0.0)), "y": float(c.get("y", 0.0)),
         "fill": float(c.get("fill", 0.75)), "fit": str(c.get("fit", "area")).lower()}
    return k


def keys_text(k, kind):
    s = f"Yaw = {k['yaw']:.0f}; Pitch = {k['pitch']:.0f}; "
    if kind == "air":
        s += f"Bank = {k['bank']:.0f}; Climb = {k['climb']:.0f}; "
    s += f"X = {k['x']:.2f}; Y = {k['y']:.2f}; Fill = {k['fill']:.2f}"
    if k["fit"] != "area":
        s += f"; Fit = '{k['fit']}'"
    return s


def do_match(job, c, kind, P_ea, B_ea):
    team = tuple(float(v) for v in str(c.get("team", "0.78,0.74,0.62")).split(","))
    hide = [h.strip().upper() for h in str(c.get("hide", "")).split(",") if h.strip()]
    extra = c.get("extra") or []
    extra = [extra] if isinstance(extra, str) else extra
    sc = setup_scene()
    sc.render.film_transparent = True
    tmps = []
    new_all, new_drawn, t = import_model(os.path.join(w3d_dir, job["model"] + ".w3d"), team, hide)
    tmps.append(t)
    for m in extra:
        a, d, t = import_model(os.path.join(w3d_dir, m + ".w3d"), team, hide)
        new_all += a
        new_drawn += d
        tmps.append(t)
    old_all, old_drawn, t = import_model(os.path.join(orig_dir, job["model"] + ".w3d"), team, hide, textures="ea")
    tmps.append(t)
    for m in extra:
        if os.path.exists(os.path.join(orig_dir, m + ".w3d")):
            a, d, t = import_model(os.path.join(orig_dir, m + ".w3d"), team, hide, textures="ea")
            old_all += a
            old_drawn += d
            tmps.append(t)
    piv = bpy.data.objects.new("pivot", None)
    sc.collection.objects.link(piv)
    for o in new_all + old_all:
        if o.parent is None:
            o.parent = piv

    def pose(bank, climb):
        piv.rotation_euler = Euler((math.radians(bank), -math.radians(climb), 0), "XYZ")
        bpy.context.view_layer.update()

    pts_cache = {}

    def points(which, bank, climb):
        key = (which, round(bank, 3), round(climb, 3))
        if key not in pts_cache:
            pose(bank, climb)
            # FitSolid: both units framed by their solid parts: alpha-blended meshes (rotor blur discs, EA's and ours)
            # are translucent smears whose size says little about the unit's (the keys then describe EA's model
            # without its blur props)
            drawn = new_drawn if which == "new" else old_drawn
            if str(c.get("fitSolid", "")).lower() in ("1", "true", "$true", "yes"):
                drawn = [o for o in drawn if o.name not in BLENDED] or drawn
            pts_cache[key] = surface_points(drawn)
        return pts_cache[key]

    # the keys: given, or fitted to EA's portrait
    base = num_keys(c, kind)
    if fit_all or "fill" not in c:
        pose(0, 0)
        P0, C0 = surface_points(old_drawn, colours=True)
        if fit_none:
            np.savez_compressed(os.path.join(prev_out, job["texture"] + "_orig_points.npz"), P=P0, C=C0)
            fitted, score = dict(base), 0.0
        else:
            fitted, score = fit_unit(P0, C0, P_ea, base, kind, wide="fill" not in c or fit_only)
        print(f"cameo-fit: {job['texture']} score {score:.3f}: {keys_text(fitted, kind)}", flush=True)
        given, found = [base], [fitted]
        for i, cp in enumerate(c.get("copies") or []):
            ck = dict(base, **{kk.lower(): (float(vv) if kk.lower() != "fit" else vv) for kk, vv in cp.items()})
            fc, sc2 = (dict(ck), 0.0) if fit_none else fit_unit(P0, C0, P_ea, ck, kind, wide=False)
            print(f"cameo-fit: {job['texture']} copy {i + 1} score {sc2:.3f}: {keys_text(fc, kind)}", flush=True)
            given.append(ck)
            found.append(fc)

        def cams(ks, col):
            out = []
            for u in ks:
                Pu = rotate(P0, u["bank"], u["climb"])
                out.append((Pu, place(Pu, u["yaw"], u["pitch"], u["lens"], u["x"], u["y"], u["fill"], u["fit"]), col))
            return out
        outline_png(P_ea, cams(given, (1, 0, 0)), os.path.join(prev_out, job["texture"] + "_keys.png"))
        outline_png(P_ea, cams(found, (0, 1, 0)), os.path.join(prev_out, job["texture"] + "_fit.png"))
        if "fill" not in c:
            base = fitted
        if fit_only:
            for t in tmps:
                shutil.rmtree(t, ignore_errors=True)
            return None, None
    units = [base]
    for cp in c.get("copies") or []:
        units.append(dict(base, **{k: (float(v) if k != "fit" else v) for k, v in {kk.lower(): vv for kk, vv in cp.items()}.items()}))
    units.sort(key=lambda u: u["fill"])        # the small (far) ones first

    # the sun: as v1, relative to the main unit's camera
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 5.0
    sun.color = (1.0, 0.94, 0.84)
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    sa = math.radians(base["yaw"] + float(c.get("sun", 60)))
    sh = math.radians(float(c.get("sunHeight", 40)))
    so.rotation_euler = (-Vector((math.cos(sa) * math.cos(sh), math.sin(sa) * math.cos(sh), math.sin(sh)))).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(so)
    sun.energy = float(c.get("sunEnergy", 6.5))     # EA's paintings: a strong key light, deep shade
    w = bpy.data.worlds.new("light")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.72, 0.76, 0.82, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.45

    # ground units: a shadow catcher under the tracks (its shadow lands on EA's ground)
    catcher = None
    if kind == "ground":
        pose(0, 0)
        Pn = points("new", 0, 0)
        lo, hi = Pn.min(axis=0), Pn.max(axis=0)
        bpy.ops.mesh.primitive_plane_add(size=float(np.linalg.norm(hi - lo)) * 6, location=((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
        catcher = bpy.context.object
        catcher.is_shadow_catcher = True

    cd = bpy.data.cameras.new("cam")
    cd.sensor_fit = "HORIZONTAL"
    cd.clip_start = 0.5
    cd.clip_end = 100000
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    sc.camera = co
    work = os.path.join(tmps[0], "r")
    os.makedirs(work)
    checked = [False]

    def layers(view):
        """For the picture seen through view = (x, y, s) of the portrait's frame: per unit (small first) the new unit's
        render (RGBA) and the old unit's silhouette (alpha), RW x RH."""
        vx, vy, vs = view
        out = []
        for i, u in enumerate(units):
            X, Y, F = (u["x"] - vx) / vs, (u["y"] - vy) / vs, u["fill"] / vs
            pose(u["bank"], u["climb"])
            Po, Pn = points("old", u["bank"], u["climb"]), points("new", u["bank"], u["climb"])
            cam_o = place(Po, u["yaw"], u["pitch"], u["lens"], X, Y, F, u["fit"])
            # Turn: the new model faces another way than EA's (a gun that fires over the rear): turned on its own
            cam_n = place(Pn, u["yaw"] + float(c.get("turn", 0)), u["pitch"], u["lens"], X, Y, F, u["fit"])
            # the old unit's silhouette: its model alone, a quick render (alpha only)
            for o in new_drawn:
                o.hide_render = True
            for o in old_drawn:
                o.hide_render = False
            if catcher:
                catcher.hide_render = True
            set_camera(sc, co, cd, cam_o)
            if not checked[0]:      # the numpy camera must be Blender's
                p = Po[::max(1, len(Po) // 50)]
                x, y = cam_o.project(p)
                bx = np.array([world_to_camera_view(sc, co, Vector(q))[:2] for q in p])
                err = float(np.abs(bx - np.stack([x, y], 1)).max())
                print(f"cameo: camera check {err:.5f}", flush=True)
                if err > 0.002:
                    raise RuntimeError(f"numpy camera differs from Blender's by {err}")
                checked[0] = True
            keep = sc.cycles.samples
            sc.cycles.samples = 4
            sc.cycles.use_denoising = False
            old_a = render(sc, os.path.join(work, f"old{i}.png"), alpha=True)[:, :, 3]
            sc.cycles.samples = keep
            sc.cycles.use_denoising = True
            for o in old_drawn:
                o.hide_render = True
            for o in new_drawn:
                o.hide_render = False
            if catcher:
                catcher.hide_render = False
                catcher.location.z = Pn[:, 2].min() if u["bank"] == 0 and u["climb"] == 0 else -1e5
            set_camera(sc, co, cd, cam_n)
            new = render(sc, os.path.join(work, f"new{i}.png"), alpha=True)
            out.append((new, old_a))
        return out

    def compose(ea, view, w_, h_, f, border):
        """EA's picture ea (its own size) with the old units replaced: w_ x h_ (render downsampled by f)."""
        bg = resize(ea, w_, h_)
        ls = layers(view)
        hole = np.zeros((h_, w_), bool)
        old_union = np.zeros((h_, w_), np.float32)
        for new, old_a in ls:
            oa = box(old_a[:, :, None], f)[:, :, 0]
            old_union = np.maximum(old_union, oa)
        pad = max(1, int(round(float(c.get("pad", 6)) * w_ / PW)))
        hole = dilate(old_union > 0.25, pad)
        # Erase: more of EA's picture to fill (parts of the old unit its model does not cover: a raised gun, a
        # painted shadow), rectangles 'x0,y0,x1,y1' in the portrait's frame fractions (+y up), ';' between them
        vx, vy, vs = view
        for rect in [r for r in str(c.get("erase", "")).split(";") if r.strip()]:
            x0, y0, x1, y1 = [(float(t) - (vx if i % 2 == 0 else vy)) / vs for i, t in enumerate(rect.split(","))]
            c0, c1 = int(round((0.5 + min(x0, x1)) * w_)), int(round((0.5 + max(x0, x1)) * w_))
            r0, r1 = int(round((0.5 - max(y0, y1)) * h_)), int(round((0.5 - min(y0, y1)) * h_))
            hole[max(0, r0):max(0, r1), max(0, c0):max(0, c1)] = True
        ref = bg[erode(old_union > 0.9, 1)]
        if not border:                          # for tools (camfill tests): EA's portrait and the hole
            np.savez_compressed(os.path.join(prev_out, job["texture"] + "_fill.npz"), bg=bg.astype(np.float32), hole=hole)
        # Sky: the frame height (portrait fractions, +y up) above which the hole is a plain sky, rebuilt by a fit
        sky = None
        if c.get("sky") is not None:
            sky = int(round((0.5 - (float(c["sky"]) - vy) / vs) * h_))
        out = camfill.fill(bg, hole, sky=sky, texture=float(c.get("texture", 0.35)))   # EA's picture rebuilt (camfill.py)
        if float(c.get("grain", 0)) > 0:
            out = regrain(bg, out, hole, float(c.get("grain", 0)))
        g = float(c.get("grade", 0.5))
        for new, old_a in ls:
            rgba = box(new, f)
            a = rgba[:, :, 3:4]
            body = (a[:, :, 0] > 0.97) & (lum(rgba[:, :, :3]) > 0.02)
            rgb = np.where(a > 1e-4, rgba[:, :, :3] / np.maximum(a, 1e-4), 0)
            rgb = np.clip(rgb, 0, 1)
            rgb = rgb + 0.35 * (rgb * rgb * (3 - 2 * rgb) - rgb)       # the S curve of v1's grade: punchier
            rgb = sharpen(match_tone(rgb, body, ref, g), 0.45)
            out = rgb * a + out * (1 - a)
        if border:
            ring = np.ones((h_, w_), bool)
            ring[border:-border, border:-border] = False
            out[ring] = bg[ring]
        return np.clip(out, 0, 1)

    portrait = compose(P_ea, (0.0, 0.0, 1.0), PW, PH, 2, 0)
    if B_ea is not None:
        if c.get("buttonView"):
            view = tuple(float(v) for v in str(c["buttonView"]).split(","))
            how = "keys"
        else:
            x, y, s, score = register(P_ea, B_ea)
            view, how = (x, y, s), f"found, score {score:.2f}"
            if score < 0.5:
                print(f"cameo: {job['texture']}: EA's button does not match its portrait well (score {score:.2f}); set ButtonView", flush=True)
        print(f"cameo: {job['texture']} button view {view[0]:.3f},{view[1]:.3f},{view[2]:.3f} ({how})", flush=True)
        button = sharpen(compose(B_ea, view, BW, BH, 4, 4), 0.2)
    else:
        button = resize(portrait, BW, BH)
    for t in tmps:
        shutil.rmtree(t, ignore_errors=True)
    return portrait, button


def do_v1(job, c, kind):
    yaw = float(c.get("yaw", -50 if kind == "ground" else -30))
    pitch = float(c.get("pitch", 16 if kind == "air" else 5))
    fit = c.get("fit", "width" if kind == "air" else "height")
    fill = float(c.get("fill", 1.0 if kind == "air" else 0.8))
    bfill = float(c.get("buttonFill", fill * 1.08))
    fx, fy = float(c.get("x", 0.0)), float(c.get("y", 0.0 if kind == "air" else -0.08))
    team = tuple(float(v) for v in str(c.get("team", "0.78,0.74,0.62")).split(","))
    haze = (0.88, 0.84, 0.76)

    sc = setup_scene()
    sc.render.image_settings.color_mode = "RGB"
    hide = [h.strip().upper() for h in str(c.get("hide", "")).split(",") if h.strip()]
    tmps = []
    objs, _, tmp = import_model(os.path.join(w3d_dir, job["model"] + ".w3d"), team, hide)
    extra = c.get("extra") or []
    for m in ([extra] if isinstance(extra, str) else extra):
        more, _, tmp2 = import_model(os.path.join(w3d_dir, m + ".w3d"), team, hide)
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
    for t in [tmp] + tmps:
        shutil.rmtree(t, ignore_errors=True)
    return portrait, button


for job in jobs:
    if only and job["texture"].lower() not in [o.lower() for o in only.split(",")]:
        continue
    c = {k[:1].lower() + k[1:]: v for k, v in (job.get("camera") or {}).items()}
    SKIN_ANIM = c.get("anim")
    kind = c.get("kind", "ground")
    orig = job.get("orig") or {}
    P_ea = ea_picture(orig.get("portrait"))
    B_ea = ea_picture(orig.get("button"))
    match = str(c.get("match", True)).lower() not in ("false", "0", "no")
    have_orig = bool(orig_dir) and os.path.exists(os.path.join(orig_dir, job["model"] + ".w3d"))
    if match and P_ea is not None and have_orig:
        save_rgb(P_ea, os.path.join(prev_out, job["texture"] + "_ea_portrait.png"), "PNG")
        if B_ea is not None:
            save_rgb(B_ea, os.path.join(prev_out, job["texture"] + "_ea_button.png"), "PNG")
        portrait, button = do_match(job, c, kind, P_ea, B_ea)
        how = "EA's picture"
        if portrait is None:
            continue
    else:
        if match:
            print(f"cameo: {job['texture']}: no EA picture or original model (orig {orig_dir}, ea {ea_dir}): the v1 look", flush=True)
        portrait, button = do_v1(job, c, kind)
        how = "v1"
    save_texture(job, portrait, button)
    print("cameo", job["texture"], "from", job["model"], f"({how})", flush=True)
