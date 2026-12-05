#!/bin/sh
set -eu
: "${HAIR_PUBLIC_ORIGIN:?Set the HTTPS URL of the cloud server}"
export HF_HOME="${HF_HOME:-$PWD/local/models/.cache/huggingface}"
if [ ! -f local/models/.download-complete ]; then
  python local/download_models.py
  touch local/models/.download-complete
fi
exec python local/serve.py --model-dir local/models/inpainting \
  --segmenter local/models/selfie-model.tflite --public-origin "$HAIR_PUBLIC_ORIGIN" --daily-limit "${HAIR_DAILY_LIMIT:-10}"
