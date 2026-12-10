# Rebuilds a seamless 4x4-tile terrain texture (the HD set's 1024 px files, EA's 256 px) as a set of 16 Wang tiles,
# so the engine can pick a tile per 2x2-cell block from a hash of its edges instead of repeating the same 4x4 block
# over the whole map (Peter: "the repetition in the texture is obvious and breaks the illusion").
#
# Every tile edge gets one of two edge "colours" per axis. Tile (c, r) has left/right colours (A[c], A[c+1]) and
# low/high colours (A[r], A[r+1]) with A = 0,0,1,1 (cyclic): all 16 combinations once, and laid out 4x4 the file is
# still a seamless texture, so an exe that knows nothing of this draws it as before.
# A tile is made of the source itself, nothing is drawn or invented:
#   - near each edge, a strip taken from one fixed place of the source per edge colour (the same place for every
#     tile with that colour on that edge, so any two tiles whose edge colours agree join without a seam);
#   - the middle from the source's own tile at that place (16 different middles: tile (c, r) keeps the middle of
#     the original tile (c, r)), so the whole original picture is still used, not one patch repeated;
#   - the pieces are joined along minimum-error cuts (image quilting), not blended.
# Rows: class row r is the r-th tile row in the engine's tile order, which is the targa's file order (bottom up as
# terrain-pack.py writes these files), so the PNG is written upside down relative to class space.
#   python -I terrain-wang.py <hd4 png dir> <out dir> [names...]   (default: the natural ground files, see GROUND)
#   python -I terrain-wang.py --preview <png> <out.jpg>               (16x10 blocks, periodic vs Wang, side by side)
import os, sys
import numpy as np
from PIL import Image, ImageFilter

A = [0, 0, 1, 1]
PAIR = {(A[i], A[(i + 1) % 4]): i for i in range(4)}   # (low colour, high colour) -> column/row in the class
# Natural ground (sand, dirt, grass, snow, rock fields): cliffs, roads, concrete, asphalt, tiles and fields with
# rows have structure a shuffle would break.
GROUND = ("tmsand", "tmdirt", "tmgras", "tmsnow", "txsand", "txdirt", "txgras", "txsnow", "tlsand", "tlgras",
          "tlsnow", "tggrass", "tmrock", "txrock")


def h32(x):
    """lowbias32; the same in WorldHeightMap.cpp (wangEdge)."""
    x &= 0xFFFFFFFF
    x ^= x >> 16; x = (x * 0x7FEB352D) & 0xFFFFFFFF
    x ^= x >> 15; x = (x * 0x846CA68B) & 0xFFFFFFFF
    x ^= x >> 16
    return x


def edge(bx, by, axis):
    """Colour of the edge on the low side of block (bx, by): axis 0 vertical (left) edge, 1 horizontal (low) edge."""
    return h32((bx & 0xFFFF) | ((by & 0x7FFF) << 16) | (axis << 31)) & 1


def wang_tile(bx, by):
    c = PAIR[(edge(bx, by, 0), edge(bx + 1, by, 0))]
    r = PAIR[(edge(bx, by, 1), edge(bx, by + 1, 1))]
    return c, r


def take(src, cx, cy, x0, y0, w, h):
    """w x h window of the toroidal source whose (0,0) is at source (cx+x0, cy+y0)."""
    n = src.shape[0]
    ys = (np.arange(h) + cy + y0) % n
    xs = (np.arange(w) + cx + x0) % n
    return src[np.ix_(ys, xs)]


def side_cut(err, dmin, dmax):
    """err[s, d]: cost of the cut at depth d at position s along an edge. Returns depth per s (min-cost path, steps
    of at most 1)."""
    S, D = err.shape
    big = 1e18
    cost = np.full((S, D), big)
    back = np.zeros((S, D), np.int8)
    cost[0, dmin:dmax + 1] = err[0, dmin:dmax + 1]
    for s in range(1, S):
        prev = cost[s - 1]
        best = prev.copy(); arg = np.zeros(D, np.int8)
        l = np.concatenate(([big], prev[:-1])); m = l < best; best[m] = l[m]; arg[m] = -1
        r = np.concatenate((prev[1:], [big])); m = r < best; best[m] = r[m]; arg[m] = 1
        row = np.full(D, big); row[dmin:dmax + 1] = best[dmin:dmax + 1] + err[s, dmin:dmax + 1]
        cost[s] = row; back[s] = arg
    d = np.zeros(S, int); d[-1] = int(np.argmin(cost[-1]))
    for s in range(S - 1, 0, -1):
        d[s - 1] = d[s] + int(back[s, d[s]])
    return d


def diag_cut(err, T):
    """Cut along the half diagonal x == y of a T x T tile from the corner (0,0) to the middle, between the region
    below it (y < x) and the region left of it. err is a T x T error image. Returns u*(t) for t = x+y, u = x-y."""
    n = T  # t from 0 to T-2 covers the quadrant (x, y < T/2)
    big = 1e18
    U = T // 2
    cost = np.full((n, 2 * U + 1), big)
    back = np.zeros((n, 2 * U + 1), np.int8)

    def ok(t, u):
        b = min(t, n - 2 - t, 40)
        return abs(u) <= b and (t + u) % 2 == 0

    def e(t, u):
        x, y = (t + u) // 2, (t - u) // 2
        return err[y, x]

    cost[0, U] = e(0, 0)
    for t in range(1, n - 1):
        for u in range(-min(t, 40), min(t, 40) + 1):
            if not ok(t, u):
                continue
            bp, bv = 0, big
            for du in (-1, 1):
                pu = u - du
                if abs(pu) <= U and cost[t - 1, pu + U] < bv:
                    bv, bp = cost[t - 1, pu + U], du
            if bv < big:
                cost[t, u + U] = bv + e(t, u); back[t, u + U] = bp
    t = n - 2
    u = int(np.argmin(cost[t])) - U
    cut = {t: u}
    while t > 0:
        u -= int(back[t, u + U]); t -= 1; cut[t] = u
    return cut


def build(src, seed=7):
    """src: N x N x 3 float array, a seamless 4x4-tile texture in class space (row 0 = class row 0)."""
    N = src.shape[0]
    T = N // 4
    H = T // 2
    dmin, dmax = T // 16, T // 5
    # Where each edge colour takes its strip. A strip shows at the same place on every block edge with that colour,
    # so it must look like the ground on average: not quieter (the block edges would show as a plain grid) and
    # without anything that catches the eye (a big pebble or dark patch would repeat on every edge). Each candidate
    # place is scored on how far its fine detail is from the median and how far its tone is from the mean.
    lum = src @ np.array([0.299, 0.587, 0.114])
    big = np.clip(np.tile(lum, (3, 3)), 0, 255).astype(np.uint8)
    def gauss(r):
        return np.asarray(Image.fromarray(big).filter(ImageFilter.GaussianBlur(r)), np.float64)[N:2 * N, N:2 * N]
    detail = (lum - gauss(4)) ** 2
    tone = (gauss(T // 8) - lum.mean()) ** 2

    def integral(a):
        return np.pad(np.tile(a, (2, 2)), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    iid, iit, iim = integral(detail), integral(tone), integral(detail ** 2)

    def box(ii, x0, y0, w, h):   # mean over a toroidal box
        x0 %= N; y0 %= N
        return (ii[y0 + h, x0 + w] - ii[y0, x0 + w] - ii[y0 + h, x0] + ii[y0, x0]) / (w * h)

    step = max(4, T // 16)
    raw = []
    for sy in range(0, N, step):
        for sx in range(0, N, step):
            for axis, (x0, y0, w, h) in enumerate(((sx - dmax, sy - H, 2 * dmax, T), (sx - H, sy - dmax, T, 2 * dmax))):
                d = box(iid, x0, y0, w, h)
                raw.append((d, box(iit, x0, y0, w, h), np.sqrt(max(box(iim, x0, y0, w, h) - d * d, 0)), sx, sy, axis))
    md = np.median([r[0] for r in raw]); mt = np.median([r[1] for r in raw]) + 1e-6
    ms = np.median([r[2] for r in raw]) + 1e-6
    # spread of the detail inside the strip: high means a few strong features (pebbles) in a plain area
    cands = [(abs(d - md) / md + t / mt * 0.5 + sp / ms * 0.5, sx, sy, axis) for d, t, sp, sx, sy, axis in raw]
    cands.sort()
    picked = {0: [], 1: []}
    chosen = []
    for score, sx, sy, axis in cands:
        if len(picked[axis]) == 2:
            continue
        if all(min(abs(sx - px) % N, N - abs(sx - px) % N) + min(abs(sy - py) % N, N - abs(sy - py) % N) >= T
               for px, py in chosen):
            picked[axis].append((sx, sy)); chosen.append((sx, sy))
        if len(picked[0]) == 2 and len(picked[1]) == 2:
            break
    vspot = {0: picked[0][0], 1: picked[0][1]}   # vertical edge colour -> source point of the edge's middle
    hspot = {0: picked[1][0], 1: picked[1][1]}
    out = np.zeros_like(src)
    for r in range(4):
        for c in range(4):
            cl, cr, rl, rh = A[c], A[(c + 1) % 4], A[r], A[(r + 1) % 4]
            # Source pieces, each a T x T image in tile coordinates (x right, y up = class space).
            centre = take(src, c * T, r * T, 0, 0, T, T)
            L = take(src, *vspot[cl], -0, -H, T, T)        # left edge middle at tile (0, H)
            R = take(src, *vspot[cr], -T, -H, T, T)        # right edge middle at tile (T, H)
            B = take(src, *hspot[rl], -H, 0, T, T)         # low edge middle at tile (H, 0)
            Tp = take(src, *hspot[rh], -H, -T, T, T)       # high edge middle at tile (H, T)
            # Sector of each pixel (which edge is nearest), with the half diagonals cut by minimum error.
            yy, xx = np.mgrid[0:T, 0:T]
            sector = np.zeros((T, T), int)   # 0 low, 1 high, 2 left, 3 right
            sector[(yy >= xx) & (yy >= T - 1 - xx)] = 1
            sector[(xx < yy) & (xx < T - 1 - yy)] = 2
            sector[(xx > yy) & (xx > T - 1 - yy)] = 3
            pieces = {0: B, 1: Tp, 2: L, 3: R}
            # Corner quadrants: (flip x, flip y, piece "below" the diagonal in the canonical frame, piece "left").
            for fx, fy, below, left in ((0, 0, 0, 2), (1, 0, 0, 3), (0, 1, 1, 2), (1, 1, 1, 3)):
                a, b = pieces[below], pieces[left]
                ea = (a - b) ** 2
                ea = ea.sum(-1)
                if fx: ea = ea[:, ::-1]
                if fy: ea = ea[::-1, :]
                cut = diag_cut(ea, T)
                for y in range(H):
                    for x in range(H):
                        t, u = x + y, x - y
                        cu = cut.get(min(t, T - 2), 0)
                        X = T - 1 - x if fx else x
                        Y = T - 1 - y if fy else y
                        sector[Y, X] = below if u > cu or (u == cu and t % 2 == 0 and u >= 0) else left
            # Edge strip against the middle: a cut per side at a depth between dmin and dmax.
            depth = np.zeros((T, T))     # depth into the tile from the pixel's own edge
            depth[sector == 0] = yy[sector == 0]
            depth[sector == 1] = (T - 1 - yy)[sector == 1]
            depth[sector == 2] = xx[sector == 2]
            depth[sector == 3] = (T - 1 - xx)[sector == 3]
            use_centre = np.zeros((T, T), bool)
            for k, p in pieces.items():
                e2 = ((p - centre) ** 2).sum(-1)
                if k == 0:   err = e2.T            # err[s=x, d=y]
                elif k == 1: err = e2[::-1, :].T
                elif k == 2: err = e2              # err[s=y, d=x]
                else:        err = e2[:, ::-1]
                d = side_cut(err, dmin, dmax)
                sel = sector == k
                s_of = xx if k in (0, 1) else yy
                use_centre |= sel & (depth > d[s_of])
            img = np.zeros((T, T, 3))
            for k, p in pieces.items():
                m = (sector == k) & ~use_centre
                img[m] = p[m]
            img[use_centre] = centre[use_centre]
            out[r * T:(r + 1) * T, c * T:(c + 1) * T] = img
    return out


def load(path):
    a = np.asarray(Image.open(path).convert("RGB"), np.float64)
    return a[::-1].copy()        # PNG top-down -> class space (row 0 = bottom = first file row)


def save(a, path):
    Image.fromarray(np.clip(a[::-1] + 0.5, 0, 255).astype(np.uint8)).save(path)


def preview(png, out, blocks=(16, 10)):
    src = load(png)
    N = src.shape[0]; T = N // 4
    wang = build(src)
    bw, bh = blocks
    per = np.zeros((bh * T, bw * T, 3)); wan = np.zeros_like(per)
    for by in range(bh):
        for bx in range(bw):
            per[by * T:(by + 1) * T, bx * T:(bx + 1) * T] = src[(by % 4) * T:(by % 4 + 1) * T, (bx % 4) * T:(bx % 4 + 1) * T]
            c, r = wang_tile(bx, by)
            wan[by * T:(by + 1) * T, bx * T:(bx + 1) * T] = wang[r * T:(r + 1) * T, c * T:(c + 1) * T]
    gap = np.full((bh * T, T // 4, 3), 0.0)
    both = np.concatenate([per, gap, wan], 1)[::-1]
    im = Image.fromarray(np.clip(both, 0, 255).astype(np.uint8))
    im = im.resize((im.width // 4, im.height // 4), Image.LANCZOS)
    im.save(out, quality=88)
    save(wang, os.path.splitext(out)[0] + "_wang.png")


if __name__ == "__main__":
    if sys.argv[1] == "--preview":
        preview(sys.argv[2], sys.argv[3])
        sys.exit()
    src_dir, out_dir = sys.argv[1], sys.argv[2]
    names = sys.argv[3:]
    os.makedirs(out_dir, exist_ok=True)
    n = 0
    for f in sorted(os.listdir(src_dir)):
        leaf, ext = os.path.splitext(f)
        if ext.lower() != ".png":
            continue
        if names and leaf.lower() not in names:
            continue
        if not names and not leaf.lower().startswith(GROUND):
            continue
        im = Image.open(os.path.join(src_dir, f))
        if im.size[0] != im.size[1] or im.size[0] % 4 or im.size[0] // 4 < 128 or im.size[0] > 1024 or im.size[0] < 1024:
            continue   # 4x4-tile files only (the map gives a class's tile count; other sizes keep their layout)
        save(build(load(os.path.join(src_dir, f))), os.path.join(out_dir, f))
        n += 1
        print(leaf, flush=True)
    print(f"{n} Wang tile sets -> {out_dir}")
