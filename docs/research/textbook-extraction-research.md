# Textbook Extraction Research Angles

Research directions specific to Cogito's document intelligence and tree-cutter extraction stack. Each angle references existing code paths and proposes evaluable hypotheses.

---

## Stack overview

```
PDF upload
  → PyMuPDF geometry baseline (bboxes, fonts, scan detection)
  → Parallel parsers (Docling, MinerU) → RawBlock[]
  → OCR fallback (Tesseract, page-scoped)
  → Fusion (heading dedupe, figure↔caption linking)
  → Topic tree + chapter cuts
  → Confidence aggregation → AnalyzeResponse
  → Tree-cutter (BIO tagging, ALU merging, card generation)
```

Key paths:
- `document-intelligence/di/` — stateless parsing service
- `backend/app/modules/tb/tree_cutter/` — structure → cards pipeline
- `document-intelligence/di/smart/pipeline.py` — outline-first tiered strategy

---

## Research angle 1: Multi-Engine Fusion as Ensemble Learning

**What exists:** DI fuses Docling + MinerU + PyMuPDF geometry. Cross-source heading candidates are deduplicated via IoU and fuzzy text matching. Level resolution uses numbering depth and font-size rank.

**Hypothesis:** Fusion is equivalent to stacked generalization — each parser is a base learner, fusion weights are meta-learner parameters.

**Evaluation:**
- Use `/compare-engines` Jaccard outputs as pairwise agreement matrix
- Tune fusion weights (currently fixed: 0.4 agreement + 0.3 numbering + 0.3 geometry) via grid search on human-labeled trees
- Report Jaccard improvement over best single engine per book

**Novel contribution:** Treat parser disagreement as a feature, not a bug — high disagreement regions predict human correction need.

---

## Research angle 2: DocLay-BIO — Sequence Labeling for Academic PDF Blocks

**What exists:**
- `classification_service.py` — LLM BIO tagging (B-H1, I-H1, B-BODY, B-THEOREM, etc.)
- `topic_tree_models.py` — BIO schema definitions
- Tree-cutter heuristic path — no LLM, pure rules

**Hypothesis:** A hybrid pipeline (heuristics pre-filter → LLM only on ambiguous blocks) achieves ≥95% of full-LLM accuracy at ≤30% token cost.

**Evaluation:**
- Expert-label M pages across K disciplines (math, CS, biology, humanities)
- Compare: pure heuristic, pure LLM, hybrid
- Metrics: per-class F1, token cost, latency

**Novel contribution:** Layout-aware BIO schema with visual metadata features (font_ratio, gap_above, toc_match) as input tokens to the classifier.

---

## Research angle 3: Outline-First vs. Bottom-Up — Controlled Comparison

**What exists:**
- Smart pipeline (`di/smart/pipeline.py`) — outline-first, targeted Docling enrichment
- Legacy `ChapterDetector` — 5-stage cascade (geometry → numbering → font → TOC → fusion)

**Hypothesis:**
- Outline-first wins on digital PDFs (Jaccard ≥0.75)
- Full fusion wins on scanned/OCR-heavy books (Jaccard ≥0.65 vs. outline-only ~0.50)
- Smart pipeline achieves 90% of full-fusion quality at 35% of cost

**Evaluation:** Controlled experiment on N books stratified by `DocumentMeta.is_likely_scanned` and page count.

**Novel contribution:** Adaptive strategy selector — choose pipeline based on PDF metadata without running all engines.

---

## Research angle 4: Figure–Caption–Reference Triangulation

**What exists:**
- DI fusion links figures to captions via spatial proximity
- `tree_post_processor.py` resolves figure references in text
- Tree nodes carry bbox metadata for rendered regions

**Hypothesis:** A **Figure Grounding Accuracy** metric — measuring caption ↔ image ↔ in-text reference alignment — predicts card quality for figure-type ALUs.

**Metric definition:**

```
FGA = (correctly_linked_triplets) / (total_figure_mentions)
```

A triplet is correct when: (1) figure image bbox matches caption bbox proximity, (2) in-text reference ("Figure 3.2") resolves to the same figure node.

**Novel contribution:** First benchmark metric connecting document layout extraction quality to downstream flashcard pedagogical value.

---

## Research angle 5: ALU Merging for Pedagogical Granularity

**What exists:** `tree_post_processor.py` merges colon+list patterns, enforces token bounds (min/max ALU size), splits oversized blocks.

**Hypothesis:** Optimal ALU size for pretesting cards differs from optimal size for atomic fact cards:
- Pretesting region cards: 150–400 tokens (whole concept in context)
- Atomic retrieval: 20–80 tokens (single fact)

**Evaluation:**
- Vary ALU merge thresholds on same textbook content
- Measure retention (FSRS again-rate after 7 days) across ALU size bins
- Connect to Karpicke & Blunt (2011) retrieval-practice effect sizes

**Novel contribution:** Data-driven ALU size optimization tied to card type and semantic_type.

---

## Research angle 6: Confidence-Transparent Human-in-the-Loop

**What exists:**
- DI exposes per-class confidence in `AnalyzeResponse`
- Frontend tree editor allows heading correction
- Corrections are persisted but not yet used as training signal

**Hypothesis:** Showing confidence scores reduces total human correction effort — users focus on low-confidence nodes and accept high-confidence ones.

**Evaluation:**
- A/B study: confidence-visible vs. confidence-hidden tree editor
- Metrics: correction rate, time-to-approve tree, final tree quality (Jaccard vs. expert)

**Novel contribution:** Human correction curves as supervision signal for fusion weight tuning (connects to CCFL in [novel-components.md](./novel-components.md)).

---

## Research angle 7: OCR-Triggered Page-Scoped Fallback

**What exists:** DI runs Tesseract OCR only when `char_count < threshold` per page (scan detection: avg chars/page < 50).

**Hypothesis:** A fixed threshold is suboptimal — optimal threshold varies by textbook genre:
- STEM textbooks with heavy equations: threshold ≈ 30 (equations may have low char count but aren't scanned)
- Humanities with dense prose: threshold ≈ 80

**Evaluation:**
- Grid search threshold per genre on labeled scan/digital books
- Measure: OCR precision (pages that needed OCR vs. pages where OCR ran unnecessarily)

**Novel contribution:** Genre-adaptive OCR trigger learned from publisher metadata or first-10-page character distribution.

---

## Research angle 8: Cross-Book Transfer for CV Heading Detection

**What exists:** `CVCardsEngine` supports user-drawn heading examples per book — few-shot typography adaptation.

**Hypothesis:** Heading detection examples from book A transfer to book B when they share publisher/style (e.g., Springer LNCS, Pearson).

**Evaluation:**
- Collect user-drawn examples from N books
- Cluster by typography features (font family, size distribution, margin layout)
- Measure Jaccard improvement when applying cluster-matched examples vs. random examples

**Novel contribution:** Publisher-style clustering for zero-shot heading detection on unseen books from known publishers.

---

## Evaluation infrastructure already in the codebase

| Surface | Location | What it measures |
|---------|----------|-----------------|
| `/compare-engines` | `document-intelligence/di/api.py` | Pairwise Jaccard between parser outputs |
| DI evaluation UI | Frontend | Human review of parser outputs |
| Tree editor | Frontend `/tb/` routes | Human corrections → gold labels |
| `AnalyzeResponse.confidence` | DI contract | Per-class parser confidence |
| StructureBench (proposed) | See [novel-components.md](./novel-components.md) | Unified benchmark from above sources |

---

## Recommended evaluation protocol

1. **Collect gold labels** from tree editor corrections on ≥20 production books
2. **Stratify** by genre (STEM/humanities), scan status, page count, publisher
3. **Run all pipelines** (outline-first, smart, full fusion, legacy) on each book
4. **Report** Jaccard, level accuracy, chapter boundary F1, FGA, cost (parser calls × page count)
5. **Correlate** extraction quality with downstream card quality (FSRS again-rate by semantic_type)

This protocol is directly executable on the current codebase without new infrastructure — only labeled data collection is needed.
