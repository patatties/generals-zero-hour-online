"""Soldiers for the realism mod's infantry: a body and its kit built on EA's skeleton, as one skin.

Used by the unit scripts (inf_<unit>.py) inside Blender. Everything is generated here; from EA's files only the
skeleton is read (its bind pose, a T-pose), and one attack animation, to know which way is up for the weapon bone.

The model is built in game units in model space at the skeleton's bind pose. Each primitive is made in a "bone
context": every vertex it creates gets a bone (one bone per vertex: W3D skins have no weights). Limbs and the torso are
lofted tubes along the joints, their rings assigned to the bone of the segment they lie on; kit hangs on one bone
(helmet: head; plate carrier: chest; pouches on the belt: pelvis; the weapon: the gun bone). Joints a skeleton lacks
(EA's simplest infantry have no knee, elbow, pelvis, spine or neck bones) are put where they would be, and the rings
past them go to the next bone the skeleton has, as EA's own skins do.

Coordinates: x forward, y left, z up, game units. S (game units per metre) comes from the skeleton's hip height.
Face groups (rmlib.Builder.group) are the material ids (MAT_*) the paint module reads from the 'ids' bake.
"""
import math, os, sys
import bpy, bmesh
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import w3dskin  # noqa: E402
from rmlib import Builder  # noqa: E402

# material ids (face group); the unit's palette says what each looks like
(MAT_SKIN, MAT_UNIFORM, MAT_TEAM, MAT_GEAR, MAT_BLACK, MAT_METAL, MAT_BOOT, MAT_HELMET, MAT_GLOVE, MAT_GLASS,
 MAT_HAIR, MAT_STRAP, MAT_TEAM2, MAT_SOLE, MAT_PAD, MAT_FURN, MAT_OPTIC, MAT_EYES, MAT_FLAG, MAT_POLE, MAT_CLOTH,
 MAT_LIGHT, MAT_WARHEAD, MAT_TUBE) = range(24)
NMAT = 24


# ------------------------------------------------------------------------------------------- the skeleton
class Rig:
    """EA's skeleton at its bind pose, with the joints a soldier is built on."""

    def __init__(self, skl_path, attack_anim=None, skip=()):
        """skip: keys of self.has to treat as absent although the skeleton has the bone (EA's skin leaves it
        unused and its animations do not keep it in place, as the GLA's calves): see unused_bones()."""
        self.hier, self.piv = w3dskin.read_skeleton(skl_path)
        self.bind = w3dskin.pose(self.piv)
        self.names = [p["name"].upper() for p in self.piv]
        self.unit = self._unit_prefix()
        b = self.bone
        self.b = dict(
            body=b("", "MAINRT", "MAINROOT"),
            pelvis=b(" PELVIS", ""),
            spine=b(" SPINE", ""),
            chest=b(" SPINE1"),
            neck=b(" NECK", " SPINE1"),
            head=b(" HEAD"),
            gun=self.find("BONE-GUN", "BONE_GUN"),
            muzzle=self.find("MUZZLE01"),
        )
        for s, S_ in (("l", "L"), ("r", "R")):
            self.b["clav_" + s] = b(f" {S_} CLAVIC", f" {S_} CLAVICLE", f" {S_} CLAVI", f" {S_} CLAV", " NECK", " SPINE1")
            self.b["upper_" + s] = b(f" {S_} UPPERA", f" {S_} UPPERARM", f" {S_} UPPER", f" {S_} UPPE")
            self.b["fore_" + s] = b(f" {S_} FOREAR", f" {S_} FOREARM", f" {S_} FOREA", f" {S_} FORE", f" {S_} HAND")
            self.b["hand_" + s] = b(f" {S_} HAND")
            self.b["thigh_" + s] = b(f" {S_} THIGH", f" {S_} THIG")
            self.b["calf_" + s] = b(f" {S_} CALF", f" {S_} FOOT")
            self.b["foot_" + s] = b(f" {S_} FOOT")
            self.b["toe_" + s] = b(f" {S_} TOE0", f" {S_} FOOT")
        self.has = {k: self._real(k) for k in ("pelvis", "spine", "neck", "clav_l", "fore_l", "calf_l", "toe_l")}
        for k in skip:
            self.has[k] = False
            for s in "lr":
                fall = dict(pelvis=("pelvis", "body"), spine=("spine", "body"), neck=("neck", "chest"),
                            clav_l=("clav_" + s, "chest"), fore_l=("fore_" + s, "hand_" + s),
                            calf_l=("calf_" + s, "foot_" + s), toe_l=("toe_" + s, "foot_" + s))[k]
                self.b[fall[0]] = self.b[fall[1]]
        P = lambda k: Vector(self.bind[self.b[k]][0])
        self.hip_z = P("thigh_l").z
        # metres -> game units from the shoulders (1.47 m on a 1.80 m man). EA's skeletons have long legs and a short
        # torso (hips at 0.93 m would put the shoulders at 1.37 m): scaled from the hips, a real torso's widths on that
        # short torso made the soldiers squat and boxy
        sh_z = (P("upper_l").z + P("upper_r").z) / 2
        self.S = sh_z / 1.47
        j = {}
        j["hip_l"], j["hip_r"] = P("thigh_l"), P("thigh_r")
        j["pelvis"] = (j["hip_l"] + j["hip_r"]) / 2
        j["chest"] = P("chest")
        j["head"] = P("head")                 # the head bone: the top of the neck
        j["neck"] = P("neck") if self.has["neck"] else j["chest"].lerp(j["head"], 0.78)
        j["spine"] = P("spine") if self.has["spine"] else j["pelvis"].lerp(j["chest"], 0.4)
        for s in "lr":
            j["shoulder_" + s] = P("upper_" + s)
            j["wrist_" + s] = P("hand_" + s)
            j["elbow_" + s] = P("fore_" + s) if self.has["fore_l"] else j["shoulder_" + s].lerp(j["wrist_" + s], 0.53)
            j["ankle_" + s] = P("foot_" + s)
            j["knee_" + s] = P("calf_" + s) if self.has["calf_l"] else j["hip_" + s].lerp(j["ankle_" + s], 0.50)
            j["clav_" + s] = P("clav_" + s) if self.has["clav_l"] else j["neck"] + Vector((0, (0.4 if s == "l" else -0.4), -0.1))
        self.j = j
        # the weapon's frame: barrel along the gun bone's x (to MUZZLE01); "up" = the local axis that points up while
        # the soldier fires (from an attack animation), else +z
        self.gun_up = Vector((0, 0, 1))
        if self.b["gun"] is not None and attack_anim and os.path.exists(attack_anim):
            an = w3dskin.read_anim(attack_anim)
            if an and an["hier"].upper() == self.hier.upper():
                q = Quaternion(_wxyz(w3dskin.pose(self.piv, an, an["frames"] // 2)[self.b["gun"]][1]))
                best = max(((q @ Vector(a)).z, Vector(a)) for a in ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0)))
                self.gun_up = best[1]

    def _unit_prefix(self):
        for n in self.names:
            if n.endswith(" HEAD"):
                return n[:-5]
        raise ValueError(f"{self.hier}: no head bone")

    def find(self, *names):
        for n in names:
            if n.upper() in self.names:
                return self.names.index(n.upper())
        return None

    def bone(self, *suffixes):
        for s in suffixes:
            i = self.find(self.unit + s) if s else None
            if s == "" and i is None:
                i = self.find(self.unit)
            if i is None and s in ("MAINRT", "MAINROOT"):
                i = self.find(self.unit + "_" + s, self.unit.split()[0] + "_" + s)
            if i is not None:
                return i
        return self.find(self.unit)

    def _real(self, key):
        want = {"pelvis": " PELVIS", "spine": " SPINE", "neck": " NECK", "clav_l": " L CLAV", "fore_l": " L FORE",
                "calf_l": " L CALF", "toe_l": " L TOE0"}[key]
        return any(n.startswith(self.unit + want) for n in self.names)

    def gun_frame(self):
        """Matrix from the weapon's own frame (x to the muzzle, y left, z up, game units, origin at the gun bone) to
        model space at the bind pose."""
        t, q = self.bind[self.b["gun"]]
        x = Vector((1, 0, 0))
        z = self.gun_up
        y = z.cross(x)
        m = Matrix((x, y, z)).transposed().to_4x4()     # columns: weapon axes in the bone's space
        return Matrix.Translation(Vector(t)) @ Quaternion(_wxyz(q)).to_matrix().to_4x4() @ m

    def frame(self, name):
        """Bind-pose matrix of a bone by name (a prop's bone: BONE_CASE, BONE_PACK ...): its local space, in
        game units, to model space. Props are built in that frame, so they sit where EA's sat."""
        i = self.find(name)
        if i is None:
            raise KeyError(f"{self.hier}: no bone {name}")
        t, q = self.bind[i]
        return Matrix.Translation(Vector(t)) @ Quaternion(_wxyz(q)).to_matrix().to_4x4()

    def muzzle_dist(self):
        return (Vector(self.bind[self.b["muzzle"]][0]) - Vector(self.bind[self.b["gun"]][0])).length


def _wxyz(q):
    return (q[3], q[0], q[1], q[2])


# ------------------------------------------------------------------------------------------- building with bones
class Skin(Builder):
    """rmlib.Builder whose vertices carry a bone context (int layer 'ctx'): either one bone (a rig.b key such as
    'head', 'chest', 'gun') or a chain ('torso',), ('arm', 'l'), ('leg', 'r'), ('segs', [(key, a, b), ...]) whose
    nearest segment gives the bone. Contexts are symbolic, so the same geometry can be skinned to another skeleton
    with the same joints (EA's flag-raising skeletons _F_SKL: more bones, same places)."""

    def __init__(self, name, rig):
        self._depth = 0
        super().__init__(name)
        self.rig = rig
        self.clayer = self.bm.verts.layers.int.new("ctx")
        self.alayer = self.bm.verts.layers.int.new("assigned")   # 1 once a vertex has its context
        self.ctxs = []
        self.cur = None
        self.xf = None             # optional Matrix applied to the new vertices (kit built in its own frame)

    def on(self, bone=None, chain=None, xf=None):
        ctx = ("bone", bone) if bone is not None else chain
        if ctx is None:
            raise ValueError("on(): a bone or a chain")
        if ctx not in self.ctxs:
            self.ctxs.append(ctx)
        self.cur = self.ctxs.index(ctx)
        self.xf = xf
        return self

    def _assign(self, before):
        # every vertex not yet assigned (by flag, not by index: welding inside a primitive reorders the sequence)
        new = [v for v in self.bm.verts if not v[self.alayer]]
        for v in new:
            v[self.alayer] = 1
            if self.xf is not None:
                v.co = self.xf @ v.co
            v[self.clayer] = self.cur

    def __getattribute__(self, name):
        attr = object.__getattribute__(self, name)
        if name in ("poly", "loft", "prism_y", "plan_z", "box", "cyl", "tube", "ring_tube", "star_y", "ellipsoid",
                    "sweep", "rbox") and callable(attr):
            def wrapped(*a, **kw):
                if object.__getattribute__(self, "_depth"):
                    return attr(*a, **kw)          # a primitive made of other primitives: assign once, at the end
                if self.cur is None:
                    raise RuntimeError("geometry outside a bone context")
                self.bm.verts.ensure_lookup_table()
                before = len(self.bm.verts)
                self._depth = 1
                try:
                    r = attr(*a, **kw)
                finally:
                    self._depth = 0
                self.bm.verts.ensure_lookup_table()
                self._assign(before)
                return r
            return wrapped
        return attr

    # extra primitives
    def ellipsoid(self, c, rx, ry, rz, paint=rmlib.PAINT_BODY, seg=10, rings=7, z0=-1.0, z1=1.0, squash_top=1.0,
                  front=None):
        """An ellipsoid (or the band of it between z0 and z1, in -1..1 of rz), rings along z. front: (dx) pushes
        the front half (x > 0) forward by dx * r (a face, a toe cap)."""
        c = Vector(c)
        out = []
        for k in range(rings + 1):
            t = z0 + (z1 - z0) * k / rings
            a = math.asin(max(-1, min(1, t)))
            rr = math.cos(a)
            z = math.sin(a) * rz * (squash_top if t > 0 else 1.0)
            ring = []
            for i in range(seg):
                ph = 2 * math.pi * i / seg
                x, y = rx * rr * math.cos(ph), ry * rr * math.sin(ph)
                if front and x > 0:
                    x *= 1 + front
                ring.append(c + Vector((x, y, z)))
            out.append(ring)
        return self.loft(out, paint, cap_start=z0 > -0.999, cap_end=z1 < 0.999)

    def rbox(self, c, size, r=0.25, paint=rmlib.PAINT_BODY, seg=2, rot=None):
        """A box with chamfered vertical edges (r: fraction of the smaller side), rot: Matrix (3x3) of its axes."""
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        ch = r * min(hx, hy)
        if ch < 1e-6:
            pts = [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
        else:
            pts = [(hx, -hy + ch), (hx, hy - ch), (hx - ch, hy), (-hx + ch, hy), (-hx, hy - ch), (-hx, -hy + ch),
                   (-hx + ch, -hy), (hx - ch, -hy)]
        R = rot or Matrix.Identity(3)
        c = Vector(c)
        ring = lambda z, s=1.0: [c + R @ Vector((x * s, y * s, z)) for x, y in pts]
        return self.loft([ring(-hz), ring(hz)], paint)

    def sweep(self, pts, radii, paint=rmlib.PAINT_BODY, seg=8, up=Vector((0, 0, 1)), scale_y=None, caps=(True, True),
              shapes=None):
        """A tube through pts (centre line) with a radius per point (or (ra, rb) per point: elliptical, ra along
        the side vector, rb along the up vector). shapes: optional per-point list of 'seg' radial factors."""
        pts = [Vector(p) for p in pts]
        rings = []
        for k, p in enumerate(pts):
            if k == 0:
                t = pts[1] - pts[0]
            elif k == len(pts) - 1:
                t = pts[-1] - pts[-2]
            else:
                t = (pts[k + 1] - pts[k - 1])
            t.normalize()
            u = up - t * up.dot(t)
            if u.length < 1e-4:
                u = Vector((1, 0, 0)) - t * t.x
            u.normalize()
            s = t.cross(u)
            ra = radii[k] if isinstance(radii[k], (tuple, list)) else (radii[k], radii[k])
            ring = []
            for i in range(seg):
                ph = 2 * math.pi * i / seg
                f = shapes[k][i] if shapes else 1.0
                ring.append(p + (s * (ra[0] * math.cos(ph)) + u * (ra[1] * math.sin(ph))) * f)
            rings.append(ring)
        return self.loft(rings, paint, cap_start=caps[0], cap_end=caps[1])


def chain_of(rig, ctx):
    """The segments (bone index, a, b) of a context on this rig."""
    kind = ctx[0]
    if kind == "torso":
        return torso_chain(rig)
    if kind == "leg":
        return leg_chain(rig, ctx[1])
    if kind == "arm":
        return arm_chain(rig, ctx[1])
    if kind == "segs":
        return [(rig.b[k], Vector(a), Vector(b)) for k, a, b in ctx[1]]
    raise ValueError(ctx)


def bone_of(rig, ctx, p):
    if ctx[0] == "bone":
        k = ctx[1]
        if isinstance(k, int):
            return k
        if k in rig.b:
            return rig.b[k]
        i = rig.find(k, k.replace("_", "-"), k.replace("-", "_"))     # a prop bone by name
        if i is None:
            raise KeyError(f"{rig.hier}: no bone {k}")
        return i
    return nearest_bone(Vector(p), chain_of(rig, ctx))


def _seg_dist(p, a, b):
    ab = b - a
    t = 0.0 if ab.length_squared < 1e-9 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def nearest_bone(p, chain):
    best, bone = 1e9, chain[0][0]
    for b, a, c in chain:
        d = _seg_dist(p, a, c)
        if d < best - 1e-6:
            best, bone = d, b
    return bone


# ------------------------------------------------------------------------------------------- the body
class Body:
    """Proportions in metres (a fit soldier of 1.80 m), times 'bulk' (1 = real; more for a heavy build)."""

    def __init__(self, rig, bulk=1.0, head=1.0, hands=1.0, boots=1.0, uniform_loose=1.0):
        self.rig, self.S = rig, rig.S
        self.bulk, self.headk, self.handk, self.bootk, self.loose = bulk, head, hands, boots, uniform_loose

    def m(self, metres):
        return metres * self.S * self.bulk


def torso_chain(rig):
    j, b = rig.j, rig.b
    top = j["head"] + Vector((0, 0, 0.6 * rig.S * 0.1))
    ch = [(b["pelvis"], j["pelvis"] - Vector((0, 0, 2.0)), j["spine"].lerp(j["chest"], 0.0 if rig.has["spine"] else 0.45))]
    if rig.has["spine"]:
        ch.append((b["spine"], j["spine"], j["chest"]))
    ch.append((b["chest"], j["chest"], j["neck"]))
    ch.append((b["neck"], j["neck"], j["head"]))
    ch.append((b["head"], j["head"], top))
    return ch


def leg_chain(rig, s):
    j, b = rig.j, rig.b
    ch = [(b["thigh_" + s], j["hip_" + s] + Vector((0, 0, 1.5)), j["knee_" + s])]
    ch.append((b["calf_" + s], j["knee_" + s], j["ankle_" + s]))
    ch.append((b["foot_" + s], j["ankle_" + s], j["ankle_" + s] + Vector((0, 0, -3))))
    return ch


def arm_chain(rig, s):
    j, b = rig.j, rig.b
    d = (j["wrist_" + s] - j["elbow_" + s]).normalized()
    ch = [(b["clav_" + s], j["clav_" + s], j["shoulder_" + s] - d * 0.25),
          (b["upper_" + s], j["shoulder_" + s] - d * 0.25, j["elbow_" + s]),
          (b["fore_" + s], j["elbow_" + s], j["wrist_" + s]),
          (b["hand_" + s], j["wrist_" + s], j["wrist_" + s] + d * 3)]
    return ch


def build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_UNIFORM, sleeves="full", gloves=True, boot_h=0.24,
               neck_gaiter=False):
    """Torso, neck, head (face), arms, hands, legs and boots. Returns the important heights for the kit."""
    rig, S, m = body.rig, body.S, body.m
    j = rig.j
    sk.group = mat_shirt
    # ---- torso: superelliptic rings from the crotch to the neck; the centre line follows the spine bones
    pel, sp, ch, nk, hd = j["pelvis"], j["spine"], j["chest"], j["neck"], j["head"]
    sh_z = (j["shoulder_l"].z + j["shoulder_r"].z) / 2
    levels = [  # (z, half width, half depth, front bulge, material)
        (pel.z - m(0.10), m(0.150), m(0.105), 0.10, mat_pants),
        (pel.z + m(0.02), m(0.172), m(0.115), 0.10, mat_pants),
        (pel.z + m(0.12), m(0.160), m(0.105), 0.05, mat_pants),       # belt line
        (sp.z + m(0.04), m(0.148), m(0.100), 0.05, mat_shirt),
        (ch.z - m(0.02), m(0.165), m(0.112), 0.15, mat_shirt),
        (ch.z + m(0.12), m(0.182), m(0.118), 0.20, mat_shirt),
        (sh_z - m(0.02), m(0.190), m(0.110), 0.12, mat_shirt),
        (sh_z + m(0.045), m(0.155), m(0.092), 0.05, mat_shirt),
        (sh_z + m(0.075), m(0.105), m(0.080), 0.02, mat_shirt),      # trapezius: the shoulders slope up to the neck
        (max(nk.z + m(0.015), sh_z + m(0.09)), m(0.075), m(0.068), 0.0, mat_shirt),
    ]

    def cx(z):          # the torso's centre x at height z (the bones lean a little)
        pts = [pel, sp, ch, nk, hd]
        for a, b_ in zip(pts, pts[1:]):
            if a.z <= z <= b_.z:
                t = (z - a.z) / max(b_.z - a.z, 1e-6)
                return a.x + (b_.x - a.x) * t
        return pel.x if z < pel.z else hd.x

    def ring(z, hw, hd_, bulge, n=16, e=2.6):
        out = []
        for i in range(n):
            ph = 2 * math.pi * i / n
            c, s_ = math.cos(ph), math.sin(ph)
            x = hd_ * math.copysign(abs(c) ** (2 / e), c)
            y = hw * math.copysign(abs(s_) ** (2 / e), s_)
            if x > 0:
                x *= 1 + bulge
            out.append(Vector((cx(z) + x, y, z)))
        return out

    sk.on(chain=("torso",))
    for k in range(len(levels) - 1):
        a, b_ = levels[k], levels[k + 1]
        sk.group = a[4] if a[4] == b_[4] else b_[4]
        sk.loft([ring(a[0], a[1], a[2], a[3]), ring(b_[0], b_[1], b_[2], b_[3])], cap_start=(k == 0), cap_end=False)
    # neck
    sk.group = MAT_CLOTH if neck_gaiter else MAT_SKIN
    nz0 = levels[-1][0]
    sk.sweep([Vector((cx(nz0), 0, nz0 - m(0.02))), Vector((hd.x + m(0.005), 0, hd.z + m(0.04)))],
             [(m(0.062), m(0.066)), (m(0.058), m(0.060))], seg=10, up=Vector((1, 0, 0)), caps=(False, False))
    # ---- head: an egg with a jaw and a nose; face towards +x
    H = S * body.headk
    sk.group = MAT_SKIN
    head_c = hd + Vector((m(0.01), 0, 0.125 * H))
    sk.on(bone="head")
    sk.ellipsoid(head_c, 0.100 * H, 0.080 * H, 0.122 * H, seg=12, rings=8, front=0.08)
    # jaw / chin
    sk.ellipsoid(head_c + Vector((0.035 * H, 0, -0.075 * H)), 0.060 * H, 0.062 * H, 0.050 * H, seg=10, rings=4)
    # nose
    nose = head_c + Vector((0.105 * H, 0, -0.012 * H))
    sk.poly([nose + Vector((0, 0, 0.03 * H)), nose + Vector((0.028 * H, 0, -0.02 * H)), nose + Vector((0, 0.014 * H, -0.024 * H))])
    sk.poly([nose + Vector((0, 0, 0.03 * H)), nose + Vector((0, -0.014 * H, -0.024 * H)), nose + Vector((0.028 * H, 0, -0.02 * H))])
    # ears
    for s in (1, -1):
        sk.ellipsoid(head_c + Vector((-0.005 * H, s * 0.080 * H, -0.01 * H)), 0.022 * H, 0.012 * H, 0.032 * H, seg=6, rings=3)
    out = dict(head_c=head_c, H=H, sh_z=sh_z, belt_z=pel.z + m(0.12), chest_z=ch.z + m(0.08), cx=cx, levels=levels)

    # ---- arms (T-pose along +-y): sleeve tube shoulder -> wrist, cuff, glove
    for s, sg in (("l", 1), ("r", -1)):
        sh, el, wr = j["shoulder_" + s], j["elbow_" + s], j["wrist_" + s]
        d = (wr - sh).normalized()
        sk.on(chain=("arm", s))
        sk.group = mat_shirt
        p0 = sh - d * m(0.04)
        pts = [p0, sh + d * m(0.06), sh.lerp(el, 0.55), el - d * m(0.02), el + d * m(0.04), el.lerp(wr, 0.55), wr - d * m(0.05)]
        rad = [(m(0.070), m(0.078)), (m(0.066), m(0.070)), (m(0.058), m(0.060)), (m(0.054), m(0.056)),
               (m(0.052), m(0.054)), (m(0.047), m(0.048)), (m(0.044), m(0.044))]
        if not rig.has["fore_l"]:
            # no forearm bone (EA moves the hand bone to bend the arm): as EA, the elbow ring rides the upper arm,
            # the wrist ring the hand, and the forearm between them stretches straight (rings in between would
            # ride the hand and kink at the elbow)
            pts, rad = pts[:4] + pts[6:], rad[:4] + rad[6:]
            sk.on(chain=("segs", (("upper_" + s, sh, el), ("hand_" + s, wr - d * m(0.05), wr + d * m(0.10)))))
        if sleeves == "rolled":
            sk.sweep(pts[:4], rad[:4], seg=9, up=Vector((0, 0, 1)), caps=(False, True))
            sk.group = MAT_SKIN
            sk.sweep(pts[3:], [(r[0] * 0.86, r[1] * 0.86) for r in rad[3:]], seg=8, up=Vector((0, 0, 1)), caps=(False, True))
        else:
            sk.sweep(pts, rad, seg=12, up=Vector((0, 0, 1)), caps=(False, True))
        # joint fillers: a rigid skin bends at the joint, a ball there keeps the sleeve closed (deltoid, elbow)
        sk.group = mat_shirt if sleeves != "rolled" else MAT_SKIN
        if not rig.has["fore_l"]:
            sk.on(bone="upper_" + s)
        sk.ellipsoid(el, m(0.050), m(0.050), m(0.050), seg=10, rings=6)
        sk.on(chain=("arm", s))
        sk.group = mat_shirt
        sk.ellipsoid(sh + d * m(0.02) + Vector((0, 0, m(0.01))), m(0.072), m(0.075), m(0.070), seg=10, rings=6)
        # hand / glove: a mitten (palm down in the T-pose) with a thumb
        sk.group = MAT_GLOVE if gloves else MAT_SKIN
        hk = S * body.handk
        hc = wr + d * 0.085 * hk
        # a hand: the palm and the (half closed) fingers as rounded bodies, the thumb along the side
        sk.sweep([wr - d * 0.01 * hk, wr + d * 0.03 * hk], [(0.036 * hk, 0.026 * hk), (0.042 * hk, 0.024 * hk)],
                 seg=10, up=Vector((0, 0, 1)), caps=(True, False))
        sk.ellipsoid(wr + d * 0.075 * hk, 0.046 * hk, abs(d.y) * 0.060 * hk + 0.012 * hk, 0.026 * hk, seg=10, rings=6)
        sk.ellipsoid(wr + d * 0.150 * hk - Vector((0, 0, 0.012 * hk)), 0.044 * hk, abs(d.y) * 0.038 * hk + 0.008 * hk,
                     0.030 * hk, seg=10, rings=6)
        sk.sweep([hc + Vector((0.035 * hk, 0, -0.008 * hk)), hc + Vector((0.068 * hk, d.y * 0.035 * hk, -0.018 * hk))],
                 [0.015 * hk, 0.012 * hk], seg=6, caps=(True, True))

    # ---- legs: trouser tube hip -> ankle, boot
    for s, sg in (("l", 1), ("r", -1)):
        hp, kn, an = j["hip_" + s], j["knee_" + s], j["ankle_" + s]
        sk.on(chain=("leg", s))
        sk.group = mat_pants
        top = hp + Vector((0, sg * m(0.01), m(0.02)))
        boot_top = an.z + boot_h * S * body.bootk - 0.04 * S
        pts = [top, hp.lerp(kn, 0.35), hp.lerp(kn, 0.75), kn + Vector((m(0.01), 0, 0)), kn.lerp(an, 0.35),
               kn.lerp(an, 0.7), Vector((an.x, an.y, boot_top))]
        # trousers over a thigh that tapers to the knee and a calf with its bulge (half widths: y, x)
        rad = [(m(0.096), m(0.100)), (m(0.090), m(0.095)), (m(0.076), m(0.082)), (m(0.066), m(0.070)),
               (m(0.068), m(0.074)), (m(0.057), m(0.060)), (m(0.054), m(0.055))]
        rad = [(a * body.loose, b_ * body.loose) for a, b_ in rad]
        if not rig.has["calf_l"]:
            # no calf bone (EA's animations move the foot bone to bend the leg): as EA, the knee ring rides the
            # thigh and the boot-top ring the foot; the shin between them stretches straight. Rings in between
            # would ride the foot and kink below the knee.
            pts, rad = pts[:4] + pts[6:], rad[:4] + rad[6:]
            sk.on(chain=("segs", (("thigh_" + s, hp, kn), ("foot_" + s, Vector((an.x, an.y, boot_top)), an))))
        sk.sweep(pts, rad, seg=12, up=Vector((1, 0, 0)), caps=(False, True))
        if not rig.has["calf_l"]:
            sk.on(bone="thigh_" + s)
        sk.ellipsoid(kn + Vector((m(0.012), 0, 0)), m(0.066), m(0.066), m(0.060), seg=10, rings=6)   # knee filler
        sk.on(chain=("leg", s))
        # boot: shaft, foot, sole
        bk = S * body.bootk
        sk.group = MAT_BOOT
        foot_len, foot_w = 0.28 * bk, 0.105 * bk
        heel_x = an.x - 0.07 * bk
        sk.sweep([Vector((an.x, an.y, boot_top + 0.02 * S)), Vector((an.x, an.y, an.z))],
                 [(0.058 * bk, 0.060 * bk), (0.055 * bk, 0.062 * bk)], seg=10, up=Vector((1, 0, 0)), caps=(True, False))
        sole_z = 0.03 * bk
        sk.on(chain=("segs", (("foot_" + s, (heel_x, an.y, 0.0), tuple(an)),
                              ("toe_" + s, (an.x + 0.06 * bk, an.y, 0.0), (heel_x + foot_len, an.y, 0.0)))))
        # the foot: rounded rings from heel to toe (x, half width, top height)
        prof = [(0.00, 0.040, an.z + 0.02 * bk), (0.08, 0.046, an.z + 0.03 * bk), (0.30, 0.050, an.z - 0.005 * bk),
                (0.55, 0.052, sole_z + 0.075 * bk), (0.80, 0.048, sole_z + 0.060 * bk), (0.95, 0.036, sole_z + 0.042 * bk)]
        rings = []
        for t, hw, zt in prof:
            x = heel_x + t * foot_len
            zc, hz = (sole_z + zt) / 2, (zt - sole_z) / 2
            r_ = []
            for i in range(12):
                ph = 2 * math.pi * i / 12
                c_, s2 = math.cos(ph), math.sin(ph)
                r_.append(Vector((x, an.y + hw * bk * math.copysign(abs(c_) ** 0.7, c_), zc + hz * math.copysign(abs(s2) ** 0.7, s2))))
            rings.append(r_)
        sk.loft(rings, cap_start=True, cap_end=True)
        sk.group = MAT_SOLE
        sk.rbox(Vector((heel_x + foot_len * 0.49, an.y, sole_z / 2)), (foot_len * 1.0, foot_w * 1.02, sole_z), r=0.35)
    return out


# ------------------------------------------------------------------------------------------- kit helpers
def strap(sk, a, b, w, t, normal=Vector((1, 0, 0))):
    """A flat strap (box) from a to b, w wide, t thick, its face towards 'normal'."""
    a, b = Vector(a), Vector(b)
    d = (b - a)
    L = d.length
    x = d.normalized()
    n = (normal - x * normal.dot(x)).normalized()
    y = n.cross(x)
    R = Matrix((x, y, n)).transposed()
    c = (a + b) / 2
    return sk.rbox(c, (L, w, t), r=0.0, rot=R)


def ring_band(sk, rings_fn, z0, z1, grow, n=16):
    """A band around the torso between z0 and z1, 'grow' outside the torso surface (belt, cummerbund)."""
    sk.loft([rings_fn(z0, grow, n), rings_fn(z1, grow, n)], cap_start=True, cap_end=True)


def torso_ring_fn(body_info):
    """A ring of the torso at height z, grown outwards by g (game units)."""
    lv = body_info["levels"]
    cx = body_info["cx"]

    def at(z):
        for a, b_ in zip(lv, lv[1:]):
            if a[0] <= z <= b_[0]:
                t = (z - a[0]) / max(b_[0] - a[0], 1e-6)
                return tuple(a[i] + (b_[i] - a[i]) * t for i in (1, 2, 3))
        k = lv[0] if z < lv[0][0] else lv[-1]
        return k[1], k[2], k[3]

    def ring(z, g, n=16, e=2.6):
        hw, hd, bulge = at(z)
        out = []
        for i in range(n):
            ph = 2 * math.pi * i / n
            c, s_ = math.cos(ph), math.sin(ph)
            x = (hd + g) * math.copysign(abs(c) ** (2 / e), c)
            y = (hw + g) * math.copysign(abs(s_) ** (2 / e), s_)
            if x > 0:
                x *= 1 + bulge
            out.append(Vector((cx(z) + x, y, z)))
        return out
    return ring, at


def to_object(sk, collection=None):
    """Like Builder.to_object, without welding across primitives (they may hang on different bones)."""
    bm = sk.bm
    me = bpy.data.meshes.new(sk.name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(sk.name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def skin_data(o, rig, ctxs):
    """Triangles of a skin object (model space) with split normals, UVs and the bone of every vertex on this rig."""
    dg = bpy.context.evaluated_depsgraph_get()
    oe = o.evaluated_get(dg)
    me = oe.to_mesh()
    me.calc_loop_triangles()
    cn = me.corner_normals
    cx = me.attributes["ctx"].data
    uvl = me.uv_layers.active.data
    key_index, verts, normals, uvs, tris, vb = {}, [], [], [], [], []
    for lt in me.loop_triangles:
        tri = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            n = Vector(cn[li].vector).normalized()
            uv = tuple(uvl[li].uv)
            key = (vi, round(n.x, 4), round(n.y, 4), round(n.z, 4), round(uv[0], 5), round(uv[1], 5))
            idx = key_index.get(key)
            if idx is None:
                idx = key_index[key] = len(verts)
                p = o.matrix_world @ me.vertices[vi].co
                verts.append((p.x, p.y, p.z))
                normals.append((n.x, n.y, n.z))
                uvs.append((uv[0], uv[1]))
                vb.append(bone_of(rig, ctxs[cx[vi].value], p))
            tri.append(idx)
        tris.append(tuple(tri))
    oe.to_mesh_clear()
    return dict(verts=verts, normals=normals, uvs=uvs, tris=tris, bones=vb)


def unused_bones(skn_path, skl_path):
    """The keys of Rig.has whose bones the skeleton has but EA's skin (its biggest mesh) never uses: the GLA's
    skins hang the shins on the thighs and the feet, and their animations let the calf bones wander."""
    ms, _ = w3dskin.read_meshes(skn_path)
    skins = [m for m in ms if m.get("inf")]
    if not skins:
        return ()
    used = set(max(skins, key=lambda m: len(m.get("tris", []))).get("inf"))
    r = Rig(skl_path)
    keys = []
    for k in ("pelvis", "spine", "neck", "clav_l", "fore_l", "calf_l", "toe_l"):
        if not r.has[k]:
            continue
        bones = [r.b[k.replace("_l", "_" + s)] for s in "lr"] if k.endswith("_l") else [r.b[k]]
        if not any(b in used for b in bones):
            keys.append(k)
    return tuple(keys)
