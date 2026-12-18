"""Matched intraday quote diagnostics for supplied news decisions. Research only."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import fsum

from news_calendar import sessions
from news_driven import instant, integer, iso, quote, require, shape, token


_METRICS = ("waiting", "anchor_horizon", "decision_horizon", "entry_horizon", "close")


@dataclass(frozen=True)
class _Tick:
    at: datetime
    known: datetime
    usable: bool
    data: dict


class _Tape:
    """Current book by arrival. A delayed older update cannot restore an old quote."""

    def __init__(self, ticks):
        self.times, self.rows = [], []
        for tick in sorted(ticks, key=lambda q: (q.known, q.at)):
            if self.rows and self.rows[-1].at > tick.at:
                continue
            if self.times and self.times[-1] == tick.known:
                self.rows[-1] = tick
            else:
                self.times.append(tick.known)
                self.rows.append(tick)

    def latest(self, clock, lag):
        index = bisect_right(self.times, clock) - 1
        if index < 0:
            return None, "MISSING"
        row = self.rows[index]
        if clock - row.at > lag:
            return None, "STALE"
        return (row, "OK") if row.usable else (None, "UNUSABLE")

    def first(self, target, lag, cutoff, close):
        if target > close:
            return None, "TRUNCATED"
        if target > cutoff:
            return None, "PENDING"
        deadline = min(target + lag, close)
        end = min(cutoff, deadline)
        reason = "MISSING"
        for index in range(bisect_left(self.times, target), bisect_right(self.times, end)):
            row = self.rows[index]
            if row.at >= target:
                if row.usable:
                    return row, "OK"
                reason = "UNUSABLE"
        if cutoff < deadline:
            return None, "PENDING"
        if reason == "MISSING" and self.latest(end, lag)[1] == "STALE":
            reason = "STALE"
        return None, reason


@dataclass(frozen=True)
class _Point:
    status: str
    asset: _Tick | None = None
    benchmark: _Tick | None = None

    def evidence(self):
        return dict(status=self.status, asset=dict(self.asset.data) if self.asset else None,
                    benchmark=dict(self.benchmark.data) if self.benchmark else None)


class _Window:
    def __init__(self, anchor, asset, benchmark, close, cutoff, lag, gaps):
        self.anchor, self.asset, self.benchmark = anchor, asset, benchmark
        self.close, self.cutoff, self.lag, self.gaps = close, cutoff, lag, gaps

    def interrupted(self, start, end):
        return any(left <= end and (right is None or right > start) for left, right in self.gaps)

    def point(self, target, *, closing=False):
        if closing:
            if self.cutoff < self.close:
                return _Point("PENDING")
            row, status = self.asset.latest(self.close, self.lag)
            clock = self.close
        else:
            row, status = self.asset.first(target, self.lag, self.cutoff, self.close)
            clock = row.known if row else min(target + self.lag, self.cutoff)
        if self.interrupted(self.anchor, clock):
            return _Point("GAP")
        if not row:
            return _Point(status)
        reference, status = self.benchmark.latest(clock, self.lag)
        if not reference:
            return _Point("BENCHMARK_" + status, row)
        if self.interrupted(min(row.at, reference.at), clock):
            return _Point("GAP")
        return _Point("OK", row, reference)


def _change(start, end, *, waiting=False, target=None):
    result = dict(status=start.status if start.status != "OK" else end.status,
                  target_at=iso(target) if target else None, end=end.evidence(),
                  asset_change=None, benchmark_change=None, excess_change=None)
    if target is not None and start.asset and target <= start.asset.known:
        result["status"] = "ENTRY_TOO_LATE"
    if result["status"] != "OK":
        return result
    # An unchanged waiting quote is valid when both policies could see the same first ask.
    if not (waiting and start.asset == end.asset):
        if end.asset.at <= start.asset.known:
            result["status"] = "NO_NEW_QUOTE"
            return result
        # The benchmark was sampled as of the asset's local availability.
        if end.benchmark.at <= start.asset.known:
            result["status"] = "BENCHMARK_NOT_ADVANCED"
            return result
    side = "ask_cents" if waiting else "bid_cents"
    asset = end.asset.data[side] / start.asset.data["ask_cents"] - 1
    benchmark = end.benchmark.data[side] / start.benchmark.data["ask_cents"] - 1
    result.update(asset_change=asset, benchmark_change=benchmark, excess_change=asset - benchmark)
    return result


def _case(row, window, horizon):
    origin = window.point(window.anchor)
    common_target = window.anchor + horizon
    common = window.point(common_target)
    closing = window.point(window.close, closing=True)
    policies = {}
    for key, value in row["decisions"].items():
        if value is None:
            missing = _Point("NO_DECISION")
            policies[key] = dict(decision_at=None, entry=missing.evidence(),
                                 **{k: _change(missing, missing) for k in _METRICS})
            continue
        decision = instant(value)
        require(window.anchor <= decision <= window.cutoff, "decision outside known window")
        entry = window.point(decision)
        decision_target = decision + horizon
        entry_target = entry.asset.known + horizon if entry.asset else None
        entry_end = window.point(entry_target) if entry_target else _Point("NO_ENTRY")
        policies[key] = dict(
            decision_at=iso(decision), entry=entry.evidence(),
            waiting=_change(origin, entry, waiting=True),
            anchor_horizon=_change(entry, common, target=common_target),
            decision_horizon=_change(entry, window.point(decision_target), target=decision_target),
            entry_horizon=_change(entry, entry_end, target=entry_target),
            close=_change(entry, closing, target=window.close))
    return dict(case_id=row["case_id"], symbol=row["symbol"], security_id=row["security_id"],
                anchor_at=iso(window.anchor), first_quote=origin.evidence(),
                anchor_horizon=_change(origin, common, target=common_target),
                close=_change(origin, closing, target=window.close), policies=policies)


def _summary(reports, policies, metric):
    matched = [r for r in reports if all(r["policies"][p][metric]["status"] == "OK" for p in policies)]
    by_policy = {}
    for key in policies:
        statuses = Counter(r["policies"][key][metric]["status"] for r in reports)
        means = {field: (fsum(r["policies"][key][metric][field] for r in matched) / len(matched)
                         if matched else None)
                 for field in ("asset_change", "benchmark_change", "excess_change")}
        by_policy[key] = dict(coverage=dict(statuses), matched_means=means)
    return dict(matched_count=len(matched), matched_case_ids=[r["case_id"] for r in matched],
                by_policy=by_policy)


def evaluate(cases, quotes, *, close_at, as_of, horizon_s, max_delay_s, benchmark, gaps=()):
    """Compare two or more fixed decision rules over one regular XNYS session."""
    require(type(cases) is list and cases and type(quotes) is list, "cases and quote lists required")
    require(integer(horizon_s) <= 86400 and integer(max_delay_s, 0) <= 86400, "invalid horizon or delay")
    horizon, lag = timedelta(seconds=horizon_s), timedelta(seconds=max_delay_s)
    close, now = instant(close_at), instant(as_of)
    day = close.date().isoformat()
    schedule = sessions(day, day, "XNYS")
    require(len(schedule) == 1 and instant(schedule[0]["close"]) == close, "wrong XNYS close")
    opening, cutoff = instant(schedule[0]["open"]), min(close, now)
    require(type(gaps) in (list, tuple), "gap list required")
    intervals = []
    for gap in gaps:
        shape(gap, "start_at end_at")
        left = instant(gap["start_at"])
        right = None if gap["end_at"] is None else instant(gap["end_at"])
        require(right is None or left < right, "empty or reversed gap")
        intervals.append((left, right))

    symbols, ids = {}, {}

    def identity(obj):
        symbol = token(obj["symbol"], r"[A-Z][A-Z0-9.-]{0,14}")
        identifier = token(obj["security_id"])
        require(symbols.setdefault(symbol, identifier) == identifier and
                ids.setdefault(identifier, symbol) == symbol, "ambiguous security mapping")
        return identifier

    shape(benchmark, "symbol security_id")
    comparator = identity(benchmark)
    streams, observed = defaultdict(list), set()
    for q in quotes:
        require(type(q) is dict, "quote required")
        known = instant(q.get("available_at"))
        at, usable = quote(q, known, q.get("symbol"), {"quote_age_s": max_delay_s})
        if at < opening or known > cutoff:
            continue
        security = identity(q)
        require((security, at) not in observed, "duplicate exchange timestamp")
        observed.add((security, at))
        streams[security].append(_Tick(at, known, usable, dict(q)))
    tapes = {security: _Tape(rows) for security, rows in streams.items()}
    empty = _Tape([])
    reports, seen, policies = [], set(), None
    for row in cases:
        shape(row, "case_id symbol security_id anchor_at decisions")
        case_id = token(row["case_id"])
        require(case_id not in seen, "duplicate case")
        seen.add(case_id)
        security = identity(row)
        require(security != comparator, "benchmark matches event security")
        decisions = row["decisions"]
        require(type(decisions) is dict and len(decisions) >= 2, "paired decisions required")
        names = sorted(token(key) for key in decisions)
        if policies is None:
            policies = names
        require(names == policies, "inconsistent policy set")
        anchor = instant(row["anchor_at"])
        require(opening <= anchor <= cutoff and anchor < close, "anchor outside known session")
        window = _Window(anchor, tapes.get(security, empty), tapes.get(comparator, empty),
                         close, cutoff, lag, intervals)
        reports.append(_case(row, window, horizon))
    return dict(mode="research", execution_authorized=False, modeled_costs=0,
                open_at=iso(opening), close_at=iso(close), as_of=iso(now),
                horizon_s=horizon_s, max_delay_s=max_delay_s, benchmark=dict(benchmark),
                gaps=[dict(start_at=iso(a), end_at=iso(b) if b else None) for a, b in intervals],
                case_count=len(reports), cases=reports,
                paired={k: _summary(reports, policies, k) for k in _METRICS})
