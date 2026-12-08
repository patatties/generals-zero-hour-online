# Downloads the models of the generative texture step (mod/hdtex/regen.py) into the Hugging Face cache
# (HF_HOME, default %USERPROFILE%\GeneralsBuild\tools\hf): SDXL base 1.0 (fp16 files only), the SDXL tile
# ControlNet by xinsir and the fp16-safe SDXL VAE. About 10 GB. Never into the repository.
import os
from huggingface_hub import snapshot_download

os.environ.setdefault("HF_HOME", os.path.join(os.environ["USERPROFILE"], "GeneralsBuild", "tools", "hf"))

snapshot_download("stabilityai/stable-diffusion-xl-base-1.0", allow_patterns=[
    "model_index.json", "scheduler/*", "tokenizer/*", "tokenizer_2/*",
    "text_encoder/config.json", "text_encoder/model.fp16.safetensors",
    "text_encoder_2/config.json", "text_encoder_2/model.fp16.safetensors",
    "unet/config.json", "unet/diffusion_pytorch_model.fp16.safetensors",
    "vae/config.json"])
snapshot_download("xinsir/controlnet-tile-sdxl-1.0", allow_patterns=["config.json", "diffusion_pytorch_model.safetensors"])
snapshot_download("madebyollin/sdxl-vae-fp16-fix", allow_patterns=["config.json", "diffusion_pytorch_model.safetensors"])
print("models ready in", os.environ["HF_HOME"])
