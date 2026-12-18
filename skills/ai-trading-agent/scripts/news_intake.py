"""Bounded anonymous wire polling or normalization of supplied news. No orders."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from http.client import HTTPSConnection
import json
import re
import time
from urllib.parse import urlsplit

from news_sources import validate_url
from point_in_time_data import strict_load, timestamp


HOST = "www.instnews.net"
PAGE = "/api/news?source=Benzinga_Wire&limit=50"
MAX_BYTES = 2_000_000


def _require(ok):
    if not ok:
        raise ValueError("Invalid wire data")


def _utc(value, *, publisher=False):
    if publisher and isinstance(value, str) and re.fullmatch(
        r"(?:[A-Za-z]{3}, )?[0-9]{1,2} [A-Za-z]{3} [0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2} [+-][0-9]{2}[0-5][0-9]", value
    ):
        parsed = parsedate_to_datetime(value)
        _require(parsed.tzinfo is not None)
        return parsed.astimezone(timezone.utc)
    return datetime.fromisoformat(timestamp(value).replace("Z", "+00:00"))


def _iso(instant):
    return instant.isoformat().replace("+00:00", "Z")


def _identifier(value):
    _require(type(value) in (int, str) and re.fullmatch(r"[1-9][0-9]{0,18}", str(value)))
    return str(value)


def _article(link):
    # Never fetch a URL from a response. Only retain one unambiguous publisher ID.
    _require(isinstance(link, str) and not re.search(r"[\s\\]", link))
    url = urlsplit(link)
    _require(url.scheme == "https" and url.netloc.lower() in {"www.benzinga.com", "benzinga.com"})
    ids = [part for part in url.path.split("/") if re.fullmatch(r"[1-9][0-9]{6,18}", part)]
    _require(len(ids) == 1 and not re.search(r"(?:^|/)\.{1,2}(?:/|$)|%2[fFeE]|%5[cC]", url.path))
    _require(re.search(r"/[0-9]{2}/(?:0[1-9]|1[0-2])/" + ids[0] + r"(?:/|$)", url.path))
    return ids[0]


def _undisputed(item):
    return not any(k in item for k in ("action", "deleted", "updated", "updated_at"))


def normalize(source, item, received_at):
    """Translate a single supplied event. No network. Caller supplies complete receipt UTC."""
    try:
        receipt = _utc(received_at)
        _require(type(item) is dict)
        action = "unknown"
        if source == "instnews":
            _require(item["source"] == "Benzinga_Wire")
            _require(_undisputed(item))
            article = _article(item["link"])
            published = _utc(item["published"])
            _require(published <= _utc(item["fetched_at"]) <= receipt)
            provider = "instnews"
        else:
            _require(source in ("benzinga_ws", "benzinga_rest"))
            provider = "benzinga"
            if source == "benzinga_ws":
                _require(item["kind"] == "news")
                event = item["data"]
                item = event["content"]
                _require(_identifier(event["id"]) == _identifier(item["id"]))
                action = event["action"].lower()
                _require(action in ("created", "updated", "deleted"))
            article = _identifier(item["id"])
            published = _utc(item["created"], publisher=True)
            if "updated" in item:
                updated = _utc(item["updated"], publisher=True)
                _require(published <= updated <= receipt)
                if updated > published and action != "deleted":
                    action = "updated"
            if source == "benzinga_ws" and "timestamp" in event:
                _require(published <= _utc(event["timestamp"]) <= receipt)
        _require(published <= receipt)
        title = item["title"]
        _require(type(title) is str and title.strip() and len(title) <= 4096)
        _require(not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", title))
        return dict(source=provider, article_id=article, title=title,
                    published_at=_iso(published), received_at=_iso(receipt), action=action)
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
        raise ValueError("Invalid or unsupported news item") from None


def _now():
    return datetime.now(timezone.utc)


class _Gap(Exception):
    pass


def _fetch(cursor):
    # One previous ID is deliberately repeated to verify overlap.
    path = PAGE if cursor is None else PAGE + "&after=" + str(cursor - 1)
    validate_url("https://" + HOST + path)
    connection = HTTPSConnection(HOST, timeout=6)
    try:
        connection.request("GET", path, headers={"Accept": "application/json"})
        with connection.getresponse() as response:
            if response.status == 429:
                raise _Gap("THROTTLED")
            if response.status != 200:
                raise _Gap("HTTP_FAILURE")
            _require(response.headers.get_content_type() == "application/json")
            length = response.getheader("Content-Length")
            if length is not None:
                _require(0 <= int(length) <= MAX_BYTES)
            raw = response.read(MAX_BYTES + 1)
            received = _now()
            _require(len(raw) <= MAX_BYTES and (length is None or len(raw) == int(length)))
    finally:
        connection.close()
    page = strict_load(raw.decode("utf-8"))
    rows = page["items"]
    _require(type(rows) is list and 1 <= len(rows) <= 50)
    _require(type(page["count"]) is int and page["count"] == len(rows))
    return rows, received


def _anchor(row):
    return tuple(row.get(k) for k in ("id", "source", "link", "title", "published", "fetched_at"))


def _batch(rows, receipt, baseline, anchor, seen):
    indexed = {}
    for row in rows:
        key = row["id"]
        _require(type(key) is int and 0 < key < 2 ** 63 and key not in indexed)
        _require(row["source"] == "Benzinga_Wire")
        # Check even the overlap row before discarding it. A withdrawn
        # predecessor invalidates outstanding proposals and the whole batch.
        if not _undisputed(row):
            raise _Gap("POSSIBLE_CORRECTION")
        indexed[key] = row
    newest = max(indexed)
    next_anchor = _anchor(indexed[newest])
    if anchor is not None:
        if len(rows) >= 50 or min(indexed) != anchor[0] or _anchor(indexed.pop(anchor[0])) != anchor:
            raise _Gap("UNVERIFIED_OVERLAP")
    events, skipped = [], Counter()
    normalized = []
    for key in sorted(indexed):
        row = indexed[key]
        try:
            _article(row.get("link"))
        except ValueError:
            skipped["UNSUPPORTED_ITEM"] += 1
            continue
        normalized.append(normalize("instnews", row, _iso(receipt)))
    occurrences = Counter(e["article_id"] for e in normalized)
    for event in normalized:
        article = event["article_id"]
        fingerprint = sha256(event["title"].encode("utf-8")).digest()
        if article in seen and seen[article] != fingerprint:
            raise _Gap("POSSIBLE_CORRECTION")
        if baseline is None:
            skipped["INITIAL_PAGE"] += 1
        elif _utc(event["published_at"]) <= baseline:
            skipped["BACKLOG"] += 1
        elif article in seen or occurrences[article] > 1:
            skipped["REPEATED_ARTICLE"] += 1
        else:
            events.append(dict(event, action="observed"))
        seen[article] = fingerprint
    result = dict(status="BASELINE" if baseline is None else "OK", cursor=newest,
                  received_at=_iso(receipt), events=events, skipped=dict(skipped))
    return result, next_anchor


def iter_instnews(*, polls, interval=3.0, allow_network=False):
    """Opt-in, finite, single-reader stream of batches. A GAP terminates this run."""
    if allow_network is not True:
        raise ValueError("Explicit network opt-in required")
    if type(polls) is not int or not 2 <= polls <= 1200:
        raise ValueError("Expected 2 to 1200 polls including baseline")
    if type(interval) not in (int, float) or not 3 <= interval <= 60:
        raise ValueError("Interval must be 3 to 60 seconds")
    seen = {}
    baseline = previous = anchor = completed = None
    for _ in range(polls):
        try:
            if completed is not None:
                time.sleep(max(0.0, completed + interval - time.monotonic()))
            rows, receipt = _fetch(anchor[0] if anchor else None)
            completed = time.monotonic()
            if previous is not None and not 0 < (receipt - previous).total_seconds() <= 2 * interval:
                raise _Gap("RECEIPT_GAP")
            batch, anchor = _batch(rows, receipt, baseline, anchor, seen)
            baseline = baseline or receipt
            previous = receipt
        except Exception as error:
            reason = error.args[0] if isinstance(error, _Gap) else "UNVERIFIED_RESPONSE"
            yield dict(status="GAP", reason=reason, cursor=anchor[0] if anchor else None,
                       received_at=None, events=[], skipped={})
            return
        yield batch


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--allow-network", action="store_true", required=True)
    parser.add_argument("--polls", type=int, required=True)
    parser.add_argument("--interval", type=float, default=3)
    args = parser.parse_args()
    try:
        for batch in iter_instnews(**vars(args)):
            print(json.dumps(batch, allow_nan=False), flush=True)
            if batch["status"] == "GAP":
                return 1
    except ValueError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
