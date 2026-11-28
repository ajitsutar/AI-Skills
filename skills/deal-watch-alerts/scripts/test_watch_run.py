import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from watch_run import select, settings


SCRIPTS = Path(__file__).resolve().parent
ITEM = {"id": "speaker", "threshold": {"amount": 40, "currency": "USD"}}


def broad(i, score):
    return {"verified": True, "offer": {"deal_kind": "frontpage", "title": f"Offer {i}",
            "store": "Demo", "final_url": f"https://demo.example/p/{i}", "currency": "USD",
            "price": 37}, "signals": {"discount": score}}


def target(item_id="speaker", price=40):
    return {"verified": True, "offer": {"item_id": item_id, "store": "Demo", "seller": "Maker",
            "product_url": "https://demo.example/s", "price": price, "currency": "USD"}}


class SelectionTests(unittest.TestCase):
    def test_no_items_default_top_five_stable_ties(self):
        policy = settings({"mode": "hottest"})
        self.assertEqual(policy["items"], [])
        rows = [broad(i, score) for i, score in enumerate([10, 10, 20, 80, 70, 30, 0])]
        ranked = select(policy, rows, True)
        self.assertEqual([r["index"] for r in ranked["selected"]], [3, 4, 5, 2, 0])
        self.assertEqual(ranked["over_cap"], [1])
        self.assertEqual(ranked["rejected"], [{"index": 6, "reason": "missing_positive_hotness"}])
        self.assertEqual(len(select(policy, rows, False)["selected"]), 6)
        self.assertEqual(select(policy, [], True)["selected"], [])

    def test_targeted_legacy_and_mixed_modes(self):
        legacy = {"items": [ITEM], "notifications": {"email": {"enabled": False}},
                  "memory": {"file": "original.json"}, "source_scope": "only_listed",
                  "sources": [{"name": "feed", "urls": [], "search_queries": ["speaker"]},
                              {"name": "off", "enabled": False}]}
        before = json.dumps(legacy)
        policy = settings(legacy)
        self.assertEqual((policy["mode"], policy["max_items"]), ("targeted", None))
        self.assertEqual(policy["sources"], legacy["sources"][:1])
        self.assertEqual(policy["disabled_sources"], legacy["sources"][1:])
        self.assertEqual(policy["source_scope"], "only_listed")
        result = select(policy, [target(), broad(1, 90), target(price=41)], True)
        self.assertEqual([r["offer"] for r in result["selected"]], [target()["offer"]])
        self.assertEqual([r["reason"] for r in result["rejected"]], ["wrong_deal_kind", "threshold_miss"])
        self.assertEqual(json.dumps(legacy), before)
        cfg = {**legacy, "mode": "hottest", "max_items": 1, "hotness": ["discount"]}
        rows = [broad(1, 80), target(), broad(2, 60), target("typo"), target(price=41),
                {**broad(3, 0), "signals": {"popularity": 100}}, target(price=39)]
        result = select(settings(cfg), rows, True)
        self.assertEqual([r["index"] for r in result["targets"]], [1, 6])
        self.assertEqual([r["index"] for r in result["selected"]], [0])
        self.assertEqual(result["over_cap"], [2])
        self.assertEqual([r["reason"] for r in result["rejected"]],
                         ["unknown_target", "threshold_miss", "missing_positive_hotness"])
        strict = settings({"items": [{**ITEM, "threshold": {**ITEM["threshold"], "comparator": "<"}}]})
        self.assertEqual(select(strict, [target()], True)["rejected"][0]["reason"], "threshold_miss")

    def test_all_exclusions_apply_to_both_kinds_and_unknowns(self):
        policy = settings({"mode": "hottest", "items": [ITEM], "exclusions": {
            "brand": ["Maker B"], "product": ["mini amp"], "category": ["gift card"]}})
        base = {"brand": "Maker Blue", "product": "Mini amplifier", "category": "audio"}
        rows = [{**broad(1, 10), **base}, {**target(), **base, "brand": ["OEM", " MAKER-B "]},
                {**broad(2, 20), **base, "category": ["gift CARD", "bundle"]},
                {**target(), **base, "product": "mini amp plus"}, {**target(), **base, "brand": []}]
        result = select(policy, rows, True)
        self.assertEqual(len(result["selected"]), 1)
        self.assertEqual([r["reason"] for r in result["rejected"]],
                         ["excluded_brand", "excluded_category", "excluded_product", "unknown_brand"])

    def test_validation_bounds(self):
        self.assertEqual(settings({"mode": "hottest", "max_items": 101})["max_items"], 101)
        for cfg in [{}, {"mode": "typo"}, *({"mode": "hottest", **override} for override in [
                {"max_items": 0}, {"max_items": True}, {"max_items": 2.5}, {"max_items": -1},
                {"hotness": []}, {"hotness": ["votes"]}, {"hotness": ["discount"] * 2},
                {"sources": ["store"]}, {"sources": [{"name": "shop", "enabled": "false"}]},
                {"exclusions": {"brands": []}}, {"exclusions": {"brand": "maker"}},
                {"amendments": [{"date": "2026-02-29", "change": "invalid date"}]},
                {"watch_name": "watch", "expires_at": "20260101"}, {"empty_run_report": "never"}])]:
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                settings(cfg)
        policy = settings({"mode": "hottest"})
        rows = [broad(1, x) for x in (-1, 101, True, "50", 100)]
        rows.append({**broad(2, 80), "verified": "true"})
        self.assertEqual([r["index"] for r in select(policy, rows, True)["selected"]], [4])

    def test_broad_identity_requires_real_memory_fields(self):
        policy = settings({"mode": "hottest"})
        rows = [broad(i, 80) for i in range(4)]
        rows[0]["offer"]["product_url"] = rows[0]["offer"].pop("final_url")
        rows[1]["offer"]["final_url"] = "not-a-url"
        rows[2]["offer"]["currency"] = "?"
        rows[3]["offer"]["item_id"] = "unknown"
        result = select(policy, rows, True)
        self.assertFalse(result["selected"])
        self.assertEqual([r["reason"] for r in result["rejected"]],
                         ["incomplete_offer"] * 3 + ["wrong_deal_kind"])


class CliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.root / "config.json"
        self.cfg.write_text(json.dumps({"watch_name": "sale", "mode": "hottest",
                            "expires_at": "2030-01-31", "empty_run_report": "silent"}), encoding="utf8")
        self.state = self.root / "receipt.json"
        self.candidates = self.root / "offers.json"
        self.candidates.write_text(json.dumps([broad(1, 80)]), encoding="utf8")

    def invoke(self, script, *args, ok=True):
        proc = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *map(str, args)],
                              cwd=self.root, capture_output=True, text=True)
        if not ok:
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def watch(self, command, day, *args, ok=True):
        return self.invoke("watch_run.py", command, "--config", self.cfg, "--today", day,
                           "--state", self.state, *args, ok=ok)

    def test_final_scan_then_one_receipt_and_no_replay(self):
        self.assertEqual(self.watch("plan", "2030-01-30")["empty_run_report"], "silent")
        self.watch("finalize", "2030-01-30", "--report-confirmed", ok=False)
        self.assertFalse(self.state.exists())
        for day in ("2030-01-31", "2030-02-03"):
            self.assertEqual(self.watch("plan", day)["status"], "final_due")
            for cmd in ("rank", "filter"):
                result = self.watch(cmd, day, "--candidates", self.candidates)
                self.assertEqual(result["status"], "final_due")
                self.assertEqual(result["empty_run_report"], "brief")
                self.assertEqual(result["selected"][0]["offer"], broad(1, 80)["offer"])
        self.watch("finalize", "2030-01-31", ok=False)
        self.assertFalse(self.state.exists())
        first = self.watch("finalize", "2030-01-31", "--report-confirmed")
        self.assertTrue(first["finalized_now"])
        saved = self.state.read_bytes()
        for day in ("2030-01-31", "2030-02-03"):
            self.assertFalse(self.watch("finalize", day, "--report-confirmed")["finalized_now"])
            self.assertEqual(self.watch("plan", day)["status"], "finalized")
            self.assertNotIn("selected", self.watch("rank", day, "--candidates", "absent.json"))
        self.assertEqual(self.state.read_bytes(), saved)

    def test_fail_closed_corrupt_or_other_watch_receipt(self):
        for content in ("{", json.dumps({"status": "finalized", "watch_name": "another",
                          "expires_at": "2030-01-31", "finalized_on": "2030-02-01"})):
            self.state.write_text(content, encoding="utf8")
            self.watch("finalize", "2030-02-01", "--report-confirmed", ok=False)
            self.assertEqual(self.state.read_text(encoding="utf8"), content)

    def test_late_empty_final_run_must_report(self):
        self.candidates.write_text("[]", encoding="utf8")
        result = self.watch("rank", "2030-02-07", "--candidates", self.candidates)
        self.assertEqual((result["status"], result["selected"], result["empty_run_report"]),
                         ("final_due", [], "brief"))
        self.watch("finalize", "2030-02-07", "--report-confirmed")
        self.assertEqual(json.loads(self.state.read_text(encoding="utf8")),
                         {"status": "finalized", "watch_name": "sale", "expires_at": "2030-01-31",
                          "finalized_on": "2030-02-07"})

    def test_frontpage_unchanged_to_memory_cli(self):
        result = self.watch("rank", "2030-01-30", "--candidates", self.candidates)
        offer = result["selected"][0]["offer"]
        self.assertEqual(offer, broad(1, 80)["offer"])
        args = ("--deal", json.dumps(offer), "--config", self.cfg, "--memory", self.root / "memory.json")
        claim = self.invoke("deal_memory.py", "claim", *args)
        self.invoke("deal_memory.py", "commit", "--claim-id", claim["claim_id"], *args)
        self.assertTrue(self.invoke("deal_memory.py", "check", *args)["duplicate"])
        self.assertFalse(self.state.exists())

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "optional PyYAML not installed")
    def test_yaml_quoted_and_unquoted_dates(self):
        self.cfg = self.root / "watch.yaml"
        for quote in ("", '"'):
            self.cfg.write_text("watch_name: sale\nmode: hottest\n"
                                f"expires_at: {quote}2030-01-31{quote}\namendments:\n"
                                f"  - date: {quote}2030-01-02{quote}\n    change: Update\n",
                                encoding="utf8")
            plan = self.watch("plan", "2030-01-31")
            self.assertEqual(plan["expires_at"], "2030-01-31")
            self.assertEqual(plan["amendments"], [{"date": "2030-01-02", "change": "Update"}])


if __name__ == "__main__":
    unittest.main()
