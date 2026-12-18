"""Bounded, opt-in regular-session wire recovery for one local paper reader."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import stat
from time import sleep

import news_intake as wire
from news_calendar import sessions
from research_calendar import research_zone
from store_locking import StoreLockBusy, dispatch_fence


def _marker(lock_path):
    path = Path(lock_path)
    try:
        with path.open("xb"):
            pass
    except FileExistsError:
        pass
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("Use a dedicated empty local lock file")
    return path


def _session(day):
    rows = sessions(day, day, "XNYS")
    if rows == []:
        return None
    row, = rows
    opening, close = wire._utc(row["open"]), wire._utc(row["close"])
    zone = research_zone("America/New_York")
    if (row["date"] != day or opening >= close
            or any(t.astimezone(zone).date().isoformat() != day for t in (opening, close))):
        raise ValueError("Invalid regular session")
    return opening, close


def _notice(status, reason):
    return dict(status=status, reason=reason, cursor=None, received_at=None,
                events=[], skipped={})


def _read(start, close, interval, baseline, previous, anchor, seen):
    """Discard any late page in full. Only the shared intake parser admits articles."""
    if previous is not None:
        if start <= previous:
            raise wire._Gap("CLOCK_ERROR")
        if (start - previous).total_seconds() > 2 * interval:
            raise wire._Gap("RECEIPT_GAP")
    rows, receipt = wire._fetch(anchor[0] if anchor else None)
    if receipt < start:
        raise wire._Gap("CLOCK_ERROR")
    if (receipt - (previous or start)).total_seconds() > 2 * interval:
        raise wire._Gap("RECEIPT_GAP")
    batch, next_anchor = wire._batch(rows, receipt, baseline, anchor, seen)
    checked = wire._now()
    if checked < receipt:
        raise wire._Gap("CLOCK_ERROR")
    if checked >= close:
        raise wire._Gap("SESSION_CLOSED")
    if (checked - (previous or start)).total_seconds() > 2 * interval:
        raise wire._Gap("RECEIPT_GAP")
    return batch, next_anchor, receipt


def iter_recovering_instnews(*, polls, lock_path, allow_network=False, interval=3,
                            idle=90, max_retries=3):
    """Yield bounded reader receipts. Always close the iterator on early exit."""
    if allow_network is not True:
        raise ValueError("Explicit network opt-in required")
    if type(polls) is not int or not 2 <= polls <= 1200:
        raise ValueError("Expected 2 to 1200 checks")
    if type(interval) not in (int, float) or not 3 <= interval <= 60:
        raise ValueError("Interval must be 3 to 60 seconds")
    if type(idle) not in (int, float) or not interval < idle <= 900:
        raise ValueError("Idle wait must exceed interval and be at most 900 seconds")
    if type(max_retries) is not int or not 0 <= max_retries <= 10:
        raise ValueError("Expected 0 to 10 retries")

    with dispatch_fence(_marker(lock_path), deadline=0):
        lookup = lru_cache(maxsize=1)(_session)
        baseline = previous = anchor = gap_since = None
        seen = {}
        retries = 0
        for index in range(polls):
            start = wire._now()
            wait = interval
            try:
                zone = research_zone("America/New_York")
                day = start.astimezone(zone).date().isoformat()
                window = lookup(day)
            except Exception:
                batch = _notice("GAP", "CALENDAR_UNAVAILABLE")
            else:
                start = wire._now()
                if start.astimezone(zone).date().isoformat() != day:
                    batch = _notice("GAP", "CALENDAR_UNAVAILABLE")
                elif window is None or not window[0] <= start < window[1]:
                    batch = _notice("IDLE" if previous is None else "GAP", "SESSION_CLOSED")
                else:
                    try:
                        batch, anchor, previous = _read(
                            start, window[1], interval, baseline, previous, anchor, seen)
                        baseline = baseline or previous
                    except wire._Gap as error:
                        batch = _notice("GAP", error.args[0])
                    except Exception:
                        batch = _notice("GAP", "UNVERIFIED_RESPONSE")

            checked = wire._now()
            if batch["status"] == "GAP":
                gap_since = gap_since or previous or start
                baseline = previous = anchor = None
                reason = batch["reason"]
                if reason == "SESSION_CLOSED":
                    wait = idle
                elif (reason in {"HTTP_FAILURE", "CALENDAR_UNAVAILABLE", "CLOCK_ERROR",
                                 "POSSIBLE_CORRECTION"} or retries >= max_retries):
                    wait = None
                else:
                    wait = max(60 if reason == "THROTTLED" else 0,
                               min(300, interval * 2 ** retries))
                    retries += 1
            elif batch["status"] == "IDLE":
                wait = idle
            if index == polls - 1:
                wait = None
            yield dict(batch, checked_at=wire._iso(checked), next_wait_s=wait,
                       gap_since=wire._iso(gap_since) if gap_since else None)
            if previous is not None:
                gap_since = None
            if wait is None:
                break
            # Wait after the consumer returns. A slow consumer can never cause a burst.
            sleep(wait)
        if previous is not None:
            yield dict(_notice("GAP", "RUN_ENDED"), checked_at=wire._iso(wire._now()),
                       next_wait_s=None, gap_since=wire._iso(previous))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--allow-network", action="store_true", required=True)
    parser.add_argument("--polls", type=int, required=True)
    parser.add_argument("--lock-path", required=True)
    parser.add_argument("--interval", type=float, default=3)
    parser.add_argument("--idle", type=float, default=90)
    parser.add_argument("--max-retries", type=int, default=3)
    result = 0
    try:
        for row in iter_recovering_instnews(**vars(parser.parse_args())):
            if row["status"] == "GAP" and row["reason"] not in {"SESSION_CLOSED", "RUN_ENDED"}:
                result = 1
            print(json.dumps(row, allow_nan=False), flush=True)
    except (StoreLockBusy, OSError):
        parser.error("Reader busy or local I/O unavailable")
    except ValueError as error:
        parser.error(str(error))
    return result


if __name__ == "__main__":
    raise SystemExit(main())
