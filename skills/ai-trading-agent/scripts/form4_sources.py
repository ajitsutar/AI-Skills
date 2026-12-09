"""Local source capture and replay for the bounded SEC ownership-disclosure workflow."""
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlsplit

from evidence_storage import bounded_read, no_redirects, safe_path, sha
from store_locking import dispatch_fence, StoreLockBusy
from market_sources import acquire, allowed_public_url
from point_in_time_data import strict_load
from quant_data_contracts import require

LIMIT = 32 * 1024 * 1024


class Sources:
    """Fetch, import, or replay each exact source once. Keep denied and absent sources visible."""
    def __init__(self, root, *, source_dir=None, replay=None, max_requests=10000):
        self.root = root
        self.source_dir = source_dir
        self.replay = replay
        self.records = {}
        self.denied = set()
        self.max_requests = max_requests
        self.count = 0

    def get(self, filename, url):
        allowed_public_url(url)
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", filename) and ".." not in filename,
                "INVALID_SOURCE_NAME")
        if filename not in self.records:
            if self.replay is not None:
                require(filename in self.replay, "MISSING_SOURCE_RECEIPT")
                record = self.replay[filename]
            else:
                record = self._collect(filename, url)
            require(record["url"] == url, "SOURCE_URL_MISMATCH")
            self.records[filename] = record
        record = self.records[filename]
        require(record["url"] == url, "CONFLICTING_SOURCE_URL")
        if record["status"] != "acquired":
            return None
        raw = bounded_read(safe_path(self.root / "raw", filename), LIMIT)
        require(sha(raw) == record["sha256"], "RAW_SOURCE_DIGEST_MISMATCH")
        return raw

    def _collect(self, filename, url):
        record = {"url": url, "status": "missing", "sha256": None, "observed_at": None}
        if self.source_dir is not None:
            file = safe_path(self.source_dir, filename)
            if not file.is_file():
                return record
            raw = bounded_read(file, LIMIT)
        else:
            host = urlsplit(url).hostname
            if host in self.denied or self.count >= self.max_requests:
                return dict(record, status="source_paused" if host in self.denied else "request_budget_exhausted")
            self.count += 1
            ledger = self.root / "transport" / hashlib.sha256(url.encode()).hexdigest()
            uid = hashlib.sha256(getpass.getuser().encode()).hexdigest()[:16]
            marker = no_redirects(Path(tempfile.gettempdir()).resolve() / ("ai-trading-form4-" + uid + ".lock"))
            marker.touch(mode=0o600, exist_ok=True)
            try:
                with dispatch_fence(marker, time.monotonic() + 30):
                    time.sleep(.25)
                    result = acquire(url, ledger, filename, os.environ["AI_TRADING_SEC_USER_AGENT"],
                                     rights="public SEC research access", max_bytes=LIMIT, retries=0)
            except StoreLockBusy:
                return dict(record, status="shared_request_limiter_busy")
            attempt = result["attempts"][-1]
            status = attempt.get("http_status")
            if status in (403, 429):
                self.denied.update({"www.sec.gov", "data.sec.gov"} if status == 429 else {host})
            if result["status"] != "ACQUIRED":
                return dict(record, status="fetch_failed", http_status=status)
            raw = bounded_read(ledger / result["raw_file"], LIMIT)
            require(sha(raw) == result["raw_sha256"], "CAPTURE_CHANGED")
            record["observed_at"] = result["available_at"]
        (self.root / "raw" / filename).write_bytes(raw)
        return dict(record, status="acquired", sha256=sha(raw))


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read_json(path):
    return strict_load(bounded_read(path, LIMIT))
