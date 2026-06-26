"""Centralized service settings, loaded from environment / .env."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All tunables live here — never read os.environ ad-hoc elsewhere."""

    # ── HTTP server ──────────────────────────────────────────────────────────
    DI_HOST: str = "0.0.0.0"
    DI_PORT: int = 8040
    DI_DEBUG: bool = False
    DI_ALLOWED_ORIGINS: str = "*"  # space-separated; matches backend convention

    # ── Workspace ────────────────────────────────────────────────────────────
    DI_TEMP_DIR: Path = Path("./temp")
    DI_CACHE_DIR: Path = Path("./cache")
    DI_KEEP_TEMP: bool = False
    DI_MAX_UPLOAD_SIZE: int = 200 * 1024 * 1024  # 200 MB — textbooks are big

    # ── Parser toggles ───────────────────────────────────────────────────────
    # Enable flags are advisory: the registry still probes for the underlying
    # service URL and degrades gracefully if it isn't reachable.
    DI_DOCLING_ENABLED: bool = True
    DI_MINERU_ENABLED: bool = True
    DI_TESSERACT_ENABLED: bool = True

    # ── External parser service URLs ─────────────────────────────────────────
    # Docling and MinerU run in their own containers and are reached over HTTP.
    # Leave unset (None) to mark the parser as unavailable (DI service will log
    # a warning and fall back to geometry-only analysis).
    DI_DOCLING_SERVE_URL: Optional[str] = None  # e.g. http://docling-serve:5001
    DI_MINERU_API_URL: Optional[str] = None      # e.g. http://mineru-api:8000

    # MinerU backend selection.  ``pipeline`` runs on CPU without a GPU.
    # Use ``hybrid-auto-engine`` when a CUDA-capable GPU is available.
    DI_MINERU_BACKEND: str = "pipeline"
    # Parse method: ``auto`` selects txt/ocr automatically; ``txt`` skips OCR
    # (faster for text-layer PDFs such as textbooks).
    DI_MINERU_PARSE_METHOD: str = "auto"

    # Per-parser timeouts (seconds). Textbooks can take a while.
    DI_DOCLING_TIMEOUT: int = 600
    DI_MINERU_TIMEOUT: int = 900
    DI_TESSERACT_TIMEOUT: int = 600
    DI_GEOMETRY_TIMEOUT: int = 120

    # Render DPI for fallback page rasterization (Tesseract input, etc.)
    DI_RENDER_DPI: int = 200

    # OCR is expensive — only trigger when the embedded text layer is weaker
    # than this character density (chars per page) on average.
    DI_OCR_TRIGGER_CHARS_PER_PAGE: int = 50

    # ── Tesseract config ─────────────────────────────────────────────────────
    DI_TESSERACT_CMD: Optional[str] = None  # auto-detect if None
    DI_TESSERACT_LANG: str = "eng"

    # ── Confidence weights ───────────────────────────────────────────────────
    DI_HEADING_AGREEMENT_WEIGHT: float = 0.4
    DI_HEADING_NUMBERING_WEIGHT: float = 0.3
    DI_HEADING_GEOMETRY_WEIGHT: float = 0.3

    # ── Internal auth ────────────────────────────────────────────────────────
    # Shared secret for Backend → DI communication.
    # All requests to DI (except /health and /ready) must carry:
    #   X-Internal-Secret: <this value>
    # Leave empty to disable the check (local dev without Backend involved).
    # Must be set in production; generated with: python -c "import secrets; print(secrets.token_hex(32))"
    DI_INTERNAL_SECRET: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def allowed_origins_list(self) -> list[str]:
        if self.DI_ALLOWED_ORIGINS.strip() == "*":
            return ["*"]
        return [o for o in self.DI_ALLOWED_ORIGINS.split() if o]


settings = Settings()
