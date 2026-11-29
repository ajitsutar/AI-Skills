"""Announced XNAS equity schedule, independent of any live broker or feed."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from nasdaq_sessions import audit_night_bars, classify, night_window
from trading_calendar import audit_timestamps, session_for


class NasdaqSessionTests(unittest.TestCase):
    def test_launch_and_rollover(self):
        self.assertIsNone(night_window("2026-12-04"))
        self.assertEqual(classify("2026-12-03T22:00:00-05:00")["session"], "closed")
        for stamp, session in [
                ("2026-12-06T20:59:59-05:00","closed"), ("2026-12-07T02:00:00Z","night"),
                ("2026-12-06T23:59:59-05:00","night"), ("2026-12-07T00:00:00-05:00","night"),
                ("2026-12-07T03:54:59-05:00","night"), ("2026-12-07T03:55:00-05:00","closed"),
                ("2026-12-07T03:59:59-05:00","closed"), ("2026-12-07T04:00:00-05:00","premarket"),
                ("2026-12-07T09:30:00-05:00","regular"), ("2026-12-07T16:00:00-05:00","postmarket"),
                ("2026-12-07T20:00:00-05:00","closed"), ("2026-12-07T20:59:59-05:00","closed")]:
            with self.subTest(stamp=stamp):
                result = classify(stamp)
                self.assertEqual(result["session"], session)
                self.assertEqual(result["live_status"], "unverified")
                self.assertEqual(result["trade_date"], None if session == "closed" else "2026-12-07")
        self.assertEqual(classify("2026-12-07T21:00:00-05:00")["trade_date"], "2026-12-08")
        with self.assertRaises(ValueError):
            classify("2026-12-06T21:00:00")

    def test_weekend_holidays_and_early_close(self):
        self.assertEqual(classify("2026-12-11T21:00:00-05:00")["session"], "closed")
        self.assertEqual(classify("2026-12-12T21:00:00-05:00")["session"], "closed")
        self.assertEqual(classify("2026-12-13T21:00:00-05:00")["trade_date"], "2026-12-14")
        self.assertEqual(classify("2026-12-24T12:59:59-05:00")["close"], "2026-12-24T13:00:00-05:00")
        self.assertEqual(classify("2026-12-24T13:00:00-05:00")["session"], "unverified")
        self.assertIsNone(night_window("2026-12-25"))
        self.assertEqual(classify("2026-12-24T21:15:00-05:00")["session"], "closed")
        self.assertEqual(classify("2027-01-17T21:15:00-05:00")["session"], "closed")
        self.assertEqual(classify("2027-01-18T21:15:00-05:00")["trade_date"], "2027-01-19")

    def test_dst_maps_utc_dates_and_instant(self):
        self.assertEqual(classify("2027-03-15T01:00:00Z")["open"], "2027-03-14T21:00:00-04:00")
        self.assertEqual(classify("2027-11-08T02:00:00Z")["open"], "2027-11-07T21:00:00-05:00")
        self.assertEqual(classify("2027-11-08T01:00:00Z")["session"], "closed")

    def test_closing_bar_and_partial(self):
        start = datetime(2026, 12, 7, 2, tzinfo=timezone.utc)
        feed = {"kind":"night","source":"fictional feed specification"}
        rows = [start + timedelta(minutes=15*n) for n in range(1,28)]
        args = (rows, "2026-12-07", "2026-12-07", 15)
        with self.assertRaisesRegex(ValueError, "shorter final"):
            audit_night_bars(*args, feed_coverage=feed)
        full = audit_night_bars(*args, feed_coverage=feed, partial_bar="exclude")
        self.assertTrue(full["complete"])
        self.assertEqual(full["expected_rows"], 27)
        close_end = start + timedelta(minutes=415)
        self.assertEqual(full["partial_bar_ends"], [close_end.isoformat()])
        self.assertTrue(audit_night_bars([*rows,close_end], *args[1:], feed_coverage=feed,
                                         partial_bar="include")["complete"])
        self.assertEqual(audit_night_bars(*args, feed_coverage=feed, partial_bar="include")["missing"],
                         [close_end.isoformat()])
        through = start + timedelta(minutes=16)
        self.assertTrue(audit_night_bars(rows[:1], *args[1:], feed_coverage=feed, through=through)["complete"])
        self.assertFalse(audit_night_bars([start], *args[1:], feed_coverage=feed, through=through)["complete"])
        self.assertFalse(audit_night_bars(rows[:2], *args[1:], feed_coverage=feed, through=through)["complete"])
        self.assertEqual(audit_night_bars([], "2026-12-25", "2026-12-25", 5,
                                          feed_coverage=feed)["status"], "NO_SCHEDULED_BAR_ENDS")

    def test_feed_scope_and_bad_inputs(self):
        rows = ["2026-12-06T21:05:00-05:00"]
        args = (rows,"2026-12-07","2026-12-07",5)
        for coverage in (None, {"kind":"regular_only","source":"fixture"}):
            result = audit_night_bars(*args, through=rows[0], feed_coverage=coverage)
            self.assertFalse(result["complete"])
            self.assertEqual(result["missing"], [])
            self.assertEqual(result["status"], "NIGHT_FEED_COVERAGE_UNVERIFIED")
        with self.assertRaises(ValueError):
            audit_night_bars(*args, feed_coverage={"kind":"night","source":""})
        with self.assertRaises(ValueError):
            audit_night_bars(rows*2, *args[1:])
        with self.assertRaises(ValueError):
            audit_night_bars(rows, args[1], args[2], True)

    def test_regular_calendar_and_opt_in_cli(self):
        stamp = "2026-12-06T21:15:00-05:00"
        self.assertFalse(session_for(stamp, "XNAS")["is_trading_day"])
        self.assertEqual(audit_timestamps([stamp], "2026-12-07", "2026-12-07", 15,
                                          through=stamp)["expected_rows"], 0)
        cmd = [sys.executable, "-B", str(SCRIPTS/"trading_calendar.py"), "session", "--at", stamp]
        actual = json.loads(subprocess.check_output(cmd + ["--profile", "nasdaq_23_5"]))
        self.assertEqual(actual, classify(stamp))
        self.assertEqual(json.loads(subprocess.check_output(cmd)), session_for(stamp))


if __name__ == "__main__":
    unittest.main()
