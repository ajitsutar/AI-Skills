import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fill_snapshot import describe


class SnapshotFieldLocations(unittest.TestCase):
    def test_envelope_and_snapshot_have_independent_clocks_and_identities(self):
        snapshot = dict(id="snapshot-local", order_id="broker-local", requested_quantity=3,
                        cumulative_filled=1, timestamp="source clock")
        row = describe(dict(at="observation clock", id="envelope", broker_snapshot=snapshot))
        fields = row["source_fields"]
        self.assertEqual(row["order_ref"], "snapshot-local")
        self.assertEqual(fields["snapshot_identifiers"], {"id": "snapshot-local", "order_id": "broker-local"})
        self.assertEqual(fields["enclosing_event_clocks"], {"at": "observation clock"})
        self.assertEqual(fields["snapshot_clocks"], {"timestamp": "source clock"})
        self.assertIsNone(row["implied_cash_delta"])

    def test_unwrapped_and_explicit_nulls(self):
        row = describe(dict(requested_quantity=3, cumulative_filled=1, client_order_id=None))
        fields = row["source_fields"]
        self.assertEqual(fields["snapshot_path"], ".")
        self.assertEqual(fields["snapshot_identifiers"], {"client_order_id": None})
        self.assertEqual(fields["enclosing_event_clocks"], {})
        with self.assertRaises(ValueError):
            describe({"broker_snapshot": None})
