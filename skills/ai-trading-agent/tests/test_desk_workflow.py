"""Public examples, cutoff discipline and end-to-end command contract."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from desk_examples import sample
from desk_workflow import FIELDS, analyze, markdown, report


class WorkflowTests(unittest.TestCase):
    def assert_block(self, job):
        outcome = analyze(job)
        self.assertEqual((outcome["status"], outcome["decision"]), ("BLOCKED", "BLOCK"))
        self.assertTrue(outcome["reason"])
        self.assertTrue(all(outcome[k] is None for k in FIELDS[job["workflow"]].split()))

    def test_all_templates_report_without_mutation(self):
        for workflow, fields in FIELDS.items():
            with self.subTest(workflow=workflow):
                job = sample(workflow)
                raw = json.dumps(job).encode()
                first = analyze(job)
                self.assertEqual(first["status"], "COMPUTED", first)
                self.assertEqual(json.dumps(job).encode(), raw)
                self.assertLessEqual(set(fields.split()), first.keys())
                doc = report(raw, example=True)
                self.assertEqual(doc["decision"], first["decision"])
                self.assertFalse(doc["execution_authorized"])
                self.assertEqual(doc["modeled_trading_costs"], 0)
                self.assertIn("Fictional example", markdown(doc))
                self.assertIn(doc["implementation_sha256"], markdown(doc))
                self.assertEqual(len(doc["input_sha256"]), 64)
                self.assert_block(dict(job, cost=0.01))

    def test_revision_clock_and_equality(self):
        job = sample("revenue")
        job["hurdle"] = 0.12
        early = analyze(job)
        self.assertEqual(early["decision"], "REVIEW")
        self.assertEqual(early["latest_usd"], 112)
        job["as_of"] = "2025-03-02T05:00:00Z"
        known = analyze(job)
        self.assertEqual(known["growth"], 0.25)
        self.assertEqual(known["decision"], "EXPAND")
        self.assertTrue(known["latest_accession"].endswith("000003"))
        self.assert_block(dict(job, cik="2"))
        self.assert_block(dict(job, as_of="2025-02-25T23:59:59-05:00"))
        self.assert_block(dict(job, as_of="2026-01-01T00:00:00-00:00"))

    def test_conflicting_financial_fact_and_annual_gap(self):
        job = sample("revenue")
        rows = job["payload"]["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
        rows.append(dict(rows[0], val=50))
        self.assert_block(job)
        rows.pop()
        rows[0]["form"] = "10-Q"
        self.assert_block(job)
        rows[0].update(form="10-K", val=0)
        self.assert_block(job)

    def test_next_open_both_directions_and_terminal_signal(self):
        job = sample("crossover")
        bars = job["bars"]
        # Buy the fifth open at 11, sell the seventh at 9. Last close has no next open.
        out = analyze(job)
        self.assertEqual((out["decision"], out["fills"]), ("CASH", 2))
        self.assertEqual(out["first_entry"], bars[4]["timestamp"][:10])
        self.assertEqual(out["last_fill"], bars[6]["timestamp"][:10])
        self.assertAlmostEqual(out["equity"], 100 * 9 / 11)
        self.assertAlmostEqual(out["max_drawdown"], 1 - 9 / 12)
        self.assertAlmostEqual(out["total_return"], 9 / 11 - 1)
        job["as_of"] = bars[4]["timestamp"]
        bars[5].update(open=0, available_at="bad")
        self.assertEqual(analyze(job)["decision"], "LONG")
        self.assertAlmostEqual(analyze(job)["equity"], 100 * 12 / 11)
        self.assert_block(dict(job, as_of="2024-01-08T21:00:01Z"))

    def test_retained_bar_faults_and_open_clocks(self):
        for field, bad in [("available_at", "2024-01-02T20:59:59Z"), ("volume", 0),
                           ("session_open", "2024-01-02T13:30:00Z"),
                           ("available_at", "2024-01-02T21:00:01Z"), ("low", 20)]:
            job = sample("crossover")
            job["bars"][0][field] = bad
            self.assert_block(job)
        job = sample("crossover")
        job["bars"][0]["available_at"] = "2024-01-02T16:00:00-05:00"
        self.assertEqual(analyze(job)["fills"], 2)
        job["bars"].pop(1)
        self.assert_block(job)

    def test_strict_input_and_no_hidden_override(self):
        for raw in (b'{"workflow":"risk","workflow":"factors"}',
                    b'{"workflow":"risk","p":NaN}', b'{"workflow":"risk","x":1e500}'):
            with self.assertRaises(ValueError):
                report(raw)

    def test_single_command_with_stdin_and_template(self):
        cmd = [sys.executable, "-I", "-B", str(ROOT / "scripts" / "desk.py"),
               "--python", sys.executable]
        raw = subprocess.check_output(cmd + ["--example", "risk", "--show-input"])
        job = json.loads(raw)
        self.assertEqual(job, sample("risk"))
        result = json.loads(subprocess.check_output(cmd + ["-", "--json"], input=raw))
        self.assertEqual(result["decision"], "BREACH")
        self.assertFalse(result["example"])
        job["closes"]["ONE"][1] = None
        bad = subprocess.run(cmd + ["-", "--json"], input=json.dumps(job).encode(), capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(json.loads(bad.stdout)["decision"], "BLOCK")
