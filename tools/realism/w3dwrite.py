"""Minimal W3D writer for Zero Hour unit models: one hierarchy, simple textured meshes, one HLOD.

Pure Python (struct only), so it runs inside Blender's Python as well as on its own. The hierarchy is
written from pivot dicts as w3d.W3D reads them (name, parent, t, euler, q and optional raw fixup bytes),
so a model can keep the exact bones of the model it replaces. Mesh vertices are given in model space and
converted to the space of the bone each mesh hangs on.

Materials ("kind") follow what Zero Hour's own unit models use:
  body        lit, opaque, one texture
  housecolor  diffuse is recoloured to the team colour (the engine does this for meshes named HOUSECOLOR*)
  tread       linear-offset UV mapper: W3DTankDraw scrolls the U of meshes named TREADS* while driving
  fx          additive (muzzle flash), shown only when the weapon fires
  blur        alpha blended, no depth write (EA's rotor blur discs: NVHelix's NVHELIX_PROPS01/02 shader)
"""
import math, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shadowfix  # noqa: E402

LAST_REPORT = []    # (mesh, shadowfix report, two-sided) of the meshes written since the caller last cleared it

KINDS = {
    #            vertex material attr, ambient, diffuse, specular, emissive, shininess, mapper args, shader
    "body":       (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\x30\x30\x30\x00", b"\x00\x00\x00\x00", 0.01, "",
                   bytes.fromhex("03010000000100010100000000000000")),
    "housecolor": (0x00000, b"\xff\x00\x00\x00", b"\xff\x00\x00\x00", b"\x00\x00\x00\x00", b"\x00\x00\x00\x00", 0.0, "",
                   bytes.fromhex("03010000020100010100000200000002")),
    "tread":      (0x40000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\x00\x00\x00\x00", b"\x00\x00\x00\x00", 0.0, "UPerSec=0.1",
                   bytes.fromhex("03010000020100010100000200000002")),
    "fx":         (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\x00\x00\x00\x00", b"\x00\x00\x00\x00", 0.0, "",
                   bytes.fromhex("03000001020100010100000200000002")),
    "blur":       (0x00000, b"\xff\xff\xff\x00", b"\xff\xff\xff\x00", b"\x00\x00\x00\x00", b"\x00\x00\x00\x00", 0.0, "",
                   bytes.fromhex("03000005020100020100000200000002")),
}


def _chunk(cid, payload, container=False):
    return struct.pack("<II", cid, len(payload) | (0x80000000 if container else 0)) + payload


def _name(s, n):
    b = s.encode("latin-1")[:n - 1]
    return b + b"\0" * (n - len(b))


def _str(s):
    return s.encode("latin-1") + b"\0"


def _qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def _qrot(q, v):
    x, y, z, w = q
    p = _qmul(_qmul(q, (v[0], v[1], v[2], 0.0)), (-x, -y, -z, w))
    return p[:3]


def world_pivots(pivots):
    """Adds wt/wq (model-space position and rotation) to each pivot dict."""
    for p in pivots:
        if p["parent"] < 0:
            p["wt"], p["wq"] = tuple(p["t"]), tuple(p["q"])
        else:
            par = pivots[p["parent"]]
            r = _qrot(par["wq"], p["t"])
            p["wt"] = tuple(par["wt"][i] + r[i] for i in range(3))
            p["wq"] = _qmul(par["wq"], p["q"])
    return pivots


def _hierarchy(name, pivots):
    head = struct.pack("<I", 0x40001) + _name(name, 16) + struct.pack("<I", len(pivots)) + struct.pack("<3f", 0, 0, 0)
    body = b""
    fix = b""
    for p in pivots:
        body += _name(p["name"], 16) + struct.pack("<i", p["parent"]) + struct.pack("<3f", *p["t"]) \
            + struct.pack("<3f", *p.get("euler", (0, 0, 0))) + struct.pack("<4f", *p["q"])
        fix += p.get("fixup") or struct.pack("<12f", 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0)
    return _chunk(0x100, _chunk(0x101, head) + _chunk(0x102, body) + _chunk(0x103, fix), True)


def _mesh(container, m, bone):
    """m: dict(name, kind, texture, verts, normals, uvs, tris); verts/normals in model space, uvs in D3D
    convention (v down). bone: pivot dict with wt/wq."""
    kind = KINDS[m["kind"]]
    inv = (-bone["wq"][0], -bone["wq"][1], -bone["wq"][2], bone["wq"][3])
    if m.get("local"):
        loc = [tuple(v) for v in m["verts"]]
    else:
        loc = [_qrot(inv, tuple(v[i] - bone["wt"][i] for i in range(3))) for v in m["verts"]]
    nrm = []
    for n in m["normals"]:
        r = tuple(n) if m.get("local") else _qrot(inv, n)
        l = math.sqrt(r[0] * r[0] + r[1] * r[1] + r[2] * r[2]) or 1.0
        nrm.append((r[0] / l, r[1] / l, r[2] / l))
    tris, uvs = m["tris"], m["uvs"]
    attr = m.get("attr", 0)
    if m.get("_fixed"):
        loc, nrm, uvs, tris = m["_fixed"]
        attr |= m.get("_attr", 0)
    nv, nt = len(loc), len(tris)
    lo = [min(v[i] for v in loc) for i in range(3)]
    hi = [max(v[i] for v in loc) for i in range(3)]
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    r = max(math.sqrt(sum((v[i] - c[i]) ** 2 for i in range(3))) for v in loc)
    head = struct.pack("<II", 0x40002, attr) + _name(m["name"], 16) + _name(container, 16) \
        + struct.pack("<IIIIiIIII", nt, nv, 1, 0, 0, 0, 0, 3, 1) \
        + struct.pack("<3f", *lo) + struct.pack("<3f", *hi) + struct.pack("<3f", *c) + struct.pack("<f", r)
    tri_bytes = b""
    for a, b_, c_ in tris:
        p0, p1, p2 = loc[a], loc[b_], loc[c_]
        e1 = [p1[i] - p0[i] for i in range(3)]
        e2 = [p2[i] - p0[i] for i in range(3)]
        n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        l = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
        n = (n[0] / l, n[1] / l, n[2] / l)
        tri_bytes += struct.pack("<3II3ff", a, b_, c_, 13, *n, n[0] * p0[0] + n[1] * p0[1] + n[2] * p0[2])
    vmat = _chunk(0x2C, _str("RM_" + m["kind"])) + _chunk(0x2D, struct.pack("<I", kind[0]) + kind[1] + kind[2] + kind[3]
                                                         + kind[4] + struct.pack("<3f", kind[5], 1.0, 0.0))
    if kind[6]:
        vmat += _chunk(0x2E, _str(kind[6]))
    out = _chunk(0x1F, head)
    out += _chunk(0x02, b"".join(struct.pack("<3f", *v) for v in loc))
    out += _chunk(0x03, b"".join(struct.pack("<3f", *n) for n in nrm))
    out += _chunk(0x20, tri_bytes)
    out += _chunk(0x22, b"".join(struct.pack("<I", i) for i in range(nv)))
    out += _chunk(0x28, struct.pack("<4I", 1, 1, 1, 1))
    out += _chunk(0x2A, _chunk(0x2B, vmat, True), True)
    out += _chunk(0x29, kind[7])
    out += _chunk(0x30, _chunk(0x31, _chunk(0x32, _str(m["texture"])), True), True)
    stage = _chunk(0x49, struct.pack("<I", 0)) + _chunk(0x4A, b"".join(struct.pack("<2f", *uv) for uv in uvs))
    out += _chunk(0x38, _chunk(0x39, struct.pack("<I", 0)) + _chunk(0x3A, struct.pack("<I", 0)) + _chunk(0x48, stage, True), True)
    return _chunk(0x0000, out, True), nt


def casts_shadow(m):
    """Opaque meshes (no blending, no alpha test) cast stencil shadow volumes."""
    sh = KINDS[m["kind"]][7]
    return sh[3] == 0 and sh[7] == 1 and sh[12] == 0 and m.get("shadow", True)


def shadow_parts(container, m, bone, allow_split=True):
    """The mesh dicts to write for m: made clean for the engine's shadow volumes (shadowfix.py) and, when its shadow
    volume would not fit the engine's shadow buffers (4096 indices), cut into parts on the same bone (m's name, then <name>_2 ...)."""
    if not casts_shadow(m):
        return [m]
    kind = KINDS[m["kind"]]
    inv = (-bone["wq"][0], -bone["wq"][1], -bone["wq"][2], bone["wq"][3])
    if m.get("local"):
        loc = [tuple(v) for v in m["verts"]]
    else:
        loc = [_qrot(inv, tuple(v[i] - bone["wt"][i] for i in range(3))) for v in m["verts"]]
    nrm = []
    for n in m["normals"]:
        r = tuple(n) if m.get("local") else _qrot(inv, n)
        l = math.sqrt(r[0] * r[0] + r[1] * r[1] + r[2] * r[2]) or 1.0
        nrm.append((r[0] / l, r[1] / l, r[2] / l))
    loc, nrm, uvs, tris, two_sided, rep = shadowfix.fix(loc, nrm, m["uvs"], m["tris"])
    parts = shadowfix.split(loc, nrm, uvs, tris) if allow_split else [(loc, nrm, uvs, tris)]
    out = []
    for k, (p, n, u, t) in enumerate(parts):
        name = m["name"] if k == 0 else (m["name"][:12] + "_%d" % (k + 1))
        # a cut part is open along the cut (covered by its neighbour part): both sides drawn, as for an open mesh
        two = two_sided or len(parts) > 1
        out.append(dict(m, name=name, _fixed=(p, n, u, t), _attr=0x2000 if two else 0))
    rep["parts"] = len(parts)
    LAST_REPORT.append((container + "." + m["name"], rep, two_sided))
    if len(parts) > 1:
        print(f"w3dwrite: {container}.{m['name']} cut into {len(parts)} meshes for its shadow volume "
              f"({', '.join(o['name'] for o in out)})", flush=True)
    return out


def write(path, name, pivots, meshes):
    """name: the model/hierarchy name (upper case, as the original). meshes: list of dicts with 'bone' (pivot
    name) besides the _mesh fields. Every mesh is written as <name>.<mesh name> in one HLOD LOD.
    No pivots: a plain mesh file, as some of EA's debris models are (no hierarchy, no HLOD; one mesh named <name>
    with an empty container name, its vertices in model space)."""
    if not pivots:
        if len(meshes) != 1:
            raise ValueError(f"{name}: a model without bones holds exactly one mesh")
        m = dict(meshes[0], name=name)
        m = shadow_parts("", m, dict(wt=(0.0, 0.0, 0.0), wq=(0.0, 0.0, 0.0, 1.0)), allow_split=False)[0]
        with open(path, "wb") as f:
            data, nt = _mesh("", m, dict(wt=(0.0, 0.0, 0.0), wq=(0.0, 0.0, 0.0, 1.0)))
            f.write(data)
        return nt
    pivots = world_pivots([dict(p) for p in pivots])
    index = {p["name"].upper(): i for i, p in enumerate(pivots)}
    data = _hierarchy(name, pivots)
    subs = b""
    tri_counts = []
    nsub = 0
    for m0 in meshes:
        bi = index[m0["bone"].upper()]
        for m in shadow_parts(name, m0, pivots[bi]):
            md, nt = _mesh(name, m, pivots[bi])
            data += md
            tri_counts.append(nt)
            subs += _chunk(0x704, struct.pack("<I", bi) + _name(name + "." + m["name"], 32))
            nsub += 1
    lod = _chunk(0x703, struct.pack("<If", nsub, 3.4028234663852886e38)) + subs
    hlod = _chunk(0x701, struct.pack("<II", 0x10000, 1) + _name(name, 16) + _name(name, 16)) + _chunk(0x702, lod, True)
    data += _chunk(0x700, hlod, True)
    with open(path, "wb") as f:
        f.write(data)
    return sum(n for n in tri_counts)
