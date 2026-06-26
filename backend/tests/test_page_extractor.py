"""
Tests for the Hybrid Page Extractor
====================================
Tests the core extraction engine: native extraction, OCR fallback logic,
quality assessment, and block merging.

Uses a minimal in-memory PDF created with PyMuPDF.
"""

import fitz
import pytest
import tempfile
from pathlib import Path

from app.modules.tb.services.page_extractor import (
    ExtractionMethod,
    HybridPageExtractor,
    TextBlock,
    PageExtractionResult,
    _extract_native,
    _assess_native_confidence,
    _should_use_ocr,
    _merge_native_and_ocr,
    _parse_tesseract_confidence,
)


# ── Fixtures ──────────────────────────────────────────────────

def _create_text_pdf(text_lines: list[tuple[str, float, float, float]], page_count: int = 1) -> Path:
    """
    Create a minimal PDF with text lines.

    text_lines: list of (text, x, y, font_size) — positions in points.
    """
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    doc = fitz.open()

    for _ in range(page_count):
        page = doc.new_page(width=612, height=792)
        for text, x, y, font_size in text_lines:
            page.insert_text(
                (x, y),
                text,
                fontsize=font_size,
                fontname="helv",
            )

    doc.save(tmp.name)
    doc.close()
    return Path(tmp.name)


def _create_blank_pdf(page_count: int = 1) -> Path:
    """Create a PDF with blank pages (no text layer)."""
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    doc = fitz.open()
    for _ in range(page_count):
        doc.new_page(width=612, height=792)
    doc.save(tmp.name)
    doc.close()
    return Path(tmp.name)


def _create_textbook_like_pdf() -> Path:
    """Create a multi-page PDF with heading + body text structure."""
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    doc = fitz.open()

    # Page 1: Chapter heading + body paragraphs
    page1 = doc.new_page(width=612, height=792)
    page1.insert_text((72, 72), "Chapter 3 Process Concept", fontsize=18, fontname="helv")
    page1.insert_text((72, 120), "A process is a program in execution. It includes the program", fontsize=11, fontname="helv")
    page1.insert_text((72, 136), "counter, process stack, and data section. A process also", fontsize=11, fontname="helv")
    page1.insert_text((72, 152), "includes a heap which is dynamically allocated memory.", fontsize=11, fontname="helv")
    page1.insert_text((72, 200), "3.1 Process Scheduling", fontsize=14, fontname="helv")
    page1.insert_text((72, 230), "The objective of multiprogramming is to have some process", fontsize=11, fontname="helv")
    page1.insert_text((72, 246), "running at all times, to maximize CPU utilization.", fontsize=11, fontname="helv")

    # Page 2: More body text
    page2 = doc.new_page(width=612, height=792)
    page2.insert_text((72, 72), "3.2 Operations on Processes", fontsize=14, fontname="helv")
    page2.insert_text((72, 110), "The processes in most systems can execute concurrently,", fontsize=11, fontname="helv")
    page2.insert_text((72, 126), "and they may be created and deleted dynamically.", fontsize=11, fontname="helv")
    page2.insert_text((72, 180), "Definition: A zombie process is one that has finished", fontsize=11, fontname="helv")
    page2.insert_text((72, 196), "execution but still has an entry in the process table.", fontsize=11, fontname="helv")

    doc.save(tmp.name)
    doc.close()
    return Path(tmp.name)


# ── Unit tests: Native extraction ──────────────────────────────

class TestNativeExtraction:
    """Tests for the PyMuPDF-based native text extraction."""

    def test_extracts_text_with_metadata(self):
        pdf_path = _create_text_pdf([
            ("Hello World", 72, 100, 12),
            ("3.1 Section Title", 72, 200, 16),
        ])
        doc = fitz.open(str(pdf_path))
        result = _extract_native(doc[0], page_number=1)
        doc.close()

        assert result.method == ExtractionMethod.NATIVE
        assert result.confidence > 0.0
        assert len(result.blocks) >= 2
        assert result.page_number == 1

        # Check first block
        b = result.blocks[0]
        assert "Hello" in b.text or "Section" in b.text
        assert b.page_number == 1
        assert b.font_size > 0
        assert 0 <= b.x <= 1
        assert 0 <= b.y <= 1
        assert b.width > 0
        assert b.height > 0
        assert b.x_abs > 0
        assert b.y_abs > 0
        assert b.method == ExtractionMethod.NATIVE

    def test_blank_page_returns_empty(self):
        pdf_path = _create_blank_pdf()
        doc = fitz.open(str(pdf_path))
        result = _extract_native(doc[0], page_number=1)
        doc.close()

        assert len(result.blocks) == 0
        assert result.confidence == 0.0
        assert result.total_chars == 0

    def test_reading_order_preserved(self):
        pdf_path = _create_text_pdf([
            ("First Line", 72, 100, 12),
            ("Second Line", 72, 200, 12),
            ("Third Line", 72, 300, 12),
        ])
        doc = fitz.open(str(pdf_path))
        result = _extract_native(doc[0], page_number=1)
        doc.close()

        texts = [b.text for b in result.blocks]
        assert texts.index("First Line") < texts.index("Second Line")
        assert texts.index("Second Line") < texts.index("Third Line")

        # Reading order indices should be sequential
        for i, b in enumerate(result.blocks):
            assert b.reading_order == i

    def test_normalised_coordinates_in_range(self):
        pdf_path = _create_text_pdf([
            ("Test text at various positions", 72, 400, 12),
        ])
        doc = fitz.open(str(pdf_path))
        result = _extract_native(doc[0], page_number=1)
        doc.close()

        for b in result.blocks:
            assert 0 <= b.x <= 1, f"x out of range: {b.x}"
            assert 0 <= b.y <= 1, f"y out of range: {b.y}"
            assert b.width > 0
            assert b.height > 0
            assert b.x + b.width <= 1.01  # small float tolerance


# ── Unit tests: Confidence assessment ─────────────────────────

class TestConfidenceAssessment:
    """Tests for the native extraction quality scorer."""

    def test_high_confidence_for_rich_page(self):
        pdf_path = _create_textbook_like_pdf()
        doc = fitz.open(str(pdf_path))
        result = _extract_native(doc[0], page_number=1)
        doc.close()

        assert result.confidence >= 0.5

    def test_zero_confidence_for_empty(self):
        conf = _assess_native_confidence([], 0, 0.0)
        assert conf == 0.0

    def test_low_confidence_for_minimal_text(self):
        # Create a tiny block
        blocks = [TextBlock(
            page_number=1, reading_order=0, text="Hi",
            x=0.1, y=0.1, width=0.1, height=0.01,
            x_abs=61, y_abs=79, width_abs=61, height_abs=8,
            font_size=10, is_bold=False, font_name="helv",
        )]
        conf = _assess_native_confidence(blocks, 2, 0.001)
        assert conf < 0.5


# ── Unit tests: OCR routing decision ─────────────────────────

class TestOCRRouting:
    """Tests for the _should_use_ocr decision function."""

    def test_ocr_needed_for_blank_page(self):
        pdf_path = _create_blank_pdf()
        doc = fitz.open(str(pdf_path))
        native = _extract_native(doc[0], page_number=1)
        assert _should_use_ocr(native, doc[0]) is True
        doc.close()

    def test_ocr_not_needed_for_text_page(self):
        pdf_path = _create_textbook_like_pdf()
        doc = fitz.open(str(pdf_path))
        native = _extract_native(doc[0], page_number=1)
        assert _should_use_ocr(native, doc[0]) is False
        doc.close()


class TestOcrConfidenceParsing:
    """Tests for Tesseract confidence normalisation."""

    def test_accepts_numeric_strings(self):
        assert _parse_tesseract_confidence("96.481277") == pytest.approx(96.481277)
        assert _parse_tesseract_confidence("42") == pytest.approx(42.0)

    def test_rejects_invalid_and_negative_values(self):
        assert _parse_tesseract_confidence("-1") is None
        assert _parse_tesseract_confidence("") is None
        assert _parse_tesseract_confidence("not-a-number") is None


# ── Unit tests: Merge logic ────────────────────────────────

class TestMergeLogic:
    """Tests for the native+OCR merge strategy."""

    def test_empty_ocr_returns_native(self):
        native = PageExtractionResult(
            page_number=1, page_width=612, page_height=792,
            blocks=[TextBlock(
                page_number=1, reading_order=0, text="Native text",
                x=0.1, y=0.1, width=0.3, height=0.02,
                x_abs=61, y_abs=79, width_abs=184, height_abs=16,
                font_size=11, is_bold=False, font_name="helv",
            )],
            method=ExtractionMethod.NATIVE, confidence=0.8,
            total_chars=11,
        )
        ocr = PageExtractionResult(
            page_number=1, page_width=612, page_height=792,
            blocks=[],
            method=ExtractionMethod.OCR_TESSERACT, confidence=0.0,
        )
        merged = _merge_native_and_ocr(native, ocr)
        assert merged.method == ExtractionMethod.NATIVE
        assert len(merged.blocks) == 1

    def test_empty_native_returns_ocr(self):
        native = PageExtractionResult(
            page_number=1, page_width=612, page_height=792,
            blocks=[],
            method=ExtractionMethod.NATIVE, confidence=0.0,
        )
        ocr = PageExtractionResult(
            page_number=1, page_width=612, page_height=792,
            blocks=[TextBlock(
                page_number=1, reading_order=0, text="OCR text",
                x=0.1, y=0.5, width=0.3, height=0.02,
                x_abs=61, y_abs=396, width_abs=184, height_abs=16,
                font_size=10, is_bold=False, font_name="",
                method=ExtractionMethod.OCR_TESSERACT, confidence=0.7,
            )],
            method=ExtractionMethod.OCR_TESSERACT, confidence=0.7,
            total_chars=8,
        )
        merged = _merge_native_and_ocr(native, ocr)
        assert len(merged.blocks) == 1
        assert merged.blocks[0].text == "OCR text"

    def test_gap_filling_merge(self):
        """OCR blocks in gaps not covered by native should be kept."""
        native_block = TextBlock(
            page_number=1, reading_order=0, text="Top of page",
            x=0.1, y=0.05, width=0.3, height=0.02,
            x_abs=61, y_abs=40, width_abs=184, height_abs=16,
            font_size=11, is_bold=False, font_name="helv",
        )
        ocr_block = TextBlock(
            page_number=1, reading_order=0, text="Bottom of page (from OCR)",
            x=0.1, y=0.80, width=0.3, height=0.02,
            x_abs=61, y_abs=634, width_abs=184, height_abs=16,
            font_size=10, is_bold=False, font_name="",
            method=ExtractionMethod.OCR_TESSERACT, confidence=0.75,
        )
        native = PageExtractionResult(
            page_number=1, page_width=612, page_height=792,
            blocks=[native_block],
            method=ExtractionMethod.NATIVE, confidence=0.6,
            total_chars=11, text_coverage=0.01,
        )
        ocr = PageExtractionResult(
            page_number=1, page_width=612, page_height=792,
            blocks=[ocr_block],
            method=ExtractionMethod.OCR_TESSERACT, confidence=0.75,
            total_chars=25,
        )
        merged = _merge_native_and_ocr(native, ocr)
        assert merged.method == ExtractionMethod.MIXED
        assert len(merged.blocks) == 2
        texts = {b.text for b in merged.blocks}
        assert "Top of page" in texts
        assert "Bottom of page (from OCR)" in texts
        assert merged.text_coverage > native.text_coverage


# ── Integration tests: HybridPageExtractor ─────────────────

class TestHybridPageExtractor:
    """Tests for the full extractor pipeline."""

    def test_extract_document_basic(self):
        pdf_path = _create_textbook_like_pdf()
        extractor = HybridPageExtractor()
        result = extractor.extract_document(pdf_path)

        assert result.total_pages == 2
        assert result.native_pages == 2
        assert result.ocr_pages == 0
        assert result.body_font_size > 0

        # Both pages should have blocks
        assert len(result.pages[1].blocks) > 0
        assert len(result.pages[2].blocks) > 0

    def test_extract_document_with_page_range(self):
        pdf_path = _create_textbook_like_pdf()
        extractor = HybridPageExtractor()
        result = extractor.extract_document(pdf_path, page_range=(1, 1))

        assert result.total_pages == 1
        assert 1 in result.pages
        assert 2 not in result.pages

    def test_extract_pages_specific(self):
        pdf_path = _create_textbook_like_pdf()
        extractor = HybridPageExtractor()
        results = extractor.extract_pages(pdf_path, [2])

        assert 2 in results
        assert 1 not in results
        assert len(results[2].blocks) > 0

    def test_extract_page_returns_font_metadata(self):
        pdf_path = _create_textbook_like_pdf()
        doc = fitz.open(str(pdf_path))
        extractor = HybridPageExtractor()
        result = extractor.extract_page(doc[0], page_number=1)
        doc.close()

        # Should have blocks with varied font sizes (heading vs body)
        sizes = {b.font_size for b in result.blocks}
        assert len(sizes) >= 2  # At least heading + body size

    def test_body_font_detection(self):
        pdf_path = _create_textbook_like_pdf()
        extractor = HybridPageExtractor()
        result = extractor.extract_document(pdf_path)

        # Body font should be ~11pt (the most common size)
        assert 10 <= result.body_font_size <= 12

    def test_all_blocks_have_required_fields(self):
        pdf_path = _create_textbook_like_pdf()
        extractor = HybridPageExtractor()
        result = extractor.extract_document(pdf_path)

        for page_result in result.pages.values():
            for block in page_result.blocks:
                # Every block has required metadata
                assert isinstance(block.text, str)
                assert block.page_number >= 1
                assert isinstance(block.reading_order, int)
                assert block.font_size > 0
                assert isinstance(block.is_bold, bool)
                assert isinstance(block.confidence, float)
                assert 0 <= block.confidence <= 1.0
                assert block.method in (
                    ExtractionMethod.NATIVE,
                    ExtractionMethod.OCR_TESSERACT,
                    ExtractionMethod.MIXED,
                )
                # Coordinates valid
                assert 0 <= block.x <= 1
                assert 0 <= block.y <= 1
                assert block.width > 0
                assert block.height > 0
                assert block.x_abs >= 0
                assert block.y_abs >= 0
                assert block.width_abs > 0
                assert block.height_abs > 0

    def test_document_text_concatenation(self):
        pdf_path = _create_textbook_like_pdf()
        extractor = HybridPageExtractor()
        result = extractor.extract_document(pdf_path)

        page_text = result.pages[1].text
        assert "Process" in page_text or "process" in page_text

    def test_blank_pdf_handled_gracefully(self):
        pdf_path = _create_blank_pdf(page_count=3)
        extractor = HybridPageExtractor()
        result = extractor.extract_document(pdf_path)

        assert result.total_pages == 3
        # Pages should either have OCR results or be empty — no crash
        for pn, pr in result.pages.items():
            assert pr.page_number == pn
