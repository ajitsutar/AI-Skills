"""Synthetic tests of dated company factors, peer formation and annual revisions."""
from copy import deepcopy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from company_factors import evaluate


EXAMPLE = ROOT / "examples/company-factors-fictional.json"


class CompanyFactorTests(unittest.TestCase):
    def setUp(self):
        self.job = json.loads(EXAMPLE.read_bytes())
        self.a, self.b, self.c = self.job["stocks"]
        self.old, self.now = self.a["reports"]

    def run_factor(self, method="growth", **overrides):
        params = {
            "growth": {"top_k": 2, "min_base_usd": 1000000},
            "gross-profitability": {"top_k": 2},
            "quality-value-blend": self.job["parameters"],
        }[method]
        return evaluate(dict(self.job, strategy_id=method, parameters=dict(params, **overrides)))

    def reason(self, method="growth", **overrides):
        return self.run_factor(method, **overrides)["coverage"][0]["reason"]

    def test_guide_and_audit(self):
        before = deepcopy(self.job)
        for method, expected in [
            ("quality-value-blend", [("Demo-C", .65), ("Demo-A", .45), ("Demo-B", .40)]),
            ("growth", [("Demo-B", .50), ("Demo-A", .20), ("Demo-C", -.20)]),
            ("gross-profitability", [("Demo-A", .40), ("Demo-B", .40), ("Demo-C", .30)]),
        ]:
            result = self.run_factor(method)
            self.assertEqual([(r["symbol"], r["score"]) for r in result["ranking"]], expected)
            self.assertEqual(result["selected"], result["ranking"][:2])
            self.assertEqual((result["scored"], result["supplied"]), (3, 3))
            self.assertFalse(result["execution_authorized"])
            self.assertEqual(result["strategy_version"], "2.0.0")
            self.assertEqual(result["earliest_entry"], "NEXT_SESSION")
        self.assertEqual(before, self.job)
        self.job["stocks"].reverse()
        self.a["reports"].reverse()
        self.assertEqual(evaluate(before), evaluate(self.job))

    def test_blend_weight_peers_and_exclusion_before_ranking(self):
        first = evaluate(self.job)["coverage"][0]
        self.assertEqual((first["quality_percentile"], first["value_percentile"]), (.75, 0))
        self.assertEqual(self.run_factor("quality-value-blend", quality_bps=2000)["ranking"][0]["symbol"],
                         "Demo-B")
        self.b["sic"] = "6035"
        result = self.run_factor("quality-value-blend", sic_digits=4, min_group_size=2)
        self.assertEqual([r["score"] for r in result["ranking"]], [.7, .3])
        self.assertEqual(result["coverage"][1]["reason"], "FINANCIAL_SIC")
        self.assertEqual(evaluate(self.job)["selected"], [])
        self.assertEqual(self.reason("quality-value-blend"), "TOO_FEW_PEERS")

    def test_blend_inputs_and_signed_cash(self):
        self.now["operating_cash_flow"] = -1
        self.assertEqual(evaluate(self.job)["coverage"][0]["quality_percentile"], 0)
        self.now["common_equity"] = 0
        self.assertEqual(self.reason("quality-value-blend"), "CASH_FLOW_AND_POSITIVE_BOOK_REQUIRED")
        self.assertEqual(self.reason("gross-profitability"), "SCORED")
        self.now["common_equity"] = 100
        for cap, stamp in [(0, self.job["as_of"]), (1, "2024-03-05"), (1, "2024-03-01"), (None, None)]:
            self.a.update(common_cap_usd=cap, cap_on=stamp)
            self.assertEqual(self.reason("quality-value-blend"), "CURRENT_COMMON_CAP_REQUIRED")
        self.assertEqual(self.reason(), "SCORED")

    def test_growth_revisions_use_only_complete_visible_versions(self):
        revised = dict(self.old, accession="revision", filed_on="2024-02-28",
                       available_on=self.job["as_of"], revenue=60000000)
        self.a["reports"].append(revised)
        self.assertEqual(self.run_factor()["ranking"][1]["score"], .2)
        self.job["as_of"] = "2024-03-05"
        result = self.run_factor()
        self.assertEqual(result["ranking"][0]["score"], 1)
        self.assertEqual(result["coverage"][0]["reports"][1]["accession"], "revision")
        revised.pop("revenue")
        self.assertEqual(self.reason(), "MISSING_REVENUE")
        self.a["reports"].append(dict(revised, accession="revision-2", revenue=200))
        self.assertEqual(self.reason(), "AMBIGUOUS_VERSION")
        self.assertEqual(self.reason("gross-profitability"), "SCORED")

    def test_multi_period_revision_and_growth_constraints(self):
        self.old.update(accession=self.now["accession"], filed_on=self.now["filed_on"],
                        available_on=self.now["available_on"])
        self.assertEqual(self.reason(), "SCORED")
        for value in (0, -30, 999999):
            self.old["revenue"] = value
            self.assertEqual(self.reason(), "SMALL_OR_NONPOSITIVE_BASE")
        self.old["revenue"] = 1000000
        self.now["revenue"] = 0
        self.assertEqual(self.run_factor()["ranking"][-1]["score"], -1)
        self.now["revenue"] = -100
        self.assertEqual(self.reason(), "NEGATIVE_REVENUE")
        self.assertEqual(self.reason("gross-profitability"), "SCORED")

    def test_growth_comparability(self):
        self.old["period_start"] = "2022-01-09"
        self.assertEqual(self.reason(), "INCOMPARABLE_PERIODS")
        self.old["period_start"] = "2022-01-08"
        self.assertEqual(self.reason(), "SCORED")
        self.now["period_start"] = "2023-01-02"
        self.assertEqual(self.reason(), "INCOMPARABLE_PERIODS")
        self.now["period_start"] = "2023-01-01"
        for code in (None, "different-product"):
            self.now["series_id"] = code
            self.assertEqual(self.reason(), "INCOMPARABLE_REVENUE")
        del self.a["reports"][0]
        self.assertEqual(self.reason(), "INSUFFICIENT_HISTORY")

    def test_signed_profit_and_exact_order(self):
        self.now["gross_profit"] = Decimal("39999999.999999999999999999")
        self.assertEqual(self.run_factor("gross-profitability")["selected"][0]["symbol"], "Demo-B")
        self.now["gross_profit"] = -50000000
        self.assertEqual(self.run_factor("gross-profitability")["ranking"][-1]["score"], -.5)
        self.now["gross_profit"] = None
        self.assertEqual(self.reason("gross-profitability"), "MISSING_GROSS_PROFIT")
        self.assertEqual(self.reason(), "SCORED")
        self.now["assets"] = 0
        self.assertEqual(self.reason("gross-profitability"), "POSITIVE_ASSETS_REQUIRED")
        self.assertEqual(self.reason("quality-value-blend"), "POSITIVE_ASSETS_REQUIRED")

    def test_identity_sic_and_staleness(self):
        for sic in ("0000", "9999", None):
            self.a["sic"] = sic
            self.assertEqual(self.reason(), "UNKNOWN_SIC")
        for sic in ("6000", "6999"):
            self.a["sic"] = sic
            self.assertEqual(self.reason(), "FINANCIAL_SIC")
        self.a["sic"] = "3571"
        self.a["identity_on"] = self.job["as_of"]
        self.assertEqual(self.reason(), "IDENTITY_UNAVAILABLE")
        self.a["identity_on"] = "2023-01-01"
        self.assertEqual(self.reason(), "IDENTITY_UNAVAILABLE")
        self.job["as_of"] = "2025-08-01"
        self.a["identity_on"] = "2025-07-01"
        self.assertEqual(self.reason(), "STALE_PERIOD")

    def test_currency_and_missing(self):
        self.old["basis"] = "EUR"
        self.assertEqual(self.reason(), "UNSUPPORTED_BASIS")
        self.assertEqual(self.reason("gross-profitability"), "SCORED")
        self.now["basis"] = None
        self.assertEqual(self.reason("gross-profitability"), "UNSUPPORTED_BASIS")
        self.a["reports"] = []
        self.assertEqual(self.reason("gross-profitability"), "INSUFFICIENT_HISTORY")
        self.assertEqual(self.run_factor(top_k=30)["scored"], 2)

    def test_schema(self):
        for override in [dict(quality_bps=0), dict(sic_digits=5), dict(min_group_size=1),
                         dict(top_k=True), dict(extra=1), dict(quality_bps=10000)]:
            self.assertRaises(ValueError, self.run_factor, "quality-value-blend", **override)
        self.assertRaises(ValueError, self.run_factor, min_base_usd=0)
        for override in [dict(strategy_id="unknown"), dict(source=""), dict(as_of="2024-02-31"),
                         dict(stocks=[]), dict(broker="test")]:
            self.assertRaises(ValueError, evaluate, dict(self.job, **override))
        for override in [dict(symbol="DEMO-B"), dict(issuer_id="fictional-c"), dict(sic=1000)]:
            self.assertRaises(ValueError, evaluate, dict(self.job, stocks=[dict(self.a, **override), self.b, self.c]))
        for override in [dict(assets=True), dict(assets=float("nan")), dict(assets=Decimal("1e-25")),
                         dict(revenue="5"), dict(issuer_id="wrong"), dict(period_start="2023-06-01"),
                         dict(available_on="2023-01-01"), dict(accession=self.b["reports"][1]["accession"])]:
            stock = dict(self.a, reports=[self.old, dict(self.now, **override)])
            self.assertRaises(ValueError, evaluate, dict(self.job, stocks=[stock, self.b, self.c]))
        self.a["reports"].append(deepcopy(self.now))
        self.assertRaises(ValueError, evaluate, self.job)

    def test_command_and_hash(self):
        command = [sys.executable, "-B", str(ROOT / "scripts/company_factors.py")]
        result = json.loads(subprocess.check_output(command + [str(EXAMPLE)]))
        self.assertEqual(result.pop("request_sha256"), hashlib.sha256(EXAMPLE.read_bytes()).hexdigest())
        self.assertEqual(result, evaluate(self.job))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "invalid.json"
            for invalid in (b'{"a":1,"a":1}', b'{"a":Infinity}', b'{"a":NaN}'):
                path.write_bytes(invalid)
                process = subprocess.run(command + [str(path)], capture_output=True)
                self.assertEqual(process.returncode, 2)
                self.assertEqual(json.loads(process.stdout)["status"], "UNAVAILABLE")
                self.assertNotIn(b"Traceback", process.stderr)


if __name__ == "__main__":
    unittest.main()
