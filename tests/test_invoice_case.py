import json
import unittest
from pathlib import Path

from flowprint.cli import compute_metrics, compute_scores, load_events

ROOT = Path(__file__).resolve().parents[1]


class InvoiceApprovalCaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        events = load_events(ROOT / "examples" / "invoice-approval" / "event_log.csv")
        cls.metrics = compute_metrics(events)
        rubric = json.loads(
            (ROOT / "examples" / "invoice-approval" / "rubric.json").read_text(encoding="utf-8")
        )
        cls.scores = compute_scores(rubric, cls.metrics)

    def test_dataset_shape(self):
        self.assertEqual(self.metrics["n_cases"], 40)
        self.assertEqual(self.metrics["n_events"], 284)
        self.assertEqual(self.metrics["n_variants"], 4)

    def test_cycle_time_is_stable(self):
        self.assertAlmostEqual(self.metrics["cycle_days"]["mean"], 6.54, places=2)

    def test_bottleneck_is_approval(self):
        top = max(self.scores, key=lambda row: row["mean_gap_hours"])
        self.assertEqual(top["activity"], "approve_invoice")

    def test_best_ai_case_is_extraction(self):
        self.assertEqual(self.scores[0]["activity"], "extract_invoice_data")


if __name__ == "__main__":
    unittest.main()
