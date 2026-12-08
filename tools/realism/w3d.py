"""Minimal W3D reader (Westwood 3D, as used by C&C Generals / Zero Hour): hierarchy, meshes, HLOD, boxes.

  python w3d.py <file.w3d> [...]    prints a summary (bones with world positions, meshes, HLOD, textures)

Used by bonecheck.py and for documenting the original models' layout. Read-only, no game code involved.
"""
import math, struct, sys

def chunks(data, start=0, end=None):
    end = len(data) if end is None else end
    p = start
    while p + 8 <= end:
        cid, size = struct.unpack_from("<II", data, p)
        sub = bool(size & 0x80000000)
        size &= 0x7FFFFFFF
        yield cid, p + 8, p + 8 + size, sub
        p += 8 + size


def cstr(b):
    return b.split(b"\0", 1)[0].decode("latin-1")


def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def quat_rot(q, v):
    x, y, z, w = q
    p = quat_mul(quat_mul(q, (v[0], v[1], v[2], 0.0)), (-x, -y, -z, w))
    return p[:3]


class W3D:
    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        self.hierarchy = None      # name
        self.pivots = []           # dict(name, parent, t, q)
        self.meshes = []
        self.hlods = []
        self.boxes = []
        self.other = []
        for cid, a, b, sub in chunks(self.data):
            if cid == 0x0100:
                self._hier(a, b)
            elif cid == 0x0000:
                self._mesh(a, b)
            elif cid == 0x0700:
                self._hlod(a, b)
            elif cid == 0x0740:
                v, attr = struct.unpack_from("<II", self.data, a)
                name = cstr(self.data[a + 8:a + 40])
                col = struct.unpack_from("<4B", self.data, a + 40)
                c = struct.unpack_from("<3f", self.data, a + 44)
                e = struct.unpack_from("<3f", self.data, a + 56)
                self.boxes.append(dict(name=name, attr=attr, center=c, extent=e, color=col))
            else:
                self.other.append(hex(cid))
        self._world()

    def _hier(self, a, b):
        d = self.data
        for cid, x, y, _ in chunks(d, a, b):
            if cid == 0x0101:
                self.hierarchy = cstr(d[x + 4:x + 20])
                self.hier_center = struct.unpack_from("<3f", d, x + 24)
            elif cid == 0x0102:
                for p in range(x, y, 60):
                    name = cstr(d[p:p + 16])
                    parent = struct.unpack_from("<i", d, p + 16)[0]
                    t = struct.unpack_from("<3f", d, p + 20)
                    e = struct.unpack_from("<3f", d, p + 32)
                    q = struct.unpack_from("<4f", d, p + 44)
                    self.pivots.append(dict(name=name, parent=parent, t=t, euler=e, q=q))
            elif cid == 0x0103:
                for i, p in enumerate(range(x, y, 48)):
                    if i < len(self.pivots):
                        self.pivots[i]["fixup"] = d[p:p + 48]

    def _world(self):
        for p in self.pivots:
            if p["parent"] < 0 or p["parent"] >= len(self.pivots):
                p["wt"], p["wq"] = p["t"], p["q"]
            else:
                par = self.pivots[p["parent"]]
                r = quat_rot(par["wq"], p["t"])
                p["wt"] = tuple(par["wt"][i] + r[i] for i in range(3))
                p["wq"] = quat_mul(par["wq"], p["q"])

    def _mesh(self, a, b):
        d = self.data
        m = dict(textures=[], shaders=0, vmats=0, passes=0, user_text="", vcolors=False)
        for cid, x, y, _ in chunks(d, a, b):
            if cid == 0x001F:
                (ver, attr) = struct.unpack_from("<II", d, x)
                m["name"] = cstr(d[x + 8:x + 24])
                m["container"] = cstr(d[x + 24:x + 40])
                m["tris"], m["verts"], m["nmat"], _ds, m["sort"], _pre, _fut, m["vch"], m["fch"] = \
                    struct.unpack_from("<IIIIiIIII", d, x + 40)
                m["min"] = struct.unpack_from("<3f", d, x + 76)
                m["max"] = struct.unpack_from("<3f", d, x + 88)
                m["attr"] = attr
            elif cid == 0x0030:
                for c2, x2, y2, _ in chunks(d, x, y):
                    for c3, x3, y3, _ in chunks(d, x2, y2):
                        if c3 == 0x0032:
                            m["textures"].append(cstr(d[x3:y3]))
            elif cid == 0x0029:
                m["shaders"] = (y - x) // 16
                m["shader_bytes"] = [d[p:p + 16].hex() for p in range(x, y, 16)]
            elif cid == 0x002A:
                m["vmats"] = sum(1 for _ in chunks(d, x, y))
            elif cid == 0x0038:
                m["passes"] += 1
                for c2, x2, y2, _ in chunks(d, x, y):
                    if c2 == 0x003A:
                        m["vcolors"] = True
            elif cid == 0x000C:
                m["user_text"] = cstr(d[x:y])
        self.meshes.append(m)

    def _hlod(self, a, b):
        d = self.data
        h = dict(lods=[], aggregates=[], proxies=[])
        for cid, x, y, _ in chunks(d, a, b):
            if cid == 0x0701:
                h["name"] = cstr(d[x + 8:x + 24])
                h["hier"] = cstr(d[x + 24:x + 40])
            elif cid in (0x0702, 0x0705, 0x0706):
                lst = []
                for c2, x2, y2, _ in chunks(d, x, y):
                    if c2 == 0x0704:
                        bone = struct.unpack_from("<I", d, x2)[0]
                        lst.append((bone, cstr(d[x2 + 4:x2 + 36])))
                {0x0702: h["lods"], 0x0705: h["aggregates"], 0x0706: h["proxies"]}[cid].append(lst)
        self.hlods.append(h)

    def tri_count(self, visible_only=True):
        return sum(m["tris"] for m in self.meshes if not (visible_only and m["attr"] & 0x1000))


def summary(path):
    w = W3D(path)
    print(f"=== {path}")
    print(f"hierarchy {w.hierarchy}: {len(w.pivots)} pivots")
    for i, p in enumerate(w.pivots):
        wt, wq = p["wt"], p["wq"]
        print(f"  [{i:2d}] {p['name']:<16} parent {p['parent']:3d}  local t=({p['t'][0]:8.3f},{p['t'][1]:8.3f},{p['t'][2]:8.3f})"
              f" q=({p['q'][0]:.4f},{p['q'][1]:.4f},{p['q'][2]:.4f},{p['q'][3]:.4f})"
              f"  world=({wt[0]:8.3f},{wt[1]:8.3f},{wt[2]:8.3f})")
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for m in w.meshes:
        fl = []
        if m["attr"] & 0x1000: fl.append("HIDDEN")
        if m["attr"] & 0x2000: fl.append("2SIDED")
        if m["attr"] & 0x8000: fl.append("SHADOW")
        gt = (m["attr"] >> 16) & 0xFF
        if gt: fl.append(f"geom{gt:#x}")
        print(f"  mesh {m['container']}.{m['name']:<16} tris {m['tris']:5d} verts {m['verts']:5d} tex {m['textures']}"
              f" shaders {m['shaders']} passes {m['passes']} vcol {m['vcolors']} attr {m['attr']:#x} {' '.join(fl)}"
              f" bbox ({m['min'][0]:.2f},{m['min'][1]:.2f},{m['min'][2]:.2f})-({m['max'][0]:.2f},{m['max'][1]:.2f},{m['max'][2]:.2f})"
              + (f" text '{m['user_text'][:60]}'" if m["user_text"] else ""))
    for b in w.boxes:
        print(f"  box {b['name']} center {tuple(round(v,3) for v in b['center'])} extent {tuple(round(v,3) for v in b['extent'])} attr {b['attr']:#x}")
    for h in w.hlods:
        print(f"  hlod {h.get('name')} hier {h.get('hier')}")
        for i, l in enumerate(h["lods"]):
            print(f"    lod{i}: " + ", ".join(f"{n}@{w.pivots[bi]['name'] if bi < len(w.pivots) else bi}" for bi, n in l))
        for l in h["aggregates"] + h["proxies"]:
            print("    agg/proxy: " + ", ".join(f"{n}@{bi}" for bi, n in l))
    if w.other:
        print("  other chunks", w.other)
    print(f"  visible tris {w.tri_count()}  all tris {w.tri_count(False)}")
    return w


if __name__ == "__main__":
    for f in sys.argv[1:]:
        summary(f)
