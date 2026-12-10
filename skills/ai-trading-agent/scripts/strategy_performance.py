"""Reconcile sampled test and forward-paper metrics against registered local records."""
from datetime import datetime, timezone
from decimal import Decimal, DecimalException, localcontext
import hashlib

from accounting_tools import time_weighted_return
from handoff_report import strict_json
from institutional_acceptance import MAX_BYTES, _path, exact, require, text
from quant_data_contracts import instant
from risk_engine import dec


PHASES = ("test", "forward_paper")
EXPECTED_KIND = {"test": "historical_reconstruction", "forward_paper": "forward_paper_journal"}
EXCESS = "net_excess_return_vs_matched_benchmark"
EXPECTANCY = "net_expectancy_per_trade"
ERRORS = (ValueError, KeyError, TypeError, OSError, DecimalException, OverflowError, RecursionError)


def amount(value):
    number = dec(value)
    require(len(number.as_tuple().digits) <= 36 and number.adjusted() <= 36 and number.as_tuple().exponent >= -36,
            "AMOUNT_OUTSIDE_SUPPORTED_PRECISION")
    return number


def registered(root, report, path):
    text(path, "registered path")
    require(path in report["evidence_refs"] and path in report["input_hashes"],
            "PERFORMANCE_SOURCE_MUST_BE_A_REGISTERED_EVIDENCE_REF")
    with _path(root, path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "PERFORMANCE_SOURCE_SIZE_LIMIT")
    require(hashlib.sha256(raw).hexdigest() == report["input_hashes"][path].lower(),
            "PERFORMANCE_SOURCE_HASH_MISMATCH")
    return strict_json(raw)


def coverage(rows, expected, cutoff):
    require(isinstance(rows, list), "MARK_ROWS_REQUIRED")
    by_time, duplicate, unavailable = {}, set(), set()
    for row in rows:
        at, available = instant(row["at"]), instant(row["available_at"])
        require(at <= available, "MARK_AVAILABLE_BEFORE_VALUATION")
        if at in by_time:
            duplicate.add(at)
        if available > cutoff:
            unavailable.add(at)
        by_time[at] = row
    times = set(by_time)
    def labels(items):
        return [at.isoformat() for at in sorted(items)]
    return by_time, {
        "expected": len(expected), "supplied": len(rows),
        "missing": labels(set(expected) - times), "unexpected": labels(times - set(expected)),
        "duplicated": labels(duplicate), "unavailable_as_of": labels(unavailable),
        "future_expected": labels(at for at in expected if at > cutoff),
    }


def measure(expected, portfolio, benchmark, *, include_periods=False):
    opening = portfolio[expected[0]]
    exact(opening, ("at", "available_at", "net_nav"), "opening portfolio mark")
    initial = previous = amount(opening["net_nav"])
    require(initial > 0, "POSITIVE_OPENING_NAV_REQUIRED")
    levels = []
    for at in expected:
        item = benchmark[at]
        exact(item, ("at", "available_at", "level"), "benchmark mark")
        level = amount(item["level"])
        require(level >= 0 and (not levels or levels[-1] > 0 or level == 0),
                "INVALID_TOTAL_RETURN_BENCHMARK_PATH")
        levels.append(level)
    require(levels[0] > 0, "POSITIVE_OPENING_BENCHMARK_REQUIRED")
    flows, seen, net_trade_pnl, costs = [], set(), Decimal(0), Decimal(0)
    all_trades_known, total_loss = True, False
    missing_bridges = []
    periods = []
    growth = Decimal(1)
    for i, (start, end) in enumerate(zip(expected, expected[1:])):
        row = portfolio[end]
        exact(row, ("at", "available_at", "net_nav", "gross_pnl", "costs", "end_external_flow",
                    "closed_trades"), "closing portfolio mark")
        require(row["net_nav"] is not None and row["end_external_flow"] is not None,
                "NET_NAV_AND_PERIOD_END_FLOW_REQUIRED:" + row["at"])
        nav, flow = amount(row["net_nav"]), amount(row["end_external_flow"])
        before_flow = nav - flow
        require(nav >= 0 and before_flow >= 0, "NEGATIVE_NAV")
        require(previous > 0 or total_loss and before_flow == 0, "ZERO_OPENING_CAPITAL_FOR_INTERVAL")
        if include_periods:
            require(previous > 0 and levels[i] > 0, "INTERVAL_RETURN_UNDEFINED_AFTER_ZERO_CAPITAL")
            factor = before_flow / previous
            growth *= factor
            periods.append({"at": end.isoformat(), "interval_net_return": str(factor - 1),
                            "cumulative_net_return": str(growth - 1),
                            "interval_benchmark_return": str(levels[i + 1] / levels[i] - 1),
                            "cumulative_benchmark_return": str(levels[i + 1] / levels[0] - 1)})
        gross = amount(row["gross_pnl"]) if row["gross_pnl"] is not None else None
        cost = amount(row["costs"]) if row["costs"] is not None else None
        require(cost is None or cost >= 0, "NEGATIVE_COST")
        if gross is None or cost is None:
            missing_bridges.append(row["at"])
        else:
            require(previous + gross - cost == before_flow, "NAV_GROSS_COST_FLOW_BRIDGE_MISMATCH:" + row["at"])
            costs += cost
        total_loss = total_loss or before_flow == 0
        if not total_loss:
            require(nav > 0 or end == expected[-1], "FULL_WITHDRAWAL_BEFORE_END")
            if end < expected[-1]:
                flows.append(dict(at=row["at"], pre_flow_equity=str(before_flow),
                                  post_flow_equity=str(nav), external_flow=str(flow)))
        previous = nav
        trades = row["closed_trades"]
        if trades is None:
            all_trades_known = False
            continue
        require(isinstance(trades, list), "CLOSED_TRADE_LIST_OR_NULL_REQUIRED")
        for trade in trades:
            exact(trade, ("id", "closed_at", "gross_pnl", "fees", "slippage"), "closed trade")
            trade_id = text(trade["id"], "trade id")
            require(trade_id not in seen, "DUPLICATE_CLOSED_TRADE")
            require(start < instant(trade["closed_at"]) <= end, "TRADE_OUTSIDE_CLOSING_INTERVAL")
            seen.add(trade_id)
            fees, slippage = amount(trade["fees"]), amount(trade["slippage"])
            require(fees >= 0 and slippage >= 0, "NEGATIVE_TRADE_COST")
            net_trade_pnl += amount(trade["gross_pnl"]) - fees - slippage

    if total_loss:
        net_return, drawdown = Decimal(-1), Decimal(1)
    else:
        performance = time_weighted_return(initial, opening["at"], flows, before_flow, row["at"])
        net_return = dec(performance["time_weighted_return"])
        drawdown = dec(performance["sampled_drawdown"])
    benchmark_return = levels[-1] / levels[0] - 1
    result = {
        "portfolio_net_total_return": str(net_return), "benchmark_total_return": str(benchmark_return),
        EXCESS: str(net_return - benchmark_return), "max_drawdown": str(drawdown),
        "missing_cost_bridges": missing_bridges,
        "costs_in_portfolio_bridges": None if missing_bridges else str(costs),
        "closed_trade_rows_supplied": len(seen),
        "trades": len(seen) if all_trades_known else None,
        EXPECTANCY: str(net_trade_pnl / len(seen)) if all_trades_known and seen else None,
    }
    if include_periods:
        result["periods"] = periods
    return result


def assess_phase(root, report, criteria, spec, phase, cutoff, output):
    selection = spec[phase]
    exact(selection, ("expected_marks", "portfolio_file", "benchmark_file"), "phase schedule")
    grid = selection["expected_marks"]
    require(isinstance(grid, list) and len(grid) >= 2, "OPENING_AND_CLOSING_MARKS_REQUIRED")
    expected = [instant(value) for value in grid]
    require(all(a < b for a, b in zip(expected, expected[1:])), "STRICTLY_INCREASING_MARK_GRID_REQUIRED")
    window = report["windows"][phase]
    require((expected[0], expected[-1]) == (instant(window["start"]), instant(window["end"])),
            "REGISTERED_GRID_AND_REPORT_WINDOW_DIFFER")
    portfolio = registered(root, report, selection["portfolio_file"])
    benchmark = registered(root, report, selection["benchmark_file"])
    exact(portfolio, ("setup", "version", "phase", "currency", "source_kind", "flow_basis",
                      "cost_basis", "marks"), "portfolio source")
    exact(benchmark, ("benchmark", "phase", "currency", "basis", "marks"), "benchmark source")
    require(all(portfolio[k] == spec[k] for k in ("setup", "version", "currency"))
            and portfolio["phase"] == phase and portfolio["source_kind"] == EXPECTED_KIND[phase],
            "PORTFOLIO_SCOPE_OR_SOURCE_KIND_MISMATCH")
    require(benchmark["benchmark"] == spec["benchmark"] and benchmark["currency"] == spec["currency"]
            and benchmark["phase"] == phase and benchmark["basis"] == "reinvested_total_return_index",
            "BENCHMARK_SCOPE_OR_RETURN_BASIS_MISMATCH")
    require(portfolio["flow_basis"] == "all_external_flows_at_period_end"
            and portfolio["cost_basis"] in ("modeled", "journaled"), "FLOW_OR_COST_BASIS_UNSUPPORTED")
    positions, port_coverage = coverage(portfolio["marks"], expected, cutoff)
    index, bench_coverage = coverage(benchmark["marks"], expected, cutoff)
    output.update(portfolio_coverage=port_coverage, benchmark_coverage=bench_coverage,
                  cost_basis=portfolio["cost_basis"], source_kind=portfolio["source_kind"])
    issues = ("missing", "unexpected", "duplicated", "unavailable_as_of", "future_expected")
    require(not any(c[key] for c in (port_coverage, bench_coverage) for key in issues),
            "VALUATION_GRID_INCOMPLETE_OR_INADMISSIBLE")
    facts = measure(expected, positions, index)
    output["calculated"] = facts
    claims = report[phase + "_metrics"]
    failures = output["issues"]
    if facts["missing_cost_bridges"]:
        failures.append("GROSS_PNL_OR_COST_BRIDGES_UNAVAILABLE")
    matches = {}
    for field in ("trades", EXPECTANCY, "max_drawdown", EXCESS):
        value = facts[field]
        if value is None:
            matches[field] = "UNESTABLISHED"
        else:
            tolerance = Decimal(0) if field == "trades" else Decimal("1e-10")
            matches[field] = "MATCH" if abs(dec(value) - amount(claims[field])) <= tolerance else "MISMATCH"
        if matches[field] != "MATCH":
            failures.append(field + ":" + matches[field])
    output["claim_checks"] = matches
    if facts["trades"] is not None and facts["trades"] < amount(criteria[phase + "_min_trades"]):
        failures.append("RECOMPUTED_TRADE_COUNT_BELOW_MINIMUM")
    if facts[EXPECTANCY] is not None and dec(facts[EXPECTANCY]) <= amount(criteria["min_net_expectancy_per_trade"]):
        failures.append("RECOMPUTED_EXPECTANCY_INSUFFICIENT")
    if dec(facts["max_drawdown"]) > amount(criteria["max_drawdown"]):
        failures.append("RECOMPUTED_DRAWDOWN_EXCEEDS_MAXIMUM")
    if dec(facts[EXCESS]) < amount(criteria["min_excess_return"]):
        failures.append("RECOMPUTED_EXCESS_RETURN_BELOW_MINIMUM")


def reconcile(report, criteria, root, now=None):
    cutoff = now or datetime.now(timezone.utc)
    output = {"method": "registered-performance-marks-1", "as_of": cutoff.isoformat(),
              "phases": {}, "issues": [], "all_claims_and_criteria_met": False,
              "remaining_evidence": "Source authenticity, independent capture and completeness, prospective registration, trade/cost provenance, stress-cost survival and investment edge require separate evidence."}
    try:
        require(root is not None, "EVIDENCE_ROOT_REQUIRED")
        spec = criteria["performance_reconciliation"]
        exact(spec, ("setup", "version", "currency", "benchmark", "frozen_at", *PHASES), "performance protocol")
        for key in ("setup", "version", "currency", "benchmark"):
            text(spec[key], key)
        require(all(spec[k] == report[k] for k in ("setup", "version", "benchmark")),
                "REGISTERED_STRATEGY_OR_BENCHMARK_MISMATCH")
        if spec["frozen_at"] is None:
            output["issues"].append("PROTOCOL_FREEZE_TIME_UNAVAILABLE")
        else:
            frozen = instant(spec["frozen_at"])
            if frozen > cutoff or frozen >= instant(report["windows"]["forward_paper"]["start"]):
                output["issues"].append("PROTOCOL_NOT_FROZEN_BEFORE_FORWARD_START")
        for phase in PHASES:
            row = {"issues": []}
            output["phases"][phase] = row
            try:
                with localcontext() as context:
                    context.prec = 100
                    assess_phase(root, report, criteria, spec, phase, cutoff, row)
            except ERRORS as error:
                row["issues"].append(str(error))
            if row["issues"]:
                output["issues"].append(phase + ":PERFORMANCE_EVIDENCE_FAILED")
        output["all_claims_and_criteria_met"] = not output["issues"]
    except ERRORS as error:
        output["issues"].append(str(error))
    return output
