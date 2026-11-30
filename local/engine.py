"""Local hair segmentation and Stable Diffusion inpainting."""
from io import BytesIO
import base64
import warnings

from ai_edge_litert.interpreter import Interpreter
from diffusers import StableDiffusionInpaintPipeline
import cv2
import numpy as np
from PIL import Image, ImageChops, ImageFilter, ImageOps
import torch

SIDE = 384
Image.MAX_IMAGE_PIXELS = 25_000_000


class Engine:
    def __init__(self, model_dir, segmenter, bf16):
        torch.set_num_threads(2)
        self.segmenter = Interpreter(model_path=str(segmenter), num_threads=2)
        self.segmenter.allocate_tensors()
        self.pipeline = StableDiffusionInpaintPipeline.from_pretrained(
            model_dir, variant="fp16", torch_dtype=torch.bfloat16 if bf16 else torch.float32,
            local_files_only=True, safety_checker=None, feature_extractor=None,
            requires_safety_checker=False,
        )
        self.pipeline.set_progress_bar_config(disable=True)

    def labels(self, image):
        resized = image.resize((256, 256), Image.Resampling.BILINEAR)
        pixels = np.asarray(resized, dtype=np.float32) / 127.5 - 1
        self.segmenter.set_tensor(self.segmenter.get_input_details()[0]["index"], pixels[None])
        self.segmenter.invoke()
        return self.segmenter.get_tensor(self.segmenter.get_output_details()[0]["index"])[0].argmax(axis=-1)

    @staticmethod
    def read_photo(data):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(data)) as photo:
                    if photo.format not in {"JPEG", "PNG", "WEBP"}:
                        raise ValueError("JPEG・PNG・WebPの写真を使ってください。")
                    photo = ImageOps.exif_transpose(photo).convert("RGB")
        except (OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
            raise ValueError("画像を開けません。25メガピクセル以下の写真を使ってください。") from exc
        return ImageOps.pad(photo, (SIDE, SIDE), color=(230, 230, 230))

    def reference_features(self, data):
        photo = self.read_photo(data)
        labels = self.labels(photo)
        hair = self.hair_mask(labels)
        bounds = hair.getbbox()
        if not bounds:
            raise ValueError("髪型写真から髪を検出できません。髪全体が写った写真を選んでください。")
        red, green, blue = np.median(np.asarray(photo)[np.asarray(hair) > 0], axis=0)
        brightness = (red + green + blue) / 3
        color = "black" if brightness < 50 else "dark brown" if brightness < 100 else "medium brown"
        if brightness >= 155:
            color = "light blonde" if red - blue > 28 else "gray"
        face_rows = np.where((labels == 3).any(axis=1))[0]
        length = None
        if face_rows.size > 12:
            chin = face_rows[-1] * SIDE / labels.shape[0]
            face_height = face_rows.size * SIDE / labels.shape[0]
            ratio = (bounds[3] - chin) / face_height
            length = "short" if ratio < -.25 else "bob" if ratio < .2 else "medium" if ratio < .75 else "long"
        return length, color

    def prepare(self, data):
        original = self.read_photo(data)
        labels = self.labels(original)
        hair = self.hair_mask(labels)
        face = (labels == 3).astype(np.uint8)
        contours = cv2.findContours(face, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
        if not hair.getbbox() or not contours or cv2.contourArea(max(contours, key=cv2.contourArea)) < 300:
            raise ValueError("顔と髪を検出できません。正面から、頭全体がはっきり写った写真を選んでください。")
        # Fill gaps around eyes and lips, then give the detected facial contour a small margin.
        hull = cv2.convexHull(max(contours, key=cv2.contourArea))
        face.fill(0)
        cv2.fillConvexPoly(face, hull, 255)
        protected = Image.fromarray(face).resize(original.size, Image.Resampling.NEAREST)
        protected = protected.filter(ImageFilter.MaxFilter(5))
        edit = ImageChops.subtract(hair.filter(ImageFilter.MaxFilter(37)), protected)
        return original, hair, protected, edit

    @staticmethod
    def hair_mask(labels):
        binary = (labels == 1).astype(np.uint8)
        count, components, stats, _ = cv2.connectedComponentsWithStats(binary)
        if count == 1:
            return Image.new("L", (SIDE, SIDE))
        largest = 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
        mask = Image.fromarray(np.where(components == largest, 255, 0).astype(np.uint8))
        return mask.resize((SIDE, SIDE), Image.Resampling.NEAREST)

    def generate(self, prepared, style, seed, hair_color, texture_hint):
        original, old_hair, protected, edit = prepared
        # Allow longer silhouettes to extend below the current haircut, alongside the face.
        if any(tag in style.tags for tag in ("medium", "long")):
            left, top, right, bottom = old_hair.getbbox()
            expanded = Image.new("L", original.size)
            expanded.paste(255, (max(0, left - 22), top, min(SIDE, right + 22), min(SIDE, bottom + 110)))
            edit = ImageChops.subtract(ImageChops.lighter(edit, expanded), protected)
        with torch.inference_mode():
            generated = self.pipeline(
                prompt=(f"Natural photorealistic haircut portrait, {style.prompt.replace('chestnut ', '')}, "
                        f"{hair_color} hair, {texture_hint}, realistic hair strands"),
                negative_prompt="wig, cartoon, watermark, text, logo, outline, signature, headset, hair clips",
                image=original, mask_image=edit, height=SIDE, width=SIDE,
                num_inference_steps=12, guidance_scale=7,
                generator=torch.Generator(device="cpu").manual_seed(seed),
            ).images[0]
        new_hair = self.hair_mask(self.labels(generated))
        if not new_hair.getbbox():
            raise ValueError("候補画像から髪を検出できませんでした。別の写真でお試しください。")
        region = ImageChops.lighter(old_hair, new_hair)
        alpha = region.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.5))
        alpha = ImageChops.subtract(ImageChops.multiply(alpha, edit), protected)
        result = Image.composite(generated, original, alpha)
        difference = ImageChops.difference(original, result)
        if not difference.getbbox():
            raise ValueError("髪型を変更できませんでした。別の写真でお試しください。")
        assert all(not ImageChops.multiply(channel, protected).getbbox() for channel in difference.split())
        output = BytesIO()
        result.save(output, format="PNG")
        return base64.b64encode(output.getvalue()).decode("ascii")
