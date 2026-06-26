# Agent A: Formula-Based Cognitive Modeling

Agent A is a proposed **interpretable learner-state engine** — not an LLM. It contrasts with CoachPilot (RAG synthesis) and CoursitoAgent (multimodal ingestion) by operating entirely on deterministic formulas with auditable decision traces.

---

## Design principles

1. **No LLM calls** — every output is reproducible given the same inputs
2. **Explainable traces** — every recommendation cites a formula name, input values, and computed result
3. **IRB-friendly** — suitable for controlled ed-tech studies without opaque model behavior
4. **Complementary to generative agents** — Agent A schedules; CoachPilot and Coursito generate content

---

## Inputs

| Source | Fields used |
|--------|-------------|
| `LearnerProfile` | Session length preference, calibration error, learning-style signals |
| `anki-svc` FSRS logs | Review ratings (again/hard/good/easy), intervals, ease factors, card IDs |
| TimeTunes | Study duration per project/tag, Pomodoro session boundaries |
| Textbook metadata | `semantic_type`, `confidence`, `BookTree.gen_prefs` from tree-cutter |
| Tree node metadata | Token count, figure count, formula density, bbox area |
| HabitForge (future) | Streak data, cue windows, habit completion rates |
| InsightBridge (future) | Self-rated confidence vs. actual performance |

---

## Core formulas

### 1. Memory retention (Ebbinghaus + FSRS bridge)

Retrieval probability at time \(t\) since last review:

\[
R(t) = e^{-t/S}
\]

Where \(S\) is **stability** — estimated from FSRS state (interval, ease factor, review count).

**Agent A extension:** Map `semantic_type` → initial stability priors before first review:

| semantic_type | Initial S (days) | Rationale |
|---------------|-------------------|-----------|
| definition | 3.0 | Atomic, high retrieval success |
| theorem | 5.0 | Statement + conditions |
| proof | 2.0 | High element interactivity |
| example | 4.0 | Contextual, moderate interactivity |
| figure | 6.0 | Visual memory advantage |
| formula | 2.5 | Symbol manipulation load |

These priors seed FSRS parameters on card import via `anki-svc`, before any learner-specific data exists.

---

### 2. Bayesian Knowledge Tracing (BKT) per topic node

For each node \(n\) in the `KnowledgeTree`:

\[
P(L_n \mid obs) = \frac{P(obs \mid L_n) \cdot P(L_n)}{P(obs)}
\]

Updated on each FSRS review outcome linked to that tree node.

**Parameters (per semantic_type):**
- \(P(L_0)\) — prior knowledge (default 0.1)
- \(P(T)\) — learning rate (default 0.3)
- \(P(G)\) — guess probability (default 0.2)
- \(P(S)\) — slip probability (default 0.1)

**Output:** Mastery probability per topic node → drives "what to study next" ranking.

---

### 3. Cognitive Load (Sweller CLT)

Total cognitive load for a study unit (ALU or cut):

\[
CL = w_i \cdot I + w_e \cdot E + w_g \cdot G
\]

| Component | Symbol | Computation |
|-----------|--------|-------------|
| Intrinsic load | \(I\) | Element interactivity count from `semantic_classifier` (distinct types in ALU) |
| Extraneous load | \(E\) | Layout complexity: bbox area ratio, column breaks, OCR artifacts |
| Germane load | \(G\) | Generative effort: token count, formula density, list nesting depth |

Default weights: \(w_i = 0.5\), \(w_e = 0.3\), \(w_g = 0.2\) (tunable per learner cohort).

**Output:** CLI score per card → FSRS difficulty prior and session ordering (high-CL cards early in session when cognitive resources are fresh).

---

### 4. Calibration index

Compare learner self-ratings (future InsightBridge input) against FSRS-implied mastery:

\[
\text{calibration\_error} = \frac{1}{N} \sum_{i=1}^{N} \left| \hat{p}_i - p_i^{FSRS} \right|
\]

Where:
- \(\hat{p}_i\) — learner's self-rated confidence (0–1)
- \(p_i^{FSRS}\) — FSRS-implied recall probability \(R(t)\) at review time

**Output:** Updates `LearnerProfile.calibration_error`; high calibration error → Agent A recommends more frequent self-assessment prompts.

---

### 5. Optimal study session planner

Mixed-integer schedule maximizing expected retention gain:

\[
\max \sum_{i \in \text{cards}} R_i(t_{\text{review},i})
\]

Subject to:
- Total session time ≤ TimeTunes Pomodoro budget
- Minimum spacing between reviews of same deck
- HabitForge cue windows (when backend exists)
- Cognitive load budget: \(\sum CL_i \leq CL_{\max}\) per session

**Greedy heuristic (Phase 1):**
1. Rank cards by \(1 - R_i(t)\) (most forgotten first)
2. Filter by due date and deck priority from `DeckPrefs`
3. Pack into session slots respecting CL budget
4. Interleave decks (spacing effect)

---

## Outputs

| Output | Consumer | Format |
|--------|----------|--------|
| Recommended next deck/subdeck | Frontend study dashboard | `{ deck_path, reason, formula_trace }` |
| Card difficulty re-tagging | `anki-svc` on import | Custom FSRS ease/stability per semantic_type |
| Strain budget for pretesting | `tree_cut_drafter` | `front_mode` recommendation (heading vs. heuristic) |
| Mastery map | InsightBridge dashboard | Per-node \(P(L_n)\) heatmap on knowledge tree |
| Session plan | TimeTunes integration | Ordered card list with time estimates |
| Explainable trace | Research logs | JSON: `{ formula, inputs, output, timestamp }` |

---

## Example decision trace

```json
{
  "decision": "recommend_deck",
  "deck_path": "Linear Algebra / Chapter 3 / Eigenvalues",
  "formula": "BKT_mastery_ranking",
  "inputs": {
    "node_id": "ch3-eigenvalues",
    "P_L_n": 0.23,
    "days_since_review": 4.2,
    "R_t": 0.41,
    "CLI": 0.67
  },
  "output": {
    "priority_score": 0.82,
    "rank": 1,
    "reason": "Low mastery (P=0.23) with moderate retention decay (R=0.41)"
  }
}
```

---

## Integration architecture

```mermaid
flowchart TB
  subgraph inputs [Inputs]
    LP[LearnerProfile]
    FSRS[anki-svc review logs]
    TT[TimeTunes sessions]
    TREE[KnowledgeTree metadata]
  end

  subgraph agent_a [Agent A Engine]
    BKT[BKT updater]
    RET[Retention estimator]
    CL[CL calculator]
    CAL[Calibration tracker]
    PLAN[Session planner]
  end

  subgraph outputs [Outputs]
    REC[Study recommendations]
    DIFF[FSRS difficulty priors]
    TRACE[Explainable traces]
  end

  inputs --> agent_a
  agent_a --> outputs
```

**Proposed module:** `backend/app/modules/cogito/agent_a/`

```
agent_a/
├── models.py          # BKT state, CLI scores, session plans
├── bkt.py             # Bayesian Knowledge Tracing
├── retention.py       # Ebbinghaus + FSRS bridge
├── cognitive_load.py  # CLT calculator
├── calibration.py     # Self-rating vs. FSRS comparison
├── planner.py         # Session scheduler
├── traces.py          # Explainable JSON trace emitter
└── api.py             # GET /api/agent-a/recommendations
                     # GET /api/agent-a/mastery-map
                     # POST /api/agent-a/plan-session
```

**Hooks into existing code:**
- `tree_cut_drafter.DeckPrefs` — read card generation preferences
- `anki-svc` review endpoints — ingest FSRS outcomes
- `LearnerProfile` schema — read/write calibration error
- `semantic_classifier.py` — semantic_type for stability priors

---

## Research questions Agent A enables

1. Do semantic-type stability priors improve FSRS convergence speed vs. default Anki parameters?
2. Does CLI-based session ordering reduce again-rate compared to due-date-only scheduling?
3. Can BKT mastery maps predict which textbook sections learners will struggle with before they review?
4. Does calibration feedback (InsightBridge) improve long-term retention when Agent A adapts session difficulty?

---

## Contrast with LLM agents

| Property | Agent A | CoachPilot / Coursito |
|----------|---------|----------------------|
| Deterministic | Yes | No |
| Reproducible | Yes | No (temperature, model version) |
| Explainable | Formula traces | Prompt + retrieval context |
| Cost per call | ~0 | LLM token cost |
| Suitable for IRB | Yes | Requires disclosure |
| Best for | Scheduling, measurement | Generation, synthesis |

Agent A and LLM agents share **no black-box state** — Agent A reads FSRS logs and tree metadata; LLM agents read corpora and transcripts. Coordination happens via the backend's system of record (Postgres), not shared agent memory.
