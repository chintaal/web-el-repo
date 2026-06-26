"""
Application Configuration
=========================
Centralized settings loader for the Backend service.

All configuration is loaded from environment variables at startup.
The `Settings` class uses Pydantic-Settings to validate and type-check
every variable. The `.env` file is discovered automatically:
  1. First checks for a file named `.env` in the current working directory
     (useful when running the backend from within the `backend/` folder).
  2. Falls back to a `.env` file two directories up (the project root),
     which is the standard location when using Docker Compose.

Environment profiles (managed by `scripts/switch-env.sh`):
  local      — Native dev on your machine (Postgres must be installed locally)
  docker     — Docker Compose (recommended for most development)
  production — GCP Cloud Run deployment

Key settings groups:
  DATABASE_URL          — PostgreSQL connection string (required, no default)
  UPLOAD_DIR            — Local directory for storing uploaded PDFs and splits
  GCS_BUCKET_NAME       — If set, files are also mirrored to Google Cloud Storage
  DOCUMENT_INTELLIGENCE_URL — Base URL of the DI microservice
  ALLOWED_ORIGINS       — Space-separated CORS origins (or * for all)
  LLM_DEFAULT_MODEL     — LiteLLM-compatible model string (e.g. "gemini/gemini-2.0-flash")

Related files:
  - backend/app/main.py            — reads `settings` at startup for middleware + LLM init
  - backend/app/database.py        — uses `settings.DATABASE_URL`
  - backend/app/services/storage.py — uses `settings.UPLOAD_DIR` and GCS settings
  - envs/docker.env                — Docker Compose environment template
  - scripts/switch-env.sh                  — script that copies the right template to .env
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path
from typing import Optional
import os


def _find_env_file() -> str:
    """Locate .env file: service-level first, then root-level."""
    # Check for backend/.env (when running from backend/)
    if os.path.isfile(".env"):
        return ".env"
    # Check for root .env (when running from project root)
    root_env = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
    if os.path.isfile(root_env):
        return os.path.abspath(root_env)
    return ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_find_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",  # ignore variables not defined here (e.g. FRONTEND_PORT)
    )

    # Environment mode: local | docker | production
    ENVIRONMENT: str = "local"

    # Database — no default; MUST be set via .env or environment
    DATABASE_URL: str

    # App
    APP_NAME: str = "Cogito"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8039
    BACKEND_DEBUG: bool = False
    BACKEND_WORKERS: int = 1
    BACKEND_DI_PARSE_TIMEOUT_SECONDS: int = 840
    SLOW_REQUEST_MS: int = 500

    # Database connection pool — override in production for higher concurrency
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    # Storage — local fallback; set GCS_BUCKET_NAME to use Cloud Storage
    UPLOAD_DIR: Path = Path("./uploads")
    MAX_UPLOAD_SIZE: int = 52428800  # 50MB

    # CORS — space-separated list of allowed origins, or * for all.
    # Defaults to empty so the migrate job (which doesn't serve HTTP) can start
    # without this env var; the backend service sets it explicitly.
    ALLOWED_ORIGINS: str = ""

    # Google Cloud Storage (leave empty to use local disk)
    GCS_BUCKET_NAME: Optional[str] = None
    GCP_PROJECT_ID: Optional[str] = None

    # PDF Processing
    PDF_DPI: int = 150
    PDF_QUALITY: int = 95

    # Document Intelligence — base URL of the separate parsing service (no trailing slash).
    # local: http://localhost:8040  |  docker: http://document-intelligence:8040
    # production: set by infra/gcp/deploy.sh to your Cloud Run URL (never hardcode in code).
    DOCUMENT_INTELLIGENCE_URL: Optional[str] = None

    # Direct parser sidecar URLs (used by parser-eval test route for raw outputs).
    DI_DOCLING_SERVE_URL: Optional[str] = None
    DI_MINERU_API_URL: Optional[str] = None
    DI_MINERU_BACKEND: str = "pipeline"
    DI_MINERU_PARSE_METHOD: str = "auto"

    # Anki
    DEFAULT_DECK_NAME: str = "Textbook Tools"
    ANKICONNECT_URL: str = "http://127.0.0.1:8765"

    # LLM — provider-agnostic via LiteLLM
    LLM_DEFAULT_MODEL: str = "gemini/gemini-2.0-flash"
    LLM_FALLBACK_MODEL: Optional[str] = None
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 4096
    LLM_MAX_RETRIES: int = 2
    LLM_TIMEOUT_SECONDS: int = 60
    # API keys — set whichever provider(s) you use
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None

    # ── Authentication (Supabase) ─────────────────────────────────────────────
    # SUPABASE_PROJECT_URL: full project URL, e.g. https://<ref>.supabase.co
    # The JWKS URL and issuer are derived from it automatically.
    # Leave all blank to run the backend with auth disabled (local dev only).
    SUPABASE_PROJECT_URL: Optional[str] = None
    # Server-side Supabase anon key, used only for token introspection fallback
    # when HS256 tokens are issued but no local JWT secret is configured.
    SUPABASE_ANON_KEY: Optional[str] = None
    # Optional compatibility alias (frontend-style env name) for local/docker setups.
    VITE_SUPABASE_ANON_KEY: Optional[str] = None
    # Raw JWT secret from Supabase Dashboard > Settings > API > JWT Settings.
    # Used for HS256 verification when JWKS is not configured (Supabase CLI / local).
    SUPABASE_JWT_SECRET: Optional[str] = None
    # Override JWKS URL explicitly if you need to point at a custom JWKS endpoint.
    SUPABASE_JWKS_URL_OVERRIDE: Optional[str] = None

    # Shared secret sent from Backend → DI service (X-Internal-Secret header).
    # DI rejects requests that lack this header. Set to a long random string.
    DI_INTERNAL_SECRET: Optional[str] = None

    # Static token accepted in non-production environments for CI / test suites.
    # MUST be absent (or ignored) in ENVIRONMENT=production.
    AUTH_TEST_BYPASS_TOKEN: Optional[str] = None

    # When True, all routes accept requests without a Bearer token and use a
    # default local learner. When None, auth is auto-disabled if no Supabase
    # credentials are configured (see auth_disabled property).
    AUTH_DISABLED: Optional[bool] = None

    @property
    def auth_disabled(self) -> bool:
        """True when the API should not require Supabase JWTs."""
        if self.AUTH_DISABLED is not None:
            return self.AUTH_DISABLED
        return not any(
            (
                self.SUPABASE_PROJECT_URL,
                self.SUPABASE_JWT_SECRET,
                self.SUPABASE_JWKS_URL_OVERRIDE,
            )
        )

    @property
    def SUPABASE_ISSUER(self) -> Optional[str]:
        """Derived Supabase token issuer URL."""
        if self.SUPABASE_PROJECT_URL:
            return f"{self.SUPABASE_PROJECT_URL.rstrip('/')}/auth/v1"
        return None

    @property
    def SUPABASE_JWKS_URL(self) -> Optional[str]:
        """Derived JWKS endpoint URL (or explicit override)."""
        if self.SUPABASE_JWKS_URL_OVERRIDE:
            return self.SUPABASE_JWKS_URL_OVERRIDE
        if self.SUPABASE_PROJECT_URL:
            return f"{self.SUPABASE_PROJECT_URL.rstrip('/')}/auth/v1/keys"
        return None

    @property
    def EFFECTIVE_SUPABASE_ANON_KEY(self) -> Optional[str]:
        """Prefer server env, then local compat alias from shared .env."""
        return self.SUPABASE_ANON_KEY or self.VITE_SUPABASE_ANON_KEY

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


settings = Settings()
