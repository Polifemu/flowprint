# Case study — invoice approval

**Company:** Nordwind Components (fictional)  
**Process:** supplier invoice approval  
**Inputs:** `sop.md` (intended process) + `event_log.csv` (actual behavior)  
**Data:** fully synthetic, generated with a fixed seed. No client data.

## Dataset

`event_log.csv` — 40 cases, 284 events, 2026-09-01 → 2026-11-30.

| Column | Meaning |
|---|---|
| `case_id` | invoice id (`INV-001` … `INV-040`) |
| `activity` | process step |
| `timestamp` | completion time (local) |
| `resource` | actor or system |
| `cost_eur` | manual cost of the step |
| `outcome` | `completed` or `rejected` |

Regenerate with:

```bash
python generate_log.py > event_log.csv
```

Seed `42`, 40 cases. The generator is deterministic.

## Actual behavior (from the log)

| Variant | Cases | Path |
|---|---:|---|
| Happy path | 18 | receive → extract → match → approve → pay → archive |
| PO mismatch | 12 | … → resolve → re-match → approve → pay → archive |
| Double rework | 6 | … → resolve → match → resolve → match → approve → pay → archive |
| Rejected | 4 | … → resolve → archive |

Key numbers:

| Metric | Value |
|---|---:|
| Cases | 40 |
| Events | 284 |
| Variants | 4 |
| Cases with mismatch | 22 / 40 (55%) |
| Double-rework cases | 6 / 40 (15%) |
| Mean cycle time | **6.54 days** |
| Median cycle time | 6.69 days |
| P90 cycle time | 10.10 days |
| Mean wait before approval | **4.05 days** |
| Mean wait before payment | 2.21 days |
| Mean gap before mismatch resolution | 27.7 h |
| Mean gap before extraction | 1.5 h |

## What the pipeline should find

1. **The bottleneck is approval, not extraction.** Approval waits 4.05 days on
   average — the largest single contributor to the 6.54-day cycle time. Payment
   waits another 2.21 days.
2. **Extraction is the best AI use case by value/feasibility, but it will not fix
   the cycle time.** Automating extraction saves ~1.5 h per case and improves data
   quality (fewer mismatches), but the 4-day approval wait is a process/routing
   problem, not an extraction problem.
3. **Mismatch resolution is expensive and judgment-heavy.** 55% of cases enter the
   mismatch loop; 15% loop twice. This is a human-in-the-loop candidate, not a
   full automation candidate.
4. **The SOP says 2 working days for approval; the log says 4.05 days.** That is
   process drift, and it is the most valuable finding for management.
5. **Payment scheduling is rule-based and high-volume** — a good RPA candidate,
   but the savings are smaller than the approval fix.

## Expected ranking (AI Intervention Score)

| Rank | Activity | Type | Why |
|---:|---|---|---|
| 1 | Extract invoice data | `llm_extraction` | unstructured input, high volume, high feasibility |
| 2 | Match with PO | `ml` | structured data, historical labels, reduces rework |
| 3 | Schedule payment | `rpa` | deterministic, rule-based |
| 4 | Resolve mismatch | `human_in_the_loop` | judgment, supplier interaction, exceptions |
| 5 | Approve invoice | `do_not_automate` | regulated decision; automate routing/reminders only |

## Expected what-if

| Scenario | Cycle time | Note |
|---|---:|---|
| Current | 6.54 days | baseline |
| Extraction automated | ~6.4 days | saves ~1.5 h/case; quality improves |
| Approval routing + reminders | ~4.5 days | addresses the real bottleneck |
| Both | ~4.4 days | extraction does not move the bottleneck |
| Approval fully automated | risk ↑ | not recommended; decision stays human |

The honest conclusion: **the best AI use case is not the biggest cycle-time lever.**
Fix the approval wait with process design; use AI to remove the manual extraction
and the mismatch rework.

## How to use it

```bash
# from the repo root
make demo CASE=invoice-approval
```

Outputs (expected):

```
output/invoice-approval/
├── report.md
├── metrics.json
├── recommendations.json
├── model.pnml
└── figures/
```

## Notes

- The costs in the log are synthetic unit costs, not salaries.
- The SOP is intentionally realistic but simplified.
- The timestamps are completion times; the gap between two events includes both
  waiting and service time. The analysis separates them where the log allows.
- The case is designed to teach the difference between **automating a task** and
  **fixing a process**.
