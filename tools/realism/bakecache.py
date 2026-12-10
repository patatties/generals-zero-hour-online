"""Per-unit bake cache for build.ps1: decides which units must be baked again and records what a bake made.

    python bakecache.py plan   <plan.json> <result.json>
    python bakecache.py record <unit dir> <key.json>

plan.json (written by build.ps1):
    {"root": <tools\\realism>, "bigs": [<W3D.big>, <W3DZH.big>], "tools": {name: text}, "args": {name: value},
     "force": bool, "units": [{"name": "hmmwv", "script": "models\\hmmwv.py", "entry": {...build.ps1 entry...},
                              "extract": ["art\\w3d\\avhummer"], "dir": <Out>\\units\\hmmwv}]}

For every unit it computes the cache key, a SHA-256 over:
  * the unit's script and every module it imports, transitively (their text without the Cycles thread-count lines) (ast; resolved in the script's folder, models\\
    and tools\\realism, the folders the scripts put on sys.path; modules found nowhere there, such as bpy, numpy
    or the standard library, belong to the Blender / Python versions below), plus data files the sources name
    with a literal path relative to their folder or tools\\realism (e.g. "palette.json");
  * bigtool.py (it extracts the originals the bake reads);
  * the unit's build.ps1 entry, minus the keys only the later, always-run steps use (Cameo, RealName, ...);
  * the bake's arguments (-Size, -Samples, the Blender command line) and the tool versions (Blender, Python);
  * the EA files the bake reads: the W3D.big / W3DZH.big entries its Extract names (name, size, SHA-256).
A unit is "cached" when <dir>\\bake-manifest.json has that key and every output it lists still exists with the
recorded SHA-256 and nothing else is in <dir>\\Art. result.json: {name: {"key", "cached", "reason", "parts"}}.

record: after a bake, writes <dir>\\bake-manifest.json: the key, what went into it, and the SHA-256 of every file
under <dir>\\Art (the files that get packed; previews and logs are not tracked).
"""
import ast, hashlib, json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bigtool  # noqa: E402

SCHEMA = 1
MANIFEST = "bake-manifest.json"
# build.ps1 entry keys that only the steps after the bake read (they run on every build): not part of the key
NOT_BAKE_KEYS = {"Cameo", "RealName", "Labels", "Images", "Templates", "KeepImages", "TemplateNames", "Renders",
                 "Sounds", "Kind"}
DATA_EXT = (".json", ".txt", ".csv", ".npz", ".npy", ".png", ".tga", ".dds", ".ttf", ".otf", ".bin", ".w3d", ".ini")
THREADS_LINE = re.compile(rb"^\s*\w+\.render\.threads(_mode)?\s*=")
DYNAMIC = {"__import__", "import_module", "exec", "run_path", "run_module", "spec_from_file_location"}


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha_source(path):
    """SHA-256 of a Python source without its Cycles thread-count lines (sc.render.threads / threads_mode): the
    thread count does not change the baked bytes (checked: ugv and rq4 baked with 3 and with 12 threads are
    byte-identical), and it differs per machine and per branch (the build farm uses every core). CRLF counts as LF,
    so checkouts with other line-ending settings hit the same cache."""
    lines = open(path, "rb").read().replace(b"\r\n", b"\n").splitlines(True)
    return hashlib.sha256(b"".join(ln for ln in lines if not THREADS_LINE.match(ln))).hexdigest()


def rel(root, p):
    return os.path.relpath(p, root).replace("\\", "/").lower()


def imports_of(path):
    """(module names, data-file candidates, dynamic-import warnings) of one source file"""
    tree = ast.parse(open(path, "rb").read(), path)
    mods, strs, warn = set(), set(), []
    # the `if __name__ == "__main__":` tuning blocks never run in a bake: no warning for what they call
    main = {id(x) for t in tree.body if isinstance(t, ast.If) and "__main__" in ast.dump(t.test) for x in ast.walk(t)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            if n.level:      # relative: "from . import x" / "from .x import y" (the scripts use none)
                mods.update([n.module.split(".")[0]] if n.module else [a.name for a in n.names])
            elif n.module:
                mods.add(n.module.split(".")[0])
        elif isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if name in DYNAMIC and id(n) not in main:
                warn.append(f"{os.path.basename(path)}:{n.lineno}: {name}() (dynamic import/exec, not followed)")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            s = n.value
            if 0 < len(s) < 200 and "\n" not in s and s.lower().endswith(DATA_EXT):
                strs.add(s)
    return mods, strs, warn


def resolve(script, root):
    """every repo source the script runs, transitively: {path: sha}, data files {path: sha}, externals, warnings"""
    models = os.path.join(root, "models")
    todo, seen, data, ext, warns = [os.path.abspath(script)], {}, {}, set(), []
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen[p] = sha_source(p)
        mods, strs, w = imports_of(p)
        warns += w
        here = os.path.dirname(p)
        for m in sorted(mods):
            hits = []
            for d in (here, models, root):
                for cand in (os.path.join(d, m + ".py"), os.path.join(d, m, "__init__.py")):
                    if os.path.isfile(cand) and os.path.abspath(cand) not in hits:
                        hits.append(os.path.abspath(cand))
            if not hits:
                ext.add(m)
            for h in hits:   # a name found in more than one folder: hash them all (safe side)
                if os.path.basename(h) == "__init__.py":   # a package: all of it
                    for r, _, fs in os.walk(os.path.dirname(h)):
                        todo += [os.path.join(r, f) for f in fs if f.endswith(".py")]
                else:
                    todo.append(h)
        for s in strs:
            for d in (here, root):
                c = os.path.abspath(os.path.join(d, s))
                if os.path.isfile(c) and c not in data:
                    data[c] = sha_file(c)
    return seen, data, sorted(ext), warns


def ea_entries(bigs, subs):
    """the BIG entries the bake's extraction takes (same substring match as bigtool.py extract)"""
    out = []
    subs = [s.lower() for s in subs]
    for big in bigs:
        if not os.path.isfile(big):
            continue
        with open(big, "rb") as f:
            for name, off, size in bigtool.read_index(big):
                if any(s in name.lower() for s in subs):
                    f.seek(off)
                    out.append(f"{os.path.basename(big).lower()}:{name.lower()}:{size}:{hashlib.sha256(f.read(size)).hexdigest()}")
    return sorted(out)


def unit_key(u, cfg, cache):
    root = cfg["root"]
    if "bigtool" not in cache:
        cache["bigtool"] = sha_file(os.path.join(root, "bigtool.py"))
    srcs, data, ext, warns = resolve(os.path.join(root, u["script"]), root)
    entry = {k: v for k, v in (u.get("entry") or {}).items() if k not in NOT_BAKE_KEYS}
    big_key = tuple(sorted(cfg["bigs"]))
    parts = {
        "schema": SCHEMA,
        "unit": u["name"],
        "sources": {rel(root, p): h for p, h in sorted(srcs.items())},
        "data": {rel(root, p): h for p, h in sorted(data.items())},
        "bigtool.py": cache["bigtool"],
        "entry": entry,
        "args": cfg.get("args") or {},
        "tools": cfg.get("tools") or {},
        "ea": ea_entries(big_key, u.get("extract") or []),
        "external": ext,
    }
    blob = json.dumps(parts, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(blob.encode()).hexdigest(), parts, warns


def art_files(d):
    art = os.path.join(d, "Art")
    out = {}
    for r, _, fs in os.walk(art):
        for f in fs:
            p = os.path.join(r, f)
            out[os.path.relpath(p, d).replace("\\", "/")] = p
    return out


def cached(u, key):
    m = os.path.join(u["dir"], MANIFEST)
    if not os.path.isfile(m):
        return False, "no manifest"
    try:
        man = json.load(open(m, encoding="utf-8"))
    except ValueError:
        return False, "unreadable manifest"
    if man.get("key") != key:
        return False, "key changed"   # plan() names the inputs that differ
    outs = man.get("outputs") or {}
    if not outs:
        return False, "manifest lists no outputs"
    have = art_files(u["dir"])
    extra = sorted(set(have) - set(outs))
    if extra:
        return False, f"files not in the manifest: {extra[:3]}"
    for r, h in outs.items():
        if r not in have:
            return False, f"output missing: {r}"
        if sha_file(have[r]) != h:
            return False, f"output changed: {r}"
    return True, f"cached ({len(outs)} files, key {key[:12]})"


def diff_parts(old, new):
    """which inputs differ, for the log"""
    if not old or not new:
        return "?"
    out = []
    for k in sorted(set(old) | set(new)):
        a, b = old.get(k), new.get(k)
        if a == b:
            continue
        if isinstance(a, dict) and isinstance(b, dict):
            ch = sorted(x for x in set(a) | set(b) if a.get(x) != b.get(x))
            out.append(f"{k}[{', '.join(ch[:6])}{', ...' if len(ch) > 6 else ''}]")
        else:
            out.append(k)
    return ", ".join(out) or "?"


def plan(plan_json, result_json):
    cfg = json.load(open(plan_json, encoding="utf-8-sig"))
    cfg.setdefault("tools", {})["python"] = sys.version   # the Python that extracts and checks (this one)
    res, cache = {}, {}
    for u in cfg["units"]:
        key, parts, warns = unit_key(u, cfg, cache)
        if cfg.get("force"):
            ok, why = False, "-Force"
        else:
            m = os.path.join(u["dir"], MANIFEST)
            ok, why = cached(u, key)
            if not ok and why.startswith("key changed") and os.path.isfile(m):
                try:
                    why = "key changed: " + diff_parts(json.load(open(m, encoding="utf-8")).get("parts") or {}, parts)
                except ValueError:
                    pass
        res[u["name"]] = {"key": key, "cached": ok, "reason": why, "parts": parts, "warnings": warns}
        print(f"bake cache: {u['name']:<18} {'skip' if ok else 'BAKE'}  {why}")
        for w in warns:
            print(f"bake cache:   warning: {w}")
    with open(result_json, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, sort_keys=True)


def record(unit_dir, key_json):
    info = json.load(open(key_json, encoding="utf-8-sig"))
    outs = {r: sha_file(p) for r, p in sorted(art_files(unit_dir).items())}
    if not outs:
        sys.exit(f"bakecache: {unit_dir} has no Art files: nothing recorded")
    man = {"schema": SCHEMA, "key": info["key"], "recorded": time.strftime("%Y-%m-%d %H:%M:%S"),
           "seconds": info.get("seconds"), "parts": info["parts"], "outputs": outs}
    tmp = os.path.join(unit_dir, MANIFEST + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(man, f, indent=1, sort_keys=True)
    os.replace(tmp, os.path.join(unit_dir, MANIFEST))
    print(f"bake cache: recorded {len(outs)} outputs of {os.path.basename(unit_dir)}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "plan":
        plan(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "record":
        record(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
