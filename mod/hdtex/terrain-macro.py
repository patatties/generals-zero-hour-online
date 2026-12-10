# Two-scale versions of the terrain's large-scale shading textures, so their pattern no longer repeats every 31.5
# cells (the engine stretches TSNoiseUrb, the ground light map, and TSCloudMed, the cloud shadow, once over 31.5
# cells; zoomed out that is a regular grid of light and dark patches).
# Each output holds 4x4 periods of EA's texture, each bent differently by a smooth shift that repeats once over the
# whole output (the light map also times 3x3 periods of a turned copy), so the pattern repeats only every
# 4 x 31.5 = 126 cells. The engine stretches ZHOMacroNoise/ZHOMacroCloud
# over 126 cells when it finds them (TerrainTex.cpp, zhoMacroName); nothing is drawn, both layers are EA's texture.
#   python -I terrain-macro.py <out dir> <Textures.big>     (out dir: <terrain out>\HDTerrain4\Art\Textures)
import io, os, struct, sys
import numpy as np
from PIL import Image

out, big = sys.argv[1], sys.argv[2]
want = {"art\\textures\\tsnoiseurb.dds": "ZHOMacroNoise.tga", "art\\textures\\tscloudmed.dds": "ZHOMacroCloud.tga"}
src = {}
with open(big, "rb") as f:
    hdr = f.read(16)
    count, first = struct.unpack(">II", hdr[8:16])
    d = f.read(first - 16)
    p = 0
    for _ in range(count):
        off, size = struct.unpack(">II", d[p:p + 8]); p += 8
        e = d.index(b"\0", p); name = d[p:e].decode("latin-1").lower(); p = e + 1
        if name in want:
            pos = f.tell(); f.seek(off); src[name] = f.read(size); f.seek(pos)


def sample(a, n, periods, turn):
    """n x n image of `periods` x `periods` repeats of a (bilinear, wrapping); turn: use a turned and mirrored
    copy so the two layers do not line up."""
    if turn:
        a = np.rot90(a)[:, ::-1]
    h, w = a.shape[:2]
    t = (np.arange(n) + 0.5) * periods / n
    y = t * h - 0.5; x = t * w - 0.5
    y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int)
    fy = (y - y0)[:, None, None]; fx = (x - x0)[None, :, None]
    y0 %= h; x0 %= w; y1 = (y0 + 1) % h; x1 = (x0 + 1) % w
    return ((a[np.ix_(y0, x0)] * (1 - fx) + a[np.ix_(y0, x1)] * fx) * (1 - fy) +
            (a[np.ix_(y1, x0)] * (1 - fx) + a[np.ix_(y1, x1)] * fx) * fy)


def warped(a, n, periods, dx, dy):
    """n x n image of `periods` x `periods` repeats of a, each texel looked up at an offset (dx, dy), in source
    texels (bilinear, wrapping)."""
    h, w = a.shape[:2]
    t = (np.arange(n) + 0.5) * periods / n
    y = t[:, None] * h - 0.5 + dy
    x = t[None, :] * w - 0.5 + dx
    y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int)
    fy = (y - y0)[..., None]; fx = (x - x0)[..., None]
    y0 %= h; x0 %= w; y1 = (y0 + 1) % h; x1 = (x0 + 1) % w
    return ((a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy)


def smooth_field(a, n, turn):
    """A smooth field in -1..1 that repeats once over the n x n output: EA's noise, blurred, from -1 to 1."""
    from PIL import ImageFilter
    f = sample(a, n, 1, turn).mean(-1)
    big = np.tile(f, (3, 3))
    lo, hi = big.min(), big.max()
    im = Image.fromarray(((big - lo) / (hi - lo) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(n // 8))
    g = np.asarray(im, np.float64)[n:2 * n, n:2 * n]
    return (g - g.mean()) / (np.abs(g - g.mean()).max() + 1e-6)


noise = np.asarray(Image.open(io.BytesIO(src["art\\textures\\tsnoiseurb.dds"])).convert("RGB"), np.float64)
os.makedirs(out, exist_ok=True)
for key, dst in want.items():
    a = np.asarray(Image.open(io.BytesIO(src[key])).convert("RGB"), np.float64)
    n = max(1024, 4 * a.shape[0])
    # Each of the 4x4 repeats is bent differently (a smooth shift of up to a fifth of a repeat that itself
    # repeats only once over the whole texture), so no two repeats are the same picture; the texture's own
    # look (soft clouds, fine mottling) stays.
    amp = 0.2 * a.shape[0]
    img = warped(a, n, 4, amp * smooth_field(noise, n, False), amp * smooth_field(noise, n, True))
    if "noise" in key:   # the light map also gets EA's noise at a second scale (3x3, turned)
        var = sample(a, n, 3, True)
        img = img * (var / var.mean(axis=(0, 1))) ** 0.6
    img = np.clip(img * (a.mean(axis=(0, 1)) / img.mean(axis=(0, 1))), 0, 255)
    Image.fromarray((img + 0.5).astype(np.uint8)).save(os.path.join(out, dst))
    print(dst, n, "mean", round(img.mean(), 1), "was", round(a.mean(), 1))
