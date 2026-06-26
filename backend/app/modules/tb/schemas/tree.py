"""
Tree Schemas
============
Pydantic request/response models for the knowledge-tree cutter
(`tb/api/tree.py`). The tree is stored as a single JSONB document and edited
wholesale by the frontend, so these models are intentionally permissive
(`extra="allow"`) — they document the shape and validate the essentials
without rejecting forward-compatible additions.

Coordinate convention: all `bbox` values are normalized 0–1 as
``[x0, y0, x1, y1]`` relative to the page, matching the rest of the app
(see `models/cut.py`). `page_index` / `page_start` / `page_end` are 1-indexed.
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ContentBlock(BaseModel):
    """A leaf piece of content within a node (paragraph, figure, code, ...)."""
    model_config = ConfigDict(extra="allow")

    block_id: str
    role: str                       # paragraph | figure | code | list_item | ...
    text: str = ""
    page_index: int
    bbox: List[float] = Field(default_factory=list)
    order: int = 0
    testable: bool = False
    suggested_prompt: Optional[str] = None
    # figure-only (optional)
    caption: Optional[str] = None
    caption_number: Optional[str] = None
    figure_type: Optional[str] = None


class TreeNode(BaseModel):
    """A recursive node in the knowledge tree."""
    model_config = ConfigDict(extra="allow")

    node_id: str
    type: str = "section"           # book | part | chapter | section | subsection
    level: int
    title: str
    number: str = ""
    page_start: int = 0
    page_end: int = 0
    y_start: float = 0.0
    confidence: float = 0.0
    source: str = ""
    excluded: bool = False
    matter: str = "body"            # front | body | back
    content_blocks: List[ContentBlock] = Field(default_factory=list)
    children: List["TreeNode"] = Field(default_factory=list)


class KnowledgeTree(BaseModel):
    """The full parsed tree document persisted in `book_trees.tree_json`."""
    model_config = ConfigDict(extra="allow")

    book_id: Optional[int] = None
    title: str
    parser_version: str = "1.0"
    total_pages: int = 0
    status: str = "ready"           # ready | parsing | error
    error: Optional[str] = None
    detection_method: Optional[str] = None
    detection_confidence: Optional[float] = None
    node_count: int = 0
    block_count: int = 0
    figure_count: int = 0
    warnings: List[str] = Field(default_factory=list)
    version: Optional[int] = None
    updated_at: Optional[str] = None
    root: TreeNode


class TreeSaveRequest(BaseModel):
    """Body for PUT /tb/tree/{book_id} — save an edited tree."""
    tree: KnowledgeTree
    expected_version: Optional[int] = None


class HeadingExample(BaseModel):
    """A user-marked example heading for teach-by-example detection."""
    page: int                                   # 1-indexed
    bbox: List[float] = Field(default_factory=list)  # normalized [x0,y0,x1,y1]
    level: int = 0                              # 0=chapter .. 3=subsection


class AssistDetectRequest(BaseModel):
    examples: List[HeadingExample] = Field(default_factory=list)


class AiFrontsRequest(BaseModel):
    """Opt-in AI pretesting-front generation for selected (or all testable) blocks."""
    block_ids: Optional[List[str]] = None


class AiFrontsResponse(BaseModel):
    generated: int = 0
    fronts: dict = Field(default_factory=dict)  # {block_id: front_text}
    model: Optional[str] = None
    cost_usd: float = 0.0
    error: Optional[str] = None


class DeckPrefsRequest(BaseModel):
    """Deck-builder preferences (see tb/services/tree_cut_drafter.DeckPrefs)."""
    model_config = ConfigDict(extra="allow")

    # pretesting_region | figure | heading_qa
    card_types: List[str] = Field(default_factory=lambda: ["pretesting_region", "figure"])
    front_mode: str = "heuristic"     # heading | heuristic  (llm = Phase 3)
    subdeck_level: str = "chapter"    # flat | chapter | section | full
    deck_name: Optional[str] = None


class DeckSubdeckStat(BaseModel):
    name: str
    cards: int


class DeckPlan(BaseModel):
    """Projection of the cards/subdecks the current prefs would produce."""
    total_cards: int = 0
    by_type: dict = Field(default_factory=dict)
    subdecks: List[DeckSubdeckStat] = Field(default_factory=list)
    sample: Optional[dict] = None


class DraftCutsResponse(BaseModel):
    book_id: int
    created: int
    replaced: int = 0
    plan: Optional[DeckPlan] = None


# Resolve the forward reference in TreeNode.children.
TreeNode.model_rebuild()
KnowledgeTree.model_rebuild()
