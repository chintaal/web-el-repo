"""
Anki Deck Builder
=================
Converts cut+card data from the database into Anki-compatible .apkg files.

The builder stitches rendered PDF region images into flashcard images and
packs them into Anki's proprietary package format using the `genanki` library.

Two card template models are used (with fixed model IDs to prevent duplicates):
  TEXT_MODEL_ID  (1607392319) — basic front/back text cards
  IMAGE_MODEL_ID (1607392320) — image-based cards where the image IS the content

Key operations:
  `generate_deck()`        — Top-level entry point. Fetches cuts, renders images,
                              builds genanki Notes, packs into .apkg.
  `stitch_images_vertically()` — Merges multiple cut image strips into one image
                              when a card spans more than one cut region.
  `_build_card_image()`    — Renders, trims whitespace, adds a styled border,
                              and returns the final PNG bytes for one card side.
  `generate_mega_deck()`   — Builds a hierarchical deck with per-chapter subdecks.

Image Processing Pipeline (per cut):
  1. PDFProcessor.extract_region() — renders PDF region at ANKI_EXTRACT_DPI
  2. _trim_image_whitespace()       — crops outer white space
  3. _add_rounded_border()          — adds the rounded white card background
  4. Images for multi-cut back sides are stitched vertically

Related files:
  - backend/app/modules/tb/api/anki.py           — routes that call this builder
  - backend/app/modules/tb/services/anki_connect.py — pushes decks to Anki desktop
  - backend/app/modules/tb/services/pdf_processor.py — renders PDF regions
  - backend/app/modules/tb/models/cut.py         — Cut data used to build cards
  - backend/app/modules/tb/models/card.py        — Card data stored in DB
"""
import genanki
import random
import logging
import tempfile
import uuid
from collections import deque
from pathlib import Path
from typing import List, Optional
from sqlalchemy.orm import Session
from app.modules.tb.models.book import Book
from app.modules.tb.models.cut import Cut
from app.modules.tb.models.chapter import Chapter
from app.modules.tb.services.pdf_processor import PDFProcessor
from app.services.storage import ensure_local
from PIL import Image, ImageDraw
import io
import numpy as np

logger = logging.getLogger(__name__)


class AnkiBuilder:
    """Service for building Anki decks from cuts"""

    # Fixed model IDs so Anki doesn't create duplicates on re-import
    TEXT_MODEL_ID = 1607392319
    IMAGE_MODEL_ID = 1607392320
    CARD_CANVAS_WIDTH = 1200
    CARD_SIDE_PADDING = 62
    CARD_TOP_BOTTOM_PADDING = 42
    CARD_RADIUS = 28
    CARD_MIN_HEIGHT = 220
    CARD_MAX_CONTENT_HEIGHT = 920
    CARD_STITCH_GAP = 18

    def __init__(self, pdf_processor: PDFProcessor):
        self.pdf_processor = pdf_processor

    def stitch_images_vertically(self, image_data_list: List[bytes]) -> bytes:
        """Stitch multiple images vertically into one image"""
        if not image_data_list:
            return b""
        
        if len(image_data_list) == 1:
            return image_data_list[0]
        
        # Open all images (convert to RGB for consistent compositing)
        images = [
            Image.open(io.BytesIO(data)).convert("RGB") for data in image_data_list
        ]
        # Calculate total height and max width
        total_height = sum(img.height for img in images)
        if len(images) > 1:
            total_height += self.CARD_STITCH_GAP * (len(images) - 1)
        max_width = max(img.width for img in images)
        
        # Create new image
        stitched = Image.new('RGB', (max_width, total_height), 'white')
        
        # Paste images vertically
        y_offset = 0
        for img in images:
            stitched.paste(img, (0, y_offset))
            y_offset += img.height + self.CARD_STITCH_GAP
        
        # Convert to bytes
        output = io.BytesIO()
        stitched.save(output, format='PNG')
        return output.getvalue()

    def _trim_image_whitespace(self, img: Image.Image) -> Image.Image:
        """Trim outer whitespace while keeping a small safety margin around content."""
        arr = np.array(img.convert("RGB"), dtype=np.uint8)
        if arr.size == 0:
            return img

        gray = arr.mean(axis=2)
        non_white = gray < 246
        if not non_white.any():
            return img

        density = float(non_white.mean())
        if density <= 0:
            return img

        row_density = non_white.mean(axis=1)
        col_density = non_white.mean(axis=0)
        row_threshold = max(0.0015, min(0.02, density * 0.75))
        col_threshold = max(0.0015, min(0.012, density * 0.65))
        active_rows = np.where(row_density > row_threshold)[0]
        active_cols = np.where(col_density > col_threshold)[0]
        if active_rows.size == 0 or active_cols.size == 0:
            return img

        y0 = int(active_rows[0])
        y1 = int(active_rows[-1]) + 1
        x0 = int(active_cols[0])
        x1 = int(active_cols[-1]) + 1
        pad_x = max(12, int(img.width * 0.025))
        pad_y = max(10, int(img.height * 0.02))
        x0 = max(0, x0 - pad_x)
        x1 = min(img.width, x1 + pad_x)
        y0 = max(0, y0 - pad_y)
        y1 = min(img.height, y1 + pad_y)

        if x1 - x0 < max(60, int(img.width * 0.2)) or y1 - y0 < max(40, int(img.height * 0.15)):
            return img
        return img.crop((x0, y0, x1, y1))

    def _style_card_image(self, image_data: bytes, side: str) -> bytes:
        """Trim and frame a cut image so exported Anki cards look consistent."""
        src = Image.open(io.BytesIO(image_data)).convert("RGB")

        canvas_w = self.CARD_CANVAS_WIDTH
        inner_w = canvas_w - (self.CARD_SIDE_PADDING * 2)
        if inner_w < 100:
            inner_w = canvas_w

        scale = min(
            1.0,
            inner_w / max(1, src.width),
            self.CARD_MAX_CONTENT_HEIGHT / max(1, src.height),
        )
        target_w = max(1, int(round(src.width * scale)))
        target_h = max(1, int(round(src.height * scale)))
        resized = src.resize((target_w, target_h), Image.Resampling.LANCZOS)

        outer_pad = 14
        inner_top_pad = self.CARD_TOP_BOTTOM_PADDING + 10
        inner_bottom_pad = self.CARD_TOP_BOTTOM_PADDING
        card_h = target_h + inner_top_pad + inner_bottom_pad
        canvas_h = max(self.CARD_MIN_HEIGHT, card_h + (outer_pad * 2) + 8)
        canvas = Image.new("RGB", (canvas_w, canvas_h), "#f8fafc")
        draw = ImageDraw.Draw(canvas)

        shadow_box = (
            outer_pad,
            outer_pad + 8,
            canvas_w - outer_pad - 1,
            canvas_h - outer_pad - 1,
        )
        draw.rounded_rectangle(
            shadow_box,
            radius=self.CARD_RADIUS,
            fill="#e2e8f0",
        )

        card_box = (
            outer_pad,
            outer_pad,
            canvas_w - outer_pad - 1,
            canvas_h - outer_pad - 9,
        )
        draw.rounded_rectangle(
            card_box,
            radius=self.CARD_RADIUS,
            fill="white",
            outline="#dbe4ee",
            width=2,
        )

        accent_color = "#1d4ed8" if side == "front" else "#059669"
        accent_width = min(164, max(92, int((card_box[2] - card_box[0]) * 0.16)))
        accent_x = (canvas_w - accent_width) // 2
        accent_y = card_box[1] + 18
        draw.rounded_rectangle(
            (accent_x, accent_y, accent_x + accent_width, accent_y + 6),
            radius=3,
            fill=accent_color,
        )

        paste_x = (canvas_w - target_w) // 2
        paste_y = card_box[1] + inner_top_pad
        canvas.paste(resized, (paste_x, paste_y))

        out = io.BytesIO()
        canvas.save(out, format="PNG")
        return out.getvalue()

    @staticmethod
    def _cut_sort_key(cut: Cut) -> tuple[int, int, int, int, int]:
        has_absolute = cut.absolute_y is not None
        absolute_y = int(round(float(cut.absolute_y))) if has_absolute else 0
        return (
            0 if has_absolute else 1,
            absolute_y,
            int(cut.page_number or 0),
            int(cut.section_order or 0),
            int(cut.id or 0),
        )

    @staticmethod
    def _cut_card_index(cut: Cut) -> Optional[int]:
        meta = cut.extra_metadata if isinstance(cut.extra_metadata, dict) else None
        if not meta:
            return None
        value = meta.get("card_index")
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.lstrip("-").isdigit():
            return int(value)
        return None

    def _pair_cuts_into_cards(self, cuts: List[Cut]) -> list[tuple[list[Cut], list[Cut]]]:
        """Convert a flat cut sequence into card-sized front/back bundles."""
        ordered = sorted(cuts, key=self._cut_sort_key)
        if not ordered:
            return []

        explicit_indices = [self._cut_card_index(cut) for cut in ordered]
        if explicit_indices and all(idx is not None and idx >= 0 for idx in explicit_indices):
            grouped: dict[int, dict[str, list[Cut]]] = {}
            order: list[int] = []
            for cut, idx in zip(ordered, explicit_indices):
                assert idx is not None
                if idx not in grouped:
                    grouped[idx] = {"fronts": [], "backs": []}
                    order.append(idx)
                if cut.section_type == "front":
                    grouped[idx]["fronts"].append(cut)
                elif cut.section_type == "back":
                    grouped[idx]["backs"].append(cut)
            return [
                (grouped[idx]["fronts"], grouped[idx]["backs"])
                for idx in order
                if grouped[idx]["fronts"]
            ]

        cards: list[dict[str, list[Cut]]] = []
        unpaired_fronts: deque[int] = deque()

        for cut in ordered:
            if cut.section_type == "front":
                cards.append({"fronts": [cut], "backs": []})
                unpaired_fronts.append(len(cards) - 1)
            elif cut.section_type == "back":
                if unpaired_fronts:
                    cards[unpaired_fronts.popleft()]["backs"].append(cut)
                elif cards:
                    cards[-1]["backs"].append(cut)

        return [
            (card["fronts"], card["backs"])
            for card in cards
            if card["fronts"]
        ]

    def _render_side(
        self,
        *,
        cuts: list[Cut],
        pdf_path: Path,
        text_attr: str,
        side: str,
        book_id: int,
        card_number: int,
        temp_media_dir: Path,
        media_files: list[str],
    ) -> tuple[str, str]:
        text_parts: list[str] = []
        image_parts: list[bytes] = []

        for cut in cuts:
            text_value = getattr(cut, text_attr, None)
            if text_value:
                text_parts.append(text_value)
            image_data = self.pdf_processor.extract_cut(
                pdf_path, cut.page_number, cut.x, cut.y, cut.width, cut.height
            )
            if image_data:
                image_parts.append(image_data)

        text_html = "<br>".join(text_parts) if text_parts else ""
        image_html = ""
        if image_parts:
            stitched = self.stitch_images_vertically(image_parts)
            styled = self._style_card_image(stitched, side)
            image_filename = f"{side}_{book_id}_{card_number}.png"
            temp_image_path = temp_media_dir / image_filename
            temp_image_path.write_bytes(styled)
            media_files.append(str(temp_image_path))
            image_html = f'<img src="{image_filename}">'

        return text_html, image_html

    def create_text_model(self) -> genanki.Model:
        """Card model with text + images (used when QuestionText or AnswerText is present)"""
        return genanki.Model(
            self.TEXT_MODEL_ID,
            "Textbook Tools - QA with Images",
            fields=[
                {"name": "CardNumber"},
                {"name": "QuestionText"},
                {"name": "QuestionImages"},
                {"name": "AnswerText"},
                {"name": "AnswerImages"},
                {"name": "Tags"},
            ],
            templates=[
                {
                    "name": "Question → Answer",
                    "qfmt": '<div class="card-shell"><div class="card-header"><span class="side-badge side-badge-front">Front</span><div class="card-number">Card #{{CardNumber}}</div></div>{{#QuestionText}}<div class="text-block question-text">{{QuestionText}}</div>{{/QuestionText}}<div class="images">{{QuestionImages}}</div></div>',
                    "afmt": '<div class="card-shell"><div class="card-header"><span class="side-badge side-badge-front">Front</span><div class="card-number">Card #{{CardNumber}}</div></div>{{#QuestionText}}<div class="text-block question-text">{{QuestionText}}</div>{{/QuestionText}}<div class="images">{{QuestionImages}}</div></div><hr id="answer"><div class="card-shell"><div class="card-header"><span class="side-badge side-badge-back">Back</span></div>{{#AnswerText}}<div class="text-block answer-text">{{AnswerText}}</div>{{/AnswerText}}<div class="images">{{AnswerImages}}</div></div>',
                }
            ],
            css=self._card_css(),
        )

    def create_image_model(self) -> genanki.Model:
        """Minimal image-only card model (used when no text is present)"""
        return genanki.Model(
            self.IMAGE_MODEL_ID,
            "Textbook Tools - Image Only",
            fields=[
                {"name": "FrontImage"},
                {"name": "BackImage"},
            ],
            templates=[
                {
                    "name": "Front → Back",
                    "qfmt": '<div class="card-shell"><div class="card-header"><span class="side-badge side-badge-front">Front</span></div><div class="images">{{FrontImage}}</div></div>',
                    "afmt": '<div class="card-shell"><div class="card-header"><span class="side-badge side-badge-front">Front</span></div><div class="images">{{FrontImage}}</div></div><hr id="answer"><div class="card-shell"><div class="card-header"><span class="side-badge side-badge-back">Back</span></div><div class="images">{{BackImage}}</div></div>',
                }
            ],
            css=self._card_css(),
        )

    @staticmethod
    def _card_css() -> str:
        return """
            .card {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
                font-size: 18px;
                color: #0f172a;
                background: #eef2f7;
                padding: 24px 20px 30px;
                line-height: 1.6;
            }
            .card-shell {
                max-width: 1080px;
                margin: 0 auto;
                padding: 20px 18px 22px;
                border-radius: 26px;
                background: rgba(255, 255, 255, 0.82);
                border: 1px solid rgba(148, 163, 184, 0.24);
                box-shadow: 0 18px 40px rgba(15, 23, 42, 0.08);
            }
            .card-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 12px;
                margin-bottom: 16px;
            }
            .side-badge {
                display: inline-flex;
                align-items: center;
                padding: 6px 12px;
                border-radius: 999px;
                font-size: 12px;
                font-weight: 700;
                letter-spacing: 0.03em;
                text-transform: uppercase;
            }
            .side-badge-front {
                background: #dbeafe;
                color: #1d4ed8;
            }
            .side-badge-back {
                background: #d1fae5;
                color: #059669;
            }
            .card-number {
                font-size: 12px;
                font-weight: 600;
                color: #94a3b8;
                text-transform: uppercase;
                letter-spacing: 1px;
            }
            .text-block {
                margin: 12px 0;
                padding: 14px 18px;
                background: rgba(255, 255, 255, 0.96);
                border-radius: 16px;
                box-shadow: 0 8px 22px rgba(15, 23, 42, 0.06);
            }
            .question-text {
                border-left: 4px solid #1d4ed8;
            }
            .answer-text {
                border-left: 4px solid #059669;
            }
            .images {
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 16px;
            }
            .images img {
                max-width: min(100%, 980px);
                width: auto;
                height: auto;
                object-fit: contain;
                border-radius: 24px;
                display: block;
                box-shadow: 0 14px 34px rgba(15, 23, 42, 0.10);
                background: white;
            }
            hr {
                border: none;
                height: 1px;
                background: linear-gradient(90deg, transparent, #cbd5e1, transparent);
                margin: 24px 0;
            }
        """

    def generate_deck(
        self,
        db: Session,
        book_id: int,
        deck_name: Optional[str] = None,
        cut_ids: Optional[List[int]] = None,
        output_path: Optional[Path] = None,
    ) -> Path:
        """
        Generate Anki deck from book cuts
        
        Args:
            db: Database session
            book_id: Book ID
            deck_name: Optional custom deck name
            cut_ids: Optional list of specific cut IDs (otherwise uses all cuts)
            output_path: Optional output file path
            
        Returns:
            Path to generated .apkg file
        """
        # Get book
        book = db.query(Book).filter(Book.id == book_id).first()
        if not book:
            raise ValueError(f"Book {book_id} not found")

        # Get cuts (exclude 'exclude' type, sort by section_order)
        # No created_at filtering needed: accept_cuts() always deletes all
        # existing cuts before saving a new batch, so there is only ever one
        # batch per book in the DB.
        query = db.query(Cut).filter(
            Cut.book_id == book_id,
            Cut.section_type != 'exclude'
        )
        if cut_ids:
            query = query.filter(Cut.id.in_(cut_ids))

        cuts = query.order_by(Cut.page_number, Cut.section_order, Cut.id).all()

        # Filter out cuts on pages belonging to excluded chapters
        from app.modules.tb.services.excluded_pages import get_excluded_pages
        excluded_pages = get_excluded_pages(db, book_id)
        if excluded_pages:
            cuts = [c for c in cuts if c.page_number not in excluded_pages]

        if not cuts:
            raise ValueError("No cuts found for this book")

        run_id = uuid.uuid4().hex[:10]
        temp_media_dir = Path(tempfile.mkdtemp(prefix=f"anki_media_{book_id}_{run_id}_"))

        # Create deck
        deck_name = deck_name or f"{book.title} - Anki Deck"
        deck = genanki.Deck(random.randrange(1 << 30, 1 << 31), deck_name)

        # Create both models
        text_model = self.create_text_model()
        image_model = self.create_image_model()

        # Pair front and back cuts to create cards
        pdf_path = ensure_local(book.file_path)
        media_files = []
        card_number = 1
        total_cuts = len(cuts)
        logger.info(
            "Starting deck export for book %d: %d cuts",
            book_id,
            total_cuts,
        )
        
        for front_cuts, back_cuts in self._pair_cuts_into_cards(cuts):
            question_text, question_images_html = self._render_side(
                cuts=front_cuts,
                pdf_path=pdf_path,
                text_attr="front_text",
                side="front",
                book_id=book_id,
                card_number=card_number,
                temp_media_dir=temp_media_dir,
                media_files=media_files,
            )
            answer_text, answer_images_html = self._render_side(
                cuts=back_cuts,
                pdf_path=pdf_path,
                text_attr="back_text",
                side="back",
                book_id=book_id,
                card_number=card_number,
                temp_media_dir=temp_media_dir,
                media_files=media_files,
            )

            # Pick model based on whether text is present
            has_text = bool(question_text or answer_text)
            
            if has_text:
                note = genanki.Note(
                    model=text_model,
                    fields=[
                        str(card_number),
                        question_text,
                        question_images_html,
                        answer_text,
                        answer_images_html,
                        "",  # Tags
                    ],
                )
            else:
                note = genanki.Note(
                    model=image_model,
                    fields=[
                        question_images_html,
                        answer_images_html,
                    ],
                )
            deck.add_note(note)
            card_number += 1

            if (card_number - 1) % 10 == 0:
                logger.info(
                    "Deck export progress for book %d: %d cards built",
                    book_id,
                    card_number - 1,
                )

        # Generate package
        if not output_path:
            safe_title = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in book.title)
            output_path = Path(f"/tmp/{safe_title}_deck_{run_id}.apkg")

        try:
            package = genanki.Package(deck)
            package.media_files = media_files
            package.write_to_file(str(output_path))
        finally:
            # Cleanup temporary media regardless of success.
            for media_file in media_files:
                Path(media_file).unlink(missing_ok=True)
            temp_media_dir.rmdir()

        logger.info(
            "Completed deck export for book %d: %d cards, output=%s",
            book_id,
            card_number - 1,
            output_path,
        )

        return output_path

    # ── Mega Deck ──────────────────────────────────────────────────────────────

    def generate_mega_deck(
        self,
        db: Session,
        book_id: int,
        chapter_ids: Optional[List[int]] = None,
        hierarchy_mode: str = "by_chapter",
        deck_name: Optional[str] = None,
        output_path: Optional[Path] = None,
    ) -> Path:
        """Generate Anki mega deck with subdecks per chapter.

        hierarchy_mode:
          - ``flat``       – all cards in one top-level deck
          - ``by_chapter`` – ``Area::Topic::Book::ChapterTitle``
          - ``by_section`` – ``Area::Topic::Book::ChapterTitle::SectionTitle``
          - ``tree``       – subdecks come from each cut's
                             ``extra_metadata.deck_path`` (knowledge-tree path),
                             written by `tree_cut_drafter`. No Chapter model.

        Deck naming: Area::Topic::Book::Chapter (when area/topic are assigned).
        """
        from app.models.topic import Topic
        from app.models.area import Area

        book = db.query(Book).filter(Book.id == book_id).first()
        if not book:
            raise ValueError(f"Book {book_id} not found")

        # ── Build hierarchical root name ───────────────────────────────────────
        root_parts: list[str] = []
        if book.topic_id:
            topic = db.query(Topic).filter(Topic.id == book.topic_id).first()
            if topic:
                area = db.query(Area).filter(Area.id == topic.area_id).first()
                if area:
                    root_parts.append(area.name)
                root_parts.append(topic.name)
        root_parts.append(deck_name or book.title)
        root_name = "::".join(root_parts)

        # Chapters are only needed for the Chapter-model grouping modes. The
        # "tree" mode derives subdecks from each cut's deck_path instead.
        chapter_modes = {"by_chapter", "by_section"}
        all_chapters: List[Chapter] = []
        if hierarchy_mode in chapter_modes:
            chap_q = db.query(Chapter).filter(Chapter.book_id == book_id)
            if chapter_ids:
                chap_q = chap_q.filter(Chapter.id.in_(chapter_ids))
            all_chapters = chap_q.order_by(Chapter.level, Chapter.start_page).all()
            if not all_chapters:
                hierarchy_mode = "flat"

        # ── Load cuts ─────────────────────────────────────────────────────────
        cuts = (
            db.query(Cut)
            .filter(Cut.book_id == book_id, Cut.section_type != "exclude")
            .order_by(Cut.page_number, Cut.section_order, Cut.id)
            .all()
        )

        # Filter out cuts on pages belonging to excluded chapters
        from app.modules.tb.services.excluded_pages import get_excluded_pages
        excluded_pages = get_excluded_pages(db, book_id)
        if excluded_pages:
            cuts = [c for c in cuts if c.page_number not in excluded_pages]

        if not cuts:
            raise ValueError("No cuts found for this book")

        run_id = uuid.uuid4().hex[:10]
        chapter_by_id = {c.id: c for c in all_chapters}

        # ── Helpers ───────────────────────────────────────────────────────────

        def _chapter_path(ch: "Chapter") -> str:
            """Build hierarchical path for a chapter (e.g., 'Intro::Basics')."""
            parts: list[str] = [ch.title]
            node = ch
            while node.parent_id and node.parent_id in chapter_by_id:
                node = chapter_by_id[node.parent_id]
                parts.insert(0, node.title)
            return "::".join(parts)

        def _deck_suffix(ch: "Chapter") -> str:
            if hierarchy_mode == "by_chapter":
                # Walk up to find the level-0 ancestor title
                node = ch
                while node.parent_id and node.parent_id in chapter_by_id:
                    node = chapter_by_id[node.parent_id]
                return node.title
            else:
                # by_section: up to 2 levels
                path = _chapter_path(ch)
                parts = path.split("::")
                return "::".join(parts[:2])

        def _chapter_for_page(page: int) -> Optional["Chapter"]:
            best: Optional["Chapter"] = None
            best_level = -1
            if hierarchy_mode == "by_chapter":
                for ch in all_chapters:
                    if ch.level == 0 and ch.start_page <= page <= ch.end_page:
                        return ch
            else:
                for ch in all_chapters:
                    if ch.start_page <= page <= ch.end_page and ch.level > best_level:
                        best = ch
                        best_level = ch.level
            return best

        # ── Group card pairs into deck buckets ────────────────────────────────

        paired_cards = self._pair_cuts_into_cards(cuts)
        if hierarchy_mode == "flat":
            groups: dict[str, list[tuple[list[Cut], list[Cut]]]] = {"": list(paired_cards)}
        elif hierarchy_mode == "tree":
            # Subdecks come straight from the knowledge-tree path stored on each
            # cut by tree_cut_drafter (front and back share the same deck_path).
            groups = {}
            for fronts, backs in paired_cards:
                if not fronts:
                    continue
                meta = fronts[0].extra_metadata or {}
                suffix = (meta.get("deck_path") or "").strip()
                groups.setdefault(suffix, []).append((fronts, backs))
        else:
            groups = {}
            for fronts, backs in paired_cards:
                if not fronts:
                    continue
                ch = _chapter_for_page(fronts[0].page_number)
                suffix = _deck_suffix(ch) if ch else "Misc"
                bucket = groups.setdefault(suffix, [])
                bucket.append((fronts, backs))

        # ── Build genanki decks ───────────────────────────────────────────────

        pdf_path = ensure_local(book.file_path)
        temp_media_dir = Path(tempfile.mkdtemp(prefix=f"anki_mega_{book_id}_{run_id}_"))
        text_model = self.create_text_model()
        image_model = self.create_image_model()
        media_files: list[str] = []
        decks: list[genanki.Deck] = []
        global_card_no = 1

        for suffix, bucket in groups.items():
            if not bucket:
                continue
            full_name = f"{root_name}::{suffix}" if suffix else root_name
            deck = genanki.Deck(random.randrange(1 << 30, 1 << 31), full_name)

            for fronts, backs in bucket:
                q_text, q_img_html = self._render_side(
                    cuts=fronts,
                    pdf_path=pdf_path,
                    text_attr="front_text",
                    side="front",
                    book_id=book_id,
                    card_number=global_card_no,
                    temp_media_dir=temp_media_dir,
                    media_files=media_files,
                )
                a_text, a_img_html = self._render_side(
                    cuts=backs,
                    pdf_path=pdf_path,
                    text_attr="back_text",
                    side="back",
                    book_id=book_id,
                    card_number=global_card_no,
                    temp_media_dir=temp_media_dir,
                    media_files=media_files,
                )
                has_text = bool(q_text or a_text)

                if has_text:
                    note = genanki.Note(
                        model=text_model,
                        fields=[str(global_card_no), q_text, q_img_html, a_text, a_img_html, ""],
                    )
                else:
                    note = genanki.Note(model=image_model, fields=[q_img_html, a_img_html])
                deck.add_note(note)
                global_card_no += 1

            decks.append(deck)

        if not decks:
            raise ValueError("No cards generated for the mega deck")

        # ── Write package ─────────────────────────────────────────────────────
        if not output_path:
            safe = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in book.title)
            output_path = Path(f"/tmp/{safe}_mega_{run_id}.apkg")

        try:
            pkg = genanki.Package(decks)
            pkg.media_files = media_files
            pkg.write_to_file(str(output_path))
        finally:
            for mf in media_files:
                Path(mf).unlink(missing_ok=True)
            try:
                temp_media_dir.rmdir()
            except OSError:
                pass

        logger.info(
            "Mega deck for book %d: %d cards, %d subdecks, mode=%s, output=%s",
            book_id,
            global_card_no - 1,
            len(decks),
            hierarchy_mode,
            output_path,
        )
        return output_path

    # ── AnkiConnect push ──────────────────────────────────────────────────────

    def push_mega_deck(
        self,
        db: Session,
        book_id: int,
        chapter_ids: Optional[List[int]] = None,
        hierarchy_mode: str = "by_chapter",
        deck_name: Optional[str] = None,
    ) -> dict:
        """Push a mega deck directly to Anki via AnkiConnect.

        Returns ``{"decks": int, "notes": int}``.
        """
        from app.models.topic import Topic
        from app.models.area import Area
        from app.modules.tb.services import anki_connect

        book = db.query(Book).filter(Book.id == book_id).first()
        if not book:
            raise ValueError(f"Book {book_id} not found")

        # ── Hierarchical root name ────────────────────────────────────────────
        root_parts: list[str] = []
        if book.topic_id:
            topic = db.query(Topic).filter(Topic.id == book.topic_id).first()
            if topic:
                area = db.query(Area).filter(Area.id == topic.area_id).first()
                if area:
                    root_parts.append(area.name)
                root_parts.append(topic.name)
        root_parts.append(deck_name or book.title)
        root_name = "::".join(root_parts)

        # ── Chapters & cuts (same logic as generate_mega_deck) ────────────────
        # Chapters only matter for the Chapter-model grouping modes; "tree" mode
        # derives subdecks from each cut's deck_path.
        all_chapters: List[Chapter] = []
        if hierarchy_mode in {"by_chapter", "by_section"}:
            chap_q = db.query(Chapter).filter(Chapter.book_id == book_id)
            if chapter_ids:
                chap_q = chap_q.filter(Chapter.id.in_(chapter_ids))
            all_chapters = chap_q.order_by(Chapter.level, Chapter.start_page).all()
            if not all_chapters:
                hierarchy_mode = "flat"

        cuts = (
            db.query(Cut)
            .filter(Cut.book_id == book_id, Cut.section_type != "exclude")
            .order_by(Cut.page_number, Cut.section_order, Cut.id)
            .all()
        )

        # Filter out cuts on pages belonging to excluded chapters
        from app.modules.tb.services.excluded_pages import get_excluded_pages
        excluded_pages = get_excluded_pages(db, book_id)
        if excluded_pages:
            cuts = [c for c in cuts if c.page_number not in excluded_pages]

        if not cuts:
            raise ValueError("No cuts found for this book")

        chapter_by_id = {c.id: c for c in all_chapters}

        def _deck_suffix(ch: "Chapter") -> str:
            if hierarchy_mode == "by_chapter":
                node = ch
                while node.parent_id and node.parent_id in chapter_by_id:
                    node = chapter_by_id[node.parent_id]
                return node.title
            else:
                parts: list[str] = [ch.title]
                node = ch
                while node.parent_id and node.parent_id in chapter_by_id:
                    node = chapter_by_id[node.parent_id]
                    parts.insert(0, node.title)
                return "::".join(parts[:2])

        def _chapter_for_page(page: int) -> Optional["Chapter"]:
            best: Optional["Chapter"] = None
            best_level = -1
            if hierarchy_mode == "by_chapter":
                for ch in all_chapters:
                    if ch.level == 0 and ch.start_page <= page <= ch.end_page:
                        return ch
            else:
                for ch in all_chapters:
                    if ch.start_page <= page <= ch.end_page and ch.level > best_level:
                        best = ch
                        best_level = ch.level
            return best

        # ── Group card pairs into deck buckets ────────────────────────────────
        paired_cards = self._pair_cuts_into_cards(cuts)
        if hierarchy_mode == "flat":
            groups: dict[str, list[tuple[list[Cut], list[Cut]]]] = {"": list(paired_cards)}
        elif hierarchy_mode == "tree":
            # Subdecks come straight from the knowledge-tree path stored on each
            # cut by tree_cut_drafter (front and back share the same deck_path).
            groups = {}
            for fronts, backs in paired_cards:
                if not fronts:
                    continue
                meta = fronts[0].extra_metadata or {}
                suffix = (meta.get("deck_path") or "").strip()
                groups.setdefault(suffix, []).append((fronts, backs))
        else:
            groups = {}
            for fronts, backs in paired_cards:
                if not fronts:
                    continue
                ch = _chapter_for_page(fronts[0].page_number)
                suffix = _deck_suffix(ch) if ch else "Misc"
                bucket = groups.setdefault(suffix, [])
                bucket.append((fronts, backs))

        # ── Push to AnkiConnect ───────────────────────────────────────────────
        # Ensure our custom note types exist in Anki before adding notes.
        anki_connect.ensure_models()

        pdf_path = ensure_local(book.file_path)
        total_notes = 0
        deck_count = 0

        for suffix, bucket in groups.items():
            if not bucket:
                continue
            full_name = f"{root_name}::{suffix}" if suffix else root_name
            anki_connect.ensure_deck(full_name)
            deck_count += 1

            ac_notes: list[dict] = []
            card_no = 0
            for fronts, backs in bucket:
                card_no += 1

                safe_suffix = "".join(
                    c if c.isalnum() or c in ("-",) else "_"
                    for c in suffix
                )
                q_imgs: list[bytes] = []
                q_txts: list[str] = []
                for cut in fronts:
                    if cut.front_text:
                        q_txts.append(cut.front_text)
                    data = self.pdf_processor.extract_cut(
                        pdf_path, cut.page_number, cut.x, cut.y, cut.width, cut.height
                    )
                    if data:
                        q_imgs.append(data)
                q_img_html = ""
                if q_imgs:
                    stitched = self._style_card_image(
                        self.stitch_images_vertically(q_imgs), "front"
                    )
                    fname = f"qp_{book_id}_{safe_suffix}_{card_no}.png"
                    anki_connect.store_media_file(fname, stitched)
                    q_img_html = f'<img src="{fname}">'

                a_imgs: list[bytes] = []
                a_txts: list[str] = []
                for cut in backs:
                    if cut.back_text:
                        a_txts.append(cut.back_text)
                    data = self.pdf_processor.extract_cut(
                        pdf_path, cut.page_number, cut.x, cut.y, cut.width, cut.height
                    )
                    if data:
                        a_imgs.append(data)

                a_img_html = ""
                if a_imgs:
                    stitched = self._style_card_image(
                        self.stitch_images_vertically(a_imgs), "back"
                    )
                    fname = f"ap_{book_id}_{safe_suffix}_{card_no}.png"
                    anki_connect.store_media_file(fname, stitched)
                    a_img_html = f'<img src="{fname}">'

                q_text = "<br>".join(q_txts)
                a_text = "<br>".join(a_txts)
                has_text = bool(q_text or a_text)

                if has_text:
                    ac_notes.append({
                        "deckName": full_name,
                        "modelName": "BooksToAnki-Text",
                        "fields": {
                            "CardNumber": str(card_no),
                            "QuestionText": q_text,
                            "QuestionImage": q_img_html,
                            "AnswerText": a_text,
                            "AnswerImage": a_img_html,
                            "Source": "",
                        },
                        "options": {"allowDuplicate": True},
                    })
                else:
                    ac_notes.append({
                        "deckName": full_name,
                        "modelName": "BooksToAnki-Image",
                        "fields": {
                            "QuestionImage": q_img_html,
                            "AnswerImage": a_img_html,
                        },
                        "options": {"allowDuplicate": True},
                    })

            if ac_notes:
                anki_connect.add_notes(ac_notes)
                total_notes += len(ac_notes)

        logger.info(
            "Pushed mega deck to AnkiConnect for book %d: %d notes, %d decks, mode=%s",
            book_id, total_notes, deck_count, hierarchy_mode,
        )
        return {"decks": deck_count, "notes": total_notes}
