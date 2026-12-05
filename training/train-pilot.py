"""Run a small noncommercial HairCS pilot on the existing inpainting UNet."""
from argparse import ArgumentParser
from collections import defaultdict
import csv
from io import BytesIO
import json
from random import Random
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageOps
import torch
from diffusers import DDPMScheduler, StableDiffusionInpaintPipeline
from diffusers.utils import convert_state_dict_to_diffusers
from peft import LoraConfig, get_peft_model_state_dict

parser = ArgumentParser(description=__doc__)
parser.add_argument("--source", required=True, type=Path, help="Path containing renders.zip and labels.csv")
parser.add_argument("--model", required=True, type=Path, help="Local Stable Diffusion inpainting checkpoint")
parser.add_argument("--output", required=True, type=Path, help="Directory to write pilot weights and metrics")
parser.add_argument("--train-per-class", type=int, default=3)
parser.add_argument("--holdout-per-class", type=int, default=1)
args = parser.parse_args()
if args.train_per_class < 1 or args.holdout_per_class < 1:
    parser.error("training and holdout counts must be positive")
source, model, out = args.source, args.model, args.output
out.mkdir(parents=True, exist_ok=True)
torch.set_num_threads(2)
torch.manual_seed(12)
dtype = torch.bfloat16
pipe = StableDiffusionInpaintPipeline.from_pretrained(
    model, variant="fp16", torch_dtype=dtype, local_files_only=True, safety_checker=None,
    feature_extractor=None, requires_safety_checker=False,
)
scheduler = DDPMScheduler.from_config(pipe.scheduler.config)
for component in [pipe.vae, pipe.text_encoder, pipe.unet]:
    component.requires_grad_(False)
    component.eval()
pipe.unet.add_adapter(LoraConfig(r=4, lora_alpha=4, target_modules=["to_k", "to_v"]))
trainable = [p for p in pipe.unet.parameters() if p.requires_grad]
for parameter in trainable:
    parameter.data = parameter.data.float()
optimizer = torch.optim.AdamW(trainable, lr=1e-4)

labels = defaultdict(list)
with (source / "labels.csv").open(newline="") as file:
    for row in csv.DictReader(file):
        labels[row["class"]].append(int(row["number"]))
minimum = args.train_per_class + args.holdout_per_class
labels = {key: ids for key, ids in labels.items() if len(ids) >= minimum}
if not labels:
    parser.error("no category has enough images for separate training and validation")
split = Random(12)
train_ids = []
test_ids = []
for category, ids in sorted(labels.items()):
    chosen = split.sample(ids, minimum)
    train_ids.extend((category, i) for i in chosen[:args.train_per_class])
    test_ids.extend((category, i) for i in chosen[args.train_per_class:])
split.shuffle(train_ids)
captions = {key: f"front view of a synthetic mannequin, {key} curly hairstyle" for key in labels}

def build_examples(archive, items):
    result = []
    for category, index in items:
        with archive.open(f"{index:04}.png") as stream:
            photo = Image.open(BytesIO(stream.read())).convert("RGB")
        w, h = photo.size
        crop = photo.crop((int(.40*w), int(.27*h), int(.59*w), int(.68*h)))
        crop = ImageOps.fit(ImageOps.grayscale(crop).convert("RGB"), (128, 128))
        pixels = torch.from_numpy(np.asarray(crop).copy()).permute(2, 0, 1).unsqueeze(0).to(dtype) / 127.5 - 1
        mask = torch.ones((1, 1, 128, 128), dtype=dtype)
        mask[:, :, 58:, 47:81] = 0
        ids = pipe.tokenizer(captions[category], padding="max_length", max_length=pipe.tokenizer.model_max_length,
                             truncation=True, return_tensors="pt").input_ids
        with torch.no_grad():
            target = pipe.vae.encode(pixels).latent_dist.mode() * pipe.vae.config.scaling_factor
            masked = pipe.vae.encode(pixels * (1 - mask)).latent_dist.mode() * pipe.vae.config.scaling_factor
            embedding = pipe.text_encoder(ids)[0]
        small_mask = torch.nn.functional.interpolate(mask, size=target.shape[-2:])
        result.append((target, masked, small_mask, embedding))
    return result

def loss(example, rng):
    target, masked, mask, embedding = example
    noise = torch.randn(target.shape, generator=rng).to(dtype)
    step = torch.randint(scheduler.config.num_train_timesteps, (1,), generator=rng)
    noisy = scheduler.add_noise(target, noise, step)
    prediction = pipe.unet(torch.cat([noisy, mask, masked], dim=1), step, encoder_hidden_states=embedding).sample
    return torch.nn.functional.mse_loss(prediction.float(), noise.float())

def evaluate(examples):
    rng = torch.Generator().manual_seed(107)
    with torch.no_grad():
        return sum(float(loss(example, rng)) for example in examples) / len(examples)

with ZipFile(source / "renders.zip") as archive:
    train = build_examples(archive, train_ids)
    test = build_examples(archive, test_ids)

before = evaluate(test)
rng = torch.Generator().manual_seed(93)
print(f"Holdout before: {before:.5f}; trainable parameters: {sum(p.numel() for p in trainable)}", flush=True)
for i, example in enumerate(train, 1):
    optimizer.zero_grad()
    error = loss(example, rng)
    error.backward()
    optimizer.step()
    print(f"Step {i}/{len(train)}: {error.item():.5f}", flush=True)
after = evaluate(test)
weights = convert_state_dict_to_diffusers(get_peft_model_state_dict(pipe.unet))
pipe.save_lora_weights(out, unet_lora_layers=weights)
results = dict(train_ids=train_ids, test_ids=test_ids, resolution=128, holdout_before=before, holdout_after=after)
(out / "metrics.json").write_text(json.dumps(results, indent=2))
print(results, flush=True)
