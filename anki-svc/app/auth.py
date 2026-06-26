"""
Authentication
==============
Resolves the caller to a stable `user_id` used to key their Anki collection.

Verification strategy (mirrors backend/app/auth, kept minimal):
  1. Non-production: `X-Debug-User` header, else "dev-user" fallback.
  2. `Authorization: Bearer <jwt>` verified with SUPABASE_JWT_SECRET (HS256).
  3. Non-production with no secret: decode-without-verify (dev convenience).
  4. Otherwise → 401.

The `user_id` returned here is the partition key for the whole service: one
collection per user_id, one cluster-wide writer at a time.
"""
from __future__ import annotations

import logging

from fastapi import Header, HTTPException, status

from app.config import settings

log = logging.getLogger(__name__)

try:
    import jwt  # PyJWT
except ImportError:  # pragma: no cover
    jwt = None  # type: ignore


async def get_current_user_id(
    authorization: str | None = Header(default=None),
    x_debug_user: str | None = Header(default=None),
) -> str:
    is_prod = settings.environment == "production"

    if not is_prod and settings.dev_allow_header_auth and x_debug_user:
        return x_debug_user

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if settings.supabase_jwt_secret and jwt is not None:
            try:
                payload = jwt.decode(
                    token,
                    settings.supabase_jwt_secret,
                    algorithms=["HS256"],
                    audience="authenticated",
                )
                if sub := payload.get("sub"):
                    return sub
            except Exception as exc:  # noqa: BLE001
                log.warning("JWT verification failed: %s", exc)
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
        elif not is_prod and jwt is not None:
            try:
                payload = jwt.decode(token, options={"verify_signature": False})
                if sub := payload.get("sub"):
                    return sub
            except Exception:  # noqa: BLE001
                pass

    if not is_prod and settings.dev_allow_header_auth:
        return "dev-user"

    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "authentication required")
