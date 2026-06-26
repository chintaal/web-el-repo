# Cogito Research Agenda

> Research vision and documentation for novel components in the Textbook Tools / Cogito learning platform.
> Generated 2026-06-26. No code changes — conceptual and architectural proposals only.

## What this folder contains

| Document | Focus |
|----------|-------|
| [novel-components.md](./novel-components.md) | Eight novel research components mapped to existing architecture |
| [cognitive-modeling-agent-a.md](./cognitive-modeling-agent-a.md) | Formula-based Agent A for interpretable learner modeling |
| [textbook-extraction-research.md](./textbook-extraction-research.md) | Document intelligence and extraction research angles |
| [paper-ideas.md](./paper-ideas.md) | Six concrete paper proposals with abstracts and contributions |

## Platform context

Cogito (Textbook Tools) is a unified learning platform at the intersection of:

- **Document intelligence** — PDF → chapter tree → cuts → Anki decks (`document-intelligence/`, `backend/app/modules/tb/`)
- **Retrieval-practice pedagogy** — pretesting region cards, FSRS scheduling (`tree_cut_drafter.py`, `anki-svc/`)
- **Multi-agent learning orchestration** — CoachPilot RAG, CoursitoAgent video ingestion

See [PROJECT_REPORT.md](../PROJECT_REPORT.md) for the full technical architecture.

## Agent taxonomy

| Agent | Status | Role |
|-------|--------|------|
| **Agent A** | Proposed | Formula-based cognitive modeler — scheduling, mastery estimation, cognitive load |
| **CoachPilot** | Existing | RAG synthesis over book chunks (`backend/app/modules/coachpilot/`) |
| **CoursitoAgent** | Existing | YouTube → transcript → notes/flashcards (`backend/app/modules/coursito/`) |
| **ResearchIdeasAgent** | Proposed | Meta-research agent — gap detection → paper proposals from production signals |

## Core research thesis

Most ed-tech platforms treat LLMs as the single intelligence layer. Cogito already separates concerns:

- **Deterministic pipelines** for structure extraction, card typing, and FSRS review
- **LLM agents** for generation and synthesis (CoachPilot, Coursito, BIO classification)

The research agenda extends this split deliberately:

1. **Interpretable cognitive agents** (Agent A) for measurement and scheduling
2. **Confidence-aware textbook extraction** with human-in-the-loop calibration
3. **Cross-modal study analytics** linking textbook, video, and coaching modalities
4. **Automated research-gap discovery** via ResearchIdeasAgent

## Integration surfaces

Existing schema and APIs that novel components would hook into:

- `LearnerProfile` — session length, calibration error, learning-style signals
- `BookTree.gen_prefs` / `DeckPrefs` — card generation preferences from tree-cutter
- DI `AnalyzeResponse.confidence` — per-class parser confidence scores
- `anki-svc` FSRS review logs — again/hard/good/easy outcomes and intervals
- TimeTunes study duration per project/tag (frontend prototype)
- HabitForge streak data (frontend prototype, backend pending)

## Proposed module layout (future)

```
backend/app/modules/
├── cogito/agent_a/          # Formula-based cognitive modeling
└── research/                # ResearchIdeasAgent + gap detection API
    ├── gap_detector.py
    ├── evidence_store.py
    └── ideas_synthesizer.py

docs/research/
└── auto-generated/          # ResearchIdeasAgent output (paper outlines)
```

## Interdisciplinary map

| Discipline | Cogito hook | Research question |
|------------|-------------|-------------------|
| Cognitive science | Pretesting cards, Agent A BKT/CLT | Does spatial-context card back improve germane load vs. atomic Q/A? |
| NLP / DocAI | BIO tagging, DI fusion | Can layout BIO replace end-to-end LLM parsing for textbooks? |
| Agent systems | CoachPilot + Coursito + Agent A | How to compose interpretable + generative agents without state conflicts? |
| Learning analytics | TimeTunes + FSRS + InsightBridge | Cross-modal study time → retention causal models |
| HCI / EdTech | Confidence UI, tree editor | How does confidence transparency affect correction effort? |

## Getting started as a researcher

1. Read [PROJECT_REPORT.md](../PROJECT_REPORT.md) for the production pipeline
2. Pick a component from [novel-components.md](./novel-components.md)
3. Match it to a paper proposal in [paper-ideas.md](./paper-ideas.md)
4. Use the evaluation surfaces already in the codebase (`/compare-engines`, tree editor corrections, FSRS logs)
