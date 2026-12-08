# Upscales the colour PNGs of build-hdtex.ps1 (work\png\*.rgb.png) with any ESRGAN-family .pth model through
# spandrel (PyTorch, CUDA), as the alternative to realesrgan-ncnn-vulkan for models that have no ncnn build,
# such as 4x-RealisticRescaler (made for BC1-compressed realistic game textures).
#
#   python -I upscale.py <model.pth> <png dir> <out dir> [--only <wildcard>] [--tile 384]
#
# Writes <out dir>\<same name>, at the model's scale; existing outputs are skipped.
import argparse, fnmatch, os, sys
import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader

ap = argparse.ArgumentParser()
ap.add_argument("model"); ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--only", default="*"); ap.add_argument("--tile", type=int, default=384)
a = ap.parse_args()

model = ModelLoader().load_from_file(a.model).cuda().eval()
half = model.supports_half
if half:
    model = model.half()
scale = model.scale
os.makedirs(a.out, exist_ok=True)

def run(t):
    with torch.inference_mode():
        return model(t)

def upscale(img):
    x = torch.from_numpy(np.asarray(img, dtype=np.float32) / 255.0).permute(2, 0, 1)[None].cuda()
    if half:
        x = x.half()
    _, _, h, w = x.shape
    T, pad = a.tile, 16
    if h <= T and w <= T:
        y = run(x)
    else:   # tiles with overlap; each tile's centre is kept
        y = torch.zeros((1, 3, h * scale, w * scale), dtype=x.dtype, device=x.device)
        for ty in range(0, h, T):
            for tx in range(0, w, T):
                y0, x0 = max(ty - pad, 0), max(tx - pad, 0)
                y1, x1 = min(ty + T + pad, h), min(tx + T + pad, w)
                o = run(x[:, :, y0:y1, x0:x1])
                cy, cx = (ty - y0) * scale, (tx - x0) * scale
                th, tw = (min(ty + T, h) - ty) * scale, (min(tx + T, w) - tx) * scale
                y[:, :, ty * scale:ty * scale + th, tx * scale:tx * scale + tw] = o[:, :, cy:cy + th, cx:cx + tw]
    y = y.clamp(0, 1)[0].permute(1, 2, 0).float().cpu().numpy()
    return Image.fromarray((y * 255 + 0.5).astype(np.uint8))

names = sorted(n for n in os.listdir(a.src) if n.endswith(".rgb.png") and fnmatch.fnmatch(n.lower(), a.only.lower()))
done = 0
for i, n in enumerate(names):
    dst = os.path.join(a.out, n)
    if os.path.exists(dst):
        continue
    upscale(Image.open(os.path.join(a.src, n)).convert("RGB")).save(dst + ".tmp.png")
    os.replace(dst + ".tmp.png", dst)
    done += 1
    if done % 100 == 0:
        print(f"{i + 1}/{len(names)}", flush=True)
print(f"upscaled {done} of {len(names)} with {os.path.basename(a.model)} (x{scale})")
