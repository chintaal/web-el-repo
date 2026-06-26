"""
Reliable Auto-Cutter Pipeline
=============================

Orchestrator that wires every existing detector together with the strict
invariants demanded by ``docs/PIPELINE_PROBLEM_DEFINITION.md``:

  P0  Chapter boundaries are hard heading anchors (level=0, conf=1.0).
  P1  Running headers / footers are stripped before heading scoring.
  P2  Final cuts form a clean per-page partition (no overlaps, no gaps).
  P3  Figures emit their own front (caption) + back (image) card pairs.
  P4  Whitespace-valley gap ratio is calibrated per book.
  P5  Front matter / back matter / TOC pages are auto-excluded.

The orchestrator delegates per-anchor segmentation to the existing
``AutoCutter._build_card_pair`` so we don't duplicate the (well-tested)
heading-bottom and back-cut logic. It owns the *order in which signals
are combined* and the *invariants applied at the end* — the failure-modes
documented in the problem statement are all about ordering/invariants,
not about per-page text extraction.

Public entry point: ``ReliablePipeline.run``.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import fitz

from app.modules.tb.services.auto_cutter import (
    AutoCutter,
    HeadingAnchor,
    ProposedCut,
)
from app.modules.tb.services.auto_cutter_boundaries import (
    validate_and_partition_cuts,
)
from app.modules.tb.services.auto_cutter_page import (
    adaptive_valley_gap_ratio,
    collect_running_text_patterns,
    detect_body_font_size,
    detect_median_line_gap,
)
from app.modules.tb.services.auto_cutter_scoring import score_suitability
from app.modules.tb.services.caption_associator import associate_captions
from app.modules.tb.services.figure_detector import (
    FigureRegion,
    detect_figures_on_page,
)
from app.modules.tb.services.heading_detector import TextBlockInfo

logger = logging.getLogger(__name__)


# ── Public input types ──────────────────────────────────────────────


@dataclass
class ChapterBoundary:
    """
    A confirmed chapter boundary used as a hard heading anchor.

    ``start_page`` is the 1-indexed PDF page where the chapter begins.
    ``y_position`` defaults to 0.0 (top of page); the chapter detector
    rarely knows the exact y-offset, and the auto-cutter's heading-bottom
    finder will probe down for the true title line.
    """

    title: str
    start_page: int
    end_page: Optional[int] = None  # inclusive; ``None`` ⇒ until next chapter
    level: int = 0
    excluded: bool = False
    y_position: float = 0.0


@dataclass
class PipelineConfig:
    protect_figures: bool = True
    protect_tables: bool = True
    use_two_stage_cuts: bool = True
    emit_figure_cards: bool = True
    exclude_front_matter: bool = True
    exclude_back_matter: bool = True
    exclude_toc_pages: bool = True
    # Figures shorter than this fraction of a page are rejected as noise
    # (decorative borders, drop caps, page-number rules, etc.).
    min_figure_height: float = 0.06
    min_figure_confidence: float = 0.55


@dataclass
class PipelineResult:
    cuts: List[ProposedCut] = field(default_factory=list)
    body_font_size: float = 10.0
    median_line_gap: float = 0.0
    valley_gap_ratio: float = 1.8
    chapter_anchors_used: int = 0
    detected_anchors_used: int = 0
    figure_cards: int = 0
    excluded_pages: List[int] = field(default_factory=list)


# ── Pipeline ─────────────────────────────────────────────────────────


class ReliablePipeline:
    """
    Glue between chapter detection, heading detection, figure detection
    and the existing ``AutoCutter`` segmentation. Produces a partitioned
    set of ``ProposedCut`` rows ready for the database.
    """

    def __init__(self, auto_cutter: Optional[AutoCutter] = None) -> None:
        self._auto_cutter = auto_cutter or AutoCutter()

    # ----------------------------------------------------------------
    # Entry point
    # ----------------------------------------------------------------

    def run(
        self,
        pdf_path: Path,
        chapter_boundaries: Optional[Sequence[ChapterBoundary]] = None,
        toc_pages: Optional[Iterable[int]] = None,
        detected_anchors: Optional[Sequence[HeadingAnchor]] = None,
        config: Optional[PipelineConfig] = None,
    ) -> PipelineResult:
        """
        Run the full reliable pipeline against ``pdf_path``.

        Parameters
        ----------
        pdf_path
            Path to the source PDF.
        chapter_boundaries
            P0 anchors. When ``None`` the pipeline will *not* attempt to
            re-run ``ChapterDetector`` here — callers should pass the
            chapters table contents (the API does this).
        toc_pages
            Pages that the chapter detector flagged as table of contents.
            Forced to ``exclude`` when ``config.exclude_toc_pages`` is set.
        detected_anchors
            Optional pre-computed heading anchors (e.g. from a learned
            layout model). When omitted, the pipeline runs the heuristic
            ``auto_detect_sections`` pass.
        """
        cfg = config or PipelineConfig()
        chapter_boundaries = list(chapter_boundaries or [])
        toc_pages_set = {int(p) for p in (toc_pages or [])}

        with fitz.open(pdf_path) as doc:
            body_size = detect_body_font_size(doc) or 10.0
            median_gap = detect_median_line_gap(doc, body_size)
            valley_ratio = adaptive_valley_gap_ratio(median_gap, body_size)
            running = collect_running_text_patterns(doc)
            page_count = doc.page_count
            page_heights_px = [doc[i].rect.height for i in range(page_count)]

        logger.info(
            "ReliablePipeline calibrated: body=%.1fpt median_gap=%.2fpt valley_ratio=%.2f patterns=%d",
            body_size, median_gap, valley_ratio, len(running),
        )

        # P4: tell the AutoCutter to use the calibrated ratio for valleys.
        original_ratio = self._auto_cutter.VALLEY_GAP_RATIO
        self._auto_cutter.VALLEY_GAP_RATIO = valley_ratio
        try:
            anchors = self._collect_anchors(
                pdf_path=pdf_path,
                chapter_boundaries=chapter_boundaries,
                detected_anchors=detected_anchors,
                running_patterns=running,  # P1
                page_count=page_count,
            )

            base_cuts = self._auto_cutter.generate_cuts(
                pdf_path=pdf_path,
                anchors=anchors,
                page_heights_px=page_heights_px,
                protect_figures=cfg.protect_figures,
                protect_tables=cfg.protect_tables,
                detected_headings=None,
                layout_blocks=None,
                use_two_stage_cuts=cfg.use_two_stage_cuts,
            )

            # P3: figure card pairs → splice into the cut stream
            figure_cards: List[ProposedCut] = []
            figures_by_page: Dict[int, List[FigureRegion]] = {}
            if cfg.emit_figure_cards:
                figures_by_page = self._detect_figures(
                    pdf_path, body_size, page_count, cfg,
                )
                next_fig_idx = self._next_card_index(base_cuts)
                figure_cards = self._build_figure_cards(
                    figures_by_page, page_heights_px, start_card_index=next_fig_idx,
                )

            combined = base_cuts + figure_cards

            # P2 first: enforce per-page partition (also splits multi-page cuts).
            partitioned = validate_and_partition_cuts(combined)

            # P5: force exclusion of structurally useless pages. Done after
            # partitioning so per-page slices of multi-page cuts inherit the
            # exclusion status of their landing page.
            chapter_pages = self._chapter_page_ranges(chapter_boundaries, page_count)
            excluded_pages = self._compute_excluded_pages(
                cfg=cfg,
                chapter_pages=chapter_pages,
                toc_pages=toc_pages_set,
                page_count=page_count,
                excluded_chapter_pages=self._excluded_chapter_pages(
                    chapter_boundaries, page_count
                ),
            )
            self._apply_exclusions(partitioned, excluded_pages)

            # Final pass: re-score back cuts that were resized.
            self._rescore_after_partition(partitioned, page_heights_px)
        finally:
            self._auto_cutter.VALLEY_GAP_RATIO = original_ratio

        return PipelineResult(
            cuts=partitioned,
            body_font_size=body_size,
            median_line_gap=median_gap,
            valley_gap_ratio=valley_ratio,
            chapter_anchors_used=sum(1 for a in anchors if a.detection_source == "chapter"),
            detected_anchors_used=sum(1 for a in anchors if a.detection_source != "chapter"),
            figure_cards=sum(1 for c in figure_cards if c.section_type == "front"),
            excluded_pages=sorted(excluded_pages),
        )

    # ----------------------------------------------------------------
    # P0 + P1: anchor collection
    # ----------------------------------------------------------------

    def _collect_anchors(
        self,
        pdf_path: Path,
        chapter_boundaries: Sequence[ChapterBoundary],
        detected_anchors: Optional[Sequence[HeadingAnchor]],
        running_patterns: set,
        page_count: int,
    ) -> List[HeadingAnchor]:
        """
        Build the final anchor list.

        Order of precedence (highest first):
          1. Chapter boundaries (P0).
          2. Caller-supplied detected anchors (e.g. user-confirmed or
             layout-learner output).
          3. Heuristic ``auto_detect_sections`` output, with running
             headers/footers strictly removed (P1).
        """
        anchors: List[HeadingAnchor] = []

        # ── P0: chapters first ───────────────────────────────────────
        for ch in chapter_boundaries:
            if ch.excluded:
                continue
            if ch.start_page < 1 or ch.start_page > page_count:
                continue
            anchors.append(HeadingAnchor(
                chapter_id=None,
                page_number=ch.start_page,
                y_position=max(0.0, min(ch.y_position, 0.95)),
                title=ch.title,
                level=0,
                heading_path=ch.title,
                confidence=1.0,
                detection_source="chapter",
            ))

        # ── Caller-supplied or heuristic anchors ────────────────────
        if detected_anchors is None:
            detected_anchors = self._auto_cutter.auto_detect_sections(pdf_path)

        chapter_pages = {a.page_number for a in anchors}

        for a in detected_anchors:
            if self._is_running_text(a.title, running_patterns):
                continue
            if a.page_number in chapter_pages and a.y_position < 0.10:
                # Don't re-emit the chapter title as a sibling anchor when
                # the heuristic also fired on it near the top of the page.
                continue
            anchors.append(a)

        anchors.sort(key=lambda a: (a.page_number, a.y_position))
        return anchors

    @staticmethod
    def _is_running_text(title: str, running_patterns: set) -> bool:
        if not title:
            return True
        key = re.sub(r"\d+", "#", title.lower().strip())
        return key in running_patterns

    # ----------------------------------------------------------------
    # P3: figure card emission
    # ----------------------------------------------------------------

    def _detect_figures(
        self,
        pdf_path: Path,
        body_size: float,
        page_count: int,
        cfg: PipelineConfig,
    ) -> Dict[int, List[FigureRegion]]:
        figures: Dict[int, List[FigureRegion]] = {}
        with fitz.open(pdf_path) as doc:
            for page_idx in range(page_count):
                page = doc[page_idx]
                page_number = page_idx + 1
                page_figs = detect_figures_on_page(
                    page,
                    page_number,
                    body_font_size=body_size,
                )
                page_figs = [
                    f for f in page_figs
                    if (f.y_end - f.y_start) >= cfg.min_figure_height
                    and f.confidence >= cfg.min_figure_confidence
                ]
                if not page_figs:
                    continue

                blocks = self._page_text_blocks(page, page_number, body_size)
                associate_captions(page_figs, blocks, body_size)
                figures[page_number] = page_figs
        return figures

    @staticmethod
    def _page_text_blocks(
        page: fitz.Page,
        page_number: int,
        body_size: float,
    ) -> List[TextBlockInfo]:
        """Build minimal ``TextBlockInfo`` records for caption association."""
        page_h = page.rect.height
        page_w = page.rect.width
        if page_h <= 0 or page_w <= 0:
            return []

        out: List[TextBlockInfo] = []
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        for block in blocks.get("blocks", []):
            if block.get("type", 0) == 1:
                continue
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = "".join(s.get("text", "") for s in spans).strip()
                if not text:
                    continue
                x0, y0, x1, y1 = line["bbox"]
                avg_size = sum(s.get("size", 0) for s in spans) / max(1, len(spans))
                font_name = spans[0].get("font", "") or ""
                is_bold = any(
                    "bold" in (s.get("font", "") or "").lower()
                    or (s.get("flags", 0) & 16)
                    for s in spans
                )
                out.append(TextBlockInfo(
                    text=text,
                    page_number=page_number,
                    y_top=y0 / page_h,
                    y_bottom=y1 / page_h,
                    x_left=x0 / page_w,
                    x_right=x1 / page_w,
                    font_size=avg_size,
                    font_name=font_name,
                    is_bold=is_bold,
                ))
        return out

    @staticmethod
    def _next_card_index(cuts: List[ProposedCut]) -> int:
        """First card index available for figure pairs (after heading-based cards)."""
        m = max((c.card_index for c in cuts if c.card_index is not None and c.card_index >= 0), default=-1)
        return m + 1

    def _build_figure_cards(
        self,
        figures_by_page: Dict[int, List[FigureRegion]],
        page_heights_px: List[float],
        *,
        start_card_index: int = 0,
    ) -> List[ProposedCut]:
        """
        For each detected figure emit a ``front`` (caption strip) + ``back``
        (image region) card pair. The caption strip is sized as a thin band
        adjacent to the figure (above or below depending on caption_above).

        Each pair shares the same ``card_index`` so the UI can group Q/A.
        """
        cards: List[ProposedCut] = []
        card_index = start_card_index
        for page_number, figs in sorted(figures_by_page.items()):
            ph = (
                page_heights_px[page_number - 1]
                if 0 < page_number <= len(page_heights_px)
                else 0.0
            )
            for idx, fig in enumerate(figs):
                fig_y = fig.y_start
                fig_h = max(fig.y_end - fig.y_start, 0.02)
                caption_h = 0.04
                if fig.caption_above:
                    caption_y = max(0.0, fig_y - caption_h)
                else:
                    caption_y = min(1.0 - 0.005, fig.y_end + 0.002)
                caption_y = max(0.0, min(caption_y, max(0.0, 1.0 - caption_h)))

                heading_path = fig.caption.strip() or f"Figure (p.{page_number})"
                card_id = f"fig_p{page_number}_n{idx}"

                front = ProposedCut(
                    temp_id=f"{card_id}_front",
                    page_number=page_number,
                    x=0.0,
                    y=caption_y,
                    width=1.0,
                    height=caption_h,
                    absolute_y=caption_y * ph,
                    absolute_height=caption_h * ph,
                    section_type="front",
                    section_order=0,
                    content_type="figure_caption",
                    suitability_score=0.9,
                    suitability_label="recommended",
                    heading_path=heading_path,
                    card_index=card_index,
                    text_preview=heading_path[:120],
                    front_text=heading_path,
                )
                back = ProposedCut(
                    temp_id=f"{card_id}_back",
                    page_number=page_number,
                    x=fig.x_start,
                    y=fig_y,
                    width=max(0.05, fig.x_end - fig.x_start),
                    height=fig_h,
                    absolute_y=fig_y * ph,
                    absolute_height=fig_h * ph,
                    section_type="back",
                    section_order=0,
                    content_type="figure",
                    suitability_score=0.95,
                    suitability_label="recommended",
                    heading_path=heading_path,
                    card_index=card_index,
                    text_preview=heading_path[:120],
                    back_text=heading_path,
                )
                cards.append(front)
                cards.append(back)
                card_index += 1
        return cards

    # ----------------------------------------------------------------
    # P5: page exclusions
    # ----------------------------------------------------------------

    @staticmethod
    def _chapter_page_ranges(
        chapters: Sequence[ChapterBoundary],
        page_count: int,
    ) -> List[Tuple[int, int]]:
        """Resolve each chapter to (start_page, end_page) inclusive."""
        if not chapters:
            return []
        ordered = sorted(chapters, key=lambda c: c.start_page)
        ranges: List[Tuple[int, int]] = []
        for idx, ch in enumerate(ordered):
            start = max(1, ch.start_page)
            if ch.end_page is not None:
                end = min(page_count, ch.end_page)
            elif idx + 1 < len(ordered):
                end = max(start, ordered[idx + 1].start_page - 1)
            else:
                end = page_count
            ranges.append((start, end))
        return ranges

    @staticmethod
    def _excluded_chapter_pages(
        chapters: Sequence[ChapterBoundary],
        page_count: int,
    ) -> set:
        """Pages belonging to chapters explicitly flagged as excluded."""
        if not chapters:
            return set()
        ordered = sorted(chapters, key=lambda c: c.start_page)
        excluded: set = set()
        for idx, ch in enumerate(ordered):
            if not ch.excluded:
                continue
            start = max(1, ch.start_page)
            if ch.end_page is not None:
                end = min(page_count, ch.end_page)
            elif idx + 1 < len(ordered):
                end = ordered[idx + 1].start_page - 1
            else:
                end = page_count
            for p in range(start, end + 1):
                excluded.add(p)
        return excluded

    @staticmethod
    def _compute_excluded_pages(
        cfg: PipelineConfig,
        chapter_pages: List[Tuple[int, int]],
        toc_pages: set,
        page_count: int,
        excluded_chapter_pages: set,
    ) -> set:
        excluded: set = set(excluded_chapter_pages)
        if cfg.exclude_toc_pages:
            excluded.update(toc_pages)

        if chapter_pages:
            first_chapter_start = chapter_pages[0][0]
            last_chapter_end = chapter_pages[-1][1]
            if cfg.exclude_front_matter:
                excluded.update(range(1, first_chapter_start))
            if cfg.exclude_back_matter:
                excluded.update(range(last_chapter_end + 1, page_count + 1))
        return excluded

    @staticmethod
    def _apply_exclusions(cuts: List[ProposedCut], excluded_pages: set) -> None:
        for cut in cuts:
            if cut.page_number in excluded_pages:
                cut.section_type = "exclude"
                cut.suitability_label = "excluded"
                cut.suitability_score = 0.0

    # ----------------------------------------------------------------
    # Post-partition rescore
    # ----------------------------------------------------------------

    @staticmethod
    def _rescore_after_partition(
        cuts: List[ProposedCut],
        page_heights_px: List[float],
    ) -> None:
        """
        Update suitability labels for back cuts whose height changed during
        partition. Cuts that exceed one page height get the ``too_large``
        label so the frontend can highlight them for splitting.
        """
        for cut in cuts:
            if cut.section_type != "back":
                continue
            score, label = score_suitability(
                cut.text_preview or "",
                cut.height,
                cut.content_type or "",
                cut.keywords or [],
                cut.heading_path or "",
            )
            cut.suitability_score = score
            cut.suitability_label = label
            page_idx = cut.page_number - 1
            if 0 <= page_idx < len(page_heights_px):
                cut.absolute_height = cut.height * page_heights_px[page_idx]
                cut.absolute_y = cut.y * page_heights_px[page_idx]
