# AI Intervention Score

## Purpose

Rank process activities by **where AI is worth it**, with a score that can be
explained, challenged and reproduced. The score is deterministic; the LLM only
extracts features and narrates.

## Formula

For each activity `i`:

```
Priority_i = (V_i × F_i × A_i) / E_i
```

Normalized to 0–100 across the case:

```
Priority_i^norm = 100 × Priority_i / max_j(Priority_j)
```

| Symbol | Name | Range | Meaning |
|---|---|---|---|
| `A` | Automatability | 0–1 | how much of the work can be done without a human |
| `V` | Value | 0–1 | how much it is worth doing |
| `F` | Feasibility | 0–1 | how likely it is to work in this organization |
| `E` | Effort | 0.1–1 | build + integration + change (higher = more effort) |

## Components

### Automatability `A`

| Feature | Weight | 0 means | 1 means |
|---|---:|---|---|
| Structure | 0.25 | open-ended judgment | deterministic steps |
| Data format | 0.20 | unstructured, missing | structured, complete |
| Exception rate | 0.20 | most cases are exceptions | rare exceptions |
| Compliance/risk | 0.15 | regulated decision | low-risk task |
| Human interaction | 0.10 | negotiation/empathy | no interaction |
| Volume stability | 0.10 | ad-hoc | stable, repetitive |

```
A = Σ w_k × feature_k
```

**Caps:** if the activity is a regulated approval or a disciplinary decision,
`A ≤ 0.3` regardless of the other features.

### Value `V`

| Feature | Weight | 0 means | 1 means |
|---|---:|---|---|
| Volume | 0.25 | rare | every case |
| Cycle-time share | 0.25 | negligible | dominant wait/service |
| Cost per execution | 0.20 | cheap | expensive |
| Error/rework rate | 0.20 | no errors | frequent rework |
| Customer/business impact | 0.10 | internal, low | revenue/regulatory |

### Feasibility `F`

| Feature | Weight | 0 means | 1 means |
|---|---:|---|---|
| Data availability | 0.30 | no data | clean, labeled data |
| Integration | 0.25 | manual/legacy | API/DB available |
| Risk & compliance | 0.25 | high-risk | low-risk |
| Change management | 0.20 | strong resistance | sponsor + training |

### Effort `E`

| Feature | Weight | Low effort | High effort |
|---|---:|---|---|
| Build complexity | 0.35 | prompt/rule | custom model + UI |
| Integration complexity | 0.30 | one API | many systems |
| Data preparation | 0.20 | ready | cleaning/labeling |
| Change management | 0.15 | none | new roles/process |

`E` is min-max normalized to `[0.1, 1]`; 0.1 means "almost free", 1 means "a program".

## Confidence

Confidence is separate from priority. It measures **how much we know**, not how
good the idea is.

| Evidence | Confidence |
|---|---|
| Event log + validated model + measured cost | high (0.8–1.0) |
| Event log + model, no cost data | medium (0.5–0.8) |
| SOP + interviews, no log | low (0.2–0.5) |
| Assumption only | very low (< 0.2) |

Report confidence next to every score. A high-priority/low-confidence activity is
a **pilot**, not a commitment.

## Intervention types

| Type | Criteria | Example |
|---|---|---|
| `rpa` | A ≥ 0.8, structured, rule-based | payment scheduling |
| `ml` | A 0.6–0.9, historical labels | PO/invoice matching |
| `llm_extraction` | unstructured input, A ≥ 0.7 | invoice data extraction |
| `agentic_workflow` | multi-step, tools, moderate exceptions | dunning + reconciliation |
| `human_in_the_loop` | A 0.3–0.6, judgment/risk | mismatch resolution |
| `do_not_automate` | A < 0.3 or F < 0.3 | regulatory approval |

## Example — invoice approval

| Activity | A | V | F | E | Priority (norm) | Type | Confidence |
|---|---:|---:|---:|---:|---:|---|---|
| Extract invoice data | 0.77 | 0.78 | 0.83 | 0.10 | **100** | `llm_extraction` | high |
| Match with PO | 0.79 | 0.70 | 0.81 | 0.29 | 30 | `ml` | high |
| Schedule payment | 0.96 | 0.50 | 0.94 | 0.40 | 22 | `rpa` | high |
| Resolve mismatch | 0.33 | 0.65 | 0.55 | 1.00 | 2 | `human_in_the_loop` | medium |
| Approve invoice | 0.30 | 0.62 | 0.56 | 0.97 | 2 | `do_not_automate`* | medium |

\* Automate the **routing/reminder**, not the decision. The approval itself stays human.

## Sensitivity

The report must include:

1. **Weight sensitivity:** does the top 3 change if weights move ±20%?
2. **Evidence sensitivity:** what happens if the log is incomplete?
3. **Assumption sensitivity:** which assumption would flip the ranking?

If the ranking is fragile, say so. Fragility is a finding, not a failure.

## Anti-patterns

| Anti-pattern | Why it is wrong |
|---|---|
| Scoring by "AI-ness" | rewards technology, not value |
| Using the LLM to invent scores | not reproducible, not auditable |
| Ignoring effort | creates a wishlist, not a plan |
| One global score | hides trade-offs between value and risk |
| No confidence | makes a guess look like a fact |
| Automating a broken process | digitizes waste |

## Calibration

1. Score 5 activities with two independent reviewers.
2. Compare; discuss deltas > 0.15.
3. Adjust feature definitions, not individual scores.
4. Re-score the case; publish the rubric and the calibration note.

The score is a **decision aid**, not an oracle. Its job is to make the discussion
explicit, not to end it.
