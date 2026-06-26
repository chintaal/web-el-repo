"""
Tests for the reliable auto-cutter pipeline.

Each test exercises one of the invariants (P0–P5) that the pipeline is
required to enforce. The synthetic PDFs are deliberately small so the
tests run fast and remain deterministic.
"""

from __future__ import annotations

import fitz
import pytest

from app.modules.tb.services.auto_cutter import HeadingAnchor, ProposedCut
from app.modules.tb.services.auto_cutter_boundaries import (
    validate_and_partition_cuts,
)
from app.modules.tb.services.auto_cutter_page import (
    adaptive_valley_gap_ratio,
    detect_body_font_size,
    detect_median_line_gap,
)
from app.modules.tb.services.reliable_pipeline import (
    ChapterBoundary,
    PipelineConfig,
    ReliablePipeline,
)


# ── Fixtures ─────────────────────────────────────────────────────────


def _build_book_pdf(tmp_path):
    """A 4-page synthetic book: TOC, chapter 1 with 2 sections, chapter 2."""
    path = tmp_path / "book.pdf"
    doc = fitz.open()

    # Page 1 – TOC (excluded by chapter_detector if used; we pass it explicitly)
    p1 = doc.new_page(width=612, height=792)
    p1.insert_text((72, 96), "Table of Contents", fontsize=18)
    p1.insert_text((72, 140), "Chapter 1 Introduction ......... 2", fontsize=11)
    p1.insert_text((72, 162), "Chapter 2 Processes ............ 3", fontsize=11)

    # Page 2 – Chapter 1 with running header + sections
    p2 = doc.new_page(width=612, height=792)
    p2.insert_text((72, 36), "Operating System Concepts", fontsize=9)  # running header
    p2.insert_text((72, 96), "Chapter 1 Introduction", fontsize=20)
    p2.insert_text((72, 140), "1.1 What Operating Systems Do", fontsize=15)
    p2.insert_text(
        (72, 168),
        "An OS manages hardware resources and provides services to applications.",
        fontsize=11,
    )
    p2.insert_text((72, 320), "1.2 Computer-System Organization", fontsize=15)
    p2.insert_text(
        (72, 348),
        "Modern systems comprise CPUs, memory and devices on a shared bus.",
        fontsize=11,
    )
    p2.insert_text((72, 760), "page 2", fontsize=8)  # running footer

    # Page 3 – Chapter 2
    p3 = doc.new_page(width=612, height=792)
    p3.insert_text((72, 36), "Operating System Concepts", fontsize=9)
    p3.insert_text((72, 96), "Chapter 2 Processes", fontsize=20)
    p3.insert_text((72, 140), "2.1 Process Concept", fontsize=15)
    p3.insert_text(
        (72, 168),
        "A process is a program in execution with its own address space.",
        fontsize=11,
    )
    p3.insert_text((72, 760), "page 3", fontsize=8)

    # Page 4 – back matter (bibliography)
    p4 = doc.new_page(width=612, height=792)
    p4.insert_text((72, 96), "Bibliography", fontsize=18)
    p4.insert_text((72, 140), "Silberschatz et al., 2018.", fontsize=11)

    doc.save(path)
    doc.close()
    return path


# ── P2: validator unit tests (no PDF needed) ─────────────────────────


def _make_cut(temp_id, page, y, h, section="back", card_index=0, **kw):
    return ProposedCut(
        temp_id=temp_id,
        page_number=page,
        x=0.0, y=y, width=1.0, height=h,
        absolute_y=0.0, absolute_height=0.0,
        section_type=section,
        section_order=0,
        content_type=kw.get("content_type", "paragraph"),
        suitability_score=0.5,
        suitability_label="recommended",
        heading_path=kw.get("heading_path", "demo"),
        card_index=card_index,
    )


def test_partition_validator_resolves_overlap():
    cuts = [
        _make_cut("a", 1, 0.10, 0.40),
        _make_cut("b", 1, 0.30, 0.40),  # overlaps with a
    ]
    out = validate_and_partition_cuts(cuts)

    on_page = [c for c in out if c.page_number == 1 and c.temp_id in ("a", "b")]
    assert len(on_page) == 2
    a, b = on_page
    # Overlap resolved: a.bottom == b.top
    assert pytest.approx(a.y + a.height, abs=1e-6) == b.y


def test_partition_validator_inserts_exclude_for_large_gap():
    cuts = [
        _make_cut("a", 1, 0.05, 0.20),
        _make_cut("b", 1, 0.60, 0.20),  # 35% gap between them
    ]
    out = validate_and_partition_cuts(cuts)

    excludes = [c for c in out if c.section_type == "exclude" and c.page_number == 1]
    assert len(excludes) >= 2  # head gap (0..0.05), middle gap, tail gap


def test_partition_validator_absorbs_tiny_gap():
    cuts = [
        _make_cut("a", 1, 0.10, 0.30),
        _make_cut("b", 1, 0.42, 0.30),  # 2% gap → absorbed
    ]
    out = validate_and_partition_cuts(cuts)
    a = next(c for c in out if c.temp_id == "a")
    b = next(c for c in out if c.temp_id == "b")
    assert pytest.approx(a.y + a.height, abs=1e-6) == b.y


def test_partition_validator_splits_multi_page_cut():
    cuts = [_make_cut("multi", 1, 0.5, 1.6)]  # spans pages 1 → 2 → 3
    out = validate_and_partition_cuts(cuts)
    pages = sorted({c.page_number for c in out if c.temp_id.startswith("multi")})
    assert pages == [1, 2, 3]


def test_partition_validator_assigns_document_order():
    cuts = [
        _make_cut("p2", 2, 0.10, 0.30),
        _make_cut("p1", 1, 0.10, 0.30),
    ]
    out = validate_and_partition_cuts(cuts)
    orders = [c.section_order for c in out]
    assert orders == sorted(orders)
    # p1 cuts come before p2 cuts
    p1_orders = [c.section_order for c in out if c.page_number == 1]
    p2_orders = [c.section_order for c in out if c.page_number == 2]
    assert max(p1_orders) < min(p2_orders)


# ── P4: adaptive valley gap_ratio ───────────────────────────────────


def test_adaptive_valley_gap_ratio_clamps_to_range():
    # Tiny gap, normal body
    assert adaptive_valley_gap_ratio(2.0, 12.0) == 1.5
    # Huge gap
    assert adaptive_valley_gap_ratio(50.0, 12.0) == 3.0
    # Mid range: 10pt gap with 12pt body → 2.08
    mid = adaptive_valley_gap_ratio(10.0, 12.0)
    assert 1.5 < mid < 3.0


def test_adaptive_valley_gap_ratio_handles_degenerate():
    assert adaptive_valley_gap_ratio(0.0, 0.0) == 1.8


def test_calibration_runs_on_real_pdf(tmp_path):
    pdf_path = _build_book_pdf(tmp_path)
    with fitz.open(pdf_path) as doc:
        body = detect_body_font_size(doc)
        gap = detect_median_line_gap(doc, body)
    assert body > 0
    assert gap > 0


# ── End-to-end pipeline ─────────────────────────────────────────────


def test_pipeline_emits_partitioned_cuts(tmp_path):
    pdf_path = _build_book_pdf(tmp_path)
    chapters = [
        ChapterBoundary(title="Chapter 1 Introduction", start_page=2, end_page=2),
        ChapterBoundary(title="Chapter 2 Processes", start_page=3, end_page=3),
    ]
    pipeline = ReliablePipeline()
    result = pipeline.run(
        pdf_path=pdf_path,
        chapter_boundaries=chapters,
        toc_pages=[1],
    )

    assert result.cuts, "pipeline should produce cuts"
    assert result.chapter_anchors_used >= 2

    # P0: every chapter heading appears as a front cut
    front_titles = {
        c.heading_path for c in result.cuts if c.section_type == "front"
    }
    assert any("Chapter 1" in t for t in front_titles)
    assert any("Chapter 2" in t for t in front_titles)


def test_pipeline_excludes_toc_and_back_matter(tmp_path):
    pdf_path = _build_book_pdf(tmp_path)
    chapters = [
        ChapterBoundary(title="Chapter 1", start_page=2, end_page=2),
        ChapterBoundary(title="Chapter 2", start_page=3, end_page=3),
    ]
    pipeline = ReliablePipeline()
    result = pipeline.run(
        pdf_path=pdf_path,
        chapter_boundaries=chapters,
        toc_pages=[1],
    )

    # P5: pages 1 (TOC), 4 (back matter) excluded
    assert 1 in result.excluded_pages
    assert 4 in result.excluded_pages

    for cut in result.cuts:
        if cut.page_number in (1, 4):
            assert cut.section_type == "exclude", (
                f"cut on excluded page {cut.page_number} should be exclude, "
                f"got {cut.section_type}"
            )


def test_pipeline_partitions_each_page(tmp_path):
    pdf_path = _build_book_pdf(tmp_path)
    chapters = [
        ChapterBoundary(title="Chapter 1", start_page=2, end_page=2),
        ChapterBoundary(title="Chapter 2", start_page=3, end_page=3),
    ]
    pipeline = ReliablePipeline()
    result = pipeline.run(
        pdf_path=pdf_path,
        chapter_boundaries=chapters,
        toc_pages=[1],
    )

    # P2: per-page coverage with no overlaps
    by_page: dict[int, list[ProposedCut]] = {}
    for cut in result.cuts:
        by_page.setdefault(cut.page_number, []).append(cut)

    for page, cuts in by_page.items():
        cuts.sort(key=lambda c: c.y)
        cursor = 0.0
        for c in cuts:
            assert c.y + 1e-6 >= cursor, (
                f"overlap on page {page}: cursor={cursor:.4f} cut.y={c.y:.4f}"
            )
            cursor = c.y + c.height
        # cursor should reach close to the bottom of the page
        assert cursor <= 1.001, f"page {page} overflows: cursor={cursor:.4f}"


def test_pipeline_strips_running_headers(tmp_path):
    """P1: the 'Operating System Concepts' running header must not appear as a heading."""
    pdf_path = _build_book_pdf(tmp_path)
    chapters = [
        ChapterBoundary(title="Chapter 1", start_page=2, end_page=2),
        ChapterBoundary(title="Chapter 2", start_page=3, end_page=3),
    ]
    pipeline = ReliablePipeline()

    fake_anchor = HeadingAnchor(
        chapter_id=None,
        page_number=2,
        y_position=0.05,
        title="Operating System Concepts",  # would match the running pattern
        level=1,
        heading_path="Operating System Concepts",
        confidence=0.9,
        detection_source="heuristic",
    )

    result = pipeline.run(
        pdf_path=pdf_path,
        chapter_boundaries=chapters,
        toc_pages=[1],
        detected_anchors=[fake_anchor],
    )

    # The running header should never become a front cut.
    assert not any(
        "Operating System Concepts" in c.heading_path
        and c.section_type == "front"
        for c in result.cuts
    )


def test_pipeline_chapter_order_invariant(tmp_path):
    pdf_path = _build_book_pdf(tmp_path)
    chapters = [
        ChapterBoundary(title="Chapter 1", start_page=2, end_page=2),
        ChapterBoundary(title="Chapter 2", start_page=3, end_page=3),
    ]
    pipeline = ReliablePipeline()
    result = pipeline.run(
        pdf_path=pdf_path,
        chapter_boundaries=chapters,
        toc_pages=[1],
    )
    orders = [c.section_order for c in result.cuts]
    assert orders == sorted(orders)
    assert orders == list(range(len(orders)))


def test_pipeline_excludes_marked_chapters(tmp_path):
    pdf_path = _build_book_pdf(tmp_path)
    chapters = [
        ChapterBoundary(title="Chapter 1", start_page=2, end_page=2, excluded=True),
        ChapterBoundary(title="Chapter 2", start_page=3, end_page=3),
    ]
    pipeline = ReliablePipeline()
    result = pipeline.run(
        pdf_path=pdf_path,
        chapter_boundaries=chapters,
        toc_pages=[1],
    )
    # All cuts on page 2 should be excluded (chapter explicitly excluded)
    page_2_cuts = [c for c in result.cuts if c.page_number == 2]
    assert page_2_cuts, "page 2 should still appear in cuts (as excludes)"
    assert all(c.section_type == "exclude" for c in page_2_cuts)


def test_pipeline_with_no_chapters_still_runs(tmp_path):
    """Pipeline must degrade gracefully when no chapter boundaries exist."""
    pdf_path = _build_book_pdf(tmp_path)
    pipeline = ReliablePipeline()
    result = pipeline.run(
        pdf_path=pdf_path,
        chapter_boundaries=[],
        toc_pages=[],
        config=PipelineConfig(
            exclude_front_matter=False,
            exclude_back_matter=False,
            exclude_toc_pages=False,
        ),
    )
    assert result.cuts  # heuristic anchors keep producing something
