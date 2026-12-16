"""Rank a supplied US stock snapshot using one configurable research method."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Context, Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
from statistics import median

from handoff_report import strict_json
from quant_data_contracts import day, require, text
from research_calendar import archived_grid, archived_sessions
from trading_calendar import sessions as exchange_sessions


PARAMETERS = {
    "liquidity-skip": "lookback skip liquidity_days pool_size min_price fraction_bps",
    "trend-persistence": "lookback skip liquidity_days pool_size min_price secondary average_days weights top_k",
    "durable-strength": "lookback skip medium short block_days blocks top_k",
    "beta-leadership": "lookback skip medium short beta_days top_k",
    "rebound-rank": "lookback medium short top_k",
    "recent-return": "lookback top_k",
}
LIQUIDITY = ("liquidity-skip", "trend-persistence")
BENCHMARK = ("durable-strength", "beta-leadership")


def _fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), "EXPECTED_FIELDS " + keys)


def _number(x, zero=False):
    require(type(x) in (int, float, Decimal), "NUMBER_REQUIRED")
    v = Decimal(str(x))
    require(v.is_finite() and len(v.as_tuple().digits) <= 24 and
            v.as_tuple().exponent >= -24 and (0 if zero else Decimal("1e-12")) <= v <= 10**15,
            "NUMBER_OUT_OF_RANGE")
    return v


def _series(values, n, zero=False):
    require(type(values) is list and len(values) == n, "SERIES_GRID_MISMATCH")
    return [_number(x, zero) for x in values]


def _parameters(strategy, p, n):
    _fields(p, PARAMETERS[strategy])
    for name, value in p.items():
        if name == "weights":
            require(type(value) is list and len(value) == 3 and
                    all(type(w) is int and 1 <= w <= 10**6 for w in value), "THREE_POSITIVE_WEIGHTS")
        elif name == "min_price":
            _number(value, True)
        else:
            maximum = {"pool_size": 50000, "top_k": 50000, "fraction_bps": 10000,
                       "liquidity_days": n, "average_days": n}.get(name, n - 1)
            minimum = 0 if name == "skip" else 2 if name in ("average_days", "beta_days") else 1
            require(type(value) is int and minimum <= value <= maximum, "INVALID_" + name.upper())
    if "skip" in p:
        require(p["skip"] < p["lookback"], "SKIP_MUST_LEAVE_HISTORY")
    if "medium" in p:
        require(p["short"] < p["medium"] < p["lookback"], "UNORDERED_HORIZONS")
    if "blocks" in p:
        require(p["blocks"] * p["block_days"] < n, "INSUFFICIENT_BLOCK_HISTORY")
    if "secondary" in p:
        require(p["skip"] < p["secondary"] < p["lookback"], "INVALID_SECONDARY_RETURN")


def _snapshot(doc):
    require(type(doc) is dict and type(doc.get("strategy")) is str and
            doc["strategy"] in PARAMETERS, "UNKNOWN_RANKING")
    strategy = doc["strategy"]
    _fields(doc, "strategy source as_of sessions parameters stocks" +
            (" benchmark" if strategy in BENCHMARK else ""))
    require(text(doc["source"], "SOURCE_REQUIRED").isprintable(), "PRINTABLE_SOURCE_REQUIRED")
    dates = doc["sessions"]
    require(type(dates) is list and 2 <= len(dates) <= 5000, "SESSION_COUNT")
    first, last = day(dates[0]), day(dates[-1])
    require(day(doc["as_of"]) == last and first < last and
            1900 <= int(first[:4]) <= int(last[:4]) <= int(first[:4]) + 25,
            "INVALID_SESSION_RANGE")
    archive = archived_grid()
    if archive["start"] <= first and last <= archive["end"]:
        grid = archived_sessions(first, last, "XNYS", None)
    else:
        grid = exchange_sessions(first, last)
    require([row["date"] for row in grid] == dates, "XNYS_SESSION_MISMATCH")
    n = len(dates)
    p = doc["parameters"]
    _parameters(strategy, p, n)
    benchmark = _series(doc["benchmark"], n) if strategy in BENCHMARK else None
    stocks = doc["stocks"]
    require(type(stocks) is list and 1 <= len(stocks) <= 50000, "STOCK_COUNT")
    names, pool, excluded = set(), [], []
    for row in stocks:
        _fields(row, "symbol issuer_id prices" + (" raw_close volume" if strategy in LIQUIDITY else ""))
        name, issuer = row["symbol"], row["issuer_id"]
        require(type(name) is str and re.fullmatch(r"[A-Z][A-Z0-9.-]{0,15}", name)
                and name not in names, "INVALID_OR_DUPLICATE_SYMBOL")
        require(type(issuer) is str and re.fullmatch(r"[A-Z0-9][A-Z0-9_.:-]{0,79}", issuer),
                "INVALID_ISSUER_ID")
        names.add(name)
        item = dict(symbol=name, issuer_id=issuer, prices=_series(row["prices"], n))
        if strategy in LIQUIDITY:
            raw = _series(row["raw_close"], n)
            shares = _series(row["volume"], n, True)
            k = p["liquidity_days"]
            dollars = [a * b for a, b in zip(raw[-k:], shares[-k:])]
            if raw[-1] < _number(p["min_price"], True):
                excluded.append(dict(symbol=name, reason="PRICE_FLOOR"))
                continue
            if not any(dollars) or (strategy == "trend-persistence" and not all(dollars)):
                excluded.append(dict(symbol=name, reason="TURNOVER"))
                continue
            item["turnover"] = median(dollars) if strategy == "trend-persistence" else sum(dollars) / k
        pool.append(item)
    if strategy in LIQUIDITY:
        pool.sort(key=lambda r: (-r["turnover"], r["symbol"]))
        outside = pool[p["pool_size"]:]
        excluded.extend(dict(symbol=r["symbol"], reason="OUTSIDE_POOL") for r in outside)
        pool = pool[:p["pool_size"]]
    return grid[-1]["close"], pool, benchmark, excluded


def _change(prices, lookback, skip=0):
    base = prices[-1 - lookback]
    return (prices[-1 - skip] - base) / base


def _rank_sum(columns, weights):
    # Twice the one-based midrank is integral, even for ties and nested composites.
    total = [0] * len(columns[0])
    for values, weight in zip(columns, weights):
        below = 0
        ranks = {}
        for v, count in sorted(Counter(values).items()):
            ranks[v] = 2 * below + count + 1
            below += count
        for i, x in enumerate(values):
            total[i] += weight * ranks[x]
    return total


def _beta(prices, benchmark, n):
    # Adding one to both return series preserves the slope. Exact gross
    # ratios protect tied covariances from rounding of repeating decimals.
    def ratios(series):
        levels = [Fraction(v) for v in series[-n-1:]]
        return [b / a for a, b in zip(levels, levels[1:])]

    market = ratios(benchmark)
    total = sum(market)
    denominator = n * sum(v * v for v in market) - total * total
    require(denominator > 0, "CONSTANT_BENCHMARK_RETURNS")

    def coefficient(series):
        values = ratios(series)
        cross = sum(x * y for x, y in zip(values, market))
        return (n * cross - sum(values) * total) / denominator
    return [coefficient(series) for series in prices]


def _scores(strategy, pool, p, benchmark):
    prices = [r["prices"] for r in pool]
    long, skip = p["lookback"], p.get("skip", 0)
    primary = [_change(s, long, skip) for s in prices]
    metrics = {"primary_return": primary}
    if strategy in ("liquidity-skip", "recent-return"):
        return primary, metrics
    if strategy == "trend-persistence":
        secondary = [_change(s, p["secondary"], skip) for s in prices]
        positive = [sum(s[-j] > s[-j-1] for j in range(1 + skip, long + 1)) for s in prices]
        metrics.update(secondary_return=secondary,
                       up_fraction=[Decimal(v) / (long - skip) for v in positive])
        columns, weights = [primary, secondary, positive], p["weights"]
    else:
        medium = [_change(s, p["medium"]) for s in prices]
        short = [_change(s, p["short"]) for s in prices]
        metrics.update(medium_return=medium, short_return=short)
        weights = [1, 1, 1]
        if strategy == "durable-strength":
            k = p["block_days"]
            ends = range(0, k * p["blocks"], k)
            baseline = [_change(benchmark, j + k, j) for j in ends]
            wins = [sum(_change(s, j + k, j) > b for j, b in zip(ends, baseline)) for s in prices]
            metrics.update(block_wins=wins)
            columns, weights = [primary, medium, short, wins], [1, 1, 1, 1]
        elif strategy == "beta-leadership":
            beta = _beta(prices, benchmark, p["beta_days"])
            inner = _rank_sum([medium, short, beta], weights)
            metrics.update(beta=beta, inner_rank_sum=[v / 2 for v in inner])
            columns = [primary, medium, inner]
        else:
            columns = [[-v for v in primary], medium, short]
    scores = _rank_sum(columns, weights)
    return [Decimal(v) / (2 * len(pool) * sum(weights)) for v in scores], metrics


def evaluate(request):
    """Return research ranks, deduplicating issuers after scoring eligible security lines."""
    with localcontext(Context(prec=96)):
        cutoff, pool, benchmark, excluded = _snapshot(request)
        strategy, p = request["strategy"], request["parameters"]
        scores, metrics = _scores(strategy, pool, p, benchmark)
        ranking, issuers = [], set()
        for i in sorted(range(len(pool)), key=lambda i: (-scores[i], pool[i]["symbol"])):
            row = pool[i]
            symbol, issuer = row["symbol"], row["issuer_id"]
            if strategy == "trend-persistence":
                values = row["prices"]
                k = p["average_days"]
                if (metrics["primary_return"][i] <= 0 or metrics["secondary_return"][i] <= 0
                        or values[-1] * k <= sum(values[-k:])):
                    excluded.append(dict(symbol=symbol, reason="RETURN_OR_TREND"))
                    continue
            if issuer in issuers:
                excluded.append(dict(symbol=symbol, reason="SAME_ISSUER"))
                continue
            issuers.add(issuer)
            factors = {key: float(col[i]) for key, col in metrics.items()}
            if "turnover" in row:
                factors["turnover"] = float(row["turnover"])
            ranking.append(dict(symbol=symbol, issuer_id=issuer, score=float(scores[i]), factors=factors))
        if strategy == "liquidity-skip":
            count = (len(ranking) * p["fraction_bps"] + 9999) // 10000
        else:
            count = p["top_k"]
        return dict(strategy=strategy, as_of=request["as_of"], cutoff=cutoff, source=request["source"],
                    status="RESEARCH_ONLY" if ranking else "NO_QUALIFIERS", pool_size=len(pool),
                    ranking=ranking, selected=ranking[:count], requested_count=count,
                    exclusions=sorted(excluded, key=lambda item: item["symbol"]),
                    execution_authorized=False, earliest_entry="NEXT_SESSION",
                    limitation="Supplied data, identity, eligibility and trading feasibility are unverified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        require(args.input.is_file() and not args.input.is_symlink(), "REGULAR_INPUT_REQUIRED")
        limit = 128 * 1024 * 1024
        with args.input.open("rb") as stream:
            raw = stream.read(limit + 1)
        require(len(raw) <= limit, "INPUT_TOO_LARGE")
        result = evaluate(strict_json(raw))
        result["request_sha256"] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, sort_keys=True, allow_nan=False))
    except (ValueError, TypeError, ArithmeticError, ImportError, OSError, RecursionError) as exc:
        print(json.dumps(dict(status="UNAVAILABLE", reason=str(exc), execution_authorized=False)))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
