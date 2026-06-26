#!/usr/bin/env bash
# entrypoint.sh — MinerU API first-run model download + server start.
#
# On first container start (empty /root/.mineru volume), this script downloads
# the pipeline-backend models from HuggingFace (~1.5 GB total). Subsequent
# starts skip the download because the sentinel file is already present.
#
# Environment variables honoured:
#   MINERU_PORT         Port to bind (default: 8000)
#   MINERU_MODEL_SOURCE Model source: huggingface (default) | modelscope

set -euo pipefail

SENTINEL="${HOME}/.mineru/.pipeline_models_ready"
MODEL_SOURCE="${MINERU_MODEL_SOURCE:-huggingface}"

if [ ! -f "${SENTINEL}" ]; then
    echo "[mineru-api] First start: downloading pipeline models from ${MODEL_SOURCE}…"
    echo "[mineru-api] This may take several minutes. Subsequent starts will be instant."
    mkdir -p "${HOME}/.mineru"
    mineru-models-download -s "${MODEL_SOURCE}" -m pipeline
    touch "${SENTINEL}"
    echo "[mineru-api] Pipeline models ready."
else
    echo "[mineru-api] Models already present, skipping download."
fi

PORT="${MINERU_PORT:-8000}"
echo "[mineru-api] Starting API server on 0.0.0.0:${PORT}"
exec mineru-api \
    --host 0.0.0.0 \
    --port "${PORT}" \
    "$@"
