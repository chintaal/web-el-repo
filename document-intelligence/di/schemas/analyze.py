"""Top-level analyze request / response schemas."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from di.schemas.chapter_cuts import ChapterCut
from di.schemas.common import ConfidenceReport
from di.schemas.document import DocumentMeta, EngineInfo
from di.schemas.figures import Figure, Table
from di.schemas.headings import Heading
from di.schemas.topic_tree import TopicNode


class AnalyzeOptions(BaseModel):
    """Knobs the caller can flip per-request without changing service config."""

    parsers: Optional[list[str]] = Field(
        None,
        description="Restrict to a subset of parser names (e.g. ['docling']). Default: all available.",
    )
    enable_ocr_fallback: bool = True
    build_topic_tree: bool = True
    detect_figures: bool = True
    detect_chapter_cuts: bool = True

    # When true the response includes per-engine raw heading lists for debugging.
    include_per_engine_headings: bool = False


class AnalyzeResponse(BaseModel):
    """Full output of /analyze-document — the canonical shape."""

    document: DocumentMeta
    headings: list[Heading] = Field(default_factory=list)
    figures: list[Figure] = Field(default_factory=list)
    tables: list[Table] = Field(default_factory=list)
    topic_tree: list[TopicNode] = Field(default_factory=list)
    chapter_cuts: list[ChapterCut] = Field(default_factory=list)
    confidence: ConfidenceReport = Field(default_factory=ConfidenceReport)
    engines: list[EngineInfo] = Field(default_factory=list)

    # Optional debug payload — only populated when AnalyzeOptions.include_per_engine_headings.
    per_engine_headings: Optional[dict[str, list[Heading]]] = None
    # Topic trees built from each engine's headings independently (no fusion).
    # Only populated when include_per_engine_headings is True.
    per_engine_topic_trees: Optional[dict[str, list[TopicNode]]] = None
    # Raw blocks (all content, not just headings) produced by each parser before fusion.
    # Each entry is a list of serialized RawBlock dicts.
    # Only populated when include_per_engine_headings is True.
    per_engine_blocks: Optional[dict[str, list[dict]]] = None


class CompareEnginesResponse(BaseModel):
    """Side-by-side comparison of headings produced by each parser.

    No fusion is applied so callers can see exactly what each engine emits.
    """

    document: DocumentMeta
    engines: list[EngineInfo]
    headings_by_engine: dict[str, list[Heading]] = Field(default_factory=dict)
    figures_by_engine: dict[str, list[Figure]] = Field(default_factory=dict)
    agreement: dict[str, float] = Field(
        default_factory=dict,
        description="Pairwise heading-agreement ratio per engine pair (Jaccard on title+page).",
    )
