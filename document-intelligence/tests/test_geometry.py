"""Geometry layer must stand on its own without any heavy parser installed."""

from __future__ import annotations


def test_geometry_pages_and_blocks(tiny_pdf):
    from di.geometry.pymupdf.analyzer import PyMuPdfGeometry

    g = PyMuPdfGeometry()
    assert g.is_available()
    result = g.analyze(tiny_pdf)

    assert result.page_count == 2
    assert len(result.pages) == 2
    assert all(p.has_text_layer for p in result.pages)
    assert result.avg_chars_per_page > 100
    assert not result.is_likely_scanned
    assert any(b.font_size and b.font_size >= 18 for b in result.blocks)
