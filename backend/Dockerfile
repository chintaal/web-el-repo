# syntax=docker/dockerfile:1
# ── Stage 1: Build dependencies ──────────────────────────────────────────────
# Pin bookworm explicitly — python:3.12-slim now resolves to trixie which has
# less stable mirrors and slower arm64 builds.
FROM python:3.12-slim-bookworm AS builder

WORKDIR /app

# Increase socket timeout for pip/poetry: Docker Desktop VM networking can be
# slow downloading large binary wheels (opencv ~80MB, pillow, scikit-learn…).
# PIP_DEFAULT_TIMEOUT sets the per-chunk socket timeout, not total transfer time.
ENV PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=5

# Install poetry; pip download cache persists between builds via BuildKit.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install poetry

# Copy only the dependency manifest. Layer is invalidated only when deps change.
COPY pyproject.toml ./

# Install production dependencies. Every package in pyproject.toml ships a
# pre-built arm64 binary wheel (PyMuPDF ≥1.22 bundles MuPDF, OpenCV ships
# headless wheels, Pillow/NumPy/scikit-learn all have manylinux arm64 wheels).
# No gcc, g++, libmupdf-dev, or any other build tool is needed.
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=cache,target=/root/.cache/pypoetry \
    poetry config virtualenvs.create false \
    && poetry install --no-interaction --no-ansi --no-root --only main

# ── Stage 2: Runtime ─────────────────────────────────────────────────────────
FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

# libglib2.0-0: required by the opencv-python-headless wheel at runtime.
# APT cache mounts keep downloaded .deb files out of the image layer while
# avoiding re-downloads on subsequent builds.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
        libglib2.0-0

# Copy installed Python packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY . .

# Use /tmp/uploads so writes work on read-only container filesystems (Cloud Run)
RUN mkdir -p /tmp/uploads

# Run as non-root user for security
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser:appuser /app /tmp/uploads
USER appuser

ENV BACKEND_PORT=8039
EXPOSE ${BACKEND_PORT}

CMD uvicorn app.main:app --host 0.0.0.0 --port ${BACKEND_PORT} --workers ${BACKEND_WORKERS:-1}
