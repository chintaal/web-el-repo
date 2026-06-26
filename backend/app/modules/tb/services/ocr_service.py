"""
OCR Service
============
Provides text extraction from scanned / image-based PDF pages.

Backends (tried in order):
  1. pytesseract — lightweight Tesseract wrapper (optional)
  2. PyMuPDF text extraction — fallback for text-based pages

Document-understanding extraction (Docling, MinerU, etc.) lives in the
separate `document-intelligence` service. All backends here use lazy
imports so the service is always importable.
"""

import fitz
import logging
from pathlib import Path
from typing import List, Optional, Dict, Tuple

logger = logging.getLogger(__name__)


def is_image_page(page: fitz.Page, text_threshold: int = 30) -> bool:
    """Check if a page is image-based (very little extractable text)."""
    text = page.get_text("text").strip()
    return len(text) < text_threshold


def extract_text_ocr(
    pdf_path: Path,
    pages: Optional[List[int]] = None,
    backend: str = "auto",
) -> Dict[int, str]:
    """
    Extract text from PDF pages using OCR.

    Args:
        pdf_path: Path to the PDF file
        pages: Specific page numbers (0-based) to OCR, or None for all
        backend: "auto", "tesseract", or "fitz"

    Returns:
        Dict mapping page number (0-based) to extracted text
    """
    if backend == "auto":
        for b in ("tesseract", "fitz"):
            try:
                result = extract_text_ocr(pdf_path, pages, backend=b)
                if result and any(v.strip() for v in result.values()):
                    return result
            except Exception as e:
                logger.debug("OCR backend %s failed: %s", b, e)
                continue
        return {}

    if backend == "tesseract":
        return _ocr_tesseract(pdf_path, pages)
    else:
        return _ocr_fitz(pdf_path, pages)


def ocr_single_page(pdf_path: Path, page_num: int, backend: str = "auto") -> str:
    """Extract text from a single page using OCR."""
    result = extract_text_ocr(pdf_path, [page_num], backend=backend)
    return result.get(page_num, "")


def _ocr_fitz(pdf_path: Path, pages: Optional[List[int]] = None) -> Dict[int, str]:
    """Basic PyMuPDF text extraction (no real OCR, but works for text-based pages)."""
    result = {}
    doc = fitz.open(str(pdf_path))
    try:
        page_range = pages if pages is not None else range(len(doc))
        for pn in page_range:
            if 0 <= pn < len(doc):
                result[pn] = doc[pn].get_text("text")
    finally:
        doc.close()
    return result


def _ocr_tesseract(pdf_path: Path, pages: Optional[List[int]] = None) -> Dict[int, str]:
    """Use pytesseract + PyMuPDF rendering for OCR."""
    try:
        import pytesseract
        from PIL import Image
        import io
    except ImportError:
        raise RuntimeError("pytesseract or Pillow not installed")

    result = {}
    doc = fitz.open(str(pdf_path))
    try:
        page_range = pages if pages is not None else range(len(doc))
        for pn in page_range:
            if 0 <= pn < len(doc):
                page = doc[pn]
                # Render page to image at 300 DPI for good OCR quality
                pix = page.get_pixmap(dpi=300)
                img_data = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_data))
                text = pytesseract.image_to_string(img)
                result[pn] = text
    finally:
        doc.close()
    return result


def detect_scanned_pages(pdf_path: Path, sample_size: int = 5) -> Tuple[bool, float]:
    """
    Detect whether a PDF is mostly scanned/image-based.

    Returns:
        (is_scanned, ratio) — True if most sampled pages are image-based,
        and the ratio of image pages to total sampled.
    """
    doc = fitz.open(str(pdf_path))
    try:
        total = len(doc)
        if total == 0:
            return False, 0.0

        # Sample pages evenly distributed
        step = max(1, total // sample_size)
        sampled = [i for i in range(0, total, step)][:sample_size]

        image_count = 0
        for pn in sampled:
            if is_image_page(doc[pn]):
                image_count += 1

        ratio = image_count / len(sampled)
        return ratio > 0.5, ratio
    finally:
        doc.close()


def get_available_backends() -> List[str]:
    """Return list of available OCR backends."""
    backends = ["fitz"]  # Always available

    try:
        import pytesseract  # noqa: F401
        backends.append("tesseract")
    except ImportError:
        pass

    return backends
