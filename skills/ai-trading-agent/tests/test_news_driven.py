"""Synthetic paper sessions. No credentials, network or account."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from news_driven import prepare_signal, replay
import strategy_catalog


def at(n):
    return "2025-04-08T14:%02d:%02dZ" % divmod(n, 60)


class NewsTrading(unittest.TestCase):
    def setUp(self):
        self.j = json.loads((ROOT / "examples/news-driven-fictional.json").read_bytes())
        self.p = self.j["policy"]
        self.events = self.j["events"]
        self.ready, self.signal, self.reply, self.entry, self.exit = self.events

    def run_to(self, n):
        return replay(dict(policy=self.p, events=self.events[:n]))

    def test_catalog_and_published_replay(self):
        row = strategy_catalog.read_catalog()["news-driven-trading", "1.0.0"]
        strategy_catalog.verify_resources(row)
        self.assertEqual("replay", row["entrypoint"]["operation"])
        report = replay(self.j)
        self.assertFalse(report["execution_authorized"])
        self.assertEqual(["READY", "PAPER_BUY_REQUEST", "AWAITING_NEW_QUOTE", "PAPER_BUY",
                          "PAPER_SELL"], [x["status"] for x in report["log"]])
        self.assertEqual((9992, 35008, 128), tuple(report[k] for k in
                         ("spent_cents", "remaining_cents", "realized_pnl_cents")))
        self.assertEqual(report["log"][3]["cancelled_milli"], 2000)
        self.assertEqual(report, replay(self.j))

    def test_host_bridge_uses_original_text_then_new_quote(self):
        s = self.signal
        review = {k: v for k, v in s.items() if k not in ("at", "article", "score", "quote", "type")}
        model = Mock()
        model.score.return_value = s["score"]
        market = Mock(return_value=s["quote"])
        self.assertEqual(s, prepare_signal(s["article"], model, review, market, lambda: s["at"]))
        market.assert_called_once_with(s["security_id"])
        model.score.assert_called_once_with(s["article"]["title"])

    def test_paper_only_and_settlement(self):
        for change in [dict(mode="approval"), dict(mode="autonomous"), dict(settled_cents=44999),
                       dict(settled_at=at(1)), dict(increment_milli=True), dict(approval_s=0),
                       dict(min_score=float("nan")), dict(unused=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                replay(dict(self.j, policy=dict(self.p, **change)))

    def test_corrections_and_changed_title_revoke_even_after_approval(self):
        for changed in ({"action": "deleted"}, {"title": "Changed facts"}):
            update = dict(self.signal, at=at(19), article=dict(self.signal["article"], **changed))
            r = replay(dict(self.j, events=self.events[:3]+[update, self.entry]))
            self.assertEqual((r["spent_cents"], r["reserved_cents"]), (0, 0))
            self.assertEqual(r["log"][-1]["status"], "CORRECTION")

    def test_gap_and_untrusted_recovery(self):
        gap = dict(type="gap", at=at(16))
        r = replay(dict(self.j, events=[self.ready, self.signal, gap, self.reply, self.entry]))
        self.assertFalse(r["accepting_news"])
        self.assertEqual(r["remaining_cents"], 45000)
        self.ready["at"] = at(11)
        self.assertEqual(self.run_to(2)["log"][-1]["status"], "GAP_OR_BACKLOG")

    def test_first_version_only_and_cross_source_duplicate(self):
        a = dict(self.signal["article"], source="benzinga", action="created")
        r = replay(dict(self.j, events=self.events[:2]+[dict(self.signal, article=a)]))
        self.assertEqual((r["reserved_cents"], r["log"][-1]["status"]), (15000, "DUPLICATE"))
        self.signal["article"]["action"] = "unknown"
        self.assertEqual(self.run_to(2)["log"][-1]["status"], "UNVERIFIED_FIRST")

    def test_invalid_evidence_and_lookahead(self):
        for path, k, v in [("article", "received_at", at(14)), ("article", "title", "other"),
                           ("score", "model_sha256", "c"*64), ("score", "scored_at", at(15)),
                           ("score", "negative", 0.2), ("quote", "available_at", at(15)),
                           ("quote", "observed", False), (None, "reference_at", at(10)),
                           (None, "reference_available_at", at(11))]:
            bad = copy.deepcopy(self.signal)
            (bad[path] if path else bad)[k] = v
            with self.subTest(k=k), self.assertRaises(ValueError):
                replay(dict(self.j, events=[self.ready, bad]))

    def test_eligibility_and_missing_or_stale_inputs(self):
        for change, status in [
                (dict(eligibility_at=at(15)), "LISTING_OR_ELIGIBILITY"),
                (dict(listed_at=at(11)), "LISTING_OR_ELIGIBILITY"),
                (dict(eligible_until=at(314)), "STALE_OR_TOO_LATE"),
                (dict(eligible=False), "INCOMPLETE_OR_INELIGIBLE"),
                (dict(score=None), "INCOMPLETE_OR_INELIGIBLE"),
                (dict(score=dict(self.signal["score"], positive=.03, negative=.83)), "BELOW_THRESHOLD"),
                (dict(quote=dict(self.signal["quote"], bid_cents=2400)), "WIDE_SPREAD"),
                (dict(quote=dict(self.signal["quote"], security_id="other")), "INVALID_MARKET"),
                (dict(reference_cents=2200), "ALREADY_MOVED"),
                (dict(at=at(17)), "INVALID_MARKET")]:
            r = replay(dict(self.j, events=[self.ready, dict(self.signal, **change)]))
            self.assertEqual((r["log"][-1]["status"], r["reserved_cents"]), (status, 0))

    def test_serial_reservation_exhaustion(self):
        self.p["budget_cents"] = 20000
        s = copy.deepcopy(self.signal)
        s["event_key"] = "another"
        s["symbol"] = s["quote"]["symbol"] = "YQZ"
        s["security_id"] = s["quote"]["security_id"] = "another"
        s["article"]["article_id"] = "900000002"
        r = replay(dict(self.j, events=self.events[:2]+[s]))
        self.assertEqual((r["reserved_cents"], r["remaining_cents"]), (20000, 0))
        self.assertEqual(r["log"][-1]["quantity_milli"], 2000)
        self.p["budget_cents"] = 15001
        self.assertEqual(replay(dict(self.j, events=self.events[:2]+[s]))["log"][-1]["status"],
                         "NO_CAPACITY")

    def test_fraction_rounding_and_budget(self):
        self.p.update(increment_milli=1, order_cents=100)
        self.signal["quote"].update(ask_cents=2501)
        r = self.run_to(2)
        self.assertEqual((r["log"][-1]["quantity_milli"], r["reserved_cents"]), (39, 98))

    def test_declined_or_mismatched_response_cannot_buy(self):
        self.reply["type"] = "decline"
        self.assertEqual(replay(self.j)["remaining_cents"], 45000)
        self.reply["type"] = "approve"
        self.p["task"] = "different"
        self.assertEqual(self.run_to(4)["spent_cents"], 0)

    def test_expiry_and_no_retroactive_fill(self):
        self.reply["at"] = at(34)
        self.assertEqual(self.run_to(3)["remaining_cents"], 45000)
        self.reply["at"] = at(19)
        self.entry["quote"]["at"] = at(19)
        self.assertEqual(self.run_to(4)["log"][-1]["status"], "PRE_APPROVAL_QUOTE")
        self.entry["quote"].update(at=at(20), ask_cents=2501)
        self.assertEqual(self.run_to(4)["log"][-1]["status"], "NO_FILL")

    def test_exit_insufficient_size_and_no_false_profit(self):
        self.exit["quote"]["bid_milli"] = 3999
        r = replay(self.j)
        self.assertEqual((len(r["overdue"]), r["realized_pnl_cents"]), (1, 0))
        self.assertTrue(r["open_positions"])
        self.events.insert(4, dict(type="gap", at=at(30)))
        self.exit["quote"]["bid_milli"] = 4000
        self.assertEqual(replay(self.j)["realized_pnl_cents"], 128)

    def test_approval_expired_before_fill(self):
        self.entry["at"] = self.entry["quote"]["at"] = self.entry["quote"]["available_at"] = at(34)
        self.assertEqual(replay(self.j)["spent_cents"], 0)

    def test_reject_reordered_events(self):
        with self.assertRaises(ValueError):
            replay(dict(self.j, events=[self.ready, self.signal, self.ready]))


if __name__ == "__main__":
    unittest.main()
