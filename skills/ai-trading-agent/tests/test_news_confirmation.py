"""Offline comparison and approval checks on fictional, ordered evidence."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import news_calendar
from news_confirmation import compare
from news_outcomes import evaluate


def at(t):
    return "2025-04-08T14:%02d:%02dZ" % divmod(t, 60)


def title(row, text):
    row["article"]["title"] = text
    row["score"]["title_sha256"] = hashlib.sha256(text.encode()).hexdigest()


class Comparison(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / "examples/news-confirmation-fictional.json").read_bytes())
        self.events = self.doc["events"]
        _, self.a, self.b = self.events
        self.p = self.doc["policy"]

    def run_doc(self):
        return compare(self.doc)

    def test_paired_trigger(self):
        r = self.run_doc()
        self.assertFalse(r["execution_authorized"])
        self.assertEqual(len(r["cases"]), 1)
        self.assertEqual(r["cases"][0]["decisions"],
                         dict(raw=at(14), screen=at(14), pair=at(74), hybrid=at(74)))
        self.assertEqual((r["spent_cents"], r["reserved_cents"], len(r["pending"])), (0, 12550, 1))
        self.assertEqual(r["log"][-1]["confirmation"]["corroborated_by"], [self.a["event_key"]])

    def test_no_pseudo_confirmation(self):
        for path, value in [("origin", "issuer"), ("topic", "another"), ("evidence", "review-a")]:
            doc = deepcopy(self.doc)
            doc["events"][2]["context"][path] = value
            self.assertFalse(compare(doc)["pending"])
        self.b["event_key"] = self.a["event_key"]
        self.assertEqual(self.run_doc()["signal_audit"][-1]["status"], "DUPLICATE")
        self.b["event_key"] = "novel"
        title(self.b, self.a["article"]["title"].upper() + "!")
        self.assertEqual(self.run_doc()["signal_audit"][-1]["status"], "DUPLICATE")

    def test_boundary_and_day_limit(self):
        rule = self.doc["rules"]["hybrid"]
        rule["window_s"] = 59
        self.assertFalse(self.run_doc()["pending"])
        rule["window_s"] = 60
        key = next(iter(self.run_doc()["pending"]))
        self.events.append(dict(type="approve", at=at(75), proposal=key))
        for t in (76, 376):
            self.events.append(dict(type="quote", at=at(t), quote=dict(self.b["quote"], at=at(t), available_at=at(t))))
        self.assertEqual(self.run_doc()["spent_cents"], 12550)
        self.assertFalse(self.run_doc()["open_positions"])
        later = json.loads(json.dumps(self.b).replace("T14:01:", "T14:07:"))
        later["article"]["article_id"] = "997"
        later["event_key"] = "another"
        later["score"].update(positive=0.96, neutral=0.01)
        title(later, "Fictional Quarry wins another contract")
        self.events.append(later)
        r = self.run_doc()
        self.assertEqual(r["signal_audit"][-1]["status"], "DAILY_ENTRY_LIMIT")
        self.assertEqual(r["remaining_cents"], 45000 - 12550)

    def test_context_and_model_bound_to_ticket(self):
        original = next(iter(self.run_doc()["pending"]))
        self.a["context"]["evidence"] = "new-a"
        self.events.append(dict(type="approve", at=at(75), proposal=original))
        self.assertEqual(self.run_doc()["log"][-1]["status"], "IGNORED_RESPONSE")
        self.a["score"]["title_sha256"] = "b" * 64
        with self.assertRaises(ValueError):
            self.run_doc()

    def test_control_cannot_approve(self):
        self.doc["paper_rule"] = "raw"
        with self.assertRaises(ValueError):
            self.run_doc()
        self.doc["paper_rule"] = "screen"
        self.p["mode"] = "autonomous"
        with self.assertRaises(ValueError):
            self.run_doc()

    def test_rating_and_target_are_separate(self):
        self.events.pop()
        self.a["score"].update(positive=0.96, neutral=0.01)
        self.a["context"].update(analyst=True, rating="flat", target="down")
        title(self.a, "Desk maintains Buy on Fictional Quarry")
        r = self.run_doc()
        self.assertEqual(r["cases"][0]["decisions"], dict(raw=at(14), screen=None, pair=None, hybrid=None))
        self.assertFalse(r["pending"])
        self.a["context"]["target"] = "up"
        self.assertEqual(self.run_doc()["cases"][0]["decisions"]["screen"], at(14))
        self.assertFalse(self.run_doc()["pending"])
        self.a["context"].update(analyst=False, rating="none", target="none")
        title(self.a, "Desk cuts its target and keeps Buy")
        self.assertFalse(self.run_doc()["pending"])
        title(self.a, "Company reports higher operating profit")
        self.assertTrue(self.run_doc()["pending"])

    def test_materiality_and_instrument(self):
        for k, v in [("instrument", "fund"), ("issuer_verified", False), ("material", False), ("conflict", True)]:
            doc = deepcopy(self.doc)
            doc["events"][1]["context"][k] = v
            r = compare(doc)
            self.assertFalse(r["pending"])
            self.assertNotEqual(r["signal_audit"][0]["status"], "WAITING")

    def test_gap_and_corrections(self):
        self.events.insert(2, dict(type="gap", at=at(16)))
        self.events.insert(3, dict(type="ready", at=at(17)))
        r = self.run_doc()
        self.assertFalse(r["pending"])
        self.assertEqual(r["gaps"], [dict(start_at=at(16), end_at=at(17))])
        del self.events[2:4]
        self.assertTrue(self.run_doc()["pending"])
        self.events.append(dict(type="correction", at=at(80), article_id=self.a["article"]["article_id"],
                                event_key=self.a["event_key"]))
        self.assertFalse(self.run_doc()["pending"])
        self.assertEqual(self.run_doc()["reserved_cents"], 0)

    def test_adverse_duplicate_revokes_request(self):
        duplicate = deepcopy(self.b)
        duplicate["context"]["target"] = "down"
        self.events.append(duplicate)
        r = self.run_doc()
        self.assertEqual(r["signal_audit"][-1]["status"], "DUPLICATE")
        self.assertFalse(r["pending"])

    def test_first_price_retained(self):
        self.b["quote"].update(ask_cents=2530, bid_cents=2529)
        row = self.run_doc()["signal_audit"][-1]
        self.assertEqual((row["market_check"], row["status"]), ("PAPER_BUY_REQUEST", "ALREADY_MOVED"))
        self.assertFalse(self.run_doc()["pending"])

    def test_budget_across_concurrent_issuers(self):
        self.p.update(order_cents=15000, budget_cents=15000)
        self.doc["paper_rule"] = "screen"
        self.b.update(symbol="XZQ", security_id="other")
        self.b["quote"].update(symbol="XZQ", security_id="other")
        r = self.run_doc()
        self.assertIn("EXPIRED", [item["status"] for item in r["log"]])
        self.assertEqual(r["reserved_cents"], 12550)
        # Keep the first request active when the second security qualifies.
        self.p.update(max_age_s=120, approval_s=90)
        r = self.run_doc()
        self.assertEqual(r["reserved_cents"], 15000)
        self.assertEqual(r["signal_audit"][-1]["status"], "NO_CAPACITY")

    def test_timing_and_identity(self):
        self.b["context"]["assessed_at"] = at(75)
        with self.assertRaises(ValueError):
            self.run_doc()
        self.b["context"]["assessed_at"] = at(74)
        self.b["symbol"] = "XZQ"
        self.b["quote"]["symbol"] = "XZQ"
        with self.assertRaises(ValueError):
            self.run_doc()

    def test_diagnostics_include_late_signal_only(self):
        self.p["end"] = at(100)
        r = self.run_doc()
        self.assertFalse(r["pending"])
        self.assertEqual(r["signal_audit"][-1]["status"], "INSUFFICIENT_HOLD_WINDOW")
        self.assertEqual(r["cases"][0]["decisions"]["hybrid"], at(74))

    def test_paired_coverage_integration(self):
        r = self.run_doc()
        bench = dict(symbol="XBZ", security_id="index-ref")
        prices = []
        for row in [self.a, self.b]:
            prices.extend([row["quote"], dict(row["quote"], **bench, bid_cents=999, ask_cents=1000)])
        results = evaluate(r["cases"], prices, close_at="2025-04-08T20:00:00Z", as_of=r["as_of"],
                           horizon_s=600, max_delay_s=1, benchmark=bench, gaps=r["gaps"])
        waiting = results["paired"]["waiting"]
        self.assertEqual(waiting["matched_count"], 1)
        self.assertAlmostEqual(waiting["by_policy"]["hybrid"]["matched_means"]["excess_change"], .004)
        self.assertEqual(results["paired"]["entry_horizon"]["matched_count"], 0)

    def test_regular_schedule_required(self):
        self.p["end"] = "2025-04-08T20:01:00Z"
        with self.assertRaises(ValueError):
            self.run_doc()

    def test_bounded_lightweight_calendar(self):
        missing = ModuleNotFoundError("calendar unavailable", name="exchange_calendars")
        with patch.object(news_calendar.trading_calendar, "sessions", side_effect=missing):
            def day(name):
                return news_calendar.sessions(name, name)
            self.assertFalse(day("2027-06-18"))
            self.assertFalse(day("2027-04-03"))
            self.assertEqual(day("2026-12-24")[0]["close"], "2026-12-24T18:00:00+00:00")
            self.assertEqual(day("2027-11-26")[0]["close"], "2027-11-26T18:00:00+00:00")
            self.assertEqual(day("2027-07-06")[0]["open"], "2027-07-06T13:30:00+00:00")
            with self.assertRaises(ModuleNotFoundError):
                day("2028-01-03")
