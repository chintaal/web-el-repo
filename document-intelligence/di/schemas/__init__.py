"""Public Pydantic wire schemas for the Document Intelligence service.

Anything exported from this package is part of the stable API contract.
Internal/raw types live next to the parsers and must not appear in responses.
"""

from di.schemas.analyze import AnalyzeOptions, AnalyzeResponse, CompareEnginesResponse
from di.schemas.chapter_cuts import ChapterCut
from di.schemas.common import Bbox, ConfidenceReport, Span
from di.schemas.document import DocumentMeta, EngineInfo
from di.schemas.figures import Figure, Table
from di.schemas.headings import Heading
from di.schemas.topic_tree import TopicNode

__all__ = [
    "AnalyzeOptions",
    "AnalyzeResponse",
    "Bbox",
    "ChapterCut",
    "CompareEnginesResponse",
    "ConfidenceReport",
    "DocumentMeta",
    "EngineInfo",
    "Figure",
    "Heading",
    "Span",
    "Table",
    "TopicNode",
]
