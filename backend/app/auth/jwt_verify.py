"""
JWT Verification
================
JWKS-backed RS256 verification (production path) with an HS256 fallback for
local development when a raw Supabase JWT secret is provided.

Design decisions:
  - JWKS keys are fetched once at startup and cached in memory for 1 hour.
  - On a verification failure caused by an unknown ``kid``, the cache is force-
    refreshed once (Supabase may have rotated keys).
  - All five required claim checks are enforced: signature, alg, exp, aud, iss.
  - Only RS256 (JWKS) and HS256 (secret) algorithms are accepted. Any other alg
    in the JWT header is rejected to prevent algorithm-confusion attacks.

Thread safety: The JWKS cache uses a threading.Lock so it is safe to use from
concurrent uvicorn workers (even though they are async, httpx.get is blocking
and must not race to re-fetch).
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Optional

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm

from app.auth.actor import Actor

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# JWKS cache
# ---------------------------------------------------------------------------

class _JWKSCache:
    """Thread-safe, lazy-loaded JWKS key store.

    Keys are indexed by ``kid`` (key ID). The cache is refreshed at most once
    per ``_TTL`` seconds, or immediately when a ``kid`` mismatch is detected.
    """

    _TTL: float = 3600.0  # refresh every hour

    def __init__(self) -> None:
        self._keys: dict[str, object] = {}
        self._lock = threading.Lock()
        self._last_fetched: float = 0.0

    def get_key(self, kid: str, jwks_url: str) -> Optional[object]:
        """Return the public key for *kid*, fetching JWKS if needed.

        Returns None if no key with that ``kid`` exists after (re-)fetching.
        """
        with self._lock:
            if not self._keys or time.monotonic() - self._last_fetched > self._TTL:
                self._refresh(jwks_url)
            key = self._keys.get(kid)
            if key is None:
                # Unknown kid — Supabase may have rotated keys; force refresh once.
                self._refresh(jwks_url)
                key = self._keys.get(kid)
            return key

    def invalidate(self) -> None:
        """Force the next lookup to re-fetch JWKS."""
        with self._lock:
            self._last_fetched = 0.0

    def _refresh(self, jwks_url: str) -> None:
        """Fetch JWKS from *jwks_url* and update the cache.  Caller must hold the lock."""
        try:
            resp = httpx.get(jwks_url, timeout=10.0)
            resp.raise_for_status()
            data = resp.json()
            new_keys: dict[str, object] = {}
            for k in data.get("keys", []):
                # Accept keys that are "sig" use, or where "use" is absent.
                if k.get("use", "sig") != "sig":
                    continue
                kid = k.get("kid")
                if kid is None:
                    continue
                try:
                    new_keys[kid] = RSAAlgorithm.from_jwk(k)
                except Exception as exc:  # noqa: BLE001
                    _log.warning("Failed to parse JWK kid=%s: %s", kid, exc)
            self._keys = new_keys
            self._last_fetched = time.monotonic()
            _log.info("JWKS refreshed from %s — %d key(s) loaded", jwks_url, len(self._keys))
        except Exception as exc:  # noqa: BLE001
            _log.error("JWKS fetch failed (%s): %s", jwks_url, exc)
            # Keep stale keys rather than wiping them; this prevents a temporary
            # network blip from locking everyone out.


_jwks_cache = _JWKSCache()


# ---------------------------------------------------------------------------
# Public verification functions
# ---------------------------------------------------------------------------

def verify_jwt_rs256(
    token: str,
    *,
    jwks_url: str,
    issuer: str,
    audience: str = "authenticated",
) -> Actor:
    """Verify a Supabase RS256 JWT against the project's JWKS endpoint.

    Raises:
        ValueError: on any validation failure (expired, wrong iss, bad signature, …).
    """
    try:
        header = jwt.get_unverified_header(token)
    except jwt.DecodeError as exc:
        raise ValueError(f"Malformed JWT header: {exc}") from exc

    alg = header.get("alg", "")
    if alg != "RS256":
        raise ValueError(f"Expected RS256 algorithm, got '{alg}'")

    kid = header.get("kid")
    if not kid:
        raise ValueError("JWT header is missing 'kid'")

    public_key = _jwks_cache.get_key(kid, jwks_url)
    if public_key is None:
        raise ValueError(f"No JWKS key found for kid='{kid}'")

    try:
        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise ValueError("JWT has expired")
    except jwt.InvalidAudienceError:
        raise ValueError(f"JWT audience mismatch (expected '{audience}')")
    except jwt.InvalidIssuerError:
        raise ValueError(f"JWT issuer mismatch (expected '{issuer}')")
    except jwt.InvalidTokenError as exc:
        raise ValueError(f"JWT validation failed: {exc}") from exc

    return _extract_actor(payload)


def verify_jwt_hs256(
    token: str,
    *,
    secret: str,
    issuer: str,
    audience: str = "authenticated",
) -> Actor:
    """Verify a Supabase JWT using the raw JWT secret (HS256 — local dev only).

    Supabase signs local-dev JWTs with HS256 when using the Supabase CLI.
    This path should NOT be used in production; prefer JWKS.

    Raises:
        ValueError: on any validation failure.
    """
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise ValueError("JWT has expired")
    except jwt.InvalidAudienceError:
        raise ValueError(f"JWT audience mismatch (expected '{audience}')")
    except jwt.InvalidIssuerError:
        raise ValueError(f"JWT issuer mismatch (expected '{issuer}')")
    except jwt.InvalidTokenError as exc:
        raise ValueError(f"JWT validation failed: {exc}") from exc

    return _extract_actor(payload)


def verify_jwt_via_supabase_userinfo(
    token: str,
    *,
    project_url: str,
    anon_key: str,
) -> Actor:
    """Validate a JWT by asking Supabase Auth `/auth/v1/user`.

    This fallback supports environments where Supabase emits HS256 access tokens
    but the backend does not have `SUPABASE_JWT_SECRET` available.
    """
    url = f"{project_url.rstrip('/')}/auth/v1/user"
    headers = {
        "Authorization": f"Bearer {token}",
        "apikey": anon_key,
    }
    try:
        resp = httpx.get(url, headers=headers, timeout=10.0)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Supabase userinfo validation failed: {exc}") from exc
    if resp.status_code != 200:
        detail: str
        try:
            body = resp.json()
            detail = body.get("msg") or body.get("error_description") or body.get("error") or str(body)
        except Exception:  # noqa: BLE001
            detail = resp.text[:200] if resp.text else f"HTTP {resp.status_code}"
        raise ValueError(f"Supabase userinfo rejected token: {detail}")
    try:
        payload = resp.json()
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Supabase userinfo returned invalid JSON: {exc}") from exc

    sub = payload.get("id")
    if not sub:
        raise ValueError("Supabase userinfo response missing user id")
    email = payload.get("email", "")
    role = payload.get("role", "authenticated")
    app_metadata = payload.get("app_metadata", {}) or {}
    is_admin = app_metadata.get("role") == "admin"
    return Actor(
        supabase_auth_id=sub,
        email=email,
        role=role,
        is_admin=is_admin,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _extract_actor(payload: dict) -> Actor:
    """Build an Actor from a decoded (trusted) JWT payload."""
    sub: str = payload["sub"]
    email: str = payload.get("email") or payload.get("user_metadata", {}).get("email", "")
    role: str = payload.get("role", "authenticated")
    app_metadata: dict = payload.get("app_metadata", {})
    is_admin: bool = app_metadata.get("role") == "admin"
    return Actor(
        supabase_auth_id=sub,
        email=email,
        role=role,
        is_admin=is_admin,
    )
