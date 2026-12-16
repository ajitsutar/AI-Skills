"""Rank one supplied US equity snapshot for experimental research only."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from datetime import date
from fractions import Fraction
from heapq import heappush, heappushpop
from itertools import combinations
import json
from math import fsum, sqrt
from pathlib import Path
import re
from statistics import median

from point_in_time_data import strict_load
from quant_data_contracts import day, digest, instant, require, text
from research_calendar import archived_grid, archived_sessions, research_zone
from trading_calendar import sessions as exchange_sessions


STRATEGIES = ("filing-reaction", "peer-leadership", "market-regime")
BENCHMARKS = ("SPY", "VUG")
COUNT = 253


def _fields(row, required, optional=""):
    need = set(required.split())
    require(type(row) is dict and need <= row.keys() <= need.union(optional.split()),
            "EXPECTED_FIELDS_" + required)


def _label(value):
    value = text(value, "NONEMPTY_TRIMMED_TEXT")
    require(value.isprintable(), "PRINTABLE_TEXT_REQUIRED")
    return value


def _integer(value, lower, upper):
    require(type(value) is int and lower <= value <= upper, "INTEGER_OUT_OF_RANGE")
    return value


def _schedule(doc):
    grid = doc["sessions"]
    require(type(grid) is list and len(grid) == COUNT, "EXPECTED_253_SESSIONS")
    days = [date.fromisoformat(day(s)) for s in grid]
    require(grid[-1] == day(doc["as_of"]) and all(d.weekday() < 5 for d in days)
            and all(0 < (b - a).days <= 10 for a, b in zip(days, days[1:])),
            "EXPECTED_ORDERED_WEEKDAYS_THROUGH_AS_OF")
    first, last = grid[0], grid[-1]
    supplied = None
    if "calendar" in doc:
        cal = doc["calendar"]
        _fields(cal, "source closes")
        _label(cal["source"])
        require(type(cal["closes"]) is list and len(cal["closes"]) == COUNT,
                "CALENDAR_CLOSE_COUNT")
        supplied = [instant(v) for v in cal["closes"]]
        zone = research_zone("America/New_York")
        for d, v in zip(days, supplied):
            local = v.astimezone(zone)
            require(local.date() == d and local.hour in (13, 16) and
                    local.minute == local.second == local.microsecond == 0,
                    "REGULAR_SESSION_CLOSE_REQUIRED")
    archive = archived_grid()
    if archive["start"] <= first and last <= archive["end"]:
        rows = archived_sessions(first, last, "XNYS", None)
        basis = "bundled XNYS sessions"
    else:
        try:
            rows = exchange_sessions(first, last)
        except ModuleNotFoundError as exc:
            if exc.name not in ("exchange_calendars", "tzdata") or supplied is None:
                raise
            # The host supplies any dates not covered by the bundled calendar.
            lo, hi = max(first, archive["start"]), min(last, archive["end"])
            if lo <= hi:
                known = archived_sessions(lo, hi, "XNYS", None)
                overlap = [(d, v) for d, v in zip(grid, supplied) if lo <= d <= hi]
                require(overlap == [(r["date"], instant(r["close"])) for r in known],
                        "SESSION_GAP_OR_CALENDAR_MISMATCH")
            return supplied[-1], "caller calendar, completeness unverified"
        basis = "exchange_calendars XNYS"
    require(grid == [row["date"] for row in rows], "SESSION_GAP_OR_CALENDAR_MISMATCH")
    closes = [instant(row["close"]) for row in rows]
    require(supplied is None or supplied == closes, "SESSION_CLOSE_MISMATCH")
    return closes[-1], basis


def _prices(values):
    require(type(values) is list and len(values) == COUNT, "PRICE_GRID_MISMATCH")
    require(all(type(p) in (int, float) and 1e-12 <= p <= 1e12 for p in values),
            "POSITIVE_ADJUSTED_CLOSE_REQUIRED")
    return values


def _snapshot(doc):
    _fields(doc, "strategy as_of sessions source benchmarks stocks top_k",
            "calendar max_age_days delay_sessions")
    strategy = doc["strategy"]
    require(strategy in STRATEGIES, "UNKNOWN_STOCK_EXPERIMENT")
    if strategy != "filing-reaction":
        require(not {"max_age_days", "delay_sessions"}.intersection(doc), "FILING_PARAMETERS_ONLY")
    _label(doc["source"])
    _integer(doc["top_k"], 1, 100)
    close, basis = _schedule(doc)
    _fields(doc["benchmarks"], "SPY VUG")
    for key in BENCHMARKS:
        _prices(doc["benchmarks"][key])
    rows = doc["stocks"]
    require(type(rows) is list and rows, "STOCK_SNAPSHOT_REQUIRED")
    seen, ids = set(), set()
    for row in rows:
        _fields(row, "symbol issuer_id prices" + (" filings" if strategy == "filing-reaction" else ""))
        name, issuer = _label(row["symbol"]), _label(row["issuer_id"])
        require(re.fullmatch(r"[A-Z][A-Z0-9.-]{0,15}", name) and name not in BENCHMARKS,
                "EXPECTED_US_STOCK_SYMBOL")
        require(re.fullmatch(r"[A-Z0-9][A-Z0-9_.:-]{0,79}", issuer), "EXPECTED_STABLE_ISSUER_ID")
        require(name not in seen and issuer not in ids, "DUPLICATE_SYMBOL_OR_ISSUER")
        seen.add(name)
        ids.add(issuer)
        _prices(row["prices"])
    return sorted(rows, key=lambda r: r["symbol"]), close, basis


def _row(s, score, **inputs):
    return dict(symbol=s["symbol"], issuer_id=s["issuer_id"], score=score, **inputs)


def _filings(doc, stocks, close):
    dates = doc["sessions"]
    age_limit = _integer(doc.get("max_age_days", 120), 1, 120)
    delay = _integer(doc.get("delay_sessions", 2), 2, 63)
    cutoff = dates[-1 - delay]
    zone = research_zone("America/New_York")
    now = date.fromisoformat(doc["as_of"])
    ranked, exclusions, accessions = [], [], set()
    outside = 0
    for s in stocks:
        reports = s["filings"]
        require(type(reports) is list, "FILINGS_LIST_REQUIRED")
        eligible = []
        for r in reports:
            _fields(r, "form accession filed_on accepted_at known_at concurrent_events")
            require(r["form"] in ("10-Q", "10-K", "10-Q/A", "10-K/A"), "EXPECTED_PERIODIC_REPORT")
            ref = _label(r["accession"])
            require(ref not in accessions, "DUPLICATE_ACCESSION")
            accessions.add(ref)
            accepted, known = instant(r["accepted_at"]), instant(r["known_at"])
            require(accepted <= known, "KNOWN_BEFORE_ACCEPTANCE")
            events = r["concurrent_events"]
            require(events is None or type(events) is list, "EVENTS_LIST_OR_NULL")
            for event in events or ():
                _label(event)
            effective = max(day(r["filed_on"]), accepted.astimezone(zone).date().isoformat())
            if known > close or effective > cutoff:
                outside += 1
            else:
                eligible.append(((effective, accepted), r))
        reason = None
        if not eligible:
            reason = "NO_ELIGIBLE_FILING"
        else:
            last = max(k for k, _ in eligible)
            choices = [r for k, r in eligible if k == last]
            effective = last[0]
            age = (now - date.fromisoformat(effective)).days
            if len(choices) != 1:
                reason = "AMBIGUOUS_LATEST_FILING"
            elif choices[0]["form"].endswith("/A"):
                reason = "LATEST_IS_AMENDMENT"
            elif age > age_limit:
                reason = "STALE_FILING"
        if reason:
            exclusions.append(dict(symbol=s["symbol"], issuer_id=s["issuer_id"], reason=reason))
            continue
        r = choices[0]
        end = bisect_right(dates, effective)
        start = end - 2
        require(0 <= start < end < COUNT, "REACTION_WINDOW_OUT_OF_RANGE")
        stock = s["prices"][end] / s["prices"][start] - 1
        reference = fsum(p[end] / p[start] - 1 for p in doc["benchmarks"].values()) / 2
        events = r["concurrent_events"]
        review = "UNKNOWN" if events is None else "CONFOUNDED" if events else "NONE_REPORTED"
        filing = dict(r, concurrent_events=None if events is None else list(events))
        ranked.append(_row(s, stock - reference, filing=filing, age_days=age,
                           event_check=review, effective_date=effective, start=dates[start],
                           end=dates[end], stock_return=stock, benchmark_return=reference))
    details = dict(max_age_days=age_limit, delay_sessions=delay, latest_effective_date=cutoff,
                   filings_outside_clock=outside, event_association_only=True)
    return ranked, details, exclusions


def _returns(p):
    return [b / a - 1 for a, b in zip(p[-127:-1], p[-126:])]


def _change(p, n):
    return p[-1] / p[-1-n] - 1


def _center(values):
    avg = fsum(values) / len(values)
    return [v - avg for v in values]


def _dot(a, b):
    return fsum(x * y for x, y in zip(a, b))


def _std(values):
    c = _center(values)
    return sqrt(_dot(c, c) / (len(values) - 1))


def _beta(y, market):
    denominator = _dot(market, market)
    require(denominator > 1e-20, "INSUFFICIENT_MARKET_VARIANCE")
    return _dot(y, market) / denominator


def _twice_ranks(values):
    # Integer numerators preserve equal composites until the final division.
    ordered = sorted(range(len(values)), key=values.__getitem__)
    result = [0] * len(values)
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and values[ordered[end]] == values[ordered[start]]:
            end += 1
        for i in ordered[start:end]:
            result[i] = start + 1 + end
        start = end
    return result


def _composite(*columns):
    denominator = 2 * len(columns[0]) * len(columns)
    return [sum(row) / denominator for row in zip(*map(_twice_ranks, columns))]


def _peers(doc, stocks):
    require(len(stocks) >= 13, "NEED_TWELVE_OTHER_ISSUERS")
    market = _center(_returns(doc["benchmarks"]["SPY"]))
    vectors = []
    for s in stocks:
        centered = _center(_returns(s["prices"]))
        beta = _beta(centered, market)
        residual = [y - beta * x for y, x in zip(centered, market)]
        length = sqrt(_dot(residual, residual))
        require(length > 1e-10, "INSUFFICIENT_RESIDUAL_VARIATION_" + s["symbol"])
        vectors.append([v / length for v in residual])

    def correlation(i, j):
        # Keep ties stable for columns that are rescaled copies of each other.
        return round(max(-1.0, min(1.0, _dot(vectors[i], vectors[j]))), 12)

    long = [_change(s["prices"], 126) for s in stocks]
    medium = [_change(s["prices"], 63) for s in stocks]
    peer_returns, neighbors = [], []
    # Compute each unordered pair once. A smaller index is alphabetically earlier.
    best = [[] for _ in stocks]
    for i, j in combinations(range(len(stocks)), 2):
        v = correlation(i, j)
        for bucket, other in ((best[i], j), (best[j], i)):
            if len(bucket) < 12:
                heappush(bucket, (v, -other))
            else:
                heappushpop(bucket, (v, -other))
    for bucket in best:
        nearest = [(v, -neg) for v, neg in sorted(bucket, reverse=True)]
        neighbors.append([dict(symbol=stocks[j]["symbol"], correlation=v) for v, j in nearest])
        peer_returns.append(median(medium[j] for _, j in nearest))
    gaps = [a - b for a, b in zip(medium, peer_returns)]
    scores = _composite(long, peer_returns, gaps)
    ranked = [_row(s, scores[i], return_126=long[i], return_63=medium[i],
                   peer_return_63=peer_returns[i], lead_63=gaps[i], peers=neighbors[i])
              for i, s in enumerate(stocks)]
    k = doc["top_k"]
    leaders = sorted(range(len(stocks)), key=lambda i: -scores[i])[:k] if k <= len(stocks) else []
    pairs = [dict(first=stocks[i]["symbol"], second=stocks[j]["symbol"], correlation=v)
             for i, j in combinations(leaders, 2) if (v := correlation(i, j)) > .45]
    return ranked, dict(peer_count=12, correlation_threshold=.45, crowded_pairs=pairs), []


def _regime(doc, stocks):
    spy = doc["benchmarks"]["SPY"]
    market = _returns(spy)
    short_vol, long_vol = _std(market[-21:]), _std(market)
    breadth = sum(_change(s["prices"], 63) > 0 for s in stocks) / len(stocks)
    drawdown = spy[-1] / max(spy[-126:]) - 1
    rebound = spy[-1] / min(spy[-63:]) - 1
    trend = _change(spy, 10)
    # Compare decimal price ratios at the inclusive drawdown and strict rebound boundaries.
    last = Fraction(str(spy[-1])) * 100
    stress = (last <= 92 * Fraction(str(max(spy[-126:]))) or breadth < .4 or short_vol > 1.6 * long_vol)
    recovery = (stress and last > 104 * Fraction(str(spy[-11]))
                and last > 106 * Fraction(str(min(spy[-63:]))))
    regime = "recovery" if recovery else "stress" if stress else "normal"
    details = dict(regime=regime, breadth=breadth, spy_drawdown_126=drawdown,
                   spy_rebound_63=rebound, spy_return_10=trend, spy_volatility_21=short_vol,
                   spy_volatility_126=long_vol)
    prices = [s["prices"] for s in stocks]
    long = [_change(p, 126) for p in prices]
    if regime == "recovery":
        short = [_change(p, 10) for p in prices]
        fast = [_change(p, 5) for p in prices]
        score = _composite([-v for v in long], short, fast)
        inputs = [dict(return_10=a, return_5=b) for a, b in zip(short, fast)]
    elif regime == "stress":
        residual_market = _center(market)
        changes = [_returns(p) for p in prices]
        beta = [_beta(_center(y), residual_market) for y in changes]
        vol = [_std(y[-63:]) for y in changes]
        medium = [_change(p, 63) for p in prices]
        score = _composite([-v for v in beta], [-v for v in vol], medium)
        inputs = [dict(beta_126=b, volatility_63=v, return_63=m)
                  for b, v, m in zip(beta, vol, medium)]
    else:
        score, inputs = long, [{} for _ in long]
    return [_row(s, score[i], return_126=long[i], **inputs[i]) for i, s in enumerate(stocks)], details, []


def evaluate(document):
    """Evaluate one declared price and issuer snapshot, without submitting an order."""
    stocks, close, calendar = _snapshot(document)
    strategy = document["strategy"]
    if strategy == "filing-reaction":
        ranking, details, exclusions = _filings(document, stocks, close)
    elif strategy == "peer-leadership":
        ranking, details, exclusions = _peers(document, stocks)
    else:
        ranking, details, exclusions = _regime(document, stocks)
    ranking.sort(key=lambda r: (-r["score"], r["symbol"]))
    k = document["top_k"]
    ok = len(ranking) >= k
    basket = [dict(symbol=r["symbol"], issuer_id=r["issuer_id"], weight=1 / k)
              for r in ranking[:k]] if ok else []
    if strategy == "filing-reaction":
        details["selected_event_review_needed"] = [
            r["symbol"] for r in ranking[:k] if r["event_check"] != "NONE_REPORTED"
        ] if ok else []
    return dict(schema_version=1, strategy=strategy, as_of=document["as_of"],
                status="RESEARCH_ONLY" if ok else "UNRESOLVED",
                reason=None if ok else "INSUFFICIENT_ELIGIBLE_ISSUERS",
                source=document["source"], input_sha256=digest(document),
                cutoff=close.isoformat(), calendar=calendar, top_k=k, currency="USD",
                price_basis="adjusted_total_return", universe_count=len(stocks),
                details=details, exclusions=exclusions, ranking=ranking, basket=basket,
                earliest_entry="NEXT_SESSION", execution_authorized=False,
                limitation="Experimental ranks from caller-declared stock identities and prices. "
                           "Source completeness and trading feasibility are unverified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        doc = strict_load(args.input.read_bytes())
        print(json.dumps(evaluate(doc), indent=2, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, TypeError, OverflowError, ImportError, RecursionError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
