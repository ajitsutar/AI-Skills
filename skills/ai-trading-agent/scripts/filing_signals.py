"""Rank one annual financial statement signal for a supplied, dated issuer universe."""
import argparse
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
import math
from pathlib import Path

from quant_data_contracts import day, require, text


FLOW_FIELDS = {
    "profitability-variability": ("net_income",),
    "net-cash-payout": ("common_dividends", "common_repurchases", "common_issuance"),
    "free-cash-productivity": ("operating_cash_flow", "fixed_asset_purchases"),
    "repurchase-intensity": ("common_repurchases",),
}
SIGNALS = tuple(FLOW_FIELDS)
REPORT = set("issuer_id accession period_start period_end filed_on available_on currency assets".split())
OPTIONAL = set().union(*FLOW_FIELDS.values())
SIGNED = {"net_income", "operating_cash_flow"}


def _identifier(value):
    name = text(value, "IDENTIFIER_REQUIRED")
    require(name.isprintable(), "INVALID_IDENTIFIER")
    return name


def _date(value):
    return date.fromisoformat(day(value))


def _amount(field, value):
    if value is None:
        return None
    require(type(value) in (int, float, Decimal), "NUMBER_OR_NULL_REQUIRED")
    d = Decimal(str(value))
    require(d.is_finite() and len(d.as_tuple().digits) <= 30 and
            -24 <= d.as_tuple().exponent <= 24 and d.copy_abs() <= 10**24, "AMOUNT_OUT_OF_RANGE")
    require(field in SIGNED or d >= 0, "NONNEGATIVE_AMOUNT_REQUIRED")
    return Fraction(d)


def _reports(rows, issuer, cutoff, accessions):
    require(type(rows) is list, "REPORT_LIST_REQUIRED")
    by_end = {}
    for item in rows:
        require(type(item) is dict and REPORT <= item.keys() <= REPORT | OPTIONAL,
                "INVALID_REPORT_FIELDS")
        require(item["issuer_id"] == issuer, "ISSUER_MISMATCH")
        key = _identifier(item["accession"])
        require(key not in accessions, "DUPLICATE_ACCESSION")
        accessions.add(key)
        begin, end, filed, available = map(_date, (item["period_start"], item["period_end"],
                                                  item["filed_on"], item["available_on"]))
        require(330 <= (end - begin).days + 1 <= 400, "ANNUAL_PERIOD_REQUIRED")
        require(end <= filed <= available, "INCONSISTENT_PUBLICATION_DATES")
        if item["currency"] is not None:
            _identifier(item["currency"])
        values = {k: _amount(k, item.get(k)) for k in OPTIONAL | {"assets"}}
        if available < cutoff:
            by_end.setdefault(end, []).append((filed, begin, item, values))
    return by_end


def _score(signal, selected):
    """Sort with exact rational keys. Only round the displayed result."""
    if signal == "profitability-variability":
        ratios = [v["net_income"] / v["assets"] for v in selected]
        mean = sum(ratios) / len(ratios)
        variance = sum((x - mean) ** 2 for x in ratios) / (len(ratios) - 1)
        return -variance, -math.sqrt(variance) if variance else 0.0
    current, previous = selected
    if signal == "free-cash-productivity":
        flow = current["operating_cash_flow"] - current["fixed_asset_purchases"]
    else:
        flow = current["common_repurchases"]
        if signal == "net-cash-payout":
            flow += current["common_dividends"] - current["common_issuance"]
    ratio = 2 * flow / (current["assets"] + previous["assets"])
    return ratio, float(ratio)


def _rank(signal, years, cutoff, row, by_end, evidence):
    def missing(reason):
        evidence["reason"] = reason
        return None

    identity = row["identity_on"]
    if identity is None or not 1 <= (cutoff - _date(identity)).days <= 365:
        return missing("IDENTITY_UNAVAILABLE")
    ends = sorted(by_end, reverse=True)[:years]
    if len(ends) < years:
        return missing("INSUFFICIENT_HISTORY")
    if (cutoff - ends[0]).days > 550:
        return missing("STALE_PERIOD")
    selected = []
    for i, end in enumerate(ends):
        versions = by_end[end]
        newest = max(v[0] for v in versions)
        latest = [v for v in versions if v[0] == newest]
        if len(latest) != 1:
            return missing("AMBIGUOUS_VERSION")
        _, begin, report, values = latest[0]
        evidence["reports"].append({k: report[k] for k in sorted(REPORT - {"assets", "issuer_id"})})
        if i + 1 < years and (begin - ends[i + 1]).days != 1:
            return missing("NONCONSECUTIVE_HISTORY")
        if report["currency"] != "USD":
            return missing("USD_UNAVAILABLE")
        if not values["assets"]:
            return missing("POSITIVE_ASSETS_REQUIRED")
        if i == 0 or signal == "profitability-variability":
            absent = [k for k in FLOW_FIELDS[signal] if values[k] is None]
            if absent:
                evidence["missing"] = absent
                return missing("MISSING_FLOW")
        selected.append(values)
    return _score(signal, selected)


def evaluate(request):
    """Calculate a high-to-low ranking and account for every supplied issuer."""
    required = {"signal", "as_of_session", "securities"}
    require(type(request) is dict and required <= request.keys(), "INVALID_REQUEST")
    signal = request["signal"]
    require(type(signal) is str and signal in SIGNALS, "UNKNOWN_SIGNAL")
    variable = signal == "profitability-variability"
    require(request.keys() <= required | ({"years"} if variable else set()), "UNEXPECTED_FIELDS")
    years = request.get("years", 3 if variable else 2)
    require(type(years) is int and 2 <= years <= 10, "INVALID_YEARS")
    cutoff = _date(request["as_of_session"])
    require(type(request["securities"]) is list, "SECURITY_LIST_REQUIRED")
    symbols, issuers, accessions = set(), set(), set()
    coverage, scores = [], []
    for row in request["securities"]:
        require(type(row) is dict and row.keys() == {"symbol", "issuer_id", "identity_on", "reports"},
                "INVALID_SECURITY_FIELDS")
        symbol, issuer = _identifier(row["symbol"]), _identifier(row["issuer_id"])
        require(symbol.casefold() not in symbols and issuer not in issuers, "DUPLICATE_SYMBOL_OR_ISSUER")
        symbols.add(symbol.casefold())
        issuers.add(issuer)
        by_end = _reports(row["reports"], issuer, cutoff, accessions)
        evidence = dict(symbol=symbol, issuer_id=issuer, identity_on=row["identity_on"], reports=[])
        result = _rank(signal, years, cutoff, row, by_end, evidence)
        if result is not None:
            key, score = result
            evidence["reason"] = "SCORED"
            scores.append((-key, symbol, issuer, score))
        coverage.append(evidence)
    return dict(signal=signal, as_of_session=cutoff.isoformat(), years=years,
                supplied=len(coverage), scored=len(scores),
                ranking=[dict(symbol=s, issuer_id=u, score=v) for _, s, u, v in sorted(scores)],
                coverage=sorted(coverage, key=lambda r: r["symbol"]))


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "DUPLICATE_JSON_KEY")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    args = parser.parse_args()
    try:
        payload = json.loads(args.request.read_text(encoding="utf-8"),
                             parse_float=Decimal, object_pairs_hook=_unique)
        print(json.dumps(evaluate(payload), allow_nan=False, sort_keys=True))
    except (ValueError, OSError, InvalidOperation) as error:
        parser.exit(2, str(error) + "\n")


if __name__ == "__main__":
    main()
