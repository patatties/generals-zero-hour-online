"""W3D skins (infantry): read EA's skeletons, skins and animations, pose them, and write new skins.

Pure Python (struct only), so it runs inside Blender's Python as well as on its own.

Zero Hour's infantry are one skinned mesh per model file (<unit>_SKN.w3d) on a separate skeleton
(<unit>_SKL.w3d) that every animation (<unit>_SKL.<anim>) is made for. The skin's HLOD names the skeleton,
the file itself carries no hierarchy. Each skin vertex hangs on exactly one bone (W3dVertInfStruct: a bone
index and 6 pad bytes; no weights) and is stored in that bone's space at the bind pose. The engine then
places it with the bone's animated transform (MeshGeometryClass::get_deformed_vertices).

So a new skin that keeps the skeleton keeps every animation: write_skin() takes vertices in model space
(the skeleton's bind pose), the bone of each vertex, and writes them in bone space, with an HLOD that
points at EA's skeleton by name. Nothing of EA's is copied: the skeleton is only read for its bind pose.

  python w3dskin.py info <skn.w3d> <skl.w3d>          meshes, textures, vertices per bone
  python w3dskin.py anim <anim.w3d>                    header and channels of an animation
"""
import math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import w3d  # noqa: E402
from w3d import chunks, cstr, quat_mul, quat_rot  # noqa: E402
from w3dwrite import _chunk, _name, _str  # noqa: E402


# ------------------------------------------------------------------------------------------- reading
def read_skeleton(path):
    """Pivots (name, parent, t, q, wt, wq at the bind pose) of a _SKL file."""
    w = w3d.W3D(path)
    return w.hierarchy, w.pivots


def read_meshes(path):
    """Every mesh of a model file: name, attr, verts/normals (as stored), influences, uvs, tris, textures."""
    d = open(path, "rb").read()
    out, hlod = [], None
    for cid, a, b, _ in chunks(d):
        if cid == 0x700:
            hlod = dict(subs=[])
            for c, x, y, _s in chunks(d, a, b):
                if c == 0x701:
                    hlod["name"], hlod["hier"] = cstr(d[x + 8:x + 24]), cstr(d[x + 24:x + 40])
                elif c == 0x702:
                    for c2, x2, y2, _ in chunks(d, x, y):
                        if c2 == 0x704:
                            hlod["subs"].append((struct.unpack_from("<I", d, x2)[0], cstr(d[x2 + 4:x2 + 36])))
            continue
        if cid != 0:
            continue
        m = dict(tex=[], uv=None, inf=None)
        for c, x, y, _ in chunks(d, a, b):
            if c == 0x1F:
                m["attr"] = struct.unpack_from("<I", d, x + 4)[0]
                m["name"], m["container"] = cstr(d[x + 8:x + 24]), cstr(d[x + 24:x + 40])
            elif c == 0x02:
                m["verts"] = [struct.unpack_from("<3f", d, p) for p in range(x, y, 12)]
            elif c == 0x03:
                m["normals"] = [struct.unpack_from("<3f", d, p) for p in range(x, y, 12)]
            elif c == 0x0E:
                m["inf"] = [struct.unpack_from("<H", d, p)[0] for p in range(x, y, 8)]
            elif c == 0x20:
                m["tris"] = [struct.unpack_from("<3I", d, p) for p in range(x, y, 32)]
            elif c == 0x30:
                for c2, x2, y2, _ in chunks(d, x, y):
                    for c3, x3, y3, _ in chunks(d, x2, y2):
                        if c3 == 0x32:
                            m["tex"].append(cstr(d[x3:y3]))
            elif c == 0x38:
                for c2, x2, y2, _ in chunks(d, x, y):
                    if c2 == 0x48:
                        for c3, x3, y3, _ in chunks(d, x2, y2):
                            if c3 == 0x49:
                                m["texids"] = [struct.unpack_from("<I", d, p)[0] for p in range(x3, y3, 4)]
                            elif c3 == 0x4A and m["uv"] is None:
                                m["uv"] = [struct.unpack_from("<2f", d, p) for p in range(x3, y3, 8)]
        out.append(m)
    return out, hlod


def read_boxes(path):
    """EA's collision boxes of a model (PICKBOX: what a mouse click hits; the engine casts the pick ray at the
    render objects, and the thin skin alone is hard to hit). Returns [(bone index, raw W3D_CHUNK_BOX payload)]."""
    d = open(path, "rb").read()
    boxes, subs = {}, {}
    for cid, a, b, _ in chunks(d):
        if cid == 0x740:
            nm = cstr(d[a + 8:a + 40]).upper()
            boxes[nm] = d[a:b]
        elif cid == 0x700:
            for c, x, y, _s in chunks(d, a, b):
                if c in (0x702, 0x705, 0x706, 0x707):     # LOD array, aggregates, proxies
                    for c2, x2, y2, _ in chunks(d, x, y):
                        if c2 == 0x704:
                            subs[cstr(d[x2 + 4:x2 + 36]).upper()] = struct.unpack_from("<I", d, x2)[0]
    return [(subs.get(nm, 0), raw) for nm, raw in boxes.items()]


def read_raw_meshes(path, names):
    """EA's sub-objects by name (the mob's AK47, PISTOL_01..., the worker's BOX, the toxin tanks), kept as they
    are: [(bone index, the whole W3D mesh chunk, name)]. The game shows and hides them by name and bone."""
    want = {n.upper() for n in names}
    if not want:
        return []
    d = open(path, "rb").read()
    out, subs = [], {}
    for cid, a, b, _ in chunks(d):
        if cid == 0x700:
            for c, x, y, _s in chunks(d, a, b):
                if c == 0x702:
                    for c2, x2, y2, _ in chunks(d, x, y):
                        if c2 == 0x704:
                            subs[cstr(d[x2 + 4:x2 + 36]).split(".", 1)[-1].upper()] = struct.unpack_from("<I", d, x2)[0]
    for cid, a, b, _ in chunks(d):
        if cid != 0:
            continue
        for c, x, y, _s in chunks(d, a, b):
            if c == 0x1F:
                nm = cstr(d[x + 8:x + 24])
                if nm.upper() in want:
                    out.append((subs.get(nm.upper(), 0), d[a - 8:b], nm))
                break
    return out


def _q_slerp(a, b, t):
    dot = sum(x * y for x, y in zip(a, b))
    if dot < 0:
        b, dot = tuple(-x for x in b), -dot
    if dot > 0.9995:
        r = tuple(x + (y - x) * t for x, y in zip(a, b))
    else:
        th = math.acos(dot)
        s = math.sin(th)
        wa, wb = math.sin((1 - t) * th) / s, math.sin(t * th) / s
        r = tuple(wa * x + wb * y for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in r)) or 1.0
    return tuple(x / n for x in r)


def read_anim(path):
    """An animation: dict(name, hier, frames, rate, ch) with ch[pivot] = dict(x, y, z: list per frame or None,
    q: list of quaternions per frame or None). Classic (0x200) and time-coded compressed (0x280) animations;
    adaptive-delta ones are reported with 'unsupported'."""
    d = open(path, "rb").read()
    for cid, a, b, _ in chunks(d):
        if cid not in (0x200, 0x280):
            continue
        an = dict(ch={}, path=path)
        for c, x, y, _s in chunks(d, a, b):
            if c in (0x201, 0x281):
                an["name"], an["hier"] = cstr(d[x + 4:x + 20]), cstr(d[x + 20:x + 36])
                an["frames"] = struct.unpack_from("<I", d, x + 36)[0]
                if c == 0x201:
                    an["rate"] = struct.unpack_from("<I", d, x + 40)[0]
                else:
                    an["rate"], an["flavor"] = struct.unpack_from("<HH", d, x + 40)
                    if an["flavor"] != 0:
                        an["unsupported"] = True
            elif c == 0x202:
                f0, f1, vl, fl, piv = struct.unpack_from("<5H", d, x)
                n = f1 - f0 + 1
                vals = [struct.unpack_from(f"<{vl}f", d, x + 12 + 4 * vl * i) for i in range(n)]
                _store(an, piv, fl, vl, {f0 + i: v for i, v in enumerate(vals)})
            elif c == 0x282 and not an.get("unsupported"):
                ntc, piv, vl, fl = struct.unpack_from("<IHBB", d, x)
                p = x + 8
                keys = {}
                for _ in range(ntc):
                    tc = struct.unpack_from("<I", d, p)[0] & 0x7FFFFFFF
                    keys[tc] = struct.unpack_from(f"<{vl}f", d, p + 4)
                    p += 4 + 4 * vl
                _store(an, piv, fl, vl, keys)
        return an
    return None


def _store(an, piv, fl, vl, keys):
    """Expands keyed values to one value per frame (linear / slerp between keys, held outside)."""
    nf = an["frames"]
    ks = sorted(keys)
    out = []
    for f in range(nf):
        if f <= ks[0]:
            v = keys[ks[0]]
        elif f >= ks[-1]:
            v = keys[ks[-1]]
        else:
            j = next(i for i in range(len(ks)) if ks[i] >= f)
            k0, k1 = ks[j - 1], ks[j]
            t = (f - k0) / (k1 - k0) if k1 != k0 else 0.0
            if fl == 6:
                v = _q_slerp(keys[k0], keys[k1], t)
            else:
                v = tuple(p + (q - p) * t for p, q in zip(keys[k0], keys[k1]))
        out.append(v)
    ch = an["ch"].setdefault(piv, {})
    if fl == 6:
        ch["q"] = [tuple(v) for v in out]
    elif fl in (0, 1, 2):
        ch["xyz"[fl]] = [v[0] for v in out]


def pose(pivots, anim=None, frame=0):
    """World (model-space) position and rotation of every pivot: Parent * Base * T(anim) * R(anim), as
    HTreeClass::Anim_Update. Without an animation: the bind pose."""
    out = []
    frame = 0 if anim is None else max(0, min(int(frame), anim["frames"] - 1))
    for i, p in enumerate(pivots):
        t, q = tuple(p["t"]), tuple(p["q"])
        if p["parent"] < 0:
            wt, wq = t, q
        else:
            pt, pq = out[p["parent"]]
            r = quat_rot(pq, t)
            wt, wq = tuple(pt[k] + r[k] for k in range(3)), quat_mul(pq, q)
        if anim is not None and i in anim["ch"] and i > 0:
            ch = anim["ch"][i]
            tr = tuple(ch[a][frame] if a in ch else 0.0 for a in "xyz")
            r = quat_rot(wq, tr)
            wt = tuple(wt[k] + r[k] for k in range(3))
            if "q" in ch:
                wq = quat_mul(wq, ch["q"][frame])
        out.append((wt, wq))
    return out


def to_model(verts, normals, inf, posed):
    """Skin vertices (bone space) to model space with the given pose."""
    vs, ns = [], []
    for i, v in enumerate(verts):
        t, q = posed[inf[i]]
        r = quat_rot(q, v)
        vs.append(tuple(t[k] + r[k] for k in range(3)))
        if normals:
            ns.append(quat_rot(q, normals[i]))
    return vs, ns


# ------------------------------------------------------------------------------------------- writing
# vertex material and shader of EA's infantry skins ("21 - Default": diffuse white, no specular; the shader
# EA uses for its skins and other opaque, depth-tested, textured meshes)
SKIN_VMAT = struct.pack("<I", 0) + b"\xff\xff\xff\x00" + b"\xff\xff\xff\x00" + b"\x00\x00\x00\x00" + b"\x00\x00\x00\x00" \
    + struct.pack("<3f", 0.0, 1.0, 0.0)
SKIN_SHADER = bytes.fromhex("03010000020100010100000200000002")
# the muzzle flash: additive, two-sided, hidden until the weapon fires (the engine shows MUZZLEFX* sub-objects)
FX_VMAT = struct.pack("<I", 0) + b"\xff\xff\xff\x00" + b"\xff\xff\xff\x00" + b"\x00\x00\x00\x00" + b"\x00\x00\x00\x00" \
    + struct.pack("<3f", 0.0, 1.0, 0.0)
FX_SHADER = bytes.fromhex("03000001020100010100000200000002")


def _bounds(loc):
    lo = [min(v[i] for v in loc) for i in range(3)]
    hi = [max(v[i] for v in loc) for i in range(3)]
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    r = max(math.sqrt(sum((v[i] - c[i]) ** 2 for i in range(3))) for v in loc)
    return lo, hi, c, r


def _mesh_chunk(container, name, attr, loc, nrm, tris, uvs, texture, bones=None, vmat=SKIN_VMAT,
                shader=SKIN_SHADER, bbox_pts=None, vmat_name="RM_skin"):
    nv, nt = len(loc), len(tris)
    lo, hi, c, r = _bounds(bbox_pts or loc)
    vch = 0x13 if bones is not None else 0x03
    head = struct.pack("<II", 0x40002, attr) + _name(name, 16) + _name(container, 16) \
        + struct.pack("<IIIIiIIII", nt, nv, 1, 0, 0, 0, 0, vch, 1) \
        + struct.pack("<3f", *lo) + struct.pack("<3f", *hi) + struct.pack("<3f", *c) + struct.pack("<f", r)
    tb = b""
    for a, b_, c_ in tris:
        p0, p1, p2 = loc[a], loc[b_], loc[c_]
        e1 = [p1[i] - p0[i] for i in range(3)]
        e2 = [p2[i] - p0[i] for i in range(3)]
        n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
        n = (n[0] / ln, n[1] / ln, n[2] / ln)
        tb += struct.pack("<3II3ff", a, b_, c_, 13, *n, n[0] * p0[0] + n[1] * p0[1] + n[2] * p0[2])
    out = _chunk(0x1F, head)
    out += _chunk(0x02, b"".join(struct.pack("<3f", *v) for v in loc))
    out += _chunk(0x03, b"".join(struct.pack("<3f", *n) for n in nrm))
    out += _chunk(0x20, tb)
    if bones is not None:
        out += _chunk(0x0E, b"".join(struct.pack("<H6x", b) for b in bones))
    out += _chunk(0x22, b"".join(struct.pack("<I", i) for i in range(nv)))
    out += _chunk(0x28, struct.pack("<4I", 1, 1, 1, 1))
    out += _chunk(0x2A, _chunk(0x2B, _chunk(0x2C, _str(vmat_name)) + _chunk(0x2D, vmat), True), True)
    out += _chunk(0x29, shader)
    out += _chunk(0x30, _chunk(0x31, _chunk(0x32, _str(texture)), True), True)
    stage = _chunk(0x49, struct.pack("<I", 0)) + _chunk(0x4A, b"".join(struct.pack("<2f", *uv) for uv in uvs))
    out += _chunk(0x38, _chunk(0x39, struct.pack("<I", 0)) + _chunk(0x3A, struct.pack("<I", 0)) + _chunk(0x48, stage, True), True)
    return _chunk(0x0000, out, True)


def _to_bone(v, bone):
    inv = (-bone[1][0], -bone[1][1], -bone[1][2], bone[1][3])
    return quat_rot(inv, tuple(v[i] - bone[0][i] for i in range(3)))


def write_skin(path, name, hier, pivots, skins, rigid=(), boxes=(), raw=()):
    """name: the model (e.g. AIRNGR_SKN); hier: EA's skeleton name (AIRNGR_SKL), whose pivots are given (bind
    pose). skins: dicts(name, texture, verts, normals (model space), uvs (D3D, v down), tris, bones: pivot index
    per vertex). rigid: dicts(name, bone (pivot name), kind 'body'|'fx', texture, verts, normals, uvs, tris) in
    model space, written in their bone's space and attached to it (muzzle flash, flag pole). Vertices of a skin
    are sorted by bone (the engine transforms runs of the same bone together). boxes: read_boxes() of EA's model
    (its PICKBOX), written as they are, on their bone. Returns the triangle count."""
    bind = pose(pivots)
    index = {p["name"].upper(): i for i, p in enumerate(pivots)}
    data, subs, ntri = b"", [], 0
    for s in skins:
        order = sorted(range(len(s["verts"])), key=lambda i: (s["bones"][i], i))
        remap = {o: n for n, o in enumerate(order)}
        loc = [_to_bone(s["verts"][o], bind[s["bones"][o]]) for o in order]
        nrm = []
        for o in order:
            q = bind[s["bones"][o]][1]
            n = quat_rot((-q[0], -q[1], -q[2], q[3]), s["normals"][o])
            ln = math.sqrt(sum(x * x for x in n)) or 1.0
            nrm.append(tuple(x / ln for x in n))
        uvs = [s["uvs"][o] for o in order]
        bones = [s["bones"][o] for o in order]
        tris = [tuple(remap[i] for i in t) for t in s["tris"]]
        data += _mesh_chunk(name, s["name"], 0x20000, loc, nrm, tris, uvs, s["texture"], bones=bones,
                            bbox_pts=[tuple(v) for v in s["verts"]])
        subs.append((0, s["name"]))
        ntri += len(tris)
    for m in rigid:
        bi = index[m["bone"].upper()]
        loc = [_to_bone(v, bind[bi]) for v in m["verts"]]
        q = bind[bi][1]
        nrm = [quat_rot((-q[0], -q[1], -q[2], q[3]), n) for n in m["normals"]]
        if m.get("kind") == "fx":
            data += _mesh_chunk(name, m["name"], 0x2000, loc, nrm, m["tris"], m["uvs"], m["texture"],
                                vmat=FX_VMAT, shader=FX_SHADER, vmat_name="RM_fx")
        else:
            data += _mesh_chunk(name, m["name"], 0, loc, nrm, m["tris"], m["uvs"], m["texture"])
        subs.append((bi, m["name"]))
        if m.get("kind") != "fx":
            ntri += len(m["tris"])
    for bi, chunk, nm in raw:          # EA's own sub-objects, kept (read_raw_meshes)
        data += chunk
        subs.append((bi, nm))
    for bi, raw_ in boxes:
        data += _chunk(0x740, raw_)
        subs.append((bi, cstr(raw_[8:40]).split(".", 1)[-1]))
    lod = _chunk(0x703, struct.pack("<If", len(subs), 3.4028234663852886e38)) + b"".join(
        _chunk(0x704, struct.pack("<I", bi) + _name(name + "." + n, 32)) for bi, n in subs)
    hlod = _chunk(0x701, struct.pack("<II", 0x10000, 1) + _name(name, 16) + _name(hier, 16)) + _chunk(0x702, lod, True)
    data += _chunk(0x700, hlod, True)
    with open(path, "wb") as f:
        f.write(data)
    return ntri


# ------------------------------------------------------------------------------------------- command line
def _info(skn, skl):
    hier, piv = read_skeleton(skl)
    meshes, hlod = read_meshes(skn)
    print(f"{os.path.basename(skn)}: HLOD {hlod and hlod['name']} on {hlod and hlod['hier']} ({hier}, {len(piv)} bones)")
    for m in meshes:
        print(f"  {m['name']:<16} attr {m['attr']:#x} verts {len(m['verts'])} tris {len(m['tris'])} tex {m['tex']}")
        if m["inf"]:
            cnt = {}
            for b in m["inf"]:
                cnt[piv[b]["name"]] = cnt.get(piv[b]["name"], 0) + 1
            print("    " + ", ".join(f"{k} {v}" for k, v in cnt.items()))


def _anim(path):
    an = read_anim(path)
    if not an:
        print(f"{path}: no animation")
        return
    print(f"{an['name']} on {an['hier']}: {an['frames']} frames at {an['rate']} fps"
          f"{' (unsupported flavour)' if an.get('unsupported') else ''}; channels on pivots {sorted(an['ch'])}")


if __name__ == "__main__":
    if sys.argv[1] == "info":
        _info(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "anim":
        for p in sys.argv[2:]:
            _anim(p)
