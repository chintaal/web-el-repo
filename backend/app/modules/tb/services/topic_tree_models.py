"""
Topic Tree — Data Models
========================
Pydantic models defining the recursive TopicNode tree structure produced
by the Neuro-Symbolic pipeline.

Hierarchy:
  Book (level 0)
    └─ Chapter / H1 (level 1)
         └─ Section / H2 (level 2)
              └─ Subsection / H3 (level 3)
                   └─ ContentBlock (leaf content — paragraphs, lists, formulas)
                        └─ FigureAttachment (resolved images)

This module is the **data contract** between:
  - classification_service  (produces tagged blocks)
  - tree_assembler          (builds the tree)
  - post_processor          (resolves figures, merges ALUs)
  - card_generator          (consumes the tree to generate Anki cards)
"""

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────
# Block-level tag enum (output of LLM classifier)
# ─────────────────────────────────────────────

class BlockTag(str, Enum):
    """BIO-style sequence tags assigned to each text block."""
    B_H1 = "B-H1"
    B_H2 = "B-H2"
    B_H3 = "B-H3"
    B_H4 = "B-H4"
    B_BODY = "B-BODY"
    I_BODY = "I-BODY"
    B_LIST = "B-LIST"
    I_LIST = "I-LIST"
    B_FORMULA = "B-FORMULA"
    I_FORMULA = "I-FORMULA"
    B_FIGURE_CAPTION = "B-FIGURE_CAPTION"
    I_FIGURE_CAPTION = "I-FIGURE_CAPTION"
    B_TABLE_CAPTION = "B-TABLE_CAPTION"
    B_EXAMPLE = "B-EXAMPLE"
    I_EXAMPLE = "I-EXAMPLE"
    B_DEFINITION = "B-DEFINITION"
    I_DEFINITION = "I-DEFINITION"
    B_THEOREM = "B-THEOREM"
    I_THEOREM = "I-THEOREM"
    B_PROOF = "B-PROOF"
    I_PROOF = "I-PROOF"
    HEADER = "HEADER"
    FOOTER = "FOOTER"
    PAGE_NUMBER = "PAGE_NUMBER"
    EXCLUDE = "EXCLUDE"


# ─────────────────────────────────────────────
# Content-level types for tree nodes
# ─────────────────────────────────────────────

class ContentType(str, Enum):
    """Semantic type of a ContentBlock within a TopicNode."""
    PARAGRAPH = "PARAGRAPH"
    LIST_ITEM = "LIST_ITEM"
    FORMULA = "FORMULA"
    FIGURE_ANCHOR = "FIGURE_ANCHOR"
    EXAMPLE = "EXAMPLE"
    DEFINITION = "DEFINITION"
    THEOREM = "THEOREM"
    PROOF = "PROOF"
    TABLE_CAPTION = "TABLE_CAPTION"
    FIGURE_CAPTION = "FIGURE_CAPTION"
    CODE = "CODE"


# ─────────────────────────────────────────────
# Tagged block (classifier output → tree assembler input)
# ─────────────────────────────────────────────

class TaggedBlock(BaseModel):
    """
    A text block enriched with its classification tag.
    Produced by the classification service, consumed by the tree assembler.
    """
    block_id: str
    text: str
    tag: BlockTag
    page_number: int
    y_top: float
    y_bottom: float
    x_left: float
    x_right: float
    font_size: float
    is_bold: bool
    confidence: float = 0.0


# ─────────────────────────────────────────────
# Figure attachment
# ─────────────────────────────────────────────

class FigureAttachment(BaseModel):
    """A resolved figure/image attached to a specific TopicNode."""
    figure_id: str
    page_number: int
    figure_type: str                    # image, diagram, chart, etc.
    y_start: float
    y_end: float
    x_start: float
    x_end: float
    caption: Optional[str] = None
    caption_number: Optional[str] = None  # e.g. "2.3"
    image_bytes: Optional[bytes] = None   # populated during export
    confidence: float = 0.0

    class Config:
        # Exclude binary image data from JSON serialization by default
        json_encoders = {bytes: lambda v: f"<{len(v)} bytes>" if v else None}


# ─────────────────────────────────────────────
# Content block (leaf data in the tree)
# ─────────────────────────────────────────────

class ContentBlock(BaseModel):
    """A piece of content (paragraph, list item, formula) within a TopicNode."""
    block_id: str
    text: str
    content_type: ContentType
    page_number: int
    bounding_box: List[float] = Field(
        default_factory=list,
        description="[x_left, y_top, x_right, y_bottom] normalised 0-1",
    )


# ─────────────────────────────────────────────
# Topic node (recursive tree node)
# ─────────────────────────────────────────────

class TopicNode(BaseModel):
    """
    Recursive node in the Topic Tree.

    Level 0 = Book root
    Level 1 = Chapter / H1
    Level 2 = Section / H2
    Level 3 = Subsection / H3
    Level 4+ = deeper headings (rare)
    """
    node_id: str
    level: int
    title: str
    page_number: int = 0
    content: List[ContentBlock] = Field(default_factory=list)
    children: List["TopicNode"] = Field(default_factory=list)
    figures: List[FigureAttachment] = Field(default_factory=list)

    @property
    def heading_path(self) -> str:
        """Flat representation: just this node's title."""
        return self.title

    def walk(self):
        """Depth-first iterator over this node and all descendants."""
        yield self
        for child in self.children:
            yield from child.walk()

    def total_content_blocks(self) -> int:
        return len(self.content) + sum(c.total_content_blocks() for c in self.children)

    def total_figures(self) -> int:
        return len(self.figures) + sum(c.total_figures() for c in self.children)

    def flat_text(self) -> str:
        """Concatenate all content text under this node (including children)."""
        parts = [cb.text for cb in self.content]
        for child in self.children:
            parts.append(child.flat_text())
        return "\n".join(parts)


# ─────────────────────────────────────────────
# Pipeline result wrapper
# ─────────────────────────────────────────────

class TopicTreeResult(BaseModel):
    """Full output of the neuro-symbolic pipeline."""
    root: TopicNode
    total_blocks_processed: int = 0
    total_headings_detected: int = 0
    total_figures_resolved: int = 0
    llm_calls: int = 0
    llm_total_tokens: int = 0
    llm_cost_usd: float = 0.0
    warnings: List[str] = Field(default_factory=list)
