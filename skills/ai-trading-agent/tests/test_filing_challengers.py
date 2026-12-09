import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from filing_challengers import analyze


class AnnualRankingTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((ROOT/"examples/filing-challengers-fictional.json").read_bytes())
        self.security = self.payload["securities"][0]
        self.current, self.prior = self.security["reports"]

    def ranks(self):
        return analyze(self.payload)["rankings"]

    def test_exact_sign_and_zero(self):
        self.assertEqual(self.ranks()["asset_growth"][0]["score"], .1)
        self.assertAlmostEqual(self.ranks()["operating_accruals"][0]["score"], 5/95)
        self.current["net_income"] = self.current["operating_cash_flow"] = 0
        self.assertEqual(self.ranks()["operating_accruals"][0]["score"], 0)

    def test_restatement_and_same_day(self):
        self.security["reports"].append(dict(self.current, accession="revision", assets=150, filed_on="2024-10-31"))
        self.assertEqual(self.ranks()["asset_growth"][0]["score"], .1)
        self.payload["as_of_session"] = "2024-11-01"
        self.assertEqual(self.ranks()["asset_growth"][0]["score"], -.5)
        self.security["reports"][-1]["filed_on"] = self.current["filed_on"]
        self.assertFalse(self.ranks()["asset_growth"])

    def test_coverage_is_per_signal(self):
        self.current["operating_cash_flow"] = None
        self.assertFalse(self.ranks()["operating_accruals"])
        self.assertTrue(self.ranks()["asset_growth"])
        self.prior["assets"] = 0
        self.assertFalse(self.ranks()["asset_growth"])

    def test_identity_and_scope(self):
        for field, value in (("sic", 6000), ("currency", "EUR"), ("sic", None)):
            with self.subTest(field=field):
                original = self.current[field]
                self.current[field] = value
                self.assertFalse(self.ranks()["asset_growth"])
                self.current[field] = original
        self.security["identity_on"] = self.payload["as_of_session"]
        self.assertFalse(self.ranks()["asset_growth"])

    def test_conflicting_or_malformed_input(self):
        for key, value in (("issuer_id", "other"), ("assets", True), ("assets", float("inf"))):
            with self.subTest(key=key):
                original = self.current[key]
                self.current[key] = value
                with self.assertRaises(ValueError):
                    self.ranks()
                self.current[key] = original
        self.security["reports"].append(self.prior)
        with self.assertRaises(ValueError):
            self.ranks()


if __name__ == "__main__":
    unittest.main()
