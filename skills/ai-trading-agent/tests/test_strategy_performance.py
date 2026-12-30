import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from strategy_validation import evaluate_evidence
from platform_readiness import clock


class StrategyPerformanceTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        bundle = json.loads((ROOT / "examples/strategy-performance-fictional.json").read_bytes())
        self.report, self.criteria, self.sources = (bundle[k] for k in ("report", "criteria", "sources"))
        self.protocol = self.criteria["performance_reconciliation"]
        self.portfolio = self.sources["forward_paper-portfolio.json"]
        self.benchmark = self.sources["forward_paper-benchmark.json"]
        for path, document in self.sources.items():
            self.assertEqual(self.write(path, document), self.report["input_hashes"][path])
        self.cutoff = clock("2024-04-05T18:00:00Z")

    def write(self, path, document):
        raw = (json.dumps(document, indent=2) + "\n").encode()
        (self.root / path).write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def evaluate(self):
        for path, source in self.sources.items():
            self.report["input_hashes"][path] = self.write(path, source)
        return evaluate_evidence(self.report, self.criteria, "example-long", "1", self.cutoff,
                                 evidence_root=self.root)

    def failed_forward(self, reason):
        result = self.evaluate()
        self.assertFalse(result["eligible_for_promotion_review"], result)
        phase = result["performance_reconciliation"]["phases"]["forward_paper"]
        self.assertIn(reason, str(phase["issues"]))
        return phase

    def test_invalid_phase_clocks_fail_even_when_all_registered_bytes_match(self):
        for phase, window in self.report["windows"].items():
            for field in ("start", "end"):
                original = window[field]
                for suffix in ("-00:00", "+01:99", "+24:00", ""):
                    with self.subTest(phase=phase, field=field, offset=suffix):
                        window[field] = "2024-01-15T21:00:00" + suffix
                        result = self.evaluate()
                        self.assertFalse(result["eligible_for_promotion_review"])
                        self.assertIn("INVALID_STRATEGY_WINDOW_TIMESTAMP:" + phase, result["reasons"])
                        self.assertEqual(result["artifact_verification"], "ALL_REGISTERED_BYTES_MATCH")
                window[field] = original
        self.assertTrue(self.evaluate()["eligible_for_promotion_review"])

    def test_normal_cli_applies_flow_adjustment_costs_and_sampled_opening_peak(self):
        self.write("report.json", self.report)
        self.write("criteria.json", self.criteria)
        run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/strategy_validation.py"),
                              "report.json", "criteria.json", "--evidence-root", str(self.root),
                              "--as-of", self.cutoff.isoformat()], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
        result = json.loads(run.stdout)
        self.assertTrue(result["performance_reconciliation"]["all_claims_and_criteria_met"])
        self.assertFalse(result["observed_performance_verified"])
        for row in result["performance_reconciliation"]["phases"].values():
            self.assertEqual(row["portfolio_coverage"]["expected"], 3)
            facts = row["calculated"]
            self.assertAlmostEqual(float(facts["portfolio_net_total_return"]), 0.125)
            self.assertAlmostEqual(float(facts["benchmark_total_return"]), 0.04)
            self.assertAlmostEqual(float(facts["max_drawdown"]), 0.1)
            self.assertEqual(float(facts["net_expectancy_per_trade"]), 2)
            self.assertEqual(set(row["claim_checks"].values()), {"MATCH"})

    def test_favorable_claims_on_losing_forward_book_cannot_pass(self):
        self.portfolio["marks"][2].update(net_nav=99, gross_pnl=-10)
        row = self.failed_forward("RECOMPUTED_EXCESS_RETURN_BELOW_MINIMUM")
        self.assertAlmostEqual(float(row["calculated"]["net_excess_return_vs_matched_benchmark"]), -0.23)
        self.assertIn("RECOMPUTED_DRAWDOWN_EXCEEDS_MAXIMUM", row["issues"])

    def test_different_costs_break_the_account_bridge(self):
        self.portfolio["marks"][1]["costs"] = 0
        row = self.failed_forward("NAV_GROSS_COST_FLOW_BRIDGE_MISMATCH")
        self.assertNotIn("calculated", row)

    def test_partial_missing_duplicate_future_and_mismatched_benchmark_clocks(self):
        marks = self.benchmark["marks"]
        marks[1] = dict(marks[0])
        marks[2]["available_at"] = "2024-04-06T20:00:00Z"
        row = self.failed_forward("VALUATION_GRID_INCOMPLETE_OR_INADMISSIBLE")
        coverage = row["benchmark_coverage"]
        self.assertEqual(len(coverage["duplicated"]), 1)
        self.assertEqual(len(coverage["missing"]), 1)
        self.assertEqual(len(coverage["unavailable_as_of"]), 1)
        self.cutoff = clock("2024-04-02T20:00:00Z")
        row = self.failed_forward("VALUATION_GRID_INCOMPLETE_OR_INADMISSIBLE")
        self.assertEqual(len(row["portfolio_coverage"]["future_expected"]), 1)
        self.assertNotIn("calculated", row)

    def test_benchmark_identity_total_return_basis_and_historical_as_paper(self):
        for field, bad in (("benchmark", "unmatched"), ("currency", "EUR"), ("basis", "price_only")):
            with self.subTest(field=field):
                good = self.benchmark[field]
                self.benchmark[field] = bad
                self.failed_forward("BENCHMARK_SCOPE_OR_RETURN_BASIS_MISMATCH")
                self.benchmark[field] = good
        self.portfolio["source_kind"] = "historical_reconstruction"
        self.failed_forward("PORTFOLIO_SCOPE_OR_SOURCE_KIND_MISMATCH")

    def test_unknown_closed_trades_leave_returns_visible_and_count_unknown(self):
        self.portfolio["marks"][1]["closed_trades"] = None
        row = self.failed_forward("trades:UNESTABLISHED")
        self.assertIsNone(row["calculated"]["net_expectancy_per_trade"])
        self.assertEqual(row["calculated"]["closed_trade_rows_supplied"], 1)
        self.assertEqual(row["claim_checks"]["max_drawdown"], "MATCH")

    def test_cutoff_cannot_truncate_or_assume_an_unknown_offset(self):
        mark = self.portfolio["marks"][1]
        for stamp in ("2024-04-02T20:00:00.0000009Z", "2024-04-02T20:00:00-00:00"):
            with self.subTest(stamp=stamp):
                mark["available_at"] = stamp
                self.failed_forward("timestamp")
                run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/strategy_validation.py"),
                                      "report.json", "criteria.json", "--as-of", stamp],
                                     cwd=self.root, capture_output=True, text=True)
                self.assertEqual(run.returncode, 2)
                self.assertIn("timestamp", run.stderr)

    def test_recorded_nav_without_cost_bridge_is_descriptive_only(self):
        self.portfolio["marks"][1].update(costs=None, gross_pnl=None)
        row = self.failed_forward("GROSS_PNL_OR_COST_BRIDGES_UNAVAILABLE")
        self.assertIsNone(row["calculated"]["costs_in_portfolio_bridges"])
        self.assertEqual(len(row["calculated"]["missing_cost_bridges"]), 1)
        self.assertAlmostEqual(float(row["calculated"]["portfolio_net_total_return"]), 0.125)

    def test_exact_cli_threshold_survives_the_json_parser(self):
        self.write("criteria.json", self.criteria)
        self.write("report.json", self.report)
        target = self.root / "criteria.json"
        target.write_bytes(target.read_bytes().replace(b'"min_excess_return": 0,',
                                                        b'"min_excess_return": 0.085000000000000000001,'))
        run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/strategy_validation.py"),
                              "report.json", "criteria.json", "--evidence-root", str(self.root)],
                             cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, 2, run.stderr)
        reasons = json.loads(run.stdout)["performance_reconciliation"]["phases"]["test"]["issues"]
        self.assertIn("RECOMPUTED_EXCESS_RETURN_BELOW_MINIMUM", reasons)

    def test_exact_json_amounts_are_used_in_the_bridge(self):
        name = "forward_paper-portfolio.json"
        path = self.root / name
        raw = path.read_bytes().replace(b'"net_nav": 110,', b'"net_nav": 110.000000000000000000001,')
        path.write_bytes(raw)
        self.report["input_hashes"][name] = hashlib.sha256(raw).hexdigest()
        result = evaluate_evidence(self.report, self.criteria, "example-long", "1",
                                   self.cutoff, evidence_root=self.root)
        self.assertIn("NAV_GROSS_COST_FLOW_BRIDGE_MISMATCH",
                      str(result["performance_reconciliation"]["phases"]["forward_paper"]["issues"]))

    def test_opening_trade_ids_and_timing_cannot_be_reused(self):
        last = self.portfolio["marks"][2]["closed_trades"][0]
        last["id"] = "lot-1"
        self.failed_forward("DUPLICATE_CLOSED_TRADE")
        last["id"] = "lot-2"
        last["closed_at"] = self.portfolio["marks"][1]["at"]
        self.failed_forward("TRADE_OUTSIDE_CLOSING_INTERVAL")

    def test_reported_rounding_cannot_cross_the_threshold(self):
        self.criteria["min_excess_return"] = 0.08500000001
        for key in ("test_metrics", "forward_paper_metrics"):
            self.report[key]["net_excess_return_vs_matched_benchmark"] = self.criteria["min_excess_return"]
        row = self.failed_forward("RECOMPUTED_EXCESS_RETURN_BELOW_MINIMUM")
        self.assertEqual(row["claim_checks"]["net_excess_return_vs_matched_benchmark"], "MATCH")

    def test_total_loss_and_end_withdrawal_have_different_returns(self):
        last = self.portfolio["marks"][2]
        last.update(net_nav=0, gross_pnl=-109)
        row = self.failed_forward("RECOMPUTED_DRAWDOWN_EXCEEDS_MAXIMUM")
        self.assertEqual(float(row["calculated"]["portfolio_net_total_return"]), -1)
        last.update(gross_pnl="28.50", end_external_flow="-137.50")
        self.assertTrue(self.evaluate()["eligible_for_promotion_review"])

    def test_exact_files_scope_and_registered_schedule_required(self):
        self.assertFalse(evaluate_evidence(self.report, self.criteria, "example-long", "1",
                                          self.cutoff)["eligible_for_promotion_review"])
        self.report["evidence_refs"].remove("forward_paper-benchmark.json")
        self.failed_forward("PERFORMANCE_SOURCE_MUST_BE_A_REGISTERED_EVIDENCE_REF")
        self.report["evidence_refs"].append("forward_paper-benchmark.json")
        self.protocol["forward_paper"]["expected_marks"] = self.protocol["forward_paper"]["expected_marks"][1:]
        self.failed_forward("REGISTERED_GRID_AND_REPORT_WINDOW_DIFFER")
        self.protocol["frozen_at"] = self.report["windows"]["forward_paper"]["start"]
        self.assertIn("PROTOCOL_NOT_FROZEN_BEFORE_FORWARD_START", self.evaluate()["reasons"])


if __name__ == "__main__":
    unittest.main()
