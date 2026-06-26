"""
Hybrid Page Extractor
=====================
Unified extraction layer that produces structured TextBlock representations
from PDF pages using the best available method per page.

Decision logic per page:
  1. Try native PyMuPDF extraction (preserves exact font metadata)
  2. Assess extraction quality (character count, coverage, unicode validity)
  3. Fall back to OCR if native extraction is weak

Every extracted block retains:
  - text
  - bbox coordinates (normalised 0-1 and absolute)
  - font size, font weight (bold), font name
  - page number (1-indexed)
  - extraction method and confidence
  - reading order index
"""

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Minimum characters for a page to be considered "extractable" via native text
_MIN_NATIVE_CHARS = 30

# Minimum fraction of page area covered by text bboxes for native to be trusted
_MIN_COVERAGE_RATIO = 0.02

# Minimum number of text lines for native to be considered reliable
_MIN_NATIVE_LINES = 3

# OCR render DPI — higher = better quality but slower
_OCR_DPI = 300

# Tesseract confidence threshold — words below this are low-quality
_TESS_WORD_CONF_THRESHOLD = 40

# Minimum fraction of Tesseract words that must exceed confidence threshold
_TESS_MIN_GOOD_WORD_RATIO = 0.5


class ExtractionMethod(str, Enum):
    NATIVE = "native"
    OCR_TESSERACT = "ocr_tesseract"
    MIXED = "mixed"


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class TextBlock:
    """
    A single extracted text block with full metadata.

    Coordinates are provided in two forms:
      - Normalised (0-1): for cross-page comparison and layout analysis
      - Absolute (points): for precise PDF-coordinate operations
    """

    page_number: int           # 1-indexed
    reading_order: int         # 0-based index within the page

    # Text content
    text: str

    # Normalised coordinates (0-1 relative to page dimensions)
    x: float                   # left edge
    y: float                   # top edge
    width: float
    height: float

    # Absolute coordinates (PDF points)
    x_abs: float
    y_abs: float
    width_abs: float
    height_abs: float

    # Font metadata
    font_size: float
    is_bold: bool
    font_name: str
    color: int = 0             # 0xRRGGBB

    # Extraction metadata
    method: ExtractionMethod = ExtractionMethod.NATIVE
    confidence: float = 1.0    # 0-1 extraction confidence

    # Block classification hint (populated later by consumers, not by extractor)
    block_type: str = ""       # heading, paragraph, figure_caption, etc.


@dataclass
class PageExtractionResult:
    """Extraction result for a single page."""

    page_number: int           # 1-indexed
    page_width: float          # absolute (points)
    page_height: float         # absolute (points)

    blocks: List[TextBlock]

    method: ExtractionMethod
    confidence: float          # overall page confidence 0-1

    # Page-level statistics
    body_font_size: float = 0.0
    total_chars: int = 0
    text_coverage: float = 0.0  # fraction of page area covered by text bboxes

    @property
    def text(self) -> str:
        """Concatenated text of all blocks in reading order."""
        return "\n".join(b.text for b in self.blocks if b.text.strip())


@dataclass
class DocumentExtractionResult:
    """Extraction result for an entire document."""

    pages: Dict[int, PageExtractionResult]  # page_number → result
    body_font_size: float
    body_font_name: str
    body_color: int = 0

    # Extraction summary
    total_pages: int = 0
    native_pages: int = 0
    ocr_pages: int = 0
    mixed_pages: int = 0

    @property
    def all_blocks(self) -> List[TextBlock]:
        """All blocks across all pages in page + reading order."""
        result = []
        for pn in sorted(self.pages.keys()):
            result.extend(self.pages[pn].blocks)
        return result


# ---------------------------------------------------------------------------
# Native PDF extractor (PyMuPDF)
# ---------------------------------------------------------------------------

def _extract_native(
    page: fitz.Page,
    page_number: int,
) -> PageExtractionResult:
    """
    Extract text blocks from a digital PDF page using PyMuPDF dict mode.
    Preserves exact font metrics, coordinates, and reading order.
    """
    page_w = page.rect.width
    page_h = page.rect.height
    if page_w <= 0 or page_h <= 0:
        return PageExtractionResult(
            page_number=page_number,
            page_width=page_w,
            page_height=page_h,
            blocks=[],
            method=ExtractionMethod.NATIVE,
            confidence=0.0,
        )

    raw = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    blocks: List[TextBlock] = []
    reading_order = 0
    total_text_area = 0.0

    for block in raw.get("blocks", []):
        # Skip image blocks — they carry no text.
        if block.get("type", 0) == 1:
            continue

        for line in block.get("lines", []):
            spans = line.get("spans", [])
            if not spans:
                continue

            text = "".join(s.get("text", "") for s in spans).strip()
            if not text or len(text) < 1:
                continue

            bbox = line["bbox"]  # (x0, y0, x1, y1) in points
            x0, y0, x1, y1 = bbox
            w = x1 - x0
            h = y1 - y0

            if w <= 0 or h <= 0:
                continue

            # Weighted font size by span character count
            total_len = sum(len(s.get("text", "")) for s in spans) or 1
            w_size = sum(
                s.get("size", 0) * len(s.get("text", ""))
                for s in spans
            ) / total_len

            # Dominant span determines bold, font name, color
            is_bold = False
            dominant_font = ""
            dominant_color = 0
            max_span_len = 0

            for s in spans:
                slen = len(s.get("text", ""))
                if slen > max_span_len:
                    max_span_len = slen
                    dominant_font = s.get("font", "")
                    flags = s.get("flags", 0)
                    is_bold = bool(flags & (1 << 4))
                    dominant_color = s.get("color", 0) or 0

            # Font-name bold detection fallback
            if not is_bold and dominant_font:
                fn_lower = dominant_font.lower()
                is_bold = any(
                    w in fn_lower
                    for w in ("bold", "heavy", "black", "demibold", "semibold")
                )

            total_text_area += w * h

            blocks.append(TextBlock(
                page_number=page_number,
                reading_order=reading_order,
                text=text,
                x=x0 / page_w,
                y=y0 / page_h,
                width=w / page_w,
                height=h / page_h,
                x_abs=x0,
                y_abs=y0,
                width_abs=w,
                height_abs=h,
                font_size=round(w_size, 1),
                is_bold=is_bold,
                font_name=dominant_font,
                color=dominant_color,
                method=ExtractionMethod.NATIVE,
                confidence=1.0,
            ))
            reading_order += 1

    # Sort by reading order: top-to-bottom, then left-to-right
    blocks.sort(key=lambda b: (b.y, b.x))
    for i, b in enumerate(blocks):
        b.reading_order = i

    # Compute page-level stats
    page_area = page_w * page_h
    coverage = total_text_area / page_area if page_area > 0 else 0.0
    total_chars = sum(len(b.text) for b in blocks)

    # Confidence: high for native extraction with good coverage
    confidence = _assess_native_confidence(blocks, total_chars, coverage)

    return PageExtractionResult(
        page_number=page_number,
        page_width=page_w,
        page_height=page_h,
        blocks=blocks,
        method=ExtractionMethod.NATIVE,
        confidence=round(confidence, 3),
        total_chars=total_chars,
        text_coverage=round(coverage, 4),
    )


def _assess_native_confidence(
    blocks: List[TextBlock],
    total_chars: int,
    coverage: float,
) -> float:
    """
    Score native extraction quality (0-1).

    Signals:
      - Character count (more text = more confident)
      - Coverage ratio (text bboxes should cover reasonable page area)
      - Line count (must have multiple lines for a real text page)
      - Unicode validity (garbled extractions have high non-printable ratio)
    """
    if not blocks:
        return 0.0

    score = 0.0

    # Character volume
    if total_chars >= 500:
        score += 0.35
    elif total_chars >= 200:
        score += 0.25
    elif total_chars >= _MIN_NATIVE_CHARS:
        score += 0.15

    # Line count
    if len(blocks) >= 10:
        score += 0.25
    elif len(blocks) >= _MIN_NATIVE_LINES:
        score += 0.15
    elif len(blocks) >= 1:
        score += 0.05

    # Coverage
    if coverage >= 0.15:
        score += 0.20
    elif coverage >= _MIN_COVERAGE_RATIO:
        score += 0.10

    # Unicode cleanliness — high ratio of control chars = garbled extraction
    all_text = " ".join(b.text for b in blocks)
    if all_text:
        # Count characters that are neither printable nor common whitespace
        non_printable = sum(
            1 for c in all_text
            if not c.isprintable() and c not in ("\n", "\r", "\t")
        )
        clean_ratio = 1.0 - (non_printable / len(all_text))
        score += 0.20 * clean_ratio

    return min(1.0, score)


# ---------------------------------------------------------------------------
# OCR extractor (Tesseract with bbox output)
# ---------------------------------------------------------------------------

def _extract_ocr_tesseract(
    page: fitz.Page,
    page_number: int,
) -> PageExtractionResult:
    """
    Extract text blocks via Tesseract OCR with word-level bounding boxes.
    Groups words into lines based on Tesseract's line/block numbering.

    Returns TextBlocks with coordinates, estimated font sizes, and per-word
    confidence aggregated to line level.
    """
    try:
        import pytesseract
        from PIL import Image
        import io
    except ImportError:
        logger.warning("pytesseract or Pillow not available for OCR fallback")
        return PageExtractionResult(
            page_number=page_number,
            page_width=page.rect.width,
            page_height=page.rect.height,
            blocks=[],
            method=ExtractionMethod.OCR_TESSERACT,
            confidence=0.0,
        )

    page_w = page.rect.width
    page_h = page.rect.height
    if page_w <= 0 or page_h <= 0:
        return PageExtractionResult(
            page_number=page_number,
            page_width=page_w,
            page_height=page_h,
            blocks=[],
            method=ExtractionMethod.OCR_TESSERACT,
            confidence=0.0,
        )

    # Render page to image at high DPI
    pix = page.get_pixmap(dpi=_OCR_DPI)
    img_data = pix.tobytes("png")

    with Image.open(io.BytesIO(img_data)) as img:
        img_w, img_h = img.size

        # Scale factors: OCR pixel coords → PDF points
        scale_x = page_w / img_w
        scale_y = page_h / img_h

        # Get word-level data with bounding boxes and confidence
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)

    # Group words into lines using Tesseract's block/par/line numbering
    lines: Dict[Tuple[int, int, int], List[int]] = {}  # (block, par, line) → [word indices]
    n_words = len(data["text"])

    for i in range(n_words):
        text = data["text"][i].strip()
        if not text:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(i)

    # Build TextBlocks from grouped lines
    blocks: List[TextBlock] = []
    reading_order = 0
    word_confs: List[float] = []

    for key in sorted(lines.keys()):
        word_indices = lines[key]
        if not word_indices:
            continue

        # Aggregate line text and bbox
        line_text = " ".join(data["text"][i] for i in word_indices)
        if not line_text.strip():
            continue

        # Line bbox = union of word bboxes
        x0 = min(data["left"][i] for i in word_indices)
        y0 = min(data["top"][i] for i in word_indices)
        x1 = max(data["left"][i] + data["width"][i] for i in word_indices)
        y1 = max(data["top"][i] + data["height"][i] for i in word_indices)

        # Convert pixel coords to PDF points
        x0_pt = x0 * scale_x
        y0_pt = y0 * scale_y
        x1_pt = x1 * scale_x
        y1_pt = y1 * scale_y
        w_pt = x1_pt - x0_pt
        h_pt = y1_pt - y0_pt

        if w_pt <= 0 or h_pt <= 0:
            continue

        # Line confidence = mean of word confidences (Tesseract returns -1 for empty)
        confs = [
            conf
            for i in word_indices
            if (conf := _parse_tesseract_confidence(data["conf"][i])) is not None
        ]
        line_conf = (sum(confs) / len(confs) / 100.0) if confs else 0.5
        word_confs.extend(confs)

        # Estimate font size from line height (OCR gives no font metadata)
        # Typical line height ≈ 1.2× font size
        estimated_font_size = round(h_pt / 1.2, 1)

        # Bold estimation: Tesseract doesn't provide this reliably.
        # Use a heuristic: if average word density (chars/width) is low,
        # the font is likely bolder/larger. This is very approximate.
        is_bold = False  # Cannot reliably determine from OCR

        blocks.append(TextBlock(
            page_number=page_number,
            reading_order=reading_order,
            text=line_text,
            x=x0_pt / page_w,
            y=y0_pt / page_h,
            width=w_pt / page_w,
            height=h_pt / page_h,
            x_abs=x0_pt,
            y_abs=y0_pt,
            width_abs=w_pt,
            height_abs=h_pt,
            font_size=estimated_font_size,
            is_bold=is_bold,
            font_name="",  # OCR cannot determine font name
            color=0,
            method=ExtractionMethod.OCR_TESSERACT,
            confidence=round(line_conf, 3),
        ))
        reading_order += 1

    # Sort by reading order: top-to-bottom, then left-to-right
    blocks.sort(key=lambda b: (b.y, b.x))
    for i, b in enumerate(blocks):
        b.reading_order = i

    # Page-level confidence from word confidences
    total_chars = sum(len(b.text) for b in blocks)
    if word_confs:
        good_words = sum(1 for c in word_confs if c >= _TESS_WORD_CONF_THRESHOLD)
        good_ratio = good_words / len(word_confs)
        mean_conf = sum(word_confs) / len(word_confs) / 100.0
        page_conf = 0.6 * mean_conf + 0.4 * good_ratio
    else:
        page_conf = 0.0

    return PageExtractionResult(
        page_number=page_number,
        page_width=page_w,
        page_height=page_h,
        blocks=blocks,
        method=ExtractionMethod.OCR_TESSERACT,
        confidence=round(page_conf, 3),
        total_chars=total_chars,
    )


def _parse_tesseract_confidence(raw_confidence: object) -> Optional[float]:
    """
    Normalise Tesseract confidence values.

    pytesseract commonly returns confidences as strings like ``"96.481277"``
    rather than numeric values. Treat negative/invalid entries as missing.
    """
    try:
        confidence = float(raw_confidence)
    except (TypeError, ValueError):
        return None

    if confidence < 0:
        return None

    return min(confidence, 100.0)


# ---------------------------------------------------------------------------
# Hybrid extraction router
# ---------------------------------------------------------------------------

def _should_use_ocr(native_result: PageExtractionResult, page: fitz.Page) -> bool:
    """
    Decide whether a page needs OCR fallback based on native extraction quality.

    Returns True when:
      - Native extraction produced very little text
      - Native extraction has low confidence
      - Page appears to be image-heavy with little text layer
    """
    # Empty or near-empty native extraction → definitely need OCR
    if native_result.total_chars < _MIN_NATIVE_CHARS:
        return True

    # Too few lines for a real content page
    if len(native_result.blocks) < _MIN_NATIVE_LINES:
        return True

    # Low confidence (garbled text, poor coverage)
    if native_result.confidence < 0.40:
        return True

    # Check for image-dominant page: if page has large images and little text,
    # the text layer may be incomplete (partial OCR overlay)
    blocks_raw = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    image_area = 0.0
    page_area = page.rect.width * page.rect.height
    if page_area > 0:
        for block in blocks_raw.get("blocks", []):
            if block.get("type", 0) == 1:  # image block
                bbox = block.get("bbox", (0, 0, 0, 0))
                image_area += (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])

        image_ratio = image_area / page_area
        # If >60% of page is images and text coverage is low, use OCR
        if image_ratio > 0.60 and native_result.text_coverage < 0.05:
            return True

    return False


def _merge_native_and_ocr(
    native: PageExtractionResult,
    ocr: PageExtractionResult,
) -> PageExtractionResult:
    """
    Merge native and OCR results when both provide useful data.

    Strategy: prefer native blocks (exact font metadata) but fill gaps
    from OCR where native has no coverage.
    """
    if not ocr.blocks:
        return native
    if not native.blocks:
        return ocr

    # Build coverage map from native blocks (y-ranges covered)
    native_ranges: List[Tuple[float, float]] = [
        (b.y, b.y + b.height) for b in native.blocks
    ]
    # Merge overlapping ranges
    native_ranges.sort()
    merged_ranges: List[Tuple[float, float]] = [native_ranges[0]]
    for start, end in native_ranges[1:]:
        if start <= merged_ranges[-1][1] + 0.01:  # small tolerance
            merged_ranges[-1] = (merged_ranges[-1][0], max(merged_ranges[-1][1], end))
        else:
            merged_ranges.append((start, end))

    # Keep OCR blocks that fill gaps not covered by native
    gap_blocks: List[TextBlock] = []
    for ob in ocr.blocks:
        ob_mid = ob.y + ob.height / 2.0
        covered = any(s <= ob_mid <= e for s, e in merged_ranges)
        if not covered:
            gap_blocks.append(ob)

    if not gap_blocks:
        return native

    # Combine and re-sort
    all_blocks = list(native.blocks) + gap_blocks
    all_blocks.sort(key=lambda b: (b.y, b.x))
    for i, b in enumerate(all_blocks):
        b.reading_order = i

    # Combined confidence: weighted by block count
    n_native = len(native.blocks)
    n_ocr = len(gap_blocks)
    total = n_native + n_ocr
    combined_conf = (native.confidence * n_native + ocr.confidence * n_ocr) / total

    return PageExtractionResult(
        page_number=native.page_number,
        page_width=native.page_width,
        page_height=native.page_height,
        blocks=all_blocks,
        method=ExtractionMethod.MIXED,
        confidence=round(combined_conf, 3),
        total_chars=sum(len(b.text) for b in all_blocks),
        text_coverage=round(
            _estimate_text_coverage(
                all_blocks,
                page_width=native.page_width,
                page_height=native.page_height,
            ),
            4,
        ),
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class HybridPageExtractor:
    """
    Unified extraction engine that produces structured TextBlock
    representations from PDF pages.

    For each page, automatically decides the best extraction path:
      - Native PyMuPDF when text layer exists and is reliable
      - Tesseract OCR when page is scanned or native extraction is weak
      - Mixed when native covers most of the page but OCR fills gaps

    Usage:
        extractor = HybridPageExtractor()
        result = extractor.extract_document(Path("textbook.pdf"))
        for page_num, page_result in result.pages.items():
            for block in page_result.blocks:
                print(block.text, block.font_size, block.confidence)
    """

    def extract_page(
        self,
        page: fitz.Page,
        page_number: int,
        force_ocr: bool = False,
    ) -> PageExtractionResult:
        """
        Extract structured text blocks from a single page.

        Args:
            page: PyMuPDF page object
            page_number: 1-indexed page number
            force_ocr: Skip native extraction and use OCR directly

        Returns:
            PageExtractionResult with all blocks and metadata
        """
        if force_ocr:
            result = _extract_ocr_tesseract(page, page_number)
            logger.debug(
                "Page %d: forced OCR → %d blocks, conf=%.2f",
                page_number, len(result.blocks), result.confidence,
            )
            return result

        # Step 1: Try native extraction
        native = _extract_native(page, page_number)

        # Step 2: Assess quality and decide
        if not _should_use_ocr(native, page):
            logger.debug(
                "Page %d: native → %d blocks, %d chars, conf=%.2f",
                page_number, len(native.blocks), native.total_chars,
                native.confidence,
            )
            return native

        # Step 3: Run OCR
        logger.info(
            "Page %d: native weak (chars=%d, conf=%.2f) → trying OCR",
            page_number, native.total_chars, native.confidence,
        )
        ocr = _extract_ocr_tesseract(page, page_number)

        if not ocr.blocks:
            # OCR also failed — return whatever native had
            logger.warning("Page %d: OCR also empty, using native fallback", page_number)
            return native

        # Step 4: If native had some content, try merging
        if native.blocks and native.confidence > 0.15:
            merged = _merge_native_and_ocr(native, ocr)
            logger.info(
                "Page %d: merged native+OCR → %d blocks, conf=%.2f",
                page_number, len(merged.blocks), merged.confidence,
            )
            return merged

        # Step 5: OCR is the primary source
        logger.info(
            "Page %d: OCR primary → %d blocks, conf=%.2f",
            page_number, len(ocr.blocks), ocr.confidence,
        )
        return ocr

    def extract_document(
        self,
        pdf_path: Path,
        page_range: Optional[Tuple[int, int]] = None,
        force_ocr: bool = False,
    ) -> DocumentExtractionResult:
        """
        Extract structured text blocks from an entire document.

        Args:
            pdf_path: Path to the PDF file
            page_range: Optional (start, end) 1-indexed page range
            force_ocr: Force OCR for all pages

        Returns:
            DocumentExtractionResult with all pages and document-level stats
        """
        doc = fitz.open(str(pdf_path))
        try:
            start = (page_range[0] - 1) if page_range else 0
            end = page_range[1] if page_range else doc.page_count
            start = max(0, start)
            end = min(doc.page_count, end)

            pages: Dict[int, PageExtractionResult] = {}
            native_count = 0
            ocr_count = 0
            mixed_count = 0

            for page_idx in range(start, end):
                page_number = page_idx + 1
                page = doc[page_idx]
                result = self.extract_page(page, page_number, force_ocr=force_ocr)
                pages[page_number] = result

                if result.method == ExtractionMethod.NATIVE:
                    native_count += 1
                elif result.method == ExtractionMethod.OCR_TESSERACT:
                    ocr_count += 1
                else:
                    mixed_count += 1

            # Detect document-level body font
            body_size, body_name, body_color = _detect_document_body_font(pages)

            # Backfill body_font_size into page results
            for pr in pages.values():
                pr.body_font_size = body_size

            logger.info(
                "Document extraction complete: %d pages "
                "(native=%d, ocr=%d, mixed=%d), body=%.1fpt",
                len(pages), native_count, ocr_count, mixed_count, body_size,
            )

            return DocumentExtractionResult(
                pages=pages,
                body_font_size=body_size,
                body_font_name=body_name,
                body_color=body_color,
                total_pages=len(pages),
                native_pages=native_count,
                ocr_pages=ocr_count,
                mixed_pages=mixed_count,
            )
        finally:
            doc.close()

    def extract_pages(
        self,
        pdf_path: Path,
        page_numbers: List[int],
        force_ocr: bool = False,
    ) -> Dict[int, PageExtractionResult]:
        """
        Extract specific pages (1-indexed) from a PDF.
        """
        doc = fitz.open(str(pdf_path))
        try:
            results: Dict[int, PageExtractionResult] = {}
            for pn in page_numbers:
                page_idx = pn - 1
                if 0 <= page_idx < doc.page_count:
                    results[pn] = self.extract_page(
                        doc[page_idx], pn, force_ocr=force_ocr
                    )
            return results
        finally:
            doc.close()


# ---------------------------------------------------------------------------
# Document-level analysis helpers
# ---------------------------------------------------------------------------

def _detect_document_body_font(
    pages: Dict[int, PageExtractionResult],
) -> Tuple[float, str, int]:
    """
    Detect the most common font size, name, and color across all pages.
    Only considers native-extracted blocks (OCR blocks lack real font info).
    """
    size_counts: Counter = Counter()
    name_counts: Counter = Counter()
    color_counts: Counter = Counter()

    for page_result in pages.values():
        for block in page_result.blocks:
            if block.method != ExtractionMethod.NATIVE:
                continue
            weight = len(block.text)
            size_counts[block.font_size] += weight
            if block.font_name:
                name_counts[block.font_name] += weight
            color_counts[block.color] += weight

    body_size = size_counts.most_common(1)[0][0] if size_counts else 10.0
    body_name = name_counts.most_common(1)[0][0] if name_counts else ""
    body_color = color_counts.most_common(1)[0][0] if color_counts else 0

    return body_size, body_name, body_color


def _estimate_text_coverage(
    blocks: List[TextBlock],
    *,
    page_width: float,
    page_height: float,
) -> float:
    """Approximate text coverage from block areas."""
    page_area = page_width * page_height
    if page_area <= 0:
        return 0.0

    total_text_area = sum(
        max(0.0, block.width_abs) * max(0.0, block.height_abs)
        for block in blocks
    )
    return min(1.0, total_text_area / page_area)
