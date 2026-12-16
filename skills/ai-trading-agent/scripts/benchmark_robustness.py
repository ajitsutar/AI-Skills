"""Compare monthly net wealth with the stronger of two aligned total-return indices."""
import argparse
from calendar import monthrange
from datetime import datetime, timezone
from decimal import Decimal, DecimalException, localcontext
import hashlib
import json
from pathlib import Path
import re

from handoff_report import strict_json
from institutional_acceptance import MAX_BYTES, exact
from quant_data_contracts import instant, require, text
from strategy_performance import amount
from trading_calendar import sessions

BENCHMARK = "reinvested_total_return_index"
PORTFOLIO = "net_total_return_index"
OPTIONAL = {"fit_through", "remove_best_months", "annual_launches", "optimize_hindsight"}
# Decimal tolerance in percentage points handles division at a finite precision.
TOL = Decimal("1e-40")


def series(item, basis, cutoff, *, reconstructed=False):
    exact(item, ("id", "currency", "basis", "marks"), "series")
    name = text(item["id"], "SERIES_ID_REQUIRED")
    require(name.isprintable() and len(name) <= 160, "INVALID_SERIES_ID")
    require(item["basis"] == basis, "RETURN_BASIS_MISMATCH")
    require(re.fullmatch("[A-Z]{3}", text(item["currency"], "CURRENCY_REQUIRED")), "INVALID_CURRENCY")
    marks = item["marks"]
    require(type(marks) is list and 13 <= len(marks) <= 721, "NEED_13_TO_721_MONTH_ENDS")
    dates, available, levels = [], [], []
    for i, row in enumerate(marks):
        exact(row, ("at", "available_at", "level"), "mark")
        at, known = instant(row["at"]), instant(row["available_at"])
        require(at <= known <= cutoff, "INADMISSIBLE_MARK_TIME")
        require(not dates or dates[-1] < at, "MARKS_NOT_ORDERED")
        value = row["level"]
        if value is None:
            require(basis == PORTFOLIO, "MISSING_BENCHMARK")
        else:
            # Ratios computed by the catalog can have repeating decimals.
            # The supplied secondary and all direct inputs still use amount().
            if reconstructed:
                require(type(value) is Decimal and value.is_finite(), "INVALID_RECONSTRUCTED_LEVEL")
            else:
                value = amount(value)
            require(value > 0 or (value == 0 and i == len(marks) - 1), "INVALID_INDEX_LEVEL")
        dates.append(at)
        levels.append(value)
        available.append(known)
    return dates, levels, available


def verify_grid(dates):
    first, last = dates[0], dates[-1]
    count = 12 * (last.year - first.year) + last.month - first.month + 1
    require(count == len(dates), "MONTHLY_GRID_HAS_GAPS_OR_EXTRA_OBSERVATIONS")
    end = last.replace(day=monthrange(last.year, last.month)[1]).date()
    closes = {}
    for day in sessions(first.date().replace(day=1), end):
        closes[day["date"][:7]] = instant(day["close"])
    require(list(closes.values()) == dates, "REQUIRE_CONSECUTIVE_XNYS_MONTH_END_CLOSES")


def pct_move(start, end):
    return 100 * (end / start - 1)


def windows(dates, index, benchmarks):
    records = []
    for i in range(12, len(dates)):
        left = i - 12
        a, b = [pct_move(v[left], v[i]) for v in benchmarks]
        regime = "up" if min(a, b) > 0 else "down" if max(a, b) < 0 else "mixed"
        value = None if None in index[left:i + 1] else pct_move(index[left], index[i])
        records.append(dict(start=dates[left].isoformat(), end=dates[i].isoformat(), regime=regime,
                            benchmark_pct=[a, b], net_pct=value,
                            lead_pp=None if value is None else value - max(a, b)))
    return records


def summarize(rows, hurdles):
    result = {}
    for group in ("all", "up", "down", "mixed"):
        cohort = [r for r in rows if group == "all" or r["regime"] == group]
        known = [r for r in cohort if r["net_pct"] is not None]
        n = len(cohort)
        missing = n - len(known)
        hit_counts = []
        for h in hurdles:
            hits = [r for r in known if r["lead_pp"] + TOL >= h]
            short = len(hits) < len(known)
            hit_counts.append(dict(hurdle_pp=h, hits=len(hits),
                                   profitable_hits=sum(r["net_pct"] > 0 for r in hits),
                                   optimistic_hits=len(hits) + missing,
                                   floor="MISSED" if short else "UNKNOWN" if missing or not n else "MET"))
        result[group] = dict(planned=n, known=len(known), unknown=missing,
                             profitable=sum(r["net_pct"] > 0 for r in known),
                             ties=sum(abs(r["lead_pp"]) <= TOL for r in known),
                             worst_lead_pp=min((r["lead_pp"] for r in known), default=None),
                             mean_lead_pp=sum(r["lead_pp"] for r in known) / len(known) if known else None,
                             hurdles=hit_counts)
    return result


def down_clusters(rows):
    """Merge overlapping negative windows. Sharing only one endpoint does not overlap returns."""
    clusters = []
    for row in rows:
        if row["regime"] != "down":
            continue
        if not clusters or row["start"] >= clusters[-1]["end"]:
            clusters.append(dict(start=row["start"], end=row["end"], count=1))
        else:
            clusters[-1].update(end=row["end"], count=clusters[-1]["count"] + 1)
    return clusters


def drawdowns(dates, levels):
    peak, start, low = levels[0], dates[0], None
    events = []
    for d, v in zip(dates[1:], levels[1:]):
        if v >= peak:
            if low is not None:
                events[-1]["recovered"] = d.isoformat()
            start, peak, low = d, v, None
        elif low is None or v < low:
            if low is None:
                events.append(dict(peak=start.isoformat(), recovered=None))
            low = v
            events[-1].update(trough=d.isoformat(), change_pct=pct_move(peak, v))
    return events


def horizon(index):
    if None in index:
        return None
    return dict(net_change_pct=pct_move(index[0], index[-1]),
                annualized_pct=100 * ((index[-1] / index[0]) ** (Decimal(12) / (len(index) - 1)) - 1))


def replace_winners(dates, index, benchmarks, hurdles, count):
    factors = [v / u for u, v in zip(index, index[1:])]
    # Select only genuinely positive months. Equal gains use the earlier date.
    order = sorted((i for i, f in enumerate(factors) if f > 1), key=lambda i: -factors[i])[:count]
    changed = [index[0]]
    for i, f in enumerate(factors):
        if i in order:
            f = max(v[i + 1] / v[i] for v in benchmarks)
        changed.append(changed[-1] * f)
    return dict(months_ending=[dates[i + 1].isoformat() for i in order],
                rolling=summarize(windows(dates, changed, benchmarks), hurdles))


def launch_map(launches, dates, trials, currency, cutoff):
    require(type(launches) is list, "LAUNCH_LIST_REQUIRED")
    results = {}
    for row in launches:
        exact(row, ("id", "start", "end", "net_return_pct", "available_at", "currency"), "launch")
        name = row["id"]
        start, end = instant(row["start"]), instant(row["end"])
        require(name in trials and row["currency"] == currency, "LAUNCH_SCOPE_MISMATCH")
        require(start in dates and end in dates and start.month == 12 and end.month == 12
                and end.year == start.year + 1, "INCOMPLETE_LAUNCH_YEAR")
        require(end <= instant(row["available_at"]) <= cutoff, "INVALID_LAUNCH_CUTOFF")
        require((name, end) not in results, "DUPLICATE_LAUNCH")
        val = amount(row["net_return_pct"])
        require(val >= -100, "INVALID_LAUNCH_RETURN")
        results[name, end] = val
    return results


def describe(dates, index, benchmarks, hurdles, count, launches=None, name=None):
    roll = windows(dates, index, benchmarks)
    years = [row for row in roll if instant(row["end"]).month == 12]
    outcome = dict(rolling=summarize(roll, hurdles), calendar=summarize(years, hurdles),
                   windows=roll, calendar_years=years, overlapping_down_clusters=down_clusters(roll),
                   full_horizon=horizon(index),
                   missing_marks=[t.isoformat() for t, v in zip(dates, index) if v is None],
                   monthly_drawdowns=None, best_month_replacement=None)
    if launches is not None:
        fresh = []
        for row in years:
            value = launches.get((name, instant(row["end"])))
            fresh.append(dict(row, net_pct=value,
                              lead_pp=None if value is None else value - max(row["benchmark_pct"])))
        outcome["fresh_launches"] = dict(calendar=summarize(fresh, hurdles), years=fresh)
    if None not in index:
        outcome["monthly_drawdowns"] = drawdowns(dates, index)
        if count:
            outcome["best_month_replacement"] = replace_winners(dates, index, benchmarks, hurdles, count)
    return outcome


def hindsight(eligible, benchmarks, stop):
    """Fit static initial capital shares only. Never carry forward a solver label as a guarantee."""
    import numpy as np
    from scipy.optimize import linprog

    x = np.asarray([[float(v / row[0]) for v in row[:stop + 1]] for row in eligible.values()]).T
    ref = np.array([max(float(v[i] / v[i - 12]) for v in benchmarks) for i in range(12, stop + 1)])
    # V_end >= (benchmark growth factor + hurdle) * V_start, for every fit window.
    before, after = x[:-12], x[12:]
    relative = after / before - ref[:, None]
    lo = float(relative.min()) - 1
    hi = float(relative.max()) + 1
    require(np.isfinite(relative).all() and max(abs(lo), abs(hi)) < 1e7, "UNSTABLE_OPTIMIZATION_RANGE")
    weights = None
    for _ in range(54):
        mid = (lo + hi) / 2
        limits = (ref[:, None] + mid) * before - after
        limits /= np.abs(limits).max(axis=1, keepdims=True).clip(min=1e-90)
        result = linprog(np.zeros(x.shape[1]), A_ub=limits, b_ub=np.zeros(len(ref)),
                         A_eq=np.ones((1, x.shape[1])), b_eq=[1], bounds=(0, 1), method="highs")
        require(result.success or result.status == 2, "OPTIMIZER_DID_NOT_CONVERGE")
        if result.success:
            current = np.maximum(result.x, 0)
            current /= current.sum()
            replay = x @ current
            actual = float(np.min(replay[12:] / replay[:-12] - ref))
            if actual >= mid - 1e-9:
                lo, weights = mid, current
                continue
        hi = mid
    require(weights is not None and np.isfinite(weights).all(), "UNSTABLE_OPTIMIZATION_RESULT")
    shares = {k: Decimal(str(w)) for k, w in zip(eligible, weights) if w > 0}
    total = sum(shares.values())
    shares = {k: w / total for k, w in shares.items()}
    path = []
    for i in range(len(benchmarks[0])):
        value = None if any(eligible[k][i] is None for k in shares) else sum(
            w * eligible[k][i] / eligible[k][0] for k, w in shares.items())
        if path and path[-1] is None:
            value = None  # A sleeve became unpriceable. Do not restart its ownership.
        path.append(value)
    return shares, path


def fit_check(dates, trials, benchmarks, known, hurdles, stop, optimize):
    eligible = {k: row for k, row in trials.items() if None not in row[:stop + 1]
                and max(known[k][:stop + 1]) <= dates[stop]}
    report = dict(eligible_at_fit=list(eligible), fit_through=dates[stop].isoformat(),
                  status="NO_COMPLETE_AS_OF_PATHS", excluded_at_fit=sorted(set(trials) - set(eligible)))
    if not eligible:
        return report
    # Keep the original selection on the later block, even when those prices are missing.
    selected = max(eligible, key=lambda k: eligible[k][stop] / eligible[k][0])
    report.update(status="RETROSPECTIVE_DIAGNOSTIC", growth_leader=selected)
    def segments(levels):
        fitted = windows(dates[:stop + 1], levels[:stop + 1], benchmarks)
        later = windows(dates[stop:], levels[stop:], [v[stop:] for v in benchmarks])
        return dict(fit=summarize(fitted, hurdles), later=summarize(later, hurdles))
    report["leader_result"] = segments(eligible[selected])
    if optimize:
        require(len(eligible) <= 200, "OPTIMIZER_TRIAL_LIMIT")
        shares, path = hindsight(eligible, benchmarks, stop)
        report["hindsight_only"] = dict(initial_fraction=shares, **segments(path))
    return report


def evaluate(request):
    """Score supplied monthly indices. All levels must have net flows removed in advance."""
    return _evaluate(request, from_catalog=False)


def _evaluate(request, *, from_catalog):
    required = {"as_of", "hurdles_pp", "benchmarks", "trials"}
    require(type(request) is dict and required <= request.keys() <= required | OPTIONAL, "INVALID_REQUEST_FIELDS")
    cutoff = instant(request["as_of"])
    require(cutoff <= datetime.now(timezone.utc), "FUTURE_CUTOFF")
    for key, low, high in (("benchmarks", 2, 2), ("trials", 1, 500), ("hurdles_pp", 1, 12)):
        require(type(request[key]) is list and low <= len(request[key]) <= high, "INVALID_" + key.upper())
    hurdles = [amount(h) for h in request["hurdles_pp"]]
    require(len(set(hurdles)) == len(hurdles) and min(hurdles) > 0, "DISTINCT_POSITIVE_HURDLES_REQUIRED")
    count = request.get("remove_best_months", 3)
    require(type(count) is int and 0 <= count <= 720, "INVALID_MONTH_COUNT")
    optimize = request.get("optimize_hindsight", False)
    require(type(optimize) is bool and (not optimize or "fit_through" in request), "OPTIMIZER_REQUIRES_FIT_CUTOFF")
    dates, currency = None, None
    trials, bench, known, ids = {}, [], {}, set()
    for key, basis in (("benchmarks", BENCHMARK), ("trials", PORTFOLIO)):
        for index, item in enumerate(request[key]):
            internal = from_catalog and (basis == PORTFOLIO or index == 0)
            clock, levels, available = series(item, basis, cutoff, reconstructed=internal)
            if dates is None:
                dates, currency = clock, item["currency"]
                verify_grid(dates)
            require(dates == clock and currency == item["currency"], "TIMESTAMPS_OR_CURRENCY_MISMATCH")
            name = item["id"]
            require(name.casefold() not in ids, "DUPLICATE_SERIES_ID")
            ids.add(name.casefold())
            known[name] = available
            if basis == BENCHMARK:
                bench.append(levels)
            else:
                trials[name] = levels
    require(count < len(dates), "TOO_MANY_MONTHS")
    launches = launch_map(request["annual_launches"], dates, trials, currency, cutoff) if "annual_launches" in request else None
    names = [item["id"] for item in request["benchmarks"]]
    with localcontext() as ctx:
        ctx.prec = 90
        outputs = {k: describe(dates, row, bench, hurdles, count, launches, k) for k, row in trials.items()}
        complete = [row for row in trials.values() if None not in row]
        histories = {tuple(v / row[0] for v in row) for row in complete}
        result = dict(method="paired-monthly-net-v1", as_of=cutoff.isoformat(), currency=currency,
                      benchmarks=names, start=dates[0].isoformat(), end=dates[-1].isoformat(),
                      benchmark_stats=[dict(id=name, full_horizon=horizon(row),
                                            monthly_drawdowns=drawdowns(dates, row))
                                       for name, row in zip(names, bench)],
                      trial_count=len(trials), complete_paths=len(complete),
                      distinct_complete_paths=len(histories), trials=outputs, execution_authorized=False,
                      source_authenticity_verified=False, limitations=[
                          "Supplied indices, roster completeness, cost and flow adjustments require independent evidence.",
                          "Windows overlap. Down clusters and drawdowns are descriptive. They do not establish independence.",
                          "Multiple testing and hindsight can inflate apparent performance. No significance or future edge is established.",
                          "NAV changes and drawdowns are sampled at month ends. No live execution is authorized."])
        if "fit_through" in request:
            split = instant(request["fit_through"])
            require(split in dates, "CUTOFF_MUST_BE_A_MONTH_END")
            stop = dates.index(split)
            require(12 <= stop <= len(dates) - 13, "FIT_AND_LATER_NEED_12_MONTHS_EACH")
            require(all(max(known[k][:stop + 1]) <= split for k in names), "BENCHMARK_NOT_AVAILABLE_AT_FIT")
            result["selection_check"] = fit_check(dates, trials, bench, known, hurdles, stop, optimize)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("levels", "catalog"))
    parser.add_argument("request", type=Path)
    parser.add_argument("--registry", type=Path)
    args = parser.parse_args(argv)
    try:
        require(args.request.is_file() and not args.request.is_symlink(), "REGULAR_REQUEST_FILE_REQUIRED")
        with args.request.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "REQUEST_SIZE_LIMIT")
        if args.mode == "catalog":
            from catalog_performance import compare_robustness
            from point_in_time_data import strict_load
            require(args.registry is not None and args.registry.is_dir(), "CATALOG_REGISTRY_REQUIRED")
            # Only registered runs use the catalog's original JSON number
            # representation for fingerprints. Preserve exact external decimals.
            document = strict_json(raw)
            if isinstance(document, dict) and "runs" in document:
                document["runs"] = strict_load(raw)["runs"]
            result = compare_robustness(document, args.registry)
        else:
            require(args.registry is None, "REGISTRY_ONLY_FOR_CATALOG")
            result = evaluate(strict_json(raw))
        result["request_sha256"] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, allow_nan=False, default=str))
        return 0
    except (ValueError, KeyError, TypeError, DecimalException, OverflowError, ImportError, OSError, RecursionError) as exc:
        print(json.dumps({"status": "UNAVAILABLE", "reason": str(exc), "execution_authorized": False}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
