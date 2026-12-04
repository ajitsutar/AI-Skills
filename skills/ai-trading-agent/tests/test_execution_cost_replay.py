import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from execution_cost_replay import replay


class ExecutionCostTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / "examples/execution-cost-cohort.json").read_text())

    def test_signed_contributions_weight_by_intended_notional(self):
        out = replay(self.doc)
        a, b = (r["costs"] for r in out["orders"])
        self.assertEqual((a["execution_cost_vs_arrival"], a["delay_cost"], a["opportunity_cost"], a["fees"]), (6, 6, 16, 1))
        self.assertEqual(b["total_shortfall"], 10)
        self.assertEqual(out["aggregate"]["total_shortfall"], 39)
        self.assertEqual(out["aggregate"]["shortfall_bps"], 325)

    def test_unfilled_kept_and_missing_benchmarks_withhold_aggregate(self):
        order = self.doc["orders"][0]
        order["fills"] = []
        self.assertEqual(replay(self.doc)["orders"][0]["costs"]["opportunity_cost"], 40)
        order["terminal_price"] = None
        out = replay(self.doc)
        self.assertEqual(out["orders"][0]["missing"], ["terminal_price"])
        self.assertIsNone(out["aggregate"])
        self.doc["orders"].pop()
        self.assertEqual(replay(self.doc)["missing_orders"], ["sell-b"])

    def test_duplicate_cross_order_fills_are_rejected(self):
        self.doc["orders"][1]["fills"][0]["id"] = "fill-a"
        with self.assertRaisesRegex(ValueError, "DUPLICATE_FILL"):
            replay(self.doc)

    def test_predecision_fills_future_horizons_currency_and_overfills_are_rejected(self):
        order = self.doc["orders"][0]
        fill = order["fills"][0]
        for obj, key, wrong, message in [(fill, "at", order["decision"]["at"], "FILL_OUTSIDE"),
                (order, "horizon_at", "2025-01-01T12:00:00Z", "INCOMPLETE_HORIZON"),
                (order, "currency", "EUR", "SIDE_OR_CURRENCY"), (fill, "quantity", 10.00000000001, "OVERFILL")]:
            with self.subTest(key=key):
                prev, obj[key] = obj[key], wrong
                with self.assertRaisesRegex(ValueError, message):
                    replay(self.doc)
                obj[key] = prev
