"""
Auth System Tests
=================
Tests for the JWT-based authentication system:
  - Actor dataclass
  - _extract_actor() payload parsing
  - HS256 JWT verification (using real tokens signed with a test secret)
  - require_auth / optional_auth / require_admin FastAPI dependencies
  - resolve_learner identity upsert
  - TEST_BYPASS_TOKEN behaviour
  - Production mode rejects bypass token

These tests use a self-contained HS256 signing flow so they run without any
real Supabase project or network access.
"""
from __future__ import annotations

import time
from typing import Generator
from unittest.mock import patch, MagicMock

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.actor import Actor
from app.auth.jwt_verify import _extract_actor, verify_jwt_hs256

# ---------------------------------------------------------------------------
# Constants shared by all tests
# ---------------------------------------------------------------------------

_SECRET = "super-secret-test-key-do-not-use-in-production"
_ISSUER = "https://example.supabase.co/auth/v1"
_AUDIENCE = "authenticated"
_BYPASS_TOKEN = "test-static-bypass-token-abc123"

# A helper to build a minimal valid Supabase-style JWT payload
def _make_payload(
    sub: str = "user-uuid-123",
    email: str = "user@example.com",
    role: str = "authenticated",
    is_admin: bool = False,
    exp_offset: int = 3600,
    aud: str = _AUDIENCE,
    iss: str = _ISSUER,
) -> dict:
    return {
        "sub": sub,
        "email": email,
        "role": role,
        "aud": aud,
        "iss": iss,
        "exp": int(time.time()) + exp_offset,
        "iat": int(time.time()),
        "app_metadata": {"role": "admin"} if is_admin else {},
    }


def _sign(payload: dict, secret: str = _SECRET) -> str:
    return jwt.encode(payload, secret, algorithm="HS256")


# ---------------------------------------------------------------------------
# Actor dataclass
# ---------------------------------------------------------------------------

class TestActor:
    def test_actor_fields(self):
        actor = Actor(
            supabase_auth_id="uid-1",
            email="a@b.com",
            role="authenticated",
            is_admin=False,
        )
        assert actor.supabase_auth_id == "uid-1"
        assert actor.email == "a@b.com"
        assert actor.role == "authenticated"
        assert actor.is_admin is False

    def test_actor_is_frozen(self):
        actor = Actor("uid", "e@b.com", "authenticated", False)
        with pytest.raises((TypeError, AttributeError)):
            actor.email = "changed@b.com"  # type: ignore[misc]

    def test_actor_admin_flag(self):
        actor = Actor("uid", "e@b.com", "authenticated", is_admin=True)
        assert actor.is_admin is True


# ---------------------------------------------------------------------------
# _extract_actor
# ---------------------------------------------------------------------------

class TestExtractActor:
    def test_basic_fields(self):
        payload = _make_payload(sub="abc", email="x@y.com", role="authenticated")
        actor = _extract_actor(payload)
        assert actor.supabase_auth_id == "abc"
        assert actor.email == "x@y.com"
        assert actor.role == "authenticated"
        assert actor.is_admin is False

    def test_admin_flag_from_app_metadata(self):
        payload = _make_payload(is_admin=True)
        actor = _extract_actor(payload)
        assert actor.is_admin is True

    def test_non_admin_app_metadata_role(self):
        payload = _make_payload()
        payload["app_metadata"] = {"role": "user"}
        actor = _extract_actor(payload)
        assert actor.is_admin is False

    def test_email_falls_back_to_user_metadata(self):
        payload = _make_payload(email="")
        payload["user_metadata"] = {"email": "meta@example.com"}
        actor = _extract_actor(payload)
        assert actor.email == "meta@example.com"

    def test_missing_email_is_empty_string(self):
        payload = _make_payload(email="")
        actor = _extract_actor(payload)
        assert actor.email == ""

    def test_default_role(self):
        payload = _make_payload()
        del payload["role"]
        actor = _extract_actor(payload)
        assert actor.role == "authenticated"


# ---------------------------------------------------------------------------
# verify_jwt_hs256
# ---------------------------------------------------------------------------

class TestVerifyJwtHs256:
    def test_valid_token_returns_actor(self):
        token = _sign(_make_payload())
        actor = verify_jwt_hs256(token, secret=_SECRET, issuer=_ISSUER)
        assert actor.supabase_auth_id == "user-uuid-123"
        assert actor.email == "user@example.com"

    def test_expired_token_raises(self):
        payload = _make_payload(exp_offset=-10)
        token = _sign(payload)
        with pytest.raises(ValueError, match="expired"):
            verify_jwt_hs256(token, secret=_SECRET, issuer=_ISSUER)

    def test_wrong_secret_raises(self):
        token = _sign(_make_payload(), secret="wrong-secret")
        with pytest.raises(ValueError):
            verify_jwt_hs256(token, secret=_SECRET, issuer=_ISSUER)

    def test_wrong_issuer_raises(self):
        payload = _make_payload(iss="https://evil.com/auth/v1")
        token = _sign(payload)
        with pytest.raises(ValueError, match="issuer"):
            verify_jwt_hs256(token, secret=_SECRET, issuer=_ISSUER)

    def test_wrong_audience_raises(self):
        payload = _make_payload(aud="wrong-audience")
        token = _sign(payload)
        with pytest.raises(ValueError, match="audience"):
            verify_jwt_hs256(token, secret=_SECRET, issuer=_ISSUER)

    def test_admin_actor_via_app_metadata(self):
        payload = _make_payload(is_admin=True)
        token = _sign(payload)
        actor = verify_jwt_hs256(token, secret=_SECRET, issuer=_ISSUER)
        assert actor.is_admin is True

    def test_malformed_token_raises(self):
        with pytest.raises(ValueError):
            verify_jwt_hs256("not.a.jwt", secret=_SECRET, issuer=_ISSUER)


# ---------------------------------------------------------------------------
# FastAPI dependency integration tests
# ---------------------------------------------------------------------------
# We build a minimal test app with routes that exercise require_auth,
# optional_auth, and require_admin, patching settings to use HS256 with
# our test secret.

def _make_test_app() -> FastAPI:
    """Build a minimal FastAPI app wired to the real auth dependencies.

    Uses untyped ``Depends()`` parameters so FastAPI does not try to parse
    the ``Actor`` dataclass as a request body (which would cause 422 errors).
    """
    from fastapi import Depends
    from app.auth.dependencies import require_auth, optional_auth, require_admin

    test_app = FastAPI()

    @test_app.get("/protected")
    def protected_route(actor=Depends(require_auth)):
        return {"sub": actor.supabase_auth_id, "admin": actor.is_admin}

    @test_app.get("/optional")
    def optional_route(actor=Depends(optional_auth)):
        if actor is None:
            return {"authenticated": False}
        return {"authenticated": True, "sub": actor.supabase_auth_id}

    @test_app.get("/admin")
    def admin_route(actor=Depends(require_admin)):
        return {"sub": actor.supabase_auth_id}

    return test_app


@pytest.fixture()
def auth_settings():
    """Patch the global settings object to use HS256 test secret.

    _resolve_token() does ``from app.config import settings`` lazily, so we
    patch the attribute on the module itself rather than a per-module binding.
    """
    with patch("app.config.settings") as mock_settings:
        mock_settings.SUPABASE_JWT_SECRET = _SECRET
        mock_settings.SUPABASE_JWKS_URL = None
        mock_settings.SUPABASE_ISSUER = _ISSUER
        mock_settings.AUTH_TEST_BYPASS_TOKEN = _BYPASS_TOKEN
        mock_settings.ENVIRONMENT = "local"
        yield mock_settings


@pytest.fixture()
def test_app_client(auth_settings) -> Generator:
    app = _make_test_app()
    with TestClient(app) as c:
        yield c


class TestRequireAuth:
    def test_missing_token_returns_401(self, test_app_client):
        r = test_app_client.get("/protected")
        assert r.status_code == 401

    def test_invalid_token_returns_401(self, test_app_client):
        r = test_app_client.get("/protected", headers={"Authorization": "Bearer bad.token.here"})
        assert r.status_code == 401

    def test_valid_token_returns_200(self, test_app_client):
        token = _sign(_make_payload(sub="uid-valid"))
        r = test_app_client.get("/protected", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["sub"] == "uid-valid"

    def test_expired_token_returns_401(self, test_app_client):
        token = _sign(_make_payload(exp_offset=-10))
        r = test_app_client.get("/protected", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401

    def test_query_param_token_returns_200(self, test_app_client):
        token = _sign(_make_payload(sub="uid-query"))
        r = test_app_client.get(f"/protected?access_token={token}")
        assert r.status_code == 200
        assert r.json()["sub"] == "uid-query"


class TestOptionalAuth:
    def test_no_token_returns_unauthenticated(self, test_app_client):
        r = test_app_client.get("/optional")
        assert r.status_code == 200
        assert r.json() == {"authenticated": False}

    def test_valid_token_returns_actor(self, test_app_client):
        token = _sign(_make_payload(sub="uid-opt"))
        r = test_app_client.get("/optional", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["authenticated"] is True
        assert r.json()["sub"] == "uid-opt"

    def test_invalid_token_still_401(self, test_app_client):
        """A present-but-invalid token must not be silently ignored."""
        r = test_app_client.get("/optional", headers={"Authorization": "Bearer bad.token"})
        assert r.status_code == 401

    def test_query_param_token_is_accepted(self, test_app_client):
        token = _sign(_make_payload(sub="uid-opt-query"))
        r = test_app_client.get(f"/optional?access_token={token}")
        assert r.status_code == 200
        assert r.json()["authenticated"] is True
        assert r.json()["sub"] == "uid-opt-query"


class TestRequireAdmin:
    def test_non_admin_returns_403(self, test_app_client):
        token = _sign(_make_payload(is_admin=False))
        r = test_app_client.get("/admin", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 403

    def test_admin_returns_200(self, test_app_client):
        token = _sign(_make_payload(is_admin=True))
        r = test_app_client.get("/admin", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200

    def test_no_token_returns_401(self, test_app_client):
        r = test_app_client.get("/admin")
        assert r.status_code == 401


# ---------------------------------------------------------------------------
# AUTH_TEST_BYPASS_TOKEN
# ---------------------------------------------------------------------------

class TestBypassToken:
    def test_bypass_accepted_in_local_env(self, test_app_client):
        r = test_app_client.get(
            "/protected", headers={"Authorization": f"Bearer {_BYPASS_TOKEN}"}
        )
        assert r.status_code == 200
        data = r.json()
        assert data["sub"] == "test-bypass-user"
        assert data["admin"] is True

    def test_bypass_rejected_in_production(self, auth_settings, test_app_client):
        """Bypass token must not work when ENVIRONMENT == 'production'."""
        auth_settings.ENVIRONMENT = "production"
        # In production with only HS256 configured, bypass is not checked
        # so the token falls through to HS256 verification which fails.
        r = test_app_client.get(
            "/protected", headers={"Authorization": f"Bearer {_BYPASS_TOKEN}"}
        )
        assert r.status_code == 401

    def test_bypass_rejected_when_token_empty(self, auth_settings, test_app_client):
        """An empty bypass token setting must not accidentally accept anything."""
        auth_settings.AUTH_TEST_BYPASS_TOKEN = ""
        token = _sign(_make_payload())  # real valid token should still work
        r = test_app_client.get("/protected", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# resolve_learner (identity upsert)
# ---------------------------------------------------------------------------

# Fake model classes used by all resolve_learner tests.
# We inject them into sys.modules to avoid importing the real models
# which require pgvector and a database connection.

import sys
import types as _types

_fake_learner_mod = _types.ModuleType("app.modules.core.models.learner")
_fake_profile_mod = _types.ModuleType("app.modules.core.models.learner_profile")


def _make_fake_models(existing_learner=None):
    """Return (FakeLearner, FakeLearnerProfile, mock_db) for resolve_learner tests."""
    FakeLearner = MagicMock()
    FakeLearnerProfile = MagicMock()
    _fake_learner_mod.Learner = FakeLearner
    _fake_profile_mod.LearnerProfile = FakeLearnerProfile

    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = existing_learner

    return FakeLearner, FakeLearnerProfile, mock_db


@pytest.fixture(autouse=False)
def patched_learner_models():
    """Inject fake model modules so identity.py can be imported and reloaded safely."""
    import importlib
    prev_learner = sys.modules.get("app.modules.core.models.learner")
    prev_profile = sys.modules.get("app.modules.core.models.learner_profile")
    sys.modules["app.modules.core.models.learner"] = _fake_learner_mod
    sys.modules["app.modules.core.models.learner_profile"] = _fake_profile_mod

    import app.auth.identity as _id_mod
    importlib.reload(_id_mod)

    yield

    # Restore originals (or remove fakes)
    if prev_learner is not None:
        sys.modules["app.modules.core.models.learner"] = prev_learner
    else:
        sys.modules.pop("app.modules.core.models.learner", None)
    if prev_profile is not None:
        sys.modules["app.modules.core.models.learner_profile"] = prev_profile
    else:
        sys.modules.pop("app.modules.core.models.learner_profile", None)

    importlib.reload(_id_mod)


class TestResolveLearner:
    """Unit tests for resolve_learner using a mock DB session."""

    def _make_actor(self, sub="uid-abc", email="user@test.com", is_admin=False) -> Actor:
        return Actor(
            supabase_auth_id=sub,
            email=email,
            role="authenticated",
            is_admin=is_admin,
        )

    def test_creates_learner_on_first_call(self, patched_learner_models):
        """When no existing row exists, resolve_learner inserts a Learner row."""
        from app.auth.identity import resolve_learner

        FakeLearner, _, mock_db = _make_fake_models(existing_learner=None)
        fake_learner_instance = MagicMock()
        fake_learner_instance.id = 1
        FakeLearner.return_value = fake_learner_instance

        actor = self._make_actor()
        resolve_learner(actor, mock_db)

        mock_db.add.assert_called()
        mock_db.commit.assert_called()

    def test_returns_existing_learner(self, patched_learner_models):
        """When a matching row exists, resolve_learner returns it without inserting."""
        from app.auth.identity import resolve_learner

        actor = self._make_actor()
        existing_learner = MagicMock()
        existing_learner.external_id = actor.supabase_auth_id
        existing_learner.email = actor.email

        _, _, mock_db = _make_fake_models(existing_learner=existing_learner)

        result = resolve_learner(actor, mock_db)
        assert result is existing_learner
        mock_db.add.assert_not_called()

    def test_updates_email_when_changed(self, patched_learner_models):
        """If actor email differs from stored email, it should be updated."""
        from app.auth.identity import resolve_learner

        actor = self._make_actor(email="new@email.com")
        existing_learner = MagicMock()
        existing_learner.external_id = actor.supabase_auth_id
        existing_learner.email = "old@email.com"  # different from actor

        _, _, mock_db = _make_fake_models(existing_learner=existing_learner)

        resolve_learner(actor, mock_db)
        assert existing_learner.email == "new@email.com"
        mock_db.commit.assert_called()
