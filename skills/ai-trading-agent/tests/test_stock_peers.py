"""Portable regression cases for filing, peer selection and hindsight boundaries."""
from copy import deepcopy
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from stock_peers import analyze, parse_request, strict_load


class StockPeersTests(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "examples/stock-peers.json"
        self.data = strict_load(self.path.read_bytes())
        self.rows = self.data["observations"]
        self.report = self.rows[0]["filings"][0]
        self.results = self.data["evaluation"]["outcomes"]

    def output(self):
        return analyze(self.data)

    def first(self):
        return next(o for o in self.output()["observations"] if o["issuer_id"] == "ALFA")

    def test_published_demo_and_cli(self):
        result = self.output()
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["coverage"], {"WARNING": 1, "BELOW_THRESHOLD": 2, "UNKNOWN": 1})
        by_id = {row["issuer_id"]: row for row in result["observations"]}
        self.assertEqual(by_id["DELTA"]["match_status"], "NO_CLOSE_CONTROL")
        self.assertIsNone(by_id["DELTA"]["shares"]["basis"])
        self.assertEqual(by_id["GAMMA"]["shares"]["basis"], "diluted")
        evaluation = result["evaluation"]
        self.assertEqual(evaluation["fivefold_vs_loss"]["issuer_weighted_rank"], .75)
        self.assertEqual(evaluation["fivefold_vs_halving"]["issuer_weighted_rank"], .5)
        self.assertEqual(evaluation["matched"]["WARNING"]["rates"]["halved"],
                         {"subject": 0, "peers": .5, "difference": -.5})
        raw = subprocess.check_output([sys.executable, "-B", str(ROOT / "scripts/stock_peers.py"),
                                       str(self.path)])
        self.assertEqual(json.loads(raw), result)

    def test_basic_priority_inclusive_threshold_and_missing(self):
        self.report.update(basic=[1.1, 1], diluted=[10, 20])
        self.assertEqual(self.first()["shares"]["status"], "WARNING")
        self.report["basic"] = [109999, 100000]
        self.assertEqual(self.first()["shares"]["status"], "BELOW_THRESHOLD")
        self.report["basic"] = [110, None]
        self.assertEqual(self.first()["shares"]["growth"], -.5)
        self.report["diluted"] = [None, 100]
        self.assertEqual(self.first()["shares"]["reason"], "INCOMPLETE_PAIR")
        self.assertIsNone(self.first()["shares"]["growth"])

    def test_clock_and_ambiguous_revision(self):
        later = dict(self.report, accession="AMENDMENT", filed_on="2025-06-15", basic=[80, 100])
        self.rows[0]["filings"].append(later)
        self.assertEqual(self.first()["shares"]["excluded_by_clock"], 1)
        self.assertEqual(self.first()["shares"]["growth"], .1)
        later["filed_on"] = "2025-06-14"
        self.assertEqual(self.first()["shares"]["growth"], -.2)
        later["verified"] = False
        self.assertEqual(self.first()["shares"]["reason"], "CHECK_FILING_AND_UNITS")
        later["filed_on"] = self.report["filed_on"]
        self.assertEqual(self.first()["shares"]["reason"], "AMBIGUOUS_FILING")
        later["accession"] = self.report["accession"]
        with self.assertRaisesRegex(ValueError, "DUPLICATE_ACCESSION"):
            self.output()

    def test_period_and_scale_cautions(self):
        self.report["basic"] = [100000, 100]
        self.assertTrue(self.first()["shares"]["scale_caution"])
        self.report["prior_start"] = "2024-02-01"
        self.assertEqual(self.first()["shares"]["reason"], "INCOMPARABLE_PERIODS")
        del self.data["evaluation"]
        self.rows[0]["as_of"] = "2026-06-16"
        self.assertEqual(self.first()["shares"]["reason"], "STALE_PERIOD")

    def test_no_hindsight_and_no_substitution(self):
        original = self.output()
        self.results[1]["gross"] = None
        damaged = self.output()
        self.assertEqual(original["observations"], damaged["observations"])
        bad = damaged["evaluation"]["matched"]["WARNING"]
        self.assertEqual((bad["matched"], bad["complete"], bad["incomplete"]), (1, 0, 1))
        self.assertIsNone(bad["rates"]["any_loss"]["peers"])
        self.assertIsNone(damaged["evaluation"]["fivefold_vs_halving"]["issuer_weighted_rank"])
        del self.data["evaluation"]
        self.assertIsNone(self.output()["evaluation"])
        self.assertEqual(original["observations"], self.output()["observations"])

    def test_result_survives_scenario_input_edits(self):
        prior = self.output()
        expected = deepcopy(prior)
        self.report["basic"][0] = 1
        self.rows[0]["market"]["price"] = 88
        self.results[0]["gross"] = 0
        self.assertEqual(prior, expected)

    def test_risk_calipers_paths_and_order(self):
        x, y, z = [r["market"] for r in self.rows[:3]]
        x.update(return_3m=-.30, max_daily_log_return=math.log1p(.10))
        y.update(price=40, median_dollars=8000000, volatility=.08, return_3m=-.45,
                 max_daily_log_return=x["max_daily_log_return"])
        self.assertTrue(self.first()["adverse_path"])
        self.assertEqual([p["issuer_id"] for p in self.first()["peers"]], ["BETA"])
        for name, value in [("return_3m", -.45001), ("price", 40.01),
                            ("volatility", .08001), ("median_dollars", 8000001),
                            ("max_daily_log_return", .25), ("return_3m", -.29999)]:
            with self.subTest(name=name):
                saved = y[name]
                y[name] = value
                self.assertFalse(self.first()["peers"])
                y[name] = saved
        z.update(x)
        self.assertEqual(self.first()["peers"][0]["issuer_id"], "GAMMA")
        expected = self.output()
        self.rows.reverse()
        self.results.reverse()
        self.assertEqual(expected["observations"], self.output()["observations"])

    def test_nearest_three_same_day_only_and_control_reuse(self):
        for name in ("EPS", "FAR", "GEAR", "HOME"):
            clone = deepcopy(self.rows[1])
            clone.update(issuer_id=name, market=dict(self.rows[0]["market"]))
            clone["filings"][0]["accession"] = "TEST-" + name
            self.rows.append(clone)
        self.rows[-1]["as_of"] = "2025-06-17"
        self.rows[-2]["as_of"] = "2025-06-17"
        self.assertEqual([p["issuer_id"] for p in self.first()["peers"]], ["EPS", "FAR", "BETA"])
        self.rows[3]["market"]["price"] = 10
        self.assertEqual(self.output()["observations"][2]["match_status"], "MATCHED")

    def test_weight_subjects_equally_and_track_reuse(self):
        self.rows[3]["market"]["price"] = 45
        self.rows[3]["filings"] = [dict(self.report, accession="SECOND")]
        self.results[3]["gross"] = 0
        matched = self.output()["evaluation"]["matched"]["WARNING"]
        self.assertEqual((matched["control_uses"], matched["unique_control_observations"]), (3, 2))
        self.assertEqual(matched["rates"]["halved"], {"subject": .5, "peers": .25, "difference": .25})

    def test_cross_feature_tie_for_last_control(self):
        # log(1.21)/log(4) == log(1.1)/log(2). Two closer peers are identical.
        base = self.rows[0]["market"]
        base.update(price=100, volatility=.02)
        self.rows[1]["market"] = dict(base, volatility=.022)
        self.rows[2]["market"] = dict(base, price=121)
        for name in ("EXACT1", "EXACT2"):
            clone = deepcopy(self.rows[1])
            clone.update(issuer_id=name, market=base.copy())
            clone["filings"][0]["accession"] = "DEMO-" + name
            self.rows.append(clone)
            self.results.append(dict(self.results[1], issuer_id=name, gross=1))
        self.rows.reverse()
        peers = self.first()["peers"]
        self.assertEqual([p["issuer_id"] for p in peers], ["EXACT1", "EXACT2", "BETA"])
        self.assertEqual(peers[-1]["distance"], round(math.log2(1.1), 12))
        risk = self.output()["evaluation"]["matched"]["WARNING"]
        self.assertAlmostEqual(risk["rates"]["halved"]["peers"], 1/3)
        # Both exact normalized distances lie just below a rounding boundary.
        # Double-precision logarithms can disagree on the final decimal.
        by_id = {row["issuer_id"]: row for row in self.rows}
        by_id["BETA"]["market"]["volatility"] = .03918
        by_id["GAMMA"]["market"]["price"] = 383.7681
        last = self.first()["peers"][-1]
        self.assertEqual(last, {"issuer_id": "BETA", "distance": .970117397605})

    def test_score_pairing_missing_path_and_no_score(self):
        self.rows[0]["market"]["return_3m"] = None
        self.assertEqual(self.first()["match_status"], "INCOMPLETE_MARKET")
        self.rows[1]["market"]["price"] = 20
        self.assertEqual(self.output()["evaluation"]["fivefold_vs_loss"]["pairs"], 2)
        self.rows[1]["market"]["price"] = 20.01
        self.assertEqual(self.output()["evaluation"]["fivefold_vs_loss"]["pairs"], 1)
        self.rows[0]["score"] = None
        self.assertEqual(self.output()["evaluation"]["fivefold_vs_loss"]["pairs"], 0)

    def test_score_weight_by_issuer_then_start(self):
        # ALFA earns .75 and zero. NEW earns one. Equal issuer mean is .6875.
        for name, signal, score in [("ALFA", "2025-06-17", 0), ("NEW", "2025-06-18", 1)]:
            for index, issuer in enumerate((name, "BETA")):
                obs = deepcopy(self.rows[index])
                obs.update(issuer_id=issuer, as_of=signal, score=score if index == 0 else .8)
                if issuer == "NEW":
                    obs["filings"] = []
                self.rows.append(obs)
                self.results.append(dict(self.results[index], as_of=signal, issuer_id=issuer,
                                         entry="2025-06-19"))
        result = self.output()["evaluation"]["fivefold_vs_loss"]
        self.assertEqual((result["matched_issuers"], result["matched_starts"], result["pairs"]),
                         (2, 3, 4))
        self.assertEqual(result["issuer_weighted_rank"], .6875)
        self.rows[4]["filings"][0]["basic"] = [120, 100]
        with self.assertRaisesRegex(ValueError, "INCONSISTENT_FILING"):
            self.output()

    def test_no_market_or_future_filings(self):
        del self.data["evaluation"]
        self.rows[0].update(market=None, score=None)
        self.report["filed_on"] = "2025-09-01"
        self.assertEqual(self.first()["shares"]["reason"], "NO_ELIGIBLE_FILING")
        self.assertEqual(self.first()["match_status"], "INCOMPLETE_MARKET")

    def test_path_known_without_price(self):
        self.rows[0]["market"].update(price=None, return_3m=-.31, max_daily_log_return=.12)
        self.assertTrue(self.first()["adverse_path"])
        self.assertEqual(self.first()["match_status"], "INCOMPLETE_MARKET")
        self.assertEqual(self.output()["evaluation"]["fivefold_vs_loss"]["pairs"], 0)

    def test_decimal_precision_at_input(self):
        for literal in ("-1e-400", "1e-999", "4.9999999999999999", "109.999999999999999"):
            with self.subTest(literal=literal), self.assertRaisesRegex(ValueError, "PRECISION_LOSS"):
                parse_request('{"value":' + literal + '}')
        self.assertEqual(parse_request(b'[0,0.10,1e-6,5.000]'), [0, .1, .000001, 5])
        with self.assertRaises(ValueError):
            parse_request('{"x": 1, "x": 1}')

    def test_identical_integer_and_exponent(self):
        for n in (23, 25, 30):
            self.rows[0]["score"] = float("1e" + str(n))
            self.rows[1]["score"] = 10**n
            actual = self.output()["evaluation"]["fivefold_vs_halving"]
            self.assertEqual(actual["issuer_weighted_rank"], .5)
        self.report["basic"] = [10**25, 10**24]
        later = deepcopy(self.rows[0])
        later.update(as_of="2025-06-17", score=1e-30)
        later["filings"][0]["basic"] = [1e25, 1e24]
        self.rows.append(later)
        self.assertEqual(self.output()["coverage"]["WARNING"], 2)
        later["score"] = 10**30+1
        with self.assertRaises(ValueError):
            self.output()

    def test_bad_inputs(self):
        for target, field, bad in [
                (self.data, "schema_version", True), (self.report, "basic", [1, 0]),
                (self.report, "verified", 1), (self.report, "basic", [True, 1]),
                (self.report, "prior_end", "2025-04-01"), (self.rows[0], "score", math.inf),
                (self.rows[0]["market"], "volatility", 0), (self.rows[0], "issuer_id", "beta"),
                (self.rows[0], "issuer_id", "BETA"), (self.results[0], "gross", -1),
                (self.results[0], "entry", "2025-06-16"), (self.results[0], "exit", "2025-09-15"),
                (self.results[0], "issuer_id", "ABSENT"), (self.results[0], "issuer_id", "BETA"),
                (self.data["evaluation"], "as_of", "2025-09-15"),
                (self.data["evaluation"], "as_of", "2025-06-15")]:
            with self.subTest(field=field, value=bad):
                saved = target[field]
                target[field] = bad
                with self.assertRaises(ValueError):
                    self.output()
                target[field] = saved
        with self.assertRaises(ValueError):
            strict_load('{"score": 1, "score": 2}')
        self.rows[0]["gross"] = 42
        with self.assertRaises(ValueError):
            self.output()


if __name__ == "__main__":
    unittest.main()
