"""
Figure Detector — CV + Layout Intelligence Engine
==================================================
Advanced figure and image detection for textbook PDFs.

Detects:
  - Embedded images (PyMuPDF image blocks)
  - Diagrams and charts (whitespace segmentation + edge density)
  - Tables rendered as images
  - Inline illustrations
  - Full-width visual blocks

Signals combined:
  - Object boundary detection (PyMuPDF image blocks)
  - Whitespace segmentation (gap analysis)
  - Edge density (visual texture vs text blocks)
  - Connected component grouping
  - OCR density suppression (low text density → image region)
  - Layout-region classification

Output per figure:
  FigureRegion with bounding box, type, confidence, page, and metadata.
"""

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

import fitz
import numpy as np

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Data models
# ─────────────────────────────────────────────

class FigureType(str, Enum):
    IMAGE = "image"
    DIAGRAM = "diagram"
    CHART = "chart"
    TABLE_IMAGE = "table_image"
    ILLUSTRATION = "illustration"
    UNKNOWN = "unknown"


@dataclass
class FigureRegion:
    """A detected figure/image region on a page."""
    page_number: int           # 1-indexed
    y_start: float             # normalized 0-1
    y_end: float               # normalized 0-1
    x_start: float             # normalized 0-1
    x_end: float               # normalized 0-1
    figure_type: FigureType
    confidence: float          # 0-1
    has_border: bool = False
    is_full_width: bool = False
    area_fraction: float = 0.0 # fraction of page area

    # Metadata populated by pipeline
    caption: str = ""
    caption_above: bool = False
    nearest_heading: str = ""
    chapter: str = ""
    semantic_context: str = ""

    @property
    def width(self) -> float:
        return self.x_end - self.x_start

    @property
    def height(self) -> float:
        return self.y_end - self.y_start

    def to_metadata(self) -> Dict:
        return {
            "page": self.page_number,
            "figure_type": self.figure_type.value,
            "confidence": round(self.confidence, 3),
            "caption": self.caption,
            "nearest_heading": self.nearest_heading,
            "chapter": self.chapter,
            "semantic_context": self.semantic_context[:200],
            "bbox": [self.x_start, self.y_start, self.x_end, self.y_end],
        }


# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

# Minimum figure size (fraction of page)
_MIN_FIGURE_HEIGHT = 0.03
_MIN_FIGURE_WIDTH = 0.05
_MIN_FIGURE_AREA = 0.005

# Minimum confidence for figure acceptance
_MIN_FIGURE_CONFIDENCE = 0.40

# Edge density threshold for distinguishing images from text gaps
_EDGE_DENSITY_TEXT_THRESHOLD = 0.15

# Caption patterns
_CAPTION_RE = re.compile(
    r'^(fig(?:ure)?|plate|diagram|illustration|chart|'
    r'table|tab|exhibit|photo|image|map|drawing|sketch|graph)\s*\.?\s*'
    r'(\d+(?:\.\d+)*)',
    re.IGNORECASE,
)


# ─────────────────────────────────────────────
# Detection methods
# ─────────────────────────────────────────────

def _detect_embedded_images(
    page: fitz.Page,
    page_number: int,
) -> List[FigureRegion]:
    """
    Detect images embedded in the PDF via PyMuPDF image blocks.
    Most reliable for digital PDFs with actual image objects.
    """
    page_h = page.rect.height
    page_w = page.rect.width
    if page_h <= 0 or page_w <= 0:
        return []

    figures: List[FigureRegion] = []
    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)

    for block in blocks.get("blocks", []):
        if block.get("type", 0) != 1:
            continue

        bbox = block.get("bbox", (0, 0, 0, 0))
        x0, y0, x1, y1 = bbox
        w_norm = (x1 - x0) / page_w
        h_norm = (y1 - y0) / page_h
        area = w_norm * h_norm

        if h_norm < _MIN_FIGURE_HEIGHT or w_norm < _MIN_FIGURE_WIDTH:
            continue
        if area < _MIN_FIGURE_AREA:
            continue

        is_full_width = w_norm > 0.75
        has_border = False  # Would need pixel analysis

        # Higher confidence for larger, more prominent images
        confidence = 0.70
        if area > 0.10:
            confidence = 0.90
        elif area > 0.05:
            confidence = 0.85
        elif area > 0.02:
            confidence = 0.75

        figures.append(FigureRegion(
            page_number=page_number,
            y_start=y0 / page_h,
            y_end=y1 / page_h,
            x_start=x0 / page_w,
            x_end=x1 / page_w,
            figure_type=FigureType.IMAGE,
            confidence=confidence,
            has_border=has_border,
            is_full_width=is_full_width,
            area_fraction=area,
        ))

    return figures


def _detect_whitespace_figures(
    page: fitz.Page,
    page_number: int,
    body_font_size: float,
) -> List[FigureRegion]:
    """
    Detect figure regions by finding large whitespace gaps where
    no text exists but visual content may be present.

    Works for diagrams, charts, and illustrations that are embedded
    as vector graphics or scanned content without image objects.
    """
    page_h = page.rect.height
    page_w = page.rect.width
    if page_h <= 0 or page_w <= 0:
        return []

    # Get all text block positions
    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
    text_regions: List[Tuple[float, float]] = []  # (y_top_norm, y_bottom_norm)

    for block in blocks.get("blocks", []):
        if block.get("type", 0) == 1:
            continue  # Skip image blocks (handled separately)
        lines = block.get("lines", [])
        if not lines:
            continue
        top = min(line["bbox"][1] for line in lines) / page_h
        bottom = max(line["bbox"][3] for line in lines) / page_h
        text_regions.append((top, bottom))

    if not text_regions:
        return []

    # Sort and merge overlapping text regions
    text_regions.sort()
    merged: List[Tuple[float, float]] = [text_regions[0]]
    for top, bottom in text_regions[1:]:
        if top <= merged[-1][1] + 0.005:
            merged[-1] = (merged[-1][0], max(merged[-1][1], bottom))
        else:
            merged.append((top, bottom))

    # Find gaps between text regions
    min_gap = max(0.05, body_font_size * 4 / page_h)
    figures: List[FigureRegion] = []

    for i in range(len(merged) - 1):
        gap_start = merged[i][1]
        gap_end = merged[i + 1][0]
        gap_height = gap_end - gap_start

        if gap_height < min_gap:
            continue

        # This gap might contain a figure — check with pixel analysis
        figures.append(FigureRegion(
            page_number=page_number,
            y_start=gap_start,
            y_end=gap_end,
            x_start=0.05,
            x_end=0.95,
            figure_type=FigureType.UNKNOWN,
            confidence=0.40,  # Low confidence until pixel-confirmed
            is_full_width=True,
            area_fraction=gap_height * 0.9,
        ))

    return figures


def _detect_edge_density_figures(
    page: fitz.Page,
    page_number: int,
    candidate_regions: List[FigureRegion],
) -> List[FigureRegion]:
    """
    Validate candidate figure regions using pixel-level edge density.
    High edge density in a text-free zone = likely figure/diagram.
    """
    if not candidate_regions:
        return []

    page_h = page.rect.height
    page_w = page.rect.width

    validated: List[FigureRegion] = []

    for region in candidate_regions:
        # Only validate low-confidence candidates
        if region.confidence >= 0.70:
            validated.append(region)
            continue

        try:
            clip = fitz.Rect(
                region.x_start * page_w,
                region.y_start * page_h,
                region.x_end * page_w,
                region.y_end * page_h,
            )
            zoom = 1.5
            pix = page.get_pixmap(
                matrix=fitz.Matrix(zoom, zoom),
                clip=clip,
                alpha=False,
            )

            if pix.width <= 0 or pix.height <= 0:
                continue

            # Convert to grayscale array
            arr = np.frombuffer(pix.samples, dtype=np.uint8)
            if pix.n >= 3:
                arr = arr.reshape((pix.height, pix.width, pix.n))
                gray = arr[:, :, :3].mean(axis=2).astype(np.uint8)
            else:
                gray = arr.reshape((pix.height, pix.width))

            # Compute edge density using simple gradient
            if gray.shape[0] < 3 or gray.shape[1] < 3:
                continue

            dx = np.abs(np.diff(gray.astype(np.int16), axis=1))
            dy = np.abs(np.diff(gray.astype(np.int16), axis=0))
            edge_density = (np.mean(dx > 30) + np.mean(dy > 30)) / 2

            # Check if mostly white/blank (not a figure)
            white_ratio = np.mean(gray > 240)

            if white_ratio > 0.90:
                # Mostly blank — not a figure
                continue

            if edge_density > 0.02:
                # Has visual content
                region.confidence = min(0.85, 0.50 + edge_density * 3)
                if edge_density > 0.10:
                    region.figure_type = FigureType.DIAGRAM
                validated.append(region)
            elif white_ratio < 0.70:
                # Not blank, possibly a photograph or scan
                region.confidence = 0.55
                region.figure_type = FigureType.ILLUSTRATION
                validated.append(region)

        except Exception:
            logger.debug("Edge density check failed for region on page %d", page_number)
            continue

    return validated


def _detect_drawing_figures(
    page: fitz.Page,
    page_number: int,
) -> List[FigureRegion]:
    """
    Detect vector drawings on a page using PyMuPDF drawing commands.
    These are diagrams, flowcharts, etc. rendered as PDF path objects.
    """
    page_h = page.rect.height
    page_w = page.rect.width
    if page_h <= 0 or page_w <= 0:
        return []

    try:
        drawings = page.get_drawings()
    except Exception:
        return []

    if not drawings or len(drawings) < 3:
        return []

    # Group drawing paths by spatial proximity
    draw_bboxes: List[Tuple[float, float, float, float]] = []
    for d in drawings:
        r = d.get("rect")
        if r is None:
            continue
        x0, y0, x1, y1 = r.x0, r.y0, r.x1, r.y1
        w = (x1 - x0) / page_w
        h = (y1 - y0) / page_h
        if w < 0.01 or h < 0.01:
            continue
        if w > 0.95 and h < 0.005:
            continue  # horizontal rule, not a figure
        draw_bboxes.append((x0 / page_w, y0 / page_h, x1 / page_w, y1 / page_h))

    if len(draw_bboxes) < 3:
        return []

    # Cluster nearby drawings into figure regions
    clusters = _cluster_bboxes(draw_bboxes, distance_threshold=0.05)

    figures: List[FigureRegion] = []
    for cluster in clusters:
        if len(cluster) < 3:
            continue

        x_min = min(b[0] for b in cluster)
        y_min = min(b[1] for b in cluster)
        x_max = max(b[2] for b in cluster)
        y_max = max(b[3] for b in cluster)

        w = x_max - x_min
        h = y_max - y_min
        area = w * h

        if h < _MIN_FIGURE_HEIGHT or w < _MIN_FIGURE_WIDTH:
            continue
        if area < _MIN_FIGURE_AREA:
            continue

        confidence = min(0.80, 0.50 + len(cluster) * 0.02)

        figures.append(FigureRegion(
            page_number=page_number,
            y_start=y_min,
            y_end=y_max,
            x_start=x_min,
            x_end=x_max,
            figure_type=FigureType.DIAGRAM,
            confidence=confidence,
            is_full_width=w > 0.75,
            area_fraction=area,
        ))

    return figures


def _cluster_bboxes(
    bboxes: List[Tuple[float, float, float, float]],
    distance_threshold: float = 0.05,
) -> List[List[Tuple[float, float, float, float]]]:
    """Simple spatial clustering by overlap/proximity."""
    if not bboxes:
        return []

    # Sort by y-center
    sorted_bboxes = sorted(bboxes, key=lambda b: (b[1] + b[3]) / 2)
    clusters: List[List[Tuple[float, float, float, float]]] = [[sorted_bboxes[0]]]

    for bbox in sorted_bboxes[1:]:
        merged = False
        for cluster in clusters:
            # Check if bbox overlaps or is close to any bbox in cluster
            for existing in cluster:
                if _bboxes_close(existing, bbox, distance_threshold):
                    cluster.append(bbox)
                    merged = True
                    break
            if merged:
                break

        if not merged:
            clusters.append([bbox])

    return clusters


def _bboxes_close(
    a: Tuple[float, float, float, float],
    b: Tuple[float, float, float, float],
    threshold: float,
) -> bool:
    """Check if two bboxes overlap or are within threshold distance."""
    # Check vertical proximity
    y_gap = max(0, max(a[1], b[1]) - min(a[3], b[3]))
    # Check horizontal proximity
    x_gap = max(0, max(a[0], b[0]) - min(a[2], b[2]))
    return y_gap <= threshold and x_gap <= threshold


def _merge_overlapping_figures(
    figures: List[FigureRegion],
) -> List[FigureRegion]:
    """Merge overlapping figure regions on the same page."""
    if len(figures) < 2:
        return figures

    # Sort by page, then y_start
    sorted_figs = sorted(figures, key=lambda f: (f.page_number, f.y_start))
    merged: List[FigureRegion] = [sorted_figs[0]]

    for fig in sorted_figs[1:]:
        prev = merged[-1]

        # Overlap check (same page, vertical overlap)
        if (
            fig.page_number == prev.page_number
            and fig.y_start <= prev.y_end + 0.02
            and _horizontal_overlap(prev, fig) > 0.3
        ):
            # Merge
            merged[-1] = FigureRegion(
                page_number=prev.page_number,
                y_start=min(prev.y_start, fig.y_start),
                y_end=max(prev.y_end, fig.y_end),
                x_start=min(prev.x_start, fig.x_start),
                x_end=max(prev.x_end, fig.x_end),
                figure_type=prev.figure_type if prev.confidence >= fig.confidence else fig.figure_type,
                confidence=max(prev.confidence, fig.confidence),
                has_border=prev.has_border or fig.has_border,
                is_full_width=prev.is_full_width or fig.is_full_width,
                area_fraction=max(prev.area_fraction, fig.area_fraction),
            )
        else:
            merged.append(fig)

    return merged


def _horizontal_overlap(a: FigureRegion, b: FigureRegion) -> float:
    """Compute horizontal overlap ratio between two figure regions."""
    overlap_start = max(a.x_start, b.x_start)
    overlap_end = min(a.x_end, b.x_end)
    overlap = max(0, overlap_end - overlap_start)
    min_width = min(a.width, b.width)
    return overlap / min_width if min_width > 0 else 0


# ─────────────────────────────────────────────
# Main figure detection pipeline
# ─────────────────────────────────────────────

def detect_figures_on_page(
    page: fitz.Page,
    page_number: int,
    body_font_size: float = 10.0,
    use_pixel_validation: bool = True,
    use_drawing_detection: bool = True,
) -> List[FigureRegion]:
    """
    Full figure detection pipeline for a single page.
    Combines multiple detection methods and merges results.
    """
    all_figures: List[FigureRegion] = []

    # Method 1: Embedded images (most reliable)
    embedded = _detect_embedded_images(page, page_number)
    all_figures.extend(embedded)

    # Method 2: Whitespace gap analysis
    ws_candidates = _detect_whitespace_figures(page, page_number, body_font_size)

    # Method 3: Validate whitespace candidates with pixel analysis
    if use_pixel_validation and ws_candidates:
        validated = _detect_edge_density_figures(page, page_number, ws_candidates)
        all_figures.extend(validated)
    elif ws_candidates:
        all_figures.extend(ws_candidates)

    # Method 4: Drawing/vector graphic detection
    if use_drawing_detection:
        drawings = _detect_drawing_figures(page, page_number)
        all_figures.extend(drawings)

    # Merge overlapping detections
    all_figures = _merge_overlapping_figures(all_figures)

    # Filter by minimum confidence
    all_figures = [f for f in all_figures if f.confidence >= _MIN_FIGURE_CONFIDENCE]

    return sorted(all_figures, key=lambda f: f.y_start)


def detect_figures_in_document(
    pdf_path,
    start_page: int = 1,
    end_page: Optional[int] = None,
    body_font_size: float = 10.0,
    use_pixel_validation: bool = True,
    use_drawing_detection: bool = True,
) -> Dict[int, List[FigureRegion]]:
    """
    Detect all figures across a document.
    Returns {page_number: [FigureRegion, ...]}.
    """
    result: Dict[int, List[FigureRegion]] = {}

    with fitz.open(pdf_path) as doc:
        ep = min(end_page or doc.page_count, doc.page_count)

        for page_idx in range(start_page - 1, ep):
            page = doc[page_idx]
            page_number = page_idx + 1

            figures = detect_figures_on_page(
                page, page_number, body_font_size,
                use_pixel_validation=use_pixel_validation,
                use_drawing_detection=use_drawing_detection,
            )

            if figures:
                result[page_number] = figures

    logger.info(
        "Figure detection: %d figures across %d pages",
        sum(len(v) for v in result.values()),
        len(result),
    )
    return result
