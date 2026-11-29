"""Verify the delivered job pointers, sampled path and read-only artifact verification."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from report_facts import digest, pointer
from stored_quant_report import publish, report
from test_stored_quant_report import bundle


class DeliveredEvidence(unittest.TestCase):
    def test_wrapped_and_unwrapped_jobs_have_source_specific_status_pointers(self):
        doc=bundle([108])
        fail={"id":"rejected","operation":"backtest.portfolio","status":"REJECTED_INPUT","reason":"bad input",
              "result":{"status":"SIMULATED","obsolete":91}}
        doc["result"]["results"].append(fail)
        doc["result_sha256"]=digest(doc["result"])
        for src in (doc,doc["result"]):
            raw=json.dumps(src).encode()
            facts,md=report(raw)
            rows=facts["job_evidence"]
            self.assertEqual(len(rows),len(doc["result"]["results"]))
            for r in rows:
                self.assertEqual(r["source_artifact_sha256"],facts["source_artifact_sha256"])
                for k,p in r["pointers"].items():
                    self.assertIn("`"+p+"`",md)
                    self.assertIsNotNone(pointer(src,p))
            self.assertEqual(pointer(src,rows[-1]["pointers"]["reason"]),"bad input")
            self.assertNotIn("nested_status",rows[-1]["pointers"])
        wrapped,md=report(json.dumps(doc).encode())
        calc=wrapped["sampled_modeled_equity_drawdowns"][0]
        self.assertEqual(calc["samples"],2)
        self.assertEqual(calc["value"],0)
        self.assertIn("Opening modeled equity 100",md)
        self.assertIn("Last sampled equity 108",md)

    def test_verify_existing_rejects_raw_output_and_missing_files_without_rewriting(self):
        with TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            raw=json.dumps(bundle([82,88])).encode()
            source=root/"source.json"; source.write_bytes(raw)
            out=root/"delivered"
            with self.assertRaises(ValueError):
                publish(source,out,verify_existing=True)
            self.assertFalse(out.exists())
            result=publish(source,out)
            self.assertEqual(publish(source,out,verify_existing=True),result)
            (out/"facts.json").write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"differs"):
                publish(source,out,verify_existing=True)
            self.assertEqual((out/"facts.json").read_bytes(),raw)


if __name__=="__main__":
    unittest.main()
