"""Aggregate per-extraction-class confidence into a document-level report.

Per-block confidences are computed inside each fusion module — this module
just does the (weighted) averaging needed for the public report.
"""

from __future__ import annotations

from di.schemas.chapter_cuts import ChapterCut
from di.schemas.common import ConfidenceReport
from di.schemas.figures import Figure
from di.schemas.headings import Heading
from di.schemas.topic_tree import TopicNode


def aggregate_confidence(
    *,
    headings: list[Heading],
    figures: list[Figure],
    topic_tree: list[TopicNode],
    chapter_cuts: list[ChapterCut],
) -> ConfidenceReport:
    h = _avg(h.confidence for h in headings)
    f = _avg(g.confidence for g in figures)
    t = _avg(_walk_confidences(topic_tree))
    c = _avg(c.confidence for c in chapter_cuts)
    overall_components = [v for v in (h, f, t, c) if v > 0]
    overall = sum(overall_components) / len(overall_components) if overall_components else 0.0
    return ConfidenceReport(
        overall=overall,
        headings=h,
        figures=f,
        topic_tree=t,
        chapter_cuts=c,
    )


def _avg(values) -> float:
    vs = list(values)
    return sum(vs) / len(vs) if vs else 0.0


def _walk_confidences(tree):
    for node in tree:
        yield node.confidence
        yield from _walk_confidences(node.children)
