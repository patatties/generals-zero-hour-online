r"""Measures the painted look of a unit texture: EA's originals (through their W3D UVs and world face normals) or our
paint (from a unit's saved bakes). The numbers behind the weathering standard (README "Weathering", models\weather.py).

    python texmeasure.py ea <model.w3d> <texture.dds> [label]          (EA's files extracted with bigtool.py to a
                                                                          scratch folder; never into git)
    python texmeasure.py ours <bake.npz> <paint module> <variant> [label] [--half]
Prints one JSON line. Metrics on the body paint (luminance L; ours: the visible body paint, AO > 0.12):
    top / side   L quantiles 5, 10, 25, 50, 75, 90, 95 on faces pointing up / vertical faces
    rec          L / mean L around it (radius 2 game units), 2 % and 5 % quantiles: how dark gaps and recesses get
    hi           the same ratio, 95 % and 98 %: how bright the highlights get
    mot          median |band-pass| (0.4 .. 2.5 game units) on calm texels: grime / mottling amplitude
    sat, hue_sd  mean saturation; spread of the hue (opponent colours / L) over the tops: colour variation
    grad         side faces: mean L of the upper third over the lower third of the model's height
    dark         share of texels with L < 0.10
Needs numpy and Pillow (DDS reading).
"""
import json, math, os, struct, sys
import numpy as np

HALF = False
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "models"))
LUM = np.array([0.299, 0.587, 0.114], np.float32)


def boxblur(img, mask, r):
    """Normalized box blur of img over mask, radius r pixels (integral images)."""
    r = max(1, int(round(r)))
    w = mask.astype(np.float64)
    def box(a):
        p = np.pad(a, ((r + 1, r), (r + 1, r)))
        c = p.cumsum(0).cumsum(1)
        return c[2 * r + 1:, 2 * r + 1:] - c[:-2 * r - 1, 2 * r + 1:] - c[2 * r + 1:, :-2 * r - 1] + c[:-2 * r - 1, :-2 * r - 1]
    return (box(img * w) / np.maximum(box(w), 1e-6)).astype(np.float32)


def metrics(rgb, body, nz, hz, gu_per_px, label):
    L = rgb @ LUM
    top = body & (nz > 0.75)
    side = body & (np.abs(nz) < 0.35)
    r2 = 2.0 / gu_per_px
    m2 = boxblur(L, body, r2)
    ratio = L / np.maximum(m2, 0.03)
    lo = boxblur(L, body, 0.4 / gu_per_px)
    hi_ = boxblur(L, body, 2.5 / gu_per_px)
    bp = lo - hi_
    calm = body & (L > 0.25) & (ratio > 0.7) & (ratio < 1.3)
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-3)
    # hue vector (opponent colours), normalised by luminance
    a = (rgb[..., 0] - rgb[..., 1]) / np.maximum(L, 0.05)
    b = (0.5 * (rgb[..., 0] + rgb[..., 1]) - rgb[..., 2]) / np.maximum(L, 0.05)
    hz_n = (hz - hz[body].min()) / max(np.ptp(hz[body]), 1e-6)
    up = side & (hz_n > 0.66)
    dn = side & (hz_n < 0.33)
    q = lambda v, s: np.percentile(v[s], [5, 10, 25, 50, 75, 90, 95]).round(2).tolist() if s.sum() > 20 else None
    out = dict(label=label,
               top=q(L, top), side=q(L, side),
               rec=np.percentile(ratio[body], [2, 5]).round(2).tolist(),
               hi=np.percentile(ratio[body], [95, 98]).round(2).tolist(),
               mot=round(float(np.median(np.abs(bp[calm]))), 3),
               mot_top=round(float(np.median(np.abs(bp[calm & top]))), 3) if (calm & top).sum() > 20 else None,
               sat=round(float(sat[body].mean()), 3),
               hue_sd=round(float(np.hypot(a[top].std(), b[top].std())), 3) if top.sum() > 20 else None,
               grad=round(float(L[up].mean() / max(L[dn].mean(), 1e-3)), 2) if up.sum() > 20 and dn.sum() > 20 else None,
               dark=round(float((L[body] < 0.10).mean()), 3),
               mean_rgb=rgb[body].mean(0).round(3).tolist())
    print(json.dumps(out))
    return out


# --------------------------------------------------------------------------------------------- EA
def ea(w3dpath, ddspath, label):
    import w3d
    from PIL import Image
    tex = np.asarray(Image.open(ddspath).convert("RGB"), np.float32) / 255.0
    H, W = tex.shape[:2]
    texname = os.path.splitext(os.path.basename(ddspath))[0].lower()
    m = w3d.W3D(w3dpath)
    bone_of = {}
    for h in m.hlods:
        for lst in h["lods"] + h["aggregates"]:
            for bone, name in lst:
                bone_of[name.upper()] = bone
    d = m.data
    nzmap = np.full((H, W), np.nan, np.float32)
    hzmap = np.zeros((H, W), np.float32)
    area_gu, area_px = 0.0, 0.0
    for cid, a, b, _ in w3d.chunks(d):
        if cid != 0:
            continue
        info = dict(V=None, T=None, UV=None, tex=[], name="", cont="", attr=0)
        def walk(x, y):
            for c2, x2, y2, _ in w3d.chunks(d, x, y):
                if c2 == 0x1F:
                    info["attr"] = struct.unpack_from("<I", d, x2 + 4)[0]
                    info["name"] = w3d.cstr(d[x2 + 8:x2 + 24]); info["cont"] = w3d.cstr(d[x2 + 24:x2 + 40])
                elif c2 == 0x02:
                    info["V"] = np.frombuffer(d[x2:y2], "<f4").reshape(-1, 3)
                elif c2 == 0x20:
                    info["T"] = np.frombuffer(d[x2:y2], np.uint8).reshape(-1, 32)[:, :12].copy().view("<u4").reshape(-1, 3)
                elif c2 == 0x4A and info["UV"] is None:
                    info["UV"] = np.frombuffer(d[x2:y2], "<f4").reshape(-1, 2)
                elif c2 == 0x30:
                    for c3, x3, y3, _ in w3d.chunks(d, x2, y2):
                        for c4, x4, y4, _ in w3d.chunks(d, x3, y3):
                            if c4 == 0x32:
                                info["tex"].append(w3d.cstr(d[x4:y4]).lower())
                elif c2 in (0x38, 0x48):
                    walk(x2, y2)
        walk(a, b)
        if info["V"] is None or info["UV"] is None or not info["tex"]:
            continue
        if os.path.splitext(info["tex"][0])[0] != texname or info["attr"] & 0x1000:
            continue
        full = (info["cont"] + "." + info["name"]).upper()
        piv = m.pivots[bone_of.get(full, 0)]
        V = np.array([np.add(piv["wt"], w3d.quat_rot(piv["wq"], v)) for v in info["V"]], np.float32)
        UV = info["UV"]
        for tri in info["T"]:
            p = V[tri]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            ln = np.linalg.norm(n)
            if ln < 1e-9:
                continue
            n /= ln
            if not np.isfinite(UV[tri]).all() or np.abs(UV[tri] - 0.5).max() > 0.62:
                continue
            uv = np.stack([UV[tri][:, 0], 1 - UV[tri][:, 1]], -1) * [W, H]
            area_gu += ln / 2
            e = np.cross(np.append(uv[1] - uv[0], 0), np.append(uv[2] - uv[0], 0))[2]
            area_px += abs(e) / 2
            x0, y0 = np.floor(uv.min(0)).astype(int)
            x1, y1 = np.ceil(uv.max(0)).astype(int)
            xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1 + 1, W)), np.arange(max(y0, 0), min(y1 + 1, H)))
            if xs.size == 0 or abs(e) < 1e-9:
                continue
            P = np.stack([xs + 0.5, ys + 0.5], -1)
            def ed(a_, b_):
                return (b_[0] - a_[0]) * (P[..., 1] - a_[1]) - (b_[1] - a_[1]) * (P[..., 0] - a_[0])
            w0, w1, w2 = ed(uv[1], uv[2]) / e, ed(uv[2], uv[0]) / e, ed(uv[0], uv[1]) / e
            ins = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            zz = w0 * p[0, 2] + w1 * p[1, 2] + w2 * p[2, 2]
            nzmap[ys[ins], xs[ins]] = n[2]
            hzmap[ys[ins], xs[ins]] = zz[ins]
    body = ~np.isnan(nzmap)
    body &= (tex @ LUM) > 0.015      # black background slack
    gu_per_px = math.sqrt(area_gu / max(area_px, 1))
    print(f"# {label}: {body.mean():.2f} of the texture mapped, {1 / gu_per_px:.1f} texels per game unit")
    return metrics(tex, body, np.nan_to_num(nzmap), hzmap, gu_per_px, label)


# --------------------------------------------------------------------------------------------- ours
def ours(npz, module, variant, label):
    import importlib
    z = np.load(npz)
    step = 2 if HALF else 1
    maps = {k: z[k][::step, ::step] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    mod = importlib.import_module(module)
    img, c = mod.paint(maps, geo, variant)
    body = c.cov & (c.paint == 0) & (c.ao > 0.12)   # visible paint (hidden faces bake to AO ~0)
    gu_per_px = c.px * geo["S"]
    print(f"# {label}: {1 / gu_per_px:.1f} texels per game unit")
    return metrics(img.astype(np.float32), body, c.nz, c.z * geo["S"], gu_per_px, label)


if __name__ == "__main__":
    HALF = "--half" in sys.argv          # every second texel (faster; the radii are in game units)
    sys.argv = [a for a in sys.argv if a != "--half"]
    if sys.argv[1] == "ea":
        ea(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else os.path.basename(sys.argv[3]))
    else:
        ours(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else sys.argv[3])

