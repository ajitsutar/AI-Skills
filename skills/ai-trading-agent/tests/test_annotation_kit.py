import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from annotation_kit import build


class AnnotationKit(unittest.TestCase):
    def test_source_ids_only_before_independent_annotation(self):
        kit = build({"documents": [{"id": "source-a", "prediction": "hidden", "body": "example"}]})
        self.assertEqual(kit["scored_units"], 0)
        self.assertNotIn("hidden", str(kit))
        self.assertEqual(kit["reviewer_a"][0]["source_id"], "source-a")
        kit["reviewer_a"][0]["event_class"] = "example"
        self.assertIsNone(kit["reviewer_b"][0]["event_class"])
        self.assertIsNone(kit["adjudication"][0]["final_label"])

    def test_missing_or_ambiguous_identity(self):
        for source in ([], [{}], [{"id": " "}], [{"id": "x"}, {"id": "x"}]):
            with self.subTest(source=source), self.assertRaises(ValueError):
                build(source)
