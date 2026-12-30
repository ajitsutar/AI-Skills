"""Compare funded, long-only catalog portfolios on a common registered valuation grid."""
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import hashlib

from experiment_registry import MAX_BYTES
from institutional_acceptance import exact
from handoff_report import strict_json
from quant_data_contracts import instant, require, text
from strategy_performance import EXPECTED_KIND, amount, coverage, measure


SLOT_RELATIVE_TOLERANCE = Decimal("1e-8")
RETURN_TIE_TOLERANCE = Decimal("1e-24")


def retained(registry, link, role):
    matches = [artifact for artifact in link["result_artifacts"] if artifact["role"] == role]
    require(len(matches) == 1, "ONE_RETAINED_ARTIFACT_REQUIRED:" + role)
    artifact = matches[0]
    path = registry.blobs / artifact["sha256"]
    require(not registry.blobs.is_symlink() and not path.is_symlink(), "REDIRECTED_PERFORMANCE_SOURCE")
    with path.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    require(len(raw) == artifact["bytes"] and len(raw) <= MAX_BYTES and
            hashlib.sha256(raw).hexdigest() == artifact["sha256"], "PERFORMANCE_SOURCE_HASH_MISMATCH")
    return strict_json(raw)


def protocol_for(contract):
    protocol = contract["selection"].get("performance_protocol")
    required = {"schema_version", "phase", "currency", "benchmark", "expected_marks", "slot_count"}
    require(isinstance(protocol, dict) and required <= protocol.keys() <= required | {"cash_reserve_fraction", "quantity_step"},
            "INVALID_REGISTERED_PERFORMANCE_PROTOCOL")
    require(type(protocol["schema_version"]) is int and protocol["schema_version"] == 1, "PERFORMANCE_PROTOCOL_VERSION")
    phase = protocol["phase"]
    require(isinstance(phase, str) and phase in EXPECTED_KIND, "UNKNOWN_PERFORMANCE_PHASE")
    require((phase == "forward_paper") == (contract["purpose"] == "forward_paper"), "REGISTERED_PHASE_MISMATCH")
    text(protocol["currency"], "CURRENCY_REQUIRED")
    text(protocol["benchmark"], "BENCHMARK_REQUIRED")
    require(protocol["benchmark"] == contract["conventions"]["benchmark"], "REGISTERED_BENCHMARK_MISMATCH")
    require(type(protocol["slot_count"]) is int and protocol["slot_count"] > 0, "POSITIVE_FUNDED_SLOT_COUNT_REQUIRED")
    require(0 <= amount(protocol.get("cash_reserve_fraction", 0)) < 1, "INVALID_CASH_RESERVE_FRACTION")
    if "quantity_step" in protocol:
        require(amount(protocol["quantity_step"]) > 0, "POSITIVE_QUANTITY_STEP_REQUIRED")
    values = protocol["expected_marks"]
    require(isinstance(values, list) and len(values) >= 2, "OPENING_AND_CLOSING_MARKS_REQUIRED")
    grid = [instant(value) for value in values]
    require(all(a < b for a, b in zip(grid, grid[1:])), "STRICTLY_INCREASING_MARK_GRID_REQUIRED")
    require(instant(contract["evaluation_start"]) <= grid[0] and grid[-1] == instant(contract["evaluation_end"]),
            "REGISTERED_GRID_OUTSIDE_EVALUATION")
    return protocol, grid


def checked_marks(rows, grid, cutoff):
    indexed, counts = coverage(rows, grid, cutoff)
    require(not any(counts[k] for k in ("missing", "unexpected", "duplicated", "unavailable_as_of", "future_expected")),
            "VALUATION_GRID_INCOMPLETE_OR_INADMISSIBLE")
    return indexed, counts


def check_sources(portfolio, benchmark, binding, protocol):
    exact(portfolio, ("setup", "version", "phase", "currency", "source_kind", "flow_basis", "cost_basis", "marks",
                      "allocations"), "portfolio source")
    exact(benchmark, ("benchmark", "phase", "currency", "basis", "marks"), "benchmark source")
    require((portfolio["setup"], portfolio["version"]) == (binding["strategy_id"], binding["strategy_version"]),
            "PORTFOLIO_STRATEGY_OR_VERSION_MISMATCH")
    require(all(portfolio[k] == benchmark[k] == protocol[k] for k in ("phase", "currency")), "SOURCE_SCOPE_MISMATCH")
    require(benchmark["benchmark"] == protocol["benchmark"] and benchmark["basis"] == "reinvested_total_return_index",
            "BENCHMARK_SCOPE_OR_RETURN_BASIS_MISMATCH")
    require(portfolio["source_kind"] == EXPECTED_KIND[protocol["phase"]] and
            portfolio["flow_basis"] == "all_external_flows_at_period_end" and portfolio["cost_basis"] in ("modeled", "journaled"),
            "PORTFOLIO_SOURCE_OR_ACCOUNTING_BASIS_MISMATCH")


def common_observation(observations, key, value):
    require(observations.setdefault(key, value) == value, "INCONSISTENT_SHARED_MARK_OR_DIVIDEND")


def check_slot(qty, price, slots, investable, step):
    funded = qty * price * slots
    if step is None:
        require(abs(funded - investable) <= investable * SLOT_RELATIVE_TOLERANCE, "POSITION_MUST_USE_ONE_FUNDED_SLOT")
    else:
        require(qty % step == 0 and funded <= investable < funded + step * price * slots,
                "POSITION_MUST_ROUND_ONE_FUNDED_SLOT_DOWN_TO_LOT_STEP")


def replay_allocations(allocations, sessions, grid, portfolio, protocol, observations):
    require(isinstance(allocations, list) and len(allocations) == len(grid) - 1, "ONE_ALLOCATION_PER_INTERVAL_REQUIRED")
    slots = protocol["slot_count"]
    reserve = amount(protocol.get("cash_reserve_fraction", 0))
    step = amount(protocol["quantity_step"]) if "quantity_step" in protocol else None
    eligible = {instant(s["decision_at"]): {r["id"] for r in s["rows"] if r["state"] in ("scored", "executable")}
                for s in sessions}
    active = None
    entries, summary = [], []
    previous_holdings = {}
    for i, allocation in enumerate(allocations):
        exact(allocation, ("decision_at", "entry_at", "cash", "positions"), "allocation")
        start, end = grid[i:i + 2]
        decision, entry = instant(allocation["decision_at"]), instant(allocation["entry_at"])
        require(decision in eligible and decision < entry <= start, "DECISION_MUST_PRECEDE_ENTRY")
        rebalance = decision != active
        if rebalance:
            require(entry == start, "ENTRY_MUST_MATCH_FIRST_FUNDED_MARK")
            active = decision
            entries.append((decision, entry))
        else:
            require(entry == entries[-1][1], "CHANGED_ENTRY_WITHOUT_NEW_DECISION")
        cash = amount(allocation["cash"])
        positions = allocation["positions"]
        require(cash >= 0 and isinstance(positions, list) and len(positions) <= slots, "INVALID_CASH_OR_FUNDED_SLOT_COUNT")
        previous_nav = amount(portfolio[start]["net_nav"])
        holdings, next_holdings = {}, {}
        invested = gross = dividends = Decimal(0)
        for position in positions:
            exact(position, ("id", "quantity", "opening_price", "closing_price", "dividend_per_share"), "funded position")
            name = text(position["id"], "POSITION_ID_REQUIRED")
            require(name in eligible[decision] and name not in holdings, "INELIGIBLE_OR_DUPLICATE_FUNDED_POSITION")
            qty, opening, closing, dividend = (amount(position[k]) for k in
                                                ("quantity", "opening_price", "closing_price", "dividend_per_share"))
            require(qty > 0 and opening >= 0 and closing >= 0 and dividend >= 0, "INVALID_LONG_POSITION_OR_DIVIDEND")
            if rebalance:
                require(opening > 0, "POSITIVE_ENTRY_PRICE_REQUIRED")
                check_slot(qty, opening, slots, previous_nav * (1 - reserve), step)
            common_observation(observations, ("price", start, name), opening)
            common_observation(observations, ("price", end, name), closing)
            common_observation(observations, ("dividend", start, end, name), dividend)
            holdings[name] = (qty, opening)
            next_holdings[name] = (qty, closing)
            invested += qty * opening
            gross += qty * (closing - opening + dividend)
            dividends += qty * dividend
        require(rebalance or holdings == previous_holdings, "HOLDINGS_CHANGED_WITHOUT_REBALANCE")
        previous_holdings = next_holdings
        require(invested + cash == previous_nav, "OPENING_POSITIONS_AND_CASH_MUST_EQUAL_NAV")
        require(gross == amount(portfolio[end]["gross_pnl"]), "GROSS_PNL_MUST_RECONCILE_POSITIONS_AND_DIVIDENDS")
        before_flow_cash = cash + dividends - amount(portfolio[end]["costs"])
        closing_cash = before_flow_cash + amount(portfolio[end]["end_external_flow"])
        require(min(before_flow_cash, closing_cash) >= 0, "CLOSING_CASH_OVERDRAWN")
        summary.append({"at": end.isoformat(), "decision_at": decision.isoformat(), "entry_at": entry.isoformat(),
                        "funded_positions": len(positions), "unfilled_slots": slots - len(positions),
                        "opening_cash": str(cash), "cash_dividends": str(dividends),
                        "closing_cash": str(closing_cash)})
    require([decision for decision, _ in entries] == list(eligible), "ALLOCATION_DECISIONS_MUST_COVER_ORDERED_SESSIONS")
    return entries, summary


def one_run(link, registry, cutoff, observations):
    require(link["attempt_status"] == "complete", "COMPLETED_CATALOG_RUN_REQUIRED")
    contract, assessment = link["registered_contract"], link["coverage"]
    # Missing decisions cannot earn benchmark wins as if a rule had chosen cash.
    # Keep real rule exclusions distinct from a session with no usable assessment.
    sessions = assessment["sessions"]
    for session in sessions:
        require(session["status"] in ("COMPLETE", "PARTIAL", "NO_ELIGIBLE_MEMBERS"),
                "UNRANKABLE_CATALOG_SESSION:" + session["status"] + ":" + session["decision_at"])
    binding = assessment["registration_binding"]
    protocol, grid = protocol_for(contract)
    portfolio, benchmark = (retained(registry, link, role) for role in ("accounting", "benchmark"))
    check_sources(portfolio, benchmark, binding, protocol)
    nav, port_counts = checked_marks(portfolio["marks"], grid, cutoff)
    levels, bench_counts = checked_marks(benchmark["marks"], grid, cutoff)
    recorded = instant(link["result_recorded_at"])
    last_available = max(instant(row["available_at"]) for marks in (nav, levels) for row in marks.values())
    require(last_available <= recorded, "RESULT_RECORDED_BEFORE_MARKS_AVAILABLE")
    if protocol["phase"] == "forward_paper":
        require(instant(link["registered_at"]) < instant(contract["evaluation_start"]) and recorded <= cutoff,
                "FORWARD_PAPER_EVIDENCE_CLOCK_MISMATCH")
    metrics = measure(grid, nav, levels, include_periods=True)
    require(not metrics["missing_cost_bridges"], "COMPLETE_GROSS_PNL_AND_COST_BRIDGES_REQUIRED")
    entries, allocations = replay_allocations(portfolio["allocations"], assessment["sessions"], grid, nav,
                                             protocol, observations)
    scope = {
        "phase": protocol["phase"], "currency": protocol["currency"], "benchmark": protocol["benchmark"],
        "grid": grid, "entries": entries, "population": binding["population"],
        "universe_policy": binding.get("universe_policy"), "upstream_selection": binding["upstream_selection"],
        # The broad roster and upstream rule identity do not prove matching finalists.
        # Compare exclusions on each decision, independent of downstream rule eligibility.
        "preselected_out": [sorted(r["id"] for r in s["rows"] if r["state"] == "preselected_out")
                            for s in sessions],
        "dated_membership_sha256": assessment["dated_membership_sha256"],
        "membership_evidence": [s["membership_evidence"] for s in assessment["sessions"]],
        "evaluation_start": instant(contract["evaluation_start"]), "purpose": contract["purpose"],
        "conventions": contract["conventions"], "cost_basis": portfolio["cost_basis"],
        "benchmark_levels": [amount(levels[t]["level"]) for t in grid],
    }
    coverage_report = {k: assessment[k] for k in ("status", "comparison_scope", "contains_retrospective_inputs",
                                                   "dated_membership_sha256", "universe_sha256")}
    coverage_report["sessions"] = [{k: v for k, v in session.items() if k != "rows"} for session in assessment["sessions"]]
    periods = metrics.pop("periods")
    row = {"attempt_id": link["attempt_id"], **{k: binding[k] for k in ("strategy_id", "strategy_version",
                                                                        "definition_sha256", "implementation_sha256")},
           "assessment_sha256": assessment["assessment_sha256"], "eligibility_rule": binding["eligibility_rule"],
           "registered_event_sha256": link["registered_event_sha256"], "result_event_sha256": link["result_event_sha256"],
           "registered_at": link["registered_at"], "result_recorded_at": link["result_recorded_at"],
           "result_artifacts": link["result_artifacts"], "registration_timing": link["registration_timing"],
           "portfolio_contract": contract["selection"]["portfolio_contract"], "slot_count": protocol["slot_count"],
           "cash_reserve_fraction": str(amount(protocol.get("cash_reserve_fraction", 0))),
           "quantity_step": protocol.get("quantity_step"),
           "coverage": coverage_report, "source_kind": portfolio["source_kind"], "cost_basis": portfolio["cost_basis"],
           "portfolio_coverage": port_counts, "benchmark_coverage": bench_counts, "allocations": allocations,
           "calculated": metrics}
    return scope, row, periods


def leader_ids(rows, field):
    best = max(Decimal(r[field]) for r in rows)
    return sorted(r["attempt_id"] for r in rows if best - Decimal(r[field]) <= RETURN_TIE_TOLERANCE)


def counted(attempts):
    return {"attempt_ids": sorted(attempts), "count": len(attempts)}


def summarize_dates(path_by_attempt, strategies):
    count_fields = ("interval_wins", "interval_ties", "cumulative_wins", "cumulative_ties",
                    "intervals_beating_benchmark", "intervals_tied_benchmark", "cumulative_dates_beating_benchmark",
                    "cumulative_dates_tied_benchmark", "observations")
    counts = {r["attempt_id"]: dict.fromkeys(count_fields, 0) for r in strategies}
    by_date = []
    every_interval = set(counts)
    every_close = set(counts)
    for period in zip(*path_by_attempt.values()):
        rows = [dict(attempt_id=attempt, **point) for attempt, point in zip(path_by_attempt, period)]
        interval = leader_ids(rows, "interval_net_return")
        cumulative = leader_ids(rows, "cumulative_net_return")
        beating = {"interval": set(), "cumulative": set()}
        for row in rows:
            attempt = row["attempt_id"]
            tally = counts[attempt]
            tally["observations"] += 1
            for prefix, winners, observations in (("interval", interval, "intervals"),
                                                 ("cumulative", cumulative, "cumulative_dates")):
                if attempt in winners:
                    tally[prefix + ("_wins" if len(winners) == 1 else "_ties")] += 1
                excess = Decimal(row[prefix + "_net_return"]) - Decimal(row[prefix + "_benchmark_return"])
                row[prefix + "_excess_return"] = str(excess)
                if abs(excess) <= RETURN_TIE_TOLERANCE:
                    tally[observations + "_tied_benchmark"] += 1
                elif excess > 0:
                    tally[observations + "_beating_benchmark"] += 1
                    beating[prefix].add(attempt)
        every_interval.intersection_update(beating["interval"])
        every_close.intersection_update(beating["cumulative"])
        by_date.append({"at": rows[0]["at"], "rows": rows, "interval_winners": interval,
                        "cumulative_winners": cumulative,
                        "benchmark_comparison": {"compared_attempts": len(counts),
                                                 "interval_outperformers": counted(beating["interval"]),
                                                 "cumulative_outperformers": counted(beating["cumulative"]),
                                                 "beat_every_interval_to_date": counted(every_interval),
                                                 "ahead_at_every_close_to_date": counted(every_close)}})
    for row in strategies:
        row["persistence"] = counts[row["attempt_id"]]
    return by_date


def compare(linked, registry, cutoff):
    require(cutoff <= datetime.now(timezone.utc), "COMPARISON_CUTOFF_IN_FUTURE")
    attempts = [link["attempt_id"] for link in linked]
    require(len(set(attempts)) == len(attempts), "DUPLICATE_COMPARISON_ATTEMPT")
    reference = None
    observations, strategies, paths = {}, [], {}
    with localcontext() as context:
        context.prec = 100
        for link in linked:
            require(not link["coverage"]["contains_retrospective_inputs"], "RETROSPECTIVE_CATALOG_INPUTS")
            scope, row, periods = one_run(link, registry, cutoff, observations)
            if reference is None:
                reference = scope
            else:
                for key, value in scope.items():
                    require(value == reference[key], "INCOMPARABLE_RUNS:" + key)
            strategies.append(row)
            paths[row["attempt_id"]] = periods
        by_date = summarize_dates(paths, strategies)
    return {
        "status": "COMPARED", "method": "catalog-funded-performance-v1", "as_of": cutoff.isoformat(),
        "phase": reference["phase"], "benchmark": reference["benchmark"], "currency": reference["currency"],
        "expected_marks": [at.isoformat() for at in reference["grid"]], "conventions": reference["conventions"],
        "population": reference["population"], "upstream_selection": reference["upstream_selection"],
        "peer_comparison_meaningful": len(strategies) > 1,
        "ranking_basis": "Computed only from reconciled retained allocation, accounting and benchmark artifacts.",
        "return_tie_absolute_tolerance": str(RETURN_TIE_TOLERANCE), "slot_relative_tolerance": str(SLOT_RELATIVE_TOLERANCE),
        "strategies": strategies, "by_date": by_date,
        "benchmark_persistence": by_date[-1]["benchmark_comparison"],
        "limitations": [
            "Rankings cover the listed attempts and their declared population and valuation dates. "
            "Review per-strategy eligibility, coverage, registration timing and missing inputs before interpreting leaders.",
            "Net performance is recomputed from retained funded holdings, price marks, cash dividends, declared costs "
            "and period-end flows. Prices must use common split-consistent units and exclude cash dividends. "
            "Signal derivation, complete lookbacks, underlying prices, corporate-action completeness, fees, fills, "
            "execution clocks and independent data capture require separate evidence.",
            "Closing-date cumulative observations overlap. Lead counts describe this sample and do not establish "
            "statistical significance, future returns or investment edge.",
        ],
        "external_execution_verified": False, "source_authenticity_verified": False, "execution_authorized": False,
    }


def compare_robustness(request, directory):
    """Opt-in second benchmark for a fresh, registry-reconciled catalog comparison."""
    from benchmark_robustness import BENCHMARK, PORTFOLIO, _evaluate
    from strategy_catalog import compare_runs

    fields = {"runs", "as_of", "secondary_benchmark", "hurdles_pp"}
    require(type(request) is dict and fields <= request.keys() <= fields | {"remove_best_months"},
            "INVALID_PAIRED_CATALOG_FIELDS")
    comparison = compare_runs({k: request[k] for k in ("runs", "as_of")}, directory)
    grid = [instant(t) for t in comparison["expected_marks"]]
    month_end = {t.strftime("%Y-%m"): i for i, t in enumerate(grid)}
    require(next(iter(month_end.values())) == 0, "FIRST_MARK_MUST_BE_MONTH_END")
    recordings = {s["attempt_id"]: instant(s["result_recorded_at"]) for s in comparison["strategies"]}
    currency = comparison["currency"]
    primary = dict(id=comparison["benchmark"], basis=BENCHMARK, currency=currency, marks=[])
    attempts = {name: dict(id=name, currency=currency, basis=PORTFOLIO, marks=[]) for name in recordings}
    # Use measured time-weighted growth, never unadjusted account-value ratios.
    with localcontext() as context:
        context.prec = 100
        for i in month_end.values():
            rows = comparison["by_date"][i - 1]["rows"] if i else []
            at = grid[i].isoformat()
            primary["marks"].append(dict(at=at, available_at=max(recordings.values()).isoformat(),
                                         level=1 + Decimal(rows[0]["cumulative_benchmark_return"]) if i else Decimal(1)))
            if i:
                for row in rows:
                    name = row["attempt_id"]
                    attempts[name]["marks"].append(dict(at=at, available_at=recordings[name].isoformat(),
                                                        level=1 + Decimal(row["cumulative_net_return"])))
            else:
                for name in attempts:
                    attempts[name]["marks"].append(dict(at=at, available_at=recordings[name].isoformat(),
                                                        level=Decimal(1)))
    paired = _evaluate(dict(as_of=request["as_of"], hurdles_pp=request["hurdles_pp"],
                            remove_best_months=request.get("remove_best_months", 3),
                            trials=list(attempts.values()), benchmarks=[primary, request["secondary_benchmark"]]),
                       from_catalog=True)
    paired["catalog_comparison"] = comparison
    paired["limitations"].append("The second benchmark is a supplied diagnostic outside the registered ranking.")
    return paired
