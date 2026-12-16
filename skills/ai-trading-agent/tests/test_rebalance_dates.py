"""Synthetic checks for the independent calendar, retention and drift methods."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from rebalance_dates import evaluate
from research_calendar import archived_sessions


BASE = dict(source="Fictional observations", as_of="2024-07-05")


def schedule(method="session-phase", start="2024-07-01", end="2024-07-05", **options):
    dates = [r["date"] for r in archived_sessions(start, end, "XNYS", None)]
    doc = dict(BASE, method=method, sessions=dates, as_of=end, every=1, phase=0)
    return dict(doc, **options)


def ranked():
    return dict(BASE, method="rank-retention", ranked=["A1", "B1", "C1", "D1", "E1"],
                incumbents=["C1", "E1", "Q1"], removed=["Q1"], slots=3, exit_rank=4)


def band():
    return dict(BASE, method="drift-band", current={"A1": .51, "B1": .49},
                target={"A1": .43, "B1": .57}, threshold=.08, destination=.04)


class TestRebalanceDates(unittest.TestCase):
    def test_session_numbering_and_short_history(self):
        self.assertEqual(evaluate(schedule(every=3, phase=1))["dates"], ["2024-07-02"])
        self.assertEqual(evaluate(schedule(every=20, phase=8))["count"], 0)
        self.assertEqual(evaluate(schedule())["dates"], ["2024-07-01", "2024-07-02",
                                                          "2024-07-03", "2024-07-05"])

    def test_month_offset_holiday_and_leap_year(self):
        doc = schedule("month-phase", "2023-12-22", "2024-03-28", offset=1)
        self.assertEqual(evaluate(doc)["dates"], ["2023-12-28", "2024-01-30",
                                                  "2024-02-28", "2024-03-27"])
        self.assertEqual(evaluate(dict(doc, offset=0, every=2, phase=1))["dates"],
                         ["2024-01-31", "2024-03-28"])
        self.assertEqual(evaluate(dict(doc, offset=30))["skipped"],
                         ["2023-12", "2024-01", "2024-02", "2024-03"])

    def test_partial_month_is_not_a_month_end(self):
        doc = schedule("month-phase", "2024-01-31", "2024-02-12", offset=1)
        self.assertEqual(evaluate(doc)["dates"], [])
        self.assertEqual(evaluate(dict(doc, offset=0))["dates"], ["2024-01-31"])

    def test_holiday_policy_and_partial_week(self):
        doc = schedule("week-phase", weekday=3, holiday="previous")
        self.assertEqual(evaluate(doc)["dates"], ["2024-07-03"])
        self.assertEqual(evaluate(dict(doc, holiday="next"))["dates"], ["2024-07-05"])
        self.assertEqual(evaluate(dict(doc, holiday="skip"))["skipped"], ["2024-07-04"])
        cut = schedule("week-phase", end="2024-07-02", weekday=3, holiday="previous")
        self.assertEqual(evaluate(cut)["dates"], [])
        cut = schedule("week-phase", end="2024-07-03", weekday=3, holiday="next")
        self.assertEqual(evaluate(cut)["dates"], [])

    def test_weekday_calendar_phase_never_spills_weeks(self):
        doc = schedule("week-phase", "2024-05-20", "2024-06-10", every=2, phase=1,
                       weekday=0, holiday="previous")
        self.assertEqual(evaluate(doc)["dates"], ["2024-06-10"])
        self.assertEqual(evaluate(doc)["skipped"], ["2024-05-27"])
        self.assertEqual(evaluate(dict(doc, holiday="next"))["dates"],
                         ["2024-05-28", "2024-06-10"])

    def test_grid_and_phase_validation(self):
        doc = schedule()
        for grid in [[], doc["sessions"][::2], doc["sessions"][:-1], doc["sessions"] * 2,
                     ["2024-07-04", "2024-07-05"], list(reversed(doc["sessions"]))]:
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                evaluate(dict(doc, sessions=grid))
        for bad in [dict(doc, every=0), dict(doc, phase=-1), dict(doc, phase=1),
                    dict(doc, phase=False), dict(doc, every=2.5),
                    schedule("week-phase", weekday=5, holiday="skip"),
                    schedule("week-phase", weekday=1, holiday="nearest"),
                    schedule("month-phase", offset=-1), schedule("month-phase", offset=True)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate(bad)

    def test_retention_and_refill(self):
        doc = ranked()
        result = evaluate(doc)
        self.assertEqual(result["selected"], ["C1", "A1", "B1"])
        self.assertEqual(result["dropped"], ["E1", "Q1"])
        self.assertEqual(result["unfilled"], 0)
        at_exit = evaluate(dict(doc, incumbents=["D1", "E1"], removed=[]))
        self.assertEqual(at_exit["retained"], ["D1"])
        self.assertEqual(at_exit["added"], ["A1", "B1"])

    def test_unfilled_and_unranked(self):
        doc = ranked()
        self.assertEqual(evaluate(dict(doc, ranked=["C1"], removed=["Q1", "E1"]))["unfilled"], 2)
        self.assertEqual(evaluate(dict(doc, ranked=[], removed=doc["incumbents"]))["unfilled"], 3)
        for bad in [dict(doc, ranked=["A1", "A1"]), dict(doc, incumbents=["C1", "C1"]),
                    dict(doc, removed=[]), dict(doc, removed=["Q1", "C1"]),
                    dict(doc, removed=["Q1", "Q1"]), dict(doc, slots=2),
                    dict(doc, exit_rank=2), dict(doc, ranked=["a1"])]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate(bad)

    def test_exact_drift_partial_and_no_trade(self):
        doc = band()
        result = evaluate(doc)
        self.assertTrue(result["triggered"])
        self.assertEqual(result["resulting_drift"], .04)
        self.assertEqual(result["weights"], {"A1": .47, "B1": .53})
        self.assertEqual(result["one_way_turnover"], .04)
        hold = evaluate(dict(doc, threshold=Decimal("0.0800000000000000000000001")))
        self.assertFalse(hold["triggered"])
        self.assertEqual(hold["weights"], doc["current"])
        self.assertEqual(hold["one_way_turnover"], 0)
        self.assertFalse(evaluate(dict(doc, target=doc["current"]))["triggered"])

    def test_drift_missing_keys_and_zero_destination(self):
        doc = dict(band(), current={"XX": 1}, target={"YY": .6, "ZZ": .4})
        result = evaluate(dict(doc, destination=0))
        self.assertEqual(result["one_way_turnover"], 1)
        self.assertEqual(result["weights"], {"XX": 0, "YY": .6, "ZZ": .4})
        partial = evaluate(dict(doc, threshold=.7, destination=.2))
        self.assertEqual(partial["weights"], {"XX": .2, "YY": .48, "ZZ": .32})
        self.assertEqual(partial["one_way_turnover"], .8)

    def test_drift_invalid_inputs(self):
        doc = band()
        for bad in [dict(doc, threshold=False), dict(doc, threshold=0, destination=0),
                    dict(doc, destination=.08), dict(doc, destination=-.01),
                    dict(doc, current={"X": .99}), dict(doc, target={"X": 2, "Y": -1}),
                    dict(doc, current={"X": float("inf")}), dict(doc, threshold="0.2"),
                    dict(doc, threshold=2), dict(doc, current={})]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate(bad)

    def test_closed_schema_and_research_only(self):
        for doc in (schedule(), schedule("week-phase", weekday=2, holiday="skip"),
                    schedule("month-phase", offset=0), ranked(), band()):
            result = evaluate(doc)
            self.assertEqual(result["status"], "RESEARCH_ONLY")
            self.assertFalse(result["execution_authorized"])
            self.assertFalse(result["source_authenticity_verified"])
            for bad in [dict(doc, as_of="2024-07-04"), dict(doc, source=""),
                        dict(doc, future=True), dict(doc, method="unknown")]:
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    evaluate(bad)

    def test_cli_precision_duplicate_keys_and_nonfinite(self):
        body = json.dumps(band()).replace('"threshold": 0.08', '"threshold": 0.0800000000000000001')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "input.json"
            for raw, ok in [(body, True), ('{"x":1,"x":2}', False), ('{"x":NaN}', False)]:
                path.write_bytes(raw.encode())
                p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/rebalance_dates.py"),
                                    str(path)], capture_output=True, check=False)
                result = json.loads(p.stdout)
                self.assertEqual(p.returncode == 0, ok)
                self.assertFalse(result["execution_authorized"])
                if ok:
                    self.assertFalse(result["triggered"])
                    self.assertEqual(result["request_sha256"], sha256(raw.encode()).hexdigest())
                else:
                    self.assertEqual(result["status"], "UNAVAILABLE")
