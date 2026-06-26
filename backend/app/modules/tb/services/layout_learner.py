"""
Layout Learner
==============
Learns heading visual style from user-drawn calibration regions and detects
similar headings across the entire PDF using semantic document layout analysis.

Pipeline:
  1. User draws heading regions → extract font size / boldness from those bboxes
  2. Pass calibration info to DocumentLayoutAnalyzer
  3. Analyzer: text extraction → header/footer detection → heading scoring
     → paragraph grouping → multi-line heading merge → figure detection
  4. Return headings + full layout blocks (for paragraph-aware content cuts)

The RF image-crop classifier is still trained as a secondary signal, but
primary detection is driven by font metrics, whitespace, numbering patterns,
and calibration font sizes — not by sliding-window image scanning.
"""

import io
import logging
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict
from collections import Counter

import fitz
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

CROP_HEIGHT = 64
CROP_WIDTH = 512
FEATURE_DIM = CROP_HEIGHT + CROP_WIDTH + 12


@dataclass
class RegionBBox:
    """Normalised bounding box on a page (0-1 range)."""
    page_number: int
    x: float
    y: float
    width: float
    height: float
    label: str = "heading"


@dataclass
class DetectedHeading:
    """A heading found by the layout analyzer on a page."""
    page_number: int
    y_start: float
    y_end: float
    score: float
    text: str
    level: int = 1


class LayoutLearner:
    """
    Per-book heading detector: learns from user calibration, detects via
    semantic document layout analysis (font metrics + heuristics).
    """

    SCORE_THRESHOLD = 0.35

    def __init__(self):
        self._models: Dict[int, object] = {}
        self._body_sizes: Dict[int, float] = {}
        self._calibration_font_sizes: Dict[int, List[float]] = {}
        self._calibration_is_bold: Dict[int, Optional[bool]] = {}
        self._calibration_colors: Dict[int, List[int]] = {}   # 0xRRGGBB heading colors per book
        self._layout_cache: Dict[int, Dict] = {}

    def has_model(self, book_id: int) -> bool:
        return book_id in self._calibration_font_sizes or book_id in self._models

    # ──────────────────────────────────────────
    # Anchor → BBox resolution (unchanged)
    # ──────────────────────────────────────────

    def resolve_anchor_bboxes(
        self,
        pdf_path: Path,
        anchors: List[dict],
    ) -> List[RegionBBox]:
        bboxes: List[RegionBBox] = []
        with fitz.open(pdf_path) as doc:
            for anchor in anchors:
                page_num = anchor["page_number"]
                title = anchor["title"]
                y_pos = anchor.get("y_position", 0.0)

                page_idx = page_num - 1
                if page_idx < 0 or page_idx >= doc.page_count:
                    continue

                page = doc[page_idx]
                page_h = page.rect.height
                page_w = page.rect.width
                if page_h <= 0 or page_w <= 0:
                    continue

                bbox = self._find_title_bbox(page, title, y_pos)
                if bbox:
                    x0, y0, x1, y1 = bbox
                    margin = page_h * 0.005
                    bboxes.append(RegionBBox(
                        page_number=page_num,
                        x=max(0, x0 / page_w - 0.02),
                        y=max(0, (y0 - margin) / page_h),
                        width=min(1.0, (x1 - x0) / page_w + 0.04),
                        height=min(1.0 - max(0, (y0 - margin) / page_h),
                                   (y1 - y0 + 2 * margin) / page_h),
                        label="heading",
                    ))
        return bboxes

    def _find_title_bbox(
        self, page: fitz.Page, title: str, y_hint: float,
    ) -> Optional[Tuple[float, float, float, float]]:
        page_h = page.rect.height
        target_y = y_hint * page_h
        title_lower = title.lower().strip()

        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        best_match = None
        best_dist = float("inf")

        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line in block.get("lines", []):
                line_text = "".join(
                    s.get("text", "") for s in line.get("spans", [])
                ).strip().lower()
                if not line_text:
                    continue
                if title_lower in line_text or line_text in title_lower:
                    bbox = line["bbox"]
                    dist = abs(bbox[1] - target_y)
                    if dist < best_dist:
                        best_dist = dist
                        best_match = tuple(bbox)

        if best_match and best_dist < page_h * 0.5:
            return best_match

        body_size = self._detect_body_size_for_page(page)
        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line in block.get("lines", []):
                bbox = line["bbox"]
                dist = abs(bbox[1] - target_y)
                if dist > page_h * 0.1:
                    continue
                sizes = [s.get("size", 0) for s in line.get("spans", [])]
                is_bold = any(s.get("flags", 0) & (1 << 4) for s in line.get("spans", []))
                avg_size = sum(sizes) / len(sizes) if sizes else 0
                if (avg_size > body_size * 1.05 or is_bold) and dist < best_dist:
                    best_dist = dist
                    best_match = tuple(bbox)

        return best_match

    def _detect_body_size_for_page(self, page: fitz.Page) -> float:
        sizes: List[float] = []
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        for block in blocks.get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    s = span.get("size", 0)
                    if s > 5:
                        sizes.append(round(s, 1))
        if not sizes:
            return 10.0
        return Counter(sizes).most_common(1)[0][0]

    # ──────────────────────────────────────────
    # Negative example sampling
    # ──────────────────────────────────────────

    def sample_negatives(
        self, pdf_path: Path, positive_bboxes: List[RegionBBox], count_per_page: int = 5,
    ) -> List[RegionBBox]:
        negatives: List[RegionBBox] = []
        pages_with_positives = {bb.page_number for bb in positive_bboxes}
        pos_ranges: Dict[int, List[Tuple[float, float]]] = {}
        for bb in positive_bboxes:
            pos_ranges.setdefault(bb.page_number, []).append(
                (bb.y, bb.y + bb.height)
            )

        with fitz.open(pdf_path) as doc:
            for page_num in pages_with_positives:
                page_idx = page_num - 1
                if page_idx < 0 or page_idx >= doc.page_count:
                    continue
                page = doc[page_idx]
                page_h = page.rect.height
                page_w = page.rect.width
                if page_h <= 0:
                    continue

                blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
                candidates: List[Tuple[float, float, float, float]] = []

                for block in blocks.get("blocks", []):
                    if block.get("type", 0) == 1:
                        continue
                    for line in block.get("lines", []):
                        bbox = line["bbox"]
                        y_norm = bbox[1] / page_h
                        h_norm = (bbox[3] - bbox[1]) / page_h
                        overlaps = any(
                            y_norm < pe and (y_norm + h_norm) > ps
                            for ps, pe in pos_ranges.get(page_num, [])
                        )
                        if overlaps:
                            continue
                        candidates.append((bbox[0] / page_w, y_norm,
                                           (bbox[2] - bbox[0]) / page_w, h_norm))

                if candidates:
                    step = max(1, len(candidates) // count_per_page)
                    for i in range(0, len(candidates), step):
                        if len(negatives) >= len(positive_bboxes) * 3:
                            break
                        c = candidates[i]
                        negatives.append(RegionBBox(
                            page_number=page_num,
                            x=max(0, c[0] - 0.02),
                            y=c[1],
                            width=min(1.0, c[2] + 0.04),
                            height=c[3],
                            label="body",
                        ))
        return negatives

    # ──────────────────────────────────────────
    # Feature extraction (for RF secondary model)
    # ──────────────────────────────────────────

    def _render_crop(
        self, pdf_path: Path, page_number: int,
        x: float, y: float, width: float, height: float,
    ) -> Optional[np.ndarray]:
        try:
            import cv2
        except ImportError:
            return self._render_crop_pil(pdf_path, page_number, x, y, width, height)

        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))
        width = max(0.01, min(1.0 - x, width))
        height = max(0.005, min(1.0 - y, height))

        with fitz.open(pdf_path) as doc:
            page_idx = page_number - 1
            if page_idx < 0 or page_idx >= doc.page_count:
                return None
            page = doc[page_idx]
            rect = page.rect
            clip = fitz.Rect(
                x * rect.width, y * rect.height,
                (x + width) * rect.width, (y + height) * rect.height,
            )
            mat = fitz.Matrix(150 / 72, 150 / 72)
            pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
            img_bytes = pix.tobytes("png")

        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None
        return cv2.resize(img, (CROP_WIDTH, CROP_HEIGHT), interpolation=cv2.INTER_AREA)

    def _render_crop_pil(
        self, pdf_path: Path, page_number: int,
        x: float, y: float, width: float, height: float,
    ) -> Optional[np.ndarray]:
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))
        width = max(0.01, min(1.0 - x, width))
        height = max(0.005, min(1.0 - y, height))

        with fitz.open(pdf_path) as doc:
            page_idx = page_number - 1
            if page_idx < 0 or page_idx >= doc.page_count:
                return None
            page = doc[page_idx]
            rect = page.rect
            clip = fitz.Rect(
                x * rect.width, y * rect.height,
                (x + width) * rect.width, (y + height) * rect.height,
            )
            mat = fitz.Matrix(150 / 72, 150 / 72)
            pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
            img_bytes = pix.tobytes("png")

        pil_img = Image.open(io.BytesIO(img_bytes)).convert("L")
        pil_img = pil_img.resize((CROP_WIDTH, CROP_HEIGHT), Image.LANCZOS)
        return np.array(pil_img)

    def _extract_features(self, img: np.ndarray) -> np.ndarray:
        h_proj = img.mean(axis=1).astype(np.float32)
        v_proj = img.mean(axis=0).astype(np.float32)

        h_max = h_proj.max() if h_proj.max() > 0 else 1.0
        v_max = v_proj.max() if v_proj.max() > 0 else 1.0
        h_proj = h_proj / h_max
        v_proj = v_proj / v_max

        stats = np.array([
            img.mean() / 255.0,
            img.std() / 255.0,
            (img < 128).sum() / img.size,
            h_proj.std(),
            v_proj.std(),
            np.diff(h_proj).std(),
            np.diff(v_proj).std(),
            float(h_proj[:CROP_HEIGHT // 4].mean()),
            float(h_proj[CROP_HEIGHT // 4:CROP_HEIGHT // 2].mean()),
            float(h_proj[CROP_HEIGHT // 2:3 * CROP_HEIGHT // 4].mean()),
            float(h_proj[3 * CROP_HEIGHT // 4:].mean()),
            float(v_proj[:CROP_WIDTH // 4].mean()),
        ], dtype=np.float32)

        return np.concatenate([h_proj, v_proj, stats])

    # ──────────────────────────────────────────
    # Training
    # ──────────────────────────────────────────

    def train(
        self,
        book_id: int,
        pdf_path: Path,
        positive_bboxes: List[RegionBBox],
        negative_bboxes: Optional[List[RegionBBox]] = None,
    ) -> Tuple[bool, int]:
        """
        Train heading model from user-drawn calibration regions.
        Extracts font characteristics for the semantic analyzer and
        optionally trains an RF crop classifier as a secondary signal.
        """
        if len(positive_bboxes) < 2:
            logger.warning("Need ≥2 positive examples, got %d", len(positive_bboxes))
            return False, 0

        # ── Extract font characteristics from calibration regions ──
        heading_sizes: List[float] = []
        heading_bold_flags: List[bool] = []
        heading_colors: List[int] = []

        with fitz.open(pdf_path) as doc:
            for bb in positive_bboxes:
                page_idx = bb.page_number - 1
                if page_idx < 0 or page_idx >= doc.page_count:
                    continue
                page = doc[page_idx]
                r = page.rect
                clip = fitz.Rect(
                    bb.x * r.width, bb.y * r.height,
                    (bb.x + bb.width) * r.width, (bb.y + bb.height) * r.height,
                )
                blocks = page.get_text("dict", clip=clip, flags=fitz.TEXT_PRESERVE_WHITESPACE)
                for block in blocks.get("blocks", []):
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            text = span.get("text", "").strip()
                            if len(text) < 1:
                                continue
                            heading_sizes.append(round(span.get("size", 0), 1))
                            flags = span.get("flags", 0)
                            heading_bold_flags.append(bool(flags & (1 << 4)))
                            color = span.get("color", 0) or 0
                            heading_colors.append(color)

        self._calibration_font_sizes[book_id] = heading_sizes
        self._calibration_is_bold[book_id] = (
            any(heading_bold_flags) if heading_bold_flags else None
        )
        # Deduplicate colors; keep only non-black ones as they are the strongest signal
        unique_colors = list(dict.fromkeys(c for c in heading_colors if c != 0))
        self._calibration_colors[book_id] = unique_colors or heading_colors

        logger.info(
            "Calibration for book %d: %d font samples, sizes=%s, bold=%s, colors=%s",
            book_id,
            len(heading_sizes),
            sorted(set(heading_sizes)),
            self._calibration_is_bold[book_id],
            [hex(c) for c in self._calibration_colors[book_id][:5]],
        )

        # ── Train RF classifier as secondary model ──
        from sklearn.ensemble import RandomForestClassifier

        if negative_bboxes is None:
            negative_bboxes = self.sample_negatives(pdf_path, positive_bboxes)

        X_list: List[np.ndarray] = []
        y_list: List[int] = []

        for bb in positive_bboxes:
            crop = self._render_crop(pdf_path, bb.page_number, bb.x, bb.y, bb.width, bb.height)
            if crop is not None:
                X_list.append(self._extract_features(crop))
                y_list.append(1)

        for bb in negative_bboxes:
            crop = self._render_crop(pdf_path, bb.page_number, bb.x, bb.y, bb.width, bb.height)
            if crop is not None:
                X_list.append(self._extract_features(crop))
                y_list.append(0)

        if sum(y_list) >= 2 and (len(y_list) - sum(y_list)) >= 2:
            clf = RandomForestClassifier(
                n_estimators=50, max_depth=8, min_samples_leaf=1,
                random_state=42, class_weight="balanced",
            )
            clf.fit(np.vstack(X_list), np.array(y_list))
            self._models[book_id] = clf

        # Clear cached layout so next detect_headings re-analyzes
        self._layout_cache.pop(book_id, None)

        total = len(X_list)
        logger.info(
            "Trained heading model for book %d: %d examples (pos=%d, neg=%d), "
            "calibration sizes=%s",
            book_id, total, sum(y_list), total - sum(y_list),
            sorted(set(heading_sizes)),
        )
        return True, total

    # ──────────────────────────────────────────
    # Full-book heading detection (semantic layout analysis)
    # ──────────────────────────────────────────

    def detect_headings(
        self,
        book_id: int,
        pdf_path: Path,
        score_threshold: Optional[float] = None,
    ) -> List[DetectedHeading]:
        """
        Detect headings via semantic document layout analysis.
        Uses font metrics, whitespace, numbering patterns, and calibration
        font sizes — not sliding-window image scanning.
        """
        from app.modules.tb.services.document_layout import DocumentLayoutAnalyzer

        analyzer = DocumentLayoutAnalyzer()

        # Apply calibration from user-drawn heading regions
        cal_sizes = self._calibration_font_sizes.get(book_id)
        cal_bold = self._calibration_is_bold.get(book_id)
        cal_colors = self._calibration_colors.get(book_id)
        if cal_sizes:
            analyzer.set_heading_calibration(cal_sizes, cal_bold, cal_colors)

        layout = analyzer.analyze_document(pdf_path)
        self._layout_cache[book_id] = layout

        threshold = score_threshold or self.SCORE_THRESHOLD
        headings: List[DetectedHeading] = []

        for page_num, blocks in layout.items():
            for blk in blocks:
                if blk.block_type not in ("heading", "subheading"):
                    continue
                if blk.heading_score < threshold:
                    continue
                headings.append(DetectedHeading(
                    page_number=blk.page_number,
                    y_start=blk.y_start,
                    y_end=blk.y_end,
                    score=blk.heading_score,
                    text=blk.text[:200],
                    level=blk.level,
                ))

        headings.sort(key=lambda h: (h.page_number, h.y_start))
        headings = self._deduplicate_headings(headings)

        logger.info(
            "Detected %d headings for book %d (threshold=%.2f)",
            len(headings), book_id, threshold,
        )
        return headings

    def get_layout_blocks(self, book_id: int) -> Dict:
        """Return cached layout blocks from the last detect_headings() call."""
        return self._layout_cache.get(book_id, {})

    def _deduplicate_headings(self, headings: List[DetectedHeading]) -> List[DetectedHeading]:
        if not headings:
            return headings
        result: List[DetectedHeading] = [headings[0]]
        for h in headings[1:]:
            prev = result[-1]
            if h.page_number == prev.page_number and abs(h.y_start - prev.y_start) < 0.03:
                if h.score > prev.score:
                    result[-1] = h
            else:
                result.append(h)
        return result

    def clear_model(self, book_id: int) -> None:
        self._models.pop(book_id, None)
        self._body_sizes.pop(book_id, None)
        self._calibration_font_sizes.pop(book_id, None)
        self._calibration_is_bold.pop(book_id, None)
        self._calibration_colors.pop(book_id, None)
        self._layout_cache.pop(book_id, None)
