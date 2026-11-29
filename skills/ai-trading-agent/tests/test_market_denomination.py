"""Exercise amount-preserving market handoffs at the API and CLI."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from execution_handoff import handoff


class MarketDenomination(unittest.TestCase):
    def test_literal_market_amount_and_share_quantity_remain_distinct(self):
        for field, value, expected in (("dollar_amount", "018.3500", "native-dollar-market"),
                                       ("quantity", "0.12500", "share-quantity-market")):
            payload = {"tool_name":"example", "arguments":{"type":"market",field:value}}
            out = handoff(payload)
            self.assertEqual(out["payload"], payload)
            self.assertEqual(out["order_denomination"]["requested_basis"], expected)
            self.assertEqual(out["order_denomination"]["supplied_amount"], value)
            self.assertFalse(out["order_denomination"]["field_conflict"])
            self.assertFalse(out["skill_submitted_order"])

    def test_explanation_from_empty_evidence_does_not_create_an_amount_or_host_order(self):
        cmd=[sys.executable,"-B",str(ROOT/"scripts/execution_handoff.py"),"--describe-submission",
             "--order-basis","native-dollar-market"]
        out=json.loads(subprocess.check_output(cmd,input=b"{}"))
        self.assertEqual(out["payload"], {})
        self.assertIsNone(out["order_denomination"]["supplied_amount"])
        self.assertIn("dollar-denominated",out["order_denomination"]["formatting"])
        self.assertEqual({v["status"] for v in out["submission_capabilities"].values()},{"UNKNOWN"})
        self.assertFalse(out["skill_submitted_order"])

    def test_explicit_dollar_basis_surfaces_conflicting_share_fields(self):
        payload={"type":"limit","quantity":"1.25","limit_price":"2.40"}
        out=handoff(payload,requested_basis="native-dollar-market")
        self.assertEqual(out["payload"],payload)
        self.assertTrue(out["order_denomination"]["field_conflict"])
        self.assertIsNone(out["order_denomination"]["supplied_amount"])
        self.assertNotIn("order_denomination",handoff({"type":"market","quantity":"1","dollar_amount":"2"}))
        self.assertNotIn("order_denomination",handoff({"unrelated":1}))


if __name__=="__main__":
    unittest.main()
