"""
anki-svc configuration
======================
Environment-driven settings for the Anki wrapper microservice. Mirrors the
conventions used by the other Textbook Tools microservices (FastAPI + pydantic settings,
ENVIRONMENT-gated behaviour, GCS for object storage on Cloud Run).

See repo_audit/ANKI_MIGRATION_PLAN.md for the architecture this serves.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # local | docker | production
    environment: str = "local"

    # Where per-user collections live on local/ephemeral disk.
    # Layout: {data_dir}/collections/{user_id}/collection.anki2 (+ .media/)
    data_dir: str = "./data"

    # Object storage (production, Cloud Run ephemeral disk). When set, the
    # storage layer downloads/uploads collections to GCS around each session.
    # Phase 1 ships local-only; this is the documented extension point.
    gcs_bucket_name: str | None = None

    # CORS — comma-separated origins; "*" for dev.
    cors_origins: str = "*"

    # Supabase auth (same Actor model as backend/). When the secret/JWKS is set,
    # the Bearer token is verified; otherwise dev fallbacks apply (non-prod only).
    supabase_jwt_secret: str | None = None
    supabase_jwks_url: str | None = None
    # In non-production, allow X-Debug-User header / "dev-user" fallback.
    dev_allow_header_auth: bool = True

    # Collection-session manager (see ANKI_MIGRATION_PLAN.md §2).
    # Max simultaneously-open collections in this process before LRU eviction.
    max_open_collections: int = 50


settings = Settings()
