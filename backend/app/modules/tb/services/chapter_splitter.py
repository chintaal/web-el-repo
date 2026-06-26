"""
Chapter Splitter Service v3
============================
Orchestrates chapter detection, DB persistence, tree building, and two-phase
PDF splitting.

Detection Modes:
  - auto:         Embedded TOC → regex → layout → chapter pages → font
  - markdown:     User-provided hierarchical markdown text
  - legacy:       Same deterministic regex/layout pipeline as `auto`
  - legacy_index: Regex parser on a helper index/TOC PDF (no AI)

Document-understanding parsing (Docling/MinerU) is owned by the separate
`document-intelligence` service and will be plugged in here as a new
detection mode once that service is available.

Phase 1: Split by main chapters (level 0) — creates one PDF per chapter.
Phase 2: Sub-chapter splitting — splits an existing chapter PDF into sections.
"""

import fitz
import re
import logging
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Literal
from sqlalchemy.orm import Session

from app.modules.tb.models.book import Book
from app.modules.tb.models.chapter import Chapter
from app.modules.tb.services.chapter_detector import ChapterDetector, DetectionResult, TOCCandidate
from app.config import settings


LEVEL_LABELS = {0: "chapter", 1: "section", 2: "subsection", 3: "topic"}

DetectionMode = Literal["auto", "markdown", "legacy", "legacy_index"]

logger = logging.getLogger(__name__)


class ChapterSplitterService:
    """High-level service for detecting, organising, and splitting chapters."""

    def __init__(self):
        self.output_base = settings.UPLOAD_DIR / "chapters"
        self.output_base.mkdir(parents=True, exist_ok=True)

    # ──────────────────────────────────────────
    # Detection + tree persistence
    # ──────────────────────────────────────────

    def detect_chapters(
        self,
        db: Session,
        book: Book,
        force: bool = False,
        mode: DetectionMode = "legacy",
        markdown_text: Optional[str] = None,
        index_pdf_path: Optional[str] = None,
    ) -> DetectionResult:
        """
        Run chapter detection and persist a hierarchical tree to DB.

        Modes:
          auto         — Deterministic regex/layout/font pipeline (same as legacy)
          markdown     — Parse user-provided markdown TOC text
          legacy       — Regex/layout/font pipeline on the main PDF
          legacy_index — Regex parser on a helper index/TOC PDF

        Returns the raw DetectionResult for the API layer.
        """
        if not force:
            existing = db.query(Chapter).filter(Chapter.book_id == book.id).count()
            if existing > 0:
                chapters = (
                    db.query(Chapter)
                    .filter(Chapter.book_id == book.id)
                    .order_by(Chapter.order)
                    .all()
                )
                return self._chapters_to_result(book, chapters)

        # Run detection based on mode
        from app.services.storage import ensure_local
        pdf_path = ensure_local(book.file_path)
        result = DetectionResult()
        logger.info("Detecting chapters for book '%s' (id=%d) using mode='%s'", book.title, book.id, mode)

        if mode == "markdown" and markdown_text:
            result = self._detect_from_markdown(pdf_path, markdown_text, book.total_pages)
        elif mode == "legacy_index" and index_pdf_path:
            result = self._detect_from_index_pdf_legacy_regex(
                pdf_path=pdf_path,
                index_pdf_path=index_pdf_path,
                total_pages=book.total_pages,
            )
        elif mode == "legacy_index":
            logger.warning("legacy_index mode requested without index_pdf_path")
            result = DetectionResult(method="legacy_index_regex", confidence=0.0)
        else:
            # auto / legacy: deterministic regex / layout / font pipeline
            detector = ChapterDetector(pdf_path)
            result = detector.detect()

        if not result.entries:
            logger.warning("Detection mode '%s' produced no entries for book '%s'", mode, book.title)
            return result

        logger.info("Detection mode '%s' found %d entries (method=%s, confidence=%.2f)",
                     mode, len(result.entries), result.method, result.confidence)

        # Clear existing chapters if force
        if force:
            db.query(Chapter).filter(Chapter.book_id == book.id).delete()
            db.flush()

        # Build tree and persist
        chapters = self._build_chapter_tree(book, result)
        for ch in chapters:
            db.add(ch)
        db.commit()

        # Refresh to get IDs, then set parent_ids in a second pass
        all_chapters = (
            db.query(Chapter)
            .filter(Chapter.book_id == book.id)
            .order_by(Chapter.order)
            .all()
        )
        self._assign_parent_ids(db, all_chapters)
        self._compute_indexes(db, all_chapters)
        db.commit()

        return result

    def _detect_from_markdown(
        self,
        pdf_path: Path,
        markdown_text: str,
        total_pages: int,
    ) -> DetectionResult:
        """Parse markdown TOC and resolve page numbers against the PDF."""
        from app.modules.tb.services.markdown_toc_parser import MarkdownTOCParser, PageResolver

        parser = MarkdownTOCParser()
        result = parser.parse_to_detection_result(markdown_text, total_pages)

        if not result.entries:
            return result

        # Resolve page numbers by fuzzy-matching against the PDF content
        resolver = PageResolver(pdf_path)
        result.entries = resolver.resolve_pages(result.entries, total_pages)

        return result

    def _detect_from_index_pdf_legacy_regex(
        self,
        pdf_path: Path,
        index_pdf_path: str,
        total_pages: int,
    ) -> DetectionResult:
        """
        Regex-only index parser. Parses helper index PDF lines and maps
        logical page numbers to physical pages in the main PDF.
        """
        parsed = self._parse_index_pdf_entries(Path(index_pdf_path))
        if not parsed:
            return DetectionResult(method="legacy_index_regex", confidence=0.0)

        offset, offset_confidence = self._infer_page_offset_from_titles(pdf_path, parsed)

        entries: List[TOCCandidate] = []
        for item in parsed:
            physical_page = max(1, min(int(item["page"]) + offset, total_pages))
            entries.append(
                TOCCandidate(
                    title=str(item["title"]),
                    page_number=physical_page,
                    level=int(item["level"]),
                    confidence=float(item["confidence"]),
                    source="legacy_index_regex",
                )
            )

        entries.sort(key=lambda e: (e.page_number, e.level, e.title.lower()))
        entries = self._dedupe_index_entries(entries)

        if not entries:
            return DetectionResult(method="legacy_index_regex", confidence=0.0)

        avg_conf = sum(e.confidence for e in entries) / len(entries)
        final_conf = max(0.45, min(0.95, (avg_conf * 0.75) + (offset_confidence * 0.25)))
        return DetectionResult(
            entries=entries,
            page_offset=0,
            method="legacy_index_regex",
            confidence=final_conf,
        )

    def _parse_index_pdf_entries(self, index_pdf_path: Path) -> List[Dict[str, object]]:
        """Extract TOC-like lines from helper index PDF using regex patterns."""
        line_patterns = [
            re.compile(r"^\s*(.+?)\s*\.{2,}\s*(\d{1,4})\s*$"),
            re.compile(r"^\s*(.+?)\s{4,}(\d{1,4})\s*$"),
            re.compile(r"^\s*((?:chapter|part|unit|module)\s+.+?)\s+(\d{1,4})\s*$", re.IGNORECASE),
            re.compile(r"^\s*(\d+(?:\.\d+)*)\s+(.+?)\s+(\d{1,4})\s*$"),
        ]

        parsed: List[Dict[str, object]] = []
        with fitz.open(index_pdf_path) as index_doc:
            for page_idx in range(index_doc.page_count):
                text = index_doc[page_idx].get_text("text")
                for raw_line in text.splitlines():
                    line = re.sub(r"\s+", " ", raw_line).strip()
                    if len(line) < 5:
                        continue

                    title: Optional[str] = None
                    page: Optional[int] = None
                    level = 0
                    confidence = 0.62

                    m = line_patterns[0].match(line) or line_patterns[1].match(line)
                    if m:
                        title = m.group(1).strip()
                        page = int(m.group(2))
                    else:
                        m = line_patterns[2].match(line)
                        if m:
                            title = m.group(1).strip()
                            page = int(m.group(2))
                            level = 0
                            confidence = 0.72
                        else:
                            m = line_patterns[3].match(line)
                            if m:
                                numbering = m.group(1)
                                title = f"{numbering} {m.group(2).strip()}"
                                page = int(m.group(3))
                                level = min(3, max(0, numbering.count(".")))
                                confidence = 0.76

                    if title is None or page is None:
                        continue

                    if page < 1 or page > 5000:
                        continue

                    lower = title.lower()
                    if lower in {"contents", "table of contents", "index"}:
                        continue
                    if lower.startswith("figure") or lower.startswith("table"):
                        continue

                    level = self._infer_line_level(title, level)
                    parsed.append(
                        {
                            "title": title,
                            "page": page,
                            "level": level,
                            "confidence": confidence,
                        }
                    )

        parsed.sort(key=lambda x: (int(x["page"]), int(x["level"])))
        return parsed

    def _infer_line_level(self, title: str, fallback: int) -> int:
        """Infer hierarchy level from title patterns."""
        t = title.strip().lower()
        if re.match(r"^(chapter|part|unit|module)\s+", t):
            return 0

        num_match = re.match(r"^(\d+(?:\.\d+)*)\s+", t)
        if num_match:
            return min(3, max(0, num_match.group(1).count(".")))

        roman_match = re.match(r"^[ivxlcdm]+\.?\s+", t)
        if roman_match:
            return 0

        return fallback

    def _infer_page_offset_from_titles(
        self,
        pdf_path: Path,
        parsed_entries: List[Dict[str, object]],
    ) -> Tuple[int, float]:
        """Infer logical->physical offset by fuzzy matching titles in early pages."""
        try:
            from rapidfuzz import fuzz
        except Exception:
            return (0, 0.45)

        sample_entries = [e for e in parsed_entries if int(e["level"]) == 0][:20]
        if not sample_entries:
            sample_entries = parsed_entries[:20]

        if not sample_entries:
            return (0, 0.45)

        offsets: List[int] = []
        scores: List[float] = []
        with fitz.open(pdf_path) as main_doc:
            max_scan = min(main_doc.page_count, 80)
            page_texts = [main_doc[i].get_text("text")[:2000].lower() for i in range(max_scan)]

            for entry in sample_entries:
                title = str(entry["title"]).lower()
                logical_page = int(entry["page"])
                best_idx = -1
                best_score = 0.0
                for idx, txt in enumerate(page_texts):
                    score = float(fuzz.partial_ratio(title, txt))
                    if score > best_score:
                        best_score = score
                        best_idx = idx

                if best_idx >= 0 and best_score >= 72:
                    physical_page = best_idx + 1
                    offsets.append(physical_page - logical_page)
                    scores.append(best_score)

        if not offsets:
            return (0, 0.52)

        offset_counts: Dict[int, int] = {}
        for off in offsets:
            offset_counts[off] = offset_counts.get(off, 0) + 1
        best_offset = max(offset_counts.items(), key=lambda kv: kv[1])[0]

        consistency = offset_counts[best_offset] / len(offsets)
        avg_score = sum(scores) / len(scores)
        confidence = max(0.5, min(0.95, 0.35 + (consistency * 0.35) + ((avg_score / 100.0) * 0.3)))
        return (best_offset, confidence)

    def _dedupe_index_entries(self, entries: List[TOCCandidate]) -> List[TOCCandidate]:
        """Drop obvious duplicates produced by noisy TOC lines."""
        deduped: List[TOCCandidate] = []
        seen: set[Tuple[str, int, int]] = set()
        for e in entries:
            key = (e.title.strip().lower(), e.page_number, e.level)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(e)
        return deduped

    def _build_chapter_tree(self, book: Book, result: DetectionResult) -> List[Chapter]:
        """
        Convert detection entries into Chapter models with correct end pages
        and page counts. Parent IDs are assigned in a second pass after DB insert.
        """
        offset = result.page_offset
        is_physical = result.method in ("embedded", "chapter_page", "font")
        total_pages = book.total_pages

        sorted_entries = sorted(result.entries, key=lambda e: (e.page_number, e.level))

        chapters: List[Chapter] = []
        for i, entry in enumerate(sorted_entries):
            if is_physical:
                start = entry.page_number
            else:
                start = entry.page_number + offset
            start = max(1, min(start, total_pages))

            # End page = start of next same-or-higher-level entry - 1
            end = total_pages
            for j in range(i + 1, len(sorted_entries)):
                next_entry = sorted_entries[j]
                if next_entry.level <= entry.level:
                    next_start = next_entry.page_number if is_physical else next_entry.page_number + offset
                    end = max(start, min(next_start - 1, total_pages))
                    break

            role = getattr(entry, "role", "content")
            is_matter = role in ("frontmatter", "backmatter")
            chapters.append(Chapter(
                book_id=book.id,
                title=entry.title.replace("\x00", "").strip(),
                start_page=start,
                end_page=end,
                toc_page_number=entry.page_number if not is_physical else None,
                level=entry.level,
                order=i,
                confidence=entry.confidence,
                source=entry.source,
                status="detected",
                page_count=end - start + 1,
                # Front/back matter (Cover, Preface, Index, Bibliography) is
                # detected for completeness but excluded from card generation.
                excluded=is_matter,
                exclusion_reason=f"auto:{role}" if is_matter else None,
            ))

        return chapters

    def _assign_parent_ids(self, db: Session, chapters: List[Chapter]) -> None:
        """
        Walk the flat ordered list and assign parent_id to build a tree.
        Each entry's parent is the nearest preceding entry with a lower level.
        """
        # Stack of (level, chapter_id) — most recent ancestor at each level
        stack: List[Tuple[int, int]] = []

        for ch in chapters:
            # Pop stack entries that are at same or deeper level
            while stack and stack[-1][0] >= ch.level:
                stack.pop()

            if stack:
                ch.parent_id = stack[-1][1]
            else:
                ch.parent_id = None

            stack.append((ch.level, ch.id))

    def _compute_indexes(self, db: Session, chapters: List[Chapter]) -> None:
        """
        Compute global_index (sequential per level) and local_index (hierarchical
        numbering like 1, 1.1, 1.2, 2, 2.1, etc.) for all chapters.
        """
        # Global index: sequential counter per level
        level_counters: Dict[int, int] = {}
        for ch in chapters:
            level_counters[ch.level] = level_counters.get(ch.level, 0) + 1
            ch.global_index = level_counters[ch.level]

        # Local index: hierarchical numbering
        # Build a map from id -> chapter for parent lookups
        by_id: Dict[int, Chapter] = {ch.id: ch for ch in chapters}
        # Track child counters per parent
        child_counters: Dict[Optional[int], int] = {}  # parent_id -> counter

        for ch in chapters:
            child_counters[ch.parent_id] = child_counters.get(ch.parent_id, 0) + 1
            my_num = child_counters[ch.parent_id]

            if ch.parent_id is None:
                ch.local_index = str(my_num)
            else:
                parent = by_id.get(ch.parent_id)
                if parent and parent.local_index:
                    ch.local_index = f"{parent.local_index}.{my_num}"
                else:
                    ch.local_index = str(my_num)

    def _chapters_to_result(self, book: Book, chapters: List[Chapter]) -> DetectionResult:
        entries = [
            TOCCandidate(
                title=ch.title,
                page_number=ch.start_page,
                level=ch.level,
                confidence=ch.confidence,
                source=ch.source or "database",
            )
            for ch in chapters
        ]
        from collections import Counter
        level_stats = dict(Counter(e.level for e in entries))
        return DetectionResult(
            entries=entries,
            method="cached",
            confidence=sum(e.confidence for e in entries) / len(entries) if entries else 0,
            level_stats=level_stats,
        )

    # ──────────────────────────────────────────
    # Tree queries
    # ──────────────────────────────────────────

    def get_chapter_tree(self, db: Session, book_id: int) -> List[Dict]:
        """
        Return a nested tree structure of chapters for the API.
        Each node has a `children` list.
        """
        chapters = (
            db.query(Chapter)
            .filter(Chapter.book_id == book_id)
            .order_by(Chapter.order)
            .all()
        )
        return self._build_nested_tree(chapters)

    def _build_nested_tree(self, chapters: List[Chapter]) -> List[Dict]:
        """Build nested dict tree from flat ordered list."""
        nodes: Dict[int, Dict] = {}
        roots: List[Dict] = []

        for ch in chapters:
            node = {
                "id": ch.id,
                "book_id": ch.book_id,
                "parent_id": ch.parent_id,
                "title": ch.title,
                "start_page": ch.start_page,
                "end_page": ch.end_page,
                "toc_page_number": ch.toc_page_number,
                "level": ch.level,
                "level_label": LEVEL_LABELS.get(ch.level, "topic"),
                "order": ch.order,
                "confidence": ch.confidence,
                "source": ch.source,
                "status": ch.status,
                "split_file_path": ch.split_file_path,
                "page_count": ch.page_count or (ch.end_page - ch.start_page + 1),
                "global_index": ch.global_index,
                "local_index": ch.local_index,
                "verification_status": ch.verification_status,
                "excluded": ch.excluded,
                "children": [],
                "created_at": ch.created_at.isoformat() if ch.created_at else None,
                "updated_at": ch.updated_at.isoformat() if ch.updated_at else None,
            }
            nodes[ch.id] = node

            if ch.parent_id and ch.parent_id in nodes:
                nodes[ch.parent_id]["children"].append(node)
            else:
                roots.append(node)

        return roots

    # ──────────────────────────────────────────
    # Phase 1: Chapter-level splitting
    # ──────────────────────────────────────────

    def split_chapters(
        self,
        db: Session,
        book: Book,
        chapter_ids: Optional[List[int]] = None,
        split_level: int = 0,
    ) -> Tuple[int, str]:
        """
        Split book PDF into per-chapter PDFs.

        split_level: Maximum level to split at.
            0 = only main chapters (default — one PDF per chapter)
            1 = chapters + sections
            2 = chapters + sections + subsections
        """
        query = db.query(Chapter).filter(
            Chapter.book_id == book.id,
            Chapter.level <= split_level,
            Chapter.excluded == False,  # noqa: E712
        )
        if chapter_ids:
            query = query.filter(Chapter.id.in_(chapter_ids))
        chapters = query.order_by(Chapter.order).all()

        if not chapters:
            # Detection ran but produced no chapters at level <= split_level
            # (e.g. detector returned only sections at level 1 but split_level=0).
            # Fall back to the lowest level that actually exists so the user
            # always gets a useful result without having to change parameters.
            min_level_row = (
                db.query(Chapter.level)
                .filter(Chapter.book_id == book.id, Chapter.excluded == False)  # noqa: E712
                .order_by(Chapter.level)
                .first()
            )
            if min_level_row is None:
                raise ValueError("No chapters detected for this book. Run /detect first.")
            actual_level = min_level_row[0]
            fallback_query = db.query(Chapter).filter(
                Chapter.book_id == book.id,
                Chapter.level == actual_level,
                Chapter.excluded == False,  # noqa: E712
            )
            if chapter_ids:
                fallback_query = fallback_query.filter(Chapter.id.in_(chapter_ids))
            chapters = fallback_query.order_by(Chapter.order).all()
            if not chapters:
                raise ValueError("No chapters detected for this book. Run /detect first.")

        safe_title = re.sub(r'[^\w\s-]', '', book.title)[:50].strip()
        book_dir = self.output_base / f"{book.id}_{safe_title}"
        book_dir.mkdir(parents=True, exist_ok=True)

        from app.services.storage import ensure_local
        pdf_path = ensure_local(book.file_path)
        count = 0

        with fitz.open(pdf_path) as doc:
            for chapter in chapters:
                try:
                    output_path = self._split_single_chapter(doc, chapter, book_dir)
                except RuntimeError as exc:
                    # MuPDF internal errors (e.g. object-graph stack overflow on
                    # complex PDFs) propagate as RuntimeError from insert_pdf. Fall
                    # back to opening a fresh copy of the source and using select(),
                    # which avoids the graft-map traversal that causes the overflow.
                    logger.warning(
                        "insert_pdf failed for chapter '%s' (book %d): %s — retrying with fitz.select",
                        chapter.title, book.id, exc,
                    )
                    try:
                        output_path = self._split_single_chapter_select(
                            Path(pdf_path), chapter, book_dir
                        )
                    except Exception as exc2:
                        logger.error(
                            "fitz.select fallback also failed for chapter '%s': %s",
                            chapter.title, exc2,
                        )
                        output_path = None
                if output_path:
                    chapter.split_file_path = str(output_path)
                    chapter.status = "split"
                    count += 1

        db.commit()
        return count, str(book_dir)

    def _split_single_chapter(
        self,
        doc: fitz.Document,
        chapter: Chapter,
        output_dir: Path,
    ) -> Optional[Path]:
        start = chapter.start_page - 1
        end = chapter.end_page - 1

        if start < 0 or end >= doc.page_count or start > end:
            return None

        level_prefix = LEVEL_LABELS.get(chapter.level, "ch")[:3]
        safe_title = re.sub(r'[^\w\s-]', '', chapter.title)[:80].strip()
        filename = f"{chapter.order:03d}_{level_prefix}_{safe_title}.pdf"
        output_path = output_dir / filename

        new_doc = fitz.open()
        new_doc.insert_pdf(doc, from_page=start, to_page=end)
        new_doc.save(str(output_path))
        new_doc.close()

        return output_path

    def _split_single_chapter_select(
        self,
        pdf_path: Path,
        chapter: Chapter,
        output_dir: Path,
    ) -> Optional[Path]:
        """Fallback splitter: opens the source PDF fresh and uses fitz.select().

        Avoids the graft-map deep-traversal that triggers MuPDF stack overflows
        on PDFs with complex internal object graphs.
        """
        start = chapter.start_page - 1
        end = chapter.end_page - 1

        level_prefix = LEVEL_LABELS.get(chapter.level, "ch")[:3]
        safe_title = re.sub(r'[^\w\s-]', '', chapter.title)[:80].strip()
        filename = f"{chapter.order:03d}_{level_prefix}_{safe_title}.pdf"
        output_path = output_dir / filename

        new_doc = fitz.open(str(pdf_path))
        try:
            new_doc.select(list(range(start, end + 1)))
            new_doc.save(str(output_path))
        finally:
            new_doc.close()

        return output_path

    # ──────────────────────────────────────────
    # Phase 2: Sub-chapter splitting
    # ──────────────────────────────────────────

    def split_subchapters(
        self,
        db: Session,
        parent_chapter_id: int,
    ) -> Tuple[int, str]:
        """
        Split an already-split chapter PDF into its sub-chapters.
        Requires the parent chapter to have been split first.
        """
        parent = db.query(Chapter).filter(Chapter.id == parent_chapter_id).first()
        if not parent:
            raise ValueError("Parent chapter not found")
        if not parent.split_file_path:
            raise ValueError("Parent chapter must be split first (Phase 1)")

        children = (
            db.query(Chapter)
            .filter(Chapter.parent_id == parent_chapter_id)
            .order_by(Chapter.order)
            .all()
        )
        if not children:
            raise ValueError("No sub-chapters found under this chapter")

        parent_pdf = Path(parent.split_file_path)
        if not parent_pdf.exists():
            raise ValueError("Parent chapter PDF not found on disk")

        # Create sub-directory for sub-chapters
        sub_dir = parent_pdf.parent / f"{parent_pdf.stem}_sections"
        sub_dir.mkdir(parents=True, exist_ok=True)

        count = 0
        parent_start = parent.start_page  # physical start page of parent in the book

        with fitz.open(parent_pdf) as doc:
            for child in children:
                # Convert book-level pages to parent-PDF-local pages
                local_start = child.start_page - parent_start  # 0-indexed in parent PDF
                local_end = child.end_page - parent_start  # 0-indexed inclusive

                if local_start < 0 or local_end >= doc.page_count or local_start > local_end:
                    continue

                level_prefix = LEVEL_LABELS.get(child.level, "sec")[:3]
                safe_title = re.sub(r'[^\w\s-]', '', child.title)[:80].strip()
                filename = f"{child.order:03d}_{level_prefix}_{safe_title}.pdf"
                output_path = sub_dir / filename

                new_doc = fitz.open()
                new_doc.insert_pdf(doc, from_page=local_start, to_page=local_end)
                new_doc.save(str(output_path))
                new_doc.close()

                child.split_file_path = str(output_path)
                child.status = "split"
                count += 1

        db.commit()
        return count, str(sub_dir)

    # ──────────────────────────────────────────
    # Hierarchy manipulation
    # ──────────────────────────────────────────

    def promote_chapter(self, db: Session, chapter_id: int) -> Chapter:
        """Move a chapter one level up in the hierarchy (e.g. section -> chapter)."""
        chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
        if not chapter:
            raise ValueError("Chapter not found")
        if chapter.level <= 0:
            raise ValueError("Already at top level")

        chapter.level -= 1
        # Re-parent: adopt parent's parent
        if chapter.parent_id:
            parent = db.query(Chapter).filter(Chapter.id == chapter.parent_id).first()
            chapter.parent_id = parent.parent_id if parent else None
        db.commit()
        db.refresh(chapter)
        return chapter

    def demote_chapter(self, db: Session, chapter_id: int) -> Chapter:
        """Move a chapter one level down in the hierarchy (e.g. chapter -> section)."""
        chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
        if not chapter:
            raise ValueError("Chapter not found")
        if chapter.level >= 3:
            raise ValueError("Already at deepest level")

        chapter.level += 1

        # Find preceding sibling at the old level to become new parent
        preceding = (
            db.query(Chapter)
            .filter(
                Chapter.book_id == chapter.book_id,
                Chapter.order < chapter.order,
                Chapter.level == chapter.level - 1,
            )
            .order_by(Chapter.order.desc())
            .first()
        )
        if preceding:
            chapter.parent_id = preceding.id

        db.commit()
        db.refresh(chapter)
        return chapter

    def merge_chapters(self, db: Session, chapter_ids: List[int]) -> Chapter:
        """
        Merge multiple consecutive chapters into one.
        Uses the first chapter's title and the combined page range.
        """
        if len(chapter_ids) < 2:
            raise ValueError("Need at least 2 chapters to merge")

        chapters = (
            db.query(Chapter)
            .filter(Chapter.id.in_(chapter_ids))
            .order_by(Chapter.order)
            .all()
        )
        if len(chapters) != len(chapter_ids):
            raise ValueError("Some chapters not found")

        # All must belong to same book
        book_ids = set(ch.book_id for ch in chapters)
        if len(book_ids) != 1:
            raise ValueError("All chapters must belong to the same book")

        first = chapters[0]
        first.end_page = max(ch.end_page for ch in chapters)
        first.page_count = first.end_page - first.start_page + 1
        first.confidence = min(ch.confidence for ch in chapters)

        # Delete the rest
        for ch in chapters[1:]:
            # Re-parent children to the merged chapter
            db.query(Chapter).filter(Chapter.parent_id == ch.id).update(
                {"parent_id": first.id}, synchronize_session="fetch"
            )
            db.delete(ch)

        db.commit()
        db.refresh(first)
        return first

    def reorder_chapters(self, db: Session, book_id: int, ordered_ids: List[int]) -> None:
        """Set a custom ordering for chapters."""
        for i, ch_id in enumerate(ordered_ids):
            db.query(Chapter).filter(
                Chapter.id == ch_id,
                Chapter.book_id == book_id,
            ).update({"order": i}, synchronize_session="fetch")
        db.commit()

    # ──────────────────────────────────────────
    # Preview
    # ──────────────────────────────────────────

    def get_chapter_preview_page(self, book: Book, chapter: Chapter, dpi: int = 100) -> bytes:
        """Render the first page of a chapter as PNG for preview."""
        from app.services.storage import ensure_local
        pdf_path = ensure_local(book.file_path)
        with fitz.open(pdf_path) as doc:
            page_idx = chapter.start_page - 1
            if page_idx < 0 or page_idx >= doc.page_count:
                raise ValueError(f"Invalid page number: {chapter.start_page}")
            page = doc[page_idx]
            zoom = dpi / 72
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            return pix.tobytes("png")

    # ──────────────────────────────────────────
    # Statistics
    # ──────────────────────────────────────────

    def get_book_chapter_stats(self, db: Session, book_id: int) -> Dict:
        """Return summary statistics for the chapter hierarchy."""
        chapters = (
            db.query(Chapter)
            .filter(Chapter.book_id == book_id)
            .order_by(Chapter.order)
            .all()
        )
        if not chapters:
            return {"total": 0}

        from collections import Counter
        level_counts = Counter(ch.level for ch in chapters)
        split_count = sum(1 for ch in chapters if ch.status == "split")
        excluded_count = sum(1 for ch in chapters if ch.excluded)
        avg_conf = sum(ch.confidence for ch in chapters) / len(chapters)
        avg_pages = sum((ch.page_count or (ch.end_page - ch.start_page + 1)) for ch in chapters) / len(chapters)

        return {
            "total": len(chapters),
            "by_level": {LEVEL_LABELS.get(k, f"level_{k}"): v for k, v in sorted(level_counts.items())},
            "split_count": split_count,
            "excluded_count": excluded_count,
            "avg_confidence": round(avg_conf, 3),
            "avg_pages_per_chapter": round(avg_pages, 1),
            "max_depth": max(ch.level for ch in chapters),
        }

    # ──────────────────────────────────────────
    # Verify splits
    # ──────────────────────────────────────────

    def verify_splits(
        self,
        db: Session,
        book: Book,
        chapter_ids: Optional[List[int]] = None,
    ) -> List[Dict]:
        """
        Verify that split PDFs match expected chapter boundaries.
        Checks page count and fuzzy-matches first page text against expected title.
        """
        from rapidfuzz import fuzz

        query = db.query(Chapter).filter(
            Chapter.book_id == book.id,
            Chapter.split_file_path.isnot(None),
        )
        if chapter_ids:
            query = query.filter(Chapter.id.in_(chapter_ids))
        chapters = query.order_by(Chapter.order).all()

        results = []
        for ch in chapters:
            result = {
                "chapter_id": ch.id,
                "title": ch.title,
                "status": "error",
                "expected_pages": ch.page_count or (ch.end_page - ch.start_page + 1),
                "actual_pages": None,
                "first_page_match": None,
                "detail": "",
            }

            split_path = Path(ch.split_file_path)
            if not split_path.exists():
                result["detail"] = "Split file not found on disk"
                results.append(result)
                continue

            try:
                with fitz.open(split_path) as split_doc:
                    result["actual_pages"] = split_doc.page_count

                    # Check page count matches
                    expected = ch.end_page - ch.start_page + 1
                    if split_doc.page_count != expected:
                        result["status"] = "mismatch"
                        result["detail"] = f"Expected {expected} pages, got {split_doc.page_count}"
                    else:
                        result["status"] = "verified"

                    # Fuzzy match first page text against chapter title
                    if split_doc.page_count > 0:
                        first_text = split_doc[0].get_text("text")[:500].strip()
                        if first_text and ch.title:
                            ratio = fuzz.partial_ratio(
                                ch.title.lower(),
                                first_text.lower(),
                            ) / 100.0
                            result["first_page_match"] = round(ratio, 3)
                            if ratio < 0.3:
                                result["status"] = "mismatch"
                                result["detail"] += (
                                    f"; Title '{ch.title}' not found on first page"
                                    if result["detail"] else
                                    f"Title '{ch.title}' not found on first page"
                                )

                # Update DB
                ch.verification_status = result["status"]

            except Exception as e:
                result["detail"] = str(e)

            results.append(result)

        db.commit()
        return results

    # ──────────────────────────────────────────
    # Re-merge split PDFs
    # ──────────────────────────────────────────

    def merge_split_pdfs(
        self,
        db: Session,
        chapter_ids: List[int],
        output_name: Optional[str] = None,
    ) -> Dict:
        """
        Merge multiple split chapter PDFs back into a single combined PDF.
        """
        chapters = (
            db.query(Chapter)
            .filter(Chapter.id.in_(chapter_ids))
            .order_by(Chapter.order)
            .all()
        )
        if len(chapters) < 2:
            raise ValueError("Need at least 2 chapters to merge")

        book_ids = set(ch.book_id for ch in chapters)
        if len(book_ids) != 1:
            raise ValueError("All chapters must belong to the same book")

        # Check all are split
        for ch in chapters:
            if not ch.split_file_path or not Path(ch.split_file_path).exists():
                raise ValueError(f"Chapter '{ch.title}' has not been split or file is missing")

        book_id = chapters[0].book_id
        safe_name = output_name or f"merged_{chapters[0].title[:30]}_{chapters[-1].title[:30]}"
        safe_name = re.sub(r'[^\w\s-]', '', safe_name)[:80].strip()
        output_path = self.output_base / f"{book_id}_{safe_name}.pdf"

        merged = fitz.open()
        total_pages = 0
        for ch in chapters:
            with fitz.open(ch.split_file_path) as src:
                merged.insert_pdf(src)
                total_pages += src.page_count

        merged.save(str(output_path))
        merged.close()

        return {
            "book_id": book_id,
            "merged_count": len(chapters),
            "output_path": str(output_path),
            "total_pages": total_pages,
        }

    # ──────────────────────────────────────────
    # Export hierarchy
    # ──────────────────────────────────────────

    def export_hierarchy(self, db: Session, book_id: int) -> Dict:
        """Export the full chapter hierarchy as a JSON-serializable dict."""
        book = db.query(Book).filter(Book.id == book_id).first()
        if not book:
            raise ValueError("Book not found")

        chapters = (
            db.query(Chapter)
            .filter(Chapter.book_id == book_id)
            .order_by(Chapter.order)
            .all()
        )

        tree = self._build_nested_tree(chapters)

        return {
            "book": {
                "id": book.id,
                "title": book.title,
                "file_name": book.file_name,
                "total_pages": book.total_pages,
            },
            "hierarchy": tree,
            "stats": {
                "total_entries": len(chapters),
                "chapters": sum(1 for c in chapters if c.level == 0),
                "sections": sum(1 for c in chapters if c.level == 1),
                "subsections": sum(1 for c in chapters if c.level == 2),
                "topics": sum(1 for c in chapters if c.level == 3),
                "max_depth": max((c.level for c in chapters), default=0),
                "split_count": sum(1 for c in chapters if c.status == "split"),
            },
        }

    # ──────────────────────────────────────────
    # Recompute indexes (for after promote/demote/merge/reorder)
    # ──────────────────────────────────────────

    def recompute_indexes(self, db: Session, book_id: int) -> None:
        """Recompute global and local indexes for all chapters of a book."""
        chapters = (
            db.query(Chapter)
            .filter(Chapter.book_id == book_id)
            .order_by(Chapter.order)
            .all()
        )
        if chapters:
            self._assign_parent_ids(db, chapters)
            self._compute_indexes(db, chapters)
            db.commit()