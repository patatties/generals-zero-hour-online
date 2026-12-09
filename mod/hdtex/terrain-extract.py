# Copies the terrain tile textures (Art\Terrain\*.tga) out of EA's BIG archives as PNG, for the HD terrain work.
# Earlier archives win (pass TerrainZH.big before ZH_Generals\Terrain.big, like the game's load order).
#   python -I terrain-extract.py <out dir> <archive.big>...
import io, os, struct, sys
from PIL import Image

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
seen = set()
for big in sys.argv[2:]:
    with open(big, "rb") as f:
        hdr = f.read(16)
        count, first = struct.unpack(">II", hdr[8:16])
        d = f.read(first - 16)
        p = n = 0
        for _ in range(count):
            off, size = struct.unpack(">II", d[p:p + 8]); p += 8
            e = d.index(b"\0", p); name = d[p:e].decode("latin-1").replace("/", "\\"); p = e + 1
            low = name.lower()
            if not low.startswith("art\\terrain\\") or not low.endswith((".tga", ".dds")):
                continue
            leaf = os.path.splitext(os.path.basename(low))[0]
            if leaf in seen:
                continue
            seen.add(leaf)
            f.seek(off)
            Image.open(io.BytesIO(f.read(size))).save(os.path.join(out, leaf + ".png"))
            n += 1
    print(f"{os.path.basename(big)}: {n} terrain textures")
