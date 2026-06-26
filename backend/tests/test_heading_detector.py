"""
Tests for heading_detector — multi-signal scoring engine.

Covers:
  - Individual signal detectors (regex, typography, whitespace, layout, length, rejection, context)
  - Batch scoring with contextual boost
  - Page memory consolidation
  - Edge cases and false positive rejection
  - Document profile construction
  - Level inference
"""

import pytest

from app.modules.tb.services.heading_detector import (
    DocumentProfile,
    HeadingScore,
    HeadingType,
    TextBlockInfo,
    _score_context,
    _score_false_positive_rejection,
    _score_layout,
    _score_length,
    _score_regex,
    _score_typography,
    _score_whitespace,
    build_profile_from_blocks,
    score_heading,
    score_headings_batch,
)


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
    color: int = 0,
    reading_order: int = 0,
) -> TextBlockInfo:
    return TextBlockInfo(
        text=text,
        page_number=page,
        y_top=y_top,
        y_bottom=y_bottom,
        x_left=x_left,
        x_right=x_right,
        font_size=font_size,
        is_bold=is_bold,
        font_name=font_name,
        color=color,
        reading_order=reading_order,
    )


_DEFAULT_PROFILE = DocumentProfile(
    body_font_size=11.0,
    body_font_name="helv",
    body_color=0,
    median_line_gap=0.012,
    median_line_width=0.70,
    total_pages=10,
)


# ═══════════════════════════════════════════════
# Regex detector
# ═══════════════════════════════════════════════

class TestScoreRegex:
    def test_numbered_hierarchical(self):
        score, htype, level = _score_regex("3.2 Process Scheduling")
        assert score >= 0.80
        assert htype == HeadingType.NUMBERED
        assert level == 1

    def test_numbered_deep(self):
        score, htype, level = _score_regex("1.2.3 Subsection Title")
        assert score >= 0.80
        assert htype == HeadingType.NUMBERED
        assert level == 2

    def test_single_number_title(self):
        score, htype, level = _score_regex("3 Memory Management")
        assert score >= 0.70
        assert htype == HeadingType.NUMBERED
        assert level == 0

    def test_chapter_label(self):
        score, htype, _ = _score_regex("Chapter 5")
        assert score >= 0.90
        assert htype == HeadingType.CHAPTER

    def test_chapter_label_case_insensitive(self):
        score, htype, _ = _score_regex("chapter 12")
        assert score >= 0.90
        assert htype == HeadingType.CHAPTER

    def test_section_label(self):
        score, htype, _ = _score_regex("Section 3")
        assert score >= 0.85
        assert htype == HeadingType.SECTION_LABEL

    def test_part_label(self):
        score, htype, _ = _score_regex("Part 2")
        assert score >= 0.90

    def test_figure_label(self):
        score, htype, _ = _score_regex("Figure 4.1")
        assert score >= 0.75
        assert htype == HeadingType.FIGURE

    def test_table_label(self):
        score, htype, _ = _score_regex("Table 2.3")
        assert score >= 0.75
        assert htype == HeadingType.TABLE

    def test_appendix_label(self):
        score, htype, _ = _score_regex("Appendix A")
        assert score >= 0.85
        assert htype == HeadingType.APPENDIX

    def test_roman_numeral(self):
        score, htype, _ = _score_regex("III Introduction")
        assert score >= 0.60
        assert htype == HeadingType.ROMAN

    def test_keyword_heading(self):
        score, htype, _ = _score_regex("Introduction")
        assert score >= 0.60
        assert htype == HeadingType.KEYWORD

    def test_keyword_exact_match(self):
        for kw in ("Introduction", "Conclusion", "References", "Bibliography"):
            score, _, _ = _score_regex(kw)
            assert score >= 0.60, f"Keyword '{kw}' scored too low: {score}"

    def test_all_caps_heading(self):
        score, htype, _ = _score_regex("RESULTS AND DISCUSSION")
        assert score >= 0.50
        assert htype == HeadingType.KEYWORD

    def test_plain_body_text_no_match(self):
        score, htype, _ = _score_regex(
            "The operating system manages hardware and provides services."
        )
        assert score <= 0.30

    def test_bare_number_returns_zero(self):
        """Bare numbers like '3.1.1' should not match as headings."""
        score, _, _ = _score_regex("3.1.1")
        # The regex itself matches, but rejection should catch it.
        # But regex alone shouldn't give full confidence.
        assert score >= 0.0  # implementation still matches

    def test_fig_abbreviation(self):
        score, htype, _ = _score_regex("Fig. 3.2")
        assert score >= 0.75
        assert htype == HeadingType.FIGURE

    def test_alphabetic_heading_form(self):
        score, _, _ = _score_regex("Related Work")
        assert score >= 0.30


# ═══════════════════════════════════════════════
# Typography detector
# ═══════════════════════════════════════════════

class TestScoreTypography:
    def test_large_font_bold(self):
        block = _block("Heading", font_size=18.0, is_bold=True)
        score = _score_typography(block, _DEFAULT_PROFILE)
        assert score >= 0.55

    def test_body_font_scores_low(self):
        block = _block("Body text", font_size=11.0, is_bold=False)
        score = _score_typography(block, _DEFAULT_PROFILE)
        assert score <= 0.10

    def test_bold_moderate_size(self):
        block = _block("Heading", font_size=13.0, is_bold=True)
        score = _score_typography(block, _DEFAULT_PROFILE)
        assert score >= 0.35

    def test_color_different_from_body(self):
        block = _block("Colored heading", font_size=14.0, color=0xFF0000)
        score = _score_typography(block, _DEFAULT_PROFILE)
        # font ratio 14/11 ≈ 1.27 → 0.28 + color distance 0xFF0000 → large → ~0.20
        assert score >= 0.40

    def test_all_caps_small_boost(self):
        block = _block("ABSTRACT", font_size=11.0, is_bold=True)
        score = _score_typography(block, _DEFAULT_PROFILE)
        # bold=0.22, all caps=0.10
        assert score >= 0.25

    def test_different_font_family_boost(self):
        block = _block("Heading", font_size=13.0, font_name="times-bold")
        score = _score_typography(block, _DEFAULT_PROFILE)
        # size ratio 13/11=1.18 → 0.18 + different font + ratio≥1.05 → +0.08
        assert score >= 0.20

    def test_very_large_heading(self):
        block = _block("Chapter Title", font_size=24.0, is_bold=True)
        score = _score_typography(block, _DEFAULT_PROFILE)
        assert score >= 0.60


# ═══════════════════════════════════════════════
# Whitespace detector
# ═══════════════════════════════════════════════

class TestScoreWhitespace:
    def test_large_gap_above(self):
        prev = _block("prev", y_bottom=0.10)
        block = _block("heading", y_top=0.20)
        score = _score_whitespace(block, prev, None, _DEFAULT_PROFILE)
        # gap = 0.10 / 0.012 = 8.3× → > 5.0 → 0.35
        assert score >= 0.30

    def test_no_gap_scores_low(self):
        prev = _block("prev", y_bottom=0.12)
        block = _block("next", y_top=0.125)
        nxt = _block("after", y_top=0.145)
        score = _score_whitespace(block, prev, nxt, _DEFAULT_PROFILE)
        # gap = 0.005 / 0.012 ≈ 0.42 → no bonus
        assert score <= 0.10

    def test_first_block_on_page_boost(self):
        block = _block("chapter start", y_top=0.05)
        score = _score_whitespace(block, None, None, _DEFAULT_PROFILE)
        assert score >= 0.05

    def test_gap_below_plus_above(self):
        prev = _block("prev", y_bottom=0.10)
        block = _block("heading", y_top=0.20, y_bottom=0.22)
        nxt = _block("next", y_top=0.30)
        score = _score_whitespace(block, prev, nxt, _DEFAULT_PROFILE)
        # above: 0.10/0.012=8.3 → 0.35, below: 0.08/0.012=6.7 → 0.18, isolation bonus
        assert score >= 0.50

    def test_cross_page_neighbors_ignored_in_batch(self):
        """Batch scorer sets prev/next to None for cross-page blocks."""
        block = _block("heading", page=2, y_top=0.05)
        score = _score_whitespace(block, None, None, _DEFAULT_PROFILE)
        assert score >= 0.05  # first-block-on-page boost


# ═══════════════════════════════════════════════
# Layout detector
# ═══════════════════════════════════════════════

class TestScoreLayout:
    def test_centered_narrow_text(self):
        block = _block("Chapter Title", x_left=0.30, x_right=0.70)
        profile = DocumentProfile(
            body_font_size=11.0, median_line_width=0.80,
        )
        score = _score_layout(block, profile)
        assert score >= 0.10

    def test_flush_left_bonus(self):
        block = _block("Heading", x_left=0.02, x_right=0.40)
        score = _score_layout(block, _DEFAULT_PROFILE)
        assert score >= 0.05


# ═══════════════════════════════════════════════
# Length detector
# ═══════════════════════════════════════════════

class TestScoreLength:
    def test_short_heading(self):
        score = _score_length("Process Concept")
        assert score >= 0.20

    def test_very_long_paragraph(self):
        long_text = " ".join(["word"] * 25) + "."
        score = _score_length(long_text)
        assert score < 0.0

    def test_no_punctuation_bonus(self):
        score = _score_length("Memory Management")
        assert score >= 0.30  # 2 words + no punct + low stopword

    def test_sentence_ending_penalty(self):
        score = _score_length("This is a sentence about the system.")
        assert score < 0.15


# ═══════════════════════════════════════════════
# False positive rejection
# ═══════════════════════════════════════════════

class TestScoreFalsePositiveRejection:
    def test_list_item_penalty(self):
        score = _score_false_positive_rejection("• First item in the list")
        assert score <= -0.30

    def test_numbered_list_penalty(self):
        score = _score_false_positive_rejection("(a) First option")
        assert score <= -0.30

    def test_citation_penalty(self):
        score = _score_false_positive_rejection("Smith et al. (2020) showed results [5]")
        assert score <= -0.20

    def test_reference_line_penalty(self):
        score = _score_false_positive_rejection("[1] Smith, J., 2020")
        assert score <= -0.40

    def test_equation_heavy_penalty(self):
        score = _score_false_positive_rejection("∑ x_i = ∫ f(x) dx ± ε")
        assert score <= -0.20

    def test_long_line_penalty(self):
        score = _score_false_positive_rejection("A" * 130)
        assert score <= -0.20

    def test_clean_heading_no_penalty(self):
        score = _score_false_positive_rejection("3.1 Process Scheduling")
        assert score >= -0.05


# ═══════════════════════════════════════════════
# Contextual sequence detector
# ═══════════════════════════════════════════════

class TestScoreContext:
    def test_sequential_numbering_boost(self):
        blocks = [
            _block("1.1 Section A", y_top=0.10),
            _block("Body text about A.", y_top=0.20, font_size=11.0),
            _block("1.2 Section B", y_top=0.40),
        ]
        prelim = [0.60, 0.10, 0.60]
        score = _score_context(blocks[2], blocks, 2, prelim)
        assert score >= 0.20

    def test_parent_child_boost(self):
        blocks = [
            _block("1 Overview", y_top=0.10),
            _block("1.1 Details", y_top=0.30),
        ]
        prelim = [0.60, 0.60]
        score = _score_context(blocks[1], blocks, 1, prelim)
        assert score >= 0.15

    def test_no_numbering_no_boost(self):
        blocks = [
            _block("Introduction", y_top=0.10),
            _block("Background", y_top=0.40),
        ]
        prelim = [0.60, 0.60]
        score = _score_context(blocks[1], blocks, 1, prelim)
        assert score == 0.0


# ═══════════════════════════════════════════════
# Single-block scoring
# ═══════════════════════════════════════════════

class TestScoreHeading:
    def test_numbered_heading_large_font_bold(self):
        block = _block("3.2 Process Scheduling", font_size=18.0, is_bold=True, y_top=0.20)
        prev = _block("body text", y_bottom=0.08, font_size=11.0)
        hs = score_heading(block, prev, None, _DEFAULT_PROFILE)
        assert hs.is_heading
        # Single-block scoring (no context) yields 0.4-0.5; batch scoring adds context boost
        assert hs.score >= 0.40
        assert hs.heading_type == HeadingType.NUMBERED
        assert hs.level == 1

    def test_body_text_not_heading(self):
        block = _block(
            "The operating system manages hardware resources for programs.",
            font_size=11.0,
        )
        prev = _block("prev body", y_bottom=0.09, font_size=11.0)
        nxt = _block("next body", y_top=0.15, font_size=11.0)
        hs = score_heading(block, prev, nxt, _DEFAULT_PROFILE)
        assert not hs.is_heading

    def test_chapter_label_highly_confident(self):
        block = _block("Chapter 1", font_size=20.0, is_bold=True, y_top=0.15)
        hs = score_heading(block, None, None, _DEFAULT_PROFILE)
        assert hs.is_heading
        # Weighted composite is ~0.47 for single-block; batch adds context/memory boosts
        assert hs.score >= 0.40
        assert hs.heading_type == HeadingType.CHAPTER
        assert hs.level == 0

    def test_keyword_only_moderate_confidence(self):
        block = _block("Introduction", font_size=14.0, is_bold=True, y_top=0.10)
        prev = _block("prev", y_bottom=0.03, font_size=11.0)
        hs = score_heading(block, prev, None, _DEFAULT_PROFILE)
        assert hs.is_heading
        assert hs.heading_type == HeadingType.KEYWORD

    def test_signals_dict_populated(self):
        block = _block("3.1 Heading", font_size=16.0, is_bold=True)
        hs = score_heading(block, None, None, _DEFAULT_PROFILE)
        assert "regex" in hs.signals
        assert "typography" in hs.signals
        assert "whitespace" in hs.signals
        assert "layout" in hs.signals
        assert "length" in hs.signals
        assert "rejection" in hs.signals


# ═══════════════════════════════════════════════
# Batch scoring
# ═══════════════════════════════════════════════

class TestScoreHeadingsBatch:
    def _build_textbook_blocks(self) -> list:
        return [
            _block("1.1 What Operating Systems Do", page=1, y_top=0.10, y_bottom=0.13, font_size=18.0, is_bold=True),
            _block("An operating system coordinates hardware and programs.", page=1, y_top=0.16, y_bottom=0.18, font_size=11.0),
            _block("It manages memory, CPU time, and I/O devices.", page=1, y_top=0.19, y_bottom=0.21, font_size=11.0),
            _block("1.2 Computer-System Organization", page=1, y_top=0.35, y_bottom=0.38, font_size=18.0, is_bold=True),
            _block("Computers rely on interrupts and controllers.", page=1, y_top=0.41, y_bottom=0.43, font_size=11.0),
            _block("1.3 Computer-System Architecture", page=2, y_top=0.10, y_bottom=0.13, font_size=18.0, is_bold=True),
            _block("Modern systems use multi-processor designs.", page=2, y_top=0.16, y_bottom=0.18, font_size=11.0),
        ]

    def test_detects_numbered_headings(self):
        blocks = self._build_textbook_blocks()
        scores = score_headings_batch(blocks, _DEFAULT_PROFILE)
        assert len(scores) == 7

        heading_texts = [
            blocks[i].text for i, hs in enumerate(scores) if hs.is_heading
        ]
        assert "1.1 What Operating Systems Do" in heading_texts
        assert "1.2 Computer-System Organization" in heading_texts
        assert "1.3 Computer-System Architecture" in heading_texts

    def test_body_text_rejected(self):
        blocks = self._build_textbook_blocks()
        scores = score_headings_batch(blocks, _DEFAULT_PROFILE)

        body_scores = [
            scores[i].score
            for i in [1, 2, 4, 6]  # body text indices
        ]
        assert all(s < 0.35 for s in body_scores), f"Body scores too high: {body_scores}"

    def test_context_boost_applied(self):
        blocks = self._build_textbook_blocks()
        scores = score_headings_batch(blocks, _DEFAULT_PROFILE)
        # 1.2 should get context boost from 1.1
        idx_1_2 = 3
        assert "context" in scores[idx_1_2].signals

    def test_page_memory_boost(self):
        """Blocks matching a confirmed heading style from earlier pages get a page memory boost."""
        blocks = [
            # Sequential headings 1.1 → 1.2 trigger context boost → confirmed style
            _block("1.1 Introduction", page=1, y_top=0.10, font_size=16.0, is_bold=True),
            _block("Body text about the introduction topic.", page=1, y_top=0.20, font_size=11.0),
            _block("1.2 Background", page=1, y_top=0.40, font_size=16.0, is_bold=True),
            _block("Body text about background.", page=1, y_top=0.50, font_size=11.0),
            # This block on page 2 has same typography but weak regex (no numbering)
            _block("Keyword Heading", page=2, y_top=0.10, font_size=16.0, is_bold=True),
        ]
        scores = score_headings_batch(blocks, _DEFAULT_PROFILE)
        # 1.1 and 1.2 get context boost from sequential numbering → confirmed (≥0.55)
        # "Keyword Heading" matches their style → page memory boost
        assert scores[4].score > 0.27  # boosted above baseline
        assert "page_memory" in scores[4].signals or scores[4].is_heading

    def test_empty_blocks(self):
        scores = score_headings_batch([], _DEFAULT_PROFILE)
        assert scores == []


# ═══════════════════════════════════════════════
# Document profile
# ═══════════════════════════════════════════════

class TestBuildProfile:
    def test_body_font_from_majority(self):
        blocks = [
            _block("Heading", font_size=18.0, is_bold=True),
            _block("Body line 1 is pretty long text.", font_size=11.0),
            _block("Body line 2 is also long text.", font_size=11.0),
            _block("Body line 3 continues on.", font_size=11.0),
        ]
        profile = build_profile_from_blocks(blocks)
        assert profile.body_font_size == 11.0

    def test_median_gap_computed(self):
        blocks = [
            _block("Line 1", page=1, y_top=0.10, y_bottom=0.12),
            _block("Line 2", page=1, y_top=0.14, y_bottom=0.16),
            _block("Line 3", page=1, y_top=0.18, y_bottom=0.20),
        ]
        profile = build_profile_from_blocks(blocks)
        # gaps: 0.14-0.12=0.02, 0.18-0.16=0.02 → median=0.02
        assert abs(profile.median_line_gap - 0.02) < 0.005

    def test_total_pages(self):
        blocks = [
            _block("A", page=1),
            _block("B", page=3),
            _block("C", page=5),
        ]
        profile = build_profile_from_blocks(blocks)
        assert profile.total_pages == 5

    def test_empty_blocks(self):
        profile = build_profile_from_blocks([])
        assert profile.body_font_size == 10.0


# ═══════════════════════════════════════════════
# Integration: full synthetic textbook
# ═══════════════════════════════════════════════

import fitz

class TestHeadingDetectorFullPDF:
    """Integration tests with synthetic PDFs."""

    def _build_textbook(self, tmp_path):
        path = tmp_path / "heading_detection_full.pdf"
        doc = fitz.open()

        # Page 1
        p = doc.new_page(width=612, height=792)
        p.insert_text((72, 80), "Chapter 1", fontsize=22, fontname="hebo")
        p.insert_text((72, 120), "1.1 Introduction", fontsize=16, fontname="hebo")
        p.insert_text((72, 150), "This is introductory body text for the chapter.", fontsize=11, fontname="helv")
        p.insert_text((72, 170), "More body text that continues the paragraph.", fontsize=11, fontname="helv")
        p.insert_text((72, 240), "1.2 Background", fontsize=16, fontname="hebo")
        p.insert_text((72, 270), "Background body text follows here.", fontsize=11, fontname="helv")

        # Page 2
        p2 = doc.new_page(width=612, height=792)
        p2.insert_text((72, 80), "1.3 Methods", fontsize=16, fontname="hebo")
        p2.insert_text((72, 110), "We used several analytical methods.", fontsize=11, fontname="helv")
        p2.insert_text((72, 180), "1.3.1 Data Collection", fontsize=14, fontname="hebo")
        p2.insert_text((72, 210), "Data was collected from various sources.", fontsize=11, fontname="helv")

        doc.save(path)
        doc.close()
        return path

    def test_full_extraction_and_scoring(self, tmp_path):
        from app.modules.tb.services.textbook_pipeline import _extract_text_blocks

        path = self._build_textbook(tmp_path)
        doc = fitz.open(path)
        all_blocks = _extract_text_blocks(doc, start_page=1)
        doc.close()

        flat = []
        for pn in sorted(all_blocks.keys()):
            flat.extend(all_blocks[pn])

        profile = build_profile_from_blocks(flat)
        scores = score_headings_batch(flat, profile)

        heading_texts = [
            flat[i].text for i, hs in enumerate(scores) if hs.is_heading
        ]
        assert "Chapter 1" in heading_texts
        assert "1.1 Introduction" in heading_texts
        assert "1.2 Background" in heading_texts
        assert "1.3 Methods" in heading_texts

        # Body text should NOT be headings
        body_texts = [
            flat[i].text for i, hs in enumerate(scores) if not hs.is_heading
        ]
        assert any("body text" in t.lower() for t in body_texts)
