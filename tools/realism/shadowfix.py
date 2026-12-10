"""Makes a mesh safe for Zero Hour's stencil shadow volumes (see shadowcheck.py for what the engine does and why
broken meshes give black bars and missing shadow pieces). Used by w3dwrite.py for every mesh that casts a shadow.

  fix(verts, normals, uvs, tris) -> verts, normals, uvs, tris, two_sided, report

verts are the mesh's vertices in the space they are written in (the bone's), as float tuples; they are rounded to
float32 here, as the file stores them, because the engine welds on exact float32 equality.

What it does, without changing the look (all moves are 0.0002 game units, far below a pixel):
  1. drops degenerate triangles (two corners on the same point, or zero area): they draw nothing.
  2. splits the mesh along every edge the engine cannot use as a clean neighbour link (an edge with 3 or more
     triangles, two triangles with the same edge direction, or two triangles exactly back to back): around each
     vertex the triangles that are still linked through clean edges keep one shared point, every other group gets its
     own copy of the point moved 0.0002 units into its own triangles. The engine then sees separate, consistently
     wound pieces whose silhouettes are closed loops (no loose extruded quads = no streaks, no holes in the shadow).
  3. checks the result with the engine's own rules (shadowcheck.ShadowMesh) for many light directions; whatever is
     still unbalanced is cut loose triangle by triangle.
  4. a mesh that is really open (a hole or a one-sided sheet, not just the hairline cuts of step 2) is flagged
     two-sided: the engine closes the shadow volume with the mesh's own depth, so the back of a one-sided part has to
     be drawn too, or the camera looks through it into the volume (the bar from the aircraft down to the ground).
"""
import math, struct

import shadowcheck as sc

EPS = 2e-4
_F = struct.Struct("<3f")


def _f32(v):
    return _F.unpack(_F.pack(*v))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _area2(p0, p1, p2):
    n = sc._cross(_sub(p1, p0), _sub(p2, p0))
    return sc._dot(n, n)


class _UF:
    def __init__(self):
        self.p = {}

    def find(self, a):
        p = self.p
        p.setdefault(a, a)
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[max(a, b)] = min(a, b)


def _nudge(p, target, taken):
    """p moved EPS towards target, as a float32 point not used yet."""
    d = _sub(target, p)
    l = math.sqrt(sc._dot(d, d))
    if l == 0:
        d, l = (1.0, 0.0, 0.0), 1.0
    eps = EPS
    for _ in range(12):
        t = min(eps, l * 0.25) / l
        q = _f32((p[0] + d[0] * t, p[1] + d[1] * t, p[2] + d[2] * t))
        if q not in taken and q != p:
            taken.add(q)
            return q
        eps *= 2
    raise ValueError("shadowfix: cannot find a free point near %r" % (p,))


def _normal(P, f):
    p0, p1, p2 = P[f[0]], P[f[1]], P[f[2]]
    n = sc._cross(_sub(p1, p2), _sub(p1, p0))
    l = math.sqrt(sc._dot(n, n))
    return (n[0] / l, n[1] / l, n[2] / l) if l > 0 else None


def fix(verts, normals, uvs, tris, ndirs=24):
    P = [_f32(v) for v in verts]
    N, U = list(normals), list(uvs)
    first = {}
    pid = [first.setdefault(p, i) for i, p in enumerate(P)]
    rep = dict(degen=0, split=0, cut=0)

    # 1. degenerate triangles
    faces = []
    for t in tris:
        a, b, c = pid[t[0]], pid[t[1]], pid[t[2]]
        if len({a, b, c}) < 3 or _area2(P[a], P[b], P[c]) < 1e-14:
            rep["degen"] += 1
            continue
        faces.append(tuple(t))

    # 2. split along edges that are not clean neighbour links
    def welded(f):
        return (pid[f[0]], pid[f[1]], pid[f[2]])

    def clean_links(faces):
        normals_ = [_normal(P, welded(f)) for f in faces]
        uses = {}
        for i, f in enumerate(faces):
            w = welded(f)
            for k in range(3):
                s, e = w[k], w[(k + 1) % 3]
                uses.setdefault((min(s, e), max(s, e)), []).append((i, s, e))
        glued, bad = [], 0
        for key, u in uses.items():
            if len(u) == 2 and u[0][1] == u[1][2] and u[0][2] == u[1][1] \
                    and abs(sc._dot(normals_[u[0][0]], normals_[u[1][0]]) + 1.0) > 0.01:
                glued.append((key, u[0][0], u[1][0]))
            elif len(u) >= 2:
                bad += 1
        return glued, bad

    glued, bad = clean_links(faces)
    taken = set(P)
    if bad:
        uf = _UF()
        for (s, e), f, g in glued:
            uf.union((s, f), (s, g))
            uf.union((e, f), (e, g))
        groups = {}                       # (welded vertex, group root) -> faces
        for i, f in enumerate(faces):
            for v in welded(f):
                groups.setdefault((v, uf.find((v, i))), []).append(i)
        by_v = {}
        for (v, r), fl in groups.items():
            by_v.setdefault(v, []).append((r, fl))
        newpos = {}                       # (welded vertex, root) -> position
        for v, lst in by_v.items():
            lst.sort(key=lambda x: -len(x[1]))
            newpos[(v, lst[0][0])] = P[v]
            for r, fl in lst[1:]:
                cx = cy = cz = 0.0
                for i in fl:
                    w = welded(faces[i])
                    for q in w:
                        cx += P[q][0]; cy += P[q][1]; cz += P[q][2]
                k = 3.0 * len(fl)
                newpos[(v, r)] = _nudge(P[v], (cx / k, cy / k, cz / k), taken)
                rep["split"] += 1
        remap = {}
        P2, N2, U2, faces2 = [], [], [], []
        for i, f in enumerate(faces):
            nf = []
            for c in f:
                v = pid[c]
                r = uf.find((v, i))
                key = (c, r)
                if key not in remap:
                    remap[key] = len(P2)
                    P2.append(newpos[(v, r)])
                    N2.append(N[c])
                    U2.append(U[c])
                nf.append(remap[key])
            faces2.append(tuple(nf))
        P, N, U, faces = P2, N2, U2, faces2
        first = {}
        pid = [first.setdefault(p, i) for i, p in enumerate(P)]

    # 3. the engine's own rules; cut loose what is still unbalanced
    for _ in range(4):
        sm = sc.ShadowMesh(P, faces)
        badf = set()
        for d in sc.directions(ndirs):
            sil = sm.silhouette((-d[0] * 1e5, -d[1] * 1e5, -d[2] * 1e5))
            bal = {}
            for s, e in sil:
                bal[s] = bal.get(s, 0) + 1
                bal[e] = bal.get(e, 0) - 1
            hot = {v for v, b in bal.items() if b}
            if hot:
                badf |= {i for i, p in enumerate(sm.polys) if hot & set(p)}
        glued, bad = clean_links(faces)
        if bad:
            uses = {}
            for i, f in enumerate(faces):
                w = welded(f)
                for k in range(3):
                    s, e = w[k], w[(k + 1) % 3]
                    uses.setdefault((min(s, e), max(s, e)), []).append(i)
            gk = {k for k, _, _ in glued}
            for k, fl in uses.items():
                if len(fl) >= 2 and k not in gk:
                    badf |= set(fl)
        if not badf:
            break
        for i in sorted(badf):
            f = faces[i]
            w = [P[c] for c in f]
            cen = ((w[0][0] + w[1][0] + w[2][0]) / 3, (w[0][1] + w[1][1] + w[2][1]) / 3, (w[0][2] + w[1][2] + w[2][2]) / 3)
            nf = []
            for c in f:
                P.append(_nudge(P[c], cen, taken))
                N.append(N[c])
                U.append(U[c])
                nf.append(len(P) - 1)
            faces[i] = tuple(nf)
            rep["cut"] += 1
        first = {}
        pid = [first.setdefault(p, i) for i, p in enumerate(P)]
    else:
        raise ValueError("shadowfix: mesh still unbalanced after cutting")

    # 4. really open: draw both sides
    rep["open"] = sc.open_edges(P, faces)
    return P, N, U, faces, rep["open"] > 0, rep


# a volume that does not fit the engine's buffers is not drawn at all: 4096 indices for a mesh that is not turning
# (static W3DBufferManager slot, shadowcheck.py "volbuf"); keep a small margin, since the check samples a finite set
# of light directions (no mesh named in an INI Hide/ShowSubObject is near it: the largest, TURRET01 of the M1A2 and
# M-SHORAD and CARGO01 of the supply truck, need at most 3942 indices)
SPLIT_INDICES = 3960


def worst_volume(P, faces, ndirs=48):
    """Largest shadow volume (vertices, indices) constructVolume() builds for this mesh over ndirs light directions."""
    sm = sc.ShadowMesh(P, faces)
    wv = wi = 0
    for d in sc.directions(ndirs):
        v, i = sc.volume_size(sm.silhouette((-d[0] * 1e5, -d[1] * 1e5, -d[2] * 1e5)))
        wv, wi = max(wv, v), max(wi, i)
    return wv, wi


def split(P, N, U, faces, limit=SPLIT_INDICES):
    """Cuts a (fixed) mesh into parts whose shadow volumes fit the engine's buffers, across its longest axis
    at the median, recursively. Returns [(P, N, U, faces)] (one part when it already fits)."""
    wv, wi = worst_volume(P, faces)
    if wi <= limit and wv <= limit // 2 or len(faces) < 64:
        return [(P, N, U, faces)]
    cen = [tuple(sum(P[c][k] for c in f) / 3 for k in range(3)) for f in faces]
    ext = [max(c[k] for c in cen) - min(c[k] for c in cen) for k in range(3)]
    ax = ext.index(max(ext))
    order = sorted(range(len(faces)), key=lambda i: cen[i][ax])
    out = []
    for half in (order[:len(order) // 2], order[len(order) // 2:]):
        remap, p2, n2, u2, f2 = {}, [], [], [], []
        for i in half:
            nf = []
            for c in faces[i]:
                if c not in remap:
                    remap[c] = len(p2)
                    p2.append(P[c]); n2.append(N[c]); u2.append(U[c])
                nf.append(remap[c])
            f2.append(tuple(nf))
        out += split(p2, n2, u2, f2, limit)
    return out
