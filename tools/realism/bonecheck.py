"""Checks that a replacement model keeps the original model's bones exactly.

    python bonecheck.py <original.w3d> <new.w3d> [<original2.w3d> <new2.w3d> ...] [--tol 0.001]

For every pair: same hierarchy name, same number of pivots in the same order, same names and parents, and
per pivot the local translation, the local rotation (quaternion components; q and -q are the same rotation) and the
resulting model-space position within --tol. Also every HLOD sub-object must hang on an existing bone.
Exit code 1 on any difference, so a build can stop on it.
"""
import math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w3d  # noqa: E402


def check_skin(a_path, b_path):
    """A skinned model (infantry): no bones of its own, its HLOD names EA's skeleton (<hier>.w3d beside the original).
    Same skeleton as the original's, every vertex influence and every sub-object on an existing bone of it, and the
    original's sub-objects the INI can name (MUZZLEFX*) kept."""
    import w3dskin
    ma, ha = w3dskin.read_meshes(a_path)
    mb, hb = w3dskin.read_meshes(b_path)
    errs = []
    if not ha or not hb:
        return ["no HLOD"], ""
    if ha["hier"].upper() != hb["hier"].upper():
        errs.append(f"skeleton {hb['hier']} != the original's {ha['hier']}")
    skl = None
    for f in os.listdir(os.path.dirname(a_path)):
        if f.upper() == ha["hier"].upper() + ".W3D":
            skl = os.path.join(os.path.dirname(a_path), f)
    if not skl:
        return errs + [f"skeleton {ha['hier']}.w3d not beside {a_path}"], ""
    hier, piv = w3dskin.read_skeleton(skl)
    n = len(piv)
    for m in mb:
        bad = sorted({b for b in (m["inf"] or []) if b >= n})
        if bad:
            errs.append(f"{m['name']}: influences on missing bones {bad}")
    for b, name in hb["subs"]:
        if b >= n:
            errs.append(f"HLOD {name} on missing bone {b}")
    keep = {name.split(".", 1)[-1].upper() for _, name in ha["subs"] if "MUZZLEFX" in name.upper()}
    have = {name.split(".", 1)[-1].upper() for _, name in hb["subs"]}
    for k in sorted(keep - have):
        errs.append(f"the original's sub-object {k} is missing")
    used = sorted({piv[b]["name"] for m in mb for b in (m["inf"] or [])} | {piv[b]["name"] for b, _ in hb["subs"] if b < n})
    tris = sum(len(m["tris"]) for m in mb)
    return errs, f"skin on {hier} ({n} bones, {len(used)} used); {tris} triangles; meshes {', '.join(m['name'] for m in mb)}"


def check(a_path, b_path, tol):
    a, b = w3d.W3D(a_path), w3d.W3D(b_path)
    if not a.pivots and not b.pivots and not a.hierarchy and not b.hierarchy:
        if not a.hlods and not b.hlods:
            # no bones and no HLOD on either side: one plain mesh, as EA ships some debris (AVPaladin_D2/_D3).
            # Not a skin model: nothing to compare but the shape of the file.
            if len(b.meshes) != 1:
                return [f"a model without bones holds exactly one mesh, not {len(b.meshes)}"], ""
            return [], f"no bones (one plain mesh, as the original); {b.tri_count()} triangles; meshes {b.meshes[0]['name'].upper()}"
        return check_skin(a_path, b_path)
    errs = []
    if (a.hierarchy or "").upper() != (b.hierarchy or "").upper():
        errs.append(f"hierarchy name {a.hierarchy} != {b.hierarchy}")
    if len(a.pivots) != len(b.pivots):
        errs.append(f"pivot count {len(a.pivots)} != {len(b.pivots)}")
    worst_t = worst_q = worst_w = 0.0
    for i, (p, q) in enumerate(zip(a.pivots, b.pivots)):
        if p["name"].upper() != q["name"].upper():
            errs.append(f"pivot {i}: name {p['name']} != {q['name']}")
            continue
        if p["parent"] != q["parent"]:
            errs.append(f"{p['name']}: parent {p['parent']} != {q['parent']}")
        dt = max(abs(p["t"][k] - q["t"][k]) for k in range(3))
        sign = 1.0 if sum(p["q"][k] * q["q"][k] for k in range(4)) >= 0 else -1.0
        dq = max(abs(p["q"][k] - sign * q["q"][k]) for k in range(4))   # q and -q: same rotation
        dw = max(abs(p["wt"][k] - q["wt"][k]) for k in range(3))
        worst_t, worst_q, worst_w = max(worst_t, dt), max(worst_q, dq), max(worst_w, dw)
        if dt > tol:
            errs.append(f"{p['name']}: translation differs by {dt:.6f}")
        if dq > tol:
            errs.append(f"{p['name']}: rotation (quaternion) differs by {dq:.6f}")
        if dw > tol:
            errs.append(f"{p['name']}: model-space position differs by {dw:.6f}")
    for h in b.hlods:
        for lod in h["lods"]:
            for bi, name in lod:
                if bi >= len(b.pivots):
                    errs.append(f"HLOD {name} on missing bone {bi}")
    meshes = [m["name"].upper() for m in b.meshes]
    info = (f"{len(b.pivots)} bones, max |dt| {worst_t:.2e}, max |dq| {worst_q:.2e}, "
            f"max |dpos| {worst_w:.2e}; {b.tri_count()} triangles; meshes {', '.join(meshes)}")
    return errs, info


def main(argv):
    tol = 0.001
    if "--tol" in argv:
        i = argv.index("--tol")
        tol = float(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    bad = 0
    for a_path, b_path in zip(argv[0::2], argv[1::2]):
        errs, info = check(a_path, b_path, tol)
        print(("FAIL " if errs else "OK   ") + b_path + ": " + info)
        for e in errs:
            print("     " + e)
        bad += bool(errs)
    print("bone check: " + ("FAILED" if bad else "all bones identical") + f" (tolerance {tol})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
