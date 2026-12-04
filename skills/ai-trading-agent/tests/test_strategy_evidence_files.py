import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from strategy_validation import evaluate_evidence


class StrategyFileTests(unittest.TestCase):
    def setUp(self):
        metric = {"trades": 1, "max_drawdown": 0, "net_expectancy_per_trade": 1, "net_excess_return_vs_matched_benchmark": 0.1}
        windows = {name: {"start": f"2024-0{i}-01T00:00:00Z", "end": f"2024-0{i}-20T00:00:00Z"}
                   for i, name in enumerate(("development", "validation", "test", "forward_paper"), 1)}
        self.report = dict(setup="fictional", version="1", data_kind="market", input_hashes={"journal": "invalid"},
                data_audit_passed=True, test_was_used_for_selection=False, variants_tried=["rule"], benchmark="fictional index",
                evidence_refs=["journal"], costs_included=True, delisted_universe_handled=True, no_lookahead_audit=True,
                operational_failure_drills_passed=True, stress_cost_multiplier=1, cost_stress_survived=True, windows=windows,
                test_metrics=metric, forward_paper_metrics=metric)
        self.criteria = dict(test_min_trades=1, forward_paper_min_trades=1, max_drawdown=0.25,
                             minimum_stress_cost_multiplier=1, min_net_expectancy_per_trade=0, min_excess_return=0)

    def result_for(self, root=None):
        return evaluate_evidence(self.report, self.criteria, "fictional", "1", evidence_root=root)

    def test_hashes_and_actual_registered_files_distinguished_from_declared_metrics(self):
        self.assertFalse(self.result_for()["eligible_for_promotion_review"])
        raw = b"fictional journal, never scored"
        self.report["input_hashes"] = {"journal": hashlib.sha256(raw).hexdigest()}
        self.assertEqual(self.result_for()["artifact_verification"], "NOT_REQUESTED")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.assertFalse(self.result_for(root)["eligible_for_promotion_review"])
            (root / "journal").write_bytes(raw)
            result = self.result_for(root)
            self.assertTrue(result["eligible_for_promotion_review"], result["reasons"])
            self.assertFalse(result["observed_performance_verified"])
            self.assertEqual(result["artifact_verification"], "ALL_REGISTERED_BYTES_MATCH")
            (root / "journal").write_bytes(b"changed")
            self.assertFalse(self.result_for(root)["eligible_for_promotion_review"])
            self.report["evidence_refs"] = ["not-registered"]
            self.assertIn("ALL_EVIDENCE_REFS_REQUIRE_REGISTERED_FILE_HASHES", str(self.result_for(root)["reasons"]))
