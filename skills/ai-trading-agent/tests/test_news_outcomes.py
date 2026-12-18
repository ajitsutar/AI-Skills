"""Fictional quote tapes for research on matched headline decision clocks."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from news_outcomes import evaluate


def at(second):
    if second == 60:
        return "2025-04-08T20:00:00Z"
    return f"2025-04-08T19:59:{second:02d}Z"


ASSET = dict(symbol="FICT.A", security_id="sample-issue")
INDEX = dict(symbol="FICT.B", security_id="sample-reference")


def tick(second, ask, issuer=ASSET, **changes):
    row = dict(issuer, at=at(second), available_at=at(second), bid_cents=ask - 1, ask_cents=ask,
               bid_milli=2000, ask_milli=1500, observed=True, executable=True)
    return dict(row, **changes)


class NewsOutcomes(unittest.TestCase):
    def setUp(self):
        self.event = dict(ASSET, case_id="event", anchor_at=at(0),
                          decisions={"early": at(1), "later": at(4)})
        self.tape = [tick(0, 100), tick(1, 104), tick(4, 110, available_at=at(6)),
                     tick(10, 116), tick(11, 117), tick(14, 121), tick(16, 123), tick(60, 131)]
        self.reference = [tick(t, price, INDEX) for t, price in
                          [(0, 200), (1, 201), (5, 202), (10, 204), (11, 205),
                           (14, 206), (16, 207), (60, 208)]]
        self.options = dict(close_at=at(60), as_of=at(60), benchmark=INDEX,
                            horizon_s=10, max_delay_s=2)

    def run_report(self, **changes):
        return evaluate([self.event], self.tape + self.reference, **dict(self.options, **changes))

    def test_clocks_same_anchor_different_targets_and_sides(self):
        report = self.run_report()
        self.assertEqual(("research", False, 0),
                         (report["mode"], report["execution_authorized"], report["modeled_costs"]))
        case = report["cases"][0]
        self.assertAlmostEqual(case["anchor_horizon"]["asset_change"], 115 / 100 - 1)
        first, later = (case["policies"][p] for p in ("early", "later"))
        self.assertEqual((at(4), at(6), at(5)), (later["entry"]["asset"]["at"],
                         later["entry"]["asset"]["available_at"], later["entry"]["benchmark"]["at"]))
        self.assertAlmostEqual(later["waiting"]["asset_change"], .10)
        self.assertAlmostEqual(later["waiting"]["benchmark_change"], .01)
        self.assertAlmostEqual(later["waiting"]["excess_change"], .09)
        self.assertEqual(first["anchor_horizon"]["end"], later["anchor_horizon"]["end"])
        for metric, target, bid, reference in [("anchor_horizon", 10, 115, 203),
                                               ("decision_horizon", 14, 120, 205),
                                               ("entry_horizon", 16, 122, 206),
                                               ("close", 60, 130, 207)]:
            mark = later[metric]
            self.assertEqual(("OK", at(target)), (mark["status"], mark["target_at"]))
            self.assertAlmostEqual(mark["asset_change"], bid / 110 - 1)
            self.assertAlmostEqual(mark["excess_change"], bid / 110 - reference / 202)
        self.assertEqual(report, json.loads(json.dumps(report, allow_nan=False)))

    def test_arrival_order_and_first_qualifying_ask(self):
        # A late older quote cannot replace a known newer one. An unusable quote cannot start a window.
        self.tape.extend([tick(2, 150, available_at=at(4)), tick(3, 130, available_at=at(5)),
                          tick(5, 500, executable=False), tick(6, 108, available_at=at(6))])
        data = self.tape + self.reference
        before = deepcopy(data)
        report = evaluate([self.event], data, **self.options)
        self.assertEqual(data, before)
        self.assertEqual(report, evaluate([self.event], data[::-1], **self.options))
        later = report["cases"][0]["policies"]["later"]
        self.assertEqual(later["entry"]["asset"]["ask_cents"], 108)
        self.assertAlmostEqual(later["waiting"]["asset_change"], .08)

    def test_no_future_quotes_and_no_lookback_for_entry(self):
        self.tape.append(tick(3, 150, available_at=at(5)))
        self.reference.append(tick(6, 450, INDEX, available_at=at(7)))
        report = self.run_report(as_of=at(5))
        self.assertEqual(report["cases"][0]["policies"]["later"]["entry"]["status"], "PENDING")
        self.assertEqual(report["cases"][0]["close"]["status"], "PENDING")
        current = self.run_report(as_of=at(6))["cases"][0]["policies"]["later"]
        self.assertEqual(current["entry"]["benchmark"]["ask_cents"], 202)
        self.assertEqual(current["entry"]["asset"]["ask_cents"], 110)
        self.assertIsNone(current["entry_horizon"]["asset_change"])
        with self.assertRaises(ValueError):
            self.run_report(as_of=at(3))

    def test_silent_policy_is_visible_and_never_imputed(self):
        skip = dict(self.event, case_id="skipped", decisions=dict(early=at(0), later=None))
        result = evaluate([self.event, skip], self.tape + self.reference, **self.options)
        for metric, summary in result["paired"].items():
            self.assertEqual(summary["matched_case_ids"], ["event"])
            self.assertEqual(summary["by_policy"]["later"]["coverage"], {"OK": 1, "NO_DECISION": 1})
            self.assertEqual(summary["by_policy"]["early"]["matched_means"]["asset_change"],
                             result["cases"][0]["policies"]["early"][metric]["asset_change"])
        self.assertEqual(result["cases"][1]["policies"]["early"]["waiting"]["asset_change"], 0)
        self.assertIsNone(result["cases"][1]["policies"]["later"]["waiting"]["asset_change"])

    def test_truncated_windows_are_not_shortened_to_close(self):
        self.event["decisions"]["later"] = at(58)
        self.tape.append(tick(58, 120))
        self.reference.append(tick(58, 200, INDEX))
        result = self.run_report()
        later = result["cases"][0]["policies"]["later"]
        self.assertEqual(later["anchor_horizon"]["status"], "ENTRY_TOO_LATE")
        for key in ("decision_horizon", "entry_horizon"):
            self.assertEqual(later[key]["status"], "TRUNCATED")
            self.assertEqual(result["paired"][key]["matched_count"], 0)
            self.assertIsNone(result["paired"][key]["by_policy"]["early"]["matched_means"]["asset_change"])
        self.assertEqual(result["paired"]["close"]["matched_count"], 1)

    def test_gap_excludes_only_affected_windows_without_restarting(self):
        result = self.run_report(gaps=[dict(start_at=at(14), end_at=at(15))])
        later = result["cases"][0]["policies"]["later"]
        self.assertEqual(later["anchor_horizon"]["status"], "OK")
        for key in ("decision_horizon", "entry_horizon", "close"):
            self.assertEqual(later[key]["status"], "GAP")
            self.assertEqual(result["paired"][key]["matched_count"], 0)
        result = self.run_report(gaps=[dict(start_at=at(2), end_at=at(4))])
        self.assertEqual(result["cases"][0]["policies"]["later"]["entry"]["status"], "GAP")
        self.assertEqual(result["paired"]["waiting"]["matched_count"], 0)
        open_gap = [dict(start_at=at(60), end_at=None)]
        result = self.run_report(gaps=open_gap)
        self.assertEqual(result["gaps"], open_gap)
        self.assertEqual(result["cases"][0]["close"]["status"], "GAP")
        self.assertEqual(result["paired"]["close"]["matched_count"], 0)

    def test_benchmark_exit_must_postdate_local_start(self):
        self.reference = [tick(0, 200, INDEX), tick(4, 202, INDEX, available_at=at(6)),
                          tick(5, 203, INDEX, available_at=at(9))]
        result = self.run_report(max_delay_s=5)
        later = result["cases"][0]["policies"]["later"]
        self.assertEqual(later["anchor_horizon"]["status"], "BENCHMARK_NOT_ADVANCED")
        self.assertIsNone(later["anchor_horizon"]["excess_change"])

    def test_close_uses_latest_known_quote_without_reviving_old_quotes(self):
        self.tape.append(tick(59, 125))
        self.tape[-2].update(bid_milli=0)
        self.assertEqual(self.run_report()["cases"][0]["close"]["status"], "UNUSABLE")
        self.tape[-2].update(available_at="2025-04-08T20:00:00.001Z")
        self.assertEqual(self.run_report()["cases"][0]["close"]["end"]["asset"]["at"], at(59))
        self.tape.pop()
        self.assertEqual(self.run_report()["cases"][0]["close"]["status"], "STALE")

    def test_missing_stale_and_invalid_benchmark(self):
        self.reference.pop()
        self.assertEqual(self.run_report()["cases"][0]["close"]["status"], "BENCHMARK_STALE")
        self.reference.append(tick(60, 205, INDEX, ask_milli=0))
        self.assertEqual(self.run_report()["cases"][0]["close"]["status"], "BENCHMARK_UNUSABLE")
        self.reference.clear()
        result = self.run_report()
        self.assertEqual(result["cases"][0]["first_quote"]["status"], "BENCHMARK_MISSING")
        self.assertEqual(result["paired"]["close"]["matched_count"], 0)
        self.tape.clear()
        self.assertEqual(self.run_report()["cases"][0]["first_quote"]["status"], "MISSING")

    def test_no_quote_substitution_or_synthetic_data(self):
        for change in [dict(executable=False), dict(bid_milli=0), dict(ask_milli=0),
                       dict(bid_cents=111), dict(bid_cents=0)]:
            self.tape[2] = tick(4, 110, **change)
            later = self.run_report()["cases"][0]["policies"]["later"]
            self.assertEqual(later["entry"]["status"], "UNUSABLE")
            self.assertIsNone(later["waiting"]["asset_change"])
        for change in [dict(observed=False), dict(executable=1), dict(at=at(6)),
                       dict(ask_cents=True), dict(security_id="other"), dict(symbol="OTHER")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.tape[2] = tick(4, 110, **change)
                self.run_report()
        self.tape[2] = tick(1, 104)
        with self.assertRaises(ValueError):
            self.run_report()

    def test_strict_contract_and_calendar(self):
        for change in [dict(benchmark=ASSET), dict(horizon_s=0), dict(max_delay_s=True),
                       dict(close_at=at(59)), dict(close_at="2025-11-28T21:00:00Z"),
                       dict(gaps=[dict(start_at=at(5), end_at=at(5))])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_report(**change)
        for change in [dict(case_id="event"), dict(case_id="other", decisions=dict(a=None, b=None)),
                       dict(case_id="other", decisions=dict(early=None)),
                       dict(case_id="other", anchor_at=at(2)), dict(case_id="other", unknown=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate([self.event, dict(self.event, **change)], self.tape + self.reference, **self.options)
        # An early close must be honored even on a portable host.
        self.event.update(anchor_at="2025-11-28T17:59:00Z", decisions=dict(early=None, later=None))
        result = self.run_report(close_at="2025-11-28T18:00:00Z", as_of="2025-11-28T18:00:00Z")
        self.assertEqual(result["open_at"], "2025-11-28T14:30:00Z")
