"""Public regression cases for definition identity, scoped coverage and trial links."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import strategy_catalog as catalog
from experiment_registry import Registry


def fixture():
    return json.loads((ROOT / "examples/strategy-catalog-coverage-fictional.json").read_bytes())


class StrategyCatalogTests(unittest.TestCase):
    def test_generic_methods_and_reserved_drafts(self):
        index = catalog.read_catalog()
        for key in ["insider-net-breadth", "news-headline-sentiment", "news-excerpt-sentiment",
                    "news-fulltext-sentiment", "asset-growth", "close-high-252", "vqm-fundamental",
                    "low-expected-shortfall", "follow-events", "benchmark-aware-active", "equal-weight"]:
            self.assertEqual(index[key, "1.0.0"]["status"], "implemented")
        self.assertEqual(index["filing-quality-component", "1.0.0"]["kind"], "component")
        self.assertEqual(index["earnings-surprise", "1.0.0"]["status"], "draft")

    def test_check_history_includes_inherited_contract_and_profiles(self):
        before = json.loads(catalog.PROFILE.read_bytes())
        after = deepcopy(before)
        after["data_contracts"]["price"]["missing"] = "Fill gaps"
        with self.assertRaisesRegex(ValueError, "CHANGED_OR_REMOVED_VERSION"):
            catalog.history(before, after)
        after = deepcopy(before)
        new = dict(after["definitions"][0], strategy_version="2.0.0", rule="Versioned alternative")
        after["definitions"].append(new)
        self.assertEqual(catalog.history(before, after)["added_versions"], 1)
        one = next(r for r in after["definitions"] if r["strategy_id"] == "vqm-fundamental")
        one["entrypoint"]["resources"]["profiles/vqm-fundamental-v1.json"] = "0"*64
        with self.assertRaisesRegex(ValueError, "VERSIONED_PROFILE_CHANGED"):
            catalog.verify_resources(one)

    def test_coverage_denominators_and_funnel(self):
        query = fixture()
        first = catalog.assess(query)
        row = first["sessions"][0]
        self.assertEqual(first["comparison_scope"], "PRESELECTED_SUBSET_ONLY")
        self.assertEqual((row["members"], row["known_eligible"], row["ranked_within"], row["executable_observed"]),
                         (3, 2, 1, 1))
        self.assertEqual(row["fraction_of_declared_members"], 1/3)
        self.assertEqual(row["fraction_of_known_eligible"], .5)
        query["sessions"][0]["observations"][1]["state"] = "rule_excluded"
        gated = catalog.assess(query)
        self.assertEqual(gated["status"], "COMPLETE")
        self.assertEqual(gated["sessions"][0]["fraction_of_known_eligible"], 1)
        self.assertEqual(gated["comparison_scope"], "PRESELECTED_SUBSET_ONLY")
        self.assertEqual(gated["registration_binding"], first["registration_binding"])
        self.assertNotEqual(gated["assessment_sha256"], first["assessment_sha256"])

    def test_unobserved_missing_and_blocked(self):
        query = fixture()
        query["sessions"][0]["observations"] = []
        empty = catalog.assess(query)
        self.assertEqual(empty["status"], "UNASSESSED")
        self.assertEqual(empty["sessions"][0]["attempted"], 0)
        self.assertIsNone(empty["sessions"][0]["fraction_of_known_eligible"])
        query["sessions"][0]["observations"] = [{"id": "EXAMPLE-A", "state":"unavailable","reason":"Missing feed"}]
        blocked = catalog.assess(query)
        self.assertEqual(blocked["status"], "BLOCKED")
        self.assertEqual(blocked["sessions"][0]["eligibility_unknown"], 2)
        self.assertFalse(blocked["performance_evaluated"])
        query["strategy_id"] = "earnings-surprise"
        self.assertEqual(catalog.assess(query)["status"], "BLOCKED")
        query["sessions"][0]["observations"][0]["state"] = "scored"
        with self.assertRaisesRegex(ValueError, "RANKS_REQUIRE"):
            catalog.assess(query)

    def test_cutoff_duplicates_and_late_vintages(self):
        query = fixture()
        query["data_vintages"][0]["available_at"] = "2025-01-01T00:00:00Z"
        q = catalog.assess(query)
        self.assertTrue(q["contains_retrospective_inputs"])
        self.assertEqual(q["sessions"][0]["later_declared_vintages"], ["fictional-prices"])
        query["sessions"].append(deepcopy(query["sessions"][0]))
        with self.assertRaisesRegex(ValueError, "ORDERED_UNIQUE"):
            catalog.assess(query)
        query = fixture()
        query["sessions"][0]["observations"][0]["id"] = "EXAMPLE-C"
        with self.assertRaisesRegex(ValueError, "DUPLICATE_OBSERVATION"):
            catalog.assess(query)

    def test_link_replays_retained_result_and_preregistered_population(self):
        query = fixture()
        measured = catalog.assess(query)
        prereg = deepcopy(query)
        prereg["sessions"][0]["observations"] = []
        plan = catalog.assess(prereg)
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            reg = Registry(home)
            prompt = home / "prompt.txt"
            prompt.write_text("Fictional conditional comparison", encoding="utf-8")
            spec = json.loads((ROOT/"examples/experiment-attempt.json").read_bytes())
            spec["prompt_sha256"] = hashlib.sha256(prompt.read_bytes()).hexdigest()
            spec["train_end"] = "2024-12-28T00:00:00Z"
            spec["evaluation_start"] = query["sessions"][0]["decision_at"]
            spec["universe_sha256"] = plan["universe_sha256"]
            spec["selection"] = {"catalog": plan["registration_binding"],
                                 "portfolio_contract": {field: "Fixture convention for " + field for field in catalog.PORTFOLIO}}
            spec["data_vintages"] = plan["data_vintages"]
            reg.register(spec, prompt)
            later = dict(spec,attempt_id="outside-window", evaluation_start="2025-01-02T00:00:00Z")
            reg.register(later, prompt)
            with self.assertRaisesRegex(ValueError, "DECISION_OUTSIDE_EVALUATION"):
                catalog.link_run({"attempt_id":"outside-window", "assessment":query}, home)
            request = {"attempt_id": spec["attempt_id"], "assessment": query}
            self.assertEqual(catalog.link_run(request, home)["attempt_status"], "open")
            result = home / "result.json"
            result.write_text(json.dumps({"catalog_assessment_sha256": measured["assessment_sha256"]}))
            reg.record_result(spec["attempt_id"], "complete", result, prompt, prompt)
            linked = catalog.link_run(request, home)
            self.assertEqual(linked["coverage"]["status"], "PARTIAL")
            self.assertEqual(linked["attempt_status"], "complete")
            self.assertFalse(linked["performance_independently_replayed"])
            query["sessions"][0]["observations"][0]["state"] = "scored"
            with self.assertRaisesRegex(ValueError, "RETAINED_RESULT_ASSESSMENT_MISMATCH"):
                catalog.link_run(request, home)
            query["sessions"][0]["members"].append("ANOTHER")
            with self.assertRaisesRegex(ValueError, "UNIVERSE_MISMATCH"):
                catalog.link_run(request, home)

    def test_schema_prevents_performance_fields_in_definitions(self):
        d = json.loads(catalog.PROFILE.read_bytes())
        d["definitions"][0]["return"] = 2.3
        with self.assertRaisesRegex(ValueError, "DEFINITION_FIELDS"):
            catalog.definition_index(d)
        q = fixture()
        q["sessions"][0]["observations"][0]["net_return"] = 0
        with self.assertRaisesRegex(ValueError, "OBSERVATION_FIELDS"):
            catalog.assess(q)

    def test_dynamic_roster_preregistration_and_membership_vintage(self):
        q = fixture()
        q["universe_policy"] = {"id":"monthly-roster", "version":"1", "sha256":"c"*64}
        q["sessions"][0]["membership_evidence"] = {"available_at":"2025-01-20T00:00:00Z", "sha256":"d"*64}
        later = catalog.assess(q)
        self.assertTrue(later["contains_retrospective_inputs"])
        self.assertEqual(later["universe_sha256"], "c"*64)
        session = q["sessions"][0]
        session.update(members=[], observations=[], membership_evidence=None)
        plan = catalog.assess(q)
        self.assertEqual(plan["status"], "UNASSESSED")
        self.assertEqual(later["registration_binding"], plan["registration_binding"])
        self.assertNotEqual(later["dated_membership_sha256"], plan["dated_membership_sha256"])

    def test_import_workflows_compare_cutoffs_rosters_and_zeroes(self):
        q = fixture()
        q["sessions"][0]["observations"] = [q["sessions"][0]["observations"][-1]]
        when = q["sessions"][0]["decision_at"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "workflow.json"
            def run(document, scope):
                path.write_bytes(json.dumps(document).encode())
                plan = {"assessment":q, "sources":[{"sha256":hashlib.sha256(path.read_bytes()).hexdigest(), "scope":scope}]}
                return catalog.import_workflow(plan, [path])
            q["strategy_id"] = "insider-net-breadth"
            scope = {"universe_id":"fictional", "timing_basis":"reported_filing_day"}
            report = dict(scope, strategy_id=q["strategy_id"], strategy_version="1.0.0", as_of=when,
                          coverage=[{"symbol":"EXAMPLE-A","score":0,"issues":[],"status":"no_filings"},
                                    {"symbol":"EXAMPLE-B","score":None,"issues":["issuer_identity_unresolved"],"status":"partial"}],
                          rankings=[{"symbol":"EXAMPLE-A","score":0}])
            result = run(report, scope)["assessment"]
            self.assertTrue(result["contains_retrospective_inputs"])
            x = result["sessions"][0]
            self.assertEqual((x["members"],x["ranked_within"],x["eligibility_unknown"],x["executable_observed"]), (3,1,1,0))
            with self.assertRaisesRegex(ValueError, "WORKFLOW_SCOPE_MISMATCH"):
                run(report, dict(scope,universe_id="other"))
            with self.assertRaisesRegex(ValueError, "WORKFLOW_CUTOFF_MISMATCH"):
                run(dict(report,as_of="2024-12-30T21:00:00Z"), scope)
            q["strategy_id"] = "news-headline-sentiment"
            scope = {"coverage_scope":"configured sources and observed items only", "input_sha256":"c"*64}
            member = {"id":"EXAMPLE-A","score":0.0,"distinct_events":1,"coverage":{"truncated_source":1}}
            block = {"cutoff":when, "unknown_membership_ids":["EXAMPLE-B"], "members":[member], "rankings":[member]}
            report = dict(scope,strategy_id=q["strategy_id"],strategy_version="1.0.0",results=[block])
            result = run(report,scope)
            self.assertIn("truncated_source", result["assessment"]["sessions"][0]["rows"][0]["reason"])
            self.assertEqual(result["assessment"]["sessions"][0]["rows"][1]["state"], "eligibility_unknown")
            self.assertEqual(result["assessment"]["sessions"][0]["state_counts"]["preselected_out"], 1)
            block["unknown_membership_ids"] = []
            with self.assertRaisesRegex(ValueError, "WORKFLOW_MEMBER_MISMATCH"):
                run(report,scope)


if __name__ == "__main__":
    unittest.main()
