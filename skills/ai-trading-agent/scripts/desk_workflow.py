"""Offline calculation, validation and reporting for one dated research question."""
from __future__ import annotations

import argparse
from datetime import date
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))  # desk.py launches an isolated interpreter.

from desk_markets import EvidenceGap, desk_grid, check_sessions, factors, momentum, risk
from quant_data_contracts import day, finite, instant, require
from quant_identity import implementation_hash
from research_calendar import research_zone


FIELDS = {
    "revenue": "growth latest_usd previous_usd latest_accession previous_accession latest_end",
    "risk": "var expected_shortfall max_drawdown total_return observations worst_loss",
    "factors": "alpha market_beta spread_beta alpha_se alpha_t observations",
    "momentum": "score beta pairs excluded asset_return market_return",
    "crossover": "equity max_drawdown fills first_entry last_fill total_return",
}
EASTERN = "America/New_York"


def revenue(job):
    """Select distinct annual periods by conservative filing availability."""
    from primary_financial_data import extract

    require(set(job) == {"workflow", "cik", "concept", "as_of", "hurdle", "ticker", "payload"},
            "EXPECTED_REVENUE_FIELDS")
    instant(job["as_of"])
    concept = job["concept"]
    require(isinstance(concept, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", concept),
            "EXPECTED_SINGLE_US_GAAP_TAG")
    require(finite(job["hurdle"]), "INVALID_GROWTH_HURDLE")
    require(re.fullmatch(r"[A-Z][A-Z0-9.-]{0,15}", job["ticker"]), "INVALID_TICKER")
    spec = dict(name="revenue", namespace="us-gaap", tag=concept, unit="USD")
    block = job["payload"]["facts"]["us-gaap"][concept]["units"]["USD"]
    require(isinstance(block, list), "EXPECTED_USD_OBSERVATIONS")
    require(all(isinstance(r, dict) for r in block), "INVALID_USD_ROW")
    # Do not let unrelated quarterly facts stand in for annual observations.
    annual = [r for r in block if r["form"] in ("10-K", "10-K/A")]
    payload = {"cik": job["payload"]["cik"],
               "facts": {"us-gaap": {concept: {"units": {"USD": annual}}}}}
    rows = extract(payload, job["cik"], job["as_of"], [spec])["facts"]
    periods = {}
    for row in rows:
        if row["period_start"] is None:
            continue
        end = day(row["period_end"])
        start = day(row["period_start"])
        filed = day(row["filed"])
        if not 350 <= (date.fromisoformat(end) - date.fromisoformat(start)).days + 1 <= 380:
            continue
        require(end <= filed, "PERIOD_AFTER_FILING")
        require(abs(row["value"]) < 2**53, "CHECK_REVENUE_PRECISION")
        revision = (filed, row["accession"])
        choices = periods.setdefault(end, {})
        value = (start, row["value"])
        require(revision not in choices or choices[revision] == value, "CONFLICTING_ANNUAL_FACT")
        choices[revision] = value
    if len(periods) < 2:
        detail = (f"Only the year ending {next(iter(periods))} qualifies" if periods
                  else "No annual period qualifies")
        raise EvidenceGap("NEED_TWO_DISTINCT_ANNUAL_PERIODS",
                          f"{detail} by the cutoff. Verify two distinct eligible annual "
                          "USD periods before comparing growth with the hurdle.")
    latest, prior = sorted(periods, reverse=True)[:2]
    a, b = max(periods[latest]), max(periods[prior])
    start, new = periods[latest][a]
    old = periods[prior][b][1]
    require(start > prior, "OVERLAPPING_ANNUAL_PERIODS")
    require(old > 0 and new >= 0, "INVALID_REVENUE_BASE")
    ratio = Fraction(str(new)) / Fraction(str(old)) - 1
    growth = float(ratio)
    passes = ratio > Fraction(str(job["hurdle"]))
    comparison = "exceeds" if passes else "does not exceed"
    # Scaling a large finite input to percent can overflow. Keep decimal fractions
    # for extreme values and for distinct results that round to the same number.
    hurdle = job["hurdle"]
    if max(abs(growth), abs(hurdle)) < 1e6 and (
            f"{growth:.6%}" != f"{hurdle:.6%}" or ratio == Fraction(str(hurdle))):
        values = f"of {growth:.6%} {comparison} the {hurdle:.6%} hurdle"
    else:
        values = f"{comparison} the hurdle before rounding (growth {growth}, hurdle {hurdle}, decimal fractions)"
    note = (f"Annual revenue growth from {prior} to {latest} {values}. "
            "Filing dates cannot establish actual publication times.")
    return dict(decision="EXPAND" if passes else "REVIEW", growth=growth, latest_usd=new,
                previous_usd=old, latest_accession=a[1], previous_accession=b[1],
                latest_end=latest, note=note)


def _diagnostic_day(stamp, zone):
    # A presentation conversion must never mask the original validation code.
    try:
        return stamp.astimezone(zone).date().isoformat()
    except OverflowError:
        return stamp.date().isoformat() + " UTC"


def _bars(job):
    from strategy_lab import bar_times

    require(isinstance(job["bars"], list), "EXPECTED_DAILY_BARS")
    cutoff = instant(job["as_of"])
    zone = research_zone(EASTERN)
    grid = desk_grid()
    official = {s[:10]: s.split()[1:] for s in grid["sessions"]}
    days, opens, closes = [], [], []
    for row in job["bars"]:
        if instant(row["timestamp"]) > cutoff:
            continue
        required = {"timestamp", "session_open", "session_close", "available_at",
                    "open", "high", "low", "close", "volume"}
        missing = required.difference(row)
        if missing:
            session = _diagnostic_day(instant(row["timestamp"]), zone)
            raise EvidenceGap("EXPECTED_DAILY_BAR_FIELDS",
                              f"The {job['symbol']} bar for {session} lacks {', '.join(sorted(missing))}. "
                              "Verify the complete bar before replaying fills.")
        require(set(row) == required, "EXPECTED_DAILY_BAR_FIELDS")
        try:
            stamp, op, cl = bar_times(row)
        except ValueError as exc:
            if str(exc) != "BAR_NOT_AVAILABLE_AT_DECISION_CLOSE":
                raise
            stamp = instant(row["timestamp"])
            session = _diagnostic_day(stamp, zone)
            when = "after" if instant(row["available_at"]) > stamp else "before"
            raise EvidenceGap(str(exc), f"The {job['symbol']} bar for {session} records availability "
                              f"{when} its timestamp. Verify both against the session close "
                              "before replaying signals.") from exc
        session = stamp.astimezone(zone).date().isoformat()
        require(op < stamp == cl and op.astimezone(zone).date() == cl.astimezone(zone).date(),
                "INVALID_SESSION_CLOCK")
        if session in official:
            clocks = [instant(f"{session}T{hm}:00Z") for hm in official[session]]
            require([op, cl] == clocks, "OFFICIAL_SESSION_CLOCK_MISMATCH")
        o, h, low, c = (row[k] for k in ("open", "high", "low", "close"))
        for field in ("open", "high", "low", "close", "volume"):
            value = row[field]
            if not (finite(value) and value > 0):
                raise EvidenceGap("INVALID_OHLC_OR_VOLUME",
                                  f"The {field} for {job['symbol']} on {session} is missing or invalid. "
                                  "Verify a positive observation before replaying fills.")
        if not low <= min(o, c) <= max(o, c) <= h:
            raise EvidenceGap("INVALID_OHLC_OR_VOLUME", f"The {job['symbol']} bar for {session} "
                              "has an inconsistent range. Check its high and low against "
                              "the open and close before modeling fills.")
        days.append(session)
        opens.append(o)
        closes.append(c)
    require(days and stamp == cutoff, "NEED_EXACT_AS_OF_CLOSE")
    require("sessions" not in job or isinstance(job["sessions"], list), "INVALID_SESSIONS")
    check_sessions(days, job.get("sessions"))
    return days, opens, closes


def crossover(job):
    """Model fills one session after a close signal. Leave a final pending order unfilled."""
    required = {"workflow", "symbol", "bars", "as_of", "fast", "slow"}
    require(required <= set(job) <= required | {"initial_cash", "sessions"}, "EXPECTED_CROSSOVER_FIELDS")
    require(re.fullmatch(r"[A-Z][A-Z0-9.-]{0,15}", job["symbol"]), "INVALID_SYMBOL")
    fast, slow = job["fast"], job["slow"]
    require(type(fast) is type(slow) is int and 0 < fast < slow, "REQUIRE_POSITIVE_FAST_BELOW_SLOW")
    initial = job.get("initial_cash", 100)
    require(finite(initial) and initial > 0, "INVALID_INITIAL_CASH")
    days, opens, closes = _bars(job)
    require(len(days) >= slow, "INSUFFICIENT_HISTORY")
    cash = peak = initial
    shares = drawdown = 0.0
    fills = []
    previous = target = None
    prices = [Fraction(str(x)) for x in closes]
    fast_sum = slow_sum = 0
    for i, close in enumerate(closes):
        fast_sum += prices[i]
        slow_sum += prices[i]
        if i >= fast:
            fast_sum -= prices[i-fast]
        if i >= slow:
            slow_sum -= prices[i-slow]
        if target is not None and target != bool(shares):
            if target:
                shares, cash = cash / opens[i], 0.0
                require(shares > 0, "INVALID_POSITION_SIZE")
            else:
                cash, shares = shares * opens[i], 0.0
            fills.append(days[i])
        equity = shares * close + cash
        require(finite(equity) and equity > 0, "INVALID_EQUITY")
        peak = max(peak, equity)
        drawdown = max(drawdown, 1 - equity / peak)
        target = None
        if i + 1 >= slow:
            # Compare decimal price sums by cross multiplication to preserve ties.
            delta = fast_sum * slow - slow_sum * fast
            if previous is not None:
                if previous <= 0 < delta:
                    target = True
                elif previous >= 0 > delta:
                    target = False
            previous = delta
    decision = "LONG" if shares else "CASH"
    pending = target is not None and target != bool(shares)
    limit = ("The last signal has no following open to fill it, so holdings stay unchanged."
             if pending else "Closing drawdown misses intraday losses and modeled opens cannot prove execution.")
    note = (f"Starting in cash, the replay records {len(fills)} next-open fills and ends "
            f"{'long' if shares else 'in cash'} with equity {equity:.6g}. {limit}")
    return dict(decision=decision, equity=equity, max_drawdown=drawdown, fills=len(fills),
                first_entry=fills[0] if fills else None, last_fill=fills[-1] if fills else None,
                total_return=equity / initial - 1, note=note)


WORKFLOWS = dict(revenue=revenue, risk=risk, factors=factors, momentum=momentum, crossover=crossover)


# Only fixed descriptions and validated context enter the report.
GAP_NOTES = {
    "NO_RESIDUAL_VARIATION_FOR_HAC":
        "The factors leave no measurable residual variation. "
        "The error estimate cannot support a significance test for alpha.",
    "NEED_AT_LEAST_20_RETURNS":
        "Fewer than 20 daily returns are available. Supply a longer aligned history to estimate alpha.",
    "XNYS_SESSION_MISMATCH":
        "The supplied dates differ from the exchange calendar. "
        "Resolve missing or extra sessions before using adjacent returns.",
    "ACCESSION_INVALID":
        "The SEC accession must contain ASCII digits in 10-2-6 groups separated by hyphens. "
        "Verify the original filing identifier before comparing revisions.",
    "CONFLICTING_ANNUAL_FACT":
        "The same annual revision has conflicting observations. "
        "Reconcile its period and value before calculating growth.",
    "OVERLAPPING_ANNUAL_PERIODS":
        "The latest annual period overlaps the previous one. "
        "Verify the fiscal dates before interpreting annual growth.",
    "INVALID_REVENUE_BASE":
        "Growth needs a positive prior value and nonnegative current revenue. "
        "Check both annual amounts before applying the hurdle.",
    "OFFICIAL_SESSION_CLOCK_MISMATCH":
        "The supplied opening or closing time differs from exchange hours. "
        "Reconcile session times before using the signal.",
    "NEED_EXACT_AS_OF_CLOSE":
        "No retained final close matches the requested instant. Check the cutoff before reporting ending equity.",
    "INSUFFICIENT_HISTORY":
        "There are too few closes for the slow average. Supply its full window before assessing a crossover.",
}


def analyze(job, *, raw_workflow=None):
    """Return a complete result or explicit refusal, never a partial calculation."""
    name = job.get("workflow") if type(job) is dict else None
    require(type(name) is str and name in WORKFLOWS, "UNKNOWN_WORKFLOW")
    try:
        if raw_workflow is not None:
            require(raw_workflow == name, "RAW_WORKFLOW_MISMATCH")
            from desk_exports import prepare
            job = prepare(job)
        result = WORKFLOWS[name](job)
        require(set(result) == {"decision", "note", *FIELDS[name].split()}, "UNEXPECTED_RESULT_FIELDS")
        json.dumps(result, allow_nan=False)
        return dict(status="COMPUTED", **result)
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError, AttributeError) as exc:
        reason = str(exc)
        # Do not echo arbitrary inputs into reports, including exception text.
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{2,90}", reason):
            reason = "INVALID_INPUT_OR_UNAVAILABLE_ESTIMATE"
        note = exc.note if isinstance(exc, EvidenceGap) else GAP_NOTES.get(
            reason, f"{reason} prevents a reliable {name} calculation. Check the required inputs before using the result.")
        return dict(status="BLOCKED", decision="BLOCK", reason=reason, note=note,
                    **dict.fromkeys(FIELDS[name].split()))


def _unique(items):
    result = {}
    for key, val in items:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = val
    return result


def _float(s):
    v = float(s)
    require(math.isfinite(v), "NONFINITE_NUMBER")
    return v


def report(raw, example=False, *, raw_workflow=None):
    job = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique,
                     parse_constant=_float, parse_float=_float)
    result = analyze(job, raw_workflow=raw_workflow)
    name = job["workflow"]
    cutoff = job.get("as_of" if name in ("revenue", "crossover") else "cutoff")
    try:
        if name in ("revenue", "crossover"):
            instant(cutoff)
        else:
            day(cutoff)
    except (ValueError, TypeError, OverflowError):
        cutoff = None
    return dict(workflow=name, cutoff=cutoff, example=example, execution_authorized=False,
                assumptions=("Supplied observations and availability are unverified. "
                             "Daily market workflows require complete bundled XNYS coverage."),
                input_sha256=sha256(raw).hexdigest(), implementation_sha256=implementation_hash(ROOT),
                version=(ROOT / "VERSION").read_text().strip(), python=sys.version.split()[0],
                modeled_trading_costs=0, **result)


def markdown(r):
    lines = [f"# {r['workflow'].title()} | {r['status']}", "",
             f"Decision: {r['decision']}  ", f"Through {r['cutoff'] or 'unknown cutoff'}", "", r["note"], ""]
    if r["example"]:
        lines.insert(2, "**Fictional example**  ")
    if r["status"] == "BLOCKED":
        lines.append(f"Reason code: `{r['reason']}`")
    if r["status"] == "COMPUTED":
        for k in FIELDS[r["workflow"]].split():
            v = r[k]
            lines.append(f"- {k.replace('_', ' ').capitalize()} = {json.dumps(v, allow_nan=False)}")
    lines += ["", r["assumptions"], "", "Offline research only. Zero modeled trading costs. No execution authority.",
              f"Skill {r['version']} / Python {r['python']}  ",
              f"Input SHA-256 `{r['input_sha256']}`  ",
              f"Implementation SHA-256 `{r['implementation_sha256']}`"]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("input", nargs="?")
    group.add_argument("--example", choices=sorted(FIELDS))
    parser.add_argument("--show-input", action="store_true", help="Print example JSON instead of running it")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--raw", choices=sorted(FIELDS), action="append",
                        help="Join embedded CSV texts for this workflow")
    args = parser.parse_args()
    if args.raw and (len(args.raw) != 1 or args.example or args.show_input):
        parser.error("use --raw once with an input file or -")
    try:
        if args.example:
            from desk_examples import sample
            raw = (json.dumps(sample(args.example), indent=2, allow_nan=False) + "\n").encode()
            if args.show_input:
                sys.stdout.buffer.write(raw)
                return 0
        else:
            if args.show_input:
                parser.error("--show-input requires --example")
            raw = sys.stdin.buffer.read() if args.input == "-" else Path(args.input).read_bytes()
        result = report(raw, bool(args.example), raw_workflow=args.raw[0] if args.raw else None)
    except (ValueError, OSError, ImportError, RecursionError, OverflowError) as exc:
        result = dict(status="BLOCKED", decision="BLOCK", execution_authorized=False,
                      reason="CHECK_INPUT_RUNTIME_AND_PACKAGE", error_type=type(exc).__name__)
    print(json.dumps(result, allow_nan=False, sort_keys=True)
          if args.json or "workflow" not in result else markdown(result))
    return 0 if result["status"] == "COMPUTED" else 2


if __name__ == "__main__":
    sys.exit(main())
