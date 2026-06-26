"""
Chapter Detection Engine v2
============================
Multi-stage pipeline for detecting Table of Contents and extracting chapter
structure from PDFs using deterministic regex / layout / font heuristics.

Document-understanding extraction (Docling, MinerU, etc.) lives in the
separate `document-intelligence` service and is consumed via HTTP once
that service is wired in.

Hierarchy Levels:
  0 = Part / Chapter  (PDF split boundary)
  1 = Section          (within a chapter)
  2 = Subsection       (within a section)
  3 = Topic            (leaf-level heading)

Pipeline:
  Stage 1: Embedded PDF TOC (bookmarks/outline) — highest confidence (0.95)
  Stage 2: Text + regex TOC page parsing         — medium confidence (0.85)
  Stage 3: Layout-based detection (bbox)          — lower confidence (0.65)
  Stage 4: Chapter title-page scan (fallback)     — lowest (0.5–0.8)
  Stage 5: Font-size analysis for headings        — supplementary

Each stage produces candidates with confidence scores. Results are merged,
deduplicated, and levels are normalised into the 0–3 hierarchy.
"""

import re
import logging
import fitz
from pathlib import Path
from typing import List, Optional, Dict, Tuple
from dataclasses import dataclass, field
from collections import Counter
from rapidfuzz import fuzz

from app.modules.tb.services.outline_intel import OutlineClass, classify_outline_entry


# ──────────────────────────────────────────
# Data structures
# ──────────────────────────────────────────

@dataclass
class TOCCandidate:
    title: str
    page_number: int       # page as listed in TOC (logical) or physical
    level: int = 0         # 0=chapter, 1=section, 2=subsection, 3=topic
    confidence: float = 0.0
    source: str = ""       # "embedded", "regex", "layout", "chapter_page", "font"
    raw_level: int = -1    # original level before normalisation
    role: str = "content"  # content | frontmatter | backmatter
    numbering: Optional[str] = None  # canonical token, e.g. "4.1.2"

    def __post_init__(self) -> None:
        # PostgreSQL rejects NUL bytes in string literals; strip them at source.
        self.title = self.title.replace("\x00", "").strip()


@dataclass
class DetectionResult:
    toc_pages: List[int] = field(default_factory=list)
    entries: List[TOCCandidate] = field(default_factory=list)
    page_offset: int = 0
    method: str = "none"
    confidence: float = 0.0
    level_stats: Dict[int, int] = field(default_factory=dict)  # level -> count


# ──────────────────────────────────────────
# Regex patterns
# ──────────────────────────────────────────

TOC_HEADER_PATTERNS = [
    re.compile(r"^\s*table\s+of\s+contents\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*contents\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*index\s*$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*विषय[-\s]*सूची\s*$", re.MULTILINE),
]

TOC_LINE_PATTERNS = [
    # "Chapter 1: Title ........ 42"
    re.compile(r"(chapter\s+\d+[.:]\s*.+?)\s*\.{2,}\s*(\d+)", re.IGNORECASE),
    # "Part I: Title ........ 5"
    re.compile(r"(part\s+(?:\d+|[IVXLC]+)[.:]\s*.+?)\s*\.{2,}\s*(\d+)", re.IGNORECASE),
    # "1. Title ........ 42"
    re.compile(r"(\d+\.\s+.+?)\s*\.{2,}\s*(\d+)"),
    # "1.2 Title ........ 42" (numbered section with dots)
    re.compile(r"(\d+\.\d+(?:\.\d+)*\s+.+?)\s*\.{2,}\s*(\d+)"),
    # "Title ........ 42" (dotted leader)
    re.compile(r"(.{3,}?)\s*\.{2,}\s*(\d+)"),
    # "Title          42" (space-separated, right-aligned)
    re.compile(r"(.{3,}?)\s{4,}(\d+)\s*$", re.MULTILINE),
    # "1.2.3 Title 42" (numbered section, space)
    re.compile(r"(\d+(?:\.\d+)*\s+.+?)\s{3,}(\d+)"),
]

CHAPTER_PAGE_PATTERNS = [
    re.compile(r"^\s*(chapter\s+(?:\d+|[ivxlc]+|one|two|three|four|five|six|seven|eight|nine|ten))\s*[.:—\-]?\s*(.*)$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*(part\s+(?:\d+|[ivxlc]+|one|two|three|four|five|six|seven|eight|nine|ten))\s*[.:—\-]?\s*(.*)$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*(unit\s+\d+)\s*[.:—\-]?\s*(.*)$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*(module\s+\d+)\s*[.:—\-]?\s*(.*)$", re.IGNORECASE | re.MULTILINE),
]

class ChapterDetector:
    """
    Detects chapter structure in a PDF using a multi-stage pipeline.
    Produces a hierarchical tree of entries with normalised levels (0-3).
    """

    def __init__(self, pdf_path: Path):
        self.pdf_path = pdf_path
        self._doc: Optional[fitz.Document] = None
        self._logger = logging.getLogger(__name__)

    # ──────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────

    def detect(self) -> DetectionResult:
        """
        Run full detection pipeline and return best result.

        Pipeline order:
          Stage 1: Embedded PDF TOC (bookmarks/outline) — 0.95 confidence
          Stage 2: Regex-based TOC extraction — 0.85
          Stage 3: Layout-based detection — 0.65
          Stage 4: Chapter page scan (fallback) — 0.5-0.8
          Stage 5: Font-size analysis (supplementary)

        Document-understanding (Docling/MinerU) extraction is intentionally
        not run here — it is owned by the separate `document-intelligence`
        service and will be consumed via its API once that service is built.
        """
        with fitz.open(self.pdf_path) as doc:
            self._doc = doc

            # Stage 1: Embedded TOC (bookmarks/outline)
            result = self._detect_embedded_toc(doc)
            if result.entries and result.confidence >= 0.8:
                result = self._resolve_page_offset(doc, result)
                result = self._normalise_levels(result)
                result = self._assign_level_stats(result)
                self._doc = None
                return result

            # Stage 2: Regex-based TOC extraction
            regex_result = self._detect_regex_toc(doc)
            if regex_result.entries:
                regex_result = self._resolve_page_offset(doc, regex_result)
                if result.entries:
                    result = self._merge_results(result, regex_result)
                else:
                    result = regex_result

            # Stage 3: Layout-based detection
            if not result.entries or result.confidence < 0.5:
                layout_result = self._detect_layout_toc(doc)
                if layout_result.entries:
                    layout_result = self._resolve_page_offset(doc, layout_result)
                    if result.entries:
                        result = self._merge_results(result, layout_result)
                    else:
                        result = layout_result

            # Stage 4: Chapter page scan (fallback - only produces level-0)
            if not result.entries:
                result = self._detect_chapter_pages(doc)

            # Stage 5: If we have entries but all are level 0, try font-size analysis
            if result.entries:
                level_counts = Counter(e.level for e in result.entries)
                if len(level_counts) == 1 and 0 in level_counts and len(result.entries) >= 2:
                    font_result = self._detect_font_headings(doc, result)
                    if font_result.entries:
                        result = self._merge_results(result, font_result)

            # Final normalisation
            result = self._normalise_levels(result)
            result = self._assign_level_stats(result)

            self._doc = None
            return result

    # ──────────────────────────────────────────
    # Stage 1: Embedded TOC
    # ──────────────────────────────────────────

    def _detect_embedded_toc(self, doc: fitz.Document) -> DetectionResult:
        toc = doc.get_toc(simple=True)
        if not toc:
            return DetectionResult()

        entries = []
        for level, title, page in toc:
            title = title.strip()
            if not title or page < 1:
                continue
            # Canonical, numbering-driven leveling (see outline_intel): the title
            # itself decides chapter vs section vs subsection, with the outline's
            # own depth used only as a fallback.  This normalizes books whose
            # bookmarks start at "PART" against those that start at "Chapter",
            # and tags front/back matter so it can be excluded downstream.
            oc = classify_outline_entry(title, fallback_level=max(0, level - 1))
            entries.append(TOCCandidate(
                title=title,
                page_number=page,
                level=oc.level,
                raw_level=level,
                confidence=0.95,
                source="embedded",
                role=oc.role,
                numbering=oc.numbering,
            ))

        if not entries:
            return DetectionResult()

        return DetectionResult(
            entries=entries,
            page_offset=0,
            method="embedded",
            confidence=0.95,
        )

    # ──────────────────────────────────────────
    # Stage 2: Regex-based TOC
    # ──────────────────────────────────────────

    def _detect_regex_toc(self, doc: fitz.Document) -> DetectionResult:
        toc_pages = self._find_toc_pages(doc)
        if not toc_pages:
            toc_pages = self._scan_for_toc_content(doc, range(min(15, doc.page_count)))
        if not toc_pages:
            return DetectionResult()

        entries: List[TOCCandidate] = []
        for page_idx in toc_pages:
            text = doc[page_idx].get_text()
            entries.extend(self._parse_toc_entries(text))

        entries = self._deduplicate_entries(entries)
        if not entries:
            return DetectionResult()

        avg_conf = sum(e.confidence for e in entries) / len(entries)
        return DetectionResult(
            toc_pages=[p + 1 for p in toc_pages],
            entries=entries,
            method="regex",
            confidence=min(0.85, avg_conf),
        )

    def _find_toc_pages(self, doc: fitz.Document) -> List[int]:
        toc_pages: List[int] = []
        scan_limit = min(30, max(10, doc.page_count // 5))

        for page_idx in range(scan_limit):
            text = doc[page_idx].get_text()
            for pattern in TOC_HEADER_PATTERNS:
                if pattern.search(text):
                    toc_pages.append(page_idx)
                    break

        if toc_pages:
            start = toc_pages[0]
            expanded = set(toc_pages)
            for i in range(start + 1, min(start + 8, doc.page_count)):
                text = doc[i].get_text()
                toc_line_count = sum(1 for p in TOC_LINE_PATTERNS for _ in p.findall(text))
                if toc_line_count >= 3:
                    expanded.add(i)
                else:
                    break
            toc_pages = sorted(expanded)

        return toc_pages

    def _scan_for_toc_content(self, doc: fitz.Document, page_range) -> List[int]:
        candidates = []
        for page_idx in page_range:
            text = doc[page_idx].get_text()
            toc_line_count = sum(len(p.findall(text)) for p in TOC_LINE_PATTERNS)
            if toc_line_count >= 5:
                candidates.append((page_idx, toc_line_count))

        candidates.sort(key=lambda x: x[1], reverse=True)
        if candidates and candidates[0][1] >= 5:
            result = [candidates[0][0]]
            for page_idx, count in candidates[1:]:
                if page_idx <= result[-1] + 2 and count >= 3:
                    result.append(page_idx)
            return sorted(result)
        return []

    def _parse_toc_entries(self, text: str) -> List[TOCCandidate]:
        entries: List[TOCCandidate] = []
        seen_titles: set = set()

        for pattern in TOC_LINE_PATTERNS:
            for match in pattern.finditer(text):
                raw_title = match.group(1).strip()
                page_str = match.group(2).strip()

                clean_title = re.sub(r"\s+", " ", raw_title).strip(".")
                if not clean_title or len(clean_title) < 2:
                    continue

                try:
                    page_num = int(page_str)
                except ValueError:
                    continue
                if page_num < 1 or page_num > 5000:
                    continue

                oc = self._classify_toc_title(raw_title)

                confidence = 0.7
                if ".." in match.group(0):
                    confidence = 0.85
                if re.match(r"chapter\s+\d+", clean_title, re.IGNORECASE):
                    confidence = 0.9

                title_key = clean_title.lower()
                if title_key not in seen_titles:
                    seen_titles.add(title_key)
                    entries.append(TOCCandidate(
                        title=clean_title,
                        page_number=page_num,
                        level=oc.level,
                        raw_level=oc.level,
                        confidence=confidence,
                        source="regex",
                        role=oc.role,
                        numbering=oc.numbering,
                    ))

        return entries

    def _classify_toc_title(self, raw_title: str, *, layout_level: int = 0) -> OutlineClass:
        """Classify a TOC line via outline_intel, with layout/indent fallback."""
        leading = len(raw_title) - len(raw_title.lstrip())
        if leading >= 12:
            indent_fallback = 3
        elif leading >= 8:
            indent_fallback = 2
        elif leading >= 4:
            indent_fallback = 1
        else:
            indent_fallback = 0
        fallback = max(layout_level, indent_fallback)
        return classify_outline_entry(raw_title.strip(), fallback_level=fallback)

    # ──────────────────────────────────────────
    # Stage 3: Layout-based detection
    # ──────────────────────────────────────────

    def _detect_layout_toc(self, doc: fitz.Document) -> DetectionResult:
        scan_limit = min(30, max(10, doc.page_count // 5))
        all_entries: List[TOCCandidate] = []
        toc_pages: List[int] = []

        for page_idx in range(scan_limit):
            page = doc[page_idx]
            blocks = page.get_text("blocks")
            entries_on_page: List[TOCCandidate] = []

            for block in blocks:
                if block[6] != 0:
                    continue
                text = block[4].strip()
                for line in text.split("\n"):
                    line = line.strip()
                    if not line:
                        continue
                    match = re.match(r"(.+?)\s{2,}(\d+)\s*$", line)
                    if not match:
                        match = re.match(r"(.+?)\.{2,}\s*(\d+)\s*$", line)
                    if match:
                        title = match.group(1).strip().rstrip(".")
                        try:
                            page_num = int(match.group(2))
                        except ValueError:
                            continue
                        if title and 1 <= page_num <= 5000 and len(title) >= 2:
                            x0 = block[0]
                            layout_level = 0
                            if x0 > 120:
                                layout_level = 2
                            elif x0 > 80:
                                layout_level = 1

                            oc = self._classify_toc_title(title, layout_level=layout_level)
                            entries_on_page.append(TOCCandidate(
                                title=title,
                                page_number=page_num,
                                level=oc.level,
                                raw_level=layout_level,
                                confidence=0.65,
                                source="layout",
                                role=oc.role,
                                numbering=oc.numbering,
                            ))

            if len(entries_on_page) >= 4:
                toc_pages.append(page_idx + 1)
                all_entries.extend(entries_on_page)

        if not all_entries:
            return DetectionResult()

        all_entries = self._deduplicate_entries(all_entries)
        avg_conf = sum(e.confidence for e in all_entries) / len(all_entries)

        return DetectionResult(
            toc_pages=toc_pages,
            entries=all_entries,
            method="layout",
            confidence=min(0.7, avg_conf),
        )

    # ──────────────────────────────────────────
    # Stage 4: Chapter page detection (fallback)
    # ──────────────────────────────────────────

    def _detect_chapter_pages(self, doc: fitz.Document) -> DetectionResult:
        entries: List[TOCCandidate] = []
        for page_idx in range(doc.page_count):
            text = doc[page_idx].get_text()
            for pattern in CHAPTER_PAGE_PATTERNS:
                match = pattern.search(text)
                if match:
                    chapter_label = match.group(1).strip()
                    subtitle = match.group(2).strip() if match.group(2) else ""
                    title = f"{chapter_label}: {subtitle}" if subtitle else chapter_label

                    word_count = len(text.split())
                    confidence = 0.5
                    if word_count < 100:
                        confidence = 0.7
                    if word_count < 30:
                        confidence = 0.8

                    entries.append(TOCCandidate(
                        title=title,
                        page_number=page_idx + 1,
                        level=0,
                        raw_level=0,
                        confidence=confidence,
                        source="chapter_page",
                    ))
                    break

        return DetectionResult(
            entries=entries,
            page_offset=0,
            method="chapter_page",
            confidence=sum(e.confidence for e in entries) / len(entries) if entries else 0,
        )

    # ──────────────────────────────────────────
    # Stage 5: Font-size heading analysis
    # ──────────────────────────────────────────

    def _detect_font_headings(self, doc: fitz.Document, existing: DetectionResult) -> DetectionResult:
        """
        Analyse font sizes within detected chapter ranges to find sub-headings.
        Only scans the first few pages of each chapter for large/bold text.
        """
        entries: List[TOCCandidate] = []

        sorted_existing = sorted(existing.entries, key=lambda e: e.page_number)
        ranges: List[Tuple[int, int]] = []
        for i, entry in enumerate(sorted_existing):
            start = entry.page_number
            end = sorted_existing[i + 1].page_number - 1 if i + 1 < len(sorted_existing) else doc.page_count
            ranges.append((start, end))

        # Collect font sizes to find body text baseline
        all_font_sizes: List[float] = []
        sample_pages = min(doc.page_count, 50)
        for page_idx in range(sample_pages):
            blocks = doc[page_idx].get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
            for block in blocks.get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        size = span.get("size", 0)
                        if size > 5:
                            all_font_sizes.append(round(size, 1))

        if not all_font_sizes:
            return DetectionResult()

        size_counts = Counter(all_font_sizes)
        body_size = size_counts.most_common(1)[0][0]
        heading_threshold = body_size * 1.15

        for _chapter_idx, (start, end) in enumerate(ranges):
            scan_end = min(end, start + 5)
            for page_idx in range(start - 1, min(scan_end, doc.page_count)):
                blocks = doc[page_idx].get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
                for block in blocks.get("blocks", []):
                    for line in block.get("lines", []):
                        line_text = ""
                        line_sizes: List[float] = []
                        is_bold = False
                        for span in line.get("spans", []):
                            line_text += span.get("text", "")
                            line_sizes.append(span.get("size", 0))
                            if span.get("flags", 0) & (1 << 4):
                                is_bold = True

                        line_text = line_text.strip()
                        if not line_text or len(line_text) < 3 or len(line_text) > 120:
                            continue

                        avg_size = sum(line_sizes) / len(line_sizes) if line_sizes else 0
                        if avg_size >= heading_threshold and avg_size > body_size:
                            ratio = avg_size / body_size
                            if ratio >= 1.8:
                                continue  # chapter-level, already detected
                            elif ratio >= 1.4:
                                level = 1
                            elif ratio >= 1.15:
                                level = 2
                            else:
                                continue

                            skip = any(
                                fuzz.ratio(line_text.lower(), ex.title.lower()) > 80
                                for ex in sorted_existing
                            )
                            if skip:
                                continue

                            entries.append(TOCCandidate(
                                title=line_text,
                                page_number=page_idx + 1,
                                level=level,
                                raw_level=level,
                                confidence=0.55 if not is_bold else 0.65,
                                source="font",
                            ))

        if not entries:
            return DetectionResult()

        entries = self._deduplicate_entries(entries)
        return DetectionResult(
            entries=entries,
            page_offset=0,
            method="font",
            confidence=0.6,
        )

    # ──────────────────────────────────────────
    # Page offset resolution
    # ──────────────────────────────────────────

    def _resolve_page_offset(self, doc: fitz.Document, result: DetectionResult) -> DetectionResult:
        if result.method in ("embedded", "chapter_page", "font"):
            return result
        if not result.entries:
            return result

        sample_entries = [e for e in result.entries if e.level == 0][:5]
        if not sample_entries:
            sample_entries = result.entries[:5]

        offsets: List[int] = []
        for entry in sample_entries:
            best_offset = self._find_title_page(doc, entry.title, entry.page_number)
            if best_offset is not None:
                offsets.append(best_offset)

        if offsets:
            offset_counts = Counter(offsets)
            best_offset = offset_counts.most_common(1)[0][0]
            result.page_offset = best_offset
            if len(set(offsets)) == 1 and len(offsets) >= 2:
                result.confidence = min(1.0, result.confidence + 0.1)

        return result

    def _find_title_page(self, doc: fitz.Document, title: str, toc_page: int) -> Optional[int]:
        for offset in range(-5, doc.page_count):
            physical_page = toc_page + offset - 1
            if physical_page < 0 or physical_page >= doc.page_count:
                continue
            page_text = doc[physical_page].get_text()
            score = fuzz.partial_ratio(title.lower(), page_text.lower()[:500])
            if score >= 80:
                return offset
            if offset > max(30, doc.page_count // 3):
                break
        return None

    # ──────────────────────────────────────────
    # Level normalisation
    # ──────────────────────────────────────────

    def _normalise_levels(self, result: DetectionResult) -> DetectionResult:
        """
        Normalise entry levels into 0-3 range. Ensures:
        - The minimum level present becomes 0 (chapter)
        - Gaps in levels are compressed (e.g. 0,2,4 -> 0,1,2)
        - No level exceeds 3
        """
        if not result.entries:
            return result

        levels_used = sorted(set(e.level for e in result.entries))
        if not levels_used:
            return result

        level_map = {lvl: min(i, 3) for i, lvl in enumerate(levels_used)}
        for entry in result.entries:
            entry.level = level_map.get(entry.level, 0)

        return result

    def _assign_level_stats(self, result: DetectionResult) -> DetectionResult:
        result.level_stats = dict(Counter(e.level for e in result.entries))
        return result

    # ──────────────────────────────────────────
    # Utilities
    # ──────────────────────────────────────────

    def _deduplicate_entries(self, entries: List[TOCCandidate]) -> List[TOCCandidate]:
        seen: Dict[str, TOCCandidate] = {}
        for entry in entries:
            key = f"{entry.title.lower()[:50]}_{entry.page_number}"
            if key not in seen or entry.confidence > seen[key].confidence:
                seen[key] = entry
        return list(seen.values())

    def _merge_results(self, a: DetectionResult, b: DetectionResult) -> DetectionResult:
        all_entries = a.entries + b.entries
        deduped = self._deduplicate_entries(all_entries)
        return DetectionResult(
            toc_pages=sorted(set(a.toc_pages + b.toc_pages)),
            entries=deduped,
            page_offset=a.page_offset if a.confidence >= b.confidence else b.page_offset,
            method="hybrid",
            confidence=max(a.confidence, b.confidence),
        )