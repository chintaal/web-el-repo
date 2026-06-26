"""
Smoke test: the full study loop through the HTTP API.
open collection -> add note -> get next card -> answer (FSRS) -> export .apkg.

Uses an isolated temp DATA_DIR so it never touches a real collection.
"""
from __future__ import annotations

import os
import tempfile

os.environ.setdefault("ENVIRONMENT", "local")
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="anki-svc-test-")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)
H = {"X-Debug-User": "test-user"}


def test_version():
    r = client.get("/version")
    assert r.status_code == 200
    body = r.json()
    assert body["buildhash"]
    assert body["anki_version"]


def test_full_study_loop():
    assert client.post("/collection/open", headers=H).status_code == 200

    r = client.post(
        "/notes/add",
        headers=H,
        json={"deck": "Default", "model": "Basic", "fields": {"Front": "2+2?", "Back": "4"}},
    )
    assert r.status_code == 200, r.text
    assert r.json()["card_ids"]

    r = client.get("/review/next", headers=H)
    assert r.status_code == 200, r.text
    card = r.json()
    assert card["done"] is False
    assert card["card_id"]
    assert card["question_html"]
    assert set(card["buttons"]) == {"again", "hard", "good", "easy"}

    r = client.post(
        "/review/answer",
        headers=H,
        json={"card_id": card["card_id"], "rating": "good", "time_taken_ms": 1500},
    )
    assert r.status_code == 200, r.text
    counts = r.json()
    # answering the only new card moves it into the learning queue
    assert counts["learning"] >= 1

    r = client.post("/export/apkg", headers=H)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/octet-stream"
    assert len(r.content) > 1000  # a real zip package


def test_isolation_between_users():
    client.post("/collection/open", headers={"X-Debug-User": "user-a"})
    client.post(
        "/notes/add",
        headers={"X-Debug-User": "user-a"},
        json={"deck": "Default", "model": "Basic", "fields": {"Front": "a", "Back": "b"}},
    )
    # user-b is a fresh, empty collection
    r = client.post("/collection/open", headers={"X-Debug-User": "user-b"})
    assert r.json()["counts"]["new"] == 0
