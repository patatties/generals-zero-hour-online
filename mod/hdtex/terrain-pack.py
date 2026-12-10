# Writes the recreated terrain tiles (terrain-hd.py output, PNG at 2x) as the files the engine reads:
# <out>\HDTerrain\Art\Terrain\<name>.tga.zl, uncompressed TGA in the bit depth and row order of EA's own file, ZL9
# packed (the engine's CompressionManager format, like HdTex.cs WriteZl). mod\pack.ps1 adds that folder to
# zh-content-hdtex.pak; ZhoPak.cpp serves it under EA's name and the terrain is drawn at 128 texels a cell.
#   python -I terrain-pack.py <hd png dir> <out dir> <archive.big>...   (the archives for EA's headers and alpha)
import io, os, struct, sys, zlib
from PIL import Image

hd, out = sys.argv[1], sys.argv[2]
dst_dir = os.path.join(out, "HDTerrain", "Art", "Terrain")
os.makedirs(dst_dir, exist_ok=True)

ea = {}   # leaf -> (exact name in the archive, raw bytes); first archive wins, like the game
for big in sys.argv[3:]:
    with open(big, "rb") as f:
        hdr = f.read(16)
        count, first = struct.unpack(">II", hdr[8:16])
        d = f.read(first - 16)
        p = 0
        for _ in range(count):
            off, size = struct.unpack(">II", d[p:p + 8]); p += 8
            e = d.index(b"\0", p); name = d[p:e].decode("latin-1").replace("/", "\\"); p = e + 1
            low = name.lower()
            if low.startswith("art\\terrain\\") and low.endswith(".tga"):
                leaf = os.path.splitext(os.path.basename(low))[0]
                if leaf not in ea:
                    pos = f.tell(); f.seek(off); ea[leaf] = (os.path.basename(name), f.read(size)); f.seek(pos)

n = 0
for f in sorted(os.listdir(hd)):
    leaf, ext = os.path.splitext(f)
    if ext.lower() != ".png" or leaf.lower() not in ea:
        continue
    fname, raw = ea[leaf.lower()]
    bpp, desc = raw[16], raw[17]
    orig = Image.open(io.BytesIO(raw))
    img = Image.open(os.path.join(hd, f)).convert("RGB")
    w, h = img.size
    if orig.size[0] * 2 != w or orig.size[1] * 2 != h:
        print(f"skip {leaf}: {img.size} is not 2x {orig.size}"); continue
    if bpp == 32:
        a = orig.convert("RGBA").getchannel("A").resize((w, h), Image.BILINEAR)
        img = Image.merge("RGBA", (*img.split(), a))
    rows = img.tobytes("raw", "BGRA" if bpp == 32 else "BGR")
    stride = w * (bpp // 8)
    top_down = bool(desc & 0x20)
    if not top_down:   # EA's file is bottom-up: write the rows in that order
        rows = b"".join(rows[y * stride:(y + 1) * stride] for y in range(h - 1, -1, -1))
    tga = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, bpp, desc & 0x2F) + rows
    with open(os.path.join(dst_dir, fname + ".zl"), "wb") as o:
        o.write(b"ZL9\0" + struct.pack("<I", len(tga)) + zlib.compress(tga, 9))
    n += 1
print(f"{n} HD terrain tiles -> {dst_dir}")
