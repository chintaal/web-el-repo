"""End-to-end smoke test for /analyze-document.

Doesn't require Docling / MinerU — geometry-only fusion is enough to verify
the pipeline runs and produces a valid AnalyzeResponse.
"""

from __future__ import annotations


def test_analyze_endpoint_smoke(client, tiny_pdf):
    with open(tiny_pdf, "rb") as f:
        r = client.post(
            "/analyze-document",
            files={"file": ("tiny.pdf", f, "application/pdf")},
        )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["document"]["page_count"] == 2
    assert body["document"]["has_text_layer"] is True
    # Geometry should at minimum surface our two large titles.
    titles = [h["title"] for h in body["headings"]]
    assert any("Chapter" in t for t in titles)


def test_extract_structure_endpoint(client, tiny_pdf):
    with open(tiny_pdf, "rb") as f:
        r = client.post(
            "/extract-structure",
            files={"file": ("tiny.pdf", f, "application/pdf")},
        )
    assert r.status_code == 200
    body = r.json()
    assert "topic_tree" in body
    assert "headings" in body


def test_compare_engines_endpoint(client, tiny_pdf):
    with open(tiny_pdf, "rb") as f:
        r = client.post(
            "/compare-engines",
            files={"file": ("tiny.pdf", f, "application/pdf")},
        )
    assert r.status_code == 200
    body = r.json()
    assert "headings_by_engine" in body
    assert "agreement" in body
