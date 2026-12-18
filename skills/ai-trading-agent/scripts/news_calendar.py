"""Single-day regular XNYS schedule for news research, including lightweight hosts."""
from datetime import date, datetime, timezone

from research_calendar import research_zone
import trading_calendar


# Scheduled sessions only. Verify unscheduled changes and actual tradability separately.
# https://www.nyse.com/trade/hours-calendars
_CLOSED = frozenset("""
2026-12-25 2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31
2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-12-24
""".split())
_SHORT = {"2026-12-24", "2027-11-26"}


def sessions(start, end, exchange="XNYS"):
    day = date.fromisoformat(str(start)[:10])
    key = day.isoformat()
    if key != str(end)[:10] or exchange != "XNYS":
        raise ValueError("one XNYS day required")
    try:
        return trading_calendar.sessions(key, key, exchange)
    except ModuleNotFoundError as exc:
        if exc.name not in ("tzdata", "exchange_calendars") or not "2026-12-04" <= key <= "2027-12-31":
            raise
    if day.weekday() >= 5 or key in _CLOSED:
        return []
    zone = research_zone("America/New_York")

    def utc(hour, minute=0):
        local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone)
        return local.astimezone(timezone.utc).isoformat()

    return [dict(date=key, open=utc(9, 30), close=utc(13 if key in _SHORT else 16))]
