"""Download the two model assets needed for local execution."""
from pathlib import Path
from urllib.request import urlretrieve

from huggingface_hub import snapshot_download

root = Path(__file__).resolve().parent / "models"
root.mkdir(exist_ok=True)
snapshot_download(
    repo_id="stable-diffusion-v1-5/stable-diffusion-inpainting",
    revision="8a4288a76071f7280aedbdb3253bdb9e9d5d84bb",
    local_dir=root / "inpainting",
    allow_patterns=[
        "model_index.json", "scheduler/*.json", "tokenizer/*", "text_encoder/config.json",
        "text_encoder/model.fp16.safetensors", "unet/config.json", "vae/config.json",
        "unet/*.fp16.safetensors", "vae/*.fp16.safetensors",
    ],
)
urlretrieve(
    "https://storage.googleapis.com/mediapipe-models/image_segmenter/"
    "selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite",
    root / "selfie-model.tflite",
)
