"""Announced Nasdaq Stock Market equity sessions and end-labelled night bar coverage."""
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from research_calendar import research_zone

from trading_calendar import sessions

PROFILE = "nasdaq_23_5"
NOTICE = "https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2026-72"
ET = research_zone("America/New_York")
FIRST_TRADE_DATE = date(2026, 12, 7)
NIGHT_OPEN = time(21)
NIGHT_CLOSE = time(3, 55)
PREMARKET_OPEN = time(4)
POSTMARKET_CLOSE = time(20)
ONE_DAY = timedelta(days=1)


def _date(value):
    if type(value) is date:
        return value
    if not isinstance(value, str):
        raise ValueError("Expected ISO trade date")
    result = date.fromisoformat(value)
    if value != result.isoformat():
        raise ValueError("Expected ISO trade date")
    return result


def _instant(value):
    value = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Timestamp requires UTC offset")
    return value.astimezone(timezone.utc)


@lru_cache(maxsize=256)
def _regular_hours(day):
    # The pinned XNAS alias supplies regular US equity business days, holidays and
    # early closes. It has no Nasdaq Night Session or operational status feed.
    rows = sessions(day, day, "XNAS")
    if rows:
        return tuple(_instant(rows[0][field]).astimezone(ET) for field in ("open", "close"))
    return None


def _window(day, name, opening, closing):
    return {"trade_date": day.isoformat(), "session": name, "open": opening.isoformat(),
            "close": closing.isoformat()}


def _night(day):
    return _window(day, "night", datetime.combine(day - ONE_DAY, NIGHT_OPEN, ET),
                   datetime.combine(day, NIGHT_CLOSE, ET))


def night_window(trade_date):
    """Scheduled half-open night interval for this exchange trade date, or None."""
    day = _date(trade_date)
    if day >= FIRST_TRADE_DATE and day.weekday() < 5 and _regular_hours(day):
        return _night(day)
    return None


def classify(when):
    """Classify one instant by the published schedule. A quote or live venue state is separate."""
    local = _instant(when).astimezone(ET)
    day, clock = local.date(), local.time()
    result = {"venue": "XNAS", "profile": PROFILE, "schedule_basis": "announced",
              "live_status": "unverified", "local_timestamp": local.isoformat(),
              "source": NOTICE, "session": "closed", "trade_date": None, "open": None, "close": None}
    if clock >= NIGHT_OPEN or clock < NIGHT_CLOSE:
        candidate_day = day + ONE_DAY if clock >= NIGHT_OPEN else day
        window = night_window(candidate_day)
        if window:
            result.update(window)
        return result
    if clock < PREMARKET_OPEN or clock >= POSTMARKET_CLOSE:
        return result
    hours = _regular_hours(day)
    if not hours:
        return result
    opening, closing = hours
    if local < opening:
        result.update(_window(day, "premarket", datetime.combine(day, PREMARKET_OPEN, ET), opening))
    elif local < closing:
        result.update(_window(day, "regular", opening, closing))
    elif closing.time() == time(16):
        result.update(_window(day, "postmarket", closing, datetime.combine(day, POSTMARKET_CLOSE, ET)))
    else:
        result.update(session="unverified", reason="date-specific extended close required")
    return result


def audit_night_bars(observed, start_date, end_date, interval_minutes, *, through=None,
                     feed_coverage=None, partial_bar="require_exact"):
    """Compare bar END instants to the night grid. Feed coverage is a supplied declaration."""
    start, end = _date(start_date), _date(end_date)
    if end < start:
        raise ValueError("Calendar range is reversed")
    if type(interval_minutes) is not int or not 1 <= interval_minutes <= 415:
        raise ValueError("Night bar interval must be an integer from 1 through 415 minutes")
    if partial_bar not in ("require_exact", "include", "exclude"):
        raise ValueError("Invalid final partial bar convention")
    if feed_coverage is None:
        feed_coverage = {"kind": "unverified", "source": None}
    if (not isinstance(feed_coverage, dict) or set(feed_coverage) != {"kind", "source"}
            or feed_coverage["kind"] not in ("night", "regular_only", "unverified")
            or (feed_coverage["source"] is not None and
                (not isinstance(feed_coverage["source"], str) or not feed_coverage["source"].strip()))
            or (feed_coverage["kind"] != "unverified" and feed_coverage["source"] is None)):
        raise ValueError("Declare night, regular_only or unverified feed coverage and its source")
    if not isinstance(observed, (list,tuple)):
        raise ValueError("Supply the end-labelled bar timestamps as a list")
    actual = [_instant(value) for value in observed]
    if actual != sorted(set(actual)):
        raise ValueError("Duplicate or unordered price timestamps")
    cutoff = _instant(through) if through is not None else None
    expected, partial_ends = set(), []
    step = timedelta(minutes=interval_minutes)
    # Query the regular calendar once for the entire range; the night before a
    # business day may be a Sunday or an exchange holiday.
    for row in sessions(start, end, "XNAS"):
        day = _date(row["date"])
        if day < FIRST_TRADE_DATE or day.weekday() >= 5:
            continue
        bounds = _night(day)
        opened, closed = _instant(bounds["open"]), _instant(bounds["close"])
        bar_end = opened + step
        while bar_end <= closed:
            if cutoff is None or bar_end <= cutoff:
                expected.add(bar_end)
            bar_end += step
        if bar_end - step != closed and (cutoff is None or closed <= cutoff):
            if partial_bar == "require_exact":
                raise ValueError("Select include or exclude for the shorter final night bar")
            partial_ends.append(closed.isoformat())
            if partial_bar == "include":
                expected.add(closed)
    seen = set(actual)
    missing, unexpected = expected - seen, seen - expected
    if feed_coverage["kind"] != "night":
        status = "NIGHT_FEED_COVERAGE_UNVERIFIED"
    elif not expected and not seen:
        status = "NO_SCHEDULED_BAR_ENDS"
    else:
        status = "TIMESTAMP_GRID_COMPLETE" if expected and not (missing or unexpected) else "TIMESTAMP_GRID_INCOMPLETE"
    return {"venue": "XNAS", "profile": PROFILE, "session": "night", "schedule_basis": "announced",
            "source": NOTICE, "feed_coverage": dict(feed_coverage), "status": status,
            "complete": status == "TIMESTAMP_GRID_COMPLETE", "expected_rows": len(expected),
            "observed_rows": len(actual), "missing": sorted(t.isoformat() for t in missing),
            "unexpected": sorted(t.isoformat() for t in unexpected), "partial_bar": partial_bar,
            "partial_bar_ends": partial_ends, "bar_label": "end",
            "through": cutoff.isoformat() if cutoff is not None else None}
