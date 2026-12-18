"""Synthetic wire pages and clocks. No network reads or real backoff waits."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import news_recovery as reader


OPEN = datetime(2024, 11, 29, 14, 30, tzinfo=timezone.utc)


def row(key, second, article=None):
    instant = reader.wire._iso(OPEN + timedelta(seconds=second))
    return dict(id=key, title="Fictional update", source="Benzinga_Wire",
                published=instant, fetched_at=instant,
                link=f"https://www.benzinga.com/news/24/11/{98000000 + (article or key)}/example")


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.marker = Path(temp.name).resolve() / "wire.lock"
        self.now = OPEN
        self.calls, self.waits, self.pages = [], [], []
        for obj, name, effect in ((reader.wire, "_now", lambda: self.now),
                                  (reader.wire, "_fetch", self.fetch),
                                  (reader, "sleep", self.advance)):
            change = patch.object(obj, name, side_effect=effect)
            change.start()
            self.addCleanup(change.stop)

    def advance(self, seconds):
        self.waits.append(seconds)
        self.now += timedelta(seconds=seconds)

    def fetch(self, cursor):
        self.calls.append((cursor, (self.now - OPEN).total_seconds()))
        page = self.pages.pop(0)
        if isinstance(page, Exception):
            raise page
        if callable(page):
            return page()
        return page, self.now

    def stream(self, **kwargs):
        options = dict(polls=2, lock_path=self.marker, allow_network=True)
        return reader.iter_recovering_instnews(**{**options, **kwargs})

    def test_bounds_precede_lock_or_network(self):
        for key, value in (("allow_network", False), ("allow_network", 1),
                           ("polls", True), ("polls", 1), ("polls", 1201),
                           ("interval", 2.9), ("interval", float("nan")), ("interval", 61),
                           ("idle", 3), ("idle", float("inf")), ("idle", 901),
                           ("max_retries", True), ("max_retries", -1), ("max_retries", 11)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                list(self.stream(**{key: value}))
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.calls, [])

    def test_throttle_restart_excludes_backlog_and_seen_ids(self):
        initial, once, restart = row(1, 0), row(2, 2), row(3, 20)
        self.pages = [[initial], [initial, once], reader.wire._Gap("THROTTLED"),
                      [restart], [restart, row(4, 66), row(5, 67, 2), row(6, 68)]]
        rows = list(self.stream(polls=5))
        self.assertEqual(self.calls, [(None, 0), (1, 3), (2, 6), (None, 66), (3, 69)])
        self.assertEqual(self.waits, [3, 3, 60, 3])
        self.assertEqual([r["status"] for r in rows],
                         ["BASELINE", "OK", "GAP", "BASELINE", "OK", "GAP"])
        self.assertEqual(rows[2]["reason"], "THROTTLED")
        self.assertEqual(rows[2]["gap_since"], rows[1]["received_at"])
        self.assertEqual(rows[3]["gap_since"], rows[1]["received_at"])
        self.assertEqual(rows[3]["skipped"], {"INITIAL_PAGE": 1})
        self.assertEqual(rows[4]["skipped"], {"BACKLOG": 1, "REPEATED_ARTICLE": 1})
        self.assertEqual([e["article_id"] for r in rows for e in r["events"]],
                         ["98000002", "98000006"])
        self.assertEqual(rows[5]["reason"], "RUN_ENDED")
        self.assertIsNone(rows[5]["next_wait_s"])

    def test_total_retry_budget_survives_successful_restarts(self):
        self.pages = [TimeoutError("private context"), [row(1, 0)], ConnectionResetError(),
                      [row(2, 1)], RuntimeError("private context")]
        rows = list(self.stream(polls=12, max_retries=2))
        self.assertEqual(self.calls, [(None, 0), (None, 3), (1, 6), (None, 12), (2, 15)])
        self.assertEqual(self.waits, [3, 3, 6, 3])
        self.assertEqual(rows[-1]["reason"], "UNVERIFIED_RESPONSE")
        self.assertIsNone(rows[-1]["next_wait_s"])
        self.assertNotIn("private context", repr(rows))
        self.assertFalse(any(r["events"] for r in rows))

    def test_overlap_loss_restarts_but_unresolved_correction_stops(self):
        self.pages = [[row(1, 0)], [row(2, 2)], [row(3, 4)], [dict(row(3, 4), deleted=True)]]
        rows = list(self.stream(polls=8))
        self.assertEqual(self.calls, [(None, 0), (1, 3), (None, 6), (3, 9)])
        self.assertEqual(rows[1]["reason"], "UNVERIFIED_OVERLAP")
        self.assertEqual(rows[-1]["reason"], "POSSIBLE_CORRECTION")
        self.assertIsNone(rows[-1]["next_wait_s"])

    def test_stale_consumer_breaks_continuity_before_fetch(self):
        self.pages = [[row(1, 0)], [row(2, 10)]]
        stream = self.stream(polls=3)
        self.assertEqual(next(stream)["status"], "BASELINE")
        self.now += timedelta(seconds=8)
        rows = list(stream)
        self.assertEqual(self.calls, [(None, 0), (None, 14)])
        self.assertEqual(rows[0]["reason"], "RECEIPT_GAP")
        self.assertEqual(rows[1]["status"], "BASELINE")
        self.assertEqual(rows[1]["events"], [])

    def test_invalid_calendar_and_backwards_receipt_stop(self):
        for schedule in (ValueError("missing"), [dict(date="2024-11-29",
                          open="2024-11-29T21:00:00Z", close="2024-11-29T14:30:00Z")]):
            with patch.object(reader, "sessions", side_effect=[schedule]):
                rows = list(self.stream())
            self.assertEqual([r["reason"] for r in rows], ["CALENDAR_UNAVAILABLE"])
        self.assertEqual(self.calls, [])
        self.pages = [lambda: ([row(1, 0)], OPEN - timedelta(seconds=1))]
        self.assertEqual([r["reason"] for r in self.stream()], ["CLOCK_ERROR"])

    def test_holiday_and_weekend_never_poll(self):
        for days in (-1, 1):
            self.now = OPEN + timedelta(days=days)
            self.assertEqual([r["status"] for r in self.stream()], ["IDLE", "IDLE"])
        self.assertEqual(self.calls, [])
        self.assertEqual(self.waits, [90, 90])

    def test_reopen_and_early_close(self):
        self.now = OPEN - timedelta(seconds=90)
        self.pages = [[row(1, 0)]]
        self.assertEqual([r["status"] for r in self.stream()], ["IDLE", "BASELINE", "GAP"])
        self.now = OPEN.replace(hour=17, minute=59, second=57)
        self.pages = [[row(1, 0)]]
        rows = list(self.stream(polls=3))
        self.assertEqual([r["status"] for r in rows], ["BASELINE", "GAP", "IDLE"])
        self.assertEqual(rows[1]["reason"], "SESSION_CLOSED")
        self.assertEqual(self.waits, [90, 3, 90])
        self.assertEqual(len(self.calls), 2)

    def test_page_finishing_at_close_cannot_emit_a_signal(self):
        self.now = OPEN.replace(hour=17, minute=59, second=56)

        def late():
            self.now += timedelta(seconds=1)
            return [row(1, 0), row(2, 12599)], self.now

        self.pages = [[row(1, 0)], late]
        rows = list(self.stream())
        self.assertEqual(rows[-1]["reason"], "SESSION_CLOSED")
        self.assertEqual(rows[-1]["events"], [])

    def test_exclusion_and_release_after_process_exit(self):
        # Exercise the host OS lock, including the Windows byte-range path on Windows.
        child = """from pathlib import Path
import os, sys
sys.path.insert(0, sys.argv[1])
from store_locking import dispatch_fence, StoreLockBusy
try:
    with dispatch_fence(Path(sys.argv[2]), 0):
        os._exit(0)
except StoreLockBusy:
    sys.exit(23)
"""
        command = [sys.executable, "-B", "-c", child, str(SCRIPTS), str(self.marker)]
        self.pages = [[row(1, 0)]]
        stream = self.stream()
        try:
            next(stream)
            self.assertEqual(subprocess.run(command, timeout=20).returncode, 23)
        finally:
            stream.close()
        self.assertEqual(subprocess.run(command, timeout=20).returncode, 0)
        self.pages = [reader.wire._Gap("HTTP_FAILURE")]
        self.assertEqual([r["reason"] for r in self.stream()], ["HTTP_FAILURE"])
        self.marker.write_bytes(b"unrelated")
        with self.assertRaises(ValueError):
            list(self.stream())
        self.assertEqual(self.marker.read_bytes(), b"unrelated")

    def test_cli_zero_retries(self):
        args = ["test", "--polls", "8", "--allow-network", "--max-retries", "0",
                "--lock-path", str(self.marker)]
        self.pages = [reader.wire._Gap("THROTTLED")]
        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(reader.main(), 1)
        self.assertEqual(json.loads(out.getvalue())["reason"], "THROTTLED")
        self.assertEqual(self.waits, [])


if __name__ == "__main__":
    unittest.main()
