"""Shared Blender helpers for the realism mod's unit models (Blender 4.2 LTS, run headless).

Geometry is built with bmesh from simple, dimensioned primitives (boxes, extruded side profiles, lofted
plan outlines, cylinders), every face tagged with a paint class. Then: one shared UV atlas over all body
parts, Cycles CPU bakes (ambient occlusion plus procedural masks), numpy texture compositing, and export
of each part as a W3D mesh (w3dwrite.py) on the bones of the original model.

Nothing here is taken from EA's files: the only thing read from the original model is its bone table, at
build time, so the new model keeps the exact bones (see bonecheck.py).
"""
import math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import w3dwrite  # noqa: E402

# paint classes (face attribute "paint"); the texture compositor gives each its own look
PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT = range(8)
NPAINT = 8


# ------------------------------------------------------------------------------------------- building
class Builder:
    """Collects geometry for one part (one W3D mesh). Coordinates in metres, model frame: x forward,
    y left, z up. A transform (Matrix) maps metres to game units when the part becomes an object."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.paint = self.bm.faces.layers.float.new("paint")
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.grp = self.bm.faces.layers.int.new("group")
        self.group = 0          # faces get this group id (variants drop groups: missing skirt panels etc.)

    def _face(self, verts, paint, uvs=None):
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f[self.paint] = float(paint)
        f[self.grp] = self.group
        if uvs:
            for loop, uv in zip(f.loops, uvs):
                loop[self.uv].uv = uv
        return f

    def poly(self, pts, paint=PAINT_BODY, uvs=None):
        vs = [self.bm.verts.new(p) for p in pts]
        return self._face(vs, paint, uvs)

    def loft(self, rings, paint=PAINT_BODY, cap_start=True, cap_end=True, closed=True):
        """rings: list of point lists (same count), each a closed outline; faces between consecutive rings."""
        vr = [[self.bm.verts.new(p) for p in r] for r in rings]
        n = len(rings[0])
        for a, b in zip(vr, vr[1:]):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                self._face([a[i], a[j], b[j], b[i]], paint)
        if cap_start:
            self._face(list(reversed(vr[0])), paint)
        if cap_end:
            self._face(vr[-1], paint)
        self._close([v for r in vr for v in r])
        return vr

    def _close(self, verts):
        """Welds one primitive's own duplicate points and points its faces outwards. Done per primitive:
        welding across primitives that touch would make non-manifold edges and inside-out faces."""
        bmesh.ops.remove_doubles(self.bm, verts=verts, dist=1e-6)
        faces = list({f for v in verts if v.is_valid for f in v.link_faces})
        if faces:
            bmesh.ops.recalc_face_normals(self.bm, faces=faces)

    def prism_y(self, profile_xz, y0, y1, paint=PAINT_BODY):
        """A side profile (x, z), counter-clockwise seen from +y, extruded from y0 to y1 (y0 < y1)."""
        return self.loft([[(x, y1, z) for x, z in profile_xz], [(x, y0, z) for x, z in profile_xz]], paint)

    def plan_z(self, outline_bottom, z0, outline_top, z1, paint=PAINT_BODY, cap_bottom=True):
        """A plan outline (x, y), counter-clockwise seen from above, lofted from z0 to z1 (both outlines
        with the same number of points; the top one may be smaller for sloped sides)."""
        return self.loft([[(x, y, z0) for x, y in outline_bottom], [(x, y, z1) for x, y in outline_top]],
                         paint, cap_start=cap_bottom)

    def box(self, c, size, paint=PAINT_BODY, rot_z=0.0, rot_y=0.0):
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        m = Matrix.Translation(c) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(rot_y, 4, "Y")
        ring = lambda z: [m @ Vector(p) for p in ((-hx, -hy, z), (hx, -hy, z), (hx, hy, z), (-hx, hy, z))]
        return self.loft([ring(-hz), ring(hz)], paint)

    def cyl(self, p0, p1, r0, r1=None, seg=12, paint=PAINT_BODY, caps=(True, True), phase=0.0):
        r1 = r0 if r1 is None else r1
        p0, p1 = Vector(p0), Vector(p1)
        axis = (p1 - p0).normalized()
        q = Vector((0, 0, 1)).rotation_difference(axis)
        rot = q.to_matrix()
        def ring(p, r):
            return [p + rot @ Vector((r * math.cos(phase + 2 * math.pi * i / seg), r * math.sin(phase + 2 * math.pi * i / seg), 0))
                    for i in range(seg)]
        return self.loft([ring(p0, r0), ring(p1, r1)], paint, cap_start=caps[0], cap_end=caps[1])

    def tube(self, path, r, seg=6, paint=PAINT_METAL):
        """Thin rail along a polyline (bustle rack bars, hand rails)."""
        for a, b in zip(path, path[1:]):
            self.cyl(a, b, r, seg=seg, paint=paint)

    def mirror_y(self, fn):
        """Calls fn(sign) for sign = +1 and -1 (left and right side)."""
        for s in (1, -1):
            fn(s)

    def ring_tube(self, center, r_in, r_out, y0, y1, seg=10, paint=PAINT_BODY, phase=0.0):
        """Closed annulus around the y axis (a tyre): outer and inner cylinder plus both side faces."""
        cx, cz = center
        def ring(r, y):
            return [(cx + r * math.cos(phase + 2 * math.pi * i / seg), y, cz + r * math.sin(phase + 2 * math.pi * i / seg))
                    for i in range(seg)]
        return self.loft([ring(r_out, y0), ring(r_out, y1), ring(r_in, y1), ring(r_in, y0), ring(r_out, y0)],
                         paint, cap_start=False, cap_end=False)

    def star_y(self, center, r_tip, r_root, teeth, y0, y1, paint=PAINT_METAL, phase=0.0):
        """Toothed disc (drive sprocket) around the y axis."""
        cx, cz = center
        pts = []
        for i in range(teeth * 2):
            r = r_tip if i % 2 == 0 else r_root
            a = phase + math.pi * i / teeth
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
        return self.prism_y(pts, y0, y1, paint)

    def to_object(self, transform, collection=None, cleanup=True):
        bm = self.bm
        if cleanup:
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.transform(transform)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(self.name, me)
        (collection or bpy.context.scene.collection).objects.link(ob)
        return ob


def _ccw(half):
    """half: points from front centre (y=0) along the left side (+y) to rear centre (y=0)."""
    left = list(half)
    right = [(x, -y) for x, y in reversed(half) if abs(y) > 1e-9]
    pts = left + right
    # remove duplicate centre points
    out = []
    for p in pts:
        if not out or (abs(out[-1][0] - p[0]) > 1e-9 or abs(out[-1][1] - p[1]) > 1e-9):
            out.append(p)
    # counter-clockwise seen from above: front centre -> left (+y) -> rear: that is clockwise; reverse
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(out, out[1:] + out[:1]))
    return out if area > 0 else out[::-1]


def outline(half):
    return _ccw(half)


# ------------------------------------------------------------------------------------------- scene
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.unit_settings.system = "NONE"
    return sc


def triangles(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for o in objs:
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        n += len(me.loop_triangles)
        o.evaluated_get(dg).to_mesh_clear()
    return n


def smooth_by_angle(objs, angle=35.0):
    for o in objs:
        me = o.data
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(angle))


def atlas_unwrap(objs, margin=0.004):
    """One UV atlas over all objects (multi-object edit mode packs every island into one 0..1 square)."""
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


# ------------------------------------------------------------------------------------------- baking
def _bake_material(img_node_image):
    mat = bpy.data.materials.get("RM_Bake") or bpy.data.materials.new("RM_Bake")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = img_node_image
    nt.nodes.active = img
    return mat, nt, emit


def _setup_pass(nt, emit, kind, zmin, zmax, scale):
    """Emission colour = the mask set of this pass."""
    N = nt.nodes
    L = nt.links
    comb = N.new("ShaderNodeCombineColor")
    L.new(comb.outputs[0], emit.inputs["Color"])
    geo = N.new("ShaderNodeNewGeometry")
    if kind == "mask":
        # R: paint class / NPAINT, G: convex edges (bevel normal vs. true normal), B: height above ground
        attr = N.new("ShaderNodeAttribute")
        attr.attribute_name = "paint"
        attr.attribute_type = "GEOMETRY"
        div = N.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.inputs[1].default_value = NPAINT
        L.new(attr.outputs["Fac"], div.inputs[0]); L.new(div.outputs[0], comb.inputs[0])
        bev = N.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = 0.06 * scale; bev.samples = 8
        dot = N.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
        L.new(bev.outputs[0], dot.inputs[0]); L.new(geo.outputs["Normal"], dot.inputs[1])
        inv = N.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        L.new(dot.outputs["Value"], inv.inputs[1])
        mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 6.0; mul.use_clamp = True
        L.new(inv.outputs[0], mul.inputs[0]); L.new(mul.outputs[0], comb.inputs[1])
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(geo.outputs["Position"], sep.inputs[0])
        mr = N.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = zmin; mr.inputs["From Max"].default_value = zmax
        L.new(sep.outputs["Z"], mr.inputs["Value"]); L.new(mr.outputs[0], comb.inputs[2])
    elif kind == "noise":
        # R: large blotches, G: fine grain, B: mid-scale (scorch / dust patches); object space, so no seams
        tc = N.new("ShaderNodeTexCoord")
        for ch, (sc_, det, rough) in enumerate(((0.35, 4.0, 0.55), (6.0, 6.0, 0.7), (1.2, 5.0, 0.6))):
            nz = N.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = sc_ / scale
            nz.inputs["Detail"].default_value = det
            nz.inputs["Roughness"].default_value = rough
            L.new(tc.outputs["Object"], nz.inputs["Vector"])
            L.new(nz.outputs["Fac"], comb.inputs[ch])
    elif kind == "noise2":
        # R: vertical streaks (noise squashed along z: rain / dust runs), G: very fine speckle (chips, grit),
        # B: medium cells (Voronoi distance: worn patches)
        tc = N.new("ShaderNodeTexCoord")
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 0.08)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0 / scale
        nz.inputs["Detail"].default_value = 3.0; nz.inputs["Roughness"].default_value = 0.6
        L.new(mp.outputs[0], nz.inputs["Vector"]); L.new(nz.outputs["Fac"], comb.inputs[0])
        nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 28.0 / scale
        nz2.inputs["Detail"].default_value = 2.0; nz2.inputs["Roughness"].default_value = 0.5
        L.new(tc.outputs["Object"], nz2.inputs["Vector"]); L.new(nz2.outputs["Fac"], comb.inputs[1])
        vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 2.5 / scale
        L.new(tc.outputs["Object"], vo.inputs["Vector"]); L.new(vo.outputs["Distance"], comb.inputs[2])
    elif kind == "pos":
        # object-space position (the parts are built in model space: game units)
        tc = N.new("ShaderNodeTexCoord")
        L.new(tc.outputs["Object"], emit.inputs["Color"])
    elif kind == "nrm":
        # true (flat) normal, 0.5 + 0.5 n
        mad = N.new("ShaderNodeVectorMath"); mad.operation = "MULTIPLY_ADD"
        mad.inputs[1].default_value = (0.5, 0.5, 0.5); mad.inputs[2].default_value = (0.5, 0.5, 0.5)
        L.new(geo.outputs["Normal"], mad.inputs[0]); L.new(mad.outputs[0], emit.inputs["Color"])
    elif kind == "ids":
        # R: paint class / NPAINT, G: face group / 64, B: object pass index / 16
        for ch, (an, d) in enumerate((("paint", NPAINT), ("group", 64))):
            attr = N.new("ShaderNodeAttribute"); attr.attribute_name = an; attr.attribute_type = "GEOMETRY"
            div = N.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.inputs[1].default_value = d
            L.new(attr.outputs["Fac"], div.inputs[0]); L.new(div.outputs[0], comb.inputs[ch])
        oi = N.new("ShaderNodeObjectInfo")
        div = N.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.inputs[1].default_value = 16
        L.new(oi.outputs["Object Index"], div.inputs[0]); L.new(div.outputs[0], comb.inputs[2])


def _light_material(img, scale):
    """White diffuse with bevelled normals: baked under a sun, the edges round off and catch the light
    (the hand-painted bevel highlight / shadow of the original units)."""
    mat = bpy.data.materials.get("RM_Light") or bpy.data.materials.new("RM_Light")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
    dif.inputs["Color"].default_value = (1, 1, 1, 1)
    bev = nt.nodes.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = 0.035 * scale; bev.samples = 8
    nt.links.new(bev.outputs[0], dif.inputs["Normal"])
    nt.links.new(dif.outputs[0], out.inputs["Surface"])
    im = nt.nodes.new("ShaderNodeTexImage"); im.image = img
    nt.nodes.active = im
    return mat


PASSES = ("coverage", "ao", "aoshort", "light", "mask", "noise", "noise2", "pos", "nrm", "ids")


def bake(objs, size, samples=64, scale=1.0, zmin=0.0, zmax=1.0, passes=PASSES,
         sun_dir=(0.35, 0.25, 0.90)):
    """Bakes the given passes (size x size) for objs sharing one atlas. Returns numpy arrays HxWx3
    (top row first). 'light' is a sun (direction sun_dir, towards the light) on bevelled white diffuse,
    direct light only, with cast shadows; 'aoshort' is AO over a short distance (crevices, seams)."""
    sc = bpy.context.scene
    sc.cycles.use_denoising = False
    sc.render.bake.margin_type = "EXTEND"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = os.cpu_count() or 4   # every core; build.ps1 runs Blender at low priority, so the desktop stays smooth
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    for i, o in enumerate(objs):
        o.pass_index = i
    res = {}
    for kind in passes:
        img = bpy.data.images.new("bake_" + kind, size, size, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        if kind == "light":
            mat = _light_material(img, scale)
        else:
            mat, nt, emit = _bake_material(img)
            if kind == "coverage":
                emit.inputs["Color"].default_value = (1, 1, 1, 1)
            elif kind not in ("ao", "aoshort"):
                _setup_pass(nt, emit, kind, zmin, zmax, scale)
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(mat)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        margin = 0 if kind == "coverage" else 8
        sc.render.bake.margin = margin
        exact = kind in ("coverage", "pos", "nrm", "ids", "noise", "noise2")
        sc.cycles.samples = 4 if exact else samples
        bg.inputs[0].default_value = (1, 1, 1, 1)
        bg.inputs[1].default_value = 1.0
        if kind in ("ao", "aoshort"):
            sc.world.light_settings.distance = (1.2 if kind == "ao" else 0.22) * scale
            bpy.ops.object.bake(type="AO", margin=margin)
        elif kind == "light":
            bg.inputs[1].default_value = 0.0
            ld = bpy.data.lights.new("RM_Sun", "SUN")
            ld.energy = math.pi          # white diffuse facing the sun bakes 1.0
            ld.angle = math.radians(12)  # soft shadow edges
            sun = bpy.data.objects.new("RM_Sun", ld)
            sc.collection.objects.link(sun)
            sun.rotation_euler = Vector(sun_dir).normalized().to_track_quat("Z", "Y").to_euler()
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT"}, margin=margin)
            bpy.data.objects.remove(sun)
        else:
            bpy.ops.object.bake(type="EMIT", margin=margin)
        a = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(a)
        res[kind] = a.reshape(size, size, 4)[::-1, :, :3].copy()   # Blender rows are bottom-up
        print(f"baked {kind}", flush=True)
    return res


# ------------------------------------------------------------------------------------------- export
def mesh_data(o, transform=None):
    """Triangles of an object in model space with split normals and the D3D-style UVs (v down)."""
    dg = bpy.context.evaluated_depsgraph_get()
    oe = o.evaluated_get(dg)
    me = oe.to_mesh()
    me.calc_loop_triangles()
    mw = (transform or Matrix()) @ o.matrix_world
    nm = mw.to_3x3().inverted().transposed()
    cn = me.corner_normals
    uvl = me.uv_layers.active.data if me.uv_layers.active else None
    key_index, verts, normals, uvs, tris = {}, [], [], [], []
    for lt in me.loop_triangles:
        tri = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            n = (nm @ Vector(cn[li].vector)).normalized()
            uv = tuple(uvl[li].uv) if uvl else (0.0, 0.0)
            key = (vi, round(n.x, 4), round(n.y, 4), round(n.z, 4), round(uv[0], 5), round(uv[1], 5))
            idx = key_index.get(key)
            if idx is None:
                idx = key_index[key] = len(verts)
                p = mw @ me.vertices[vi].co
                verts.append((p.x, p.y, p.z))
                normals.append((n.x, n.y, n.z))
                uvs.append((uv[0], uv[1]))
            tri.append(idx)
        tris.append(tuple(tri))
    oe.to_mesh_clear()
    return dict(verts=verts, normals=normals, uvs=uvs, tris=tris)


def export_w3d(path, name, pivots, parts):
    """parts: list of dicts (object, name, bone, kind, texture[, transform: extra Matrix applied first,
    local: True when the object is already in the bone's own space])."""
    meshes = []
    for p in parts:
        md = mesh_data(p["object"], p.get("transform"))
        md.update(name=p["name"], bone=p["bone"], kind=p["kind"], texture=p["texture"], local=p.get("local", False))
        meshes.append(md)
    return w3dwrite.write(path, name, pivots, meshes)


# ------------------------------------------------------------------------------------------- variants
def drop_groups(ob, groups):
    """Deletes the faces of the given face groups (damaged variants: missing panels, stores, a wing)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    gl = bm.faces.layers.int.get("group")
    kill = [f for f in bm.faces if f[gl] in groups]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def copy_object(ob, name):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    bpy.context.scene.collection.objects.link(c)
    return c


def save_png(path, img):
    """HxWx3 float image (top row first) as PNG."""
    h, w = img.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), w, h)
    px = np.concatenate([img[::-1], np.ones((h, w, 1), np.float32)], -1).ravel()
    im.pixels.foreach_set(px.astype(np.float32))
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
