from pathlib import Path

import httpx

from app.config import settings
from app.modules.tb.models.book import Book


def _seed_book(db_session, pdf_path: Path) -> Book:
    book = Book(
        title="DI Compare Test",
        file_path=str(pdf_path),
        file_name=pdf_path.name,
        total_pages=1,
        file_size=pdf_path.stat().st_size,
    )
    db_session.add(book)
    db_session.commit()
    db_session.refresh(book)
    return book


def test_compare_engines_requires_di_url(client, db_session, monkeypatch, tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")
    book = _seed_book(db_session, pdf_path)

    monkeypatch.setattr(settings, "DOCUMENT_INTELLIGENCE_URL", None)
    response = client.post("/tb/chapters/compare-engines", json={"book_id": book.id})

    assert response.status_code == 503
    assert "DOCUMENT_INTELLIGENCE_URL" in response.json()["detail"]


def test_compare_engines_proxies_di_response(client, db_session, monkeypatch, tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")
    book = _seed_book(db_session, pdf_path)

    monkeypatch.setattr(settings, "DOCUMENT_INTELLIGENCE_URL", "http://di:8040")

    payload = {
        "document": {"page_count": 1, "elapsed_ms": 12.0},
        "engines": [{"name": "docling", "available": True, "role": "parser"}],
        "headings_by_engine": {"docling": []},
        "figures_by_engine": {"docling": []},
        "agreement": {"docling__vs__mineru": 0.5},
    }

    def _fake_post(url, files=None, timeout=None):
        assert url == "http://di:8040/compare-engines"
        assert timeout == 180.0
        assert "file" in files
        return httpx.Response(status_code=200, json=payload)

    monkeypatch.setattr(httpx, "post", _fake_post)

    response = client.post("/tb/chapters/compare-engines", json={"book_id": book.id})
    assert response.status_code == 200
    body = response.json()
    assert body["book_id"] == book.id
    assert body["file_name"] == book.file_name
    assert body["agreement"]["docling__vs__mineru"] == 0.5
