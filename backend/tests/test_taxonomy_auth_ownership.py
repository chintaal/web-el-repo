from __future__ import annotations

import time
from unittest.mock import patch

import jwt
import pytest

from app.auth.identity import set_current_learner
from app.models.area import Area
from app.models.topic import Topic
from app.modules.core.models import Learner
from app.modules.tb.models.book import Book

_SECRET = "taxonomy-auth-test-secret-do-not-use"
_ISSUER = "https://example.supabase.co/auth/v1"


@pytest.fixture()
def auth_settings():
    with patch("app.config.settings") as mock_settings:
        mock_settings.SUPABASE_JWT_SECRET = _SECRET
        mock_settings.SUPABASE_JWKS_URL = None
        mock_settings.SUPABASE_ISSUER = _ISSUER
        mock_settings.AUTH_TEST_BYPASS_TOKEN = None
        mock_settings.ENVIRONMENT = "local"
        yield
    set_current_learner(None)


@pytest.fixture()
def auth_headers(auth_settings):
    def _headers(learner: Learner) -> dict[str, str]:
        payload = {
            "sub": learner.external_id,
            "email": learner.email,
            "role": "authenticated",
            "aud": "authenticated",
            "iss": _ISSUER,
            "exp": int(time.time()) + 3600,
            "iat": int(time.time()),
            "app_metadata": {},
        }
        token = jwt.encode(payload, _SECRET, algorithm="HS256")
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture(autouse=True)
def clear_current_learner():
    yield
    set_current_learner(None)


def _create_learner(db_session, slug: str) -> Learner:
    learner = Learner(
        external_id=f"ext-{slug}",
        email=f"{slug}@example.com",
        display_name=slug,
    )
    db_session.add(learner)
    db_session.flush()
    return learner


def test_areas_and_topics_require_auth(client):
    assert client.get("/areas/").status_code == 401
    assert client.get("/topics/").status_code == 401


def test_areas_are_scoped_to_current_learner(client, db_session, auth_headers):
    learner_a = _create_learner(db_session, "area-a")
    learner_b = _create_learner(db_session, "area-b")
    area_a = Area(name="A private area", learner_id=learner_a.id, sort_order=0)
    area_b = Area(name="B private area", learner_id=learner_b.id, sort_order=0)
    db_session.add_all([area_a, area_b])
    db_session.flush()

    headers_a = auth_headers(learner_a)

    resp = client.get("/areas/", headers=headers_a)
    assert resp.status_code == 200
    assert [row["id"] for row in resp.json()] == [area_a.id]

    resp = client.get(f"/areas/{area_b.id}", headers=headers_a)
    assert resp.status_code == 404


def test_topics_are_scoped_to_current_learner(client, db_session, auth_headers):
    learner_a = _create_learner(db_session, "topic-a")
    learner_b = _create_learner(db_session, "topic-b")
    area_a = Area(name="A Area", learner_id=learner_a.id, sort_order=0)
    area_b = Area(name="B Area", learner_id=learner_b.id, sort_order=0)
    db_session.add_all([area_a, area_b])
    db_session.flush()
    topic_a = Topic(name="A Topic", area_id=area_a.id, learner_id=learner_a.id, sort_order=0)
    topic_b = Topic(name="B Topic", area_id=area_b.id, learner_id=learner_b.id, sort_order=0)
    db_session.add_all([topic_a, topic_b])
    db_session.flush()

    headers_a = auth_headers(learner_a)

    resp = client.get("/topics/", headers=headers_a)
    assert resp.status_code == 200
    assert [row["id"] for row in resp.json()] == [topic_a.id]

    resp = client.get(f"/topics/{topic_b.id}", headers=headers_a)
    assert resp.status_code == 404

    resp = client.post("/topics/reorder", json={"area_id": area_b.id, "ordered_ids": [topic_b.id]}, headers=headers_a)
    assert resp.status_code == 404


def test_move_book_to_topic_enforces_same_learner(client, db_session, auth_headers):
    learner_a = _create_learner(db_session, "book-owner-a")
    learner_b = _create_learner(db_session, "book-owner-b")
    area_a = Area(name="A Area 2", learner_id=learner_a.id, sort_order=0)
    area_b = Area(name="B Area 2", learner_id=learner_b.id, sort_order=0)
    db_session.add_all([area_a, area_b])
    db_session.flush()
    topic_a = Topic(name="A Topic 2", area_id=area_a.id, learner_id=learner_a.id, sort_order=0)
    topic_b = Topic(name="B Topic 2", area_id=area_b.id, learner_id=learner_b.id, sort_order=0)
    db_session.add_all([topic_a, topic_b])
    db_session.flush()

    own_book = Book(
        learner_id=learner_a.id,
        topic_id=None,
        title="Learner A Book",
        file_path="/tmp/a.pdf",
        file_name="a.pdf",
        total_pages=1,
        file_size=1,
    )
    foreign_book = Book(
        learner_id=learner_b.id,
        topic_id=None,
        title="Learner B Book",
        file_path="/tmp/b.pdf",
        file_name="b.pdf",
        total_pages=1,
        file_size=1,
    )
    db_session.add_all([own_book, foreign_book])
    db_session.flush()

    headers_a = auth_headers(learner_a)

    resp = client.post(f"/topics/books/{foreign_book.id}/move", json={"topic_id": topic_a.id}, headers=headers_a)
    assert resp.status_code == 404

    resp = client.post(f"/topics/books/{own_book.id}/move", json={"topic_id": topic_b.id}, headers=headers_a)
    assert resp.status_code == 404

    resp = client.post(f"/topics/books/{own_book.id}/move", json={"topic_id": topic_a.id}, headers=headers_a)
    assert resp.status_code == 200
    assert resp.json()["topic_id"] == topic_a.id
