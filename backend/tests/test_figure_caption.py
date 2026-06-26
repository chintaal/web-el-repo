"""
Tests for figure_detector and caption_associator modules.

Covers:
  - Embedded image detection
  - Whitespace figure detection
  - Drawing/vector detection
  - Merge and overlap logic
  - Caption keyword scoring
  - Caption font scoring
  - Caption alignment scoring
  - Full caption association pipeline
  - Multi-line caption merging
  - Document-level caption association
  - Context enrichment
"""

import pytest
import fitz

from app.modules.tb.services.figure_detector import (
    FigureRegion,
    FigureType,
    _cluster_bboxes,
    _detect_embedded_images,
    _detect_whitespace_figures,
    _merge_overlapping_figures,
    _horizontal_overlap,
    detect_figures_on_page,
)
from app.modules.tb.services.caption_associator import (
    CaptionCandidate,
    _score_caption_alignment,
    _score_caption_font,
    _score_caption_keyword,
    _merge_caption_lines,
    associate_captions,
    associate_captions_document,
    associate_context,
)
from app.modules.tb.services.heading_detector import TextBlockInfo


# ─── Helpers ───────────────────────────────────

def _block(
    text: str,
    page: int = 1,
    y_top: float = 0.10,
    y_bottom: float = 0.13,
    x_left: float = 0.05,
    x_right: float = 0.50,
    font_size: float = 11.0,
    is_bold: bool = False,
    font_name: str = "helv",
) -> TextBlockInfo:
    return TextBlockInfo(
        text=text, page_number=page,
        y_top=y_top, y_bottom=y_bottom,
        x_left=x_left, x_right=x_right,
        font_size=font_size, is_bold=is_bold,
        font_name=font_name,
    )


def _fig(
    page: int = 1,
    y_start: float = 0.30,
    y_end: float = 0.60,
    x_start: float = 0.10,
    x_end: float = 0.90,
    figure_type: FigureType = FigureType.IMAGE,
    confidence: float = 0.80,
) -> FigureRegion:
    return FigureRegion(
        page_number=page,
        y_start=y_start, y_end=y_end,
        x_start=x_start, x_end=x_end,
        figure_type=figure_type,
        confidence=confidence,
        area_fraction=(x_end - x_start) * (y_end - y_start),
    )


# ═══════════════════════════════════════════════
# FigureRegion data model
# ═══════════════════════════════════════════════

class TestFigureRegion:
    def test_width_height(self):
        fig = _fig(x_start=0.10, x_end=0.90, y_start=0.20, y_end=0.60)
        assert abs(fig.width - 0.80) < 0.001
        assert abs(fig.height - 0.40) < 0.001

    def test_to_metadata(self):
        fig = _fig()
        fig.caption = "Figure 1. A test figure."
        fig.nearest_heading = "3.1 Methods"
        fig.chapter = "Chapter 3"
        meta = fig.to_metadata()
        assert meta["page"] == 1
        assert meta["caption"] == "Figure 1. A test figure."
        assert meta["nearest_heading"] == "3.1 Methods"
        assert meta["figure_type"] == "image"


# ═══════════════════════════════════════════════
# Embedded image detection (with synthetic PDF)
# ═══════════════════════════════════════════════

class TestDetectEmbeddedImages:
    def _build_pdf_with_image(self, tmp_path):
        """Create a PDF with a simple embedded image rectangle."""
        path = tmp_path / "with_image.pdf"
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        # Insert some text above
        page.insert_text((72, 80), "Section heading", fontsize=14)
        # Insert a dummy image (fill a rect with color)
        rect = fitz.Rect(72, 200, 540, 500)
        page.draw_rect(rect, color=(0, 0, 0), fill=(0.8, 0.8, 0.8))
        # Insert text below
        page.insert_text((72, 520), "Figure 1. Gray box.", fontsize=10)
        doc.save(path)
        doc.close()
        return path

    def test_detect_on_text_only_page(self, tmp_path):
        """Pages with only text should return no embedded images."""
        path = tmp_path / "text_only.pdf"
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 100), "Just text on this page.", fontsize=11)
        doc.save(path)
        doc.close()

        doc = fitz.open(path)
        page = doc[0]
        figures = _detect_embedded_images(page, 1)
        doc.close()
        assert figures == []


# ═══════════════════════════════════════════════
# Whitespace figure detection
# ═══════════════════════════════════════════════

class TestDetectWhitespaceFigures:
    def test_large_gap_detected(self, tmp_path):
        """A big gap between text blocks → whitespace figure candidate."""
        path = tmp_path / "gap.pdf"
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 80), "Text above", fontsize=11)
        # Large gap — no content from 100 to 500
        page.insert_text((72, 600), "Text below", fontsize=11)
        doc.save(path)
        doc.close()

        doc = fitz.open(path)
        page = doc[0]
        figures = _detect_whitespace_figures(page, 1, body_font_size=11.0)
        doc.close()
        # Should detect at least one gap-based candidate
        assert len(figures) >= 1
        assert all(f.confidence >= 0.30 for f in figures)

    def test_no_gap_no_detection(self, tmp_path):
        """Dense text → no whitespace figures."""
        path = tmp_path / "dense.pdf"
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        y = 80
        for i in range(30):
            page.insert_text((72, y), f"Line {i} of dense body text.", fontsize=11)
            y += 16
        doc.save(path)
        doc.close()

        doc = fitz.open(path)
        page = doc[0]
        figures = _detect_whitespace_figures(page, 1, body_font_size=11.0)
        doc.close()
        assert len(figures) == 0


# ═══════════════════════════════════════════════
# Merge overlapping figures
# ═══════════════════════════════════════════════

class TestMergeOverlappingFigures:
    def test_overlapping_merged(self):
        figs = [
            _fig(page=1, y_start=0.20, y_end=0.50, x_start=0.10, x_end=0.90),
            _fig(page=1, y_start=0.45, y_end=0.70, x_start=0.10, x_end=0.90),
        ]
        merged = _merge_overlapping_figures(figs)
        assert len(merged) == 1
        assert merged[0].y_start == 0.20
        assert merged[0].y_end == 0.70

    def test_nonoverlapping_kept(self):
        figs = [
            _fig(page=1, y_start=0.10, y_end=0.30),
            _fig(page=1, y_start=0.50, y_end=0.70),
        ]
        merged = _merge_overlapping_figures(figs)
        assert len(merged) == 2

    def test_different_pages_not_merged(self):
        figs = [
            _fig(page=1, y_start=0.20, y_end=0.50),
            _fig(page=2, y_start=0.20, y_end=0.50),
        ]
        merged = _merge_overlapping_figures(figs)
        assert len(merged) == 2

    def test_single_figure_unchanged(self):
        figs = [_fig(page=1)]
        merged = _merge_overlapping_figures(figs)
        assert len(merged) == 1

    def test_empty_input(self):
        assert _merge_overlapping_figures([]) == []


# ═══════════════════════════════════════════════
# Horizontal overlap utility
# ═══════════════════════════════════════════════

class TestHorizontalOverlap:
    def test_full_overlap(self):
        a = _fig(x_start=0.10, x_end=0.90)
        b = _fig(x_start=0.10, x_end=0.90)
        assert _horizontal_overlap(a, b) >= 0.99

    def test_no_overlap(self):
        a = _fig(x_start=0.10, x_end=0.30)
        b = _fig(x_start=0.60, x_end=0.90)
        assert _horizontal_overlap(a, b) == 0.0

    def test_partial_overlap(self):
        a = _fig(x_start=0.10, x_end=0.50)
        b = _fig(x_start=0.30, x_end=0.70)
        overlap = _horizontal_overlap(a, b)
        assert 0.3 < overlap < 0.7


# ═══════════════════════════════════════════════
# Cluster bboxes
# ═══════════════════════════════════════════════

class TestClusterBboxes:
    def test_adjacent_clustered(self):
        bboxes = [
            (0.1, 0.2, 0.3, 0.3),
            (0.1, 0.31, 0.3, 0.4),  # close vertically
        ]
        clusters = _cluster_bboxes(bboxes, distance_threshold=0.05)
        assert len(clusters) == 1

    def test_distant_separate(self):
        bboxes = [
            (0.1, 0.10, 0.3, 0.15),
            (0.1, 0.80, 0.3, 0.85),
        ]
        clusters = _cluster_bboxes(bboxes, distance_threshold=0.05)
        assert len(clusters) == 2

    def test_empty_input(self):
        assert _cluster_bboxes([]) == []


# ═══════════════════════════════════════════════
# Caption keyword scoring
# ═══════════════════════════════════════════════

class TestScoreCaptionKeyword:
    def test_figure_keyword(self):
        assert _score_caption_keyword("Figure 1. A simple diagram.") == 1.0

    def test_fig_abbreviation(self):
        assert _score_caption_keyword("Fig. 3.2 Results") == 1.0

    def test_table_keyword(self):
        assert _score_caption_keyword("Table 2. Summary of results") == 1.0

    def test_partial_match(self):
        score = _score_caption_keyword("See figure in the appendix.")
        assert 0.3 <= score <= 0.8

    def test_source_line(self):
        score = _score_caption_keyword("Source: World Bank, 2020")
        assert score >= 0.2

    def test_no_caption(self):
        assert _score_caption_keyword("Random body text here.") == 0.0


# ═══════════════════════════════════════════════
# Caption font scoring
# ═══════════════════════════════════════════════

class TestScoreCaptionFont:
    def test_smaller_font_typical_caption(self):
        block = _block("Caption text", font_size=9.0)
        score = _score_caption_font(block, body_font_size=11.0)
        assert score >= 0.7

    def test_same_size_as_body(self):
        block = _block("Caption text", font_size=11.0)
        score = _score_caption_font(block, body_font_size=11.0)
        assert score >= 0.3

    def test_much_larger_font_not_caption(self):
        block = _block("Not a caption", font_size=20.0)
        score = _score_caption_font(block, body_font_size=11.0)
        assert score <= 0.3

    def test_italic_font_boost(self):
        block = _block("Caption text", font_size=10.0, font_name="times-italic")
        score = _score_caption_font(block, body_font_size=11.0)
        assert score >= 0.8


# ═══════════════════════════════════════════════
# Caption alignment scoring
# ═══════════════════════════════════════════════

class TestScoreCaptionAlignment:
    def test_center_aligned(self):
        block = _block("Caption", x_left=0.30, x_right=0.70)
        fig = _fig(x_start=0.10, x_end=0.90)
        score = _score_caption_alignment(block, fig)
        assert score >= 0.4

    def test_left_aligned(self):
        block = _block("Caption", x_left=0.10, x_right=0.60)
        fig = _fig(x_start=0.10, x_end=0.90)
        score = _score_caption_alignment(block, fig)
        assert score >= 0.3

    def test_misaligned(self):
        block = _block("Caption", x_left=0.70, x_right=0.90)
        fig = _fig(x_start=0.05, x_end=0.40)
        score = _score_caption_alignment(block, fig)
        assert score <= 0.5


# ═══════════════════════════════════════════════
# Full caption association
# ═══════════════════════════════════════════════

class TestAssociateCaptions:
    def test_caption_below_figure(self):
        fig = _fig(page=1, y_start=0.30, y_end=0.60, x_start=0.10, x_end=0.90)
        blocks = [
            _block("Section heading", page=1, y_top=0.05, y_bottom=0.08, font_size=14.0),
            _block("Figure 1. The main result.", page=1, y_top=0.62, y_bottom=0.65, font_size=10.0, x_left=0.10, x_right=0.70),
        ]
        result = associate_captions([fig], blocks, body_font_size=11.0)
        assert result[0].caption == "Figure 1. The main result."
        assert result[0].caption_above is False

    def test_caption_above_figure(self):
        fig = _fig(page=1, y_start=0.40, y_end=0.70, x_start=0.10, x_end=0.90)
        blocks = [
            _block("Figure 2. Setup diagram.", page=1, y_top=0.33, y_bottom=0.36, font_size=10.0, x_left=0.10, x_right=0.70),
        ]
        result = associate_captions([fig], blocks, body_font_size=11.0)
        assert "Figure 2" in result[0].caption
        assert result[0].caption_above is True

    def test_distant_block_not_associated(self):
        fig = _fig(page=1, y_start=0.30, y_end=0.60)
        blocks = [
            _block("Far away text", page=1, y_top=0.85, y_bottom=0.88),
        ]
        result = associate_captions([fig], blocks, body_font_size=11.0)
        assert result[0].caption == ""

    def test_no_text_blocks(self):
        fig = _fig()
        result = associate_captions([fig], [], body_font_size=11.0)
        assert result[0].caption == ""

    def test_no_figures(self):
        result = associate_captions([], [_block("text")], body_font_size=11.0)
        assert result == []


# ═══════════════════════════════════════════════
# Multi-line caption merging
# ═══════════════════════════════════════════════

class TestMergeCaptionLines:
    def test_continues_same_font(self):
        blocks = [
            _block("Figure 1. First line of the caption", page=1, y_top=0.60, y_bottom=0.62, font_size=10.0),
            _block("continues on the second line.", page=1, y_top=0.63, y_bottom=0.65, font_size=10.0),
        ]
        candidate = CaptionCandidate(
            block=blocks[0], block_index=0,
            is_above=False, distance=0.02,
            keyword_score=1.0, font_score=0.8, alignment_score=0.5,
        )
        merged = _merge_caption_lines(candidate, blocks, body_font_size=11.0)
        assert "continues on the second line" in merged
        assert "Figure 1" in merged

    def test_stops_at_large_gap(self):
        blocks = [
            _block("Figure 1. Caption start", page=1, y_top=0.60, y_bottom=0.62, font_size=10.0),
            _block("Unrelated paragraph.", page=1, y_top=0.70, y_bottom=0.72, font_size=11.0),
        ]
        candidate = CaptionCandidate(
            block=blocks[0], block_index=0,
            is_above=False, distance=0.02,
            keyword_score=1.0, font_score=0.8, alignment_score=0.5,
        )
        merged = _merge_caption_lines(candidate, blocks, body_font_size=11.0)
        assert "Unrelated" not in merged

    def test_stops_at_new_caption(self):
        blocks = [
            _block("Figure 1. First caption", page=1, y_top=0.60, y_bottom=0.62, font_size=10.0),
            _block("Figure 2. Second caption", page=1, y_top=0.63, y_bottom=0.65, font_size=10.0),
        ]
        candidate = CaptionCandidate(
            block=blocks[0], block_index=0,
            is_above=False, distance=0.02,
            keyword_score=1.0, font_score=0.8, alignment_score=0.5,
        )
        merged = _merge_caption_lines(candidate, blocks, body_font_size=11.0)
        assert "Figure 2" not in merged


# ═══════════════════════════════════════════════
# Document-level caption association
# ═══════════════════════════════════════════════

class TestAssociateCaptionsDocument:
    def test_across_pages(self):
        figs = {
            1: [_fig(page=1, y_start=0.30, y_end=0.60)],
            2: [_fig(page=2, y_start=0.20, y_end=0.50)],
        }
        blocks = {
            1: [_block("Figure 1. Page one.", page=1, y_top=0.62, y_bottom=0.65, font_size=10.0, x_left=0.10)],
            2: [_block("Figure 2. Page two.", page=2, y_top=0.52, y_bottom=0.55, font_size=10.0, x_left=0.10)],
        }
        result = associate_captions_document(figs, blocks, body_font_size=11.0)
        assert "Figure 1" in result[1][0].caption
        assert "Figure 2" in result[2][0].caption


# ═══════════════════════════════════════════════
# Context enrichment
# ═══════════════════════════════════════════════

class TestAssociateContext:
    def test_nearest_heading_assigned(self):
        figs = {
            1: [_fig(page=1, y_start=0.50, y_end=0.70)],
        }
        blocks = {
            1: [
                _block("3.1 Method", page=1, y_top=0.10, y_bottom=0.13),
                _block("Some body text.", page=1, y_top=0.20, y_bottom=0.22),
            ],
        }
        heading_map = {1: [("3.1 Method", 0.10)]}
        chapter_map = {1: "Chapter 3"}

        result = associate_context(figs, blocks, heading_map, chapter_map)
        assert result[1][0].nearest_heading == "3.1 Method"
        assert result[1][0].chapter == "Chapter 3"

    def test_context_text_collected(self):
        figs = {
            1: [_fig(page=1, y_start=0.40, y_end=0.60)],
        }
        blocks = {
            1: [
                _block("Nearby text above figure.", page=1, y_top=0.30, y_bottom=0.35),
                _block("Nearby text below figure.", page=1, y_top=0.62, y_bottom=0.67),
            ],
        }
        result = associate_context(figs, blocks)
        assert "Nearby text" in result[1][0].semantic_context


# ═══════════════════════════════════════════════
# Full pipeline detection on synthetic PDF
# ═══════════════════════════════════════════════

class TestFigureDetectorFullPDF:
    def test_text_only_page_no_figures(self, tmp_path):
        path = tmp_path / "text_only.pdf"
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 100), "Just text on this page.", fontsize=11)
        page.insert_text((72, 120), "More text here.", fontsize=11)
        doc.save(path)
        doc.close()

        doc = fitz.open(path)
        figures = detect_figures_on_page(
            doc[0], 1, body_font_size=11.0,
            use_pixel_validation=False,
            use_drawing_detection=False,
        )
        doc.close()
        assert len(figures) == 0

    def test_page_with_large_gap(self, tmp_path):
        """A large gap should be detected as a candidate (without pixel validation)."""
        path = tmp_path / "gap.pdf"
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 60), "Text at top.", fontsize=11)
        # Large gap from ~80 to ~650
        page.insert_text((72, 700), "Text at bottom.", fontsize=11)
        doc.save(path)
        doc.close()

        doc = fitz.open(path)
        figures = detect_figures_on_page(
            doc[0], 1, body_font_size=11.0,
            use_pixel_validation=False,
            use_drawing_detection=False,
        )
        doc.close()
        # Without pixel validation, whitespace gaps above threshold → candidate
        assert len(figures) >= 1
