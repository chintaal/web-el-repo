"""Liveness, readiness and engine inventory routes must always be cheap and 200."""

from __future__ import annotations


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "document-intelligence"
    assert "/analyze-document" in body["endpoints"]


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_engines_inventory(client):
    r = client.get("/engines")
    assert r.status_code == 200
    names = [e["name"] for e in r.json()]
    # PyMuPDF is a hard dependency — must always be present.
    assert "pymupdf" in names
    # Docling/MinerU/Tesseract may or may not be available; just ensure they are listed.
    assert "docling" in names
    assert "mineru" in names
    assert "tesseract" in names
