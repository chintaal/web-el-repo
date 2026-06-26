"""
Auth Package
============
Production-grade JWT authentication for the Textbook Tools backend.

All authentication flows through Supabase Auth. The backend never issues tokens;
it only verifies them.

Exports:
  require_auth     — FastAPI dependency: raises 401 if token is absent or invalid
  optional_auth    — FastAPI dependency: returns Actor | None (for public endpoints)
  require_admin    — FastAPI dependency: raises 403 if actor is not admin
  resolve_learner  — Service helper: upsert Learner row from Actor

Architecture notes:
  - JWKS (RS256) is the production path: keys are fetched from Supabase once and cached.
  - SUPABASE_JWT_SECRET (HS256) is the local-dev fallback when JWKS is not available.
  - AUTH_TEST_BYPASS_TOKEN enables a static token for CI/test environments only (never production).
  - The DI service is NOT user-facing; it uses X-Internal-Secret, not Supabase JWTs.

See docs/AUTH_ARCHITECTURE.md for the full design.
"""

from app.auth.actor import Actor
from app.auth.dependencies import (
    optional_auth,
    require_admin,
    require_auth,
    require_current_learner,
)
from app.auth.identity import get_current_learner, resolve_learner

__all__ = [
    "Actor",
    "get_current_learner",
    "optional_auth",
    "require_admin",
    "require_auth",
    "require_current_learner",
    "resolve_learner",
]
