"""Tesseract OCR fallback for scanned/image-only pages.

Strategy:
  1. Look at :class:`GeometryResult` to identify pages with a weak text layer.
  2. Render those pages with PyMuPDF at ``DI_RENDER_DPI``.
  3. Run Tesseract via :mod:`pytesseract` to recover text + word-level bboxes.
  4. Emit the recovered words as :class:`RawBlock` (kind=PARAGRAPH) so the
     fusion layer treats them like any other block.

OCR is optional — if either ``pytesseract`` or the system ``tesseract`` binary
is missing, the layer reports unavailable and the orchestrator skips it.
"""

from __future__ import annotations

import logging
import shutil
import time
from importlib.util import find_spec
from pathlib import Path
from typing import Optional

from di.config import settings
from di.geometry.pymupdf.analyzer import GeometryResult
from di.parsers.base import BlockKind, RawBlock
from di.schemas.common import Bbox

_log = logging.getLogger(__name__)


class TesseractOcr:
    name = "tesseract"
    role = "ocr"

    def __init__(self) -> None:
        self.version: Optional[str] = None

    def is_available(self) -> bool:
        if find_spec("pytesseract") is None or find_spec("fitz") is None:
            return False
        try:
            import pytesseract  # noqa: WPS433

            cmd = settings.DI_TESSERACT_CMD or shutil.which("tesseract")
            if not cmd:
                return False
            pytesseract.pytesseract.tesseract_cmd = cmd
            self.version = str(pytesseract.get_tesseract_version())
            return True
        except Exception as e:  # noqa: BLE001
            _log.debug("Tesseract probe failed: %s", e)
            return False

    def recover_text(self, pdf_path: Path, geometry: GeometryResult) -> tuple[list[RawBlock], int]:
        """Run OCR on pages whose char-density is below the trigger.

        Returns ``(blocks, ocr_pages_count)``. ``ocr_pages_count`` is 0 when
        OCR was not needed at all.
        """
        if not self.is_available():
            return [], 0

        weak_pages = [
            pm.page
            for pm in geometry.pages
            if pm.char_count < settings.DI_OCR_TRIGGER_CHARS_PER_PAGE
        ]
        if not weak_pages:
            return [], 0

        import fitz
        import pytesseract
        from PIL import Image

        out: list[RawBlock] = []
        t0 = time.perf_counter()
        with fitz.open(pdf_path) as doc:
            for page_no in weak_pages:
                idx = page_no - 1
                if idx < 0 or idx >= doc.page_count:
                    continue
                page = doc.load_page(idx)
                pix = page.get_pixmap(dpi=settings.DI_RENDER_DPI)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

                data = pytesseract.image_to_data(
                    img,
                    lang=settings.DI_TESSERACT_LANG,
                    output_type=pytesseract.Output.DICT,
                )
                page_w_pix, page_h_pix = float(pix.width), float(pix.height)
                for i, txt in enumerate(data["text"]):
                    if not txt or not txt.strip():
                        continue
                    x = float(data["left"][i])
                    y = float(data["top"][i])
                    w = float(data["width"][i])
                    h = float(data["height"][i])
                    conf_raw = data["conf"][i]
                    try:
                        conf = float(conf_raw)
                    except (TypeError, ValueError):
                        conf = -1.0
                    if conf < 0:
                        continue
                    out.append(
                        RawBlock(
                            page=page_no,
                            bbox=Bbox.from_pixels(x, y, w, h, page_w_pix, page_h_pix),
                            text=txt.strip(),
                            kind=BlockKind.PARAGRAPH,
                            source="tesseract",
                            confidence=max(0.0, min(1.0, conf / 100.0)),
                        )
                    )

        elapsed = (time.perf_counter() - t0) * 1000.0
        _log.info(
            "OCR recovered %d word-blocks across %d pages in %.0f ms",
            len(out),
            len(weak_pages),
            elapsed,
        )
        return out, len(weak_pages)
