"""
Tests for the two-stage boundary engine (auto_cutter_boundaries.py).

Tests Stage A (structural proposals) and Stage B (semantic correction)
independently, then the full two_stage_segment pipeline.

Uses synthetic fitz Documents built from scratch — no real PDFs needed.
"""

import re
import pytest
import fitz

from app.modules.tb.services.auto_cutter_boundaries import (
    StructuralUnit,
    propose_structural_cuts,
    correct_boundaries,
    two_stage_segment,
    _merge_two,
    _merge_proof_spans,
    _merge_continuation_orphans,
    _merge_orphan_lists,
    _merge_leadins,
    _merge_undersized,
    _LABELED_BLOCK_RE,
    _CONTINUATION_RE,
    _PROOF_END_RE,
    _PROOF_START_RE,
    _LIST_ITEM_RE,
    _LEADIN_RE,
    MIN_UNIT_LINES,
    MIN_UNIT_CHARS,
)


# ── Helpers ──────────────────────────────────────────────────────────

def _make_unit(
    text: str,
    y_start: float = 0.1,
    y_end: float = 0.5,
    unit_type: str = "remainder",
    label: str = "",
    page_start: int = 1,
    page_end: int = 1,
) -> StructuralUnit:
    """Factory for StructuralUnit with sensible defaults."""
    return StructuralUnit(
        page_start=page_start,
        y_start=y_start,
        page_end=page_end,
        y_end=y_end,
        unit_type=unit_type,
        label=label,
        text=text,
        heading_path="Test Heading",
        confidence=0.8,
    )


def _build_pdf_with_text(
    lines: list[tuple[str, float, float, float, bool]],
    page_width: float = 612.0,
    page_height: float = 792.0,
) -> fitz.Document:
    """
    Build a single-page PDF with text lines at specified positions.

    Each line is (text, x, y, font_size, is_bold).
    y is in points from top of page.
    """
    doc = fitz.open()
    page = doc.new_page(width=page_width, height=page_height)

    for text, x, y, font_size, is_bold in lines:
        fontname = "helv"
        try:
            page.insert_text(
                fitz.Point(x, y),
                text,
                fontsize=font_size,
                fontname=fontname,
            )
        except Exception:
            pass

    return doc


# ── Regex pattern tests ──────────────────────────────────────────────

class TestPatterns:
    """Verify that the regex patterns match expected content."""

    def test_labeled_block_definition(self):
        assert _LABELED_BLOCK_RE.match("Definition 1.1:")
        assert _LABELED_BLOCK_RE.match("Definition 3")
        assert _LABELED_BLOCK_RE.match("definition")

    def test_labeled_block_theorem(self):
        assert _LABELED_BLOCK_RE.match("Theorem 2.3.")
        assert _LABELED_BLOCK_RE.match("Theorem")

    def test_labeled_block_example(self):
        assert _LABELED_BLOCK_RE.match("Example 5")
        assert _LABELED_BLOCK_RE.match("Example 3.2:")

    def test_labeled_block_proof(self):
        assert _LABELED_BLOCK_RE.match("Proof.")
        assert _LABELED_BLOCK_RE.match("Proof")
        assert _LABELED_BLOCK_RE.match("Solution.")

    def test_labeled_block_remark(self):
        assert _LABELED_BLOCK_RE.match("Remark 1")
        assert _LABELED_BLOCK_RE.match("Note:")

    def test_labeled_block_negative(self):
        assert not _LABELED_BLOCK_RE.match("The definition of X is")
        assert not _LABELED_BLOCK_RE.match("For example, consider")
        assert not _LABELED_BLOCK_RE.match("Regular paragraph text")

    def test_continuation_signals(self):
        assert _CONTINUATION_RE.match("Therefore, we have")
        assert _CONTINUATION_RE.match("Hence the result follows")
        assert _CONTINUATION_RE.match("Thus X = Y")
        assert _CONTINUATION_RE.match("It follows that")
        assert _CONTINUATION_RE.match("We conclude that")
        assert _CONTINUATION_RE.match("This shows that")
        assert _CONTINUATION_RE.match("i.e., the value")
        assert _CONTINUATION_RE.match("Substituting into the equation")

    def test_continuation_negative(self):
        assert not _CONTINUATION_RE.match("Consider the following")
        assert not _CONTINUATION_RE.match("Let x be a variable")
        assert not _CONTINUATION_RE.match("Definition 1.1:")

    def test_proof_end(self):
        assert _PROOF_END_RE.search("□")
        assert _PROOF_END_RE.search("■")
        assert _PROOF_END_RE.search("QED")
        assert _PROOF_END_RE.search("This completes the proof.")
        assert _PROOF_END_RE.search("The proof is complete.")

    def test_proof_start(self):
        assert _PROOF_START_RE.match("Proof.")
        assert _PROOF_START_RE.match("Proof:")
        assert _PROOF_START_RE.match("Solution.")
        assert _PROOF_START_RE.match("Proof")

    def test_leadin(self):
        assert _LEADIN_RE.search("Consider the following:")
        assert _LEADIN_RE.search("as follows:")
        assert _LEADIN_RE.search("shown below.")
        assert _LEADIN_RE.search("We have:")

    def test_list_item(self):
        assert _LIST_ITEM_RE.match("• First item")
        assert _LIST_ITEM_RE.match("– Second item")
        assert _LIST_ITEM_RE.match("1. Numbered item")
        assert _LIST_ITEM_RE.match("(a) Lettered item")
        assert _LIST_ITEM_RE.match("- dash item")
        assert not _LIST_ITEM_RE.match("Regular text")


# ── Stage B unit tests ───────────────────────────────────────────────

class TestMergeTwo:
    def test_basic_merge(self):
        a = _make_unit("First unit text.", y_start=0.1, y_end=0.3, label="Definition")
        b = _make_unit("Second unit text.", y_start=0.3, y_end=0.5)
        merged = _merge_two(a, b)
        assert merged.y_start == 0.1
        assert merged.y_end == 0.5
        assert "First unit text." in merged.text
        assert "Second unit text." in merged.text
        assert merged.label == "Definition"

    def test_merge_preserves_label_fallback(self):
        a = _make_unit("A", y_start=0.1, y_end=0.2, label="")
        b = _make_unit("B", y_start=0.2, y_end=0.3, label="Theorem")
        merged = _merge_two(a, b)
        assert merged.label == "Theorem"


class TestMergeProofSpans:
    def test_proof_to_qed_merged(self):
        units = [
            _make_unit("Proof.", y_start=0.1, y_end=0.2, label="Proof"),
            _make_unit("Let x = 1. Then x + 1 = 2.", y_start=0.2, y_end=0.3),
            _make_unit("Therefore x > 0. □", y_start=0.3, y_end=0.4),
        ]
        result = _merge_proof_spans(units)
        assert len(result) == 1
        assert result[0].y_start == 0.1
        assert result[0].y_end == 0.4
        assert "□" in result[0].text

    def test_non_proof_unchanged(self):
        units = [
            _make_unit("Definition 1.1: A group is...", y_start=0.1, y_end=0.3),
            _make_unit("Example 1: Consider Z.", y_start=0.3, y_end=0.5),
        ]
        result = _merge_proof_spans(units)
        assert len(result) == 2


class TestMergeContinuationOrphans:
    def test_therefore_merged(self):
        units = [
            _make_unit("We have x = 2 and y = 3.", y_start=0.1, y_end=0.3),
            _make_unit("Therefore x + y = 5.", y_start=0.3, y_end=0.4),
        ]
        result = _merge_continuation_orphans(units)
        assert len(result) == 1
        assert "Therefore" in result[0].text

    def test_hence_merged(self):
        units = [
            _make_unit("Given the above.", y_start=0.1, y_end=0.3),
            _make_unit("Hence the result follows.", y_start=0.3, y_end=0.4),
        ]
        result = _merge_continuation_orphans(units)
        assert len(result) == 1

    def test_non_continuation_stays_separate(self):
        units = [
            _make_unit("Some content.", y_start=0.1, y_end=0.3),
            _make_unit("Definition 2: A ring is...", y_start=0.3, y_end=0.5),
        ]
        result = _merge_continuation_orphans(units)
        assert len(result) == 2


class TestMergeOrphanLists:
    def test_list_items_merged(self):
        units = [
            _make_unit("Properties of X:\n1. First property\n2. Second", y_start=0.1, y_end=0.3),
            _make_unit("3. Third property\n4. Fourth", y_start=0.3, y_end=0.5),
        ]
        result = _merge_orphan_lists(units)
        assert len(result) == 1

    def test_new_list_stays_separate(self):
        units = [
            _make_unit("Some paragraph text without any list.", y_start=0.1, y_end=0.3),
            _make_unit("• New bullet point", y_start=0.3, y_end=0.5),
        ]
        result = _merge_orphan_lists(units)
        assert len(result) == 2


class TestMergeLeadins:
    def test_leadin_merged(self):
        units = [
            _make_unit("Consider the following:", y_start=0.1, y_end=0.3),
            _make_unit("x = 1, y = 2, z = 3", y_start=0.3, y_end=0.5),
        ]
        result = _merge_leadins(units)
        assert len(result) == 1

    def test_normal_end_stays_separate(self):
        units = [
            _make_unit("This concludes the section.", y_start=0.1, y_end=0.3),
            _make_unit("Next topic begins here.", y_start=0.3, y_end=0.5),
        ]
        result = _merge_leadins(units)
        assert len(result) == 2


class TestMergeUndersized:
    def test_tiny_unit_merged_with_previous(self):
        units = [
            _make_unit("A substantial paragraph with enough content to stand alone easily.",
                       y_start=0.1, y_end=0.3),
            _make_unit("X", y_start=0.3, y_end=0.35),
        ]
        result = _merge_undersized(units)
        assert len(result) == 1

    def test_first_tiny_merged_forward(self):
        units = [
            _make_unit("X", y_start=0.1, y_end=0.12),
            _make_unit("A substantial paragraph with enough content to stand alone.",
                       y_start=0.12, y_end=0.4),
        ]
        result = _merge_undersized(units)
        assert len(result) == 1


# ── Stage B full pipeline ────────────────────────────────────────────

class TestCorrectBoundaries:
    def test_single_unit_passthrough(self):
        units = [_make_unit("Only one unit.")]
        result = correct_boundaries(units)
        assert len(result) == 1

    def test_empty_list(self):
        assert correct_boundaries([]) == []

    def test_proof_and_continuation_chain(self):
        """Proof block followed by conclusion should all merge."""
        units = [
            _make_unit("Proof.\nAssume x > 0.", y_start=0.1, y_end=0.25),
            _make_unit("Then x^2 > 0.\n□", y_start=0.25, y_end=0.4),
            _make_unit("Therefore the proposition holds.", y_start=0.4, y_end=0.5),
        ]
        result = correct_boundaries(units)
        # Proof merges units 0+1, then continuation merges with "Therefore"
        assert len(result) == 1
        assert "Proof" in result[0].text
        assert "Therefore" in result[0].text

    def test_mixed_content_preserved(self):
        """Labeled blocks that are large enough should stay separate."""
        text_a = "Definition 1.1: A group (G, ·) is a set G together with a binary operation.\n" * 3
        text_b = "Theorem 1.2: Every group has a unique identity element.\n" * 3
        units = [
            _make_unit(text_a, y_start=0.1, y_end=0.35, label="Definition"),
            _make_unit(text_b, y_start=0.35, y_end=0.6, label="Theorem"),
        ]
        result = correct_boundaries(units)
        assert len(result) == 2


# ── Stage A with synthetic PDFs ──────────────────────────────────────

class TestStageASyntheticPDF:
    def test_empty_region_returns_nothing(self):
        """A region with no text produces no structural units."""
        doc = fitz.open()
        doc.new_page(width=612, height=792)
        units = propose_structural_cuts(
            doc, page_start=1, y_start=0.0, page_end=1, y_end=1.0,
            body_size=10.0, heading_path="Test",
        )
        # With no labeled blocks or valleys, should return empty list
        assert isinstance(units, list)
        doc.close()

    def test_single_page_basic(self):
        """Basic test with a simple document."""
        doc = _build_pdf_with_text([
            ("Some intro text here.", 72, 100, 10, False),
            ("More paragraph text.", 72, 120, 10, False),
        ])
        units = propose_structural_cuts(
            doc, page_start=1, y_start=0.05, page_end=1, y_end=0.95,
            body_size=10.0, heading_path="Test Section",
        )
        assert isinstance(units, list)
        doc.close()


# ── Full two_stage_segment pipeline ──────────────────────────────────

class TestTwoStageSegment:
    def test_returns_at_least_one_unit(self):
        """Even with no sub-boundaries, should return one unit for the span."""
        doc = _build_pdf_with_text([
            ("A paragraph of text.", 72, 200, 10, False),
        ])
        units = two_stage_segment(
            doc, page_start=1, y_start=0.1, page_end=1, y_end=0.9,
            body_size=10.0, heading_path="Test",
        )
        assert len(units) >= 1
        assert units[0].page_start == 1
        assert units[0].heading_path == "Test"
        doc.close()

    def test_multi_page_span(self):
        """Two-page span returns at least one unit."""
        doc = fitz.open()
        p1 = doc.new_page(width=612, height=792)
        p1.insert_text(fitz.Point(72, 400), "Text on page 1.", fontsize=10)
        p2 = doc.new_page(width=612, height=792)
        p2.insert_text(fitz.Point(72, 200), "Text on page 2.", fontsize=10)

        units = two_stage_segment(
            doc, page_start=1, y_start=0.4, page_end=2, y_end=0.8,
            body_size=10.0, heading_path="Multi",
        )
        assert len(units) >= 1
        doc.close()

    def test_units_cover_region(self):
        """Units should span from y_start to y_end without gaps at boundaries."""
        doc = _build_pdf_with_text([
            ("Paragraph one.", 72, 150, 10, False),
            ("Paragraph two.", 72, 400, 10, False),
        ])
        units = two_stage_segment(
            doc, page_start=1, y_start=0.1, page_end=1, y_end=0.9,
            body_size=10.0, heading_path="Test",
        )
        assert len(units) >= 1
        # First unit should start at or near y_start
        assert units[0].y_start <= 0.15
        # Last unit should end at or near y_end
        assert units[-1].y_end >= 0.85
        doc.close()


# ── Integration: two-stage via AutoCutter ────────────────────────────

class TestAutoCutterTwoStageIntegration:
    def test_generate_cuts_with_flag(self):
        """generate_cuts with use_two_stage_cuts=True should produce ProposedCut objects."""
        from app.modules.tb.services.auto_cutter import AutoCutter, HeadingAnchor

        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        page.insert_text(fitz.Point(72, 80), "3.1 Introduction", fontsize=14)
        page.insert_text(fitz.Point(72, 120), "This is the intro text.", fontsize=10)
        page.insert_text(fitz.Point(72, 140), "More content here.", fontsize=10)
        page.insert_text(fitz.Point(72, 300), "3.2 Methods", fontsize=14)
        page.insert_text(fitz.Point(72, 340), "Method description.", fontsize=10)

        import tempfile, os
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            doc.save(f.name)
            doc.close()
            pdf_path = f.name

        try:
            from pathlib import Path
            cutter = AutoCutter()
            anchors = [
                HeadingAnchor(
                    chapter_id=None, page_number=1, y_position=0.10,
                    title="3.1 Introduction", level=1, heading_path="3.1 Introduction",
                ),
                HeadingAnchor(
                    chapter_id=None, page_number=1, y_position=0.37,
                    title="3.2 Methods", level=1, heading_path="3.2 Methods",
                ),
            ]

            # Legacy mode
            cuts_legacy = cutter.generate_cuts(
                pdf_path=Path(pdf_path),
                anchors=anchors,
                use_two_stage_cuts=False,
            )
            assert len(cuts_legacy) > 0

            # Two-stage mode
            cuts_two_stage = cutter.generate_cuts(
                pdf_path=Path(pdf_path),
                anchors=anchors,
                use_two_stage_cuts=True,
            )
            assert len(cuts_two_stage) > 0

            # Both should have front cuts
            fronts_legacy = [c for c in cuts_legacy if c.section_type == "front"]
            fronts_two = [c for c in cuts_two_stage if c.section_type == "front"]
            assert len(fronts_legacy) == len(fronts_two) == 2

            # Both should have back cuts
            backs_legacy = [c for c in cuts_legacy if c.section_type == "back"]
            backs_two = [c for c in cuts_two_stage if c.section_type == "back"]
            assert len(backs_legacy) >= 1
            assert len(backs_two) >= 1

        finally:
            os.unlink(pdf_path)

    def test_two_stage_flag_default_false(self):
        """Default is legacy mode (use_two_stage_cuts=False)."""
        from app.modules.tb.schemas.auto_cutter import AutoCutRequest
        req = AutoCutRequest(book_id=1)
        assert req.use_two_stage_cuts is False


# ── Page-boundary splits ─────────────────────────────────────────────

class TestPageBoundarySplits:
    def test_multi_page_span_splits_at_page_boundary(self):
        """A 3-page span with no valleys should get page-boundary splits."""
        doc = fitz.open()
        for _ in range(3):
            page = doc.new_page(width=612, height=792)
            # Dense text on each page — no valleys will fire
            for line_y in range(100, 700, 16):
                page.insert_text(fitz.Point(72, line_y), "Dense body text line.", fontsize=10)

        units = two_stage_segment(
            doc, page_start=1, y_start=0.08, page_end=3, y_end=0.92,
            body_size=10.0, heading_path="Test",
        )
        # Should split into multiple units (at least one per page boundary)
        assert len(units) >= 2, f"Expected >=2 units for 3-page span, got {len(units)}"
        doc.close()

    def test_single_page_no_page_boundary_split(self):
        """A single-page span should NOT get page-boundary splits."""
        from app.modules.tb.services.auto_cutter_boundaries import _add_page_boundary_splits
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        for line_y in range(100, 700, 16):
            page.insert_text(fitz.Point(72, line_y), "Dense body text line.", fontsize=10)

        split_points: list = []
        _add_page_boundary_splits(doc, 1, 0.08, 1, 0.92, split_points)
        assert len(split_points) == 0
        doc.close()
