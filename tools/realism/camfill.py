"""Hole filling for the cameos (pure numpy, no Blender): rebuilds the part of EA's picture the old unit covered.

fill(img, hole) -> img with the hole rebuilt from the picture around it:
  1. a smooth base: a pull-push pyramid (the known pixels, the coarse levels filling the fine ones' holes), then
     relaxed (Laplace) so it continues the colours and gradients around the hole without blobs; a smooth sky or a
     gradient is rebuilt this way, nearly analytically;
  2. texture: exemplar inpainting (Criminisi et al. 2004, "Region filling and object removal by exemplar-based image
     inpainting"): patch by patch from the hole's edge inwards, the patches with the most known pixels and the
     strongest edges first, each copied from the best matching fully known patch nearby (sum of squared differences
     over its known pixels), so grass, dust, clouds and horizon lines go on through the hole;
  3. the copied texture keeps its detail but takes the base's low frequencies (its local mean), so no patch brings a
     brighter or darker block along: no steps, no seams.
Works on H x W x 3 float images (0..1) and an H x W bool hole; the hole may touch the picture's edges.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def _resize(a, w, h):
    H, W = a.shape[:2]
    ys = np.clip((np.arange(h) + 0.5) * H / h - 0.5, 0, H - 1)
    xs = np.clip((np.arange(w) + 0.5) * W / w - 0.5, 0, W - 1)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    y1, x1 = np.minimum(y0 + 1, H - 1), np.minimum(x0 + 1, W - 1)
    fy, fx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
    return a[y0][:, x0] * (1 - fy) * (1 - fx) + a[y0][:, x1] * (1 - fy) * fx + a[y1][:, x0] * fy * (1 - fx) + a[y1][:, x1] * fy * fx


def pull_push(img, hole):
    """The hole filled from an image pyramid of the known pixels (smooth, the coarse levels filling the fine ones)."""
    c, w = img * (~hole)[:, :, None], (~hole).astype(np.float32)
    levels = []
    while True:
        levels.append((c, w))
        h_, w_ = w.shape
        if min(h_, w_) <= 2:
            break
        ph, pw = h_ % 2, w_ % 2
        c2 = np.pad(c, ((0, ph), (0, pw), (0, 0)), mode="edge")
        w2 = np.pad(w, ((0, ph), (0, pw)), mode="edge")
        c = c2.reshape(c2.shape[0] // 2, 2, c2.shape[1] // 2, 2, img.shape[2]).sum(axis=(1, 3))
        w = w2.reshape(w2.shape[0] // 2, 2, w2.shape[1] // 2, 2).sum(axis=(1, 3))
    c, w = levels[-1]
    v = c / np.maximum(w, 1e-6)[:, :, None]
    for c, w in reversed(levels[:-1]):
        up = _resize(v, w.shape[1], w.shape[0])
        a = np.clip(w, 0, 1)[:, :, None]
        v = a * (c / np.maximum(w, 1e-6)[:, :, None]) + (1 - a) * up
    return np.where(hole[:, :, None], v, img)


def relax(img, hole, iters=300):
    """Laplace smoothing inside the hole (the known pixels fixed): a membrane through the hole's edge, which continues
    gradients (a sky, a haze) instead of making blobs."""
    v = img.copy()
    for _ in range(iters):
        p = np.pad(v, ((1, 1), (1, 1), (0, 0)), mode="edge")
        avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) * 0.25
        v = np.where(hole[:, :, None], avg, img)
    return v


def blur(a, r):
    """Box blur of radius r, three times (about a Gaussian), edges repeated."""
    n = 2 * r + 1
    for _ in range(3):
        p = np.pad(a, ((r + 1, r), (0, 0)) + ((0, 0),) * (a.ndim - 2), mode="edge")
        cs = np.cumsum(p, axis=0)
        a = (cs[n:] - cs[:-n]) / n
        p = np.pad(a, ((0, 0), (r + 1, r)) + ((0, 0),) * (a.ndim - 2), mode="edge")
        cs = np.cumsum(p, axis=1)
        a = (cs[:, n:] - cs[:, :-n]) / n
    return a


def _dilate1(m):
    p = np.pad(m, 1)
    return m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]


def exemplar(img, hole, base, p=4, win=40, seed=1, margin=3):
    """Criminisi exemplar inpainting; base (the smooth fill) guides the first matches where few pixels are known."""
    H, W, C = img.shape
    k = 2 * p + 1
    out = np.where(hole[:, :, None], base, img).astype(np.float32)
    todo = hole.copy()
    conf = (~hole).astype(np.float32)
    pad = lambda a, v: np.pad(a, ((p, p), (p, p)) + ((0, 0),) * (a.ndim - 2), mode="constant", constant_values=v)
    near = hole
    for _ in range(margin):
        near = _dilate1(near)
    known0 = pad(~near, False)
    # source patches: wholly known in EA's picture, inside it and clear of the hole's rim (the old unit's soft edge)
    src = sliding_window_view(known0, (k, k)).all(axis=(2, 3))
    if not src.any():
        return out
    L = out.mean(axis=2)
    gy, gx = np.gradient(np.where(hole, base.mean(axis=2), L))
    grad = np.hypot(gx, gy)
    rng = np.random.default_rng(seed)
    oy, ox = [g.ravel() for g in np.mgrid[0:k, 0:k]]
    gmax = grad.max() + 1e-6
    guard = 0
    while todo.any() and guard < H * W:
        guard += 1
        front = todo & _dilate1(~todo)
        fy, fx = np.nonzero(front)
        iy, ix = fy[:, None] + oy[None], fx[:, None] + ox[None]       # the front's patches (padded coordinates)
        cpf = pad(conf, 0.0)[iy, ix].mean(axis=1)
        gpf = pad(grad * (~todo), 0.0)[iy, ix].max(axis=1)
        pri = cpf * (0.05 + gpf / gmax) + rng.random(len(fy)) * 1e-6
        i = int(np.argmax(pri))
        y, x = fy[i], fx[i]
        P = pad(out, 0.0)
        T = P[y:y + k, x:x + k]
        M = pad(~todo, False)[y:y + k, x:x + k]
        # known pixels count fully; the still-unknown ones weakly, through the smooth base (its colour is right)
        wgt = np.where(M, 1.0, 0.15)[:, :, None]
        y0, y1 = max(0, y - win), min(H, y + win + 1)
        x0, x1 = max(0, x - win), min(W, x + win + 1)
        cand = sliding_window_view(P[y0:y1 + 2 * p, x0:x1 + 2 * p], (k, k), axis=(0, 1))   # (h, w, C, k, k)
        ok = src[y0:y1, x0:x1]
        if not ok.any():
            ok = src
            cand = sliding_window_view(P, (k, k), axis=(0, 1))
            y0, x0 = 0, 0
        d = (((cand - T.transpose(2, 0, 1)[None, None]) ** 2) * wgt.transpose(2, 0, 1)[None, None]).sum(axis=(2, 3, 4))
        dy, dx = np.mgrid[y0:y0 + d.shape[0], x0:x0 + d.shape[1]]
        d = d + 1e-4 * ((dy - y) ** 2 + (dx - x) ** 2) / (win * win)     # nearer wins a tie
        d[~ok] = np.inf
        j = np.unravel_index(int(np.argmin(d)), d.shape)
        S = cand[j].transpose(1, 2, 0)
        fill = (~M) & pad(todo, False)[y:y + k, x:x + k]
        Ty, Tx = np.nonzero(fill)
        out[y + Ty - p, x + Tx - p] = S[Ty, Tx]
        todo[y + Ty - p, x + Tx - p] = False
        conf[y + Ty - p, x + Tx - p] = cpf[i]
    return out


def grain(img, hole, r, seed=7):
    """Film grain for the hole: noise with the picture's own grain size and colour spread, as strong at each place as
    the picture around it is detailed (none in a clear sky, some in dust and grass)."""
    H, W, C = img.shape
    hp = img - blur(img, r)
    known = ~hole
    e_known = np.sqrt(blur(hp ** 2, 1).mean(axis=2, keepdims=True))
    far = hole
    for _ in range(3 * r):                      # not the hole's rim: the old unit's outline is no grain
        far = _dilate1(far)
    e_hole = np.minimum(pull_push(np.where(far[:, :, None], 0, e_known), far), float(np.median(e_known[~far])) * 2.0)
    rng = np.random.default_rng(seed)
    n = _resize(rng.standard_normal((H // 2, W // 2, 1)).astype(np.float32), W, H)   # EA's grain: a game pixel
    n = n - blur(n, r)
    n /= np.sqrt(blur(n ** 2, r)) + 1e-6
    # the colour of the grain: the known high-pass's average direction in colour (lightness mostly)
    cov = hp[known].reshape(-1, C)
    u, sv, vt = np.linalg.svd(cov - cov.mean(axis=0), full_matrices=False)
    d = vt[0] * np.sign(vt[0].sum())
    return 0.3 * n * e_hole * d[None, None, :] * np.sqrt(C)


def sky_fit(img, hole, sky):
    """A smooth sky (hole pixels above row sky): a quadratic in x, y fitted per channel to the known sky pixels, the
    ones near the hole weighing most, so the sky's gradient comes back exactly, not smeared."""
    H, W = hole.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn, yn = xx / W - 0.5, yy / H - 0.5
    A = np.stack([np.ones_like(xn), xn, yn, xn * xn, xn * yn, yn * yn], axis=-1)
    region = yy < sky
    known = region & ~hole
    if known.sum() < 30:
        return None
    near = blur(hole[:, :, None].astype(np.float32), max(4, W // 16))[:, :, 0]
    w = (near + 0.05)[known]
    coef = np.linalg.lstsq(A[known] * w[:, None], img[known] * w[:, None], rcond=None)[0]
    return A @ coef


def fill(img, hole, p=None, detail_radius=None, margin=4, texture=0.35, rim=2, sky=None):
    """The hole rebuilt: the low frequencies from the smooth membrane (relaxed pull-push: continues the colours and
    gradients around the hole), the detail from exemplar inpainting (patches of the picture nearby, Criminisi) at
    weight texture and film grain matched to the picture around it for the rest. sky: a row (pixels from the top);
    the hole above it is a smooth sky, rebuilt from a quadratic fit of the sky around it (sky_fit), with its grain.
    p: patch radius (default from the size: 4 at 240 x 192, 2 at 120 x 96)."""
    if not hole.any():
        return img
    H, W = hole.shape
    p = p or max(2, int(round(W / 60)))
    r = detail_radius or max(2, int(round(W / 60)))
    for _ in range(rim):                        # the old unit's soft outline goes too
        hole = _dilate1(hole)
    skyfill = None
    if sky is not None and sky > 0:
        fit = sky_fit(img, hole, sky)
        if fit is not None:
            skyfill = hole & (np.mgrid[0:H, 0:W][0] < sky)
            img = np.where(skyfill[:, :, None], np.clip(fit, 0, 1), img)
            hole = hole & ~skyfill              # the rest of the hole continues from the rebuilt sky
    if hole.any():
        base = relax(pull_push(img, hole), hole, iters=int(2.5 * max(H, W)))
        out = base + (1 - texture) * grain(img, hole, r)
        if texture > 0:
            # the exemplar search at half size: EA's pictures are 2x upscales of the game's (no detail is lost)
            h2, w2 = H // 2, W // 2
            half = lambda a: a[:h2 * 2, :w2 * 2].reshape(h2, 2, w2, 2, -1).mean(axis=(1, 3))
            hole2 = half(hole[:, :, None].astype(np.float32))[:, :, 0] > 0.01
            t2 = exemplar(half(img), hole2, half(base), p=max(2, p // 2), win=max(12, w2 // 5), margin=margin)
            tex = np.where(hole[:, :, None], _resize(t2, W, H), img)
            detail = blur(tex, 1) - blur(tex, r)
            out = out + texture * detail
        img = np.where(hole[:, :, None], np.clip(out, 0, 1), img)
    if skyfill is not None:
        g = grain(img, skyfill, r)
        img = np.where(skyfill[:, :, None], np.clip(img + 0.6 * g, 0, 1), img)
    return img
