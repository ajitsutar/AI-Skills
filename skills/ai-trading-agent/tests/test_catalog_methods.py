"""Test discovery, version separation and the packaged research examples."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import strategy_catalog as catalog

FAMILIES = {
    "company_factors": {"quality-value-blend", "growth", "gross-profitability"},
    "market_events": {"size", "dividend-yield", "earnings-surprise"},
    "risk_allocation": {"low-total-volatility", "low-beta", "minimum-variance"},
}


class CatalogMethodsTests(unittest.TestCase):
    def test_new_methods_preserve_draft_identity(self):
        index = catalog.read_catalog()
        current = catalog.current_definitions(index)
        for module, methods in FAMILIES.items():
            for sid in methods:
                with self.subTest(sid=sid):
                    old = catalog.select(index, sid, "1.0.0")
                    self.assertEqual(old["status"], "draft")
                    self.assertIsNone(old["entrypoint"])
                    with self.assertRaisesRegex(ValueError, "AMBIGUOUS"):
                        catalog.select(index, sid)
                    new = catalog.select(index, sid, "2.0.0")
                    self.assertEqual(new["status"], "implemented")
                    self.assertNotEqual(new["data_contract"], old["data_contract"])
                    self.assertEqual(new["entrypoint"]["script"], f"scripts/{module}.py")
                    self.assertEqual(new["entrypoint"]["operation"], "evaluate:" + sid)
                    self.assertEqual(new["kind"], old["kind"])
                    self.assertEqual(current[sid]["strategy_id"], sid)
                    catalog.verify_resources(new)

    def test_discovery_compares_versions_numerically(self):
        index = {}
        for version in ("2.10.0", "2.9.1", "1.0.0"):
            index["example", version] = {"strategy_version": version}
        self.assertEqual(catalog.current_definitions(index)["example"]["strategy_version"], "2.10.0")

    def test_list_and_coverage_use_requested_versions(self):
        cli = [sys.executable, "-B", str(ROOT / "scripts/strategy_catalog.py"), "list"]
        latest = json.loads(subprocess.check_output(cli + ["--current"]))
        self.assertEqual(len(latest), len({r["strategy_id"] for r in latest}))
        versions = json.loads(subprocess.check_output(cli))
        for r in latest:
            self.assertIn(r, versions)
        self.assertEqual(len(versions), len(catalog.read_catalog()))
        fixture = json.loads((ROOT / "examples/strategy-catalog-coverage-fictional.json").read_bytes())
        for sid in set.union(*FAMILIES.values()):
            query = deepcopy(fixture)
            query.update(strategy_id=sid, strategy_version="2.0.0")
            self.assertEqual(catalog.assess(query)["status"], "PARTIAL")
            query["strategy_version"] = "1.0.0"
            with self.assertRaisesRegex(ValueError, "RANKS_REQUIRE"):
                catalog.assess(query)

    def test_portable_examples(self):
        for module, methods in FAMILIES.items():
            with self.subTest(module=module):
                example = ROOT / "examples" / (module.replace("_", "-") + "-fictional.json")
                raw = example.read_bytes()
                cmd = [sys.executable, "-B", str(ROOT / "scripts" / (module + ".py")), str(example)]
                result = json.loads(subprocess.check_output(cmd))
                self.assertEqual(result["request_sha256"], sha256(raw).hexdigest())
                self.assertIn(result["strategy_id"], methods)
                self.assertEqual(result["strategy_id"], json.loads(raw)["strategy_id"])
                self.assertEqual(result["strategy_version"], "2.0.0")
                self.assertEqual(result["status"], "RESEARCH_ONLY")
                self.assertIs(result["execution_authorized"], False)


if __name__ == "__main__":
    unittest.main()
