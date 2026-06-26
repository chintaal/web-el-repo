"""
FastAPI Auth Dependencies
=========================
Provides injectable FastAPI dependencies for authentication and authorization.

Usage in route handlers::

    from app.auth import require_auth, optional_auth, require_admin, Actor

    @router.get("/me")
    def get_me(actor: Annotated[Actor, Depends(require_auth)]) -> ...:
        ...

    @router.get("/public")
    def public_list(actor: Annotated[Actor | None, Depends(optional_auth)]) -> ...:
        ...

    @router.post("/admin-only")
    def admin_action(actor: Annotated[Actor, Depends(require_admin)]) -> ...:
        ...

Verification strategy (checked in order):
  1. TEST_BYPASS_TOKEN  — static token accepted in non-production environments only.
  2. SUPABASE_JWKS_URL  — RS256 JWKS verification (production path).
  3. SUPABASE_JWT_SECRET — HS256 secret verification (local-dev fallback).
  4. If none of the above are configured, 503 is returned.
"""
from __future__ import annotations

import logging
from typing import Annotated, Optional

import jwt
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.actor import Actor
from app.auth.jwt_verify import (
    verify_jwt_hs256,
    verify_jwt_rs256,
    verify_jwt_via_supabase_userinfo,
)
from app.auth.identity import resolve_learner, set_current_learner
from app.database import get_db

_log = logging.getLogger(__name__)

# Bearer scheme — auto_error=False so *we* control the 401 response shape.
_bearer = HTTPBearer(auto_error=False)

# Local-dev identity used when auth is disabled (no Supabase configured).
_DEFAULT_ACTOR = Actor(
    supabase_auth_id="local-dev-user",
    email="dev@localhost",
    role="authenticated",
    is_admin=True,
)


def _auth_disabled() -> bool:
    from app.config import settings

    return settings.auth_disabled


# ---------------------------------------------------------------------------
# Internal: token → Actor
# ---------------------------------------------------------------------------

def _resolve_token(token: str) -> Actor:
    """Convert a raw Bearer token string to an Actor.

    Tries each configured strategy in order. Raises ValueError on failure.
    """
    # Import here to avoid circular imports (config imports nothing from auth).
    from app.config import settings

    # ── Strategy 1: test bypass (non-production only) ────────────────────────
    if (
        settings.AUTH_TEST_BYPASS_TOKEN
        and settings.ENVIRONMENT != "production"
        and token == settings.AUTH_TEST_BYPASS_TOKEN
    ):
        _log.debug("Auth: test-bypass token accepted")
        return Actor(
            supabase_auth_id="test-bypass-user",
            email="test@textbook-tools.internal",
            role="authenticated",
            is_admin=True,  # bypass token grants admin for convenience in tests
        )

    # Resolve by JWT algorithm so mixed envs don't fail with misleading errors.
    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Malformed JWT header: {exc}") from exc

    # ── RS256 path: hosted Supabase / JWKS ───────────────────────────────────
    if alg == "RS256":
        if settings.SUPABASE_JWKS_URL and settings.SUPABASE_ISSUER:
            return verify_jwt_rs256(
                token,
                jwks_url=settings.SUPABASE_JWKS_URL,
                issuer=settings.SUPABASE_ISSUER,
            )
        raise ValueError(
            "RS256 token received but SUPABASE_PROJECT_URL (or SUPABASE_JWKS_URL_OVERRIDE) is not configured."
        )

    # ── HS256 path: local Supabase CLI / legacy project tokens ──────────────
    if alg == "HS256":
        if settings.SUPABASE_JWT_SECRET and settings.SUPABASE_ISSUER:
            return verify_jwt_hs256(
                token,
                secret=settings.SUPABASE_JWT_SECRET,
                issuer=settings.SUPABASE_ISSUER,
            )
        # Fallback: verify remotely via Supabase Auth /user when secret is unavailable.
        if settings.SUPABASE_PROJECT_URL and settings.EFFECTIVE_SUPABASE_ANON_KEY:
            return verify_jwt_via_supabase_userinfo(
                token,
                project_url=settings.SUPABASE_PROJECT_URL,
                anon_key=settings.EFFECTIVE_SUPABASE_ANON_KEY,
            )
        raise ValueError(
            "HS256 token received but SUPABASE_JWT_SECRET is not configured "
            "(and Supabase userinfo fallback is unavailable)."
        )

    raise ValueError(f"Unsupported JWT algorithm '{alg}'")

    # ── No auth configured ───────────────────────────────────────────────────
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authentication is not configured on this server. "
               "Set SUPABASE_PROJECT_URL and SUPABASE_JWT_SECRET (or SUPABASE_JWKS_URL).",
    )


# ---------------------------------------------------------------------------
# Public FastAPI dependencies
# ---------------------------------------------------------------------------

def require_auth(
    request: Request,
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials],
        Security(_bearer),
    ],
) -> Actor:
    """Require a valid Bearer JWT. Returns the resolved Actor.

    Raises:
        401 — token is missing or invalid.
    """
    if _auth_disabled():
        set_current_learner(None)
        request.state.current_learner = None
        return _DEFAULT_ACTOR

    token = credentials.credentials if credentials is not None else request.query_params.get("access_token")
    if not token:
        _log.info("Auth reject: missing bearer token path=%s", request.url.path)
        set_current_learner(None)
        request.state.current_learner = None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        set_current_learner(None)
        request.state.current_learner = None
        return _resolve_token(token)
    except HTTPException:
        raise
    except ValueError as exc:
        _log.info("Auth reject: invalid token path=%s reason=%s", request.url.path, exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def optional_auth(
    request: Request,
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials],
        Security(_bearer),
    ],
) -> Optional[Actor]:
    """Optionally verify a Bearer JWT. Returns the Actor or None if no token.

    A present-but-invalid token still raises 401 (not silently ignored).
    """
    if _auth_disabled():
        set_current_learner(None)
        request.state.current_learner = None
        return _DEFAULT_ACTOR

    token = credentials.credentials if credentials is not None else request.query_params.get("access_token")
    if not token:
        set_current_learner(None)
        request.state.current_learner = None
        return None
    try:
        return _resolve_token(token)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def require_admin(
    actor: Annotated[Actor, Depends(require_auth)],
) -> Actor:
    """Require a valid JWT **and** admin status (``app_metadata.role == "admin"``).

    Raises:
        401 — no valid token.
        403 — authenticated but not admin.
    """
    if not actor.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required.",
        )
    return actor


def require_current_learner(
    request: Request,
    actor: Annotated[Actor, Depends(require_auth)],
    db: Session = Depends(get_db),
):
    """Resolve and cache the current Learner for request-scoped ownership checks."""
    db.info["current_learner"] = None
    request.state.current_learner = None
    learner = resolve_learner(actor, db)
    set_current_learner(learner)
    request.state.current_learner = learner
    db.info["current_learner"] = learner
    return learner


def default_actor() -> Actor:
    """Return the local-dev Actor (used when auth is disabled)."""
    return _DEFAULT_ACTOR
