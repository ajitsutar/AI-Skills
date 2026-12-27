"""Offline, independent portfolio research calculations on dated inputs."""
import argparse
from calendar import monthrange
from collections import Counter
from datetime import date
from decimal import Decimal, DecimalException
from fractions import Fraction
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path

from allocation_check import fields, identifier, records
from handoff_report import strict_json
from institutional_acceptance import MAX_BYTES
from quant_data_contracts import day, require, text
from research_calendar import archived_grid, archived_sessions
from trading_calendar import sessions as session_lookup


def _count(value, maximum, minimum=1):
    require(type(value) is int and minimum <= value <= maximum, "COUNT_OUT_OF_RANGE")
    return value


def _number(value):
    require(type(value) in (int, float, Decimal), "NUMBER_REQUIRED")
    number = Decimal(str(value))
    require(number.is_finite() and abs(number.as_tuple().exponent) <= 36
            and len(number.as_tuple().digits) <= 36 and number.copy_abs() <= 10**18,
            "INVALID_PRECISION_OR_MAGNITUDE")
    return Fraction(number)


def _fraction(value):
    fraction = _number(value)
    require(0 < fraction < 1, "FRACTION_BETWEEN_ZERO_AND_ONE_REQUIRED")
    return fraction


def _calendar(doc, *, month_end=False):
    grid = doc.get("sessions", [doc["as_of"]])
    require(type(grid) is list and 1 <= len(grid) <= 3000, "SESSION_GRID_REQUIRED")
    first, last = day(grid[0]), day(grid[-1])
    require(last == doc["as_of"] and first <= last, "CHECK_SESSION_DATES")
    start, stop = date.fromisoformat(first), date.fromisoformat(last)
    require((stop - start).days <= 5000, "SESSION_RANGE_TOO_LONG")
    if month_end:
        last = stop.replace(day=monthrange(stop.year, stop.month)[1]).isoformat()
    archive = archived_grid()
    if archive["start"] <= first and last <= archive["end"]:
        expected = archived_sessions(first, last, "XNYS", None)
    else:
        expected = session_lookup(first, last)
    require([r["date"] for r in expected] == grid, "XNYS_SESSION_GAP_OR_WRONG_END")
    return grid


def _prices(values, grid, *, allow_gap=False):
    require(type(values) is list and len(values) == len(grid), "PRICE_COUNT_MISMATCH")
    for v in values:
        if allow_gap and v is None:
            yield None
        else:
            p = _number(v)
            require(p > 0, "POSITIVE_ADJUSTED_CLOSE_REQUIRED")
            yield p


def _stocks(doc, extra):
    seen = set()
    for row in records(doc["stocks"], "symbol issuer_id " + extra):
        symbol = identifier(row["symbol"])
        identifier(row["issuer_id"])
        require(symbol not in seen, "DUPLICATE_SECURITY")
        seen.add(symbol)
        yield row


def _benchmarks(doc, grid):
    series = doc["benchmarks"]
    require(type(series) is dict and 1 <= len(series) <= 50, "BENCHMARK_SERIES_REQUIRED")
    return {identifier(key): list(_prices(values, grid)) for key, values in series.items()}


def _targets(selected, slots):
    free = slots - len(selected)
    return dict(slots=slots, targets=[dict(symbol=s, issuer_id=i, weight=1 / slots)
                                     for s, i in selected], unfilled=free, cash_weight=free / slots)


def _monthly(doc):
    fields(doc, "method as_of source sessions stocks benchmarks months min_wins tie_months "
                "mean_sessions slots sector_cap")
    grid = _calendar(doc, month_end=True)
    months = _count(doc["months"], 150)
    minimum = _count(doc["min_wins"], months, 0)
    tie = _count(doc["tie_months"], months)
    mean = _count(doc["mean_sessions"], len(grid), 2)
    slots = _count(doc["slots"], 10000)
    cap = _count(doc["sector_cap"], slots)
    ends = list({d[:7]: i for i, d in enumerate(grid)}.values())[-months-1:]
    require(len(ends) == months + 1, "INSUFFICIENT_MONTH_ENDS")
    benchmarks = _benchmarks(doc, grid)
    require(len(benchmarks) == 2, "TWO_BENCHMARKS_REQUIRED")
    periods = list(zip(ends, ends[1:]))
    hurdles = [max(p[b] / p[a] for p in benchmarks.values()) for a, b in periods]
    scored, sectors = [], {}
    for row in _stocks(doc, "sector prices"):
        symbol, issuer = row["symbol"], row["issuer_id"]
        sector = identifier(row["sector"])
        require(sectors.setdefault(issuer, sector) == sector, "ISSUER_SECTOR_CONFLICT")
        p = list(_prices(row["prices"], grid))
        wins = [grid[b] for (a, b), h in zip(periods, hurdles) if p[b] / p[a] > h]
        above = p[-1] * mean > sum(p[-mean:])
        gain = p[-1] / p[ends[-tie-1]] - 1
        scored.append(((-len(wins), -gain, symbol), dict(
            symbol=symbol, issuer_id=issuer, sector=sector, wins=len(wins), winning_ends=wins,
            above_mean=above, tie_return=float(gain))))
    counts, used, selected, audit = Counter(), set(), [], []
    for _, row in sorted(scored, key=lambda pair: pair[0]):
        sector, issuer = row["sector"], row["issuer_id"]
        if row["wins"] < minimum or not row["above_mean"]:
            reason = "FILTERED"
        elif issuer in used:
            reason = "ISSUER_ALREADY_SELECTED"
        elif counts[sector] >= cap:
            reason = "SECTOR_CAP"
        elif len(selected) >= slots:
            reason = "FULL"
        else:
            selected.append((row["symbol"], issuer))
            used.add(issuer)
            counts[sector] += 1
            reason = "SELECTED"
        audit.append(dict(row, decision=reason))
    return dict(month_ends=[grid[i] for i in ends], ranking=audit, **_targets(selected, slots))


def _factors(doc):
    fields(doc, "method as_of source stocks groups")
    _calendar(doc)
    stocks = list(_stocks(doc, "quality value"))
    groups = list(records(doc["groups"], "factor slots"))
    require(len(groups) == 2 and all(type(g["factor"]) is str for g in groups)
            and {g["factor"] for g in groups} == {"quality", "value"},
            "TWO_DISTINCT_FACTOR_GROUPS_REQUIRED")
    selected, used, results = [], set(), []
    for group in groups:
        factor, slots = group["factor"], _count(group["slots"], 10000)
        ordered = sorted(stocks, key=lambda row: (-_number(row[factor]), row["symbol"]))
        chosen, skipped = [], []
        for row in ordered:
            if len(chosen) == slots:
                break
            symbol, issuer = row["symbol"], row["issuer_id"]
            if issuer in used:
                skipped.append(symbol)
            else:
                chosen.append(symbol)
                used.add(issuer)
                selected.append((symbol, issuer))
        results.append(dict(factor=factor, selected=chosen, skipped_issuer_overlap=skipped,
                            unfilled=slots - len(chosen)))
    return dict(groups=results, **_targets(selected, sum(g["slots"] for g in groups)))


def _overlapping_sleeves(doc):
    """Combine same-date long-only targets with distinct outer and inner unit scales."""
    fields(doc, "method as_of source total_units sleeves")
    _calendar(doc)
    total = _count(doc["total_units"], 10**18)
    unassigned = total
    parts, securities, symbols, contributions = {}, {}, {}, {}
    weights, issuers = Counter(), Counter()
    sleeve_cash = Fraction(0)
    for sleeve in records(doc["sleeves"], "sleeve_id as_of units cash_units positions"):
        key = identifier(sleeve["sleeve_id"])
        require(key not in parts, "DUPLICATE_SLEEVE")
        require(day(sleeve["as_of"]) == doc["as_of"], "SLEEVE_DATE_MISMATCH")
        units = _count(sleeve["units"], 10**18)
        unassigned -= units
        require(unassigned >= 0, "SLEEVE_BUDGET_EXCEEDED")
        cash = _count(sleeve["cash_units"], 10**18, 0)
        holdings = {}
        for row in records(sleeve["positions"], "symbol security_id issuer_id units", True):
            security = identifier(row["security_id"])
            symbol, issuer = identifier(row["symbol"]), identifier(row["issuer_id"])
            require(security not in holdings, "DUPLICATE_SLEEVE_SECURITY")
            require(symbols.setdefault(symbol, security) == security, "SYMBOL_SECURITY_CONFLICT")
            require(securities.setdefault(security, (symbol, issuer)) == (symbol, issuer),
                    "SECURITY_IDENTITY_CONFLICT")
            holdings[security] = _count(row["units"], 10**18)

        # A sleeve's relative units can use a different scale from its budget.
        inner = cash + sum(holdings.values())
        require(inner > 0, "EMPTY_SLEEVE_REQUIRES_CASH")
        scale = Fraction(units, total * inner)
        sleeve_cash += cash * scale
        parts[key] = dict(sleeve_id=key, units=units, weight=units / total,
                          cash_units=cash, relative_units=inner, cash_contribution=float(cash * scale))
        for security, amount in holdings.items():
            weight = amount * scale
            weights[security] += weight
            issuers[securities[security][1]] += weight
            contributions.setdefault(security, []).append(
                dict(sleeve_id=key, units=amount, weight=float(weight)))

    invested = sum(weights.values())
    retained = sleeve_cash + Fraction(unassigned, total)
    require(invested == sum(issuers.values()) and invested + retained == 1, "WEIGHT_MISMATCH")
    targets = []
    for security in sorted(weights):
        symbol, issuer = securities[security]
        targets.append(dict(symbol=symbol, issuer_id=issuer, security_id=security,
                            weight=float(weights[security]),
                            contributions=sorted(contributions[security], key=lambda c: c["sleeve_id"])))
    return dict(total_units=total, unassigned_units=unassigned, unassigned_cash_weight=unassigned / total,
                sleeves=[parts[k] for k in sorted(parts)], targets=targets,
                issuer_weights={k: float(issuers[k]) for k in sorted(issuers)},
                invested_weight=float(invested), cash_weight=float(retained))


def _variance(returns):
    n = len(returns)
    # Rational moments preserve the cutoff even for near-constant returns.
    return (sum(r * r for r in returns) - sum(returns)**2 / n) / (n - 1)


def _states(doc):
    fields(doc, "method as_of source sessions benchmarks mean_sessions peak_sessions "
                "short_returns long_returns loss_fraction volatility_multiple")
    grid = _calendar(doc)
    ma = _count(doc["mean_sessions"], len(grid), 2)
    peak = _count(doc["peak_sessions"], len(grid), 2)
    long = _count(doc["long_returns"], len(grid) - 1, 3)
    short = _count(doc["short_returns"], long - 1, 2)
    loss = _fraction(doc["loss_fraction"])
    multiple = _number(doc["volatility_multiple"])
    require(multiple > 0, "POSITIVE_VOLATILITY_MULTIPLE_REQUIRED")
    states = {}
    for key, p in _benchmarks(doc, grid).items():
        average = sum(p[-ma:]) / ma
        drawdown = 1 - p[-1] / max(p[-peak:])
        returns = [b / a - 1 for a, b in zip(p[-long-1:], p[-long:])]
        baseline, recent = _variance(returns), _variance(returns[-short:])
        states[key] = dict(
            above_mean=p[-1] > average, mean_distance=float(p[-1] / average - 1),
            loss_from_peak=float(drawdown), loss_trigger=drawdown >= loss,
            volatility_ratio=sqrt(float(recent / baseline)) if baseline else None,
            volatility_trigger=recent >= multiple**2 * baseline if baseline else None)
    return dict(benchmarks=states)


def _reserves(doc):
    fields(doc, "method as_of source sessions anchor_date retain_fraction stocks")
    grid = _calendar(doc)
    require(day(doc["anchor_date"]) == grid[0], "WRONG_ANCHOR")
    floor = _fraction(doc["retain_fraction"])
    seen, audit = set(), []
    for row in _stocks(doc, "prices"):
        issuer = row["issuer_id"]
        require(issuer not in seen, "DUPLICATE_RESERVE_ISSUER")
        seen.add(issuer)
        p = list(_prices(row["prices"], grid, allow_gap=True))
        gap = next((d for d, v in zip(grid, p) if v is None), None)
        breach = next((d for d, v in zip(grid, p) if v is not None and p[0] is not None
                       and v < floor * p[0]), None)
        audit.append(dict(symbol=row["symbol"], issuer_id=issuer, first_gap=gap, first_breach=breach))
    first = next((row for row in audit if not row["first_breach"]), None)
    if first is None:
        return dict(status="UNRESOLVED", reason="EXHAUSTED", audit=audit, survivor=None)
    if first["first_gap"]:
        return dict(status="UNRESOLVED", reason="MISSING_REQUIRED_PRICE", audit=audit,
                    blocked_symbol=first["symbol"], survivor=None)
    return dict(audit=audit, survivor=first["symbol"])


METHODS = {"monthly-benchmark-wins": _monthly, "factor-sleeves": _factors,
           "overlapping-sleeves": _overlapping_sleeves,
           "benchmark-state": _states, "anchor-exclusions": _reserves}


def evaluate(request):
    require(type(request) is dict and isinstance(request.get("method"), str)
            and request["method"] in METHODS, "UNKNOWN_PORTFOLIO_METHOD")
    source = text(request.get("source"), "SOURCE_REQUIRED")
    require(source.isprintable(), "INVALID_SOURCE")
    as_of = day(request.get("as_of"))
    method = request["method"]
    result = dict(status="RESEARCH_ONLY", method=method, source=source, as_of=as_of,
                  source_authenticity_verified=False, execution_authorized=False)
    result.update(METHODS[method](request))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    path = parser.parse_args().input
    try:
        require(path.is_file() and not path.is_symlink(), "REGULAR_REQUEST_FILE_REQUIRED")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "REQUEST_SIZE_LIMIT")
        result = evaluate(strict_json(raw))
        result["request_sha256"] = sha256(raw).hexdigest()
        print(json.dumps(result, allow_nan=False, sort_keys=True))
    except (ValueError, KeyError, TypeError, OSError, ImportError, DecimalException,
            ArithmeticError, RecursionError) as exc:
        print(json.dumps(dict(status="UNAVAILABLE", reason=str(exc), execution_authorized=False)))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
