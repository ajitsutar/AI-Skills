"""Independent fictional share classes and ordered reserve checks."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import allocation_check as audit
import strategy_catalog as catalog


class AllocationChecks(unittest.TestCase):
    def setUp(self):
        self.example = ROOT / "examples/allocation-check.json"
        self.doc = json.loads(self.example.read_bytes())

    def test_cli_exposure_and_reserve(self):
        raw = subprocess.check_output([sys.executable, "-B", str(ROOT / "scripts/allocation_check.py"),
                                       str(self.example)])
        out = json.loads(raw)
        self.assertFalse(out["execution_authorized"])
        self.assertEqual(out["status"], "REVIEW")
        self.assertEqual(out["current"]["over_limit"], ["CO1"])
        self.assertEqual(out["current"]["largest"]["weight"], .65)
        self.assertEqual(out["proposed"]["largest"]["weight"], .5)
        selected = out["slot_diagnostics"][1]
        self.assertEqual((selected["rank"], selected["symbol"]), (3, "EXD"))
        self.assertEqual([x["reason"] for x in selected["skipped"]], ["issuer_already_used", "stopped"])

    def test_aggregate_across_classes_and_empty_current(self):
        self.doc.update(holdings=[], issuer_policy="combine")
        out = audit.evaluate(self.doc)
        self.assertEqual(out["overlapping_issuers"], ["CO1"])
        self.assertEqual(out["proposed"]["over_limit"], ["CO1"])
        self.assertEqual(out["proposed"]["by_issuer"]["CO1"]["weight"], 1)
        self.assertIsNone(out["current"])

    def test_empty_or_exhausted_blocks_full_allocation(self):
        for n in (2, 0):
            self.doc["slots"][1]["ranked"] = self.doc["slots"][1]["ranked"][:n]
            out = audit.evaluate(self.doc)
            self.assertEqual(out["status"], "UNRESOLVED")
            self.assertIsNone(out["proposed"])
            self.assertEqual(out["unresolved"][0]["reason"], "RESERVES_EXHAUSTED")

    def test_issuer_stop_applies_to_other_class(self):
        self.doc["roster"][1]["state"] = "stopped"
        out = audit.evaluate(self.doc)
        self.assertIsNone(out["proposed"])
        self.assertEqual(out["unresolved"][0]["skipped"][0]["reason"], "stopped")
        self.assertEqual(len(out["holding_flags"]), 2)

    def test_reentry_unverified_or_ticker_reused(self):
        for issuer in ("CO4", "CO1"):
            self.doc["roster"][0].update(issuer_id=issuer, state="eligible" if issuer == "CO4" else "unknown")
            out = audit.evaluate(self.doc)
            self.assertIsNone(out["current"])
            self.assertIsNone(out["proposed"])
            self.assertEqual(out["unresolved"][0]["reason"], "UNVERIFIED_CANDIDATE")

    def test_limit_exact_and_nonuniform_units(self):
        self.doc.update(holdings=[], limit_bps=6000)
        self.doc["slots"][0]["units"] = 3
        self.doc["slots"][1]["units"] = 2
        self.assertEqual(audit.evaluate(self.doc)["status"], "RESEARCH_ONLY")
        self.doc["limit_bps"] = 5999
        self.assertEqual(audit.evaluate(self.doc)["status"], "REVIEW")

    def test_invalid_inputs(self):
        for obj, field, value in [(self.doc["slots"][0], "units", True),
                                  (self.doc["slots"][0], "ranked_at", "2024-07-01T20:00:01Z"),
                                  (self.doc["slots"][1], "slot_id", "FIRST"),
                                  (self.doc["holdings"][0], "lot_id", "TWO"),
                                  (self.doc["holdings"][1], "marked_at", "2024-06-28T20:00:00Z"),
                                  (self.doc, "roster_at", "2024-06-28T20:00:00Z"),
                                  (self.doc["roster"][1], "symbol", "EXA")]:
            prev = obj[field]
            obj[field] = value
            with self.assertRaises(ValueError):
                audit.evaluate(self.doc)
            obj[field] = prev

    def test_experimental_catalog(self):
        definitions = catalog.read_catalog()
        for name in ("filing-reaction", "peer-leadership", "market-regime"):
            entry = definitions[name, "1.0.0"]
            self.assertEqual(entry["status"], "implemented")
            self.assertEqual(entry["entrypoint"]["script"], "scripts/stock_experiments.py")
            catalog.verify_resources(entry)
