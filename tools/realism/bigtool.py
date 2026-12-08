"""BIG archive tool (C&C Generals / Zero Hour 'BIGF'/'BIG4' archives).

  python bigtool.py list    <archive.big> [substring]
  python bigtool.py extract <archive.big> <outdir> <substring> [<substring> ...]   (case-insensitive name match)
  python bigtool.py pack    <out.big> <srcdir>                                     (paths relative to srcdir)
"""
import os, struct, sys


def read_index(path):
    with open(path, "rb") as f:
        magic = f.read(4)
        if magic not in (b"BIGF", b"BIG4"):
            raise ValueError(f"{path}: not a BIG archive")
        _size = struct.unpack("<I", f.read(4))[0]
        count, _first = struct.unpack(">II", f.read(8))
        out = []
        for _ in range(count):
            off, size = struct.unpack(">II", f.read(8))
            name = bytearray()
            while (c := f.read(1)) != b"\0":
                name += c
            out.append((name.decode("latin-1"), off, size))
        return out


def extract(path, outdir, subs):
    subs = [s.lower() for s in subs]
    n = 0
    with open(path, "rb") as f:
        for name, off, size in read_index(path):
            if not any(s in name.lower() for s in subs):
                continue
            f.seek(off)
            dst = os.path.join(outdir, name.replace("\\", os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as o:
                o.write(f.read(size))
            n += 1
    return n


def pack(out, srcdir):
    files = []
    for root, _, names in os.walk(srcdir):
        for nm in sorted(names):
            full = os.path.join(root, nm)
            files.append((os.path.relpath(full, srcdir).replace("/", "\\"), full))
    files.sort()
    header = 16 + sum(8 + len(n.encode("latin-1")) + 1 for n, _ in files)
    first = header
    entries, off = [], first
    for n, full in files:
        sz = os.path.getsize(full)
        entries.append((n, off, sz, full))
        off += sz
    with open(out, "wb") as o:
        o.write(b"BIGF" + struct.pack("<I", off) + struct.pack(">II", len(files), first))
        for n, eo, sz, _ in entries:
            o.write(struct.pack(">II", eo, sz) + n.encode("latin-1") + b"\0")
        for _, _, _, full in entries:
            with open(full, "rb") as i:
                o.write(i.read())
    return len(files)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "list":
        sub = sys.argv[3].lower() if len(sys.argv) > 3 else ""
        for name, off, size in read_index(sys.argv[2]):
            if sub in name.lower():
                print(f"{size:10d}  {name}")
    elif cmd == "extract":
        print(extract(sys.argv[2], sys.argv[3], sys.argv[4:]), "files")
    elif cmd == "pack":
        print(pack(sys.argv[2], sys.argv[3]), "files")
