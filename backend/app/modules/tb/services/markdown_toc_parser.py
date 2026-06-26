"""
Markdown TOC Parser
====================
Parses user-provided hierarchical markdown to define chapter structure.

Supported format:
  # Main Subject Title (level 0 — chapter)
  ## or ### Unit/Section (level 1 — section)
  * Topic bullet (level 2 — subsection/topic)

Example input:
  # 1. Entrepreneurship & Intellectual Property Rights
  ### Unit 1 – Introduction to Entrepreneurship
  * Definition and scope
  * Importance in engineering innovation

The parser produces TOCCandidate entries that can be mapped to page ranges
via fuzzy matching against the actual PDF content.
"""

import re
from typing import List, Optional
from app.modules.tb.services.chapter_detector import TOCCandidate, DetectionResult


class MarkdownTOCParser:
    """Parses hierarchical markdown into a flat list of TOC entries."""

    def parse_text(self, markdown_text: str) -> List[TOCCandidate]:
        """
        Parse markdown text into TOCCandidate entries.

        Hierarchy rules:
          # heading  → level 0 (chapter / main subject)
          ## heading → level 1 (section)
          ### heading → level 1 (section — treated same as ##)
          #### heading → level 2 (subsection)
          * bullet  → level 2 (topic / subsection item)
          - bullet  → level 2 (topic / subsection item)
          --- or blank lines → separators (ignored)
        """
        entries: List[TOCCandidate] = []
        order = 0

        for line in markdown_text.split('\n'):
            stripped = line.strip()
            if not stripped:
                continue

            # Skip horizontal rules
            if re.match(r'^-{3,}$', stripped):
                continue

            candidate = self._parse_line(stripped, order)
            if candidate:
                entries.append(candidate)
                order += 1

        return entries

    def parse_to_detection_result(
        self,
        markdown_text: str,
        book_total_pages: int = 0,
    ) -> DetectionResult:
        """
        Parse markdown and return a DetectionResult.
        Page numbers default to 0 (need resolution against the PDF).
        """
        entries = self.parse_text(markdown_text)

        if not entries:
            return DetectionResult()

        from collections import Counter
        level_stats = dict(Counter(e.level for e in entries))

        return DetectionResult(
            entries=entries,
            method="markdown",
            confidence=1.0,  # User-provided = authoritative
            level_stats=level_stats,
        )

    def _parse_line(self, line: str, order: int) -> Optional[TOCCandidate]:
        """Parse a single markdown line into a TOCCandidate."""
        # Heading: # Title, ## Title, ### Title, #### Title
        heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
        if heading_match:
            hashes = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            if not title:
                return None

            # Map heading levels:
            # # → level 0 (chapter)
            # ## → level 1 (section)
            # ### → level 1 (section — commonly used for units/sections)
            # #### → level 2 (subsection)
            # ##### → level 3 (topic)
            if hashes == 1:
                level = 0
            elif hashes <= 3:
                level = 1
            elif hashes == 4:
                level = 2
            else:
                level = 3

            return TOCCandidate(
                title=title,
                page_number=0,  # Needs resolution
                level=level,
                raw_level=hashes - 1,
                confidence=1.0,
                source="markdown",
            )

        # Bullet: * item, - item
        bullet_match = re.match(r'^[-*+]\s+(.+)$', line)
        if bullet_match:
            title = bullet_match.group(1).strip()
            if not title:
                return None

            return TOCCandidate(
                title=title,
                page_number=0,
                level=2,  # Topics are subsection-level
                raw_level=2,
                confidence=1.0,
                source="markdown",
            )

        # Numbered item without heading syntax: "1. Title"
        numbered_match = re.match(r'^(\d+)\.\s+(.+)$', line)
        if numbered_match:
            title = f"{numbered_match.group(1)}. {numbered_match.group(2).strip()}"
            return TOCCandidate(
                title=title,
                page_number=0,
                level=0,  # Numbered items at top level are chapters
                raw_level=0,
                confidence=1.0,
                source="markdown",
            )

        return None


class PageResolver:
    """
    Resolves page numbers for markdown-sourced TOC entries by fuzzy-matching
    titles against the actual PDF content.
    """

    def __init__(self, pdf_path):
        self.pdf_path = pdf_path

    def resolve_pages(
        self,
        entries: List[TOCCandidate],
        total_pages: int,
    ) -> List[TOCCandidate]:
        """
        For each entry with page_number=0, try to find the actual page in
        the PDF where that title appears.
        """
        import fitz

        if not entries:
            return entries

        # Only resolve entries that need it
        unresolved = [e for e in entries if e.page_number == 0 or e.page_number is None]
        if not unresolved:
            return entries

        # Build page text cache (first 500 chars of each page)
        page_texts: list = []
        try:
            with fitz.open(self.pdf_path) as doc:
                for i in range(doc.page_count):
                    text = doc[i].get_text()[:1000]
                    page_texts.append(text)
        except Exception:
            return entries

        for entry in unresolved:
            best_page = self._find_best_page(entry.title, page_texts)
            if best_page is not None:
                entry.page_number = best_page + 1  # 1-indexed

        # For entries still at page 0, try to interpolate from neighbours
        self._interpolate_unresolved(entries, total_pages)

        # Calculate end pages
        self._assign_end_pages(entries, total_pages)

        return entries

    def _find_best_page(self, title: str, page_texts: list) -> Optional[int]:
        """Find the page that best matches the given title."""
        from rapidfuzz import fuzz

        title_lower = title.lower()
        best_score = 0
        best_page = None

        for i, text in enumerate(page_texts):
            text_lower = text.lower()
            score = fuzz.partial_ratio(title_lower, text_lower)
            if score > best_score and score >= 70:
                best_score = score
                best_page = i

        return best_page

    def _interpolate_unresolved(
        self,
        entries: List[TOCCandidate],
        total_pages: int,
    ):
        """
        For entries still at page 0, interpolate from the nearest resolved
        neighbours. This handles cases where a subsection title doesn't appear
        verbatim in the PDF.
        """
        resolved = [(i, e) for i, e in enumerate(entries) if e.page_number > 0]
        if not resolved:
            # Distribute evenly across pages
            per_entry = max(1, total_pages // len(entries))
            for i, e in enumerate(entries):
                e.page_number = min(i * per_entry + 1, total_pages)
            return

        for i, entry in enumerate(entries):
            if entry.page_number > 0:
                continue

            # Find nearest resolved before and after
            prev_page = 1
            next_page = total_pages  # noqa: F841
            for ri, re_entry in resolved:
                if ri < i:
                    prev_page = re_entry.page_number
                elif ri > i:
                    next_page = re_entry.page_number
                    break

            # Set to previous resolved entry's page (subsections start on
            # the same page as their parent section in most books)
            entry.page_number = prev_page

    def _assign_end_pages(
        self,
        entries: List[TOCCandidate],
        total_pages: int,
    ):
        """This is a placeholder — end pages are assigned by chapter_splitter."""
        pass
