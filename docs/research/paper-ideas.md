# Research Paper Ideas

Concrete paper proposals grounded in Cogito's architecture. Each includes title, abstract sketch, contributions, and evaluation plan.

---

## Paper 1: Confidence-Calibrated Multi-Parser Fusion for Textbook Structure Extraction

**Venue targets:** ICDAR, DocEng, ACL Industry Track

**Abstract:**

We present a fusion architecture combining Docling, MinerU, and PyMuPDF geometry for heading and chapter detection in 200–900 page textbooks. Unlike single-parser approaches, our system deduplicates cross-source candidates via IoU and fuzzy matching, resolves heading levels via numbering depth and font-size rank, and exposes per-class confidence scores for human review. On N textbooks stratified by genre and scan status, fused headings achieve Jaccard 0.68–0.81 agreement with human labels vs. 0.52–0.71 for single engines. We introduce Expected Calibration Error as a metric for parser confidence and demonstrate that human correction curves provide supervision signal for weight tuning.

**Contributions:**
1. Stable `AnalyzeResponse` contract with per-class confidence aggregation
2. Configurable fusion weights with calibration learning from human corrections
3. `/compare-engines` evaluation protocol for reproducible DocLay benchmarks
4. Open pipeline enabling community StructureBench contributions

**Evaluation plan:**
- ≥20 textbooks with human-corrected trees as gold labels
- Compare: Docling-only, MinerU-only, PyMuPDF-only, fused, smart pipeline
- Metrics: Jaccard, level accuracy, ECE, human correction rate

**Cogito hooks:** `document-intelligence/di/fusion/`, `/compare-engines`, frontend tree editor

---

## Paper 2: Pretesting Region Flashcards — Spatial-Context Retrieval Practice from PDF Textbooks

**Venue targets:** CHI, LAK (Learning Analytics and Knowledge), EdMedia

**Abstract:**

We introduce a flashcard model where fronts are recall cues and backs are whole PDF regions rendered in spatial context — not atomic Q/A pairs. Built on BIO-tagged knowledge trees and Atomic Learning Unit (ALU) merging, our system automates a pedagogical pattern aligned with productive failure and retrieval practice literature. Cards are typed by semantic classifier (definition, theorem, proof, example, figure) and scheduled via real Anki FSRS. We compare retention outcomes against traditional atomic Anki cards on engineering textbook content in a within-subjects study.

**Contributions:**
1. `tree_cut_drafter` card taxonomy with spatial-context backs
2. `DeckPrefs` preference model linking learner style to card parameters
3. Integration with real Anki FSRS via `anki-svc` (not simulated scheduling)
4. Cognitive Load Index (CLI) as FSRS difficulty prior

**Evaluation plan:**
- Within-subjects: region cards vs. atomic cards on same content
- Metrics: 7-day and 30-day retention (FSRS again-rate), learner preference ratings
- Moderator: semantic_type (hypothesis: region cards win on proof and figure types)

**Cogito hooks:** `tree_cut_drafter.py`, `semantic_classifier.py`, `anki-svc/`

---

## Paper 3: Agent A — Formula-Based Cognitive Orchestration in Multi-Agent Learning Platforms

**Venue targets:** AIED, LAK, CHI Late-Breaking Work

**Abstract:**

LLM agents excel at content generation but lack interpretability for scheduling and mastery estimation. We propose Agent A, a formula-based cognitive modeling agent using Bayesian Knowledge Tracing, FSRS stability priors mapped from semantic types, and cognitive load indices to orchestrate study sessions across textbook, video, and coaching modalities. Agent A operates alongside RAG (CoachPilot) and ingestion (Coursito) agents without shared black-box state — every scheduling decision emits an explainable formula trace. We demonstrate that semantic-type stability priors accelerate FSRS convergence and that CLI-based session ordering reduces again-rates compared to due-date-only scheduling.

**Contributions:**
1. Dual-agent architecture pattern: formula agents for measurement, LLM agents for generation
2. Semantic-type → FSRS stability prior mapping with empirical validation
3. Explainable scheduling traces suitable for IRB-friendly ed-tech studies
4. Cogito as evaluation platform for multi-agent learning orchestration

**Evaluation plan:**
- A/B: Agent A scheduling vs. default Anki due-date scheduling
- Metrics: again-rate, time-to-mastery (P(L) > 0.95), session completion rate
- Qualitative: learner trust in explainable recommendations

**Cogito hooks:** Proposed `backend/app/modules/cogito/agent_a/`, `LearnerProfile`, `anki-svc`

**See:** [cognitive-modeling-agent-a.md](./cognitive-modeling-agent-a.md)

---

## Paper 4: DocLay-BIO — Sequence Labeling for Academic PDF Block Classification

**Venue targets:** EMNLP, ICDAR, ACL Findings

**Abstract:**

We adapt NLP BIO sequence labeling to document layout, classifying PDF blocks as B-H1, I-H1, B-BODY, B-THEOREM, B-PROOF, B-EXAMPLE, B-FIGURE using visual metadata (font_ratio, gap_above, toc_match) alongside text content. We compare three pipelines: pure heuristic rules, pure LLM classification, and a hybrid that routes only ambiguous blocks to the LLM. On M pages from K disciplines, the hybrid achieves within 3% F1 of full-LLM at 28% token cost. We release the BIO schema and evaluation protocol as a community benchmark.

**Contributions:**
1. Layout-aware BIO schema in `topic_tree_models.py`
2. Hybrid heuristic+LLM routing with cost-quality analysis
3. Per-discipline error analysis (STEM vs. humanities layout patterns)
4. Open evaluation protocol for DocLay-BIO benchmarking

**Evaluation plan:**
- Expert-label 500+ pages across math, CS, biology, history, law
- Compare: heuristic-only, LLM-only, hybrid (threshold-tuned)
- Metrics: per-class F1, macro-F1, token cost, latency

**Cogito hooks:** `classification_service.py`, `semantic_classifier.py`, `topic_tree_models.py`

---

## Paper 5: From Textbook to Coaching Corpus — Cross-Modal Knowledge Graphs for Unified Learning

**Venue targets:** WWW, SIGIR, LAK

**Abstract:**

Cogito links structured textbook trees, chunked book summaries (CoachPilot RAG), and YouTube lecture transcripts (CoursitoAgent) through a shared topic embedding space. We build a cross-modal knowledge graph and evaluate RAG grounding quality when coaching queries reference concepts first encountered in textbook cuts. Learners who study across all three modalities show higher 30-day retention than single-modality learners, with the effect strongest for proof and theorem content types.

**Contributions:**
1. Cross-modal topic alignment via shared embedding space
2. Citation-enriched CoachPilot outputs linking back to textbook bboxes
3. Multimodal study workflow metrics (modality coverage, cross-reference rate)
4. Knowledge graph schema connecting tree nodes, book chunks, and transcript segments

**Evaluation plan:**
- Build knowledge graph for 5 textbook + video course pairs
- Measure: CoachPilot RAG relevance (human-rated) with vs. without cross-modal links
- Longitudinal: retention by modality count (1 vs. 2 vs. 3 modalities)

**Cogito hooks:** `KnowledgeTree`, `KnowledgeBaseParsing/`, CoursitoAgent, CoachPilot

**See:** Cross-Modal Knowledge Graph in [novel-components.md](./novel-components.md)

---

## Paper 6: ResearchIdeasAgent — Automated Research Gap Discovery from Production Ed-Tech Pipelines

**Venue targets:** CHI alt.chi, CSCW, NeurIPS Datasets & Benchmarks

**Abstract:**

We describe a meta-agent that monitors parser confidence distributions, human correction rates, and learner review outcomes to propose novel research directions with embedded evidence. Deployed on the Cogito platform, ResearchIdeasAgent applies statistical gap detection rules to operational logs and uses an LLM only for paper outline synthesis — not for gap detection itself. Over 90 days of production data, the agent generated N paper proposals; M were validated as novel by domain experts. We present the gap taxonomy, evidence aggregation pipeline, and human-in-the-loop validation workflow.

**Contributions:**
1. Gap taxonomy for ed-tech research (extraction, pedagogy, scheduling, cross-modal)
2. Evidence aggregation pipeline from heterogeneous production signals
3. Human-in-the-loop validation protocol for auto-generated proposals
4. Open-source gap detection rules as a reusable framework

**Evaluation plan:**
- Deploy on 90 days of production logs
- Expert panel rates proposals on: novelty, feasibility, evidence quality
- Compare: rule-based gaps vs. LLM-discovered gaps vs. human brainstorming

**Cogito hooks:** All production signal sources — see architecture below

---

## Research Ideas Subsystem Architecture

```mermaid
flowchart TB
  subgraph signals [Signal Collectors]
    DI[DI confidence + engine disagreement]
    TB[Tree editor corrections + BIO errors]
    ANKI[anki-svc FSRS outcomes]
    TT[TimeTunes session patterns]
    CP[CoachPilot query gaps]
  end

  subgraph store [Research Evidence Store]
    PG[(PostgreSQL research_gaps table)]
    LOG[Structured event log]
  end

  subgraph agent [ResearchIdeasAgent]
    GAP[Gap detector - statistical + rule-based]
    SYN[LLM synthesizer - paper outline only]
    RANK[Novelty + feasibility ranker]
  end

  subgraph out [Outputs]
    UI[InsightBridge / research dashboard]
    MD[docs/research/auto-generated/]
    API[GET /api/research/ideas]
  end

  signals --> store
  store --> GAP
  GAP --> SYN
  SYN --> RANK
  RANK --> out
```

### Proposed API

**Module:** `backend/app/modules/research/`

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/research/analyze-gaps` | POST | Run gap detection on a book or learner cohort |
| `/api/research/ideas` | GET | Ranked paper proposals with linked evidence |
| `/api/research/ideas/{id}` | GET | Full paper outline with evidence citations |
| `/api/research/ideas/{id}/feedback` | POST | Researcher validates/rejects proposal |

### Gap detection rules (initial set)

| Rule ID | Condition | Paper angle |
|---------|-----------|-------------|
| GAP-001 | DI `overall.confidence < 0.7` AND human edited >15% headings | Fusion calibration (Paper 1) |
| GAP-002 | `again` rate on `semantic_type=proof` > 2× overall mean | Proof-specific retrieval (Paper 2) |
| GAP-003 | CoachPilot RAG relevance < 0.5 on >20% of queries for a book | Coaching corpus coverage (Paper 5) |
| GAP-004 | Smart pipeline Jaccard < 0.5 on scanned PDF | OCR threshold tuning (Extraction angle 7) |
| GAP-005 | FSRS convergence > 14 days with default params | Stability priors (Paper 3) |
| GAP-006 | Hybrid BIO F1 within 3% of LLM-only at <30% cost | DocLay-BIO hybrid (Paper 4) |

### Evidence store schema (proposed)

```sql
CREATE TABLE research_gaps (
  id UUID PRIMARY KEY,
  rule_id TEXT NOT NULL,
  detected_at TIMESTAMPTZ NOT NULL,
  book_id UUID REFERENCES books(id),
  learner_cohort TEXT,
  evidence JSONB NOT NULL,  -- { metric, value, threshold, sample_size }
  status TEXT DEFAULT 'open',  -- open | validated | dismissed | published
  linked_paper_id TEXT
);

CREATE TABLE research_ideas (
  id UUID PRIMARY KEY,
  gap_id UUID REFERENCES research_gaps(id),
  title TEXT NOT NULL,
  abstract TEXT,
  contributions JSONB,
  evidence_citations JSONB,
  novelty_score FLOAT,
  feasibility_score FLOAT,
  created_at TIMESTAMPTZ NOT NULL,
  feedback JSONB  -- { validated: bool, reviewer_notes: str }
);
```

---

## Paper prioritization matrix

| Paper | Novelty | Feasibility | Data available now | Recommended priority |
|-------|---------|-------------|-------------------|---------------------|
| 1 — Fusion calibration | High | High | Partial (compare-engines) | **P0** |
| 2 — Region flashcards | High | Medium | Cards exist, study needed | **P1** |
| 3 — Agent A | High | Medium | FSRS logs exist | **P1** |
| 4 — DocLay-BIO | Medium | High | Classifier exists | **P0** |
| 5 — Cross-modal KG | High | Low | Pipelines exist, linking needed | **P2** |
| 6 — ResearchIdeasAgent | Very high | Medium | Logs exist, agent needed | **P2** |

**Recommended first submissions:** Papers 1 and 4 — they require only labeled evaluation data, no new agent infrastructure.
