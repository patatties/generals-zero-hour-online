"""Shadow-volume check for W3D unit models: does each mesh make a clean stencil shadow in Zero Hour?

  python shadowcheck.py [--quiet] [--dirs 48] [--ini INIZH.big] <file.w3d|dir> [...]     exit code 1 when a file fails

--ini: skip a file when every object (and CreateDebris) in EA's INI that draws it has a Shadow type without
SHADOW_VOLUME (infantry: SHADOW_DECAL), because the engine then never builds a volume for it (W3DShadowManager::
addShadow). A file nothing in the INI draws, or that one volume user draws, is checked as usual. build.ps1 passes it
for infantry only: EA's flag-raise props in AIRngr_F_SKN (BIGPOLE, FLAG) are themselves open / non-manifold.

Zero Hour draws unit shadows (INI Shadow = SHADOW_VOLUME) with stencil shadow volumes built per mesh at run time
(engine: W3DVolumetricShadow.cpp). This script repeats exactly what that code does with each mesh and reports the
meshes that give a broken shadow:

  * Which meshes cast: every mesh of the HLOD except alpha-blended or alpha-tested ones (unless they carry
    W3D_MESH_FLAG_CAST_SHADOW) and skins. Hidden meshes cast while they are shown, so they are checked too.
  * Welding: vertices are merged only when their positions are bit-for-bit equal (Length2() == 0). Nothing else
    (normals, UVs) matters; 1e-7 apart is two vertices.
  * Neighbours: two triangles are neighbours when they share two welded vertices with OPPOSITE edge direction and
    are not exactly back to back; a triangle keeps at most 3 neighbours (first come, first served).
  * Silhouette: for a light direction, every edge between a lit and an unlit neighbour, plus every edge of a lit
    triangle that has no neighbour, is extruded away from the light to the ground. There are no caps: the volume is
    drawn z-pass (front faces +1, then back faces -1, saturated), so the lit faces of the mesh itself close it.

What breaks it, and how it looks in game:
  open      an edge with one triangle (a hole, an open tube end, a one-sided wing or rotor blade). The z-pass volume
            is closed at the top only by the mesh itself; where the camera looks through the open side into the
            volume, the volume's far side counts as shadow without a near side: a BLACK BAR from the part down to
            its shadow (worst on aircraft: the volume is extruded all the way down to the lowest point of the map),
            or the shadow under the part disappears (missing blocks).
  nonman    an edge shared by 3 or more triangles (two primitives welded along an edge, a fin standing on a skin
            edge): the neighbour table is filled asymmetrically, the silhouette is no longer a closed loop, so a
            loose extruded quad shows as a black streak.
  flipped   two triangles along an edge with the SAME edge direction (inconsistent winding): not neighbours, both
            edges extruded, the loop does not close.
  degen     a triangle with two welded corners equal or zero area: its normal is NaN, neighbour matching breaks.
  unbal     the simulated silhouette (over --dirs light directions in object space; an aircraft banks and pitches,
            so every direction counts) is not a closed loop: in-degree != out-degree at a vertex. This is the direct
            cause of a streak.
  silbuf    silhouette indices exceed the engine's buffer (5 x welded vertex count): memory overrun.
  volbuf    the volume does not fit the engine's buffers, so it is not drawn at all (missing blocks: the AH-64E's
            and CH-47F's hulls cast no shadow, only their rotors). A mesh that is not turning (a hovering helicopter,
            a parked tank) keeps its volume in a static slot of W3DBufferManager: at most MAX_VB_SIZES x MIN_SLOT_SIZE
            = 128 x 32 = 4096 vertices and MAX_IB_SIZES x MIN_SLOT_SIZE = 4096 indices (W3DBufferManager.h; getSlot()
            returns no slot for a bigger one and constructVolumeVB() then draws nothing). A turning mesh goes through
            the shared dynamic buffer (SHADOW_VERTEX_SIZE 4096 / SHADOW_INDEX_SIZE 8192, W3DVolumetricShadow.cpp).
            So the limit for every mesh is 4096 vertices and 4096 indices (6 indices per silhouette edge).
  verts     more than 16384 vertices in one mesh: no shadow for the whole model.

A mesh passes when it is a closed, consistently wound 2-manifold after the engine's weld, with no degenerate
triangles, and its worst silhouette fits the buffers. Pure Python (runs with the embedded python, no numpy).
"""
import math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from w3d import chunks, cstr  # noqa: E402

# static slot (W3DBufferManager: 128 sizes x 32) and dynamic buffer (W3DVolumetricShadow.cpp: 4096 / 8192):
# the smaller of the two counts, since a mesh can be drawn either way
VOL_VERTS, VOL_INDICES, MAX_VERTS, MAX_MESHES = 4096, 4096, 16384, 160
F32 = struct.Struct("<f")


def read_meshes(path):
    """Meshes of a W3D file: dict(name, attr, verts (float32 tuples), tris, casts, why)."""
    data = open(path, "rb").read()
    out = []
    for cid, a, b, _ in chunks(data):
        if cid != 0x0000:
            continue
        m = dict(verts=[], tris=[], shaders=[], sids=[], attr=0, sort=0, name="?")
        for c, x, y, _ in chunks(data, a, b):
            if c == 0x1F:
                m["attr"] = struct.unpack_from("<I", data, x + 4)[0]
                m["name"] = cstr(data[x + 24:x + 40]) + "." + cstr(data[x + 8:x + 24])
                m["sort"] = struct.unpack_from("<i", data, x + 56)[0]
            elif c == 0x02:
                m["verts"] = [struct.unpack_from("<3f", data, p) for p in range(x, y, 12)]
            elif c == 0x20:
                m["tris"] = [struct.unpack_from("<3I", data, p) for p in range(x, y, 32)]
            elif c == 0x29:
                m["shaders"] = [data[p:p + 16] for p in range(x, y, 16)]
            elif c == 0x38:
                for c2, x2, y2, _ in chunks(data, x, y):
                    if c2 == 0x3A and not m["sids"]:
                        m["sids"] = [struct.unpack_from("<I", data, p)[0] for p in range(x2, y2, 4)]
        used = sorted(set(m["sids"] or [0]))
        translucent = m["sort"] > 0
        alpha = False
        for s in used:
            if s < len(m["shaders"]):
                sh = m["shaders"][s]
                dst, src, atest = sh[3], sh[7], sh[12]
                translucent |= atest == 1
                alpha |= (dst != 0 or src != 1) and atest != 1
        skin = ((m["attr"] >> 16) & 0xFF) == 2
        forced = bool(m["attr"] & 0x8000)
        m["casts"] = not skin and (forced or not (alpha or translucent))
        m["why"] = "skin" if skin else ("alpha" if alpha else "alpha-test" if translucent else "") if not m["casts"] else ""
        m["hidden"] = bool(m["attr"] & 0x1000)
        out.append(m)
    return out


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _f(x):
    return F32.unpack(F32.pack(x))[0]


class ShadowMesh:
    """The engine's shadow geometry for one mesh (W3DShadowGeometryMesh) with its neighbour table."""

    def __init__(self, verts, tris):
        self.verts = verts
        first = {}
        parent = []
        for i, v in enumerate(verts):          # exact position weld, first occurrence is the parent
            parent.append(first.setdefault(v, i))
        self.nweld = len(first)
        self.polys = [(parent[a], parent[b], parent[c]) for a, b, c in tris]
        self.normals = []
        for p in self.polys:
            v0, v1, v2 = verts[p[0]], verts[p[1]], verts[p[2]]
            n = _cross(_sub(v1, v2), _sub(v1, v0))
            l = math.sqrt(_dot(n, n))
            self.normals.append((n[0] / l, n[1] / l, n[2] / l) if l > 0 else (math.nan,) * 3)
        self._neighbours()

    def _neighbours(self):
        """buildPolygonNeighbors(), same rules and same first-come order (j ascending)."""
        polys, normals = self.polys, self.normals
        by_vert = {}
        for i, p in enumerate(polys):
            for v in set(p):
                by_vert.setdefault(v, []).append(i)
        self.nb = []
        for i, poly in enumerate(polys):
            cand = sorted({j for v in set(poly) for j in by_vert[v] if j != i})
            slots = []
            for j in cand:
                other = polys[j]
                index1 = index2 = -1
                pos = (0, 0)
                for a in range(3):
                    for b in range(3):
                        if poly[a] != other[b]:
                            continue
                        if index1 == -1:
                            index1, pos = poly[a], (a, b)
                        elif index2 == -1:
                            d1, d2 = a - pos[0], b - pos[1]
                            k1 = (d1 < 0) ^ (abs(d1) & 2 != 0)
                            k2 = (d2 < 0) ^ (abs(d2) & 2 != 0)
                            if k1 != k2:
                                nn = _dot(normals[j], normals[i])
                                if abs(nn + 1.0) <= 0.01:
                                    continue
                                index2 = poly[a]
                            else:
                                continue
                        else:
                            index1 = index2 = -1
                            continue
                if index1 != -1 and index2 != -1 and len(slots) < 3:
                    slots.append((j, index1, index2))
            self.nb.append(slots)

    def silhouette(self, light):
        """buildSilhouette() for a light position in object space: the list of directed edges."""
        polys, normals, verts, nb = self.polys, self.normals, self.verts, self.nb
        vis = []
        for i, p in enumerate(polys):
            v = verts[p[0]]
            vis.append(_dot(_sub(v, light), normals[i]) < 0.0)
        done = [False] * len(polys)
        edges = []

        def edge_of(i, k):
            p = polys[i]
            e0, e1 = nb[i][k][1], nb[i][k][2]
            if p[0] != e0 and p[0] != e1:
                return (p[1], p[2])
            if p[1] != e0 and p[1] != e1:
                return (p[2], p[0])
            return (p[0], p[1])

        for i in range(len(polys)):
            neighbourless = False
            for k in range(3):
                other = None
                if k < len(nb[i]):
                    other = nb[i][k][0]
                    if done[other]:
                        continue
                if vis[i]:
                    if other is None:
                        neighbourless = True
                    elif not vis[other]:
                        edges.append(edge_of(i, k))
                elif other is not None and vis[other]:
                    if not nb[other]:
                        continue
                    kk = next((q for q, s in enumerate(nb[other]) if s[0] == i), 0)
                    edges.append(edge_of(other, kk))
            if neighbourless:
                p = polys[i]
                for a in range(3):
                    s, e = p[a], p[(a + 1) % 3]
                    if not any((x[1] == s and x[2] == e) or (x[2] == s and x[1] == e) for x in nb[i]):
                        edges.append((s, e))
            done[i] = True
        return edges


def open_edges(P, tris, tol=1e-3):
    """Edges with one triangle that no other edge covers geometrically (a real hole or a one-sided sheet's rim,
    not a hairline cut between two pieces)."""
    first = {}
    pid = [first.setdefault(p, i) for i, p in enumerate(P)]
    uses = {}
    for t in tris:
        a, b, c = pid[t[0]], pid[t[1]], pid[t[2]]
        for s, e in ((a, b), (b, c), (c, a)):
            uses.setdefault((min(s, e), max(s, e)), []).append((s, e))
    loose = [k for k, u in uses.items() if len(u) == 1]
    if not loose:
        return 0
    cell = lambda p: (round(p[0] / tol), round(p[1] / tol), round(p[2] / tol))
    grid = {}
    for k in loose:
        for v in k:
            grid.setdefault(cell(P[v]), set()).add(v)

    def near(v):
        c = cell(P[v])
        out = set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for w in grid.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        q = P[w]
                        if abs(q[0] - P[v][0]) <= tol and abs(q[1] - P[v][1]) <= tol and abs(q[2] - P[v][2]) <= tol:
                            out.add(w)
        return out

    loose_set = set(loose)
    n = 0
    for a, b in loose:
        na, nb = near(a), near(b)
        if not any((min(x, y), max(x, y)) in loose_set and (min(x, y), max(x, y)) != (a, b) for x in na for y in nb if x != y):
            n += 1
    return n


def volume_size(edges):
    """Vertices and indices constructVolume() makes from a silhouette (edges chained into strips)."""
    if not edges:
        return 0, 0
    e = list(edges)
    verts, polys = 2, 0
    start = e[0][0]
    i = 0
    n = len(e)
    while i < n:
        end = e[i][1]
        k = next((k for k in range(i + 1, n) if e[k][0] == end), None)
        if k is None:
            verts += 0 if end == start else 2
            polys += 2
            if i + 1 >= n:
                break
            start = e[i + 1][0]
            verts += 2
        else:
            e[i + 1], e[k] = e[k], e[i + 1]
            verts += 2
            polys += 2
        i += 1
    return verts, polys * 3


def directions(n):
    """n directions spread over the sphere (Fibonacci), plus straight down."""
    out = [(0.0, 0.0, -1.0)]
    g = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        out.append((r * math.cos(g * i), r * math.sin(g * i), z))
    return out


def check_mesh(m, ndirs=48, limits=None):
    """Problems of one casting mesh: dict(kind -> count/detail)."""
    verts = [tuple(_f(c) for c in v) for v in m["verts"]]
    sm = ShadowMesh(verts, m["tris"])
    prob = {}
    if verts and not m["tris"]:
        prob["empty"] = "vertices but no triangles"
    if len(verts) > MAX_VERTS:
        prob["verts"] = len(verts)
    edges = {}
    degen = 0
    for i, p in enumerate(sm.polys):
        if len(set(p)) < 3 or math.isnan(sm.normals[i][0]):
            degen += 1
            continue
        for a in range(3):
            s, e = p[a], p[(a + 1) % 3]
            edges.setdefault((min(s, e), max(s, e)), []).append((s, e))
    if degen:
        prob["degen"] = degen
    openn = nonman = flipped = 0
    for (lo, hi), uses in edges.items():
        if len(uses) == 1:
            openn += 1
        elif len(uses) > 2:
            nonman += 1
        elif uses[0] == uses[1]:
            flipped += 1
    holes = open_edges(verts, m["tris"]) if openn else 0
    if holes and not m["attr"] & 0x2000:
        prob["open"] = holes
    if nonman:
        prob["nonman"] = nonman
    if flipped:
        prob["flipped"] = flipped
    worst_unbal = worst_sil = worst_v = worst_i = 0
    for d in directions(ndirs):
        light = (-d[0] * 1e5, -d[1] * 1e5, -d[2] * 1e5)
        sil = sm.silhouette(light)
        bal = {}
        for s, e in sil:
            bal[s] = bal.get(s, 0) + 1
            bal[e] = bal.get(e, 0) - 1
        worst_unbal = max(worst_unbal, sum(1 for v in bal.values() if v))
        worst_sil = max(worst_sil, 2 * len(sil))
        nv, ni = volume_size(sil)
        worst_v, worst_i = max(worst_v, nv), max(worst_i, ni)
    if worst_unbal:
        prob["unbal"] = worst_unbal
    if worst_sil >= 5 * sm.nweld:
        prob["silbuf"] = f"{worst_sil}/{5 * sm.nweld}"
    lv, li = limits or (VOL_VERTS, VOL_INDICES)
    if worst_v > lv or worst_i > li:
        prob["volbuf"] = f"{worst_v}v/{worst_i}i"
    return prob, dict(tris=len(m["tris"]), weld=sm.nweld, cuts=openn - holes, holes=holes, sil=worst_sil // 2, vol=(worst_v, worst_i))


def ini_shadows(big):
    """{model (lower case): {shadow types of everything that draws it}} from EA's INI in INIZH.big.

    The engine builds stencil volumes only for SHADOW_VOLUME (W3DShadowManager::addShadow; the type is the Object's
    Shadow = field, ThingTemplate::getShadowType, for every model its W3DModelDraw modules draw, or a CreateDebris
    nugget's Shadow = for its ModelNames). Object/ObjectReskin/ChildObject inherit what they do not set."""
    import re
    import bigtool
    objs, ocl = {}, []
    with open(big, "rb") as f:
        for name, off, size in bigtool.read_index(big):
            low = name.lower()
            if not (low.startswith("data\\ini\\object\\") or low == "data\\ini\\objectcreationlist.ini"):
                continue
            f.seek(off)
            cur = None
            for raw in f.read(size).decode("latin-1").splitlines():
                s = re.split(r";|//", raw, 1)[0].strip()
                if not s:
                    continue
                if low.startswith("data\\ini\\object\\"):
                    m = re.match(r"^(Object|ObjectReskin|ChildObject)\s+(\S+)(?:\s+(\S+))?", s)
                    if m and not raw[:1].isspace():
                        cur = objs.setdefault(m.group(2), dict(models=set(), shadow=None, base=None))
                        if m.group(1) != "Object":
                            cur["base"] = m.group(3)
                        continue
                    if cur is None:
                        continue
                    mm = re.match(r"Model\s*=\s*(\S+)", s, re.I)
                    if mm:
                        cur["models"].add(mm.group(1).lower())
                    mm = re.match(r"Shadow\s*=\s*(.*)", s, re.I)
                    if mm:
                        cur["shadow"] = mm.group(1).strip().upper() or "NONE"
                else:
                    if re.match(r"Create\w+\b", s):
                        cur = dict(models=set(), shadow="SHADOW_NONE")
                        ocl.append(cur)
                    elif cur is not None:
                        mm = re.match(r"ModelNames\s*=\s*(.*)", s, re.I)
                        if mm:
                            cur["models"] |= {x.lower() for x in mm.group(1).split()}
                        mm = re.match(r"Shadow\s*=\s*(.*)", s, re.I)
                        if mm:
                            cur["shadow"] = mm.group(1).strip().upper()
    out = {}
    for t, o in objs.items():
        models, shadow, base, seen = set(o["models"]), o["shadow"], o["base"], set()
        while base and base in objs and base not in seen:     # inherited from the template it reskins / copies
            seen.add(base)
            models |= objs[base]["models"]
            shadow = shadow or objs[base]["shadow"]
            base = objs[base]["base"]
        for m in models:
            out.setdefault(m, set()).add(shadow or "SHADOW_NONE")    # ThingTemplate default: SHADOW_NONE
    for o in ocl:
        for m in o["models"]:
            out.setdefault(m, set()).add(o["shadow"])
    return out


def volume_free(path, shadows):
    """Why the engine never builds a shadow volume for this file (every user's Shadow type lacks SHADOW_VOLUME), or
    None: checked as usual (a volume user, or no user found in the INI)."""
    types = shadows.get(os.path.splitext(os.path.basename(path))[0].lower())
    if not types or any("SHADOW_VOLUME" in t.split() for t in types):
        return None
    return "/".join(sorted(types))


def check_file(path, ndirs=48, quiet=False, shadows=None):
    why = volume_free(path, shadows) if shadows else None
    if why:
        print(f"skip {path}: no shadow volume (INI Shadow = {why} on every object that draws it)")
        return True
    meshes = read_meshes(path)
    bad = 0
    lines = []
    # a plain mesh file (no hierarchy, no HLOD: some of EA's debris) is one mesh and cannot be cut; debris tumbles,
    # so its volume goes through the dynamic buffer (4096 v / 8192 i) and only a debris piece at rest needs the
    # static slot (4096 i): over that it is reported (note), not failed
    plain = not any(cid == 0x0700 for cid, _a, _b, _s in chunks(open(path, "rb").read()))
    if len(meshes) > MAX_MESHES:
        lines.append(f"  {len(meshes)} meshes > {MAX_MESHES}")
        bad += 1
    for m in meshes:
        if not m["casts"]:
            if not quiet:
                lines.append(f"  -    {m['name']:<28} no shadow ({m['why']})")
            continue
        prob, info = check_mesh(m, ndirs, (VOL_VERTS, 8192) if plain else None)
        note = "  note: no shadow once at rest (static slot 4096 i)" if plain and info["vol"][1] > VOL_INDICES else ""
        tag = "FAIL" if prob else "ok"
        bad += bool(prob)
        if prob or note or not quiet:
            p = " ".join(f"{k}={v}" for k, v in prob.items())
            lines.append(f"  {tag:<4} {m['name']:<28} tris {info['tris']:5d} weld {info['weld']:5d} "
                         f"sil<={info['sil']:4d} vol<={info['vol'][0]}v/{info['vol'][1]}i"
                         + (" 2-sided" if m["attr"] & 0x2000 else "")
                         + (f"{' hidden' if m['hidden'] else ''}  {p}" if p or m["hidden"] else "") + note)
    print(f"{'FAIL' if bad else 'ok  '} {path}")
    for l in lines:
        print(l)
    return bad == 0


def main(argv):
    ndirs, quiet, files, shadows = 48, False, [], None
    it = iter(argv)
    for a in it:
        if a == "--dirs":
            ndirs = int(next(it))
        elif a == "--ini":
            shadows = ini_shadows(next(it))
        elif a == "--quiet":
            quiet = True
        elif os.path.isdir(a):
            files += sorted(os.path.join(a, f) for f in os.listdir(a) if f.lower().endswith(".w3d"))
        else:
            files.append(a)
    ok = True
    for f in files:
        ok &= check_file(f, ndirs, quiet, shadows)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
