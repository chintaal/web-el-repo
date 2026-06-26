"""Structure model shared across the smart extractor.

A :class:`StructNode` is a single structural unit (part, chapter, section,
subsection, …).  The whole textbook is represented as a *forest* of these —
usually a single tree rooted at the book, but front/back matter and multiple
parts can produce several roots.

Levels are *canonical* and numbering-driven, independent of how deeply the
source (PDF outline or Docling) happened to nest them:

    0  part / unit / book-division   ("PART ONE", "Part I", "Unit 2")
    1  chapter                       ("Chapter 4", top-level decimal "4")
    2  section                       ("4.1")
    3  subsection                    ("4.1.2")
    4+ deeper decimals               ("4.1.2.3" …)

``kind`` carries a coarse role so consumers can drop front/back matter without
re-deriving it from the title.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# Coarse structural roles.
KIND_PART = "part"
KIND_CHAPTER = "chapter"
KIND_SECTION = "section"
KIND_SUBSECTION = "subsection"
KIND_FRONTMATTER = "frontmatter"
KIND_BACKMATTER = "backmatter"
KIND_OTHER = "other"


@dataclass
class StructNode:
    """One node in the textbook's structural tree."""

    title: str
    level: int
    start_page: int                       # physical, 1-indexed
    end_page: Optional[int] = None        # physical, inclusive
    numbering: Optional[str] = None       # canonical token, e.g. "4.1.2"
    kind: str = KIND_OTHER
    confidence: float = 0.0
    source: str = ""                      # "outline" | "docling" | "outline+docling"
    children: list["StructNode"] = field(default_factory=list)

    @property
    def page_count(self) -> Optional[int]:
        if self.end_page is None:
            return None
        return max(0, self.end_page - self.start_page + 1)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "level": self.level,
            "kind": self.kind,
            "numbering": self.numbering,
            "start_page": self.start_page,
            "end_page": self.end_page,
            "page_count": self.page_count,
            "confidence": round(self.confidence, 3),
            "source": self.source,
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class StructureResult:
    """Top-level result of the smart extractor."""

    file_name: str
    page_count: int
    strategy: str                          # "outline" | "outline+docling" | "docling"
    confidence: float
    roots: list[StructNode] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def flatten(self) -> list[StructNode]:
        """Depth-first flatten in reading order."""
        out: list[StructNode] = []

        def walk(node: StructNode) -> None:
            out.append(node)
            for c in node.children:
                walk(c)

        for r in self.roots:
            walk(r)
        return out

    def counts_by_level(self) -> dict[int, int]:
        counts: dict[int, int] = {}
        for n in self.flatten():
            counts[n.level] = counts.get(n.level, 0) + 1
        return counts

    def to_dict(self) -> dict:
        return {
            "file_name": self.file_name,
            "page_count": self.page_count,
            "strategy": self.strategy,
            "confidence": round(self.confidence, 3),
            "counts_by_level": self.counts_by_level(),
            "notes": self.notes,
            "roots": [r.to_dict() for r in self.roots],
        }
