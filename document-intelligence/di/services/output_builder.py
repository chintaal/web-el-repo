"""Translate internal analyzer state into the public ``AnalyzeResponse``.

This is the *only* place internal types touch public Pydantic models — keeping
the wire boundary in one file makes schema evolution painless.
"""

from __future__ import annotations

from typing import Optional

from di.confidence.scorer import aggregate_confidence
from di.parsers.registry import parser_engine_infos
from di.schemas.analyze import AnalyzeOptions, AnalyzeResponse
from di.schemas.chapter_cuts import ChapterCut
from di.schemas.document import DocumentMeta
from di.schemas.figures import Figure
from di.schemas.headings import Heading
from di.schemas.topic_tree import TopicNode


def build_response(
    *,
    document: DocumentMeta,
    headings: list[Heading],
    figures: list[Figure],
    topic_tree: list[TopicNode],
    chapter_cuts: list[ChapterCut],
    options: AnalyzeOptions,
    per_engine_headings: Optional[dict[str, list[Heading]]] = None,
    per_engine_topic_trees: Optional[dict[str, list[TopicNode]]] = None,
    per_engine_blocks: Optional[dict[str, list[dict]]] = None,
) -> AnalyzeResponse:
    confidence = aggregate_confidence(
        headings=headings,
        figures=figures,
        topic_tree=topic_tree,
        chapter_cuts=chapter_cuts,
    )
    return AnalyzeResponse(
        document=document,
        headings=headings,
        figures=figures,
        tables=[],  # populated when fusion grows table support
        topic_tree=topic_tree if options.build_topic_tree else [],
        chapter_cuts=chapter_cuts if options.detect_chapter_cuts else [],
        confidence=confidence,
        engines=parser_engine_infos(),
        per_engine_headings=per_engine_headings if options.include_per_engine_headings else None,
        per_engine_topic_trees=per_engine_topic_trees if options.include_per_engine_headings else None,
        per_engine_blocks=per_engine_blocks if options.include_per_engine_headings else None,
    )
