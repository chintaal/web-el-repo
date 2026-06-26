# syntax=docker/dockerfile:1
# ─── Document Intelligence service image ──────────────────────────────────────
# This image runs the DI orchestration layer (geometry, OCR fallback, fusion,
# semantic reconstruction). It does NOT contain Docling or MinerU — those run
# in their own containers (docling-serve and mineru-api) and are called via HTTP.
#
# The image is intentionally lightweight: no torch, no transformers.

# ── Stage 1: builder ─────────────────────────────────────────────────────────
FROM python:3.11-slim-bookworm AS builder

WORKDIR /app

ENV PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=5 \
    POETRY_VIRTUALENVS_CREATE=false

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        git \
        curl

RUN --mount=type=cache,target=/root/.cache/pip \
    pip install poetry

COPY pyproject.toml ./

# Install only the lean main dependencies (no heavy parser extras).
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=cache,target=/root/.cache/pypoetry \
    poetry install --no-interaction --no-ansi --no-root --only main

# ── Stage 2: runtime ─────────────────────────────────────────────────────────
FROM python:3.11-slim-bookworm AS runtime

WORKDIR /app

# Runtime system libs:
#   * tesseract-ocr + eng traineddata     → OCR fallback
#   * libgl1, libglib2.0-0                → opencv + Pillow
#   * poppler-utils                       → optional rendering helpers
#   * libgomp1                            → torch / onnxruntime
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Application source
COPY di ./di
COPY README.md pyproject.toml ./

# Workspace + cache dirs
RUN mkdir -p /tmp/di-temp /tmp/di-cache

ENV DI_TEMP_DIR=/tmp/di-temp \
    DI_CACHE_DIR=/tmp/di-cache \
    DI_PORT=8040 \
    HF_HOME=/tmp/hf-cache \
    TRANSFORMERS_CACHE=/tmp/hf-cache \
    PYTHONUNBUFFERED=1

# Non-root for security
RUN adduser --disabled-password --gecos "" diuser \
    && chown -R diuser:diuser /app /tmp/di-temp /tmp/di-cache
USER diuser

EXPOSE 8040

# Use a single worker by default — each parser keeps loaded models in memory
# and concurrency is best handled by horizontal scaling.
CMD ["sh", "-c", "uvicorn di.main:app --host 0.0.0.0 --port ${DI_PORT}"]
