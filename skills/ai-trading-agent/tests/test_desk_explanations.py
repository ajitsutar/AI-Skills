"""Report quality at the decision boundary, with no network or account access."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from desk_examples import sample
from desk_workflow import FIELDS, analyze, markdown, report


class ExplanationTests(unittest.TestCase):
    def blocked(self, job, code, *expected):
        before = deepcopy(job)
        result = report(json.dumps(job).encode())
        self.assertEqual(job, before)
        self.assertEqual(result["decision"], "BLOCK")
        self.assertEqual(result["reason"], code)
        self.assertFalse(result["execution_authorized"])
        self.assertTrue(all(result[name] is None for name in FIELDS[job["workflow"]].split()))
        text = markdown(result)
        self.assertIn(code, text)
        for phrase in expected:
            self.assertIn(phrase, result["note"])
            self.assertIn(phrase, text)
        return result["note"]

    def test_factor_note_applies_to_intercept_and_decision(self):
        job = sample("factors")
        for threshold, outcome in [(1, "POSITIVE"), (10, "UNCLEAR")]:
            with self.subTest(threshold=threshold):
                result = analyze(dict(job, threshold=threshold))
                self.assertEqual(result["decision"], outcome)
                for phrase in ("alpha", "sample window", "chosen factors", "persistent alpha",
                               str(result["alpha_t"]), str(threshold)):
                    self.assertIn(phrase, result["note"])
        self.assertIn("inside or on", analyze(dict(job, threshold=result["alpha_t"]))["note"])
        for i in range(len(job["dates"])):
            job["closes"]["DEMO"][i] *= .95 ** i
        self.assertIn("below", analyze(job)["note"])

    def test_identical_factors_get_the_specific_diagnostic(self):
        job = sample("factors")
        job["closes"]["STYLE"] = list(job["closes"]["MKT"])
        self.blocked(job, "RANK_DEFICIENT_OR_ILL_CONDITIONED_FACTORS",
                     "STYLE", "MKT", "identical daily returns", "alpha")

    def test_required_prices_are_localized_without_raw_values(self):
        for task, key in [("risk", "TWO"), ("factors", "DEMO")]:
            for bad, code in [(None, "NUMBER_REQUIRED"), ("PRIVATE_TEXT", "NUMBER_REQUIRED"),
                              (0, "NUMBER_OUT_OF_RANGE")]:
                job = sample(task)
                job["closes"][key][1] = bad
                note = self.blocked(job, code, "adjusted close", key, job["dates"][1],
                                    "shortfall" if task == "risk" else "alpha")
                self.assertNotIn("PRIVATE_TEXT", note)

    def test_no_future_price_or_identifier_leak(self):
        job = sample("risk")
        job["cutoff"] = job["dates"][-2]
        baseline = analyze(job)
        job["closes"]["ONE"][-1] = "PRIVATE_TEXT"
        self.assertEqual(analyze(job), baseline)
        job["closes"]["SECRET\nHEADER"] = job["closes"].pop("TWO")
        self.assertNotIn("SECRET", self.blocked(job, "INVALID_SYMBOL"))
        job = sample("risk")
        job["closes"]["ONE"].pop()
        self.blocked(job, "CLOSES_DATE_MISMATCH", "ONE", "grid")

    def test_explicit_tie_and_order_independence(self):
        job = sample("momentum")
        job["closes"]["AAA"] = list(job["closes"]["ONE"])
        a = analyze(job)
        self.assertEqual(a["decision"], "AAA")
        for phrase in ("AAA and ONE", "tie", "alphabetically", "beta"):
            self.assertIn(phrase, a["note"])
        self.assertEqual(a, analyze(dict(job, closes=dict(reversed(list(job["closes"].items()))))))
        job["closes"]["AAA"][-2] += .00000001
        self.assertNotIn("alphabetically", analyze(job)["note"])

    def test_many_way_tie_stays_bounded(self):
        job = sample("momentum")
        for i in range(70):
            job["closes"]["A" + str(i)] = job["closes"]["ONE"][:]
        a = analyze(job)
        self.assertIn("71 assets", a["note"])
        self.assertLessEqual(len(a["note"].split()), 55)

    def test_disjoint_causes_for_unrankable_panels(self):
        code = "NO_ASSET_WITH_ENDPOINTS_AND_ENOUGH_VARYING_MARKET_PAIRS"
        job = sample("momentum")
        job["closes"]["MKT"][1] = None
        self.blocked(job, code, "MKT", job["dates"][1], "missing")
        job = sample("momentum")
        job["closes"] = {k: job["closes"][k] for k in ("MKT", "ONE")}
        job["closes"]["ONE"][3] = None
        self.blocked(dict(job, min_pairs=5), code, "ONE", "4 complete", "minimum of 5")
        job["closes"]["MKT"] = [100] * 7
        self.blocked(job, code, "constant", "undefined")

    def test_annual_coverage_does_not_disclose_future_year(self):
        job = sample("revenue")
        job["as_of"] = "2024-03-01T00:00:00Z"
        note = self.blocked(job, "NEED_TWO_DISTINCT_ANNUAL_PERIODS",
                            "2023-12-31", "two distinct", "growth")
        self.assertNotIn("2024-12-31", note)
        job["as_of"] = "2023-01-01T00:00:00Z"
        self.blocked(job, "NEED_TWO_DISTINCT_ANNUAL_PERIODS", "No annual period")

    def test_availability_compares_instants_and_missing_bar_fields(self):
        job = sample("crossover")
        bar = job["bars"][0]
        for clock, word in [("16:00:01", "after"), ("15:59:59", "before")]:
            bar["available_at"] = "2024-01-02T" + clock + "-05:00"
            self.blocked(job, "BAR_NOT_AVAILABLE_AT_DECISION_CLOSE", "DEMO", "2024-01-02", word)
        bar["available_at"] = "2024-01-02T16:00:00-05:00"
        self.assertIn("no following open", analyze(job)["note"])
        bar["low"] = None
        self.blocked(job, "INVALID_OHLC_OR_VOLUME", "low", "DEMO", "2024-01-02")
        del bar["low"]
        self.blocked(job, "EXPECTED_DAILY_BAR_FIELDS", "low", "2024-01-02")

    def test_unfilled_signal_only_if_the_final_target_changes(self):
        job = sample("crossover")
        job["bars"].pop()
        job["as_of"] = job["bars"][-1]["timestamp"]
        note = analyze(job)["note"]
        self.assertNotIn("no following open", note)
        self.assertIn("intraday", note)

    def test_diagnostic_zone_conversion_preserves_refusal_code(self):
        job = sample("crossover")
        bar = job["bars"][0]
        bar["timestamp"] = "0001-01-01T00:00:00Z"
        self.blocked(job, "BAR_NOT_AVAILABLE_AT_DECISION_CLOSE", "UTC", "after")
        del bar["volume"]
        self.blocked(job, "EXPECTED_DAILY_BAR_FIELDS", "UTC", "volume")

    def test_finite_hurdles_remain_finite_in_explanations(self):
        for hurdle, decision in ((1e307, "REVIEW"), (-1e307, "EXPAND"), (.1199999999999, "EXPAND")):
            result = analyze(dict(sample("revenue"), hurdle=hurdle))
            self.assertEqual(result["decision"], decision)
            self.assertNotIn("inf%", result["note"])
            self.assertIn(str(hurdle), result["note"])
            self.assertIn("before rounding", result["note"])
