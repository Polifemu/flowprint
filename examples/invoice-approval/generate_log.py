#!/usr/bin/env python3
"""Generate a reproducible synthetic event log for the invoice-approval case.

The process is intentionally realistic: a happy path, PO mismatches, rework
loops, and rejected invoices. Waiting time is separated from service time so the
analysis can find the approval bottleneck.

Usage:
    python generate_log.py > event_log.csv
"""

from __future__ import annotations

import csv
import random
import sys
from datetime import datetime, timedelta

SEED = 42
N_CASES = 40
START = datetime(2026, 9, 1, 8, 0, 0)
END = datetime(2026, 11, 30, 18, 0, 0)

ACTIVITIES = {
    "receive_invoice": ("system", 1.0),
    "extract_invoice_data": ("ap_clerk", 4.0),
    "match_with_po": ("ap_clerk", 2.0),
    "resolve_mismatch": ("procurement", 14.0),
    "approve_invoice": ("manager", 8.0),
    "schedule_payment": ("treasury", 1.0),
    "archive": ("system", 0.5),
}

RESOURCES = {
    "ap_clerk": ["ap_clerk_1", "ap_clerk_2"],
    "procurement": ["procurement_1"],
    "manager": ["manager_1"],
    "treasury": ["treasury_1"],
    "system": ["system"],
}


def minutes(rng: random.Random, low: float, high: float) -> float:
    return rng.uniform(low, high)


def pick_resource(rng: random.Random, role: str) -> str:
    return rng.choice(RESOURCES[role])


def add_event(events, case_id, activity, when, rng):
    role, cost = ACTIVITIES[activity]
    events.append(
        {
            "case_id": case_id,
            "activity": activity,
            "timestamp": when.replace(microsecond=0).isoformat(sep=" "),
            "resource": pick_resource(rng, role),
            "cost_eur": f"{cost:.2f}",
            "outcome": "completed",
        }
    )


def build_case(rng: random.Random, case_id: str, variant: str):
    events = []
    t = START + timedelta(
        days=rng.randint(0, (END - START).days),
        hours=rng.randint(0, 8),
        minutes=rng.randint(0, 59),
    )

    add_event(events, case_id, "receive_invoice", t, rng)
    t += timedelta(minutes=minutes(rng, 5, 180))

    add_event(events, case_id, "extract_invoice_data", t, rng)
    t += timedelta(minutes=minutes(rng, 8, 35))

    add_event(events, case_id, "match_with_po", t, rng)
    t += timedelta(minutes=minutes(rng, 3, 20))

    if variant == "happy":
        # Manager approval is the bottleneck: 1–5 working days, occasionally 8.
        wait_days = rng.choice([1, 2, 2, 3, 3, 4, 5, 8])
        t += timedelta(days=wait_days, hours=rng.randint(0, 6))
        add_event(events, case_id, "approve_invoice", t, rng)
        t += timedelta(hours=minutes(rng, 1, 6))
        # Payment run: up to 3 days.
        t += timedelta(days=rng.choice([1, 2, 3]), hours=rng.randint(0, 5))
        add_event(events, case_id, "schedule_payment", t, rng)
        t += timedelta(minutes=minutes(rng, 5, 30))
        add_event(events, case_id, "archive", t, rng)

    elif variant == "mismatch":
        # PO mismatch: wait for procurement, resolve, then re-match.
        t += timedelta(hours=minutes(rng, 4, 48))
        add_event(events, case_id, "resolve_mismatch", t, rng)
        t += timedelta(minutes=minutes(rng, 15, 60))
        add_event(events, case_id, "match_with_po", t, rng)
        t += timedelta(minutes=minutes(rng, 5, 30))
        wait_days = rng.choice([1, 2, 3, 4, 6])
        t += timedelta(days=wait_days, hours=rng.randint(0, 6))
        add_event(events, case_id, "approve_invoice", t, rng)
        t += timedelta(days=rng.choice([1, 2, 3]), hours=rng.randint(0, 5))
        add_event(events, case_id, "schedule_payment", t, rng)
        t += timedelta(minutes=minutes(rng, 5, 30))
        add_event(events, case_id, "archive", t, rng)

    elif variant == "rework":
        # Two mismatch loops: the dossier quality is poor.
        for _ in range(2):
            t += timedelta(hours=minutes(rng, 2, 36))
            add_event(events, case_id, "resolve_mismatch", t, rng)
            t += timedelta(minutes=minutes(rng, 10, 45))
            add_event(events, case_id, "match_with_po", t, rng)
            t += timedelta(minutes=minutes(rng, 5, 25))
        wait_days = rng.choice([2, 3, 4, 5, 7])
        t += timedelta(days=wait_days, hours=rng.randint(0, 6))
        add_event(events, case_id, "approve_invoice", t, rng)
        t += timedelta(days=rng.choice([1, 2, 3]), hours=rng.randint(0, 5))
        add_event(events, case_id, "schedule_payment", t, rng)
        t += timedelta(minutes=minutes(rng, 5, 30))
        add_event(events, case_id, "archive", t, rng)

    else:  # rejected
        t += timedelta(hours=minutes(rng, 4, 72))
        add_event(events, case_id, "resolve_mismatch", t, rng)
        t += timedelta(minutes=minutes(rng, 10, 40))
        add_event(events, case_id, "archive", t, rng)
        events[-1]["outcome"] = "rejected"

    return events


def main() -> int:
    rng = random.Random(SEED)
    variants = (
        ["happy"] * 18 + ["mismatch"] * 12 + ["rework"] * 6 + ["rejected"] * 4
    )
    rng.shuffle(variants)

    rows = []
    for i, variant in enumerate(variants, start=1):
        case_id = f"INV-{i:03d}"
        rows.extend(build_case(rng, case_id, variant))

    rows.sort(key=lambda r: (r["case_id"], r["timestamp"]))
    writer = csv.DictWriter(
        sys.stdout,
        fieldnames=["case_id", "activity", "timestamp", "resource", "cost_eur", "outcome"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
