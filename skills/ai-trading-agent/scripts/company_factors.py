"""Rank a dated issuer snapshot by one annual company factor."""
import argparse
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

from filing_signals import _date, _identifier
from handoff_report import strict_json
from quant_data_contracts import require
from stock_rankings import _fields, _rank_sum


BLEND = "quality-value-blend"
PARAMETERS = {
    BLEND: "top_k quality_bps sic_digits min_group_size",
    "growth": "top_k min_base_usd",
    "gross-profitability": "top_k",
}
LIMITS = {"top_k": (1, 50000), "quality_bps": (1, 9999), "sic_digits": (2, 4),
          "min_group_size": (2, 50000), "min_base_usd": (1, 10**18)}
STOCK = set("symbol issuer_id identity_on sic reports".split())
REPORT = set("issuer_id accession period_start period_end filed_on available_on basis".split())
AMOUNTS = set("assets operating_cash_flow common_equity revenue gross_profit".split())


def _amount(value):
    if value is None:
        return None
    require(type(value) in (int, float, Decimal), "NUMBER_OR_NULL_REQUIRED")
    number = Decimal(str(value))
    require(number.is_finite() and len(number.as_tuple().digits) <= 30 and
            -24 <= number.as_tuple().exponent <= 24 and number.copy_abs() <= 10**24,
            "AMOUNT_OUT_OF_RANGE")
    return Fraction(number)


def _history(stock, cutoff, accessions):
    """A filing may publish more than one fiscal year, once per period."""
    require(type(stock["reports"]) is list, "REPORT_LIST_REQUIRED")
    periods = defaultdict(list)
    for report in stock["reports"]:
        require(type(report) is dict and REPORT <= report.keys() <= REPORT | AMOUNTS | {"series_id"},
                "INVALID_REPORT_FIELDS")
        require(report["issuer_id"] == stock["issuer_id"], "ISSUER_MISMATCH")
        accession = _identifier(report["accession"])
        start, end, filed, available = (_date(report[k]) for k in
                                        ("period_start", "period_end", "filed_on", "available_on"))
        require(330 <= (end - start).days + 1 <= 400, "ANNUAL_PERIOD_REQUIRED")
        require(end <= filed <= available, "INVALID_FILING_DATES")
        identity = (stock["issuer_id"], filed)
        owner, seen = accessions.setdefault(accession, (identity, set()))
        require(owner == identity and end not in seen, "INCONSISTENT_OR_DUPLICATE_ACCESSION")
        seen.add(end)
        for key in ("basis", "series_id"):
            if report.get(key) is not None:
                _identifier(report[key])
        amounts = {name: _amount(report.get(name)) for name in AMOUNTS}
        if available < cutoff:
            periods[end].append((filed, report, amounts))
    return periods


def _observation(stock, cutoff, method, params, accessions, audit):
    periods = _history(stock, cutoff, accessions)
    sic = stock["sic"]
    require(sic is None or (type(sic) is str and re.fullmatch("[0-9]{4}", sic)), "INVALID_SIC")
    market_cap = _amount(stock.get("common_cap_usd"))
    date = _date(stock["cap_on"]) if stock.get("cap_on") is not None else None
    if stock["identity_on"] is None or not 1 <= (cutoff - _date(stock["identity_on"])).days <= 365:
        return "IDENTITY_UNAVAILABLE"
    if sic is None or sic < "0100" or sic == "9999":
        return "UNKNOWN_SIC"
    if "6000" <= sic <= "6999":
        return "FINANCIAL_SIC"

    years = 2 if method == "growth" else 1
    ends = sorted(periods, reverse=True)[:years]
    if len(ends) != years:
        return "INSUFFICIENT_HISTORY"
    if (cutoff - ends[0]).days > 550:
        return "STALE_PERIOD"
    selected = []
    for end in ends:
        versions = periods[end]
        newest = max(x[0] for x in versions)
        winners = [x for x in versions if x[0] == newest]
        if len(winners) != 1:
            return "AMBIGUOUS_VERSION"
        _, report, amounts = winners[0]
        audit["reports"].append({k: report.get(k) for k in sorted(REPORT | {"series_id"})})
        if report["basis"] != "US-GAAP-consolidated-USD":
            return "UNSUPPORTED_BASIS"
        selected.append(amounts)

    current = selected[0]
    if method == "growth":
        latest, prior = audit["reports"]
        if not latest["series_id"] or latest["series_id"] != prior["series_id"]:
            return "INCOMPARABLE_REVENUE"
        starts = [_date(row["period_start"]) for row in (latest, prior)]
        if (starts[0] - ends[1]).days != 1 or abs((ends[0]-starts[0]) - (ends[1]-starts[1])).days > 7:
            return "INCOMPARABLE_PERIODS"
        revenue, base = current["revenue"], selected[1]["revenue"]
        if revenue is None or base is None:
            return "MISSING_REVENUE"
        if base < params["min_base_usd"]:
            return "SMALL_OR_NONPOSITIVE_BASE"
        if revenue < 0:
            return "NEGATIVE_REVENUE"
        return (revenue / base - 1,)

    assets = current["assets"]
    if assets is None or assets <= 0:
        return "POSITIVE_ASSETS_REQUIRED"
    if method == "gross-profitability":
        profit = current["gross_profit"]
        return "MISSING_GROSS_PROFIT" if profit is None else (profit / assets,)

    if date != cutoff or market_cap is None or market_cap <= 0:
        return "CURRENT_COMMON_CAP_REQUIRED"
    cash, equity = current["operating_cash_flow"], current["common_equity"]
    if cash is None or equity is None or equity <= 0:
        return "CASH_FLOW_AND_POSITIVE_BOOK_REQUIRED"
    return cash / assets, equity / market_cap


def _blend(groups, params):
    """Scale each peer midrank to [0,1] before blending across group sizes."""
    weight = Fraction(params["quality_bps"], 10000)
    for group, members in groups.items():
        n = len(members)
        for audit, _ in members:
            audit.update(peer_group=group, group_size=n)
        if n < params["min_group_size"]:
            for audit, _ in members:
                audit["reason"] = "TOO_FEW_PEERS"
            continue
        quality, value = zip(*(values for _, values in members))
        q_rank = _rank_sum([quality], [1])
        v_rank = _rank_sum([value], [1])
        for i, (audit, _) in enumerate(members):
            q = Fraction(q_rank[i] - 2, 2 * (n - 1))
            v = Fraction(v_rank[i] - 2, 2 * (n - 1))
            audit.update(cash_flow_on_assets=float(quality[i]), book_to_market=float(value[i]),
                         quality_percentile=float(q), value_percentile=float(v))
            yield weight * q + (1 - weight) * v, audit


def evaluate(job):
    """Screen the provided population and keep an explicit reason for every exclusion."""
    _fields(job, "strategy_id as_of parameters stocks source")
    method, params = job["strategy_id"], job["parameters"]
    require(type(method) is str and method in PARAMETERS, "UNKNOWN_STRATEGY")
    cutoff = _date(job["as_of"])
    _identifier(job["source"])
    _fields(params, PARAMETERS[method])
    for key, value in params.items():
        low, high = LIMITS[key]
        require(type(value) is int and low <= value <= high, "INVALID_" + key.upper())
    require(type(job["stocks"]) is list and 1 <= len(job["stocks"]) <= 50000, "STOCK_COUNT")
    symbols, issuers, accessions = set(), set(), {}
    groups, scores, coverage = defaultdict(list), [], []
    for stock in job["stocks"]:
        require(type(stock) is dict and STOCK <= stock.keys() <= STOCK | {"common_cap_usd", "cap_on"},
                "INVALID_STOCK_FIELDS")
        symbol, issuer = _identifier(stock["symbol"]), _identifier(stock["issuer_id"])
        require(symbol.casefold() not in symbols and issuer.casefold() not in issuers,
                "DUPLICATE_SYMBOL_OR_ISSUER")
        symbols.add(symbol.casefold())
        issuers.add(issuer.casefold())
        audit = dict(symbol=symbol, issuer_id=issuer, sic=stock["sic"], reports=[],
                     identity_on=stock["identity_on"], reason="SCORED")
        coverage.append(audit)
        result = _observation(stock, cutoff, method, params, accessions, audit)
        if isinstance(result, str):
            audit["reason"] = result
        elif method == BLEND:
            groups[stock["sic"][:params["sic_digits"]]].append((audit, result))
        else:
            scores.append((result[0], audit))
    scores.extend(_blend(groups, params) if method == BLEND else [])
    scores.sort(key=lambda x: (-x[0], x[1]["symbol"]))
    ranking = [dict(symbol=a["symbol"], issuer_id=a["issuer_id"], score=float(v)) for v, a in scores]
    return dict(strategy_id=method, strategy_version="2.0.0", status="RESEARCH_ONLY",
                source=job["source"], as_of=job["as_of"], parameters=dict(params),
                supplied=len(coverage), scored=len(ranking), ranking=ranking,
                selected=ranking[:params["top_k"]], coverage=sorted(coverage, key=lambda a: a["symbol"]),
                earliest_entry="NEXT_SESSION", execution_authorized=False)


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
