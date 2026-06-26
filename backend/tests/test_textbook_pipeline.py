"""
Tests for textbook_pipeline — 7-stage orchestrator.

Covers:
  - Stage 1: Layout segmentation (text block extraction)
  - Stage 5: Chapter hierarchy inference (tree building)
  - Stage 6: Card generation (text + image cards)
  - Stage 7: Deck balancing
  - Full pipeline integration on synthetic PDFs
  - Partial pipelines (headings-only, figures-only)
  - Edge cases (empty PDF, single page)
"""

import pytest
import fitz

from app.modules.tb.services.heading_detector import (
    DocumentProfile,
    HeadingScore,
    HeadingType,
    TextBlockInfo,
    build_profile_from_blocks,
    score_headings_batch,
)
from app.modules.tb.services.figure_detector import FigureRegion, FigureType
from app.modules.tb.services.textbook_pipeline import (
    ChapterNode,
    DeckSpec,
    ImageCard,
    PipelineResult,
    TextCard,
    TextbookPipeline,
    _build_chapter_hierarchy,
    _build_chapter_map,
    _build_decks,
    _build_heading_map,
    _extract_text_blocks,
    _generate_image_cards,
    _generate_text_cards,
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
) -> TextBlockInfo:
    return TextBlockInfo(
        text=text, page_number=page,
        y_top=y_top, y_bottom=y_bottom,
        x_left=x_left, x_right=x_right,
        font_size=font_size, is_bold=is_bold,
        font_name="helv",
    )


def _hs(score: float, level: int = 1, heading_type=HeadingType.NUMBERED) -> HeadingScore:
    return HeadingScore(
        score=score, level=level,
        heading_type=heading_type,
        signals={},
    )


_DEFAULT_PROFILE = DocumentProfile(
    body_font_size=11.0,
    body_font_name="helv",
    body_color=0,
    median_line_gap=0.012,
    median_line_width=0.70,
    total_pages=10,
)


def _build_textbook_pdf(tmp_path, name="textbook.pdf"):
    """Build a realistic multi-page textbook PDF."""
    path = tmp_path / name
    doc = fitz.open()

    # Page 1 — Chapter heading + two sections
    p1 = doc.new_page(width=612, height=792)
    p1.insert_text((72, 80), "Chapter 1", fontsize=22, fontname="hebo")
    p1.insert_text((72, 130), "1.1 Introduction", fontsize=16, fontname="hebo")
    p1.insert_text((72, 160), "This chapter introduces the key concepts.", fontsize=11, fontname="helv")
    p1.insert_text((72, 180), "We cover theory and practice.", fontsize=11, fontname="helv")
    p1.insert_text((72, 260), "1.2 Background", fontsize=16, fontname="hebo")
    p1.insert_text((72, 290), "Background information is provided here for context.", fontsize=11, fontname="helv")

    # Page 2 — More sections
    p2 = doc.new_page(width=612, height=792)
    p2.insert_text((72, 80), "1.3 Methods", fontsize=16, fontname="hebo")
    p2.insert_text((72, 110), "We used several analytical methods for our study.", fontsize=11, fontname="helv")
    p2.insert_text((72, 200), "1.3.1 Data Collection", fontsize=14, fontname="hebo")
    p2.insert_text((72, 230), "Data was collected from multiple sources over two years.", fontsize=11, fontname="helv")
    p2.insert_text((72, 350), "1.4 Results", fontsize=16, fontname="hebo")
    p2.insert_text((72, 380), "The results show a significant improvement across all metrics.", fontsize=11, fontname="helv")

    doc.save(path)
    doc.close()
    return path


# ═══════════════════════════════════════════════
# Stage 1: Layout segmentation
# ═══════════════════════════════════════════════

class TestExtractTextBlocks:
    def test_extracts_from_synthetic_pdf(self, tmp_path):
        path = _build_textbook_pdf(tmp_path)
        doc = fitz.open(path)
        blocks = _extract_text_blocks(doc, start_page=1)
        doc.close()

        assert 1 in blocks
        assert 2 in blocks
        assert len(blocks[1]) >= 4
        assert all(isinstance(b, TextBlockInfo) for b in blocks[1])

    def test_page_range(self, tmp_path):
        path = _build_textbook_pdf(tmp_path)
        doc = fitz.open(path)
        blocks = _extract_text_blocks(doc, start_page=2, end_page=2)
        doc.close()

        assert 2 in blocks
        assert 1 not in blocks

    def test_font_metadata_captured(self, tmp_path):
        path = _build_textbook_pdf(tmp_path)
        doc = fitz.open(path)
        blocks = _extract_text_blocks(doc, start_page=1)
        doc.close()

        # First block should be "Chapter 1" with large font
        first_block = blocks[1][0]
        assert first_block.font_size >= 18
        assert first_block.is_bold

    def test_empty_pdf(self, tmp_path):
        path = tmp_path / "empty.pdf"
        doc = fitz.open()
        doc.new_page(width=612, height=792)  # blank page
        doc.save(path)
        doc.close()

        doc = fitz.open(path)
        blocks = _extract_text_blocks(doc, start_page=1)
        doc.close()
        assert len(blocks) == 0


# ═══════════════════════════════════════════════
# Stage 5: Chapter hierarchy
# ═══════════════════════════════════════════════

class TestBuildChapterHierarchy:
    def test_flat_sections(self):
        blocks = [
            _block("1.1 Section A", page=1, y_top=0.10, font_size=16.0, is_bold=True),
            _block("body", page=1, y_top=0.20, font_size=11.0),
            _block("1.2 Section B", page=1, y_top=0.40, font_size=16.0, is_bold=True),
        ]
        scores = [
            _hs(0.80, level=1),
            _hs(0.10, level=2),
            _hs(0.80, level=1),
        ]
        tree = _build_chapter_hierarchy(blocks, scores)
        assert len(tree) == 2
        assert tree[0].title == "1.1 Section A"
        assert tree[1].title == "1.2 Section B"

    def test_nested_hierarchy(self):
        blocks = [
            _block("Chapter 1", page=1, y_top=0.10, font_size=22.0, is_bold=True),
            _block("1.1 Intro", page=1, y_top=0.20, font_size=16.0, is_bold=True),
            _block("1.1.1 Detail", page=1, y_top=0.30, font_size=14.0, is_bold=True),
        ]
        scores = [
            _hs(0.95, level=0, heading_type=HeadingType.CHAPTER),
            _hs(0.80, level=1),
            _hs(0.70, level=2),
        ]
        tree = _build_chapter_hierarchy(blocks, scores)
        assert len(tree) == 1  # single root
        assert tree[0].title == "Chapter 1"
        assert len(tree[0].children) == 1
        assert tree[0].children[0].title == "1.1 Intro"
        assert len(tree[0].children[0].children) == 1

    def test_deck_names_assigned(self):
        blocks = [
            _block("Chapter 1", page=1, font_size=22.0, is_bold=True),
            _block("1.1 Section", page=1, y_top=0.20, font_size=16.0, is_bold=True),
        ]
        scores = [
            _hs(0.95, level=0, heading_type=HeadingType.CHAPTER),
            _hs(0.80, level=1),
        ]
        tree = _build_chapter_hierarchy(blocks, scores)
        assert tree[0].deck_name == "Chapter 1"
        assert tree[0].children[0].deck_name == "Chapter 1::1.1 Section"

    def test_no_headings(self):
        blocks = [_block("body text", font_size=11.0)]
        scores = [_hs(0.10)]
        tree = _build_chapter_hierarchy(blocks, scores)
        assert tree == []

    def test_local_indices_assigned(self):
        blocks = [
            _block("A", page=1, font_size=16.0, is_bold=True),
            _block("B", page=1, y_top=0.30, font_size=16.0, is_bold=True),
        ]
        scores = [_hs(0.80, level=1), _hs(0.80, level=1)]
        tree = _build_chapter_hierarchy(blocks, scores)
        assert tree[0].local_index == "1"
        assert tree[1].local_index == "2"


# ═══════════════════════════════════════════════
# Chapter map
# ═══════════════════════════════════════════════

class TestBuildChapterMap:
    def test_pages_mapped(self):
        nodes = [
            ChapterNode(title="Ch 1", level=0, page_number=1, y_position=0.1,
                         confidence=0.9, heading_type="chapter", end_page=3),
            ChapterNode(title="Ch 2", level=0, page_number=4, y_position=0.1,
                         confidence=0.9, heading_type="chapter", end_page=6),
        ]
        cmap = _build_chapter_map(nodes, total_pages=6)
        assert cmap[1] == "Ch 1"
        assert cmap[2] == "Ch 1"
        assert cmap[4] == "Ch 2"


# ═══════════════════════════════════════════════
# Heading map
# ═══════════════════════════════════════════════

class TestBuildHeadingMap:
    def test_headings_mapped(self):
        blocks = [
            _block("1.1 Intro", page=1, y_top=0.10),
            _block("body", page=1, y_top=0.20),
            _block("1.2 Methods", page=2, y_top=0.10),
        ]
        scores = [_hs(0.80), _hs(0.10), _hs(0.80)]
        hmap = _build_heading_map(blocks, scores)
        assert 1 in hmap
        assert hmap[1][0][0] == "1.1 Intro"
        assert 2 in hmap


# ═══════════════════════════════════════════════
# Stage 6: Text card generation
# ═══════════════════════════════════════════════

class TestGenerateTextCards:
    def test_cards_from_headings(self):
        blocks = [
            _block("1.1 Introduction", page=1, y_top=0.10, font_size=16.0, is_bold=True),
            _block("This is introductory content about the topic area.", page=1, y_top=0.20, font_size=11.0),
            _block("More detail about this topic follows here naturally.", page=1, y_top=0.25, font_size=11.0),
            _block("1.2 Background", page=1, y_top=0.40, font_size=16.0, is_bold=True),
            _block("Background information about the study context here.", page=1, y_top=0.50, font_size=11.0),
        ]
        scores = [_hs(0.80), _hs(0.10), _hs(0.10), _hs(0.80), _hs(0.10)]
        chapter_map = {1: "Chapter 1"}
        cards = _generate_text_cards(blocks, scores, chapter_map)
        assert len(cards) == 2
        assert cards[0].front == "1.1 Introduction"
        assert "introductory content" in cards[0].back
        assert cards[0].chapter == "Chapter 1"

    def test_heading_without_content_skipped(self):
        blocks = [
            _block("1.1 Empty section", page=1, font_size=16.0, is_bold=True),
            _block("1.2 Next section", page=1, y_top=0.20, font_size=16.0, is_bold=True),
            _block("Content for next section that is long enough to pass.", page=1, y_top=0.30, font_size=11.0),
        ]
        scores = [_hs(0.80), _hs(0.80), _hs(0.10)]
        cards = _generate_text_cards(blocks, scores, {})
        # 1.1 has no content (immediately followed by 1.2)
        assert len(cards) == 1
        assert cards[0].front == "1.2 Next section"


# ═══════════════════════════════════════════════
# Stage 6: Image card generation
# ═══════════════════════════════════════════════

class TestGenerateImageCards:
    def test_cards_from_figures(self):
        figs = {
            1: [FigureRegion(
                page_number=1, y_start=0.3, y_end=0.6,
                x_start=0.1, x_end=0.9,
                figure_type=FigureType.IMAGE, confidence=0.85,
                caption="Figure 1. Test figure.", nearest_heading="1.1 Methods",
                chapter="Chapter 1",
            )],
        }
        chapter_map = {1: "Chapter 1"}
        cards = _generate_image_cards(figs, chapter_map)
        assert len(cards) == 1
        assert "Figure 1" in cards[0].front_label
        assert cards[0].chapter == "Chapter 1"
        assert cards[0].image_page == 1


# ═══════════════════════════════════════════════
# Stage 7: Deck balancing
# ═══════════════════════════════════════════════

class TestBuildDecks:
    def test_simple_chapter_deck(self):
        text_cards = [
            TextCard(front="Q1", back="A1", chapter="Ch1", section="1.1",
                     heading_path="1.1", page_number=1),
        ]
        image_cards = [
            ImageCard(image_page=1, image_region=(0.1, 0.3, 0.8, 0.3),
                      front_label="Fig 1", back_caption="Caption",
                      back_context="Context", chapter="Ch1",
                      nearest_heading="1.1", figure_type="image"),
        ]
        decks = _build_decks(text_cards, image_cards, [], "TestBook")
        assert any("TestBook::Ch1" in d.name for d in decks)
        assert any("Images" in d.name for d in decks)

    def test_empty_cards_empty_decks(self):
        decks = _build_decks([], [], [], "TestBook")
        assert decks == []


# ═══════════════════════════════════════════════
# Full pipeline integration
# ═══════════════════════════════════════════════

class TestTextbookPipelineFull:
    def test_process_synthetic_textbook(self, tmp_path):
        path = _build_textbook_pdf(tmp_path)
        pipeline = TextbookPipeline()
        result = pipeline.process(
            path, book_title="TestBook",
            use_pixel_validation=False,
            use_drawing_detection=False,
        )
        assert isinstance(result, PipelineResult)
        assert result.total_headings >= 3
        assert len(result.chapters) >= 1
        assert len(result.decks) >= 1
        assert result.profile.body_font_size > 0

    def test_process_headings_only(self, tmp_path):
        path = _build_textbook_pdf(tmp_path)
        pipeline = TextbookPipeline()
        blocks, scores, profile = pipeline.process_headings_only(path)
        assert len(blocks) > 0
        assert len(scores) == len(blocks)
        heading_count = sum(1 for hs in scores if hs.is_heading)
        assert heading_count >= 3

    def test_process_figures_only(self, tmp_path):
        path = _build_textbook_pdf(tmp_path)
        pipeline = TextbookPipeline()
        figures = pipeline.process_figures_only(path)
        # Text-only PDF → no figures expected
        assert isinstance(figures, dict)

    def test_empty_pdf(self, tmp_path):
        path = tmp_path / "empty.pdf"
        doc = fitz.open()
        doc.new_page(width=612, height=792)
        doc.save(path)
        doc.close()

        pipeline = TextbookPipeline()
        result = pipeline.process(path, book_title="Empty")
        assert result.total_headings == 0
        assert result.total_text_cards == 0
        assert len(result.decks) == 0

    def test_single_page_pdf(self, tmp_path):
        path = tmp_path / "single.pdf"
        doc = fitz.open()
        p = doc.new_page(width=612, height=792)
        p.insert_text((72, 80), "1.1 Overview", fontsize=16, fontname="hebo")
        p.insert_text((72, 120), "This section provides a comprehensive overview of the whole topic.", fontsize=11, fontname="helv")
        doc.save(path)
        doc.close()

        pipeline = TextbookPipeline()
        result = pipeline.process(path, book_title="Single")
        assert result.total_headings >= 1


# ═══════════════════════════════════════════════
# Data model tests
# ═══════════════════════════════════════════════

class TestDataModels:
    def test_chapter_node_full_path(self):
        node = ChapterNode(
            title="1.1 Intro", level=1, page_number=1,
            y_position=0.1, confidence=0.8,
            heading_type="numbered", deck_name="Book::Ch1::1.1 Intro",
        )
        assert node.full_path == "Book::Ch1::1.1 Intro"

    def test_deck_spec_total_cards(self):
        deck = DeckSpec(
            name="TestDeck",
            text_cards=[TextCard(front="Q", back="A", chapter="",
                                 section="", heading_path="", page_number=1)],
            image_cards=[ImageCard(image_page=1, image_region=(0, 0, 1, 1),
                                   front_label="", back_caption="",
                                   back_context="", chapter="",
                                   nearest_heading="", figure_type="image")],
        )
        assert deck.total_cards == 2

    def test_heading_score_properties(self):
        hs = HeadingScore(score=0.70, level=1, heading_type=HeadingType.NUMBERED)
        assert hs.is_heading
        assert hs.is_confident

        hs2 = HeadingScore(score=0.20, level=2, heading_type=HeadingType.UNKNOWN)
        assert not hs2.is_heading
        assert not hs2.is_confident
