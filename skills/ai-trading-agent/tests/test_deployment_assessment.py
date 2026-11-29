"""Deployment assessment distinguishes local execution from deployment-specific evidence."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from deployment_assessment import inventory, sample


class DeploymentAssessmentTests(unittest.TestCase):
    def test_inventory_covers_handoff_and_external_evidence_without_exercising_anything(self):
        with patch("deployment_assessment.subprocess.run") as execute:
            result = inventory(ROOT)
        execute.assert_not_called()
        rows = {r["capability"]: r for r in result["sampled_capabilities"]}
        self.assertEqual(set(rows), {"research", "paper_replay", "account_handoff"})
        handoff = rows["account_handoff"]
        self.assertEqual(handoff["files"]["implementation"], "scripts/execution_handoff.py")
        self.assertTrue(all(handoff["files_present"].values()))
        self.assertTrue(all(r["execution"]["status"] == "NOT_RUN" for r in rows.values()))
        topics = {v["topic"]: v for v in result["external_prerequisites"]}
        self.assertEqual(set(topics), {"data_rights", "data_coverage", "host_and_account_coverage", "operational_ownership"})
        for item in topics.values():
            self.assertEqual(item["status"], "NOT_ASSESSED")
            self.assertTrue(item["evidence_needed"] and item["role_to_confirm"])

    def test_discovery_zero_skip_error_and_mismatched_method_remain_unverified(self):
        row = inventory(ROOT)["sampled_capabilities"][-1]
        for output, code in [
            ("Ran 0 tests in 0.0s\nOK\n", 0),
            (row["test_method"]+" (fake.Test) ... skipped 'unavailable'\nRan 1 test in 0.0s\nOK (skipped=1)\n", 0),
            ("test_unrelated (fake.Test) ... ok\nRan 1 test in 0.0s\nOK\n", 0),
            ("failure\n", 1),
        ]:
            with self.subTest(output=output), patch("deployment_assessment.subprocess.run",
                    return_value=subprocess.CompletedProcess([], code, b"", output.encode())):
                result = sample(ROOT, row)
                self.assertEqual(result["status"], "NOT_VERIFIED")
                self.assertEqual(result["exit_code"], code)
                self.assertEqual(result["stderr"], output)

    def test_missing_implementation_and_unavailable_interpreter(self):
        row = inventory(ROOT)["sampled_capabilities"][-1]
        with patch("deployment_assessment.subprocess.run", side_effect=OSError("fixture error")):
            self.assertEqual(sample(ROOT, row)["status"], "UNAVAILABLE")
        row["files_present"]["implementation"] = False
        with patch("deployment_assessment.subprocess.run") as execute:
            self.assertEqual(sample(ROOT, row)["status"], "MISSING_LOCAL_FILE")
            execute.assert_not_called()

    def test_offline_assessment_cli_exercises_three_named_samples(self):
        run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/research_preflight.py"), "--assess-deployment"],
                             capture_output=True, text=True, timeout=240)
        result = json.loads(run.stdout)
        rows = result["deployment_assessment"]["sampled_capabilities"]
        self.assertEqual(len(rows), 3)
        # Some supported hosts lack optional imports used by research. An
        # observed partial result must identify each failure and return nonzero.
        statuses = [r["execution"]["status"] for r in rows]
        self.assertEqual(run.returncode, 0 if all(s == "PASSED_LOCAL_SAMPLE" for s in statuses) else 2)
        for row in rows:
            evidence = row["execution"]
            self.assertIn(evidence["status"], {"PASSED_LOCAL_SAMPLE", "NOT_VERIFIED", "UNAVAILABLE"})
            self.assertIn(row["test_method"], evidence["argv"])
            if evidence["status"] == "PASSED_LOCAL_SAMPLE":
                self.assertEqual(evidence["tests_run"], 1)
                self.assertEqual(evidence["exit_code"], 0)
            elif evidence["status"] == "NOT_VERIFIED":
                self.assertTrue(evidence["stderr"] or evidence["stdout"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["deployment_assessment"]["investment_effectiveness"]["status"],
                         "UNESTABLISHED_BY_SOFTWARE_CHECKS")


if __name__ == "__main__":
    unittest.main()
