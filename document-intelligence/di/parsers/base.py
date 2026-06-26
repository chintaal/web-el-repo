"""Internal parser contract — every adapter implements :class:`ParserBase`."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, Protocol

from di.schemas.common import Bbox


class BlockKind(str, Enum):
    """Coarse block classification, parser-agnostic."""

    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    CAPTION = "caption"
    IMAGE = "image"
    TABLE = "table"
    FORMULA = "formula"
    FOOTNOTE = "footnote"
    HEADER = "header"
    FOOTER = "footer"
    OTHER = "other"


@dataclass
class RawBlock:
    """Normalized block emitted by every parser before fusion.

    Coordinates are normalized to the page (0–1). ``raw_level`` keeps the
    parser's own heading level when available so heading fusion can use it as
    a secondary signal — but the externally exported ``Heading.level`` is
    re-derived after fusion.
    """

    page: int
    bbox: Bbox
    text: str
    kind: BlockKind
    source: str
    raw_level: Optional[int] = None
    font_size: Optional[float] = None
    is_bold: bool = False
    confidence: float = 0.5
    extra: dict = field(default_factory=dict)


@dataclass
class ParserResult:
    """What every parser hands back to the orchestrator."""

    parser: str
    blocks: list[RawBlock] = field(default_factory=list)
    elapsed_ms: float = 0.0
    error: Optional[str] = None


class ParserBase(Protocol):
    """Structural contract for parser adapters.

    Implementations live under ``di/parsers/<engine>/`` and are picked up by
    :mod:`di.parsers.registry`.
    """

    name: str
    version: str

    def is_available(self) -> bool: ...

    def parse(self, pdf_path: Path) -> ParserResult: ...
