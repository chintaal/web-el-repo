"""
Textbook Pipeline — Full Intelligent Textbook-to-Anki Engine
=============================================================
7-stage pipeline that parses an entire textbook into clean,
chapter-structured Anki decks with image preservation.

Pipeline:
  Stage 1: Layout segmentation (extract text blocks with font metadata)
  Stage 2: Heading detection (multi-signal scoring)
  Stage 3: Figure detection (CV + layout intelligence)
  Stage 4: Caption association (proximity + keyword scoring)
  Stage 5: Chapter hierarchy inference (heading tree)
  Stage 6: Card generation (text cards + image cards)
  Stage 7: Deck balancing (chapter subdecks, image subdecks)

Works across:
  - Academic textbooks, scanned PDFs, OCR PDFs
  - Technical books, research books
  - Mixed-layout and multi-column pages

Output: structured deck hierarchy with chapter splits, image subdecks,
        and manageable deck sizes.
"""

import logging
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz

from app.modules.tb.services.heading_detector import (
    HeadingScore,
    HeadingType,
    TextBlockInfo,
    DocumentProfile,
    build_profile_from_blocks,
    score_headings_batch,
)
from app.modules.tb.services.figure_detector import (
    FigureRegion,
    FigureType,
    detect_figures_on_page,
)
from app.modules.tb.services.caption_associator import (
    associate_captions,
    associate_context,
)
from app.modules.tb.services.auto_cutter_page import detect_body_font_size

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Data models
# ─────────────────────────────────────────────

@dataclass
class ChapterNode:
    """A node in the chapter hierarchy tree."""
    title: str
    level: int                    # 0=chapter, 1=section, 2=subsection, 3=topic
    page_number: int
    y_position: float             # normalized 0-1
    confidence: float
    heading_type: str             # from HeadingType
    children: List["ChapterNode"] = field(default_factory=list)
    end_page: Optional[int] = None
    end_y: Optional[float] = None
    deck_name: str = ""           # e.g. "Chapter 3::3.2 Scheduling"
    local_index: str = ""         # e.g. "3.2"

    @property
    def full_path(self) -> str:
        return self.deck_name or self.title


@dataclass
class TextCard:
    """A generated text-based Anki card."""
    front: str
    back: str
    chapter: str
    section: str
    heading_path: str
    page_number: int
    semantic_type: str = "prose"
    confidence: float = 0.5
    tags: List[str] = field(default_factory=list)


@dataclass
class ImageCard:
    """A generated image-based Anki card."""
    image_page: int
    image_region: Tuple[float, float, float, float]  # x, y, w, h normalized
    front_label: str              # minimal label or caption
    back_caption: str             # full caption
    back_context: str             # heading context + explanation
    chapter: str
    nearest_heading: str
    figure_type: str
    tags: List[str] = field(default_factory=list)


@dataclass
class DeckSpec:
    """Specification for a single Anki deck."""
    name: str                     # e.g. "Textbook::Chapter 3::3.2 Scheduling"
    text_cards: List[TextCard] = field(default_factory=list)
    image_cards: List[ImageCard] = field(default_factory=list)
    parent: Optional[str] = None

    @property
    def total_cards(self) -> int:
        return len(self.text_cards) + len(self.image_cards)


@dataclass
class PipelineResult:
    """Full pipeline output."""
    chapters: List[ChapterNode]
    figures: Dict[int, List[FigureRegion]]
    decks: List[DeckSpec]
    profile: DocumentProfile
    total_headings: int = 0
    total_figures: int = 0
    total_text_cards: int = 0
    total_image_cards: int = 0


# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

# Heading confidence threshold
_HEADING_THRESHOLD = 0.35

# Maximum cards per subdeck before splitting
_MAX_CARDS_PER_DECK = 100

# Card text limits
_MAX_FRONT_CHARS = 200
_MAX_BACK_CHARS = 512


# ─────────────────────────────────────────────
# Stage 1: Layout Segmentation
# ─────────────────────────────────────────────

def _extract_text_blocks(
    doc: fitz.Document,
    start_page: int = 1,
    end_page: Optional[int] = None,
) -> Dict[int, List[TextBlockInfo]]:
    """
    Extract text blocks with full font metadata from each page.
    Returns {page_number: [TextBlockInfo, ...]}.
    """
    ep = min(end_page or doc.page_count, doc.page_count)
    result: Dict[int, List[TextBlockInfo]] = {}

    for page_idx in range(start_page - 1, ep):
        page = doc[page_idx]
        page_num = page_idx + 1
        page_h = page.rect.height
        page_w = page.rect.width
        if page_h <= 0 or page_w <= 0:
            continue

        blocks_data = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        page_blocks: List[TextBlockInfo] = []
        reading_order = 0

        for block in blocks_data.get("blocks", []):
            if block.get("type", 0) == 1:
                continue

            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue

                text = "".join(s.get("text", "") for s in spans).strip()
                if not text:
                    continue

                bbox = line["bbox"]
                total_len = sum(len(s.get("text", "")) for s in spans) or 1
                w_size = sum(
                    s.get("size", 0) * len(s.get("text", ""))
                    for s in spans
                ) / total_len

                # Dominant span for bold, font name, color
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

                if not is_bold and dominant_font:
                    fn_lower = dominant_font.lower()
                    is_bold = any(
                        w in fn_lower
                        for w in ("bold", "heavy", "black", "demibold", "semibold")
                    )

                page_blocks.append(TextBlockInfo(
                    text=text,
                    page_number=page_num,
                    y_top=bbox[1] / page_h,
                    y_bottom=bbox[3] / page_h,
                    x_left=bbox[0] / page_w,
                    x_right=bbox[2] / page_w,
                    font_size=round(w_size, 1),
                    is_bold=is_bold,
                    font_name=dominant_font,
                    color=dominant_color,
                    reading_order=reading_order,
                ))
                reading_order += 1

        if page_blocks:
            result[page_num] = page_blocks

    return result


# ─────────────────────────────────────────────
# Stage 5: Chapter Hierarchy Inference
# ─────────────────────────────────────────────

def _build_chapter_hierarchy(
    blocks: List[TextBlockInfo],
    scores: List[HeadingScore],
) -> List[ChapterNode]:
    """
    Build hierarchical chapter tree from detected headings.
    Uses heading levels and page order to create parent-child relationships.
    """
    # Collect confirmed headings
    headings: List[Tuple[TextBlockInfo, HeadingScore]] = []
    for block, hs in zip(blocks, scores):
        if hs.is_heading:
            headings.append((block, hs))

    if not headings:
        return []

    # Build flat list of nodes
    nodes: List[ChapterNode] = []
    for block, hs in headings:
        nodes.append(ChapterNode(
            title=block.text.strip()[:200],
            level=hs.level,
            page_number=block.page_number,
            y_position=block.y_top,
            confidence=hs.score,
            heading_type=hs.heading_type.value,
        ))

    # Assign end positions (each heading ends where the next starts)
    for i in range(len(nodes) - 1):
        nodes[i].end_page = nodes[i + 1].page_number
        nodes[i].end_y = nodes[i + 1].y_position
    if nodes:
        nodes[-1].end_page = nodes[-1].page_number + 50  # placeholder
        nodes[-1].end_y = 1.0

    # Build tree using level nesting
    root_nodes: List[ChapterNode] = []
    stack: List[ChapterNode] = []

    for node in nodes:
        # Pop stack to find parent at lower level
        while stack and stack[-1].level >= node.level:
            stack.pop()

        if stack:
            stack[-1].children.append(node)
        else:
            root_nodes.append(node)

        stack.append(node)

    # Assign deck names and local indices
    _assign_deck_names(root_nodes, "")
    _assign_local_indices(root_nodes)

    return root_nodes


def _assign_deck_names(nodes: List[ChapterNode], prefix: str) -> None:
    """Recursively assign Anki deck names."""
    for i, node in enumerate(nodes):
        clean_title = node.title.strip()[:80]
        if prefix:
            node.deck_name = f"{prefix}::{clean_title}"
        else:
            node.deck_name = clean_title

        if node.children:
            _assign_deck_names(node.children, node.deck_name)


def _assign_local_indices(nodes: List[ChapterNode], prefix: str = "") -> None:
    """Assign hierarchical indices like 1, 1.1, 1.1.1."""
    for i, node in enumerate(nodes):
        idx = str(i + 1)
        if prefix:
            node.local_index = f"{prefix}.{idx}"
        else:
            node.local_index = idx

        if node.children:
            _assign_local_indices(node.children, node.local_index)


# ─────────────────────────────────────────────
# Stage 6: Card Generation
# ─────────────────────────────────────────────

def _generate_text_cards(
    blocks: List[TextBlockInfo],
    scores: List[HeadingScore],
    chapter_map: Dict[int, str],
) -> List[TextCard]:
    """
    Generate text-based Anki cards from headings and their content.
    Each heading becomes a card with content below as the back.
    """
    cards: List[TextCard] = []

    # Find heading indices
    heading_indices = [i for i, hs in enumerate(scores) if hs.is_heading]

    for h_idx, block_idx in enumerate(heading_indices):
        heading_block = blocks[block_idx]
        heading_score = scores[block_idx]

        # Collect content blocks until next heading
        next_heading_idx = heading_indices[h_idx + 1] if h_idx + 1 < len(heading_indices) else len(blocks)
        content_blocks = blocks[block_idx + 1:next_heading_idx]

        # Skip headings with no content
        if not content_blocks:
            continue

        # Build front (heading text)
        front = heading_block.text.strip()[:_MAX_FRONT_CHARS]

        # Build back (content text)
        content_parts = [b.text.strip() for b in content_blocks if b.text.strip()]
        back = " ".join(content_parts)[:_MAX_BACK_CHARS]

        if not back or len(back) < 20:
            continue

        chapter = chapter_map.get(heading_block.page_number, "")
        section = heading_block.text.strip()[:100]

        cards.append(TextCard(
            front=front,
            back=back,
            chapter=chapter,
            section=section,
            heading_path=section,
            page_number=heading_block.page_number,
            semantic_type=heading_score.heading_type.value,
            confidence=heading_score.score,
            tags=[chapter.replace(" ", "_")] if chapter else [],
        ))

    return cards


def _generate_image_cards(
    all_figures: Dict[int, List[FigureRegion]],
    chapter_map: Dict[int, str],
) -> List[ImageCard]:
    """
    Generate image-based Anki cards from detected figures.
    Front: image + minimal label. Back: caption + context.
    """
    cards: List[ImageCard] = []

    for page_num, figures in sorted(all_figures.items()):
        for figure in figures:
            # Front: figure type + number if available
            front_label = figure.caption.split('.')[0] if figure.caption else f"[{figure.figure_type.value}]"
            front_label = front_label[:_MAX_FRONT_CHARS]

            # Back: full caption + context
            back_parts = []
            if figure.caption:
                back_parts.append(figure.caption)
            if figure.semantic_context:
                back_parts.append(figure.semantic_context)
            back_caption = " | ".join(back_parts)[:_MAX_BACK_CHARS]

            chapter = chapter_map.get(page_num, figure.chapter)

            cards.append(ImageCard(
                image_page=page_num,
                image_region=(figure.x_start, figure.y_start, figure.width, figure.height),
                front_label=front_label,
                back_caption=back_caption,
                back_context=figure.nearest_heading,
                chapter=chapter,
                nearest_heading=figure.nearest_heading,
                figure_type=figure.figure_type.value,
                tags=[chapter.replace(" ", "_")] if chapter else [],
            ))

    return cards


# ─────────────────────────────────────────────
# Stage 7: Deck Balancing
# ─────────────────────────────────────────────

def _build_decks(
    text_cards: List[TextCard],
    image_cards: List[ImageCard],
    chapter_nodes: List[ChapterNode],
    book_title: str = "Textbook",
) -> List[DeckSpec]:
    """
    Build balanced Anki decks with:
      - Main deck per chapter (text cards)
      - Image subdeck per chapter (Chapter X::Images)
      - Auto-split if chapter too large
    """
    decks: List[DeckSpec] = []

    # Group cards by chapter
    text_by_chapter: Dict[str, List[TextCard]] = defaultdict(list)
    image_by_chapter: Dict[str, List[ImageCard]] = defaultdict(list)

    for card in text_cards:
        chapter = card.chapter or "Uncategorized"
        text_by_chapter[chapter].append(card)

    for card in image_cards:
        chapter = card.chapter or "Uncategorized"
        image_by_chapter[chapter].append(card)

    all_chapters = sorted(set(list(text_by_chapter.keys()) + list(image_by_chapter.keys())))

    for chapter in all_chapters:
        chapter_text = text_by_chapter.get(chapter, [])
        chapter_images = image_by_chapter.get(chapter, [])

        deck_prefix = f"{book_title}::{chapter}" if book_title else chapter

        # Main text deck
        if chapter_text:
            if len(chapter_text) <= _MAX_CARDS_PER_DECK:
                decks.append(DeckSpec(
                    name=deck_prefix,
                    text_cards=chapter_text,
                    parent=book_title,
                ))
            else:
                # Split by section
                by_section: Dict[str, List[TextCard]] = defaultdict(list)
                for card in chapter_text:
                    section = card.section or "General"
                    by_section[section].append(card)

                for section, section_cards in by_section.items():
                    section_name = f"{deck_prefix}::{section}"
                    decks.append(DeckSpec(
                        name=section_name,
                        text_cards=section_cards,
                        parent=deck_prefix,
                    ))

        # Image subdeck
        if chapter_images:
            image_deck_name = f"{deck_prefix}::Images"
            decks.append(DeckSpec(
                name=image_deck_name,
                image_cards=chapter_images,
                parent=deck_prefix,
            ))

    return decks


# ─────────────────────────────────────────────
# Build chapter page map
# ─────────────────────────────────────────────

def _build_chapter_map(
    chapter_nodes: List[ChapterNode],
    total_pages: int,
) -> Dict[int, str]:
    """
    Map each page number to the chapter it belongs to.
    Returns {page_number: chapter_title}.
    """
    page_map: Dict[int, str] = {}

    def _assign_pages(nodes: List[ChapterNode]) -> None:
        for node in nodes:
            end_page = node.end_page or node.page_number + 1
            for page in range(node.page_number, min(end_page + 1, total_pages + 1)):
                # Deepest (most specific) wins
                if node.level == 0 or page not in page_map:
                    page_map[page] = node.title
            if node.children:
                _assign_pages(node.children)

    _assign_pages(chapter_nodes)
    return page_map


def _build_heading_map(
    blocks: List[TextBlockInfo],
    scores: List[HeadingScore],
) -> Dict[int, List[Tuple[str, float]]]:
    """
    Build heading map: {page_number: [(title, y_position), ...]}.
    """
    heading_map: Dict[int, List[Tuple[str, float]]] = defaultdict(list)
    for block, hs in zip(blocks, scores):
        if hs.is_heading:
            heading_map[block.page_number].append(
                (block.text.strip(), block.y_top)
            )
    return dict(heading_map)


# ─────────────────────────────────────────────
# Full Pipeline
# ─────────────────────────────────────────────

class TextbookPipeline:
    """
    Complete textbook-to-Anki pipeline.

    Usage:
        pipeline = TextbookPipeline()
        result = pipeline.process(Path("textbook.pdf"), book_title="OS Concepts")
    """

    def __init__(self):
        self._logger = logging.getLogger(__name__)

    def process(
        self,
        pdf_path: Path,
        book_title: str = "Textbook",
        start_page: int = 1,
        end_page: Optional[int] = None,
        heading_threshold: float = _HEADING_THRESHOLD,
        use_pixel_validation: bool = True,
        use_drawing_detection: bool = True,
    ) -> PipelineResult:
        """
        Run the full 7-stage pipeline.

        Args:
            pdf_path: Path to the PDF file.
            book_title: Title for the root deck.
            start_page: First page to process (1-indexed).
            end_page: Last page to process (inclusive).
            heading_threshold: Minimum heading score (default 0.35).
            use_pixel_validation: Enable pixel-level figure validation.
            use_drawing_detection: Enable vector drawing detection.

        Returns:
            PipelineResult with chapters, figures, decks, and statistics.
        """
        self._logger.info("Starting textbook pipeline for '%s'", pdf_path.name)

        with fitz.open(pdf_path) as doc:
            total_pages = doc.page_count
            ep = min(end_page or total_pages, total_pages)

            body_font_size = detect_body_font_size(doc)
            if body_font_size <= 0:
                body_font_size = 10.0

            # ── Stage 1: Layout Segmentation ──
            self._logger.info("Stage 1: Layout segmentation")
            all_blocks_by_page = _extract_text_blocks(doc, start_page, ep)

            # Flatten for batch scoring
            flat_blocks: List[TextBlockInfo] = []
            for pn in sorted(all_blocks_by_page.keys()):
                flat_blocks.extend(all_blocks_by_page[pn])

            if not flat_blocks:
                self._logger.warning("No text blocks extracted from document")
                return PipelineResult(
                    chapters=[], figures={}, decks=[],
                    profile=DocumentProfile(),
                )

            # ── Build document profile ──
            profile = build_profile_from_blocks(flat_blocks)
            self._logger.info(
                "Document profile: body=%.1fpt, median_gap=%.4f, %d pages",
                profile.body_font_size, profile.median_line_gap, profile.total_pages,
            )

            # ── Stage 2: Heading Detection ──
            self._logger.info("Stage 2: Heading detection (multi-signal scoring)")
            heading_scores = score_headings_batch(flat_blocks, profile)

            total_headings = sum(1 for hs in heading_scores if hs.score >= heading_threshold)
            self._logger.info("Detected %d headings (threshold=%.2f)", total_headings, heading_threshold)

            # ── Stage 3: Figure Detection ──
            self._logger.info("Stage 3: Figure detection")
            all_figures: Dict[int, List[FigureRegion]] = {}
            for page_idx in range(start_page - 1, ep):
                page = doc[page_idx]
                page_number = page_idx + 1
                figures = detect_figures_on_page(
                    page, page_number, body_font_size,
                    use_pixel_validation=use_pixel_validation,
                    use_drawing_detection=use_drawing_detection,
                )
                if figures:
                    all_figures[page_number] = figures

            total_figures = sum(len(v) for v in all_figures.values())
            self._logger.info("Detected %d figures across %d pages", total_figures, len(all_figures))

            # ── Stage 4: Caption Association ──
            self._logger.info("Stage 4: Caption association")
            all_figures = associate_captions(
                # Pass page-level for the function
                figures=[f for figs in all_figures.values() for f in figs],
                text_blocks=flat_blocks,
                body_font_size=profile.body_font_size,
            )
            # Re-organize by page
            figures_by_page: Dict[int, List[FigureRegion]] = defaultdict(list)
            if isinstance(all_figures, list):
                for fig in all_figures:
                    figures_by_page[fig.page_number].append(fig)
                all_figures = dict(figures_by_page)

        # ── Stage 5: Chapter Hierarchy Inference ──
        self._logger.info("Stage 5: Chapter hierarchy inference")
        chapter_nodes = _build_chapter_hierarchy(flat_blocks, heading_scores)
        chapter_map = _build_chapter_map(chapter_nodes, ep)
        heading_map = _build_heading_map(flat_blocks, heading_scores)

        # Enrich figures with context
        all_blocks_by_page_info = defaultdict(list)
        for b in flat_blocks:
            all_blocks_by_page_info[b.page_number].append(b)
        all_figures = associate_context(
            all_figures, dict(all_blocks_by_page_info),
            heading_map, chapter_map,
        )

        # ── Stage 6: Card Generation ──
        self._logger.info("Stage 6: Card generation")
        text_cards = _generate_text_cards(flat_blocks, heading_scores, chapter_map)
        image_cards = _generate_image_cards(all_figures, chapter_map)

        self._logger.info(
            "Generated %d text cards, %d image cards",
            len(text_cards), len(image_cards),
        )

        # ── Stage 7: Deck Balancing ──
        self._logger.info("Stage 7: Deck balancing")
        decks = _build_decks(text_cards, image_cards, chapter_nodes, book_title)
        self._logger.info("Built %d decks", len(decks))

        return PipelineResult(
            chapters=chapter_nodes,
            figures=all_figures,
            decks=decks,
            profile=profile,
            total_headings=total_headings,
            total_figures=total_figures,
            total_text_cards=len(text_cards),
            total_image_cards=len(image_cards),
        )

    def process_headings_only(
        self,
        pdf_path: Path,
        start_page: int = 1,
        end_page: Optional[int] = None,
        heading_threshold: float = _HEADING_THRESHOLD,
    ) -> Tuple[List[TextBlockInfo], List[HeadingScore], DocumentProfile]:
        """
        Run stages 1-2 only (layout + heading detection).
        Useful for heading-only workflows.
        """
        with fitz.open(pdf_path) as doc:
            ep = min(end_page or doc.page_count, doc.page_count)
            all_blocks = _extract_text_blocks(doc, start_page, ep)

        flat_blocks = []
        for pn in sorted(all_blocks.keys()):
            flat_blocks.extend(all_blocks[pn])

        if not flat_blocks:
            return [], [], DocumentProfile()

        profile = build_profile_from_blocks(flat_blocks)
        scores = score_headings_batch(flat_blocks, profile)

        return flat_blocks, scores, profile

    def process_figures_only(
        self,
        pdf_path: Path,
        start_page: int = 1,
        end_page: Optional[int] = None,
    ) -> Dict[int, List[FigureRegion]]:
        """
        Run stages 1, 3-4 only (layout + figure detection + captions).
        """
        with fitz.open(pdf_path) as doc:
            ep = min(end_page or doc.page_count, doc.page_count)
            body_font_size = detect_body_font_size(doc)

            all_blocks = _extract_text_blocks(doc, start_page, ep)
            flat_blocks = []
            for pn in sorted(all_blocks.keys()):
                flat_blocks.extend(all_blocks[pn])

            all_figures: Dict[int, List[FigureRegion]] = {}
            for page_idx in range(start_page - 1, ep):
                page = doc[page_idx]
                page_number = page_idx + 1
                figures = detect_figures_on_page(page, page_number, body_font_size)
                if figures:
                    all_figures[page_number] = figures

        # Caption association
        all_flat_figs = [f for figs in all_figures.values() for f in figs]
        associated = associate_captions(all_flat_figs, flat_blocks, body_font_size)

        result: Dict[int, List[FigureRegion]] = defaultdict(list)
        if isinstance(associated, list):
            for fig in associated:
                result[fig.page_number].append(fig)
        return dict(result)
