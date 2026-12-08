# Blender (4.2 LTS) script: imports a W3D model with the OpenSAGE W3D add-on, refines its meshes and exports
# it again, for the higher-detail model experiment of Zero Hour Online.
#
#   blender -b --factory-startup --python smooth-w3d.py -- <addon dir> <in.w3d> <out.w3d> [--levels 1]
#       [--angle 35] [--render <png>]
#
# Refining: one level of subdivision (Catmull-Clark, with the edges sharper than --angle kept hard, so armour
# plates stay flat and only rounded parts get rounder), then the result as triangles. Bones, sub-object names,
# pivots and materials stay as imported, so the game's turret, barrel and effect bones keep working.
# Meshes the game uses for logic (names with "BOX", "COLL", "SHADOW", "FX", or hidden meshes) are left alone.
import bpy, sys, os, math, addon_utils

argv = sys.argv[sys.argv.index("--") + 1:]
addon_dir, src, dst = argv[0], argv[1], argv[2]
levels = int(argv[argv.index("--levels") + 1]) if "--levels" in argv else 1
angle = float(argv[argv.index("--angle") + 1]) if "--angle" in argv else 35.0
render = argv[argv.index("--render") + 1] if "--render" in argv else ""

sys.path.insert(0, addon_dir)
import io_mesh_w3d
io_mesh_w3d.register()

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_mesh.westwood_w3d(filepath=src)

def tris(objs):
    return sum(len(o.data.polygons) for o in objs if o.type == "MESH")

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
before = tris(meshes)
skip = ("BOX", "COLL", "SHADOW", "FX", "BBOX")
done = []
for o in meshes:
    if any(s in o.name.upper() for s in skip) or o.hide_render or len(o.data.polygons) < 8:
        continue
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    # hard edges: by angle, so subdivision rounds only what was meant to be round
    bpy.ops.object.mode_set(mode="EDIT")
    # W3D stores flat-shaded parts with every triangle on its own vertices: weld them first (UVs and normals
    # are per corner, so they survive), or subdivision shrinks each triangle into a blob
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0005)
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.edges_select_sharp(sharpness=math.radians(angle))
    bpy.ops.mesh.mark_sharp()
    bpy.ops.transform.edge_crease(value=1.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    if levels == 0:
        bpy.ops.object.mode_set(mode="OBJECT")
        continue
    m = o.modifiers.new("refine", "SUBSURF")
    m.levels = m.render_levels = levels
    m.uv_smooth = "PRESERVE_BOUNDARIES"
    m.use_creases = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    t = o.modifiers.new("tri", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=t.name)
    o.data.shade_smooth()
    done.append(o.name)
after = tris(meshes)
print(f"refined {len(done)} of {len(meshes)} meshes: {before} -> {after} polygons")

os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
bpy.ops.export_mesh.westwood_w3d(filepath=dst, export_mode="HM", use_existing_skeleton=False)
print("exported", dst)

if render:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = scene.render.resolution_y = 768
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(sun)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.view3d.camera_to_view_selected() if False else None
    cam.location = (40, -40, 32)
    cam.rotation_euler = (math.radians(60), 0, math.radians(45))
    scene.render.filepath = render
    bpy.ops.render.render(write_still=True)
