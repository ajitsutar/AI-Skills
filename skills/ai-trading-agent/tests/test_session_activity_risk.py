"""Exercise the declared daily count and gross turnover through the risk evaluator."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal

from test_risk_and_execution import Fixture, ROOT


class SessionActivityRiskTests(Fixture):
    def setUp(self):
        super().setUp()
        self.activity = self.snapshot["session_activity"]
        self.filled_order = {
            "local_ref": "earlier", "submitted_at": self.snapshot["session"]["open"],
            "fills": [{"fill_id": "fill-1", "at": self.snapshot["as_of"], "quantity": "2", "price": "80"}]
        }
        self.activity["orders"] = [self.filled_order]

    def test_exact_limits_include_proposed_order_once(self):
        self.policy["limits"].update(max_orders_per_day=2, max_daily_turnover="2160.40")
        result = self.result()
        self.assertTrue(result["within_research_limits"], result)
        metrics = result["metrics"]["session_activity"]
        self.assertEqual(metrics["projected_order_count"], 2)
        self.assertEqual(Decimal(metrics["projected_gross_turnover"]), Decimal("2160.40"))
        self.assertFalse(result["enforces_execution"])
        self.policy["limits"].update(max_orders_per_day=1, max_daily_turnover="2160.39")
        self.assertEqual(self.result()["reasons"], ["DAILY_ORDER_COUNT_LIMIT", "DAILY_TURNOVER_LIMIT"])

    def test_working_sale_and_actual_fills_both_count_gross(self):
        self.filled_order["submitted_at"] = "2026-10-05T13:30:00Z"
        self.snapshot["open_orders"] = [{"local_ref": "earlier", "side": "sell", "symbol": "DEMO2",
                                         "sleeve": "core", "status": "cancel_pending",
                                         "remaining_quantity": "3", "reservation_price": "81"}]
        self.activity["orders"].append({"local_ref": "canceled", "submitted_at": self.snapshot["as_of"],
                                        "fills": []})
        metrics = self.result()["metrics"]["session_activity"]
        self.assertEqual(metrics["prior_order_count"], 1)
        self.assertEqual(Decimal(metrics["gross_fills"]), 160)
        self.assertEqual(Decimal(metrics["working_notional"]), 243)
        self.assertEqual(Decimal(metrics["projected_gross_turnover"]), Decimal("2403.40"))

    def test_unknown_or_mismatched_history_does_not_pass(self):
        for field, value in [("account_alias", "other"), ("session_open", "2026-10-05T13:30:00Z"),
                             ("as_of", "2026-10-06T13:59:00Z"), ("as_of", None),
                             ("complete", 1), ("orders", {})]:
            with self.subTest(field=field):
                self.snapshot["session_activity"] = dict(self.activity, **{field: value})
                self.blocked("SESSION_ACTIVITY_UNVERIFIED")
        del self.snapshot["session_activity"]
        self.blocked("SESSION_ACTIVITY_UNVERIFIED")

    def test_unknown_offset_and_sub_microsecond_time_are_unverified(self):
        for value in ("2026-10-06T14:00:00-00:00", "2026-10-06T14:00:00.0000009Z"):
            with self.subTest(value=value):
                self.filled_order["fills"][0]["at"] = value
                self.blocked("SESSION_ACTIVITY_UNVERIFIED")

    def test_duplicate_fill_future_fill_and_replayed_proposal(self):
        self.filled_order["fills"] *= 2
        self.blocked("SESSION_ACTIVITY_UNVERIFIED")
        self.filled_order["fills"].pop()
        self.filled_order["fills"][0]["at"] = "2026-10-06T14:00:01Z"
        self.blocked("SESSION_ACTIVITY_UNVERIFIED")
        self.filled_order["fills"].clear()
        self.filled_order["local_ref"] = self.order["id"]
        self.blocked("SESSION_ACTIVITY_UNVERIFIED")

    def test_unmatched_or_unpriced_working_order_is_unverified(self):
        working = {"local_ref": "absent", "symbol": "DEMO2", "sleeve": "core", "side": "sell",
                   "remaining_quantity": "1", "status": "partially_filled"}
        self.snapshot["open_orders"] = [working]
        self.blocked("SESSION_ACTIVITY_UNVERIFIED")
        working["local_ref"] = "earlier"
        self.blocked("SESSION_ACTIVITY_UNVERIFIED")

    def test_cli_rejects_ambiguous_session_completeness(self):
        source = (ROOT / "examples/snapshot.json").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.json"
            path.write_text(source.replace('"complete": true', '"complete": false, "complete": true'),
                            encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/risk_engine.py"),
                                     str(ROOT / "templates/policy.example.json"), str(path),
                                     str(ROOT / "examples/order.json"), "--as-of", self.snapshot["as_of"]],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("duplicate", result.stderr.lower())

    def test_sale_of_owned_shares_reports_turnover(self):
        self.snapshot["positions"] = [{"symbol": "DEMO", "quantity": "20", "mark": "100",
                                       "sleeve": "intraday", "stop_price": "98", "sector": "technology"}]
        self.snapshot["cash"] = "98000"
        self.order["side"] = "sell"
        self.policy["limits"]["max_daily_turnover"] = "100"
        result = self.result()
        self.assertEqual(result["reasons"], ["DAILY_TURNOVER_LIMIT"])
        self.assertFalse(result["enforces_execution"])
