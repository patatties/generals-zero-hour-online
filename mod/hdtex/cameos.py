# Redraws the command bar's cameos (unit, building and upgrade pictures) instead of only upscaling them.
# Each cameo is cut from the ESRGAN-upscaled atlas (work\up-<model>\...UserInterface512_00N.tga.rgb.png) with a
# small margin, redrawn by Stable Diffusion 1.5 + tile ControlNet with a prompt made from its name (SAChinook_L ->
# "Chinook, american army ..."), and pasted back at exactly its own rectangle. The result is a new up dir with
# the same names, so HdTex.exe encode takes it like any upscaler's output; alpha comes from EA's original.
#
#   python -I cameos.py <MappedImages ini dir> <up dir> <out dir> [--only <atlas wildcard>] [--images a,b,c]
#                       [--strength 0.5] [--device cuda|cpu] [--proof <png>]
#
# --proof writes one picture (original x4 nearest | ESRGAN | redrawn) per cameo of --images instead of atlases.
# Coordinates: the ImagePacker INIs give Left/Top/Right/Bottom (right/bottom exclusive) in the 512 atlas; the up
# image is the wrap-padded atlas (PAD each side) scaled 4x.
import argparse, fnmatch, os, re, time
import torch
from PIL import Image
from diffusers import ControlNetModel, StableDiffusionControlNetImg2ImgPipeline

ap = argparse.ArgumentParser()
ap.add_argument("ini"); ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--only", default="*userinterface512_*")
ap.add_argument("--images", default="")
ap.add_argument("--strength", type=float, default=0.5)
ap.add_argument("--control", type=float, default=0.9)
ap.add_argument("--steps", type=int, default=30)
ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--device", default="cuda")
ap.add_argument("--proof", default="")
ap.add_argument("--min", type=int, default=40, help="smallest cameo side in atlas pixels (skips arrows, dots)")
a = ap.parse_args()
os.environ.setdefault("HF_HOME", os.path.join(os.environ["USERPROFILE"], "GeneralsBuild", "tools", "hf"))
PAD, MARGIN = 8, 4   # PAD = HdTex.cs topng wrap padding; MARGIN = context around a cameo while redrawing

def local(repo):
    root = os.path.join(os.environ["HF_HOME"], "hub", "models--" + repo.replace("/", "--"), "snapshots")
    return os.path.join(root, sorted(os.listdir(root))[-1])

# --- cameo rectangles per atlas, from the INIs
rects = {}   # atlas file name (lower) -> [(image name, l, t, r, b)]
for root, _, files in os.walk(a.ini):
    for f in files:
        if not f.lower().endswith(".ini"):
            continue
        text = open(os.path.join(root, f), encoding="latin-1").read()
        for m in re.finditer(r"MappedImage\s+(\S+)(.*?)\bEnd\b", text, re.S | re.I):
            body = m.group(2)
            tex = re.search(r"Texture\s*=\s*(\S+)", body)
            c = re.search(r"Left:\s*(\d+)\s+Top:\s*(\d+)\s+Right:\s*(\d+)\s+Bottom:\s*(\d+)", body)
            tw = re.search(r"TextureWidth\s*=\s*(\d+)", body)
            if not (tex and c and tw) or tw.group(1) != "512":
                continue
            l, t, r, b = map(int, c.groups())
            if min(r - l, b - t) < a.min:
                continue
            rects.setdefault(tex.group(1).lower(), []).append((m.group(1), l, t, r, b))

SIDE = {"a": "modern american army", "n": "chinese army, red star", "u": "middle east GLA militia, improvised",
        "s": "military", "c": "military"}

def prompt_for(img):
    side = img[1].lower() if len(img) > 2 else "s"
    words = re.sub(r"_(L|LF|F|S)$", "", img[2:], flags=re.I)
    words = re.sub(r"([a-z])([A-Z0-9])", r"\1 \2", words).replace("_", " ")
    return (f"{words}, {SIDE.get(side, 'military')}, real-time strategy game command icon, detailed 3d render, "
            "crisp sharp focus, high resolution, clean edges, dramatic lighting")

NEG = "blurry, soft, upscaled, jpeg artifacts, noise, text, letters, watermark, logo, lowres, deformed, cartoon"

dtype = torch.float16 if a.device == "cuda" else torch.float32
cn = ControlNetModel.from_pretrained(local("lllyasviel/control_v11f1e_sd15_tile"), torch_dtype=dtype)
pipe = StableDiffusionControlNetImg2ImgPipeline.from_pretrained(
    local("stable-diffusion-v1-5/stable-diffusion-v1-5"), controlnet=cn, torch_dtype=dtype,
    variant="fp16", safety_checker=None, requires_safety_checker=False).to(a.device)
pipe.set_progress_bar_config(disable=True)

def redraw(up, img, l, t, r, b, s):
    """the redrawn cameo at s x its atlas size, cut from the up image with context and back to its own rect"""
    x0, y0 = (PAD + l - MARGIN) * s, (PAD + t - MARGIN) * s
    x1, y1 = (PAD + r + MARGIN) * s, (PAD + b + MARGIN) * s
    crop = up.crop((x0, y0, x1, y1))
    w, h = crop.size
    gw, gh = round(w / 8) * 8, round(h / 8) * 8
    src = crop.resize((gw, gh), Image.LANCZOS)
    g = torch.Generator("cpu").manual_seed(a.seed)
    res = pipe(prompt=prompt_for(img), negative_prompt=NEG, image=src, control_image=src, strength=a.strength,
               controlnet_conditioning_scale=a.control, guidance_scale=7.0, num_inference_steps=a.steps,
               width=gw, height=gh, generator=g).images[0].resize((w, h), Image.LANCZOS)
    m = MARGIN * s
    return res.crop((m, m, w - m, h - m)), crop.crop((m, m, w - m, h - m))

want = {x.strip().lower() for x in a.images.split(",") if x.strip()}
os.makedirs(a.out, exist_ok=True)
t0 = time.time(); done = 0
proof_rows = []
for n in sorted(os.listdir(a.src)):
    leaf = n.split("~")[-1].lower().replace(".rgb.png", "")
    if not n.endswith(".rgb.png") or not fnmatch.fnmatch(leaf, a.only) or leaf not in rects:
        continue
    todo = [x for x in rects[leaf] if not want or x[0].lower() in want]
    if not todo:
        continue
    dst = os.path.join(a.out, n)
    if not a.proof and os.path.exists(dst):
        continue
    up = Image.open(os.path.join(a.src, n)).convert("RGB")
    s = up.size[0] // (512 + 2 * PAD)
    orig = None
    if a.proof:
        png = os.path.join(os.path.dirname(a.src.rstrip("\\/")), "png", n)
        orig = Image.open(png).convert("RGB") if os.path.exists(png) else None
    out = up.copy()
    for img, l, t, r, b in todo:
        new, old = redraw(up, img, l, t, r, b, s)
        out.paste(new, ((PAD + l) * s, (PAD + t) * s))
        done += 1
        print(f"{done}: {leaf} {img} ({time.time() - t0:.0f} s)", flush=True)
        if a.proof:
            o = orig.crop((PAD + l, PAD + t, PAD + r, PAD + b)).resize(old.size, Image.NEAREST) if orig else old
            proof_rows.append((img, [o, old, new]))
    if not a.proof:
        out.save(dst + ".tmp.png"); os.replace(dst + ".tmp.png", dst)
if a.proof and proof_rows:
    seen = set(); rows = []
    for img, cells in proof_rows:   # Art\ and Data\English\ copies of one atlas: show each cameo once
        if img not in seen:
            seen.add(img); rows.append(cells)
    cw, ch = rows[0][0].size
    sheet = Image.new("RGB", (cw * 3 + 8, (ch + 4) * len(rows)), (30, 30, 30))
    for i, cells in enumerate(rows):
        for k, c in enumerate(cells):
            sheet.paste(c.resize((cw, ch)), (k * (cw + 4), i * (ch + 4)))
    sheet.save(a.proof)
print(f"redrew {done} cameos, {time.time() - t0:.0f} s")
