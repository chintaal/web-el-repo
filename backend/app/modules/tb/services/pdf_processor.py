"""
PDF Processor
=============
Low-level PDF operations using PyMuPDF (fitz).

This service is responsible for:
  - Rendering full PDF pages as PNG images (used by the PDF viewer frontend)
  - Extracting rectangular regions of pages as PNG images (used for cut images)
  - Retrieving PDF metadata (page count, page dimensions)
  - Splitting a PDF into smaller PDFs by page range (used by chapter splitter)

All page numbers are 1-indexed externally; internally PyMuPDF uses 0-indexed
page numbers, so all conversions happen in this module.

The `ANKI_EXTRACT_DPI = 200` constant is higher than the default DPI (set in
configuration) because Anki card images need to be sharp even on retina screens.

Related files:
  - backend/app/modules/tb/api/pdf.py           — exposes render_page / extract_region
  - backend/app/modules/tb/services/anki_builder.py — calls extract_region for card images
  - backend/app/modules/tb/services/chapter_splitter.py — calls split_pdf
  - backend/app/modules/tb/services/ocr_service.py    — calls render_page for OCR input
  - backend/app/services/storage.py            — `ensure_local()` wraps file access
  - backend/app/config.py                      — provides PDF_DPI and PDF_QUALITY
"""
import fitz  # PyMuPDF
from PIL import Image
from pathlib import Path
from typing import List, Optional, Tuple
import io
from app.config import settings

# Higher DPI for Anki card images so cuts render at proper size and clarity
ANKI_EXTRACT_DPI = 200


class PDFProcessor:
    """Service for processing PDF files"""

    def __init__(self):
        self.dpi = settings.PDF_DPI
        self.quality = settings.PDF_QUALITY

    def get_page_count(self, pdf_path: Path) -> int:
        """Get total number of pages in PDF"""
        with fitz.open(pdf_path) as doc:
            return doc.page_count

    def render_page(
        self, pdf_path: Path, page_number: int, dpi: Optional[int] = None
    ) -> bytes:
        """
        Render a specific page as PNG image
        
        Args:
            pdf_path: Path to PDF file
            page_number: Page number (1-indexed)
            dpi: Optional DPI override
            
        Returns:
            PNG image as bytes
        """
        dpi = dpi or self.dpi
        
        with fitz.open(pdf_path) as doc:
            if page_number < 1 or page_number > doc.page_count:
                raise ValueError(f"Page number {page_number} out of range")
            
            page = doc[page_number - 1]  # Convert to 0-indexed
            
            # Calculate zoom factor from DPI
            zoom = dpi / 72  # 72 is default PDF DPI
            mat = fitz.Matrix(zoom, zoom)
            
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_data = pix.tobytes("png")
            
            return img_data

    def extract_region(
        self,
        pdf_path: Path,
        page_number: int,
        x: float,
        y: float,
        width: float,
        height: float,
        dpi: Optional[int] = None,
    ) -> bytes:
        """
        Extract a specific region from a single page.

        Coordinates are normalized 0-1. Clamped to page bounds so the
        extracted image matches the cut exactly (no cropping or overflow).
        """
        # Clamp to valid normalized bounds for a single page
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))
        width = max(0.0, min(1.0 - x, width))
        height = max(0.0, min(1.0 - y, height))
        if width <= 0 or height <= 0:
            return b""

        zoom = (dpi or self.dpi) / 72
        mat = fitz.Matrix(zoom, zoom)

        with fitz.open(pdf_path) as doc:
            if page_number < 1 or page_number > doc.page_count:
                raise ValueError(f"Page number {page_number} out of range")
            page = doc[page_number - 1]
            page_rect = page.rect
            clip_rect = fitz.Rect(
                x * page_rect.width,
                y * page_rect.height,
                (x + width) * page_rect.width,
                (y + height) * page_rect.height,
            )
            pix = page.get_pixmap(matrix=mat, clip=clip_rect, alpha=False)
            return pix.tobytes("png")

    def extract_cut(
        self,
        pdf_path: Path,
        page_number: int,
        x: float,
        y: float,
        width: float,
        height: float,
        dpi: Optional[int] = None,
    ) -> bytes:
        """
        Extract a cut region that may span multiple pages. Returns one PNG
        (stitched vertically) so card images show the full cut as drawn.
        """
        dpi = dpi or ANKI_EXTRACT_DPI
        # Clamp to valid normalized per-page
        x = max(0.0, min(1.0, x))
        width = max(0.0, min(1.0 - x, width))
        if width <= 0:
            return b""

        with fitz.open(pdf_path) as doc:
            if page_number < 1 or page_number > doc.page_count:
                raise ValueError(f"Page number {page_number} out of range")

            image_parts: List[bytes] = []
            remaining = max(0.0, height)
            page_num = page_number
            start_y = max(0.0, min(1.0, y))
            zoom = dpi / 72
            mat = fitz.Matrix(zoom, zoom)

            while remaining > 0 and page_num <= doc.page_count:
                segment_height = min(remaining, 1.0 - start_y)
                if segment_height <= 0:
                    page_num += 1
                    start_y = 0.0
                    continue

                page = doc[page_num - 1]
                page_rect = page.rect
                clip_rect = fitz.Rect(
                    x * page_rect.width,
                    start_y * page_rect.height,
                    (x + width) * page_rect.width,
                    (start_y + segment_height) * page_rect.height,
                )
                pix = page.get_pixmap(matrix=mat, clip=clip_rect, alpha=False)
                part = pix.tobytes("png")
                if part:
                    image_parts.append(part)

                remaining -= segment_height
                page_num += 1
                start_y = 0.0

            if not image_parts:
                return b""
            if len(image_parts) == 1:
                return image_parts[0]
            # Stitch vertically (convert to RGB for consistent compositing)
            images = [
                Image.open(io.BytesIO(data)).convert("RGB") for data in image_parts
            ]
            total_height = sum(im.height for im in images)
            max_width = max(im.width for im in images)
            stitched = Image.new("RGB", (max_width, total_height), "white")
            y_off = 0
            for im in images:
                stitched.paste(im, (0, y_off))
                y_off += im.height
            out = io.BytesIO()
            stitched.save(out, format="PNG")
            return out.getvalue()

    def get_page_dimensions(self, pdf_path: Path, page_number: int) -> Tuple[float, float]:
        """
        Get dimensions of a page in points
        
        Returns:
            (width, height) tuple
        """
        with fitz.open(pdf_path) as doc:
            if page_number < 1 or page_number > doc.page_count:
                raise ValueError(f"Page number {page_number} out of range")
            
            page = doc[page_number - 1]
            return (page.rect.width, page.rect.height)
