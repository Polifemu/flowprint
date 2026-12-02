"""Flowprint — from a business process to a Petri net and an AI automation plan.

This is the first vertical slice: it reads an event log, computes process
metrics, scores activities with the AI Intervention Score, optionally exports a
Petri net (DFG-based) and writes a consulting-style report.

It is intentionally dependency-light. Petri net export uses `petrinet-lab` if it
is available (sibling checkout or FLOWPRINT_PETRINET_SRC).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------


def load_events(path: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            row["timestamp"] = datetime.fromisoformat(row["timestamp"])
            row["cost_eur"] = float(row.get("cost_eur") or 0)
            events.append(row)
    if not events:
        raise SystemExit(f"no events in {path}")
    return events


def group_cases(events: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    cases: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        cases[event["case_id"]].append(event)
    for case_events in cases.values():
        case_events.sort(key=lambda e: e["timestamp"])
    return dict(cases)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round(p * (len(ordered) - 1)))))
    return ordered[index]


def compute_metrics(events: list[dict[str, Any]]) -> dict[str, Any]:
    cases = group_cases(events)
    n_cases = len(cases)

    cycle_days = [
        (case_events[-1]["timestamp"] - case_events[0]["timestamp"]).total_seconds() / 86400
        for case_events in cases.values()
    ]

    activity_counts: Counter[str] = Counter()
    activity_cases: Counter[str] = Counter()
    gaps: dict[str, list[float]] = defaultdict(list)
    costs: Counter[str] = Counter()
    dfg: Counter[tuple[str, str]] = Counter()

    for case_events in cases.values():
        seen: set[str] = set()
        for index, event in enumerate(case_events):
            activity = event["activity"]
            activity_counts[activity] += 1
            costs[activity] += event["cost_eur"]
            if activity not in seen:
                activity_cases[activity] += 1
                seen.add(activity)
            if index > 0:
                previous = case_events[index - 1]
                gap_hours = (event["timestamp"] - previous["timestamp"]).total_seconds() / 3600
                gaps[activity].append(gap_hours)
                dfg[(previous["activity"], activity)] += 1

    variants = Counter(tuple(e["activity"] for e in case_events) for case_events in cases.values())
    rework = {
        activity: sum(
            1 for case_events in cases.values()
            if sum(1 for e in case_events if e["activity"] == activity) > 1
        )
        for activity in activity_counts
    }

    activity_metrics = {}
    total_elapsed = statistics.mean(cycle_days) * n_cases
    for activity, count in activity_counts.items():
        activity_gaps = gaps.get(activity, [])
        mean_gap = statistics.mean(activity_gaps) if activity_gaps else 0.0
        share = (mean_gap / 24 * count) / total_elapsed if total_elapsed else 0.0
        activity_metrics[activity] = {
            "count": count,
            "case_coverage": activity_cases[activity],
            "case_coverage_pct": round(100 * activity_cases[activity] / n_cases, 1),
            "mean_gap_hours": round(mean_gap, 2),
            "median_gap_hours": round(statistics.median(activity_gaps), 2) if activity_gaps else 0.0,
            "p90_gap_hours": round(percentile(activity_gaps, 0.9), 2),
            "cycle_time_share_pct": round(100 * share, 1),
            "total_cost_eur": round(costs[activity], 2),
            "rework_cases": rework[activity],
            "rework_rate_pct": round(100 * rework[activity] / n_cases, 1),
        }

    return {
        "case": cases,
        "n_cases": n_cases,
        "n_events": len(events),
        "cycle_days": {
            "mean": round(statistics.mean(cycle_days), 2),
            "median": round(statistics.median(cycle_days), 2),
            "p90": round(percentile(cycle_days, 0.9), 2),
            "min": round(min(cycle_days), 2),
            "max": round(max(cycle_days), 2),
        },
        "activities": activity_metrics,
        "dfg": [
            {"source": source, "target": target, "count": count}
            for (source, target), count in sorted(dfg.items(), key=lambda item: -item[1])
        ],
        "variants": [
            {"count": count, "path": list(path)} for path, count in variants.most_common()
        ],
        "n_variants": len(variants),
        "total_cost_eur": round(sum(costs.values()), 2),
        "period": {
            "start": min(e["timestamp"] for e in events).isoformat(sep=" "),
            "end": max(e["timestamp"] for e in events).isoformat(sep=" "),
        },
    }


# ---------------------------------------------------------------------------
# AI Intervention Score
# ---------------------------------------------------------------------------


def weighted(features: dict[str, float], weights: dict[str, float]) -> float:
    return sum(features[key] * weight for key, weight in weights.items())


def compute_scores(rubric: dict[str, Any], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    weights = rubric["weights"]
    rows = []

    raw_effort = {}
    for activity, spec in rubric["activities"].items():
        features = spec["features"]
        raw_effort[activity] = weighted(features, weights["E"])

    min_effort = min(raw_effort.values())
    max_effort = max(raw_effort.values())
    span = max_effort - min_effort or 1.0

    for activity, spec in rubric["activities"].items():
        features = spec["features"]
        a = weighted(features, weights["A"])
        cap = spec.get("caps", {}).get("A")
        if cap is not None:
            a = min(a, cap)
        v = weighted(features, weights["V"])
        f = weighted(features, weights["F"])
        raw_e = raw_effort[activity]
        e = 0.1 + 0.9 * (raw_e - min_effort) / span if span else 0.5

        priority = (v * f * a) / e if e else 0.0
        activity_metrics = metrics["activities"].get(activity, {})
        rows.append(
            {
                "activity": activity,
                "label": spec["label"],
                "type": spec["type"],
                "rationale": spec["rationale"],
                "A": round(a, 3),
                "V": round(v, 3),
                "F": round(f, 3),
                "E": round(e, 3),
                "priority": priority,
                "count": activity_metrics.get("count", 0),
                "mean_gap_hours": activity_metrics.get("mean_gap_hours", 0.0),
                "sla_days": spec.get("sla_days"),
                "sla_delta_pct": None,
            }
        )

    max_priority = max(row["priority"] for row in rows) or 1.0
    for row in rows:
        row["priority_norm"] = round(100 * row["priority"] / max_priority, 0)
        if row["sla_days"] and row["mean_gap_hours"]:
            actual_days = row["mean_gap_hours"] / 24
            row["sla_delta_pct"] = round(100 * (actual_days - row["sla_days"]) / row["sla_days"], 0)

    rows.sort(key=lambda row: row["priority"], reverse=True)
    return rows


# ---------------------------------------------------------------------------
# What-if (linear approximation until the Petri simulation lands)
# ---------------------------------------------------------------------------


def what_if(metrics: dict[str, Any], scores: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_activity = {row["activity"]: row for row in scores}
    baseline = metrics["cycle_days"]["mean"]

    def gap_days(activity: str) -> float:
        row = by_activity.get(activity)
        return (row["mean_gap_hours"] / 24) if row else 0.0

    def subtract(*reductions: tuple[str, float]) -> float:
        value = baseline
        for activity, factor in reductions:
            value -= gap_days(activity) * factor
        return round(value, 2)

    return [
        {
            "scenario": "Current",
            "cycle_days": round(baseline, 2),
            "delta_days": 0.0,
            "note": "baseline from the event log",
        },
        {
            "scenario": "Extract invoice data automated",
            "cycle_days": subtract(("extract_invoice_data", 0.9)),
            "delta_days": round(-gap_days("extract_invoice_data") * 0.9, 2),
            "note": "saves handling time; quality improves; bottleneck unchanged",
        },
        {
            "scenario": "Approval routing + reminders",
            "cycle_days": subtract(("approve_invoice", 0.5)),
            "delta_days": round(-gap_days("approve_invoice") * 0.5, 2),
            "note": "process fix, not AI: addresses the real bottleneck",
        },
        {
            "scenario": "Extraction + approval routing",
            "cycle_days": subtract(("extract_invoice_data", 0.9), ("approve_invoice", 0.5)),
            "delta_days": round(
                -gap_days("extract_invoice_data") * 0.9 - gap_days("approve_invoice") * 0.5, 2
            ),
            "note": "the AI use case plus the process fix",
        },
        {
            "scenario": "Mismatch triage (human decides)",
            "cycle_days": subtract(("resolve_mismatch", 0.3)),
            "delta_days": round(-gap_days("resolve_mismatch") * 0.3, 2),
            "note": "LLM prepares the case; procurement decides",
        },
        {
            "scenario": "Approval fully automated",
            "cycle_days": subtract(("approve_invoice", 1.0)),
            "delta_days": round(-gap_days("approve_invoice"), 2),
            "note": "NOT recommended: regulated decision, risk ↑",
        },
    ]


# ---------------------------------------------------------------------------
# Petri net export (DFG-based, dependency-free)
# ---------------------------------------------------------------------------


def _write_pnml(
    out_path: Path,
    places: list[tuple[str, str, int]],
    transitions: list[tuple[str, str]],
    arcs: list[tuple[str, str]],
) -> None:
    """Write a PNML core-model file without external dependencies."""
    import xml.etree.ElementTree as ET

    root = ET.Element("pnml")
    net = ET.SubElement(
        root, "net", {"id": "flowprint_dfg", "type": "http://www.pnml.org/version-2009/grammar/pnmlcoremodel"}
    )
    for place_id, name, initial in places:
        element = ET.SubElement(net, "place", {"id": place_id})
        if name:
            name_element = ET.SubElement(element, "name")
            ET.SubElement(name_element, "text").text = name
        if initial:
            marking = ET.SubElement(element, "initialMarking")
            ET.SubElement(marking, "text").text = str(initial)
    for transition_id, name in transitions:
        element = ET.SubElement(net, "transition", {"id": transition_id})
        if name:
            name_element = ET.SubElement(element, "name")
            ET.SubElement(name_element, "text").text = name
    for index, (source, target) in enumerate(arcs, start=1):
        ET.SubElement(net, "arc", {"id": f"a{index}", "source": source, "target": target})
    ET.indent(root, space="  ")
    out_path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode"),
        encoding="utf-8",
    )


def export_petri_net(metrics: dict[str, Any], out_path: Path) -> str:
    activities = sorted(metrics["activities"])
    places: list[tuple[str, str, int]] = [("p_start", "start", 1)]
    transitions: list[tuple[str, str]] = [(f"t_{activity}", activity) for activity in activities]
    arcs: list[tuple[str, str]] = []

    edges = Counter()
    starts = Counter()
    ends = Counter()
    for case_events in metrics["case"].values():
        if not case_events:
            continue
        starts[case_events[0]["activity"]] += 1
        ends[case_events[-1]["activity"]] += 1
        for previous, current in zip(case_events, case_events[1:]):
            edges[(previous["activity"], current["activity"])] += 1

    for activity in starts:
        arcs.append(("p_start", f"t_{activity}"))

    for index, (source, target) in enumerate(sorted(edges)):
        place = f"p_{index:02d}_{source}__{target}"
        places.append((place, "", 0))
        arcs.append((f"t_{source}", place))
        arcs.append((place, f"t_{target}"))

    for activity in ends:
        place = f"p_end_{activity}"
        places.append((place, "", 0))
        arcs.append((f"t_{activity}", place))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    _write_pnml(out_path, places, transitions, arcs)
    return f"written ({out_path})"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def _fmt(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}"


def render_report(
    metrics: dict[str, Any],
    scores: list[dict[str, Any]],
    scenarios: list[dict[str, Any]],
    source: Path,
    petri_status: str,
) -> str:
    cycle = metrics["cycle_days"]
    bottleneck = max(scores, key=lambda row: row["mean_gap_hours"])
    best_ai = next((row for row in scores if row["type"] in {"llm_extraction", "ml", "agentic_workflow"}), scores[0])
    top_variant = metrics["variants"][0]

    lines = []
    lines.append("# Flowprint — invoice approval assessment\n")
    lines.append(f"**Source:** `{source}`  ")
    lines.append(f"**Period:** {metrics['period']['start']} → {metrics['period']['end']}  ")
    lines.append(f"**Cases:** {metrics['n_cases']} · **Events:** {metrics['n_events']} · **Variants:** {metrics['n_variants']}\n")

    lines.append("## Executive summary\n")
    lines.append(
        f"1. **The bottleneck is {bottleneck['label'].lower()}**, with a mean wait of "
        f"{_fmt(bottleneck['mean_gap_hours'] / 24)} days. Cycle time is "
        f"{_fmt(cycle['mean'])} days (p90 {_fmt(cycle['p90'])})."
    )
    lines.append(
        f"2. **The best AI use case is {best_ai['label'].lower()}** "
        f"(priority {int(best_ai['priority_norm'])}/100, type `{best_ai['type']}`), "
        "but it is not the biggest cycle-time lever."
    )
    lines.append(
        "3. **Fix the approval wait with process design first.** Automating the "
        "approval decision is not recommended; routing and reminders are.\n"
    )

    lines.append("## Data\n")
    lines.append("| Metric | Value |")
    lines.append("|---|---:|")
    lines.append(f"| Cases | {metrics['n_cases']} |")
    lines.append(f"| Events | {metrics['n_events']} |")
    lines.append(f"| Variants | {metrics['n_variants']} |")
    lines.append(f"| Mean cycle time | {_fmt(cycle['mean'])} days |")
    lines.append(f"| Median cycle time | {_fmt(cycle['median'])} days |")
    lines.append(f"| P90 cycle time | {_fmt(cycle['p90'])} days |")
    lines.append(f"| Total manual cost | € {_fmt(metrics['total_cost_eur'])} |")
    lines.append(
        f"| Top variant | {top_variant['count']} cases: "
        + " → ".join(top_variant["path"])
        + " |\n"
    )

    lines.append("## Process map (directly-follows)\n")
    lines.append("```mermaid")
    lines.append("flowchart LR")

    def node_id(activity: str) -> str:
        return "t_" + re.sub(r"[^a-zA-Z0-9_]", "_", activity)

    for activity, row in metrics["activities"].items():
        lines.append(f'  {node_id(activity)}["{activity} ({row["count"]})"]')
    for edge in metrics["dfg"]:
        lines.append(f'  {node_id(edge["source"])} -->|{edge["count"]}| {node_id(edge["target"])}')
    lines.append("```\n")

    lines.append("## Activity metrics\n")
    lines.append("| Activity | Count | Coverage | Mean gap (h) | P90 gap (h) | Share of cycle | Rework |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for activity, row in sorted(metrics["activities"].items(), key=lambda kv: -kv[1]["mean_gap_hours"]):
        lines.append(
            f"| {activity} | {row['count']} | {row['case_coverage_pct']}% | "
            f"{_fmt(row['mean_gap_hours'])} | {_fmt(row['p90_gap_hours'])} | "
            f"{row['cycle_time_share_pct']}% | {row['rework_rate_pct']}% |"
        )
    lines.append("")

    lines.append("## AI Intervention Score\n")
    lines.append("| Rank | Activity | A | V | F | E | Priority | Type | SLA delta |")
    lines.append("|---:|---|---:|---:|---:|---:|---:|---|---:|")
    for rank, row in enumerate(scores, start=1):
        sla = f"{row['sla_delta_pct']:+.0f}%" if row["sla_delta_pct"] is not None else "—"
        lines.append(
            f"| {rank} | {row['label']} | {row['A']:.2f} | {row['V']:.2f} | "
            f"{row['F']:.2f} | {row['E']:.2f} | **{int(row['priority_norm'])}** | "
            f"`{row['type']}` | {sla} |"
        )
    lines.append("")
    lines.append(
        "Formula: `Priority = (V × F × A) / E`, normalized to 0–100. "
        "`A` = automatability, `V` = value, `F` = feasibility, `E` = effort. "
        "SLA delta compares the observed mean gap with the SOP target.\n"
    )

    lines.append("## What-if (linear approximation)\n")
    lines.append("| Scenario | Cycle time (days) | Delta (days) | Note |")
    lines.append("|---|---:|---:|---|")
    for scenario in scenarios:
        lines.append(
            f"| {scenario['scenario']} | {_fmt(scenario['cycle_days'])} | "
            f"{scenario['delta_days']:+.2f} | {scenario['note']} |"
        )
    lines.append("")
    lines.append(
        "This is a linear approximation, not the final Petri net simulation. "
        "It assumes the gap reduction is independent per activity; the simulation "
        "will model concurrency, capacity and queues.\n"
    )

    lines.append("## Recommendations\n")
    for rank, row in enumerate(scores[:3], start=1):
        lines.append(f"### {rank}. {row['label']} — `{row['type']}`\n")
        lines.append(
            f"- **Why:** {row['rationale']}\n"
            f"- **Evidence:** {row['count']} events, mean gap {_fmt(row['mean_gap_hours'])} h, "
            f"priority {int(row['priority_norm'])}/100.\n"
            f"- **Next step:** pilot on a bounded sample; define a deterministic success check.\n"
        )
    lines.append(
        "### Process recommendation (not AI)\n\n"
        f"- **Approval routing + reminders:** the approval wait is "
        f"{_fmt(bottleneck['mean_gap_hours'] / 24)} days vs a 2-day SLA. "
        "This is the largest cycle-time lever and does not require an AI model.\n"
    )

    lines.append("## Method and limits\n")
    lines.append(
        "- Metrics are computed deterministically from the event log.\n"
        "- Scores use the rubric in `rubric.json`; features are expert assumptions, "
        "not learned from data.\n"
        "- Confidence is limited by the synthetic, single-source log. A real case "
        "needs cost data, a validated model and stakeholder review.\n"
        f"- Petri net export: {petri_status}.\n"
    )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def analyze(log_path: Path, rubric_path: Path, out_dir: Path) -> dict[str, Any]:
    events = load_events(log_path)
    metrics = compute_metrics(events)
    rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    scores = compute_scores(rubric, metrics)
    scenarios = what_if(metrics, scores)

    out_dir.mkdir(parents=True, exist_ok=True)
    petri_status = export_petri_net(metrics, out_dir / "model.pnml")

    report = render_report(metrics, scores, scenarios, log_path, petri_status)
    (out_dir / "report.md").write_text(report, encoding="utf-8")

    metrics_out = {
        key: value
        for key, value in metrics.items()
        if key != "case"
    }
    (out_dir / "metrics.json").write_text(
        json.dumps(metrics_out, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    recommendations = {
        "case": rubric.get("case"),
        "generated_from": str(log_path),
        "ranking": [
            {
                "rank": index,
                "activity": row["activity"],
                "label": row["label"],
                "type": row["type"],
                "priority": int(row["priority_norm"]),
                "A": row["A"],
                "V": row["V"],
                "F": row["F"],
                "E": row["E"],
                "evidence": {
                    "events": row["count"],
                    "mean_gap_hours": row["mean_gap_hours"],
                    "sla_days": row["sla_days"],
                    "sla_delta_pct": row["sla_delta_pct"],
                },
                "rationale": row["rationale"],
            }
            for index, row in enumerate(scores, start=1)
        ],
        "what_if": scenarios,
    }
    (out_dir / "recommendations.json").write_text(
        json.dumps(recommendations, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return {"metrics": metrics, "scores": scores, "scenarios": scenarios, "petri": petri_status}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="flowprint")
    sub = parser.add_subparsers(dest="command", required=True)

    analyze_parser = sub.add_parser("analyze", help="analyze an event log and write a report")
    analyze_parser.add_argument("--log", type=Path, required=True)
    analyze_parser.add_argument("--rubric", type=Path, required=True)
    analyze_parser.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.command == "analyze":
        result = analyze(args.log, args.rubric, args.out)
        print(f"report: {args.out / 'report.md'}")
        print(f"metrics: {args.out / 'metrics.json'}")
        print(f"recommendations: {args.out / 'recommendations.json'}")
        print(f"petri net: {result['petri']}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
