"""Texture of a realism soldier, in the style of Zero Hour's own infantry (numpy only, no Blender).

What EA's infantry textures are (zhca_airanger, zhca_niconscrpt, zhca_nithunter, ... 64 x 64, 32-bit TGA, measured):
  * hand-painted light: every part goes from a light top to a dark underside (luminance quartiles about 0.15 / 0.25 /
    0.42: darker than the vehicles), strong saturated colours, little noise;
  * team colour through the alpha channel of a 'ZHCA' texture: the engine mixes colour = a * team + (1 - a) * paint
    with a = 1 - alpha (W3DAssetManager::Recolor_Texture, remapAlphaTexture32Bit), once per team, on the CPU, so the
    texture must stay uncompressed 32-bit. EA's masks are binary (alpha 0 or 255) in big patches: the Ranger's vest
    and chest, the Red Guard's helmet and a sleeve stripe, the Tank hunter's helmet and trousers, about 6-25 % of the
    texture;
  * faces are a few pixels: eyes, brows and mouth as dark dabs.

Ours: 256 x 256 (4 x EA's), baked light (sun, AO) on our own geometry, the uniform's real camouflage pattern drawn
in model space (no seams), team colour as a soft mask (a = 0.55 in shadow up to 0.97 in the light: the shading
survives the tint), the face painted from the head's position.
"""
import numpy as np

from abrams_paint import _vnoise
from soldier import (MAT_SKIN, MAT_UNIFORM, MAT_TEAM, MAT_GEAR, MAT_BLACK, MAT_METAL, MAT_BOOT, MAT_HELMET,  # noqa: F401
                     MAT_GLOVE, MAT_GLASS, MAT_HAIR, MAT_STRAP, MAT_TEAM2, MAT_SOLE, MAT_PAD, MAT_FURN, MAT_OPTIC,
                     MAT_EYES, MAT_FLAG, MAT_POLE, MAT_CLOTH, MAT_LIGHT, MAT_WARHEAD, MAT_TUBE, NMAT)

LUM = np.array([0.299, 0.587, 0.114], np.float32)
TEAM_MATS = (MAT_TEAM, MAT_TEAM2)


# ------------------------------------------------------------------------------------------- camouflage patterns
def _mix(layers, base):
    """layers: [(mask 0..1, rgb)] painted over base in order."""
    col = np.broadcast_to(np.asarray(base, np.float32), base_shape(layers, base)).copy()
    for m, rgb in layers:
        col = col * (1 - m[..., None]) + np.asarray(rgb, np.float32) * m[..., None]
    return col


def base_shape(layers, base):
    return layers[0][0].shape + (3,)


def _blot(x, y, z, scale, thr, seed, soft=0.04):
    n = _vnoise(x, y, z, scale, octaves=3, seed=seed)
    return np.clip((n - thr) / soft, 0, 1)


def camo_ocp(P):
    """OCP (Scorpion W2, the US Army's Operational Camouflage Pattern): tan base with soft olive, brown and dark
    brown shapes and a few cream flecks. P: metres (x, y, z)."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2] * 0.8
    layers = [
        (_blot(x, y, z, 7.0, 0.52, 11), (0.53, 0.52, 0.37)),    # olive
        (_blot(x, y, z, 9.0, 0.60, 23), (0.42, 0.33, 0.22)),    # brown
        (_blot(x, y, z, 12.0, 0.66, 37), (0.27, 0.22, 0.15)),   # dark brown
        (_blot(x, y, z, 16.0, 0.70, 41), (0.80, 0.74, 0.60)),   # cream
    ]
    return _mix(layers, (0.72, 0.65, 0.50))


def camo_type07(P, block=0.035):
    """PLA Type 07 woodland digital (the Army's pattern; the Type 19 keeps its look): square pixels of dark green,
    brown, light green and black over a mid green. block: pixel size in metres (bigger than real, so it reads)."""
    q = np.floor(P / block) * block + block / 2
    x, y, z = q[..., 0], q[..., 1], q[..., 2]
    layers = [
        (_blot(x, y, z, 6.0, 0.50, 5, soft=0.001), (0.25, 0.32, 0.19)),
        (_blot(x, y, z, 8.0, 0.58, 17, soft=0.001), (0.38, 0.31, 0.21)),
        (_blot(x, y, z, 10.0, 0.62, 29, soft=0.001), (0.56, 0.58, 0.40)),
        (_blot(x, y, z, 12.0, 0.70, 31, soft=0.001), (0.12, 0.13, 0.10)),
    ]
    return _mix(layers, (0.40, 0.46, 0.30))


def camo_m81(P):
    """US woodland (older kit, special forces' gear)."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2] * 0.7
    layers = [
        (_blot(x, y, z, 5.0, 0.50, 3), (0.32, 0.38, 0.22)),
        (_blot(x, y, z, 6.5, 0.58, 13), (0.40, 0.30, 0.20)),
        (_blot(x, y, z, 9.0, 0.66, 19), (0.10, 0.10, 0.08)),
    ]
    return _mix(layers, (0.62, 0.58, 0.42))


def camo_dcu(P):
    """DCU (the US three-colour desert pattern, 2003): a light khaki base with large pale tan and soft brown
    shapes."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2] * 0.75
    layers = [
        (_blot(x, y, z, 4.5, 0.48, 51, soft=0.03), (0.78, 0.69, 0.53)),     # pale tan
        (_blot(x, y, z, 5.5, 0.60, 63, soft=0.03), (0.50, 0.40, 0.29)),     # brown
    ]
    return _mix(layers, (0.69, 0.62, 0.47))


def camo_type99(P):
    """PLA Type 99 woodland (the Army's pattern around 2003): a light green ground with dark green, brown and a
    little black in soft woodland shapes."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2] * 0.7
    layers = [
        (_blot(x, y, z, 5.0, 0.48, 71), (0.27, 0.34, 0.20)),
        (_blot(x, y, z, 6.5, 0.58, 83), (0.42, 0.32, 0.21)),
        (_blot(x, y, z, 9.0, 0.68, 97), (0.12, 0.12, 0.10)),
    ]
    return _mix(layers, (0.52, 0.56, 0.38))


CAMO = {"ocp": camo_ocp, "type07": camo_type07, "m81": camo_m81, "dcu": camo_dcu, "type99": camo_type99}


# ------------------------------------------------------------------------------------------- paint
SUN = (0.35, 0.25, 0.90)     # rmlib.bake's default sun_dir


def paint(maps, palette, geo):
    """maps: the rmlib bakes (top row first); palette: {mat: dict(col=(r,g,b) | camo='ocp', team=bool, gloss=0..1)};
    geo: dict(S (units per metre), head_c (model space), H (head scale)). Returns RGBA float (top row first)."""
    cov = maps["coverage"][..., 0] > 0.5
    mat = np.clip(np.rint(maps["ids"][..., 1] * 64), 0, NMAT - 1).astype(int)
    pos = maps["pos"]
    P = pos / geo["S"]
    n = maps["nrm"] * 2 - 1
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    light = np.clip(maps["light"][..., 0], 0, 1)
    ao = np.clip(maps["ao"][..., 0], 0, 1)
    aos = np.clip(maps["aoshort"][..., 0], 0, 1)
    edge = np.clip(maps["mask"][..., 1], 0, 1)
    h, w = cov.shape

    base = np.zeros((h, w, 3), np.float32)
    gloss = np.zeros((h, w), np.float32)
    team = np.zeros((h, w), bool)
    for k, spec in palette.items():
        sel = mat == k
        if not sel.any():
            continue
        if "camo" in spec:
            base[sel] = CAMO[spec["camo"]](P)[sel]
        else:
            base[sel] = spec.get("col", (0.5, 0.5, 0.5))
        if spec.get("tint"):     # a slight random variation (worn fabric)
            v = _vnoise(P[..., 0], P[..., 1], P[..., 2], 18.0, 2, seed=k)[sel]
            base[sel] *= (1 - spec["tint"] / 2 + spec["tint"] * v)[:, None]
        gloss[sel] = spec.get("gloss", 0.0)
        team[sel] = spec["teamfn"](P)[sel] if "teamfn" in spec else bool(spec.get("team"))   # teamfn: team colour in places (bands)
    if "base_over" in geo:          # per-texel base colour and team flag from elsewhere (infantry_hdb: EA's paint)
        sel = geo["over_sel"]
        base[sel] = geo["base_over"][sel]
        team[sel] = geo["team_over"][sel]
    unknown = cov & ~np.isin(mat, list(palette))
    base[unknown] = (1.0, 0.0, 1.0)

    # the Generals light: sun with cast shadows, ambient occlusion, a top-down value split, lit edges
    # A standing figure is mostly vertical faces: direct sun alone leaves half of it black. EA paints a soft
    # top-down light, so wrap the sun (half-Lambert) and keep its cast shadows only as a partial darkening.
    L = np.asarray(SUN, np.float32) / np.linalg.norm(SUN)
    wrap = np.clip(0.5 + 0.5 * (n @ L), 0, 1) ** 1.3
    soft = 0.55 * wrap + 0.45 * light
    shade = (0.36 + 0.80 * soft) * (0.58 + 0.42 * ao) * (0.76 + 0.24 * aos)
    shade *= 1.0 + 0.16 * np.clip(n[..., 2], -1, 1)
    # skin keeps more of its own value (EA's faces read under the helmet): lift it towards an even light
    lift = np.zeros((h, w), np.float32)
    for k, spec in palette.items():
        if spec.get("lift"):
            lift[mat == k] = spec["lift"]
    shade = shade * (1 - lift) + np.maximum(shade, 0.95) * lift
    hi = edge * np.clip(light * 1.4 - 0.3, 0, 1) * 0.22
    col = base * shade[..., None] + hi[..., None] * (0.6 + 0.4 * base)
    col += (gloss * np.clip(light - 0.55, 0, 1) * 1.2)[..., None]

    # the face: eyes, brows, mouth from the head's position (front-facing skin only)
    if "head_c" in geo:
        H = geo["H"]
        hc = np.asarray(geo["head_c"], np.float32)
        d = (pos - hc) / H                         # head units: ~0.1 = 10 cm on a real head
        face = (mat == MAT_SKIN) & (n[..., 0] > 0.35) & (np.abs(d[..., 1]) < 0.09) & (d[..., 2] > -0.13) & (d[..., 2] < 0.08)
        for s in (1, -1):
            ey = np.hypot((d[..., 1] - s * 0.035) / 0.016, (d[..., 2] - 0.018) / 0.009)
            col[face & (ey < 1)] *= 0.18
            br = np.hypot((d[..., 1] - s * 0.036) / 0.026, (d[..., 2] - 0.040) / 0.007)
            col[face & (br < 1)] *= 0.35
        mo = np.hypot(d[..., 1] / 0.030, (d[..., 2] + 0.058) / 0.006)
        col[face & (mo < 1)] *= 0.45
        # stubble / shadow under the chin side
        jaw = (mat == MAT_SKIN) & (d[..., 2] < -0.05) & (d[..., 2] > -0.16) & (np.abs(d[..., 1]) < 0.08)
        col[jaw] *= geo.get("stubble", 0.9)

    # saturation and contrast towards EA's punchy palette
    lum = (col @ LUM)[..., None]
    col = lum + (col - lum) * 1.18
    col = np.clip(col, 0, 1) ** 1.05

    # team colour. The engine does not blend it in: it hue-shifts the texel (W3DAssetManager.cpp, DO_HUE_SHIFT): the
    # team's hue, saturation = texel's x team's, the texel's own value. So the team parts are painted as EA does,
    # a saturated red whose value carries the light; any alpha below 255 switches the shift on.
    alpha = np.ones((h, w), np.float32)
    if team.any():
        s = np.clip(shade / 1.15, 0, 1)
        v = np.clip(0.30 + 0.62 * s + hi, 0, 1)
        sat = 0.80
        col[team] = (v[team][:, None] * np.array([1.0, 1 - sat, 1 - sat], np.float32))
        alpha[team] = 0.1
    col[~cov] = col[cov].mean(0) if cov.any() else 0.5
    out = np.concatenate([col, alpha[..., None]], -1).astype(np.float32)
    return dilate(out, cov)


def dilate(img, cov, steps=12):
    """Spread every island's edge texels outwards into the empty atlas around it, so the downsampled texture and
    the game's filtering at island edges read the island's own colour (and team flag), not the fill."""
    img = img.copy()
    done = cov.copy()
    for _ in range(steps):
        acc = np.zeros(img.shape, np.float32)
        n = np.zeros(cov.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(done, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * sh[..., None]
            n += sh
        grow = ~done & (n > 0)
        if not grow.any():
            break
        img[grow] = acc[grow] / n[grow][:, None]
        done |= grow
    a = img[..., 3]
    a[~cov] = np.where(a[~cov] < 0.99, 0.1, 1.0)       # keep the team flag binary
    return img


def downsample(img, k):
    h, w, c = img.shape
    return img.reshape(h // k, k, w // k, k, c).mean((1, 3))


def write_tga(path, rgba):
    """32-bit uncompressed TGA, bottom-left origin (as EA's infantry textures); rgba float, top row first."""
    h, w = rgba.shape[:2]
    a = np.clip(np.rint(rgba * 255), 0, 255).astype(np.uint8)[::-1]
    bgra = a[..., [2, 1, 0, 3]]
    head = bytes([0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, w & 255, w >> 8, h & 255, h >> 8, 32, 8])
    with open(path, "wb") as f:
        f.write(head)
        f.write(bgra.tobytes())


def team_preview(rgba, team_rgb):
    """What the engine makes of the texture for one team colour (for the preview sheets)."""
    return house_colour(rgba, team_rgb)


def house_colour(rgba, team_rgb):
    """The engine's ZHCA house colour (W3DAssetManager.cpp, DO_HUE_SHIFT): every texel with alpha below 255 takes
    the team's hue, its saturation times the team's, and keeps its own value. rgba: float 0..1 (sRGB values)."""
    rgba = np.asarray(rgba, np.float32)
    rgb = rgba[..., :3].copy()
    sel = rgba[..., 3] < 254.5 / 255
    t = np.asarray(team_rgb, np.float32)
    tmax, tmin = t.max(), t.min()
    th = _hue(t[None])[0]
    ts = (tmax - tmin) / tmax if tmax > 0 else 0.0
    p = rgb[sel]
    v = p.max(-1)
    s = np.where(v > 0, (v - p.min(-1)) / np.maximum(v, 1e-6), 0) * ts
    h6 = th * 6.0
    i = np.floor(h6) % 6
    f = h6 - np.floor(h6)
    pp, q, tt = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    out = np.stack([np.choose(i.astype(int) * np.ones_like(v, int), c) for c in
                    ((v, q, pp, pp, tt, v), (tt, v, v, q, pp, pp), (pp, pp, tt, v, v, q))], -1)
    rgb[sel] = out
    return rgb


def _hue(c):
    mx, mn = c.max(-1), c.min(-1)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    return np.where(mx - mn > 1e-6, h, 0.0)
