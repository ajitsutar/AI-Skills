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

from desk_markets import check_sessions, factors, momentum, risk
from quant_data_contracts import day, finite, instant, require
from quant_identity import implementation_hash
from research_calendar import archived_grid, research_zone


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
    require(len(periods) >= 2, "NEED_TWO_DISTINCT_ANNUAL_PERIODS")
    latest, prior = sorted(periods, reverse=True)[:2]
    a, b = max(periods[latest]), max(periods[prior])
    start, new = periods[latest][a]
    old = periods[prior][b][1]
    require(start > prior, "OVERLAPPING_ANNUAL_PERIODS")
    require(old > 0 and new >= 0, "INVALID_REVENUE_BASE")
    ratio = Fraction(str(new)) / Fraction(str(old)) - 1
    growth = float(ratio)
    passes = ratio > Fraction(str(job["hurdle"]))
    note = (f"Revenue for the year ending {latest} changed {growth:.6g} versus the previous "
            f"reported year ending {prior}, which {'exceeds' if passes else 'does not exceed'} "
            f"the {job['hurdle']:.6g} growth hurdle. Filing dates cannot establish actual publication times.")
    return dict(decision="EXPAND" if passes else "REVIEW", growth=growth, latest_usd=new,
                previous_usd=old, latest_accession=a[1], previous_accession=b[1],
                latest_end=latest, note=note)


def _bars(job):
    from strategy_lab import bar_times

    require(isinstance(job["bars"], list), "EXPECTED_DAILY_BARS")
    cutoff = instant(job["as_of"])
    zone = research_zone(EASTERN)
    grid = archived_grid()
    official = {s[:10]: s.split()[1:] for s in grid["sessions"]}
    days, opens, closes = [], [], []
    for row in job["bars"]:
        if instant(row["timestamp"]) > cutoff:
            continue
        require(set(row) == {"timestamp", "session_open", "session_close", "available_at",
                             "open", "high", "low", "close", "volume"}, "EXPECTED_DAILY_BAR_FIELDS")
        stamp, op, cl = bar_times(row)
        session = stamp.astimezone(zone).date().isoformat()
        require(op < stamp == cl and op.astimezone(zone).date() == cl.astimezone(zone).date(),
                "INVALID_SESSION_CLOCK")
        if session in official:
            clocks = [instant(f"{session}T{hm}:00Z") for hm in official[session]]
            require([op, cl] == clocks, "OFFICIAL_SESSION_CLOCK_MISMATCH")
        o, h, low, c, volume = (row[k] for k in ("open", "high", "low", "close", "volume"))
        require(all(finite(x) and x > 0 for x in (o, h, low, c, volume))
                and low <= min(o, c) <= max(o, c) <= h, "INVALID_OHLC_OR_VOLUME")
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
    note = (f"{len(fills)} modeled next-open fills from cash leave the strategy "
            f"{decision.lower()} at the last close with equity {equity:.6g}. "
            "Closing drawdown omits intraday losses and the supplied opens cannot establish tradable fills.")
    return dict(decision=decision, equity=equity, max_drawdown=drawdown, fills=len(fills),
                first_entry=fills[0] if fills else None, last_fill=fills[-1] if fills else None,
                total_return=equity / initial - 1, note=note)


WORKFLOWS = dict(revenue=revenue, risk=risk, factors=factors, momentum=momentum, crossover=crossover)


def analyze(job):
    """Return a complete result or explicit refusal, never a partial calculation."""
    name = job.get("workflow") if type(job) is dict else None
    require(type(name) is str and name in WORKFLOWS, "UNKNOWN_WORKFLOW")
    try:
        result = WORKFLOWS[name](job)
        require(set(result) == {"decision", "note", *FIELDS[name].split()}, "UNEXPECTED_RESULT_FIELDS")
        json.dumps(result, allow_nan=False)
        return dict(status="COMPUTED", **result)
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError, AttributeError) as exc:
        reason = str(exc)
        # Do not echo arbitrary inputs into reports, including exception text.
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{2,90}", reason):
            reason = "INVALID_INPUT_OR_UNAVAILABLE_ESTIMATE"
        return dict(status="BLOCKED", decision="BLOCK", reason=reason,
                    note=f"{reason} prevents a reliable {name} calculation. Resolve this evidence gap before using the result.",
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


def report(raw, example=False):
    job = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique,
                     parse_constant=_float, parse_float=_float)
    result = analyze(job)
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
                             "Calendar dates beyond bundled coverage rely on supplied sessions."),
                input_sha256=sha256(raw).hexdigest(), implementation_sha256=implementation_hash(ROOT),
                version=(ROOT / "VERSION").read_text().strip(), python=sys.version.split()[0],
                modeled_trading_costs=0, **result)


def markdown(r):
    lines = [f"# {r['workflow'].title()} | {r['status']}", "",
             f"Decision: {r['decision']}  ", f"Through {r['cutoff'] or 'unknown cutoff'}", "", r["note"], ""]
    if r["example"]:
        lines.insert(2, "**Fictional example**  ")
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
    args = parser.parse_args()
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
        result = report(raw, bool(args.example))
    except (ValueError, OSError, ImportError, RecursionError, OverflowError) as exc:
        result = dict(status="BLOCKED", decision="BLOCK", execution_authorized=False,
                      reason="CHECK_INPUT_RUNTIME_AND_PACKAGE", error_type=type(exc).__name__)
    print(json.dumps(result, allow_nan=False, sort_keys=True)
          if args.json or "workflow" not in result else markdown(result))
    return 0 if result["status"] == "COMPUTED" else 2


if __name__ == "__main__":
    sys.exit(main())
