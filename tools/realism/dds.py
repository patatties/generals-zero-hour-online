"""DXT1 (BC1) DDS writer with a full mip chain, numpy only (runs in Blender's Python).

Endpoints per 4x4 block: the colour bounding box along the block's dominant diagonal, inset by 1/16
(the stb_dxt / "real-time DXT" method), then every pixel takes the nearest of the 4 palette colours.
Good enough for noisy, painted unit textures; no alpha (opaque textures only).
"""
import struct
import numpy as np


def _to565(c):
    c = np.clip(np.rint(c * [31, 63, 31]), 0, [31, 63, 31]).astype(np.uint32)
    return (c[..., 0] << 11) | (c[..., 1] << 5) | c[..., 2]


def _from565(v):
    return np.stack([(v >> 11) & 31, (v >> 5) & 63, v & 31], -1).astype(np.float32) / [31, 63, 31]


def encode_dxt1(img):
    """img: HxWx3 float 0..1 (H, W multiples of 4, or padded). Returns bytes."""
    h, w = img.shape[:2]
    ph, pw = (h + 3) // 4 * 4, (w + 3) // 4 * 4
    if (ph, pw) != (h, w):
        img = np.pad(img, ((0, ph - h), (0, pw - w), (0, 0)), mode="edge")
    b = img.reshape(ph // 4, 4, pw // 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3).astype(np.float32)
    lo, hi = b.min(1), b.max(1)
    # pick the diagonal of the bounding box that follows the colour covariance
    mean = b.mean(1, keepdims=True)
    d = b - mean
    cov_rg = (d[..., 0] * d[..., 1]).sum(1)
    cov_bg = (d[..., 2] * d[..., 1]).sum(1)
    swap_r = cov_rg < 0
    swap_b = cov_bg < 0
    lo2, hi2 = lo.copy(), hi.copy()
    lo2[swap_r, 0], hi2[swap_r, 0] = hi[swap_r, 0], lo[swap_r, 0]
    lo2[swap_b, 2], hi2[swap_b, 2] = hi[swap_b, 2], lo[swap_b, 2]
    inset = (hi2 - lo2) / 16.0
    c0 = _to565(hi2 - inset)
    c1 = _to565(lo2 + inset)
    # 4-colour mode needs c0 > c1
    sw = c0 < c1
    c0[sw], c1[sw] = c1[sw], c0[sw]
    eq = c0 == c1
    f0, f1 = _from565(c0), _from565(c1)
    pal = np.stack([f0, f1, (2 * f0 + f1) / 3, (f0 + 2 * f1) / 3], 1)          # N x 4 x 3
    dist = ((b[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1)               # N x 16 x 4
    idx = dist.argmin(-1).astype(np.uint32)
    idx[eq] = 0
    bits = (idx << (2 * np.arange(16, dtype=np.uint32))).sum(1).astype(np.uint32)
    out = np.zeros((len(b), 2), np.uint32)
    out[:, 0] = c0 | (c1 << 16)
    out[:, 1] = bits
    return out.astype("<u4").tobytes()


def save_dxt1(path, img):
    """img: HxWx3 float 0..1, top row first, power-of-two size. Writes a DDS with all mip levels."""
    img = np.asarray(img, np.float32)[..., :3]
    h, w = img.shape[:2]
    levels = []
    cur = img
    while True:
        levels.append(encode_dxt1(cur))
        ch, cw = cur.shape[:2]
        if ch == 1 and cw == 1:
            break
        nh, nw = max(1, ch // 2), max(1, cw // 2)
        cur = cur[:nh * 2 if ch > 1 else 1, :nw * 2 if cw > 1 else 1]
        cur = cur.reshape(nh, ch // nh, nw, cw // nw, 3).mean((1, 3))
    hdr = struct.pack("<4s7I44x", b"DDS ", 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000, h, w,
                      len(levels[0]), 0, len(levels))
    pf = struct.pack("<2I4s5I", 32, 0x4, b"DXT1", 0, 0, 0, 0, 0)
    caps = struct.pack("<4I4x", 0x1000 | 0x400000 | 0x8, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(hdr + pf + caps + b"".join(levels))


def load_dxt1(path):
    """Decodes the top level of a DXT1 DDS (for checks/previews). Returns HxWx3 float."""
    d = open(path, "rb").read()
    h, w = struct.unpack_from("<II", d, 12)
    blocks = np.frombuffer(d, "<u4", (h // 4) * (w // 4) * 2, 128).reshape(-1, 2)
    c0, c1 = blocks[:, 0] & 0xFFFF, blocks[:, 0] >> 16
    f0, f1 = _from565(c0), _from565(c1)
    pal = np.stack([f0, f1, (2 * f0 + f1) / 3, (f0 + 2 * f1) / 3], 1)
    idx = (blocks[:, 1:2] >> (2 * np.arange(16, dtype=np.uint32))) & 3
    px = np.take_along_axis(pal, idx[..., None].astype(np.int64), 1)
    return px.reshape(h // 4, w // 4, 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(h, w, 3)



def encode_dxt5(img):
    """img: HxWx4 float 0..1 (H, W multiples of 4). Returns bytes: per 4x4 block the interpolated alpha block (8-value
    mode: the block's max and min, 3-bit indices) and the colour block as DXT1's."""
    h, w = img.shape[:2]
    col = np.frombuffer(encode_dxt1(img[..., :3]), "<u4").reshape(-1, 2)
    a = img[..., 3].reshape(h // 4, 4, w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
    a = np.clip(np.rint(a * 255), 0, 255).astype(np.int32)
    a0, a1 = a.max(1), a.min(1)
    eq = a0 == a1
    a0 = np.where(eq & (a0 < 255), a0 + 1, a0)
    a1 = np.where(eq & (a0 == a1), a1 - 1, a1)
    k = np.arange(8)
    w0 = np.array([7, 0, 6, 5, 4, 3, 2, 1]) / 7.0
    pal = a0[:, None] * w0[None, :] + a1[:, None] * (1 - w0[None, :])            # N x 8
    idx = np.abs(a[:, :, None] - pal[:, None, :]).argmin(-1).astype(np.uint64)  # N x 16
    bits = (idx << (3 * np.arange(16, dtype=np.uint64))).sum(1).astype(np.uint64)
    out = np.zeros((len(a), 16), np.uint8)
    out[:, 0] = a0
    out[:, 1] = a1
    for b in range(6):
        out[:, 2 + b] = (bits >> np.uint64(8 * b)) & np.uint64(255)
    out[:, 8:] = col.astype("<u4").view(np.uint8).reshape(-1, 8)
    return out.tobytes()


def save_dxt5(path, img):
    """img: HxWx4 float 0..1 (RGBA), top row first, power-of-two size (at least 4x4). Writes a DXT5 DDS with all mip
    levels down to 4x4 (the engine's DDS loader reads only DXT1-5)."""
    img = np.asarray(img, np.float32)
    h, w = img.shape[:2]
    levels = []
    cur = img
    while True:
        levels.append(encode_dxt5(cur))
        ch, cw = cur.shape[:2]
        if ch <= 4 or cw <= 4:
            break
        cur = cur.reshape(ch // 2, 2, cw // 2, 2, 4).mean((1, 3))
    hdr = struct.pack("<4s7I44x", b"DDS ", 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000, h, w,
                      len(levels[0]), 0, len(levels))
    pf = struct.pack("<2I4s5I", 32, 0x4, b"DXT5", 0, 0, 0, 0, 0)
    caps = struct.pack("<4I4x", 0x1000 | 0x400000 | 0x8, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(hdr + pf + caps + b"".join(levels))
