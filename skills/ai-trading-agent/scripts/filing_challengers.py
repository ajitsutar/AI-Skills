"""Rank annual asset growth and cash-flow operating accruals from dated supplied filings."""
import argparse
from datetime import date
from fractions import Fraction
import json
from pathlib import Path

from point_in_time_data import strict_load
from quant_data_contracts import day, require, text

SIGNALS = ("asset_growth", "operating_accruals")
FIELDS = {"issuer_id", "accession", "period_end", "filed_on", "sic", "currency",
          "assets", "net_income", "operating_cash_flow"}


def iso(value):
    return date.fromisoformat(day(value))


def number(value):
    if value is None:
        return None
    require(type(value) in (int, float) and abs(value) <= 10**100 and
            (not value or abs(value) >= 1e-100), "EXPECTED_FINITE_MONETARY_AMOUNT_OR_NULL")
    return Fraction(str(value))


def score_security(security, cutoff):
    require(isinstance(security, dict) and set(security) ==
            {"symbol", "issuer_id", "identity_on", "reports"}, "INVALID_SECURITY_FIELDS")
    symbol = text(security["symbol"], "SYMBOL_REQUIRED")
    issuer = text(security["issuer_id"], "ISSUER_ID_REQUIRED")
    require(isinstance(security["reports"], list), "REPORT_LIST_REQUIRED")
    scores = {}
    reasons = []
    evidence = {"symbol": symbol, "issuer_id": issuer, "identity_on": security["identity_on"],
                "period_ends": [], "accessions": [], "reasons": reasons}
    if security["identity_on"] is None or not 1 <= (cutoff - iso(security["identity_on"])).days <= 365:
        reasons.append("DATED_IDENTITY_UNAVAILABLE")
        return scores, evidence
    by_period = {}
    seen = set()
    for report in security["reports"]:
        require(isinstance(report, dict) and set(report) == FIELDS, "INVALID_ANNUAL_REPORT_FIELDS")
        require(report["issuer_id"] == issuer, "ISSUER_MISMATCH")
        accession = text(report["accession"], "ACCESSION_REQUIRED")
        require(accession not in seen, "DUPLICATE_ACCESSION")
        seen.add(accession)
        filed, period = iso(report["filed_on"]), iso(report["period_end"])
        require(filed >= period, "FILING_PRECEDES_PERIOD_END")
        if filed < cutoff:
            by_period.setdefault(period, []).append((filed, report))
    periods = sorted(by_period, reverse=True)[:2]
    if len(periods) != 2 or (cutoff - periods[0]).days > 550 or not 330 <= (periods[0] - periods[1]).days <= 400:
        reasons.append("RECENT_CONSECUTIVE_ANNUAL_PERIODS_UNAVAILABLE")
        return scores, evidence
    reports = []
    for period in periods:
        versions = by_period[period]
        last = max(filed for filed, _ in versions)
        latest = [r for filed, r in versions if filed == last]
        if len(latest) != 1:
            reasons.append("AMBIGUOUS_LATEST_FILING_DATE")
            return scores, evidence
        reports.append(latest[0])
        evidence["period_ends"].append(period.isoformat())
        evidence["accessions"].append(latest[0]["accession"])
    current, previous = reports
    sic = current["sic"]
    if type(sic) is not int or not 100 <= sic <= 9999 or 6000 <= sic <= 6999:
        reasons.append("FINANCIAL_OR_UNKNOWN_SIC")
        return scores, evidence
    if any(r["currency"] != "USD" for r in reports):
        reasons.append("USD_PAIR_UNAVAILABLE")
        return scores, evidence
    assets, prior_assets = (number(r["assets"]) for r in reports)
    if assets is None or prior_assets is None or min(assets, prior_assets) <= 0:
        reasons.append("POSITIVE_ASSET_PAIR_UNAVAILABLE")
        return scores, evidence
    scores["asset_growth"] = 1 - assets / prior_assets
    income, cash_flow = number(current["net_income"]), number(current["operating_cash_flow"])
    if income is None or cash_flow is None:
        reasons.append("ANNUAL_INCOME_OR_CASH_FLOW_UNAVAILABLE")
    else:
        scores["operating_accruals"] = 2 * (cash_flow - income) / (assets + prior_assets)
    return scores, evidence


def analyze(request):
    require(isinstance(request, dict) and set(request) == {"as_of_session", "securities"},
            "EXPECTED_AS_OF_SESSION_AND_SECURITIES")
    cutoff = iso(request["as_of_session"])
    require(isinstance(request["securities"], list), "SECURITY_LIST_REQUIRED")
    rankings = {name: [] for name in SIGNALS}
    coverage = []
    seen = set()
    for security in request["securities"]:
        scores, evidence = score_security(security, cutoff)
        symbol, issuer = evidence["symbol"], evidence["issuer_id"]
        require(symbol not in seen, "DUPLICATE_SYMBOL")
        seen.add(symbol)
        coverage.append(evidence)
        for name, score in scores.items():
            rankings[name].append((score, symbol, issuer))
    for name, rows in rankings.items():
        rankings[name] = [{"symbol": symbol, "issuer_id": issuer, "score": float(score)}
                          for score, symbol, issuer in sorted(rows, key=lambda r: (-r[0], r[1]))]
    return {"as_of_session": cutoff.isoformat(), "rankings": rankings,
            "coverage": sorted(coverage, key=lambda r: r["symbol"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    args = parser.parse_args()
    try:
        output = analyze(strict_load(args.request.read_bytes()))
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    main()
