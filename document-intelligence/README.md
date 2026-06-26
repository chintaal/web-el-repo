# Document Intelligence

A standalone service that turns raw documents into stable, structured knowledge — the upstream brain that feeds the Textbook Tools backend with chapters, topic trees, figures, and cuts.

> **Status:** Phase 1 — Docling, MinerU, Tesseract, PyMuPDF + deterministic fusion.

---

## Why a separate service

The backend (`backend/`) owns *users, chapters, decks, cards, jobs, metadata*. It does **not** own document understanding any more — that lives here.

```
┌──────────────┐  HTTP   ┌────────────────────────┐
│   backend    │◄──────►│ document-intelligence  │
│  (FastAPI)   │  :8040 │ (FastAPI, this service)│
└──────────────┘         └────────────────────────┘
```

Benefits:

* **Reusable infrastructure** — the same engine can serve textbook ingestion, notes parsing, research parsing, course parsing, and future AI study tools.
* **Heavy ML stays isolated** — Docling + MinerU + torch live here; the backend image stays slim.
* **Stable contract** — the wire schema (Pydantic) never leaks parser-native types, so we can swap engines without touching the backend.

---

## Architecture

```
document-intelligence/
├── di/
│   ├── api/routes/        # FastAPI routes (analyze, structure, figures, …)
│   ├── ingestion/         # File intake + per-document workspaces
│   ├── parsers/           # Engine adapters
│   │   ├── docling/       # Docling adapter (lazy import)
│   │   └── mineru/        # MinerU/magic_pdf adapter (lazy import)
│   ├── ocr/tesseract/     # Tesseract fallback for scanned pages
│   ├── geometry/pymupdf/  # PyMuPDF baseline (bboxes, scan detection, font sizes)
│   ├── fusion/
│   │   ├── headings/      # Multi-source heading dedupe + level normalization
│   │   ├── figures/       # Figure ↔ caption ownership
│   │   └── reading_order/ # Column-aware sort
│   ├── semantics/
│   │   ├── topic_tree/    # Recursive topic tree
│   │   └── chapter_cuts/  # Page-range cuts for downstream deck generation
│   ├── confidence/        # Per-class + overall confidence
│   ├── services/          # Orchestrator + output builder
│   ├── schemas/           # **Public** Pydantic wire schemas
│   ├── utils/             # ids, numbering, text helpers
│   ├── config.py          # All settings (pydantic-settings)
│   ├── logging_config.py  # Noise-filtered logging
│   └── main.py            # FastAPI app
└── tests/
```

### Execution flow

```
upload PDF
   │
   ▼
ingestion (workspace + content hash)
   │
   ▼
geometry baseline ── PyMuPDF ── (bboxes, fonts, scan detection)
   │
   ▼
parsers (parallel) ── Docling, MinerU ──► RawBlock[]
   │
   ▼
OCR fallback (only if avg chars/page < threshold)
   │
   ▼
fusion ── headings + figures + reading order
   │
   ▼
semantics ── topic tree + chapter cuts
   │
   ▼
confidence aggregation + AnalyzeResponse
```

---

## API

All endpoints accept `multipart/form-data` with a single `file` field (PDF). The optional `options` field is a JSON-encoded `AnalyzeOptions`.

| Endpoint                  | Returns                                                |
|---------------------------|--------------------------------------------------------|
| `GET  /health`            | Liveness                                               |
| `GET  /ready`             | Readiness + engine availability                        |
| `GET  /engines`           | Inventory of every parser/OCR/geometry engine          |
| `POST /analyze-document`  | Full `AnalyzeResponse` (everything below)              |
| `POST /extract-structure` | Headings + topic tree only                             |
| `POST /extract-figures`   | Figures + tables only                                  |
| `POST /build-topic-tree`  | Topic tree + chapter cuts                              |
| `POST /compare-engines`   | Side-by-side parser outputs (no fusion) + agreement %  |

### `AnalyzeResponse` (canonical shape)

```jsonc
{
  "document": {
    "document_id": "…",
    "file_name": "calc.pdf",
    "content_hash": "…",
    "page_count": 412,
    "has_text_layer": true,
    "avg_chars_per_page": 1834.2,
    "is_likely_scanned": false,
    "parsers_used": ["docling", "mineru"],
    "ocr_used": false,
    "elapsed_ms": 8421.3
  },
  "headings": [
    { "id": "h_…", "level": 1, "title": "Limits", "numbering": "2",
      "span": { "page": 47, "bbox": { "x": 0.12, "y": 0.08, "w": 0.5, "h": 0.04 } },
      "confidence": 0.92, "sources": ["docling", "mineru"] }
  ],
  "figures": [ { "id": "fig_…", "label": "Figure 2.1", "caption": "…",
                 "image_span": …, "caption_span": …, "caption_position": "below",
                 "confidence": 0.84, "sources": ["docling", "pymupdf"] } ],
  "tables": [],
  "topic_tree": [ { "id": "1", "title": "Functions", "level": 1,
                    "span_start": …, "span_end": …, "children": [ … ],
                    "confidence": 0.9, "heading_id": "h_…" } ],
  "chapter_cuts": [ { "id": "cut_…", "title": "Limits", "start_page": 47,
                      "end_page": 92, "span_start": …, "span_end": …,
                      "children": ["2", "2.1", "2.2", … ], "confidence": 0.9 } ],
  "confidence": { "overall": 0.87, "headings": 0.91, "figures": 0.82,
                  "topic_tree": 0.88, "chapter_cuts": 0.86 },
  "engines": [ { "name": "docling", "available": true, "role": "parser", "version": "2.18.0" } ]
}
```

The wire contract is stable; everything else (RawBlock, parser internals, fusion logic) is free to change.

---

## Running

### Locally (without Docker)

```bash
cd document-intelligence
poetry install                       # base API + geometry
poetry install -E parsers            # +Docling +MinerU (slow first time)
brew install tesseract               # OCR fallback (optional)
poetry run uvicorn di.main:app --port 8040 --reload
```

### Docker

```bash
docker build -t textbook-document-intelligence document-intelligence
docker run --rm -p 8040:8040 textbook-document-intelligence
```

### Docker Compose

The service is wired into the project compose file. From the repo root:

```bash
make docker-up              # brings up backend + di together
curl localhost:8040/health
```

---

## Configuration

All knobs live in `di/config.py` and are loaded from environment / `.env`:

| Variable                         | Default | Purpose                                              |
|----------------------------------|---------|------------------------------------------------------|
| `DI_PORT`                        | `8040`  | HTTP port                                            |
| `DI_DEBUG`                       | `false` | Verbose logs                                         |
| `DI_ALLOWED_ORIGINS`             | `*`     | Space-separated CORS origins                         |
| `DI_TEMP_DIR`                    | `./temp`| Per-job scratch dir                                  |
| `DI_KEEP_TEMP`                   | `false` | Don't delete workspace (debugging)                   |
| `DI_MAX_UPLOAD_SIZE`             | 200 MB  | Reject larger uploads                                |
| `DI_DOCLING_ENABLED`             | `true`  | Disable a parser without uninstalling                |
| `DI_MINERU_ENABLED`              | `true`  |                                                      |
| `DI_TESSERACT_ENABLED`           | `true`  |                                                      |
| `DI_OCR_TRIGGER_CHARS_PER_PAGE`  | `50`    | Auto-OCR when avg chars/page < this                  |
| `DI_TESSERACT_LANG`              | `eng`   | Tesseract language pack                              |
| `DI_RENDER_DPI`                  | `200`   | DPI used to rasterize pages for OCR                  |

---

## Calling from the backend

The backend calls this service from `backend/app/modules/tb/services/chapter_detector.py`
(and related extraction routes). Example direct call:

```python
import json
from pathlib import Path

import httpx

from app.config import settings

async def analyze(pdf_path: str) -> dict:
    base = (settings.DOCUMENT_INTELLIGENCE_URL or "").rstrip("/")
    if not base:
        raise RuntimeError("DOCUMENT_INTELLIGENCE_URL is not configured")
    async with httpx.AsyncClient(timeout=600) as c:
        with open(pdf_path, "rb") as f:
            r = await c.post(
                f"{base}/analyze-document",
                files={"file": (Path(pdf_path).name, f, "application/pdf")},
                data={"options": json.dumps({"detect_figures": True})},
            )
        r.raise_for_status()
        return r.json()
```

Map the response into your existing `Chapter` / `Cut` / `Card` models — the `chapter_cuts` list is the natural input to deck generation.

---

## Roadmap

| Phase | Scope |
|-------|-------|
| 1 (now) | Docling + MinerU + Tesseract + PyMuPDF, deterministic heading fusion, figure linking, topic tree, chapter cuts, confidence, stable API. |
| 2     | Improved figure ownership across pages, table cell extraction, formula handling. |
| 3     | LLM-assisted disambiguation for messy textbooks (only where deterministic confidence is low). |
| 4     | Async job API + result caching keyed by content hash. |
| 5     | DOCX / PPTX / HTML / image input support. |

---

## Boundary (do not cross)

This service **does not own**:

* users, decks, cards, chapters in the database
* any persistence beyond the per-request scratch dir
* any LLM-based deck generation

It returns intelligence; the backend decides what to do with it.
