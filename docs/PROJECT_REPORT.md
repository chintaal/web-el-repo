# Textbook Tools — Technical Architecture Report

> Generated 2026-06-25. Scope: how this system ingests, understands, and converts PDF textbooks into Anki flashcard decks, across all four services.

## 1. What this project is

Textbook Tools is a **textbook → Anki pipeline**: a user uploads a PDF textbook, the system detects its chapter/section structure, lets the user review and cut it into question/answer regions, and exports the result as a `.apkg` Anki deck (or pushes it live into desktop Anki).

The system is split into four cooperating services plus Postgres, deliberately separated along **stability and risk boundaries** — heavy ML stays out of the request-critical backend, the GPL/commercially-licensed Anki core stays out of the async API, and document understanding stays decoupled from business logic:

| Service | Tech | Port | Owns |
|---|---|---|---|
| `frontend` | SvelteKit + Vite | 5173 | Upload UI, tree editor, cut editor, deck builder |
| `backend` | FastAPI + SQLAlchemy + Alembic | 8039 | Users, books, chapters, cuts, cards, jobs — system of record |
| `document-intelligence` (DI) | FastAPI + Docling/MinerU/Tesseract/PyMuPDF | 8040 | Document understanding (headings, figures, topic tree) — stateless |
| `anki-svc` | FastAPI wrapping the `anki` PyPI wheel (Rust core) | 8060 | Real Anki `Collection` objects — multi-tenant study/export |
| `postgres` | PostgreSQL 18 | 5432 | Persistence |
| `docling-serve` | Docling sidecar container | 5001 | Backs the Docling parser adapter inside DI |

```
┌──────────┐      ┌──────────┐      ┌────────────────────────┐
│ frontend │◄────►│ backend  │◄────►│ document-intelligence  │──► docling-serve (:5001)
│ :5173    │      │ :8039    │ HTTP │ :8040 (stateless)      │──► mineru-api (optional)
└──────────┘      │          │      └────────────────────────┘
                   │          │
                   │          │◄───► anki-svc :8060 ──► anki.Collection (per user, on disk/GCS)
                   │          │
                   │          ▼
                   │      Postgres (books, chapters, cuts, cards, book_trees, learners, areas/topics)
                   └──────────┘
```

The rest of this report goes service by service, in the order a PDF actually flows through the system, then closes with cross-cutting design principles and an honest assessment of what's actually wired up today versus what's scaffolded for later phases.

---

## 2. Document Intelligence — the parsing brain

[`document-intelligence/`](../document-intelligence) is a **stateless** FastAPI service whose only job is: PDF in, structured knowledge out. It owns no users, decks, cards, or persistence beyond a per-request scratch directory, and it never calls an LLM in its current phase. Per its own README: *"It returns intelligence; the backend decides what to do with it."*

### 2.1 Pipeline overview

```
upload PDF → ingestion (workspace + SHA-256 content hash)
           → geometry baseline (PyMuPDF: bboxes, fonts, scan detection)
           → parsers in parallel (Docling, MinerU) → RawBlock[]
           → OCR fallback (Tesseract, only if text layer is weak)
           → fusion (heading dedupe, figure↔caption linking, reading order)
           → semantics (topic tree, then chapter cuts)
           → confidence aggregation
           → AnalyzeResponse (stable Pydantic contract)
```

### 2.2 Ingestion ([`di/ingestion/workspace.py`](../document-intelligence/di/ingestion/workspace.py))

Each request gets a fresh `Workspace`: a `tempfile.mkdtemp()` directory under `DI_TEMP_DIR`, named `di-{uuid4().hex}-…`. The upload streams to `input.pdf` in 1 MB chunks, rejecting non-`.pdf` extensions (HTTP 415) and anything over `DI_MAX_UPLOAD_SIZE` (200 MB default — "textbooks are big," per the source comment). The workspace is deleted on exit unless `DI_KEEP_TEMP=true`.

Content identity is a **SHA-256 of the raw PDF bytes** (`file_hash()`, 1 MB chunks), computed once per analysis and surfaced as `DocumentMeta.content_hash`. There's no caching yet — content-hash-keyed result caching is explicitly Phase 4 on the roadmap — but every downstream ID in the response is deterministic, so the *contract* is already cache-ready even though the implementation isn't.

### 2.3 Geometry baseline ([`di/geometry/pymupdf/analyzer.py`](../document-intelligence/di/geometry/pymupdf/analyzer.py))

PyMuPDF always runs first, regardless of which parsers are enabled, and provides the baseline every other stage falls back to:

- Walks `page.get_text("dict")` for every page, emitting one `RawBlock` per text line (`kind=PARAGRAPH`, `source="pymupdf"`, `confidence=0.5`) and one per image block (`kind=IMAGE`, `confidence=0.6`).
- Tracks `font_size` (max span size on the line) and `is_bold` (span flag bit `16`) per line — this is the *only* source of font metadata, since the parser adapters below don't expose it.
- **Scan detection**: `avg_chars_per_page = total_chars / page_count`; `is_likely_scanned = avg_chars_per_page < 50.0`. This single threshold decides whether OCR runs at all.
- **Body font estimate**: `median_body_font_size` (statistics.median across all line font sizes) — the reference point heading-detection heuristics measure against.
- Bounding boxes are normalized immediately to `[0,1]` page-fraction coordinates (`Bbox.from_pixels`), so every downstream stage works in resolution-independent space.

### 2.4 Parser adapters ([`di/parsers/`](../document-intelligence/di/parsers/))

Both real parsers — **Docling** and **MinerU** — are **not in-process libraries**; they're HTTP clients calling sidecar containers (`docling-serve` at `:5001`, a custom `mineru-api` container). This is why the registry's "lazy import" pattern matters: parser classes are cheap to instantiate (just an HTTP client wrapper), and `is_available()` only checks whether the relevant URL is configured — heavy ML weights and torch never load into the DI process itself.

Both adapters normalize into the same intermediate type, `RawBlock`:

```python
page: int; bbox: Bbox; text: str; kind: BlockKind  # HEADING|PARAGRAPH|LIST_ITEM|CAPTION|
source: str                                         # IMAGE|TABLE|FORMULA|FOOTNOTE|HEADER|FOOTER|OTHER
raw_level: Optional[int]; font_size: Optional[float]
is_bold: bool; confidence: float; extra: dict
```

- **Docling** (`di/parsers/docling/parser.py`) — `POST {DI_DOCLING_SERVE_URL}/v1/convert/file` with `do_ocr=false` (DI handles OCR itself), `do_table_structure=true`. Parses the flat `texts[]`/`tables[]`/`pictures[]` arrays in Docling's JSON, mapping its `label` field to `BlockKind` (`section_header`→HEADING, `picture`→IMAGE, etc.) and converting its `{l,t,r,b,coord_origin}` bbox format (which can be bottom-left or top-left origin) into normalized top-down space. Heading confidence 0.85, everything else 0.7.
- **MinerU** (`di/parsers/mineru/parser.py`) — `POST {DI_MINERU_API_URL}/file_parse` with `backend` (`pipeline`=CPU or `hybrid-auto-engine`=GPU) and `parse_method` (`auto` or `txt` to skip OCR). Walks the nested `pdf_info[].para_blocks[]` "middle JSON" format, recursing into child `captions`/`footnote` fields to emit separate `CAPTION` blocks. Same confidence scheme as Docling.

Per-parser timeouts are generous and independent: Docling 600s, MinerU 900s, geometry 120s — textbook-sized PDFs are slow to parse and the service is built around that reality rather than fighting it.

### 2.5 OCR fallback ([`di/ocr/tesseract/ocr.py`](../document-intelligence/di/ocr/tesseract/ocr.py))

OCR is the expensive last resort and is page-scoped, not document-scoped: a page only goes through Tesseract if its individual `char_count < DI_OCR_TRIGGER_CHARS_PER_PAGE` (default 50) — so a mostly-digital book with three scanned plate pages only pays the OCR cost on those three pages. Weak pages are rendered at `DI_RENDER_DPI` (200) via `page.get_pixmap()`, then run through `pytesseract.image_to_data()` (word-level boxes + confidences, normalized from Tesseract's 0–100 scale to `[0,1]`). Each recovered word becomes its own `RawBlock(source="tesseract")`.

### 2.6 Fusion — where multi-source evidence becomes one answer

This is the most algorithmically dense part of the service, and the part most worth understanding if you're debugging a misdetected chapter.

**Heading fusion** ([`di/fusion/headings/fuse.py`](../document-intelligence/di/fusion/headings/fuse.py)) combines four independent evidence sources per the module's own docstring: parser-classified `HEADING` blocks, PyMuPDF font-size outliers, numbering-pattern hits inside ordinary paragraph blocks (catches headings a parser mis-classified as body text), and OCR text matched against numbering patterns. The pipeline:

1. **Candidate gathering** — direct heading blocks, plus paragraph blocks ≤120 chars whose text matches a numbering pattern (`parse_numbering()`), with a guard against false positives: a bare digit token >50 (e.g. "118") is rejected as a page number unless followed by real title text. A third pass treats any PyMuPDF paragraph block with `font_size ≥ median_body_font_size × 1.25` and ≤140 chars as a heading candidate too (confidence 0.55).
2. **Cross-source dedupe** (`_dedupe`) — per page, greedily clusters candidates where `_is_same_heading()` is true: either bbox IoU ≥ 0.4, *or* RapidFuzz `token_set_ratio` ≥ 90 on normalized text. The cluster's representative is whichever candidate has the highest confidence; the merged heading's `sources` list records every parser that agreed.
3. **Split chapter-title merge** (`_merge_split_chapter_titles`) — many textbooks render a chapter opener as two consecutive large-font lines ("Chapter 2" / "Software Processes"). The code detects this specific pattern (bare `Chapter|Part N` token immediately followed by an unnumbered heading at the same level, same page) and joins them into `"Chapter 2: Software Processes"`.
4. **Cross-page dedupe** (`_cross_page_dedupe`) — a TOC entry and its actual chapter heading produce two near-identical candidates on different pages. Grouped by `(level, normalized title, numbering)`; when numbering is present and a group has >1 member, only the *last* occurrence (by page, then y) survives — the TOC entries are discarded. Unnumbered headings ("Summary", "Introduction") are deliberately exempt, since those legitimately repeat across chapters.
5. **Level resolution** (`_resolve_level`) — priority order is numbering depth (e.g. `"1.2.3"` → depth 3) → parser's native `raw_level` → per-page font-size rank (largest unique size on the page = level 1) → a safe default of level 2.
6. **Confidence** (`_heading_confidence`) is a weighted sum, config-tunable:
   ```
   agreement   = min(1.0, len(sources) / 2.0)     # 2+ independent sources → 1.0
   numbering   = 1.0 if numbering parsed else 0.0
   geometry    = 1.0 if font_size known else 0.5
   confidence  = 0.4·agreement + 0.3·numbering + 0.3·geometry
   ```
   (weights are `DI_HEADING_AGREEMENT_WEIGHT` / `_NUMBERING_WEIGHT` / `_GEOMETRY_WEIGHT`, all env-configurable.)

**Figure linking** ([`di/fusion/figures/link.py`](../document-intelligence/di/fusion/figures/link.py)) pairs each `IMAGE` block with the nearest `CAPTION` block on the *same page* that **horizontally overlaps** it. Vertical offset relative to a quarter of the image's height decides `caption_position`: `below` if the caption center sits past `image_center_y + h/4`, `above` if before `image_center_y - h/4`, otherwise `inside`. A caption is recognized either by being parser-tagged `CAPTION` or by regex-matching a figure-label prefix (`^(fig(?:ure)?|illustration)\.?\s*([0-9A-Z][.\-0-9A-Z]*)`). Orphan captions (a "Figure 2.1" label with no nearby image — common when a parser missed the image) still become `Figure` records, just with lower confidence (0.4) and no `caption_position`.

**Reading order** ([`di/fusion/reading_order/order.py`](../document-intelligence/di/fusion/reading_order/order.py)) detects two-column layouts (common in textbooks) by splitting blocks at the median x-center; if both the left and right buckets hold ≥20% of the page's blocks, each column is sorted independently (top-to-bottom, then left-to-right within a line) and concatenated left-then-right. Otherwise it falls back to a flat `(y, x)` sort. The column boundary itself has a 5%-of-page-width tolerance band.

### 2.7 Semantics — turning headings into structure

**Topic tree** ([`di/semantics/topic_tree/builder.py`](../document-intelligence/di/semantics/topic_tree/builder.py)) is a classic stack-based tree build over the now-deduplicated, reading-order-sorted heading list: pop ancestors whose level is `≥` the incoming node's level, attach as a child of whatever remains on the stack (or as a new root). Each node's `span_end` is closed by scanning forward for the next heading at the **same or shallower** level and using its start as this node's end; the last node in the document closes at `page_count`. Node IDs always reuse the originating heading's stable hash rather than minting new ones — the code comment notes this is specifically to avoid duplicate-key collisions when a document reuses numbering (e.g., two different parts both having a "1.1").

**Chapter cuts** ([`di/semantics/chapter_cuts/cutter.py`](../document-intelligence/di/semantics/chapter_cuts/cutter.py)) flatten the topic tree at a single "chapter level," chosen by `_pick_chapter_level()`: prefer level 1 if it has ≥2 nodes (typical "Chapter N" books), else level 0 (parts), else level 2 (flatter section-only books), else whichever level is most populated. Page ranges are simply *start of this chapter → (start of next chapter − 1)*, clamped to `[start_page, page_count]` for the last chapter. Each cut also carries a flattened list of every descendant topic-node ID, which is the handle downstream consumers use to pull all content belonging to that chapter.

### 2.8 Confidence aggregation ([`di/confidence/scorer.py`](../document-intelligence/di/confidence/scorer.py))

Per-class confidence is just the mean of that class's individual confidences (headings, figures, topic tree nodes via recursive walk, chapter cuts). Overall confidence averages the per-class scores, **excluding** any class that's empty (e.g., a book with no figures doesn't get penalized in `overall` for having a `figures` score of 0).

### 2.9 Orchestration & engine comparison ([`di/services/analyzer.py`](../document-intelligence/di/services/analyzer.py))

Parsers genuinely run **in parallel**, via `ThreadPoolExecutor(max_workers=len(parsers))` — each one is I/O-bound (an HTTP call to a sidecar) so this is a real concurrency win, not just structure. A standout endpoint is `/compare-engines`, which runs every available parser but **skips fusion entirely**, returning raw per-engine heading/figure lists side by side plus a pairwise **Jaccard similarity** on `(page, normalized_title)` tuples — a direct, numeric answer to "how much do Docling and MinerU agree on this book's structure," useful for evaluating parser quality on a new textbook before trusting it.

### 2.10 The wire contract

`AnalyzeResponse` (`di/schemas/analyze.py` and friends) is the one thing this service promises never to break:

```jsonc
{
  "document": { "document_id", "file_name", "content_hash", "page_count",
                 "has_text_layer", "avg_chars_per_page", "is_likely_scanned",
                 "parsers_used", "ocr_used", "elapsed_ms" },
  "headings":      [{ "id", "level", "title", "numbering", "span", "confidence", "sources" }],
  "figures":       [{ "id", "label", "caption", "image_span", "caption_span",
                       "caption_position", "confidence", "sources" }],
  "tables":        [{ "id", "label", "caption", "span", "rows", "cols", "confidence", "sources" }],
  "topic_tree":    [{ "id", "title", "numbering", "level", "span_start", "span_end",
                       "children": [...], "confidence", "heading_id" }],
  "chapter_cuts":  [{ "id", "title", "numbering", "start_page", "end_page",
                       "span_start", "span_end", "children": [<topic-node-ids>], "confidence" }],
  "confidence":    { "overall", "headings", "figures", "topic_tree", "chapter_cuts" },
  "engines":       [{ "name", "available", "role", "version" }]
}
```

All IDs are deterministic: `stable_id(prefix, *parts)` is `sha1("|".join(parts))[:10]`, so re-analyzing the same PDF produces byte-identical IDs — a quiet but important property for caching and for diffing re-parses. Note `tables[].rows/cols` are currently always 0 — span detection works, cell-level extraction is an explicit Phase 2 gap.

### 2.11 Configuration reference

| Variable | Default | Effect |
|---|---|---|
| `DI_MAX_UPLOAD_SIZE` | 200 MB | Hard reject above this |
| `DI_DOCLING_ENABLED` / `DI_MINERU_ENABLED` / `DI_TESSERACT_ENABLED` | `true` | Advisory — registry still probes real availability |
| `DI_DOCLING_SERVE_URL` / `DI_MINERU_API_URL` | unset | No URL = parser reports unavailable, never crashes the request |
| `DI_MINERU_BACKEND` | `pipeline` | `pipeline` (CPU) vs `hybrid-auto-engine` (GPU) |
| `DI_MINERU_PARSE_METHOD` | `auto` | `auto` vs `txt` (skip OCR inside MinerU, faster for digital books) |
| `DI_OCR_TRIGGER_CHARS_PER_PAGE` | 50 | Per-page threshold that triggers Tesseract |
| `DI_RENDER_DPI` | 200 | Rasterization DPI feeding Tesseract |
| `DI_HEADING_AGREEMENT_WEIGHT/_NUMBERING_WEIGHT/_GEOMETRY_WEIGHT` | 0.4/0.3/0.3 | Heading confidence formula weights |
| `DI_INTERNAL_SECRET` | unset | If set, every route but `/health`/`/ready` requires `X-Internal-Secret` (constant-time compare) |

### 2.12 Explicit non-goals (from the README)

DI does not own users, decks, cards, or chapters in any database; does not persist anything beyond the per-request scratch dir; and does not call an LLM. Roadmap: Phase 2 = better cross-page figure ownership, table cells, formulas; Phase 3 = *optional* LLM disambiguation for low-confidence cases only; Phase 4 = async jobs + content-hash result caching; Phase 5 = DOCX/PPTX/HTML/image input.

---

## 3. Backend — the textbook pipeline and system of record

[`backend/`](../backend) is the FastAPI + SQLAlchemy + Alembic service that owns every durable fact about a user's library. It's organized into `app/modules/tb/` (the textbook pipeline) and `app/modules/core/` (learner identity), plus shared taxonomy routes at the app root.

### 3.1 Data model

```
Learner (core.learners) ─┬─ LearnerProfile (1:1)
                          ├─ Area ──┬─ Topic ──┬─ Book ──┬─ Chapter (self-referential tree)
                          │         │          │         ├─ Cut
                          │         │          │         ├─ Card
                          │         │          │         ├─ Margin
                          │         │          │         └─ BookTree (1:1, JSONB)
                          │         │          │
Template (cuts_data JSONB, reusable region presets — not tied to any one book)
```

**Book** — title/author/description/`type`, `file_path`/`file_name` (local or GCS), `total_pages`, `file_size`, cached `chapter_count`/`card_count`, `learner_id` FK (nullable — supports legacy/public books), `topic_id` FK into the taxonomy.

**BookTree** — the newest model, one JSONB document per book (`tree_json`), unique on `book_id`. Cached `node_count`/`block_count`/`figure_count` for cheap UI badges, a `status` (`parsing`/`ready`/`error`), `detection_method`/`detection_confidence` for a diagnostics panel, an **optimistic-lock `version` integer** for concurrent editor saves, and `gen_prefs` (JSONB) remembering the last deck-generation preferences so the UI reopens where the user left off.

**Chapter** — self-referential (`parent_id`) hierarchy with `level` (0=Chapter/Part … 3=Topic), `start_page`/`end_page`, `confidence`, `source` (`embedded`|`regex`|`layout`|`chapter_page`|`manual`), `status`, `verification_status`, `excluded`/`exclusion_reason` (e.g. auto-excluding a detected preface or index), and its own `topic_tree_json` for in-chapter organization. Composite indexes on `(book_id, level, order)` and `(book_id, parent_id)` keep tree-rebuild queries cheap.

**Cut** — a rectangular, normalized-`[0,1]` region on one PDF page (plus `absolute_y`/`absolute_height` for continuous-scroll positioning across pages). `section_type` is `front`/`back`/`exclude`; `section_order` is the pairing key that lets multiple `front` cuts on different pages combine with their matching `back` cuts into one card. `origin_module` records provenance (`manual`, `auto-cutter`, `cv-advanced`, `ankify`, `pdf-cutter`, `tree-cutter`) and `extra_metadata` (JSONB, column name `metadata`) carries per-module extras like the tree-cutter's `deck_path`/`card_index`. PostgreSQL 18 features are used directly: `cuts_data` on `Template` is native JSONB with a GIN index, and `Cut`/`Chapter` both have composite B-tree indexes tuned for their actual query patterns (by page, by section order, by parent).

**Card** — `front`/`back` text, `card_type` (`basic`/`cloze`/`image_occlusion`), `source_reference` (human-readable provenance like "Chapter 3 - Cache Memory - p.42"), and `topic_key` linking back to a stable node in the owning chapter's `topic_tree_json`.

**Learner / LearnerProfile** (`core` schema) — `external_id` is the Supabase `sub` claim, the one stable cross-service identity key. `LearnerProfile` carries study-pattern fields (preferred session length, calibration error, learning-style signals) that exist in the schema but belong to a coaching layer outside this report's scope — the root README is explicit that this app only uses the "minimal auth bridge" subset of that table.

**Area → Topic → Book** is the user-facing library taxonomy (name, icon, hex color, sort order), scoped by nullable `learner_id` so legacy/global taxonomy can coexist with personal libraries.

### 3.2 Migration history (k5 → r3, current head)

The schema evolved in a legible sequence: `books`+`cuts` (basic markup) → `page_margins`+`cut_templates` → `chapters` (flat, then self-referential, then leveled/indexed) → `areas`+`topics` (taxonomy) → continuous-scroll cut coordinates → PostgreSQL 18 upgrade → universal-cuts columns (`section_type`/`origin_module`/`metadata`/`version`) → `cards` table → chapter workspace fields (`topic_tree_json`, `processing_status`) → **`core` schema with `learners`/`learner_profiles`** → `learner_id` ownership FKs retrofitted onto `books`/`areas`/`topics` → **`book_trees`** (the new tree-cutter's storage) → `gen_prefs` on `book_trees` (current head, `r3s4t5u6v7w8`). Reading the chain in order tells the project's own story: it started as a flat cutting tool, grew a chapter concept, then a multi-tenant identity layer, and most recently a structured-tree replacement for the original cutting approach.

### 3.3 Book upload & storage

`POST /books/` sanitizes the filename (`[^\w\s.\-]` → `_`), rejects non-PDF/oversized files, resolves the caller's `Learner` (upserting on first JWT-authenticated request — there's no separate signup step), and hands the file to `StorageService.save_upload()`. Storage is environment-aware: locally it's just `UPLOAD_DIR/books/{uuid}.pdf`; in production (`GCS_BUCKET_NAME` set) the same call also uploads to GCS. The recurring pattern across *every* PDF read in the codebase is `ensure_local(file_path)` — download from GCS to local disk if the local copy is missing, otherwise no-op — which is what lets a stateless Cloud Run instance with ephemeral disk transparently re-fetch a book it doesn't currently have cached. `STORAGE_EMULATOR_HOST` lets the same code path run against `fake-gcs-server` in Docker Compose for local dev parity.

### 3.4 Two generations of "cutting"

This is the most important structural fact about the backend: **there are two parallel pipelines for turning a PDF into structure**, an older bottom-up one still in production and a newer top-down one that's actively replacing it. Both are deliberately **deterministic — no LLM calls anywhere in `tb` core** (this is stated as an explicit rule in the tree-parser's own docstring, not just an emergent property).

#### 3.4.1 Legacy: ChapterDetector + AutoCutter + CV-Cards

`ChapterDetector` ([`chapter_detector.py`](../backend/app/modules/tb/services/chapter_detector.py)) runs up to five stages, stopping early once confidence is high enough:

1. **Embedded PDF outline** (confidence 0.95) — `fitz.Document.get_toc()`, i.e. the PDF's own bookmarks, when present.
2. **Regex TOC extraction** (0.85) — scans the first ~50 pages for a literal "Table of Contents," then parses dotted-leader lines (`"1.2.3 Title ... 42"`).
3. **Layout-based detection** (0.65) — font-size deltas and bounding-box clustering.
4. **Chapter-page scan** (0.5–0.8) — regex sweep for `"Chapter X:"`/`"Part II:"`/`"Unit 1"` patterns across every page.
5. **Font-size analysis** (0.4–0.7) — supplementary multi-level inference when only flat level-0 chapters were found.

`AutoCutter` ([`auto_cutter.py`](../backend/app/modules/tb/services/auto_cutter.py)) then turns detected headings into actual `Cut` rows: pairs each heading region with the content block beneath it (`front`/`back`), with an optional **learned CV step** — the UI lets a user draw example regions, and `/auto-cutter/learn` trains lightweight visual heuristics (font, boldness, whitespace, indentation, alignment) from those examples for that specific book. `CVCardsEngine` (behind `/cv-cards/`) is the standalone version of that same visual-reasoning approach, producing a detailed feature breakdown per candidate heading (font-size ratio, bold flag, whitespace above/below, block isolation, indentation, alignment) — useful when a book's typography defeats the plain heuristics.

#### 3.4.2 Current: the tree-cutter

The tree-cutter ([`tree_parser.py`](../backend/app/modules/tb/services/tree_parser.py), `tree_assembler.py`, `tree_post_processor.py`, `tree_cut_drafter.py`) is a ground-up rewrite for **digital, selectable-text PDFs** that explicitly rejects the old bottom-up approach. Its own docstring states the rationale: *"the old auto-cutter reconstructed structure bottom-up from fragile font-size deltas and whitespace-valley detection, so boundaries drifted. This parser is top-down: it builds the hierarchy spine from the PDF's own embedded outline/TOC first (deterministic), pinpoints each heading's exact position, assembles a nested tree, and only then extracts per-section content."*

The pipeline, concretely:

1. **Spine first** — reuses `ChapterDetector` to get the embedded-outline-first chapter/section skeleton, then locates each heading's exact on-page position via fuzzy text matching (RapidFuzz, acceptance threshold 75) against the actual page content — an *anchor*.
2. **BIO tagging** — every text block on every page gets tagged with a sequence-labeling scheme borrowed from NLP (`topic_tree_models.BlockTag`): `B-H1`…`B-H4` (heading begins at level 1–4), `B-BODY`/`I-BODY` (paragraph begin/continuation), `B-LIST`, `B-FIGURE_CAPTION`, `B-TABLE_CAPTION`, plus non-content tags `HEADER`/`FOOTER`/`PAGE_NUMBER`/`EXCLUDE` for running headers and page furniture (detected via `auto_cutter_page.detect_header_footer_bands()`).
3. **Tree assembly** ([`tree_assembler.py`](../backend/app/modules/tb/services/tree_assembler.py)) — a pure stack-based walk over the tagged blocks: a `B-H{n}` tag pops the stack until it finds a parent at a shallower level and opens a new child node there; body/list/caption tags attach as `ContentBlock`s to whatever node is currently on top of the stack; header/footer/page-number/exclude tags are dropped. The stack invariant guarantees a structurally valid tree by construction.
4. **Post-processing passes** ([`tree_post_processor.py`](../backend/app/modules/tb/services/tree_post_processor.py)) — three deterministic cleanup passes: (a) **figure resolution**, matching "Figure X.Y" text references to physically detected images and attaching them to the owning node; (b) **ALU (Atomic Learning Unit) merging** — joins a paragraph ending in a colon with the list that follows it, re-joins continuation blocks that got artificially split at a parsing window boundary, and enforces min/max token bounds per merged unit; (c) **orphan promotion** — content appearing before the first heading gets parked under a synthetic "Frontmatter" node instead of polluting the tree root.
5. **Storage** — the resulting `KnowledgeTree` JSON (root → children → `content_blocks`, each block carrying `page_index` + a normalized bbox) is the literal payload of `BookTree.tree_json`. The frontend reads and writes this document **wholesale**, with `BookTree.version` as an optimistic-concurrency guard against two simultaneous editor sessions clobbering each other.

The tree-cutter and the legacy auto-cutter are **additive, not a hard cutover**: old routes (`/auto-cutter/`, `/pdf-cutter/`) still work, and they write `Cut` rows tagged with their own `origin_module`, so re-running one pipeline never silently deletes cuts the other pipeline produced.

### 3.5 From tree to flashcards — the pedagogical model

`tree_cut_drafter.py` ([source](../backend/app/modules/tb/services/tree_cut_drafter.py)) derives draft `Cut` rows from a `KnowledgeTree` so the existing Anki export code needs no changes. Its docstring states the underlying instructional-design intent directly: *"the front is a short recall cue that makes the learner strain for ~2 minutes; the back is the **large** highlighted PDF region (shown in spatial context), plus its clean text. Cards are NOT atomic facts — backs are whole passages."* This is the **pretesting effect / productive-failure** model from learning science — deliberately forcing retrieval struggle before revealing a full-context answer, rather than the flashcard convention of one atomic fact per card.

Card generation is preference-driven (`DeckPrefs`, persisted as `BookTree.gen_prefs`):

- `card_types` — `pretesting_region` (front = recall cue, back = a testable text block's region + clean text), `figure` (front = caption cue, back = the figure image), `heading_qa` (front = `"What is <heading>?"`, back = the section's opening content).
- `front_mode` — `heading` (bare heading text) or `heuristic` (heading + first-line lead-in); `llm` mode is explicitly reserved for "Phase 3" and not implemented — the one place an LLM is even *discussed* in the core pipeline, and it's still future work.
- `subdeck_level` — how the tree path maps to Anki's `::`-delimited subdeck hierarchy: `flat`/`chapter`/`section`/`full`.

Each drafted cut stores `deck_path` and `card_index` in its `extra_metadata`, and is tagged `origin_module="tree-cutter"` — so regenerating drafts cleanly replaces only the tree-cutter's own prior output, never a user's manual cuts.

### 3.6 Anki deck assembly ([`anki_builder.py`](../backend/app/modules/tb/services/anki_builder.py))

Two fixed `genanki` model IDs (`1607392319` text, `1607392320` image) are hardcoded specifically so re-importing a regenerated deck doesn't create duplicate note types in a user's real Anki collection. Per cut, the pipeline renders the PDF region to PNG via PyMuPDF at `ANKI_EXTRACT_DPI=200`, trims surrounding whitespace by pixel-density analysis, adds a styled rounded border, and — if a card's content spans multiple page-cuts — stitches the images vertically with a gap. `generate_mega_deck()` builds nested subdecks (`BookTitle::Chapter::Section`) according to `hierarchy_mode`, and the deck can either be downloaded as a `.apkg` or pushed live into a running desktop Anki via **AnkiConnect** (`localhost:8765`) if the frontend detects it's reachable.

### 3.7 PDF rendering

`GET /pdf/books/{id}/pages/{page}` renders a page to PNG via PyMuPDF (`zoom = dpi/72`, `fitz.Matrix(zoom,zoom)`, `page.get_pixmap()`), ETag-cached by content MD5. Every handler calls `ensure_local()` first — the root README's terse reminder ("call `ensure_local()` before PDF reads") is this exact GCS-fallback pattern, repeated consistently across the codebase rather than abstracted into a decorator.

### 3.8 Document-intelligence integration — current reality

This is worth stating precisely, because the DI service's own README and the backend's actual call sites tell two slightly different parts of the same story. DI is **built, stable, and reachable**, but it is **not yet the production parser for the main book pipeline** — `chapter_detector.py` contains an explicit comment that DI-based detection *"is intentionally not run here — it is owned by the separate `document-intelligence` service"*, and the tree-cutter likewise runs its own self-contained PyMuPDF-based parsing rather than calling out to DI.

What *is* wired up today are two specific, narrower integrations:

- `POST /chapters/compare-engines` — proxies straight to DI's `/compare-engines`.
- `POST /di/parse` ([`di_parse.py`](../backend/app/modules/tb/api/di_parse.py)) — a standalone, book-record-free endpoint built for a **parser-evaluation UI**: it forwards a raw upload to DI's `/analyze-document` in **strict mode** (`parsers=["docling","mineru"]`, `enable_ocr_fallback=false`, `include_per_engine_headings=true`), separately re-fetches each parser's *raw* untransformed payload directly from `docling-serve`/`mineru-api` (bypassing DI's own fusion, for side-by-side comparison), and hard-fails with HTTP 422 if either required parser is missing or errored rather than silently falling back. It returns fused + per-engine topic trees, raw parser payloads, and even synthesizes comparable Markdown from each engine's blocks.

In short: DI exists today as a **parser quality/evaluation tool surfaced in the frontend**, not yet as the book-ingestion engine. That's a deliberate, legible mid-migration state, not an oversight — the DI service's wire contract was built stable specifically so the backend's primary pipeline can adopt it later without a breaking change on either side.

### 3.9 Auth & ownership

JWT verification (`app/auth/dependencies.py`) supports Supabase's hosted RS256 (JWKS), local Supabase CLI's HS256 (shared secret), and a non-production test-bypass token. `Actor` is an immutable dataclass straight off the JWT claims (`sub`, `email`, `role`, and an `is_admin` flag sourced from `app_metadata.role` — deliberately **not** stored in the application database, so privilege escalation can't happen via a normal DB write). `resolve_learner()` upserts a `Learner` row keyed on `external_id` (the JWT `sub`) on first authenticated request — there is no separate registration endpoint. Ownership is enforced by comparing `learner_id` on `Book`/`Area`/`Topic`, with everything else (`Chapter`, `Cut`, `Card`) inheriting ownership transitively through its parent `Book`.

---

## 4. anki-svc — the real Anki core, multi-tenant

[`anki-svc/`](../anki-svc) exists because of one hard constraint stated directly in its module docstring: *"an Anki `Collection` is a SQLite-backed, single-writer object, and pylib ties a collection to the OS thread that opened it."* Rather than reimplementing spaced repetition or fighting Anki's threading model from inside an async API, this service wraps the real `anki` PyPI wheel (the actual Rust core Anki desktop uses) and builds the multi-tenant orchestration Anki itself doesn't provide.

### 4.1 Thread affinity → one executor per collection

[`session.py`](../anki-svc/app/collection/session.py) solves the threading constraint directly: every `CollectionSession` owns a dedicated `ThreadPoolExecutor(max_workers=1)`. The `anki.Collection` is opened on that single thread, and *every* subsequent operation against it is submitted to the same executor — which simultaneously satisfies Anki's thread-affinity requirement and gets free serialization of access, since a 1-worker executor is inherently a queue.

### 4.2 Per-user locking + LRU eviction

`CollectionManager.run(user_id, fn)` is the single funnel every endpoint goes through: it acquires an `asyncio.Lock` scoped to that `user_id` (`locks.py`, guarded by its own lock to make lock-creation itself race-free), then fetches-or-opens that user's `CollectionSession` and runs `fn` on it. Open sessions live in an `OrderedDict` acting as an LRU cache, capped at `MAX_OPEN_COLLECTIONS` (default 50); going over capacity evicts the least-recently-used session first — closing its executor and flushing its collection file to storage — *before* opening the requested one. The code's own comment is candid about the current limitation: this lock is **in-process only**, correct for a single backend instance, and will need a cluster-wide lock (Postgres advisory lock or Redis TTL, per the referenced migration plan) before multi-instance production deployment.

### 4.3 Storage — local now, GCS scaffolded but not implemented

Each user's collection lives at `{DATA_DIR}/collections/{user_id}/collection.anki2`. `storage.py` defines exactly the two extension points a GCS-backed implementation would need — `ensure_local(user_id)` (download if a cold instance is missing the file) and `flush(user_id)` (upload after close) — but today, if `GCS_BUCKET_NAME` is set, the service just **logs a warning and uses local disk anyway**. This mirrors the backend's storage abstraction in shape but is explicitly behind it in completeness.

### 4.4 Notes, decks, and the FSRS review loop

Note creation (`POST /notes/add`) resolves a notetype by name (`col.models.by_name()`), creates a note, sets fields by name (no validation beyond what Anki itself enforces), auto-creates the target deck if it doesn't exist (`col.decks.id()`), and adds it — a single note can yield multiple cards depending on the notetype (e.g. "Basic (and reversed card)"). Review uses Anki's **v3 scheduler with FSRS** (Free Spaced Repetition Scheduler) baked into the compiled Rust core — there's no endpoint to tune FSRS weights; whatever ships in the `anki` wheel is what runs. `GET /review/next` calls `col.sched.get_queued_cards()` for the next due card, renders its question/answer via Anki's own HTML/LaTeX/MathJax-aware template engine, and returns FSRS's own interval-based button labels (e.g. `"<1m"`, `"10m"`, `"1d"`, `"4d"`) for again/hard/good/easy. `POST /review/answer` re-validates the card is still at the queue head, then calls `col.sched.build_answer()` + `answer_card()` — the actual interval math is entirely Anki's, not reimplemented here.

### 4.5 Export

`POST /export/apkg` is a thin, direct passthrough to `col.export_anki_package(with_scheduling=True, with_media=True, legacy=False)`, streamed back with a `Content-Disposition` header and cleaned up via a `BackgroundTask` after the response sends. No custom restructuring happens here — deck/card shaping is the backend's job (`anki_builder.py`), not this service's.

### 4.6 Auth

Three tiers, checked in order: (1) in non-production, an `X-Debug-User` header is honored directly — no Supabase secret needed for local dev; (2) a Supabase JWT's `sub` claim, HS256-verified against `SUPABASE_JWT_SECRET` when set; (3) a `"dev-user"` fallback in non-production. The JWT `sub` is used verbatim as the `user_id` partition key for collection storage throughout.

### 4.7 What's explicitly not built yet

The service's own README is unusually direct about scope: no proto bridge yet for the ported Svelte `ts/` reviewer components (today's JSON endpoints "prove the loop" but aren't the final UI contract), no GCS storage, no cluster-wide lock, no media serving, no sync, and only a small slice of Anki's ~245-RPC surface is exposed. This is Phase 1/2 of a documented migration plan, not a partial accident.

---

## 5. Frontend — the authoring workspace

The textbook pipeline lives under `frontend/src/routes/(app)/tb/books/[id]/`, structured as a sequence of workspace screens rather than a single wizard, all sharing one SSR-loaded layout (`+layout.server.ts` parallel-fetches the book, its cuts, its chapter tree, and chapter stats, with a private-API-first/public-API-fallback retry for resilience during SSR).

| Screen | Purpose |
|---|---|
| `tree/` | Visual editor for the hierarchical chapter/section tree — expand/collapse, drag-reorder, rename, exclude nodes, with a PDF preview pane synced to the selected node |
| `chapter-splitter/` | Adjust auto-detected chapter page boundaries by hand |
| `pdf-cutter/` | Manually draw `front`/`back` cut rectangles on rendered PDF pages |
| `auto-cutter/` | Review/accept AI-proposed cut regions instead of drawing them |
| `chapter/[chapterId]/` | Per-chapter workspace: metadata, card list (add/edit/delete), in-chapter topic tree, re-split/re-extract actions |
| `splits/` | Gallery of all chapters with per-chapter and bulk (split-all, ZIP-download-all) actions |
| `anki-builder/` | Final step — pick a hierarchy mode (`flat`/`by_chapter`/`by_section`), name the deck, download `.apkg`, or push directly into a running desktop Anki if it pings `localhost:8765` (AnkiConnect) |

All of these talk **only to the backend** (`VITE_API_URL`, port 8039) — the frontend never calls `anki-svc` (port 8060) directly; deck building today goes through the backend's `genanki`-based `anki_builder.py`, not through the anki-svc collection API. State for the active book (tree, cuts, current pipeline step, export config) lives in a Svelte store (`lib/tb/stores/bookWorkspace.ts`) that the workspace layout and all child routes share.

---

## 6. Cross-cutting design principles

A few decisions recur across all four services strongly enough to call out explicitly, because they explain *why* the system is shaped the way it is:

1. **Determinism in the core path, LLMs only as an opt-in escape hatch.** Every parsing/cutting algorithm described above — DI's fusion, the backend's `ChapterDetector`/`AutoCutter`/tree-cutter — is regex, geometry, and font-metric heuristics, not model inference. The tree-cutter's docstring states this as a rule ("tb core forbids LLMs"), and every place an LLM is mentioned (DI Phase 3 disambiguation, `front_mode="llm"` in deck prefs) is explicitly deferred to a *future* phase, never the current path. The practical effect: results are reproducible, debuggable from a confidence score down to the exact contributing source, and don't depend on a model API being available or affordable at ingestion time.
2. **Confidence is a first-class output, not a side note.** Headings, figures, topic-tree nodes, and chapter cuts all carry a `[0,1]` confidence and a `sources` provenance list. This turns "did the parser get this right" from a binary question into something a UI can visualize (e.g., flag low-confidence chapter boundaries for manual review) and something `/compare-engines` can turn into a hard numeric agreement score between parsers.
3. **Content-addressed, stable IDs everywhere.** DI's SHA-256 document hash and SHA-1-derived block/heading/node IDs mean the same PDF analyzed twice produces byte-identical structural IDs — a precondition for the caching DI's roadmap promises, and already useful today for idempotent re-analysis.
4. **Hard service boundaries enforced by what each service is *forbidden* to own**, not just what it does: DI never persists or makes deck decisions; anki-svc never makes business/card-shaping decisions, only encodes notes/scheduling into a real Anki collection; the backend never embeds Anki's Rust core or heavy ML directly. Each boundary is justified by a real constraint (Anki's thread/license model for anki-svc; torch/model weight isolation for DI).
5. **Local/production parity through storage abstraction, not environment-specific code paths.** `ensure_local()` (backend) and its less-finished mirror in anki-svc, plus `fake-gcs-server` in Docker Compose, mean the same upload/read code runs unmodified against local disk in dev and GCS in production.
6. **Additive migrations over hard cutovers.** The tree-cutter shipped alongside the legacy auto-cutter rather than replacing it outright; both write `Cut` rows distinguished by `origin_module`, so adopting the new pipeline on a given book never destroys what the old one produced.

---

## 7. Current state — what's real vs. scaffolded

| Capability | Status |
|---|---|
| PyMuPDF geometry baseline, font/scan heuristics | **Production**, used by every pipeline |
| Legacy `ChapterDetector` (5-stage) + `AutoCutter` + CV-Cards | **Production** — today's default book pipeline |
| Tree-cutter (top-down, BIO-tagged, ALU-merged) | **Production for digital-text PDFs** — the active replacement path |
| Anki deck export (`.apkg`, AnkiConnect push) | **Production**, via `genanki` in the backend |
| `document-intelligence` service (Docling+MinerU+Tesseract fusion) | **Built and stable**, but used today only via `/chapters/compare-engines` and the `/di/parse` parser-evaluation endpoint — **not** the default book-ingestion path yet |
| `anki-svc` (multi-tenant real-Anki-core collections, FSRS review) | **Phase 1** — works single-instance/local-disk; frontend doesn't call it yet for the main study loop |
| DI result caching / async jobs | Not implemented (DI Phase 4) |
| DI table cell extraction, formula handling | Not implemented (DI Phase 2) |
| LLM-assisted disambiguation or card fronts | Not implemented anywhere — explicitly deferred (DI Phase 3 / deck-prefs `front_mode="llm"`) |
| anki-svc GCS storage, cluster-wide lock, media sync | Stubbed, not implemented (anki-svc Phase 2) |
| "AI tree fronts" endpoint | Returns HTTP 503 by design in this build (per root README) |

---

## 8. Glossary

- **Cut** — a normalized rectangular region on one PDF page, tagged `front`/`back`/`exclude`, that becomes one side of a flashcard.
- **BookTree / KnowledgeTree** — the tree-cutter's JSONB document: a recursive node tree (chapter→section→subsection) where each node owns typed `content_blocks` (paragraph/figure/table/code/list/definition/theorem/proof/example), each with a page index and normalized bbox.
- **BIO tagging** — sequence-labeling scheme (borrowed from NLP) the tree-cutter uses to classify each text block as the Beginning or Inside of a heading/body/list/caption span, or a non-content tag (header/footer/page-number/exclude).
- **ALU (Atomic Learning Unit)** — the tree-cutter's merged content unit after joining dangling/continuation blocks and enforcing token-count bounds.
- **Pretesting / productive failure** — the learning-science model behind `tree_cut_drafter.py`'s card design: a short recall cue as the front, a large, whole, in-context passage as the back — deliberately not atomic-fact cards.
- **FSRS** — Free Spaced Repetition Scheduler, the modern scheduling algorithm built into Anki's Rust core and used unmodified by anki-svc.
- **Chapter cut** (DI's term) — a page-range derived from the topic tree at a chosen "chapter level," distinct from the backend's `Cut` model (a flashcard region) despite the name overlap.
