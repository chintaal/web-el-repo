"""Heading fusion: numbering inference, dedupe across sources, level resolution."""

from __future__ import annotations

from di.fusion.headings.fuse import fuse_headings
from di.geometry.pymupdf.analyzer import GeometryResult, PageMetrics
from di.parsers.base import BlockKind, RawBlock
from di.schemas.common import Bbox


def _block(text, *, page=1, x=0.1, y=0.1, w=0.6, h=0.04, source="docling", kind=BlockKind.HEADING, font=18.0, raw_level=None):
    return RawBlock(
        page=page,
        bbox=Bbox(x=x, y=y, w=w, h=h),
        text=text,
        kind=kind,
        source=source,
        font_size=font,
        raw_level=raw_level,
        confidence=0.85,
    )


def _empty_geometry():
    return GeometryResult(
        blocks=[], pages=[PageMetrics(page=1, width=612, height=792, char_count=300, image_count=0, has_text_layer=True)],
        page_count=1, avg_chars_per_page=300.0, is_likely_scanned=False, median_body_font_size=11.0,
    )


def test_numbering_drives_level():
    blocks = [
        _block("1 Introduction"),
        _block("1.1 Motivation", y=0.2),
        _block("1.1.2 Why textbooks", y=0.3),
    ]
    out = fuse_headings(blocks, _empty_geometry())
    levels = {h.title.split(" ")[0]: h.level for h in out}
    assert levels["1"] == 1
    assert levels["1.1"] == 2
    assert levels["1.1.2"] == 3


def test_dedupe_across_sources_aggregates_sources():
    a = _block("Chapter 3 Limits", source="docling", x=0.1, y=0.1)
    b = _block("Chapter 3 Limits", source="mineru", x=0.105, y=0.105)  # near-overlap
    out = fuse_headings([a, b], _empty_geometry())
    assert len(out) == 1
    assert set(out[0].sources) == {"docling", "mineru"}
    assert out[0].confidence > 0.6


def test_geometry_promotes_large_text_to_heading():
    geom = _empty_geometry()
    geom.median_body_font_size = 11.0
    geom.blocks = [
        RawBlock(page=1, bbox=Bbox(x=0.1, y=0.05, w=0.6, h=0.04),
                 text="Acknowledgements", kind=BlockKind.PARAGRAPH,
                 source="pymupdf", font_size=22.0, confidence=0.5)
    ]
    out = fuse_headings([], geom)
    titles = [h.title for h in out]
    assert "Acknowledgements" in titles
