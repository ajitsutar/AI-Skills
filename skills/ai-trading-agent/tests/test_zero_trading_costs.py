"""Check new simulation defaults separately from supplied cost records."""
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import costed_bar_replay
import planning_alignment
import risk_engine
import strategy_lab
import strategy_research
from test_strategy_research import AS_OF, daily, intraday


class ZeroTradingCosts(unittest.TestCase):
    def test_round_trip_and_variants(self):
        bars = daily([10, 10, 10, 12, 10, 8, 8])
        common = dict(fast=2, slow=3)
        run = strategy_research.dual_sma(bars, AS_OF, **common)
        self.assertEqual(run, strategy_research.dual_sma(bars, AS_OF, cost_per_side_bps=0, **common))
        self.assertAlmostEqual(run["final_equity"], 8 / 12)
        self.assertEqual([f["fee"] for f in run["fills"]], [0, 0])
        variants = [dict(id="default", **common), dict(id="costed", cost_per_side_bps=10, **common)]
        first, second = strategy_research.dual_sma_variants(bars, AS_OF, variants)["runs"]
        self.assertEqual(first["result"], run)
        self.assertEqual(set(second["changed_parameters"]), {"cost_per_side_bps"})
        self.assertAlmostEqual(second["result"]["final_equity"], 8 * .999 / (12 * 1.001))

    def test_intraday_preserves_open_price_and_explicit_fee(self):
        bars = intraday()
        run = strategy_research.opening_range(bars, AS_OF)
        zero = strategy_research.opening_range(bars, AS_OF, slippage_bps=0, fee_per_share=0)
        self.assertEqual(run, zero)
        self.assertEqual(run["result"]["trades"][0]["entry_price"], bars[4]["open"])
        fees = strategy_research.opening_range(bars, AS_OF, fee_per_share=.01)
        self.assertEqual(fees["parameters"]["slippage_bps"], 0)
        self.assertLess(fees["result"]["return"], run["result"]["return"])

    def test_daily_cli_and_walk_forward(self):
        path = ROOT / "examples/fictional-daily.csv"
        bars = strategy_lab.read_bars(path)
        for flags, method in (([], strategy_lab.replay), (["--walk-forward"], strategy_lab.walk_forward)):
            with self.subTest(flags=flags):
                cmd = [sys.executable, "-B", str(ROOT / "scripts/strategy_lab.py"),
                       str(path), "--strategy", "sma_trend", *flags]
                result = json.loads(subprocess.check_output(cmd))
                self.assertEqual(result, method(bars, "sma_trend", slippage_bps=0, fee_per_share=0))
                charged = json.loads(subprocess.check_output(cmd + ["--slippage-bps", "5"]))
                self.assertEqual(charged["assumptions"]["fee_per_share"], 0)
                self.assertEqual(charged["assumptions"]["slippage_bps"], 5)
                self.assertNotEqual(result.get("folds", result.get("buy_hold_return")),
                                    charged.get("folds", charged.get("buy_hold_return")))

    def test_invalid_costs_are_rejected_even_before_the_first_fold(self):
        for field in ("slippage_bps", "fee_per_share"):
            for invalid in (True, None, -1, float("nan"), float("inf")):
                with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                    strategy_lab.walk_forward([], "sma_trend", **{field: invalid})

    def test_sizing_and_new_policies(self):
        args = (100000, 100, 98, ".001", 5000)
        self.assertEqual(risk_engine.size_tactical(*args)["quantity"], "50")
        self.assertEqual(risk_engine.size_tactical(*args, slippage_bps=5)["quantity"], "47")
        for name in ("policy", "personal-policy"):
            policy = json.loads((ROOT / f"templates/{name}.example.json").read_bytes())
            limits = policy["limits"]
            self.assertEqual(limits["slippage_bps"], 0)
            self.assertEqual(Decimal(limits["fee_per_share"]), 0)
            self.assertGreater(Decimal(limits["max_spread_bps"]), 0)

    def test_supplied_costs_are_still_required_and_counted_once(self):
        doc = json.loads((ROOT / "examples/costed-bar-replay.json").read_bytes())
        self.assertEqual(costed_bar_replay.simulate(doc)["cash"], "829.712983")
        del doc["costs"]["fixed_fee"]
        with self.assertRaises(ValueError):
            costed_bar_replay.simulate(doc)
        for basis, pnl in (("gross_before_costs", "10"), ("net_after_costs", "7")):
            record = dict(role="supplied_observation", pnl_basis=basis, currency="USD",
                          trades=[dict(id="sample", pnl=pnl, fees="2", slippage="1")])
            out = planning_alignment.trade_history_costs(record)
            self.assertEqual((out["gross"]["total"], out["net"]["total"]), ("10", "7"))
