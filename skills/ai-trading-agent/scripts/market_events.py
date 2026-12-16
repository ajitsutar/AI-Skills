"""Rank dated capitalization, cash distributions or quarterly earnings surprises."""
import argparse
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from handoff_report import strict_json
from point_in_time_data import timestamp
from quant_data_contracts import day, instant, require, text


PARAMETERS = {
    "size": "max_price_hours max_shares_days min_turnover_usd",
    "dividend-yield": "max_price_hours",
    "earnings-surprise": "horizon_days max_forecast_days min_abs_eps eps_basis",
}
FIELDS = {
    "size": "price_at share_basis turnover_usd classes",
    "dividend-yield": "price_at share_basis price dividends",
    "earnings-surprise": "releases forecasts",
}


def _fields(obj, names):
    require(type(obj) is dict and obj.keys() == set(names.split()), "INVALID_FIELDS")


def _id(value):
    require(text(value, "IDENTIFIER_REQUIRED").isprintable(), "INVALID_IDENTIFIER")
    return value


def _number(value, *, signed=False):
    require(type(value) in (int, float, Decimal), "NUMBER_REQUIRED")
    v = Decimal(str(value))
    require(v.is_finite() and len(v.as_tuple().digits) <= 30 and
            -24 <= v.as_tuple().exponent <= 24 and v.copy_abs() <= 10**24,
            "NUMBER_OUT_OF_RANGE")
    require(signed or v > 0, "POSITIVE_NUMBER_REQUIRED")
    return Fraction(v)


def _array(rows):
    require(type(rows) is list, "LIST_REQUIRED")
    return rows


def _parameters(strategy, p):
    _fields(p, "top_k " + PARAMETERS[strategy])
    for name, limit in (("top_k", 1000000), ("max_price_hours", 168), ("max_shares_days", 550),
                        ("max_forecast_days", 365), ("horizon_days", 365)):
        if name in p:
            require(type(p[name]) is int and 1 <= p[name] <= limit, "INVALID_" + name.upper())
    if strategy == "earnings-surprise":
        require(p["eps_basis"] in ("GAAP_DILUTED", "ADJUSTED_DILUTED"), "INVALID_EPS_BASIS")
        _number(p["min_abs_eps"])
    if strategy == "size":
        _number(p["min_turnover_usd"])


class _Missing(Exception):
    """A valid row cannot be scored with the evidence available."""


def _eligible(condition, reason):
    if not condition:
        raise _Missing(reason)


def _price_time(row, p, cutoff):
    priced = instant(row["price_at"])
    _eligible(priced <= instant(row["available_at"]), "PRICE_NOT_AVAILABLE")
    _eligible(cutoff - priced <= timedelta(hours=p["max_price_hours"]), "STALE_PRICE")
    _id(row["share_basis"])
    return priced


def _size(row, p, cutoff):
    priced = _price_time(row, p, cutoff)
    turnover = row["turnover_usd"]
    _eligible(turnover is not None, "MISSING_TURNOVER")
    turnover = _number(turnover, signed=True)
    require(turnover >= 0, "NEGATIVE_TURNOVER")
    _eligible(turnover >= _number(p["min_turnover_usd"]), "LOW_TURNOVER")
    cap = Fraction(0)
    for item in row["classes"]:
        _eligible(item["price"] is not None and item["shares"] is not None, "MISSING_CLASS_DATA")
        _eligible(item["share_basis"] == row["share_basis"], "CLASS_BASIS_MISMATCH")
        observed = instant(item["shares_at"])
        _eligible(observed <= priced, "FUTURE_SHARES")
        _eligible(cutoff - observed <= timedelta(days=p["max_shares_days"]), "STALE_SHARES")
        shares = item["shares"]
        require(type(shares) is int and 0 < shares <= 10**24, "INVALID_SHARES")
        cap += _number(item["price"]) * shares
    return -cap, dict(total_market_cap_usd=float(cap), class_count=len(row["classes"]),
                      turnover_usd=float(turnover), price_at=timestamp(row["price_at"]))


def _dividend(row, p, cutoff):
    priced = _price_time(row, p, cutoff)
    _eligible(row["price"] is not None, "MISSING_PRICE")
    price = _number(row["price"])
    ids, used = set(), []
    total = Fraction(0)
    for event in _array(row["dividends"]):
        _fields(event, "id kind ex_at available_at cash share_basis")
        key = _id(event["id"])
        require(key not in ids, "DUPLICATE_DISTRIBUTION")
        ids.add(key)
        ex = instant(event["ex_at"])
        known = instant(event["available_at"])
        require(event["kind"] in ("regular", "special"), "INVALID_DISTRIBUTION_KIND")
        if not timedelta(0) <= cutoff - ex < timedelta(days=365) or event["kind"] == "special":
            continue
        _eligible(ex <= priced, "QUOTE_PRECEDES_EX_DATE")
        _eligible(known <= instant(row["available_at"]), "PAYOUT_NOT_AVAILABLE")
        _eligible(event["share_basis"] == row["share_basis"], "PAYOUT_BASIS_MISMATCH")
        _eligible(event["cash"] is not None, "MISSING_CASH")
        total += _number(event["cash"])
        used.append(key)
    return total / price, dict(cash_per_share_usd=float(total), distribution_ids=sorted(used),
                               price=float(price), price_at=timestamp(row["price_at"]))


def _surprise(row, p, cutoff):
    # Corrections must not replace the initial release, even for a losing quarter.
    releases = []
    for item in _array(row["releases"]):
        _fields(item, "period_end released_at available_at eps eps_basis share_basis")
        period = date.fromisoformat(day(item["period_end"]))
        released, available = instant(item["released_at"]), instant(item["available_at"])
        require(period <= released.date() and released <= available, "INVALID_RELEASE_TIMING")
        if released <= cutoff:
            releases.append((period, released, available, item))
    _eligible(releases, "NO_RELEASE")
    period = max(r[0] for r in releases)
    released = min(r[1] for r in releases if r[0] == period)
    latest = [r for r in releases if r[:2] == (period, released)]
    _eligible(len(latest) == 1, "AMBIGUOUS_RELEASE")
    _, _, known, actual = latest[0]
    _eligible(known <= instant(row["available_at"]), "RELEASE_NOT_AVAILABLE")
    _eligible(cutoff - released <= timedelta(days=p["horizon_days"]), "STALE_RELEASE")
    _eligible(actual["eps_basis"] == p["eps_basis"], "ACTUAL_BASIS_MISMATCH")
    _eligible(actual["eps"] is not None, "MISSING_ACTUAL")
    basis = _id(actual["share_basis"])
    observations = []
    for item in _array(row["forecasts"]):
        _fields(item, "period_end forecast_at available_at eps eps_basis share_basis")
        forecast_period = date.fromisoformat(day(item["period_end"]))
        observed, available = instant(item["forecast_at"]), instant(item["available_at"])
        require(observed <= available, "INVALID_FORECAST_TIMING")
        if (forecast_period == period and available < released and
                item["eps_basis"] == p["eps_basis"] and item["share_basis"] == basis):
            observations.append((observed, item))
    _eligible(observations, "NO_COMPARABLE_PRE_RELEASE_FORECAST")
    stamp = max(t for t, _ in observations)
    matches = [item for t, item in observations if t == stamp]
    _eligible(len(matches) == 1, "AMBIGUOUS_FORECAST")
    _eligible(released - stamp <= timedelta(days=p["max_forecast_days"]), "STALE_FORECAST")
    forecast = matches[0]
    _eligible(forecast["eps"] is not None, "MISSING_FORECAST")
    expected = _number(forecast["eps"], signed=True)
    _eligible(abs(expected) >= _number(p["min_abs_eps"]), "NEAR_ZERO_FORECAST")
    realized = _number(actual["eps"], signed=True)
    return ((realized - expected) / abs(expected),
            dict(period_end=period.isoformat(), released_at=timestamp(actual["released_at"]),
                 release_available_at=timestamp(actual["available_at"]), eps_basis=p["eps_basis"],
                 forecast_at=timestamp(forecast["forecast_at"]),
                 forecast_available_at=timestamp(forecast["available_at"]),
                 forecast_eps=float(expected), actual_eps=float(realized)))


def _class_ids(row, seen):
    symbols = set()
    for item in _array(row["classes"]):
        _fields(item, "symbol price shares shares_at share_basis")
        key = _id(item["symbol"]).casefold()
        require(key not in seen, "DUPLICATE_CLASS")
        symbols.add(key)
        seen.add(key)
    if row["complete"]:
        require(row["symbol"].casefold() in symbols, "REPRESENTATIVE_CLASS_REQUIRED")


def evaluate(job):
    """Rank each eligible issuer once and explain any exclusions."""
    _fields(job, "strategy_id as_of source parameters securities")
    strategy = job["strategy_id"]
    require(type(strategy) is str and strategy in PARAMETERS, "UNKNOWN_STRATEGY")
    cutoff = instant(job["as_of"])
    source = _id(job["source"])
    p = job["parameters"]
    _parameters(strategy, p)
    calculate = {"size": _size, "dividend-yield": _dividend, "earnings-surprise": _surprise}[strategy]
    issuers, symbols, classes = set(), set(), set()
    scores, exclusions = [], []
    for row in _array(job["securities"]):
        _fields(row, "issuer_id symbol currency complete available_at " + FIELDS[strategy])
        issuer, symbol = _id(row["issuer_id"]), _id(row["symbol"])
        require(issuer.casefold() not in issuers and symbol.casefold() not in symbols,
                "DUPLICATE_ISSUER_OR_SYMBOL")
        issuers.add(issuer.casefold())
        symbols.add(symbol.casefold())
        require(type(row["complete"]) is bool, "BOOLEAN_COMPLETENESS_REQUIRED")
        if strategy == "size":
            _class_ids(row, classes)
        try:
            _eligible(row["complete"], "INCOMPLETE_COVERAGE")
            _eligible(instant(row["available_at"]) <= cutoff, "FUTURE_SNAPSHOT")
            _eligible(row["currency"] == "USD", "USD_REQUIRED")
            score, details = calculate(row, p, cutoff)
        except _Missing as exc:
            exclusions.append(dict(symbol=symbol, issuer_id=issuer, reason=str(exc)))
        else:
            scores.append((-score, symbol, dict(symbol=symbol, issuer_id=issuer, score=float(score),
                                                available_at=timestamp(row["available_at"]), **details)))
    ranking = [r for _, _, r in sorted(scores)]
    return dict(strategy_id=strategy, strategy_version="2.0.0", status="RESEARCH_ONLY",
                as_of=timestamp(job["as_of"]), source=source, ranking=ranking,
                selected=ranking[:p["top_k"]], exclusions=sorted(exclusions, key=lambda r: r["symbol"]),
                supplied=len(symbols), scored=len(ranking), execution_authorized=False)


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
    except (ValueError, TypeError, ArithmeticError, OSError, RecursionError) as exc:
        print(json.dumps(dict(status="UNAVAILABLE", reason=str(exc), execution_authorized=False)))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
