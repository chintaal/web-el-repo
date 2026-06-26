"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client() -> TestClient:
    from di.main import app

    return TestClient(app)


@pytest.fixture
def tiny_pdf(tmp_path: Path) -> Path:
    """Generate a 2-page PDF with two clearly-distinct headings + body text.

    Uses PyMuPDF directly so we don't pull in a separate report-generation lib.
    """
    import fitz

    pdf_path = tmp_path / "tiny.pdf"
    doc = fitz.open()
    for i, (title, body) in enumerate(
        [
            ("Chapter 1\nIntroduction", "Some intro paragraph text " * 30),
            ("Chapter 2\nFundamentals", "Fundamentals body text " * 40),
        ]
    ):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 72), title.split("\n")[0], fontsize=22, fontname="helv")
        page.insert_text((72, 110), title.split("\n")[1], fontsize=18, fontname="helv")
        page.insert_text((72, 160), body, fontsize=11, fontname="helv")
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path
