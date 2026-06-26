# Novel Research Components

Proposed research components mapped to Cogito's existing architecture. Each component is designed to be evaluable using production signals already emitted by the platform.

---

## 1. Confidence-Calibrated Fusion Layer (CCFL)

**Existing foundation:** Document Intelligence fuses Docling, MinerU, and PyMuPDF geometry. Heading confidence is computed as:

```
confidence = 0.4 × agreement + 0.3 × numbering_depth + 0.3 × geometry_rank
```

**Novel extension:** Learn calibration weights against human-labeled chapter boundaries from the tree editor. When a user corrects a heading in the frontend tree editor, that correction becomes a labeled example.

**Research output:** A publishable answer to *"when should the system trust parser fusion vs. route to human review?"*

**Evaluation metric:** Expected Calibration Error (ECE) on heading-level confidence vs. human agreement rate.

**Integration point:** `document-intelligence/di/fusion/`, frontend tree editor correction events → backend audit log.

---

## 2. ALU Semantic Router

**Existing foundation:** `semantic_classifier.py` uses regex/heuristic rules (no LLM) to classify tree nodes as definition, theorem, proof, example, figure, etc. `card_generator.py` dispatches to type-specific generators.

**Novel extension:** Treat the classifier as an **interpretable routing layer** — every card type decision is traceable to a rule match, not a black-box LLM output.

**Research output:** Demonstrate that heuristic semantic routing achieves comparable card quality to LLM generation on STEM textbooks, with zero hallucination risk and full reproducibility.

**Evaluation metric:** Expert-rated card appropriateness by `semantic_type`; inter-rater agreement on rule-assigned vs. LLM-assigned types.

**Integration point:** `backend/app/modules/tb/tree_cutter/semantic_classifier.py`, `card_generator.py`.

---

## 3. Pretesting Region Cards with Cognitive Load Index (CLI)

**Existing foundation:** `tree_cut_drafter.py` generates pretesting region cards — recall cue on front, whole PDF region on back — aligned with productive failure literature (Karpicke & Blunt, 2011).

**Novel extension:** Compute a **Cognitive Load Index** per cut:

```
CLI = w_i × element_interactivity
    + w_e × layout_complexity
    + w_g × generative_effort
```

Where:
- `element_interactivity` — count of distinct semantic types in the ALU (definition + proof + figure = high)
- `layout_complexity` — bbox area, column count, figure density from tree node metadata
- `generative_effort` — token count, formula density, list depth

**Research output:** CLI scores as FSRS difficulty priors — cards with high CLI start with longer initial intervals or lower ease factors.

**Integration point:** `tree_cut_drafter.py` → `DeckPrefs` → `anki-svc` card import with custom FSRS parameters.

---

## 4. Dual-Pipeline Structure Extraction Benchmark (StructureBench)

**Existing foundation:** Backend has legacy `AutoCutter`/`CVCardsEngine` and new tree-cutter pipeline. DI exposes `/compare-engines` with Jaccard similarity between parser outputs.

**Novel extension:** Unified benchmark dataset built from:
- Human-corrected trees in production (gold labels)
- `/compare-engines` pairwise Jaccard scores
- DI evaluation UI outputs

**Research output:** StructureBench — a reproducible benchmark for textbook structure extraction with per-genre breakdowns (STEM vs. humanities, digital vs. scanned).

**Evaluation metrics:** Jaccard on heading sets, level accuracy, chapter boundary F1.

**Integration point:** `document-intelligence/di/api.py` `/compare-engines`, frontend evaluation UI.

---

## 5. Tiered Smart Structure Pipeline

**Existing foundation:** `document-intelligence/di/smart/pipeline.py` uses outline-first detection with targeted Docling enrichment on ambiguous pages only.

**Novel extension:** Characterize the **cost-quality Pareto frontier** for 400+ page textbooks:

| Strategy | Parser calls | Expected Jaccard | Cost (relative) |
|----------|-------------|------------------|-----------------|
| Outline-only | 0 Docling | ~0.55 | 1× |
| Smart (outline + targeted) | ~15% pages | ~0.72 | 3× |
| Full fusion | 100% pages | ~0.78 | 8× |

**Research output:** Adaptive strategy selector based on PDF metadata (digital vs. scanned, page count, publisher style).

**Integration point:** `di/smart/pipeline.py`, DI `DocumentMeta.is_likely_scanned`.

---

## 6. Cross-Modal Knowledge Graph

**Existing foundation:** Three parallel content pipelines:
- Textbook `KnowledgeTree` nodes (structured, bbox-linked)
- CoachPilot book chunks (`KnowledgeBaseParsing/`, Chroma + GPT-4o)
- Coursito transcript segments (YouTube → LLM notes)

**Novel extension:** Shared topic embedding space linking all three modalities. A concept first encountered in a textbook cut can be referenced in CoachPilot coaching and reinforced via Coursito video segments.

**Research output:** "Same concept, three modalities" study — measure retention when learners encounter a topic across textbook + video + coaching vs. single modality.

**Graph schema (proposed):**

```
TopicNode { id, label, embedding }
  ├── TextbookRef { tree_node_id, bbox, semantic_type }
  ├── CoachRef { chunk_id, book_id, page_range }
  └── VideoRef { transcript_segment_id, timestamp, video_id }
```

**Integration point:** New `backend/app/modules/knowledge_graph/` module; CoachPilot RAG queries enriched with cross-modal links.

---

## 7. ResearchIdeasAgent (Meta-Agent)

**Existing foundation:** Production emits rich operational signals — DI confidence distributions, tree editor corrections, FSRS review outcomes, CoachPilot query logs.

**Novel extension:** A meta-agent that:
1. Aggregates signals into a **research evidence store**
2. Detects statistical gaps (rules + anomaly detection)
3. Synthesizes paper proposals with embedded evidence citations
4. Ranks proposals by novelty × feasibility × data availability

**Example gap rules:**

| Signal pattern | Proposed paper angle |
|----------------|---------------------|
| DI `overall.confidence < 0.7` AND human edited >15% headings | Fusion calibration |
| High `again` rate on `semantic_type=proof` cards | Proof-specific retrieval practice |
| CoachPilot queries with low RAG relevance score | Coaching corpus coverage gaps |
| Smart pipeline used on scanned PDF with Jaccard < 0.5 | OCR-triggered fallback threshold tuning |

**Integration point:** Proposed `backend/app/modules/research/` — see architecture in [paper-ideas.md](./paper-ideas.md#research-ideas-subsystem-architecture).

---

## 8. Formula Agent A vs. LLM Agent B Split

**Architectural pattern:** Deterministic agents for **measurement and scheduling**; LLM agents for **generation and synthesis**.

| Concern | Agent A (formula) | Agent B (LLM) |
|---------|-------------------|---------------|
| Mastery estimation | BKT, FSRS stability | — |
| Study scheduling | Mixed-integer optimizer | — |
| Card generation | — | tree-cutter LLM path |
| Coaching synthesis | — | CoachPilot RAG |
| Video notes | — | CoursitoAgent |
| Research gap detection | Statistical rules | LLM outline synthesis only |

**Research output:** Reproducible dual-agent architecture suitable for IRB-friendly ed-tech studies — every scheduling decision is auditable via formula trace.

**See:** [cognitive-modeling-agent-a.md](./cognitive-modeling-agent-a.md) for full Agent A specification.

---

## Component dependency graph

```mermaid
flowchart LR
  DI[DI Fusion + CCFL] --> TB[Tree-cutter + ALU Router]
  TB --> CLI[Cognitive Load Index]
  CLI --> AA[Agent A Scheduler]
  ANKI[anki-svc FSRS] --> AA
  AA --> OUT[Study recommendations]
  TB --> CMG[Cross-Modal Knowledge Graph]
  CP[CoachPilot] --> CMG
  CS[CoursitoAgent] --> CMG
  DI --> RIA[ResearchIdeasAgent]
  TB --> RIA
  ANKI --> RIA
  RIA --> PAPERS[Paper proposals]
```
