from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from portfolio_raw_view import inspect


class RawViewTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root/"raw").mkdir()
        self.raw = b"<html><head><script>discard</script></head><body><p>Revenue 12</p><p>Revenue 10</p></body></html>"
        self.path = "raw/earn.raw"
        (self.root/self.path).write_bytes(self.raw)
        self.pin = sha256(self.raw).hexdigest()
        row = {"source_id":"earn","status":"ok","symbols":["EXA"],"raw_path":self.path,
               "url":"https://example.invalid/results", "checked_at":"2025-02-01T12:00:00Z",
               "raw_sha256":self.pin, "bytes":len(self.raw)}
        (self.root/"manifest.json").write_text(json.dumps({"source_files":[row]}))

    def test_blind_lookup_and_pagination(self):
        first = inspect(self.root, self.path, self.pin, find="revenue", limit=10)
        self.assertEqual(first["text"], "Revenue 12")
        second = inspect(self.root, self.path, self.pin, find="REVENUE", offset=first["next_search_offset"])
        self.assertIn("Revenue 10", second["text"])
        self.assertGreater(second["match_offset"], first["match_offset"])
        self.assertIsNone(inspect(self.root, self.path, self.pin, find="missing")["match_offset"])
        self.assertEqual(inspect(self.root, self.path, self.pin, view="raw")["text"], self.raw.decode())
        self.assertNotIn("recommendation", first)

    def test_scope_and_digest_checks(self):
        for name, pin in [(self.path, "a"*64), ("raw/unknown.raw", self.pin), ("../secret", self.pin)]:
            with self.assertRaises(ValueError):
                inspect(self.root, name, pin)
        (self.root/self.path).write_bytes(self.raw.replace(b"12", b"99"))
        with self.assertRaises(ValueError):
            inspect(self.root, self.path, self.pin)
