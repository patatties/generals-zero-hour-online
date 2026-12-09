"""Infantry cameos: put a portrait render (portrait.py, RGBA) into EA's picture of the unit. EA's infantry pictures are
photographs of a soldier on a backdrop (haze, a landscape); the new one keeps that backdrop and EA's crop and puts the
new soldier where the photographed one stood, graded towards the photo (brightness, contrast, colour), with a little
grain so it sits in the set. Optionally (--photo 1) a low-strength Stable Diffusion img2img pass with the tile
ControlNet (the models of mod/hdtex) redraws the render as a photograph, keeping its shapes.

    python -I portrait_comp.py <render.png> <ea_portrait.png> <ea_button.png> <out prefix>
        [--grade 0.5] [--grain 0.02] [--photo 0|1] [--prompt '...'] [--strength 0.35]

Writes <prefix>_portrait.png (EA's size), <prefix>_portrait2x.png, <prefix>_button.png, <prefix>_button2x.png and
<prefix>_bg.png (the backdrop with the old soldier taken out).
The old soldier is found as what differs from a backdrop grown in from the picture's edges (EA's backdrops are soft
haze and far landscape), and filled from around (pull-push). The button is EA's portrait zoomed and cropped: the crop
is found by matching EA's button against EA's portrait, and applied to the new portrait.
"""
import argparse
import numpy as np
from PIL import Image, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("render"); ap.add_argument("ea_portrait"); ap.add_argument("ea_button"); ap.add_argument("out")
ap.add_argument("--grade", type=float, default=0.5)
ap.add_argument("--grain", type=float, default=0.018)
ap.add_argument("--photo", type=int, default=0)
ap.add_argument("--prompt", default="")
ap.add_argument("--strength", type=float, default=0.35)
ap.add_argument("--seed", type=int, default=7)
a = ap.parse_args()


def load(p, size=None):
    im = Image.open(p).convert("RGBA")
    if size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def pull_push(img, known):
    """fill where known == 0 from the known pixels around (a pyramid of averages)"""
    if min(img.shape[:2]) <= 2:
        m = known[..., None]
        s = (img * m).sum((0, 1)) / max(m.sum(), 1e-6)
        return np.where(m > 0, img, s)
    h, w = img.shape[:2]
    H2, W2 = (h + 1) // 2, (w + 1) // 2
    pi = np.zeros((H2 * 2, W2 * 2, img.shape[2]), np.float32); pk = np.zeros((H2 * 2, W2 * 2), np.float32)
    pi[:h, :w] = img * known[..., None]; pk[:h, :w] = known
    si = pi.reshape(H2, 2, W2, 2, -1).sum((1, 3)); sk = pk.reshape(H2, 2, W2, 2).sum((1, 3))
    low = pull_push(si / np.maximum(sk, 1e-6)[..., None], (sk > 0).astype(np.float32))
    up = np.stack([np.asarray(Image.fromarray(low[..., k]).resize((W2 * 2, H2 * 2), Image.BILINEAR)) for k in range(low.shape[2])], 2)[:h, :w]
    return np.where(known[..., None] > 0, img, up)


def blur(x, r):
    im = Image.fromarray(np.clip(x * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255.0


# EA's portrait at 4x of its game size (the work size)
ea_small = Image.open(a.ea_portrait).convert("RGB")
gw, gh = ea_small.size
S = 4
WW, HH = gw * S, gh * S
ea = load(a.ea_portrait, (WW, HH))[..., :3]

# backdrop: grow it in from a border band, mark what differs (the soldier), fill again without it; twice
known = np.zeros((HH, WW), np.float32)
b = max(2, WW // 30)
known[:b] = 1; known[:int(HH * 0.6), :b] = known[:int(HH * 0.6), -b:] = 1   # the lower edge is the soldier in EA's photos
bg = pull_push(ea, known)
for _ in range(2):
    diff = np.abs(blur(ea, 2) - blur(bg, 6)).max(2)
    soldier = diff > 0.06
    soldier = np.asarray(Image.fromarray((soldier * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15)), np.float32) / 255
    keep = (soldier < 0.5).astype(np.float32)
    keep[int(HH * 0.75):] = 0   # nor the lowest quarter: the soldier's body, cut by the frame
    bg = pull_push(ea, keep)
bg = blur(bg, 12)
Image.fromarray((bg * 255).astype(np.uint8)).save(a.out + "_bg.png")
oldmask = soldier

# the render, at the work size, over the backdrop
r = load(a.render, (WW, HH))
rgb, al = r[..., :3], r[..., 3:4]
# grade: the new soldier's tone towards the old soldier's (per channel mean and spread)
sel_new = al[..., 0] > 0.5
sel_old = oldmask > 0.5
if sel_new.any() and sel_old.any():
    for c in range(3):
        mn, sn = rgb[..., c][sel_new].mean(), rgb[..., c][sel_new].std() + 1e-4
        mo, so = ea[..., c][sel_old].mean(), ea[..., c][sel_old].std() + 1e-4
        g = (rgb[..., c] - mn) * (sn + (so - sn) * a.grade) / sn + mn + (mo - mn) * a.grade
        rgb[..., c] = g
rgb = np.clip(rgb, 0, 1)
# a soft light edge like the cut-out photos (EA's soldiers have a thin bright halo on the haze)
edge = np.clip(blur(np.repeat(al, 3, 2), 3)[..., :1] - al, 0, 1) * 0.35
comp = bg * (1 - al) + rgb * al
comp = np.clip(comp + edge * (1 - al), 0, 1)

if a.photo:
    import os, torch
    from diffusers import ControlNetModel, StableDiffusionControlNetImg2ImgPipeline
    os.environ.setdefault("HF_HOME", os.path.join(os.environ["USERPROFILE"], "GeneralsBuild", "tools", "hf"))

    def local(repo):
        root = os.path.join(os.environ["HF_HOME"], "hub", "models--" + repo.replace("/", "--"), "snapshots")
        return os.path.join(root, sorted(os.listdir(root))[-1])
    cn = ControlNetModel.from_pretrained(local("lllyasviel/control_v11f1e_sd15_tile"), torch_dtype=torch.float16)
    pipe = StableDiffusionControlNetImg2ImgPipeline.from_pretrained(
        local("stable-diffusion-v1-5/stable-diffusion-v1-5"), controlnet=cn, torch_dtype=torch.float16, variant="fp16",
        safety_checker=None, requires_safety_checker=False).to("cuda")
    pipe.set_progress_bar_config(disable=True)
    img = Image.fromarray((comp * 255).astype(np.uint8)).resize((640, 512), Image.LANCZOS)
    out = pipe(prompt=a.prompt + ", photograph, studio portrait, sharp focus, realistic skin, detailed fabric",
               negative_prompt="cartoon, render, 3d, cgi, plastic, blurry, deformed, extra fingers, text, watermark",
               image=img, control_image=img, strength=a.strength, controlnet_conditioning_scale=0.9,
               guidance_scale=6.5, num_inference_steps=40, generator=torch.Generator("cuda").manual_seed(a.seed)).images[0]
    comp = np.asarray(out.resize((WW, HH), Image.LANCZOS), np.float32) / 255.0

# grain, then the game sizes (sharpened a little after the downscale, as EA's pictures are)
rng = np.random.default_rng(3)
comp = np.clip(comp + rng.normal(0, a.grain, comp.shape[:2])[..., None], 0, 1)
big = Image.fromarray((comp * 255).astype(np.uint8))


def save(im, w, h, name):
    im.resize((w, h), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1, 40, 2)).save(a.out + name)


save(big, gw * 2, gh * 2, "_portrait2x.png")
save(big, gw, gh, "_portrait.png")

# button: find EA's crop of the portrait (zoom s, centre x, y) by brute force, apply it to the new picture
eb = Image.open(a.ea_button).convert("RGB")
bw, bh = eb.size
B = np.asarray(eb.resize((bw * 2, bh * 2), Image.LANCZOS), np.float32) / 255
best = (-2, 1.0, 0.5, 0.5)
eaI = Image.fromarray((ea * 255).astype(np.uint8))
for s in np.linspace(0.5, 1.0, 11):
    cw, ch = WW * s, HH * s
    for cx in np.linspace(cw / 2, WW - cw / 2, 9):
        for cy in np.linspace(ch / 2, HH - ch / 2, 9):
            c = np.asarray(eaI.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2)))
                           .resize((bw * 2, bh * 2), Image.BILINEAR), np.float32) / 255
            x, y = c - c.mean(), B - B.mean()
            v = (x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6)
            if v > best[0]:
                best = (v, s, cx, cy)
v, s, cx, cy = best
cw, ch = WW * s, HH * s
crop = big.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2)))
save(crop, bw * 2, bh * 2, "_button2x.png")
save(crop, bw, bh, "_button.png")
print(f"comp: {a.out} portrait {gw}x{gh}, button {bw}x{bh} = EA's portrait crop s {s:.2f} at {cx / WW:.2f},{cy / HH:.2f} "
      f"(match {v:.2f}), photo pass {'on' if a.photo else 'off'}")
