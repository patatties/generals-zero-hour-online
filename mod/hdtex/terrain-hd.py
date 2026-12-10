# HD terrain tiles: sharper and with real material detail (asphalt grain, gravel, grass blades), still seamless.
#   1. Real-ESRGAN x4 on a 3x3 mosaic of the tile, keep the centre: no seam where the tile repeats.
#   2. Down to --scale (2 = 128 px per 64 px terrain cell), then a light Stable Diffusion 1.5 + tile ControlNet
#      pass with circular padding in every convolution, so the redrawn tile still wraps around seamlessly.
#      Strength stays low (0.3): it adds texture to the material, it must not invent objects.
#
#   python -I terrain-hd.py <src png dir> <out dir> [--names a,b] [--strength 0.3] [--scale 2] [--device cuda|cpu]
#                           [--esrgan <realesrgan-ncnn-vulkan.exe>] [--proof <png>]
import argparse, os, re, subprocess, tempfile, time
import torch
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--names", default="")
ap.add_argument("--strength", type=float, default=0.5)
ap.add_argument("--control", type=float, default=1.0)
ap.add_argument("--steps", type=int, default=30)
ap.add_argument("--scale", type=int, default=2)
ap.add_argument("--out-scale", type=int, default=0,
                help="size of the tiles written (x EA's), 0 = --scale. 4 with --scale 2: the same drawing as the 2x run "
                     "(same input, seed and SDXL size), kept at the size SDXL drew it instead of shrunk: 256 px a cell")
ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--device", default="cuda")
ap.add_argument("--esrgan", default=os.path.join(os.environ["USERPROFILE"], "GeneralsBuild", "tools", "realesrgan",
                                               "realesrgan-ncnn-vulkan.exe"))
ap.add_argument("--proof", default="")
ap.add_argument("--max-gen", type=int, default=1536,
                help="largest size SDXL draws at (8 GB VRAM: 2560 spills into shared memory and takes 20+ min); "
                     "a bigger tile is drawn at this size and enlarged")
# --out-scale 4 keeps the drawing of the approved --scale 2 run: a tile whose 2x size is under 1024 (EA's 128 and 256
# px files, 215 of 250) was drawn at 1024 and is now kept at 4x; the bigger ones (EA's 384 and 640 px cliffs and
# fields) were drawn at their 2x size, so at 4x they are that drawing enlarged. Drawing those at 4x would give other
# pictures (sand turned into pebbles in a test), not the same ground sharper.
ap.add_argument("--skip-existing", action="store_true", help="leave tiles that are already in <out>")
ap.add_argument("--up", choices=["esrgan", "lanczos", "grain"], default="grain",
                help="esrgan for structured ground (grass, sand, rock); grain for fine noise (asphalt, concrete)")
ap.add_argument("--grain", type=float, default=1.0)
ap.add_argument("--base", choices=["sd15", "sdxl"], default="sdxl")
ap.add_argument("--cfg", type=float, default=6.0)
ap.add_argument("--keep", type=float, default=0.03,
                help="keep EA's colours and shapes above this size (fraction of the tile); 0 = off")
a = ap.parse_args()
os.environ.setdefault("HF_HOME", os.path.join(os.environ["USERPROFILE"], "GeneralsBuild", "tools", "hf"))

def local(repo):
    root = os.path.join(os.environ["HF_HOME"], "hub", "models--" + repo.replace("/", "--"), "snapshots")
    return os.path.join(root, sorted(os.listdir(root))[-1])

# terrain names: t<x|m|l|g|r><material><nn><variant>, e.g. txasph01a, tmgras02a, tlcliff03b
MATERIAL = [("asph", "smooth worn asphalt road surface, dark tar with fine gravel aggregate, even surface"),
            ("asflt", "smooth worn asphalt road surface, dark tar with fine gravel aggregate, even surface"),
            ("conc", "concrete slabs, pores, fine cracks, weathered cement"),
            ("pklt", "parking lot asphalt, painted lines, tar, gravel aggregate"),
            ("cobb", "cobblestone pavement, worn stones, mortar"), ("grctile", "stone tiles, grass in joints"),
            ("gras", "grass field, individual grass blades, soil patches"), ("sand", "desert sand, fine grains, small pebbles"),
            ("dirt", "dirt ground, soil, small stones, pebbles"), ("cliff", "rock cliff face, layered stone, cracks, patches of moss"),
            ("rock", "rough rock surface, stone, cracks, lichen"), ("snow", "snow, ice crystals, footprints"),
            ("wood", "wooden planks, wood grain"), ("crops", "farm field, crop rows, soil"),
            ("sandstone", "sandstone rock, layers")]

def prompt_for(name):
    mat = next((m for k, m in MATERIAL if k in name), "ground surface")
    return f"seamless top-down ground texture, {mat}, photographic, high detail, sharp focus, natural lighting"

NEG = ("objects, buildings, cars, people, text, logo, watermark, blurry, painting, cartoon, plastic, seams, "
       "ferns, pine needles, branches, leaves, potholes, tire tracks")

def esrgan_seamless(img):
    """Real-ESRGAN x4 of a tile without seams: run it on a 3x3 mosaic and keep the centre"""
    w, h = img.size
    mosaic = Image.new("RGB", (3 * w, 3 * h))
    for i in range(3):
        for j in range(3):
            mosaic.paste(img, (i * w, j * h))
    with tempfile.TemporaryDirectory() as t:
        src, dst = os.path.join(t, "in.png"), os.path.join(t, "out.png")
        mosaic.save(src)
        subprocess.run([a.esrgan, "-i", src, "-o", dst, "-s", "4", "-n", "realesrgan-x4plus", "-f", "png"],
                       check=True, capture_output=True, cwd=os.path.dirname(a.esrgan))
        up = Image.open(dst).convert("RGB")
        return up.crop((4 * w, 4 * h, 8 * w, 8 * h))

def wrap_resize(img, size):
    """Lanczos resize that wraps around the tile edges (resize a 3x3 mosaic, keep the centre)"""
    w, h = img.size
    m = Image.new("RGB", (3 * w, 3 * h))
    for i in range(3):
        for j in range(3):
            m.paste(img, (i * w, j * h))
    big = m.resize((3 * size[0], 3 * size[1]), Image.LANCZOS)
    return big.crop((size[0], size[1], 2 * size[0], 2 * size[1]))

def grain_detail(img, size):
    """No AI: the tile's own fine grain (its high-pass) laid down again at the new pixel size, on top of the
    smoothly enlarged tile. Asphalt, concrete and sand stay grainy instead of turning into flat paint."""
    import numpy as np
    from PIL import ImageFilter
    w, h = img.size
    sx, sy = size[0] // w, size[1] // h
    o = np.asarray(img, dtype=np.float32)
    def wrap_blur(im, r):
        W, H = im.size
        m = Image.new("RGB", (3 * W, 3 * H))
        for i in range(3):
            for j in range(3):
                m.paste(im, (i * W, j * H))
        return m.filter(ImageFilter.GaussianBlur(r)).crop((W, H, 2 * W, 2 * H))
    hp = o - np.asarray(wrap_blur(img, 1.2), dtype=np.float32)   # fine detail of the original, wraps like the tile
    # only the grain, not the features: strong detail (painted lines, cracks) would show up again as ghosts
    lum = np.abs(hp).mean(axis=2, keepdims=True)
    hp = hp * (lum < 2.5 * np.median(lum) + 1)
    base = np.asarray(esrgan_seamless(img).resize(size, Image.LANCZOS), dtype=np.float32)   # sharp edges, no grain
    grain = np.tile(hp, (sy, sx, 1))                  # the same grain, sx x sy times as fine
    return Image.fromarray(np.clip(base + grain * a.grain, 0, 255).astype(np.uint8))

def keep_layout(new, ref, radius):
    """The new fine detail on EA's colours and large shapes: new - blur(new) + blur(ref), blurred with wrap-around.
    The map keeps its look (tile colours match their neighbours and the blends), only the detail is new."""
    import numpy as np
    from PIL import ImageFilter
    def wrap_blur(im):
        W, H = im.size
        m = Image.new("RGB", (3 * W, 3 * H))
        for i in range(3):
            for j in range(3):
                m.paste(im, (i * W, j * H))
        return np.asarray(m.filter(ImageFilter.GaussianBlur(radius)).crop((W, H, 2 * W, 2 * H)), dtype=np.float32)
    n = np.asarray(new, dtype=np.float32)
    out = n - wrap_blur(new) + wrap_blur(ref)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

pipe = None
def regen(img, name, out=None):
    """img: the enlarged tile; out: the size to return (default img's). SDXL draws at img's size, at least 1024 px
    (so with --out-scale it draws exactly what a run at --scale drew, at the size it drew it)."""
    global pipe
    if pipe is None and a.base == "sdxl":
        # SDXL img2img without a ControlNet: the strength alone keeps the layout; SDXL knows materials far better
        from diffusers import AutoencoderKL, StableDiffusionXLImg2ImgPipeline
        vae = AutoencoderKL.from_pretrained(local("madebyollin/sdxl-vae-fp16-fix"), torch_dtype=torch.float16)
        pipe = StableDiffusionXLImg2ImgPipeline.from_pretrained(
            local("stabilityai/stable-diffusion-xl-base-1.0"), vae=vae, torch_dtype=torch.float16, variant="fp16")
        pipe.enable_model_cpu_offload()
        pipe.set_progress_bar_config(disable=True)
        for model in (pipe.unet, pipe.vae):
            for m in model.modules():
                if isinstance(m, torch.nn.Conv2d):
                    m.padding_mode = "circular"
    if a.base == "sdxl":
        w, h = out or img.size
        gw, gh = max(1024, min(img.size[0], a.max_gen)), max(1024, min(img.size[1], a.max_gen))   # SDXL: ~1024
        src = img.resize((gw, gh), Image.LANCZOS) if img.size != (gw, gh) else img
        g = torch.Generator("cpu").manual_seed(a.seed)
        res = pipe(prompt=prompt_for(name), negative_prompt=NEG, image=src, strength=a.strength,
                   guidance_scale=a.cfg, num_inference_steps=a.steps, generator=g).images[0]
        return res.resize((w, h), Image.LANCZOS) if res.size != (w, h) else res
    if pipe is None:
        from diffusers import ControlNetModel, StableDiffusionControlNetImg2ImgPipeline
        dtype = torch.float16 if a.device == "cuda" else torch.float32
        cn = ControlNetModel.from_pretrained(local("lllyasviel/control_v11f1e_sd15_tile"), torch_dtype=dtype)
        pipe = StableDiffusionControlNetImg2ImgPipeline.from_pretrained(
            local("stable-diffusion-v1-5/stable-diffusion-v1-5"), controlnet=cn, torch_dtype=dtype, variant="fp16",
            safety_checker=None, requires_safety_checker=False).to(a.device)
        pipe.set_progress_bar_config(disable=True)
        for model in (pipe.unet, pipe.vae, pipe.controlnet):   # wrap-around convolutions = seamless output
            for m in model.modules():
                if isinstance(m, torch.nn.Conv2d):
                    m.padding_mode = "circular"
    w, h = img.size
    g = torch.Generator("cpu").manual_seed(a.seed)
    return pipe(prompt=prompt_for(name), negative_prompt=NEG, image=img, control_image=img, strength=a.strength,
                controlnet_conditioning_scale=a.control, guidance_scale=a.cfg, num_inference_steps=a.steps,
                width=w, height=h, generator=g).images[0]

names = [n.strip().lower() for n in a.names.split(",") if n.strip()] or sorted(
    os.path.splitext(f)[0] for f in os.listdir(a.src) if re.match(r"t[a-z]", f) and f.endswith(".png"))
os.makedirs(a.out, exist_ok=True)
rows = []; t0 = time.time()
for n in names:
    if a.skip_existing and os.path.exists(os.path.join(a.out, n + ".png")):
        continue
    orig = Image.open(os.path.join(a.src, n + ".png")).convert("RGB")
    w, h = orig.size
    size = (w * a.scale, h * a.scale)
    if a.up == "esrgan":
        up = esrgan_seamless(orig).resize(size, Image.LANCZOS)
    elif a.up == "lanczos":
        up = wrap_resize(orig, size)
    else:
        up = grain_detail(orig, size)
    osize = (w * (a.out_scale or a.scale), h * (a.out_scale or a.scale))
    draw_from = up                    # SDXL gets the same input as in a run at --scale, whatever size is written
    if osize != size:
        up = wrap_resize(up, osize)   # the layout reference at the size written
        size = osize
    new = regen(draw_from, n, size) if a.strength > 0 else up
    if a.strength > 0 and a.keep > 0:
        new = keep_layout(new, up, a.keep * size[0])
    new.save(os.path.join(a.out, n + ".png"))
    rows.append((orig.resize(size, Image.NEAREST), up, new))
    print(f"{n} ({time.time() - t0:.0f} s)", flush=True)
if a.proof:
    # each row: original | ESRGAN | redrawn | redrawn 2x2 (shows the tile repeats without a seam), at 256 px a cell
    C = 256
    sheet = Image.new("RGB", (4 * (C + 4), len(rows) * (C + 4)), (30, 30, 30))
    for i, (o, u, r) in enumerate(rows):
        for k, im in enumerate((o, u, r)):
            sheet.paste(im.crop((0, 0, C, C)), (k * (C + 4), i * (C + 4)))
        tiled = Image.new("RGB", (r.size[0] * 2, r.size[1] * 2))
        for x in range(2):
            for y in range(2):
                tiled.paste(r, (x * r.size[0], y * r.size[1]))
        sheet.paste(tiled.resize((C, C), Image.LANCZOS), (3 * (C + 4), i * (C + 4)))
    sheet.save(a.proof)
