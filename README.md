# Flowprint

[![CI](https://github.com/Polifemu/flowprint/actions/workflows/ci.yml/badge.svg)](https://github.com/Polifemu/flowprint/actions/workflows/ci.yml)

**From business process to Petri net to a defensible AI automation plan.**

> **Status:** pre-alpha. The method and scoring model are documented; the
> `invoice-approval` case is the first implementation target.

Most AI assessments are interviews and slides. Flowprint reconstructs the process
as a Petri net, measures bottlenecks and rework, scores each activity for AI
intervention with evidence, and simulates the scenario before you commit.

## The problem

A consulting assessment usually answers *"where could AI help?"* with a list of
use cases. It does not answer:

- what the process **actually** does (vs what the SOP says);
- where the **waiting time** is, and why;
- which activities are **automatable** and which need judgment;
- what happens to cycle time and risk **if** you automate;
- how confident we are, and on what evidence.

Flowprint answers those with a model, not an opinion.

## Method — 5 stages

```
1. COLLECT      SOP / interviews / BPMN / event log / tickets / ERP export
       ↓
2. RECONSTRUCT  LLM + rules → activities, actors, decisions, exceptions
                event-log discovery → Petri net (P/T workflow net)
       ↓
3. ANALYZE      bottlenecks, rework, handoffs, waiting time, variants,
                conformance, what-if simulation
       ↓
4. SCORE        AI Intervention Score per activity:
                automatability, value, feasibility, effort, confidence
       ↓
5. RECOMMEND    quick wins | strategic bets | do not automate yet
                report + PNML + BPMN + dashboard + machine-readable JSON
```

## Why Petri nets

A flowchart hides concurrency, loops and waiting. A Petri net makes them explicit:

- **places** = states, queues, documents waiting;
- **transitions** = activities, decisions, events;
- **tokens** = cases in flight;
- **invariants** = something that must always hold (e.g. one approval per invoice);
- **reachability** = can this state happen? can it deadlock?
- **simulation** = what happens if we add capacity or automation?

The net is not decoration. It is the model the recommendations are computed on.

## AI Intervention Score

For each activity:

```
A  Automatability   structure, judgment, exceptions, compliance
V  Value            volume, cycle time, cost, error rate, customer impact
F  Feasibility      data, integration, risk, change management
E  Effort           build + integration + change (inverse)

Priority = (V × F × A) / E        normalized 0–100
Confidence = evidence coverage (log > model > interview)
```

Every score carries **evidence** (metric, source, date) and **confidence**. The
LLM extracts features and narrates; the score is deterministic and auditable.

Intervention types: `rpa`, `ml`, `llm_extraction`, `agentic_workflow`,
`human_in_the_loop`, `do_not_automate`.

See [`docs/scoring.md`](docs/scoring.md) for the full rubric.

## Killer demo — invoice approval

`examples/invoice-approval/` contains:

- a synthetic SOP (the intended process);
- an event log of 40 cases (the real process);
- expected findings (bottleneck, ranking, what-if).

```bash
make demo
```

The pipeline reconstructs the Petri net, finds the approval wait (4.05 days on a
6.54-day cycle), ranks invoice extraction first, and simulates the scenario:

```
current cycle time                 6.54 days
extraction automated               6.48 days   (-0.06 d, quality ↑)
approval routing + reminders       4.52 days   (-2.02 d)
extraction + routing               4.46 days   (the bottleneck was never extraction)
approval fully automated           2.49 days   risk ↑, not recommended
```

The honest finding: the best AI use case is not the biggest cycle-time lever.
Fix the approval wait with process design; use AI to remove manual extraction and
mismatch rework.

## Output

| Artifact | Format | For whom |
|---|---|---|
| Assessment report | Markdown / PDF | Client, management |
| Process model | PNML | Process analysts |
| BPMN view | BPMN 2.0 | Business stakeholders |
| Metrics | JSON | Downstream tools |
| Dashboard | static HTML | Demo / workshop |

## Repository layout

```
flowprint/
├── docs/                 method, scoring, case studies
├── src/flowprint/
│   ├── ingest/           bpmn, xes, csv, sop/pdf, interviews
│   ├── model/            process graph → Petri net (petrinet-lab)
│   ├── analyze/          metrics, conformance, what-if
│   ├── score/            intervention score
│   ├── recommend/        rules + LLM, evidence-bound
│   └── render/           report, PNML, BPMN, dashboard
├── examples/             invoice-approval, customer-onboarding, support-triage
├── tests/
└── Makefile
```

## Design principles

1. **Model first, LLM second.** The process model and the metrics are deterministic.
2. **Evidence or silence.** A recommendation without a metric and a source is rejected.
3. **Simulate before recommending.** If the what-if does not improve, say so.
4. **Human-in-the-loop is a valid answer.** "Do not automate yet" is a recommendation.
5. **Reproducible.** Same inputs, same outputs; seeds and versions pinned.

## Licenses

- Flowprint: MIT (planned).
- `petrinet-lab`: Apache-2.0.
- PM4Py: **AGPL-3.0** — optional extra for discovery/conformance, not vendored
  into a closed-source product. See `docs/method.md`.
- Neo4j Community: GPLv3 — optional.

## Roadmap

- [ ] `invoice-approval` end-to-end (SOP + CSV → report + PNML).
- [ ] AI Intervention Score with tests and sensitivity analysis.
- [ ] BPMN import.
- [ ] What-if simulation with `petrinet-lab`.
- [ ] LLM extraction from SOP/interviews with structured output.
- [ ] Second case: customer onboarding.
- [ ] Groundwork integration: assessment as an agent workflow.
