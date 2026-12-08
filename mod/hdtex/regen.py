# Generative texture step of Zero Hour Online's HD textures: instead of only sharpening, Stable Diffusion
# (SD1.5 by default, SDXL with --base sdxl) redraws each texture with the upscaled original as fixed structure
# (tile ControlNet + img2img at low strength), so detail that could be there (rust, seams, rivets, leaves) is
# added. 0.35 keeps shapes; from 0.5 it starts to invent things (soldiers in a camouflage pattern). Alpha (team colour, cut-outs) never changes: the
# encode step takes it from EA's original.
#
#   python -I regen.py <up dir> <out dir> [--only <wildcard>] [--list <names.txt>] [--strength 0.35]
#                      [--max 1100] [--seed 7]
#
# <up dir> is an ESRGAN output folder of build-hdtex.ps1 (work\up-<model>\*.rgb.png, 4x of the wrap-padded
# texture); <out dir> gets the same names at the same size, so HdTex.exe encode takes it as an upscaler's
# output. Images larger than --max pixels a side are left out (8 GB of VRAM). Models: fetch-models.py.
import argparse, fnmatch, os, re, time
import torch
from PIL import Image
from diffusers import (AutoencoderKL, ControlNetModel, StableDiffusionControlNetImg2ImgPipeline,
                       StableDiffusionXLControlNetImg2ImgPipeline)

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--only", default="*"); ap.add_argument("--list", default="")
ap.add_argument("--strength", type=float, default=0.35)
ap.add_argument("--control", type=float, default=0.9)
ap.add_argument("--steps", type=int, default=30)
ap.add_argument("--max", type=int, default=1100)
ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--base", choices=["sd15", "sdxl"], default="sd15",
                help="sd15: SD 1.5 + tile ControlNet, fits 8 GB of VRAM (seconds a texture); sdxl: better, needs ~12 GB")
a = ap.parse_args()
os.environ.setdefault("HF_HOME", os.path.join(os.environ["USERPROFILE"], "GeneralsBuild", "tools", "hf"))

def local(repo):
    """the downloaded snapshot folder: loading from a folder needs no network and only the files we fetched"""
    root = os.path.join(os.environ["HF_HOME"], "hub", "models--" + repo.replace("/", "--"), "snapshots")
    return os.path.join(root, sorted(os.listdir(root))[-1])

if a.base == "sdxl":
    vae = AutoencoderKL.from_pretrained(local("madebyollin/sdxl-vae-fp16-fix"), torch_dtype=torch.float16)
    cn = ControlNetModel.from_pretrained(local("xinsir/controlnet-tile-sdxl-1.0"), torch_dtype=torch.float16)
    pipe = StableDiffusionXLControlNetImg2ImgPipeline.from_pretrained(
        local("stabilityai/stable-diffusion-xl-base-1.0"), controlnet=cn, vae=vae, torch_dtype=torch.float16, variant="fp16")
    pipe.enable_model_cpu_offload()   # 8 GB is too little for all of it: slow (minutes a texture)
else:
    cn = ControlNetModel.from_pretrained(local("lllyasviel/control_v11f1e_sd15_tile"), torch_dtype=torch.float16)
    pipe = StableDiffusionControlNetImg2ImgPipeline.from_pretrained(
        local("stable-diffusion-v1-5/stable-diffusion-v1-5"), controlnet=cn, torch_dtype=torch.float16, variant="fp16",
        safety_checker=None, requires_safety_checker=False).to("cuda")
    pipe.vae.enable_tiling()
pipe.set_progress_bar_config(disable=True)

# Zero Hour's texture names: <side><kind>..., e.g. AVCrusader (America vehicle), NBBarracks (China building),
# UIRebel (GLA infantry), CBHouse (civilian building). Side: A America, N China, U GLA, C civilian, P/T props and
# nature. Kind: V vehicle, B building, I infantry ...
KIND = {
    "v": "military vehicle, painted armour plates, panel lines, bolts, hatches, worn paint, dust and grime",
    "b": "military building, concrete, corrugated metal, bricks, windows, roof details, weathering",
    "i": "soldier uniform, fabric folds, webbing, pouches, boots",
    "p": "props, crates, barrels, sandbags, metal and wood",
    "t": "foliage, bark, leaves",
}
SIDE = {"a": "modern american military, clean painted steel", "n": "chinese army, olive drab, red star markings",
        "u": "middle east militia, rusty improvised scrap metal", "c": "civilian, everyday materials"}

def prompt_for(name):
    leaf = re.sub(r"^.*~", "", name).lower()
    side, kind = (leaf[0], leaf[1]) if len(leaf) > 2 else ("", "")
    parts = ["high resolution game texture, photorealistic materials, crisp fine detail, sharp focus"]
    if kind in KIND: parts.append(KIND[kind])
    if side in SIDE: parts.append(SIDE[side])
    return ", ".join(parts)

NEG = ("blurry, smooth, plastic, cartoon, painting, text, letters, words, watermark, logo, signature, "
       "lowres, jpeg artifacts, noise, deformed, people, faces")

names = sorted(n for n in os.listdir(a.src) if n.endswith(".rgb.png"))
if a.list:
    want = {l.strip().replace("\\", "~").lower() + ".rgb.png" for l in open(a.list) if l.strip()}
    names = [n for n in names if n.lower() in want]
names = [n for n in names if fnmatch.fnmatch(n.lower(), a.only.lower())]
os.makedirs(a.out, exist_ok=True)
done = skipped = 0
t0 = time.time()
for n in names:
    dst = os.path.join(a.out, n)
    if os.path.exists(dst):
        continue
    img = Image.open(os.path.join(a.src, n)).convert("RGB")
    w, h = img.size
    if max(w, h) > a.max or min(w, h) < 256:
        skipped += 1
        continue
    # SDXL works in multiples of 8 and best around 1024: generate at a size near that, back to w x h after
    gw, gh = max(8, round(w / 8) * 8), max(8, round(h / 8) * 8)
    src = img.resize((gw, gh), Image.LANCZOS) if (gw, gh) != (w, h) else img
    g = torch.Generator("cpu").manual_seed(a.seed)
    res = pipe(prompt=prompt_for(n), negative_prompt=NEG, image=src, control_image=src,
               strength=a.strength, controlnet_conditioning_scale=a.control, guidance_scale=5.0 if a.base == "sdxl" else 7.0,
               num_inference_steps=a.steps, width=gw, height=gh, generator=g).images[0]
    if res.size != (w, h):
        res = res.resize((w, h), Image.LANCZOS)
    res.save(dst + ".tmp.png")
    os.replace(dst + ".tmp.png", dst)
    done += 1
    print(f"{done}: {n} ({time.time() - t0:.0f} s)", flush=True)
print(f"regenerated {done}, skipped {skipped} (too large/small), {time.time() - t0:.0f} s")
