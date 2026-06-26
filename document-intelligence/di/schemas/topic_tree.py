"""Recursive topic tree wire schema."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from di.schemas.common import Span


class TopicNode(BaseModel):
    """A node in the document's topic tree.

    `id` follows the detected numbering (e.g. "1.2.3") when available, or a
    stable synthetic id when the heading is unnumbered. The tree is rooted
    in the conventional ``[(level=0)]`` parts of the document; chapters live
    at level 1 and so on.
    """

    id: str
    title: str
    numbering: Optional[str] = None
    level: int = Field(..., ge=0, le=8)
    span_start: Span
    span_end: Optional[Span] = None
    children: list["TopicNode"] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    heading_id: Optional[str] = Field(
        None, description="Back-reference to the Heading.id this node was built from."
    )


TopicNode.model_rebuild()
