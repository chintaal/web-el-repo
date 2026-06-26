# ── MinerU API — lightweight CPU-only service ─────────────────────────────────
#
# Uses the pipeline backend (DocLayout-YOLO + text extraction) which runs on
# CPU without NVIDIA GPUs. VLM-based backends (vlm-auto-engine, hybrid) are
# intentionally excluded; they require CUDA and are not needed for text PDFs.
#
# Models are baked into this image so Cloud Run startup is fast and deterministic.
# (Cloud Run instances are ephemeral; runtime-first-download causes cold-start
# failures and repeated large downloads.)
#
# Updating MinerU: bump the version floor in the pip install line and rebuild:
#   docker compose build --no-cache mineru-api

FROM python:3.11-slim-bookworm

# ── System libs ───────────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        libfontconfig1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

# ── CPU PyTorch (must install before mineru to prevent CUDA torch) ─────────
# PyTorch CPU wheel is ~250 MB; the CUDA variant is ~2 GB.
RUN pip install \
        torch==2.5.1 \
        torchvision==0.20.1 \
        --index-url https://download.pytorch.org/whl/cpu

# ── MinerU ────────────────────────────────────────────────────────────────────
# `mineru[core]` installs the layout detector, paddle-ocr, and formula/table
# models needed by the pipeline backend. VLM deps are NOT pulled in.
RUN pip install 'mineru[core]>=3.0.0'

# ── Bake pipeline models into image for fast startup ─────────────────────────
# Using ModelScope avoids Hugging Face rate limiting on anonymous downloads.
RUN mkdir -p /root/.mineru \
    && MINERU_MODEL_SOURCE=modelscope mineru-models-download -s modelscope -m pipeline \
    && touch /root/.mineru/.pipeline_models_ready

# ── Entrypoint (first-run model download + server launch) ────────────────────
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
