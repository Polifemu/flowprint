# Method

## Objective

Turn a business process into a **defensible model** and a **ranked automation plan**,
with evidence for every claim.

## Inputs

| Input | Format | What it gives | Reliability |
|---|---|---|---|
| Event log | XES, CSV | what actually happened | high (if complete) |
| SOP / work instructions | PDF, MD, DOCX | intended process, rules | medium |
| Interviews / workshops | transcript, notes | tacit knowledge, exceptions | medium-low |
| BPMN | BPMN 2.0 XML | designed process | medium |
| Tickets / ERP export | CSV, JSON | volumes, exceptions, costs | medium-high |

The minimum viable input is **one event log** or **one SOP + one interview**.
The best input is both: the log shows reality, the SOP shows intent.

## Stage 1 — Collect

1. Inventory sources and their time window.
2. Normalize case id, activity, timestamp, resource, cost, outcome.
3. Record provenance for every field: source file, extraction method, confidence.
4. Detect obvious gaps: missing end states, duplicate events, timezone drift.

**Quality gate:** every case has a start, an end and at least two activities; the
time window is explicit; the extraction is reproducible.

## Stage 2 — Reconstruct

### From an event log

1. Discover a process model (inductive miner or heuristics miner).
2. Convert it to a P/T workflow net.
3. Check conformance (token replay + alignments).
4. Measure variants, rework, and deviations.

### From a SOP or interview

1. Extract a structured process graph with an LLM:
   - activities, actors, systems;
   - decisions and conditions;
   - loops and exceptions;
   - inputs/outputs and documents.
2. Validate the graph against a JSON schema.
3. Convert the graph to a Petri net:
   - sequence → place between transitions;
   - XOR → place with multiple output transitions;
   - AND → shared places / duplicated places;
   - loop → back arc.
4. Ask the human to confirm ambiguous decisions (human-in-the-loop).

### Merge: reality vs intent

| Question | Source | Output |
|---|---|---|
| What happens? | event log | as-is model |
| What should happen? | SOP / BPMN | to-be model |
| Where do they diverge? | conformance / diff | drift report |

**Quality gate:** the net is a workflow net (one source, one sink), every
transition is labeled, and the model replays at least 80% of the log (or the
deviation is explained).

## Stage 3 — Analyze

### Structural metrics

- places, transitions, arcs, density;
- free-choice vs non-free-choice;
- boundedness, deadlocks, liveness;
- P/T invariants (e.g. one approval per invoice).

### Performance metrics

- frequency and case coverage per activity;
- cycle time (mean, median, p90);
- waiting time vs service time;
- rework loops and repeat count;
- handoffs between actors/systems;
- variant count and concentration;
- exception rate.

### What-if

Using the Petri net as a simulation model:

- add an automated transition with a lower service time;
- reduce a wait (approval, queue) or add capacity;
- increase volume and observe queue formation;
- compare cycle time, throughput and cost.

**Quality gate:** every bottleneck has a metric and a source; every scenario has
explicit assumptions.

## Stage 4 — Score

See [`scoring.md`](scoring.md). For each activity:

- `A` automatability, `V` value, `F` feasibility, `E` effort;
- `Priority = (V × F × A) / E`;
- `Confidence` from evidence coverage;
- intervention type and rationale.

**Quality gate:** no score without evidence; the formula is in the report; a
sensitivity analysis shows what changes the ranking.

## Stage 5 — Recommend

Output a prioritized plan:

1. **Quick wins** — high value, high feasibility, low effort.
2. **Strategic bets** — high value, lower feasibility; need a pilot.
3. **Do not automate yet** — low data quality, high risk, or judgment-heavy.
4. **Enablers** — data cleanup, integration, process standardization.

Each recommendation includes:

- the activity and the intervention type;
- expected effect (cycle time, cost, error rate) with a range;
- evidence and confidence;
- dependencies and risks;
- a suggested next step (pilot, PoC, process fix).

**Quality gate:** the report is readable by a non-technical manager; the JSON is
machine-readable; the PNML opens in a standard tool.

## Output contract

```
output/
├── report.md              # assessment, one-pager + detail
├── metrics.json           # all metrics, with sources
├── model.pnml             # Petri net
├── model.bpmn             # BPMN view (if graphviz available)
├── recommendations.json   # ranked plan, evidence-bound
└── figures/               # process map, bottleneck chart, what-if
```

## Determinism and LLMs

- Metrics, conformance and simulation are **deterministic**.
- The LLM is used for extraction (SOP → structured graph) and narration.
- Every LLM output is validated against a schema and cited to a source span.
- If the LLM cannot extract a field, the field is `unknown`, not invented.

## Licensing note

PM4Py is AGPL-3.0. Flowprint uses it only as an **optional extra** for discovery
and conformance. The core model uses `petrinet-lab` (Apache-2.0) and custom code.
For a closed-source commercial deployment, either obtain a PM4Py commercial
license or replace the optional adapter with an Apache-2.0 discovery implementation.

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| Model too complex | noisy log, too many variants | filter to top variants, abstract |
| Model too simple | low-quality log | add interviews, manual review |
| Wrong bottleneck | waiting time not separated from service time | timestamp audit |
| Score looks arbitrary | weights not documented | publish rubric + sensitivity |
| Recommendation ignored | no business owner involved | workshop + validation |

## Definition of done for a case

1. Inputs and provenance documented.
2. Petri net validated (workflow net, replay ≥ 80% or explained).
3. Bottleneck and rework measured with sources.
4. Score with evidence and confidence.
5. What-if with explicit assumptions.
6. Report + JSON + PNML produced by one command.
