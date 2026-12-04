import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import deployment_assessment as deployment
import test_institutional_acceptance as fixtures


class LocalAdoptionTests(unittest.TestCase):
    def test_runner_works_outside_install_and_refuses_empty_discovery(self):
        with tempfile.TemporaryDirectory() as neutral:
            for pattern, ok in (("test_deployment_assessment.py", True), ("no_tests_match_this.py", False)):
                run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/run_tests.py"), "--pattern", pattern],
                                     cwd=neutral, capture_output=True, text=True, timeout=300)
                report = json.loads(run.stdout)
                self.assertEqual(run.returncode == 0, ok, run.stderr)
                self.assertEqual(report["tests_run"] > 0, ok)

    def test_worker_and_nested_process_stdout_are_logged_outside_the_json_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "scripts").mkdir()
            (root / "tests").mkdir()
            runner = root / "scripts/run_tests.py"
            shutil.copyfile(ROOT / "scripts/run_tests.py", runner)
            (root / "tests/test_output.py").write_text("""import subprocess, sys, unittest
class Output(unittest.TestCase):
    def test_child(self):
        print('worker output')
        subprocess.run([sys.executable, '-c', "print('nested process output')"], check=True)
""")
            run = subprocess.run([sys.executable, "-B", str(runner)], cwd=root, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout)["tests_run"], 1)
            self.assertIn("nested process output", run.stderr)
            self.assertIn("worker output", run.stderr)

    def test_acceptance_replayed_and_unrelated_package_refused(self):
        f = fixtures.InstitutionalAcceptanceTests()
        self.addCleanup(f.doCleanups)
        f.setUp()
        path = f.root / "deployment-input-for-preflight.json"
        path.write_text(json.dumps(f.doc))
        report = {"package_integrity": {"status": "VERIFIED", "manifest_sha256": f.scope["package_sha256"]},
                  "deployment_assessment": deployment.inventory(ROOT)}
        self.assertTrue(deployment.attach_evidence(report, path, f.root))
        a = report["deployment_assessment"]
        self.assertTrue(all(row["status"] == "RETAINED_SCOPE_EVIDENCE_COMPLETE" for row in a["external_prerequisites"]))
        self.assertFalse(a["retained_evidence"]["production_readiness_certified"])
        report["package_integrity"]["manifest_sha256"] = "f" * 64
        report["deployment_assessment"] = deployment.inventory(ROOT)
        self.assertFalse(deployment.attach_evidence(report, path, f.root))
        self.assertIn("DIFFERENT_LOCAL_PACKAGE", report["deployment_assessment"]["retained_evidence"]["reason"])
        self.assertTrue(all(row["status"] == "NOT_ASSESSED" for row in report["deployment_assessment"]["external_prerequisites"]))
