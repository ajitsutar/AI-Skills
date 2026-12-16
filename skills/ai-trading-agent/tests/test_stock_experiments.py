"""Adversarial snapshots for the three experimental stock rankings."""
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stock_experiments as experiments
from research_calendar import archived_sessions


def sessions(end):
    return archived_sessions("2023-01-01", end, "XNYS", None)[-253:]


def inputs(strategy="market-regime", count=3, end="2024-12-31"):
    def curve(i):
        return [100 + i * j * .01 + .2 * (j % (i + 3)) for j in range(253)]
    stocks = [dict(symbol=f"S{i:02}", issuer_id=f"C{i}", prices=curve(i)) for i in range(1, count + 1)]
    if strategy == "filing-reaction":
        for s in stocks:
            s["filings"] = []
    return dict(strategy=strategy, sessions=[r["date"] for r in sessions(end)],
                as_of=end, source="Fictional USD total return panel", top_k=2,
                benchmarks={"SPY": curve(20), "VUG": curve(21)}, stocks=stocks)


def filing(accession, **updates):
    fields = dict(form="10-Q", accession=accession, filed_on="2024-12-27",
                  accepted_at="2024-12-27T16:30:00-05:00",
                  known_at="2024-12-27T21:45:00Z", concurrent_events=[])
    fields.update(updates)
    return fields


def neutral_filing():
    doc = inputs("filing-reaction")
    doc["benchmarks"] = {"SPY": [100] * 253, "VUG": [200] * 253}
    for i, s in enumerate(doc["stocks"]):
        s["prices"] = [100] * 253
        s["filings"] = [filing(str(i))]
    return doc


class FilingReactionTests(unittest.TestCase):
    def test_aligned_event_window_and_cautions(self):
        doc = neutral_filing()
        doc["stocks"][0]["filings"][0]["concurrent_events"] = ["Other material event"]
        doc["stocks"][1]["filings"][0]["concurrent_events"] = None
        doc["stocks"][0]["prices"][-2] = 125
        doc["stocks"][1]["prices"][-2] = 115
        doc["stocks"][2]["prices"][-1] = 2000  # Outside the event window.
        doc["benchmarks"]["SPY"][-2] = 110
        doc["benchmarks"]["VUG"][-2] = 210
        result = experiments.evaluate(doc)
        lead, second, last = result["ranking"]
        self.assertEqual((lead["start"], lead["end"]), ("2024-12-26", "2024-12-30"))
        self.assertAlmostEqual(lead["score"], .175)
        self.assertAlmostEqual(second["score"], .075)
        self.assertAlmostEqual(last["score"], -.075)
        self.assertEqual(lead["age_days"], 4)
        self.assertEqual([r["event_check"] for r in result["ranking"]],
                         ["CONFOUNDED", "UNKNOWN", "NONE_REPORTED"])
        self.assertEqual(result["details"]["selected_event_review_needed"], ["S01", "S02"])
        self.assertEqual(result["details"]["latest_effective_date"], "2024-12-27")
        self.assertEqual([r["weight"] for r in result["basket"]], [.5, .5])

    def test_effective_date_local_acceptance_early_close_and_exclusions(self):
        doc = neutral_filing()
        latest = doc["stocks"][0]["filings"]
        latest[0] = filing("DAY", filed_on="2024-12-19", accepted_at="2024-12-24T01:00:00Z")
        latest.append(filing("LATE", known_at="2024-12-31T21:00:01Z"))
        latest.append(filing("FUTURE", filed_on="2025-01-02", accepted_at="2025-01-02T12:30:00Z",
                             known_at="2025-01-02T13:30:00Z"))
        r = experiments.evaluate(doc)
        observed = r["ranking"][0]
        self.assertEqual(observed["filing"]["accession"], "DAY")
        self.assertEqual(observed["effective_date"], "2024-12-23")
        self.assertEqual((observed["start"], observed["end"]), ("2024-12-20", "2024-12-24"))
        self.assertEqual(r["details"]["filings_outside_clock"], 2)
        doc = inputs("filing-reaction", end="2024-12-24")
        for i, s in enumerate(doc["stocks"]):
            s["filings"] = [filing(str(i), filed_on="2024-12-20",
                                   accepted_at="2024-12-20T14:00:00Z",
                                   known_at=f"2024-12-24T18:00:0{i}Z")]
        result = experiments.evaluate(doc)
        self.assertEqual(result["cutoff"], "2024-12-24T18:00:00+00:00")
        self.assertEqual([s["symbol"] for s in result["ranking"]], ["S01"])
        self.assertEqual(result["basket"], [])
        self.assertEqual(result["status"], "UNRESOLVED")

    def test_later_filed_date_delay_staleness_and_revision(self):
        doc = neutral_filing()
        doc["stocks"][0]["filings"].append(filing("A", form="10-Q/A",
                                                accepted_at="2024-12-27T21:40:00Z"))
        doc["stocks"][1]["filings"].append(filing("B"))
        doc["stocks"][2]["filings"][0]["filed_on"] = "2024-12-30"
        result = experiments.evaluate(doc)
        self.assertEqual(result["ranking"], [])
        self.assertEqual([r["reason"] for r in result["exclusions"]],
                         ["LATEST_IS_AMENDMENT", "AMBIGUOUS_LATEST_FILING", "NO_ELIGIBLE_FILING"])
        doc = neutral_filing()
        doc["max_age_days"] = 3
        self.assertEqual(experiments.evaluate(doc)["exclusions"][0]["reason"], "STALE_FILING")
        doc.update(max_age_days=4)
        self.assertEqual(len(experiments.evaluate(doc)["basket"]), 2)
        doc.update(delay_sessions=3)
        self.assertEqual(experiments.evaluate(doc)["details"]["filings_outside_clock"], 3)
        doc.update(delay_sessions=1)
        with self.assertRaises(ValueError):
            experiments.evaluate(doc)

    def test_impossible_clock_duplicate_accession_and_invalid_types(self):
        for fields in (dict(known_at="2024-12-27T16:00:00Z"), dict(known_at="2024-12-27"),
                       dict(accepted_at="2024-12-27T21:00:00-00:00"),
                       dict(form="8-K"), dict(accession="1"), dict(concurrent_events=False)):
            doc = neutral_filing()
            doc["stocks"][0]["filings"][0].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                experiments.evaluate(doc)


class StockPanelTests(unittest.TestCase):
    def test_peer_membership_ranks_and_synchronized_twins(self):
        doc = inputs("peer-leadership", 14)
        doc["stocks"][1]["prices"] = doc["stocks"][0]["prices"][:]
        doc["top_k"] = 14
        ranked = experiments.evaluate(doc)
        rows = {r["symbol"]: r for r in ranked["ranking"]}
        self.assertEqual(rows["S01"]["peers"][0], dict(symbol="S02", correlation=1.0))
        self.assertEqual(rows["S01"]["score"], rows["S02"]["score"])
        self.assertIn(dict(first="S01", second="S02", correlation=1.0),
                      ranked["details"]["crowded_pairs"])
        for symbol, r in rows.items():
            peers = [p["symbol"] for p in r["peers"]]
            self.assertNotIn(symbol, peers)
            self.assertEqual(len(set(peers)), 12)
            medium = sorted(rows[p]["return_63"] for p in peers)
            self.assertAlmostEqual(r["peer_return_63"], (medium[5] + medium[6]) / 2)
            self.assertAlmostEqual(r["lead_63"], r["return_63"] - r["peer_return_63"])
            def expected(k):
                return (1 + sum(t[k] < r[k] for t in rows.values())
                        + .5 * (sum(t[k] == r[k] for t in rows.values()) - 1)) / 14
            self.assertAlmostEqual(r["score"], sum(expected(k) for k in
                                   ["return_126", "peer_return_63", "lead_63"]) / 3)
        doc["stocks"].reverse()
        self.assertEqual(ranked["ranking"], experiments.evaluate(doc)["ranking"])

    def test_invalid_peer_sets(self):
        with self.assertRaisesRegex(ValueError, "TWELVE"):
            experiments.evaluate(inputs("peer-leadership", 12))
        doc = inputs("peer-leadership", 13)
        doc["stocks"][0]["prices"] = doc["benchmarks"]["SPY"][:]
        with self.assertRaisesRegex(ValueError, "RESIDUAL"):
            experiments.evaluate(doc)
        doc["benchmarks"]["SPY"] = [1] * 253
        with self.assertRaisesRegex(ValueError, "VARIANCE"):
            experiments.evaluate(doc)

    def test_peer_boundary_tie_and_incomplete_selection(self):
        doc = inputs("peer-leadership", 15)
        for s in doc["stocks"]:
            s["prices"] = doc["stocks"][0]["prices"][:]
        doc["stocks"].reverse()
        result = experiments.evaluate(doc)
        self.assertEqual([b["symbol"] for b in result["basket"]], ["S01", "S02"])
        self.assertEqual([p["symbol"] for p in result["ranking"][0]["peers"]],
                         [f"S{i:02}" for i in range(2, 14)])
        self.assertEqual(result["ranking"][0]["score"], 8 / 15)
        doc["top_k"] = 16
        result = experiments.evaluate(doc)
        self.assertEqual(result["status"], "UNRESOLVED")
        self.assertEqual(result["basket"], [])
        self.assertEqual(result["details"]["crowded_pairs"], [])

    def test_regime_switch_and_breadth(self):
        doc = inputs()
        spy = doc["benchmarks"]["SPY"] = [100 + j % 2 for j in range(253)]
        stocks = doc["stocks"]
        ordinary = experiments.evaluate(doc)
        self.assertEqual(ordinary["details"]["regime"], "normal")
        self.assertAlmostEqual(ordinary["ranking"][0]["score"],
                               max(s["prices"][-1] / s["prices"][-127] - 1 for s in stocks))
        for s in stocks[:2]:
            s["prices"][-1] = 20
        pressure = experiments.evaluate(doc)
        self.assertEqual(pressure["details"]["regime"], "stress")
        self.assertAlmostEqual(pressure["details"]["breadth"], 1 / 3)
        self.assertIn("beta_126", pressure["ranking"][0])
        spy[-12], spy[-11], spy[-1] = 85, 90, 93.6
        self.assertEqual(experiments.evaluate(doc)["details"]["regime"], "stress")
        spy[-1] = 94
        recovery = experiments.evaluate(doc)
        self.assertEqual(recovery["details"]["regime"], "recovery")
        self.assertIn("return_5", recovery["ranking"][0])
        self.assertNotIn("beta_126", recovery["ranking"][0])

    def test_calendar_validation_and_offline_boundary(self):
        doc = inputs()
        doc["calendar"] = dict(source="fictional export", closes=[r["close"] for r in sessions(doc["as_of"])])
        self.assertIn("bundled", experiments.evaluate(doc)["calendar"])
        partial_archive = {"start": "2000-01-01", "end": "2024-12-30"}
        with patch.object(experiments, "archived_grid", return_value=partial_archive), patch.object(
                experiments, "exchange_sessions", side_effect=ModuleNotFoundError(name="exchange_calendars")):
            self.assertIn("unverified", experiments.evaluate(doc)["calendar"])
            doc["calendar"]["closes"][3] = "2024-01-04T18:00:00Z"
            with self.assertRaisesRegex(ValueError, "MISMATCH"):
                experiments.evaluate(doc)
            doc.pop("calendar")
            with self.assertRaises(ModuleNotFoundError):
                experiments.evaluate(doc)

    def test_reject_invalid_observations_and_mixed_contracts(self):
        for update in (lambda d: d["stocks"][0]["prices"].pop(),
                       lambda d: d["stocks"][1].update(issuer_id="C1"),
                       lambda d: d["stocks"][1].update(symbol="S01"),
                       lambda d: d["stocks"][1].update(symbol="SPY"),
                       lambda d: d["sessions"].__setitem__(10, d["sessions"][9]),
                       lambda d: d["sessions"].__setitem__(0, "2023-12-28"),
                       lambda d: d["benchmarks"]["SPY"].__setitem__(5, float("inf")),
                       lambda d: d["stocks"][0]["prices"].__setitem__(3, False),
                       lambda d: d["stocks"][0]["prices"].__setitem__(3, None),
                       lambda d: d.update(top_k=True), lambda d: d.update(max_age_days=30),
                       lambda d: d.update(as_of="2025-01-02"), lambda d: d.update(source="")):
            d = inputs()
            update(d)
            with self.assertRaises(ValueError):
                experiments.evaluate(d)

    def test_cli_matches_nonmutating_api_and_rejects_duplicate_keys(self):
        doc = inputs()
        original = deepcopy(doc)
        expected = experiments.evaluate(doc)
        self.assertEqual(doc, original)
        self.assertFalse(expected["execution_authorized"])
        out = io.StringIO()
        with patch.object(sys, "argv", ["stock_experiments.py", "example.json"]), patch.object(
                Path, "read_bytes", return_value=json.dumps(doc).encode()), patch("sys.stdout", out):
            experiments.main()
        self.assertEqual(json.loads(out.getvalue()), expected)
        with patch.object(sys, "argv", ["stock_experiments.py", "example.json"]), patch.object(
                Path, "read_bytes", return_value=b'{"stocks":[],"stocks":[]}'), patch("sys.stderr", io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                experiments.main()
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
