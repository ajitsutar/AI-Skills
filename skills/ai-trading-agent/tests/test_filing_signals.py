import copy
from decimal import Decimal
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from filing_signals import evaluate


def annual(year, assets, income, issuer="unit-A", **extra):
    return dict(issuer_id=issuer, accession=f"{issuer}-{year}", currency="USD",
                period_start=f"{year}-01-01", period_end=f"{year}-12-31",
                filed_on=f"{year + 1}-01-31", available_on=f"{year + 1}-02-02",
                assets=assets, net_income=income, **extra)


def security(symbol="Toy-A", issuer="unit-A"):
    return dict(symbol=symbol, issuer_id=issuer, identity_on="2024-01-12", reports=[
        annual(2021, 100, 10, issuer), annual(2023, 120, -12, issuer, common_issuance=13,
            common_repurchases=7, common_dividends=2, operating_cash_flow=-4,
            fixed_asset_purchases=5), annual(2022, 80, 4, issuer)])


class FilingSignalTests(unittest.TestCase):
    def setUp(self):
        self.stock = security()
        self.latest = self.stock["reports"][1]
        self.request = dict(signal="net-cash-payout", as_of_session="2024-03-04", securities=[self.stock])

    def result(self, signal=None):
        return evaluate(dict(self.request, signal=signal or self.request["signal"]))

    def score(self, signal=None):
        return self.result(signal)["ranking"][0]["score"]

    def reason(self, signal=None):
        return self.result(signal)["coverage"][0]["reason"]

    def test_signs_denominators_and_input_integrity(self):
        before = copy.deepcopy(self.request)
        self.assertEqual(self.score(), -.04)
        self.assertEqual(self.score("repurchase-intensity"), .07)
        self.assertEqual(self.score("free-cash-productivity"), -.09)
        self.assertAlmostEqual(self.score("profitability-variability"), -statistics.stdev([.1, .05, -.1]))
        self.assertEqual(self.request, before)
        self.assertEqual([v["period_end"] for v in self.result()["coverage"][0]["reports"]],
                         ["2023-12-31", "2022-12-31"])

    def test_dispersion_parameter_and_order(self):
        self.request.update(signal="profitability-variability", years=2)
        other = security("Toy-B", "unit-B")
        other["reports"][1]["net_income"] = 6
        self.request["securities"].append(other)
        rows = self.result()["ranking"]
        self.assertEqual(rows[0]["symbol"], "Toy-B")
        self.assertEqual(rows[0]["score"], 0)
        self.assertAlmostEqual(rows[1]["score"], -statistics.stdev([.05, -.1]))
        self.assertRaises(ValueError, self.result, "net-cash-payout")
        for invalid in (True, 1, 11, "3", 4.1):
            self.request["years"] = invalid
            self.assertRaises(ValueError, self.result)

    def test_missing_flow_never_becomes_zero(self):
        del self.latest["common_dividends"]
        self.latest["common_repurchases"] = 0
        self.assertEqual(self.reason(), "MISSING_FLOW")
        self.assertEqual(self.result()["coverage"][0]["missing"], ["common_dividends"])
        self.assertEqual(self.score("repurchase-intensity"), 0)
        self.latest["common_dividends"] = None
        self.assertEqual(self.reason(), "MISSING_FLOW")
        self.latest["common_dividends"] = 0
        self.assertEqual(self.score(), -.13)
        self.latest["assets"] = 0
        self.assertEqual(self.reason(), "POSITIVE_ASSETS_REQUIRED")

    def test_revision_cannot_be_used_before_available(self):
        revision = dict(self.latest, accession="rev-a", filed_on="2024-02-27",
                        available_on="2024-03-04", common_issuance=0)
        self.stock["reports"].append(revision)
        self.assertEqual(self.score(), -.04)
        self.request["as_of_session"] = "2024-03-05"
        self.assertEqual(self.score(), .09)
        revision["common_repurchases"] = None
        self.assertEqual(self.reason(), "MISSING_FLOW")
        self.stock["reports"].append(dict(revision, accession="rev-b"))
        self.assertEqual(self.reason(), "AMBIGUOUS_VERSION")

    def test_identity_age_date_and_alignment(self):
        self.stock["identity_on"] = self.request["as_of_session"]
        self.assertEqual(self.reason(), "IDENTITY_UNAVAILABLE")
        self.stock["identity_on"] = "2024-03-01"
        self.latest["currency"] = "EUR"
        self.assertEqual(self.reason(), "USD_UNAVAILABLE")
        self.latest.update(currency="USD", period_start="2023-01-03")
        self.assertEqual(self.reason(), "NONCONSECUTIVE_HISTORY")
        self.stock["identity_on"] = "2025-09-01"
        self.request["as_of_session"] = "2025-10-01"
        self.assertEqual(self.reason(), "STALE_PERIOD")
        self.stock["reports"] = []
        self.assertEqual(self.reason(), "INSUFFICIENT_HISTORY")

    def test_invalid_inputs_are_rejected(self):
        for changes in (dict(issuer_id="unit-B"), dict(period_start="2023-07-01"),
                        dict(filed_on="2023-11-05"), dict(available_on="2024-01-01"),
                        dict(common_repurchases=-1), dict(common_dividends=True),
                        dict(net_income="11"), dict(assets=float("inf")), dict(common_issuance=1e30),
                        dict(accession="unit-A-2022"), dict(surprise=1)):
            with self.subTest(changes=changes):
                original = self.stock["reports"][1]
                self.stock["reports"][1] = dict(original, **changes)
                self.assertRaises(ValueError, self.result)
                self.stock["reports"][1] = original
        for changes in (dict(as_of_session="20240103"), dict(signal="unsupported"),
                        dict(signal=[]), dict(extra=True), dict(securities=None)):
            self.assertRaises(ValueError, evaluate, dict(self.request, **changes))

    def test_tie_and_near_tie(self):
        other = security("Alpha", "unit-B")
        self.request["securities"].append(other)
        self.assertEqual(self.result()["ranking"][0]["symbol"], "Alpha")
        self.latest["common_repurchases"] = Decimal("7.000000000000000001")
        self.assertEqual(self.result()["ranking"][0]["symbol"], "Toy-A")
        other["reports"][1]["common_issuance"] = None
        result = self.result()
        self.assertEqual((result["scored"], result["supplied"]), (1, 2))
        self.assertEqual(result["coverage"][0]["reason"], "MISSING_FLOW")

    def test_unique_population(self):
        self.assertEqual(evaluate(dict(self.request, securities=[]))["scored"], 0)
        for other in [security("toy-a", "unit-B"), security("Toy-B", "unit-A")]:
            self.assertRaises(ValueError, evaluate, dict(self.request, securities=[self.stock, other]))
        other = security("Toy-B", "unit-B")
        other["reports"][0]["accession"] = self.latest["accession"]
        self.assertRaises(ValueError, evaluate, dict(self.request, securities=[self.stock, other]))

    def test_future_period_and_exact_dates(self):
        before = self.result()
        future = annual(2024, 999, 8)
        self.stock["reports"].append(future)
        self.assertEqual(self.result(), before)
        self.request["as_of_session"] = "2025-02-03"
        self.assertEqual(self.reason(), "IDENTITY_UNAVAILABLE")
        self.stock["identity_on"] = "2024-02-04"
        self.assertEqual(self.reason(), "MISSING_FLOW")
        self.stock["identity_on"] = "2024-02-03"
        self.assertEqual(self.reason(), "IDENTITY_UNAVAILABLE")

    def test_prior_revision_and_ties(self):
        previous = self.stock["reports"][2]
        self.stock["reports"].append(dict(previous, accession="amended", assets=280,
                                           filed_on="2024-02-27", available_on="2024-02-28"))
        self.assertEqual(self.score(), -.02)
        self.stock["reports"].append(dict(previous, accession="amended2", assets=300,
                                           filed_on="2024-02-27", available_on="2024-02-29"))
        self.assertEqual(self.reason(), "AMBIGUOUS_VERSION")

    def test_documented_example_and_cli(self):
        doc = (ROOT / "references" / "filing-signals.md").read_text(encoding="utf-8")
        example = doc.split("```json\n")[1].split("\n```")[0]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.json"
            command = [sys.executable, "-B", str(ROOT / "scripts" / "filing_signals.py"), str(path)]
            item = json.loads(example)
            self.assertEqual(evaluate(dict(item, signal="repurchase-intensity"))["ranking"][0]["score"], .05)
            self.assertEqual(evaluate(dict(item, signal="free-cash-productivity"))["ranking"][0]["score"], .10)
            disp = evaluate(dict(item, signal="profitability-variability", years=2))
            self.assertAlmostEqual(disp["ranking"][0]["score"], -statistics.stdev([.05, .10]))
            path.write_text(example, encoding="utf-8")
            result = json.loads(subprocess.check_output(command))
            self.assertEqual(result, evaluate(json.loads(example)))
            self.assertEqual(result["ranking"][0]["score"], .06)
            for bad in ('{"a":1,"a":2}', example.replace('"common_issuance": 2', '"common_issuance": 1e-9999')):
                path.write_text(bad, encoding="utf-8")
                run = subprocess.run(command, capture_output=True)
                self.assertEqual(run.returncode, 2)
                self.assertNotIn(b"Traceback", run.stderr)


if __name__ == "__main__":
    unittest.main()
