"""Numerical controls for a pair of uncorrelated fictional stock returns."""
from copy import deepcopy
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import risk_allocation as ra


EXAMPLE = ROOT / "examples" / "risk-allocation-fictional.json"


def job(method="minimum-variance"):
    doc = json.loads(EXAMPLE.read_bytes())
    if method == "minimum-variance":
        return doc
    doc["strategy_id"] = method
    del doc["current_weights"]
    doc["parameters"] = dict(top_k=2, lookback=4)
    if method == "low-beta":
        doc["benchmark"] = list(doc["stocks"][0]["prices"])
        doc["benchmark_id"] = "FICTIONAL"
    else:
        doc["parameters"]["annualization"] = 252
    return doc


class TestRiskAllocation(unittest.TestCase):
    def test_total_volatility_and_window(self):
        d = job("low-total-volatility")
        result = ra.evaluate(d)
        self.assertEqual(result["strategy_version"], "2.0.0")
        self.assertEqual(result["status"], "RESEARCH_ONLY")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["earliest_entry"], "NEXT_SESSION")
        self.assertEqual([r["symbol"] for r in result["selected"]], ["MOCKA", "MOCKB"])
        expected = statistics.stdev([.1, -.1, .1, -.1]) * 252 ** .5
        self.assertAlmostEqual(result["ranking"][0]["annualized_volatility"], expected)
        self.assertAlmostEqual(result["ranking"][1]["score"], -2 * expected)
        d["parameters"].update(lookback=2, top_k=1)
        self.assertEqual(ra.evaluate(d)["selected"][0]["symbol"], "MOCKB")
        self.assertEqual(ra.evaluate(d)["selected"][0]["score"], 0)

    def test_low_signed_beta(self):
        d = job("low-beta")
        rows = ra.evaluate(d)["ranking"]
        self.assertEqual([r["symbol"] for r in rows], ["MOCKB", "MOCKA"])
        self.assertEqual([r["beta"] for r in rows], [0, 1])
        # Alternating returns with a different intercept and beta -2.
        d["stocks"][1]["prices"] = [100, 90, 117, 105.3, 136.89]
        self.assertEqual(ra.evaluate(d)["ranking"][0]["score"], 2)
        for market in ([1] * 5, [1, 2, 4, 8, 16], [1] * 4, [1, 2, 3, None, 5]):
            d["benchmark"] = market
            with self.assertRaises(ValueError):
                ra.evaluate(d)

    def test_equivalent_paths_and_symbol_ties(self):
        for name in ("low-total-volatility", "low-beta", "minimum-variance"):
            d = job(name)
            d["stocks"][1]["prices"] = [200, 220, 198, 217.8, 196.02]
            d["stocks"].reverse()
            result = ra.evaluate(d)
            if name == "minimum-variance":
                self.assertEqual(result["target_weights"], {"MOCKA": .5, "MOCKB": .5})
            else:
                self.assertEqual(result["ranking"][0]["symbol"], "MOCKA")
                self.assertEqual(result["ranking"][0]["score"], result["ranking"][1]["score"])

    def test_closed_form_target(self):
        d = job()
        before = deepcopy(d)
        result = ra.evaluate(d)
        self.assertEqual(d, before)
        self.assertAlmostEqual(result["target_weights"]["MOCKA"], .74)
        self.assertAlmostEqual(result["target_weights"]["MOCKB"], .26)
        self.assertAlmostEqual(result["estimated_annualized_volatility"], (252 * .74 * .052 / 3) ** .5)
        self.assertAlmostEqual(result["turnover"], .24)
        self.assertLessEqual(result["solver"]["scaled_exchange_gap"], 1e-13)
        with localcontext() as ctx:
            ctx.prec = 6
            d["stocks"].reverse()
            self.assertEqual(result, ra.evaluate(d))

    def test_nonzero_covariance(self):
        d = job()
        # Stock B returns are 0, .2, -.2, 0. Sample cross-product with A is -.04.
        d["stocks"][1]["prices"] = [100, 100, 120, 96, 96]
        v1, v2, c = .044, .076, -.032
        expected = (v2 - c) / (v1 + v2 - 2 * c)
        self.assertAlmostEqual(ra.evaluate(d)["target_weights"]["MOCKA"], expected)
        d["parameters"]["shrink_bps"] = 10000
        self.assertEqual(ra.evaluate(d)["target_weights"]["MOCKA"], .5)

    def test_cap_and_exits(self):
        d = job()
        d["parameters"]["cap_bps"] = 6000
        d["current_weights"] = {"MOCKA": .2, "MOCKB": .2, "FORMER": .6}
        result = ra.evaluate(d)
        self.assertEqual(result["target_weights"], {"MOCKA": .6, "MOCKB": .4})
        self.assertEqual(result["changes"], {"FORMER": -.6, "MOCKA": .4, "MOCKB": .2})
        for key in ("turnover", "buys", "sells"):
            self.assertAlmostEqual(result[key], .6)
        d["parameters"]["cap_bps"] = 5000
        d["current_weights"] = None
        result = ra.evaluate(d)
        self.assertEqual(result["target_weights"], {"MOCKA": .5, "MOCKB": .5})
        self.assertEqual((result["turnover"], result["buys"], result["sells"]), (1, 1, 0))

    def test_three_assets_bound_and_interior(self):
        d = job()
        d["stocks"].append(dict(symbol="MOCKC", issuer_id="ISS3", prices=[100] * 5))
        d["parameters"].update(cap_bps=5000, shrink_bps=1000)
        # Two interior weights split the remaining half in inverse variance ratio.
        result = ra.evaluate(d)
        target = result["target_weights"]
        self.assertEqual(target["MOCKC"], .5)
        self.assertAlmostEqual(target["MOCKA"], .5 * (.144 + .02 / 3) / (.18 + .04 / 3))
        self.assertAlmostEqual(sum(target.values()), 1)
        self.assertLessEqual(result["solver"]["scaled_exchange_gap"], 1e-13)

    def test_reject_invalid_weights_and_bounds(self):
        for bad in ({"A": True}, {"A": 1.1, "B": -.1}, {}, {"A": .9}, ["A"], {"A": Decimal("NaN")}):
            d = job()
            d["current_weights"] = bad
            with self.assertRaises(ValueError):
                ra.evaluate(d)
        for key, value in (("shrink_bps", 0), ("cap_bps", 4999), ("lookback", 5),
                           ("annualization", 0), ("lookback", True), ("shrink_bps", 10001)):
            d = job()
            d["parameters"][key] = value
            with self.assertRaises(ValueError):
                ra.evaluate(d)
        d = job()
        for row in d["stocks"]:
            row["prices"] = [1] * 5
        with self.assertRaisesRegex(ValueError, "FLAT_UNIVERSE"):
            ra.evaluate(d)

    def test_reject_bad_snapshot(self):
        for name in ("low-total-volatility", "low-beta", "minimum-variance"):
            d = job(name)
            for invalid in (dict(as_of="2023-11-28"), dict(sessions=["2023-11-21"] + d["sessions"][1:]),
                            dict(surplus=True), dict(stocks=[d["stocks"][0]] * 2),
                            dict(stocks=[dict(d["stocks"][0], prices=[1, 1, None, 2, 3])]),
                            dict(stocks=[d["stocks"][0], dict(d["stocks"][1], issuer_id="ISS1")])):
                with self.assertRaises(ValueError):
                    ra.evaluate(dict(d, **invalid))

    def test_cli_and_duplicate_keys(self):
        command = [sys.executable, "-B", str(ROOT / "scripts" / "risk_allocation.py")]
        result = json.loads(subprocess.check_output(command + [str(EXAMPLE)]))
        self.assertEqual(result["request_sha256"], hashlib.sha256(EXAMPLE.read_bytes()).hexdigest())
        self.assertAlmostEqual(result["target_weights"]["MOCKA"], .74)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "bad.json"
            path.write_bytes(b'{"strategy_id":"low-beta",' + EXAMPLE.read_bytes().split(b"{", 1)[1])
            process = subprocess.run(command + [str(path)], capture_output=True)
            self.assertEqual(process.returncode, 2)
            self.assertEqual(json.loads(process.stdout)["reason"], "DUPLICATE_JSON_KEY")


if __name__ == "__main__":
    unittest.main()
