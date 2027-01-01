"""Offline analyses of a supplied daily adjusted-close panel, at zero modeled costs."""
from datetime import date, timedelta
from decimal import Context, Decimal, localcontext
from functools import lru_cache
import json
from fractions import Fraction
import math
import re
import sys

from quant_data_contracts import day, require
from research_calendar import archived_grid, verified_bytes
import stock_rankings


class EvidenceGap(ValueError):
    """Keep the stable code separate from a bounded, locally composed explanation."""

    def __init__(self, code, note):
        super().__init__(code)
        self.note = note


def _prices(symbol, values, dates, workflow):
    # Use the screen's original numeric contract. Only report validated labels.
    result = []
    for value, d in zip(values, dates):
        if value is None and workflow == "momentum":
            result.append(None)
            continue
        try:
            result.append(stock_rankings._number(value))
        except ValueError as exc:
            problem = "missing" if value is None else "invalid"
            effect = {"risk": "the loss series needed for expected shortfall",
                      "factors": "the aligned returns needed to estimate alpha",
                      "momentum": "the inputs needed to rank assets"}[workflow]
            raise EvidenceGap(str(exc), f"The adjusted close for {symbol} on {d} is {problem}. "
                              f"Verify it because the panel lacks {effect}.") from exc
    return result


def _ordered(dates):
    require(type(dates) is list and dates, "SESSION_DATES_REQUIRED")
    for d in dates:
        day(d)
    require(all(a < b for a, b in zip(dates, dates[1:])), "UNIQUE_INCREASING_DATES_REQUIRED")


# Keep the strategy catalog's historical profile immutable. The desk uses a
# separately pinned continuation for both expected dates and session clocks.
EXTENSION_SHA256 = "c07c6c056a1047350ff5096b1ebac85c6c18241cc97ea8859b9c5eba76949337"


@lru_cache(maxsize=1)
def desk_grid():
    base = archived_grid()
    extra = json.loads(verified_bytes("xnys-desk-extension.json", EXTENSION_SHA256, text=True))
    require(base["exchange"] == extra["exchange"] == "XNYS" and base["columns"] == extra["columns"]
            and date.fromisoformat(base["end"]) + timedelta(days=1) == date.fromisoformat(extra["start"]),
            "DESK_CALENDAR_BOUNDARY_MISMATCH")
    return dict(start=base["start"], end=extra["end"], sessions=base["sessions"] + extra["sessions"])


def check_sessions(dates, supplied=None):
    """Verify every included date against a schedule independent of the supplied rows."""
    _ordered(dates)
    first, last = dates[0], dates[-1]
    if supplied is not None:
        _ordered(supplied)
        require([d for d in supplied if first <= d <= last] == dates,
                "SUPPLIED_SESSION_MISMATCH")
    grid = desk_grid()
    if first < grid["start"] or last > grid["end"]:
        raise EvidenceGap("XNYS_CALENDAR_COVERAGE_REQUIRED",
                          f"The analysis window {first} through {last} exceeds the bundled XNYS "
                          f"calendar ({grid['start']} through {grid['end']}). Use a verified calendar "
                          "update covering the entire window before running the report.")
    expected = [row[:10] for row in grid["sessions"] if first <= row[:10] <= last]
    require(expected == dates, "XNYS_SESSION_MISMATCH")


def _panel(job, workflow, required, optional=""):
    fields = {"workflow", "dates", "cutoff", "closes", *required.split()}
    allowed = fields | {"sessions", *optional.split()}
    require(type(job) is dict and fields <= job.keys() <= allowed
            and job["workflow"] == workflow, "INVALID_FIELDS_FOR_" + workflow.upper())
    dates, cutoff = job["dates"], day(job["cutoff"])
    _ordered(dates)
    if cutoff not in dates:
        raise EvidenceGap("CUTOFF_SESSION_REQUIRED", f"The panel omits the cutoff date {cutoff}. "
                          "Verify the session and its prices before calculating returns.")
    count = dates.index(cutoff) + 1
    require(count >= 2, "TWO_CLOSES_REQUIRED")
    require("sessions" not in job or job["sessions"] is not None, "SESSION_DATES_REQUIRED")
    check_sessions(dates[:count], job.get("sessions"))

    closes = job["closes"]
    require(type(closes) is dict and closes, "CLOSES_REQUIRED")
    prices = {}
    for symbol, series in closes.items():
        require(type(symbol) is str and re.fullmatch(r"[A-Z][A-Z0-9.-]{0,15}", symbol),
                "INVALID_SYMBOL")
        if type(series) is not list or len(series) != len(dates):
            raise EvidenceGap("CLOSES_DATE_MISMATCH",
                              f"Adjusted closes for {symbol} do not match the session grid. "
                              "Align each price to a date before measuring returns.")
        # Validate only the retained price cells. Nulls are explicit gap markers.
        prices[symbol] = _prices(symbol, series[:count], dates[:count], workflow)
    return dates[:count], prices


def _unit(value, field):
    require(type(value) in (int, float) and 0 <= value <= 1, "INVALID_" + field)
    return Decimal(str(value))


def risk(job):
    """Historical one-session losses from a fixed-share, fully invested portfolio."""
    dates, prices = _panel(job, "risk", "weights p es_limit")
    weights = job["weights"]
    require(type(weights) is dict and weights.keys() == prices.keys(), "WEIGHTS_MUST_MATCH_CLOSES")
    weights = {k: _unit(weights[k], "WEIGHT") for k in prices}
    require(sum(map(Fraction, weights.values())) == 1, "WEIGHTS_MUST_SUM_TO_ONE")
    p = _unit(job["p"], "CONFIDENCE")
    require(Decimal("0.5") <= p <= Decimal("0.9999"), "INVALID_CONFIDENCE")
    limit = _unit(job["es_limit"], "ES_LIMIT")
    # Preserve integer tail boundaries even when binary (1-p)*n falls just below
    # an integer. Work directly on closing wealth to retain the inception peak.
    with localcontext(Context(prec=60)):
        path = [sum(weights[k] * prices[k][i] / prices[k][0] for k in prices)
                for i in range(len(dates))]
        losses = sorted((1 - b / a for a, b in zip(path, path[1:])), reverse=True)
        mass = (1 - p) * len(losses)
        full = int(mass)
        var = losses[full]
        es = float((sum(losses[:full]) + (mass - full) * var) / mass)
        peak, drawdown = path[0], Decimal(0)
        for value in path[1:]:
            peak = max(peak, value)
            drawdown = max(drawdown, 1 - value / peak)
        total = float(path[-1] / path[0] - 1)
    breach = es > float(limit)
    note = (f"Daily expected shortfall {es} {'exceeds' if breach else 'is within'} "
            f"the {limit} limit across a tail of {mass} observations. "
            "Historical losses can understate future downside.")
    return dict(decision="BREACH" if breach else "WITHIN", var=float(var),
                expected_shortfall=es, max_drawdown=float(drawdown), total_return=total,
                observations=len(losses), worst_loss=float(losses[0]), note=note)


def factors(job):
    """Daily OLS on the market and growth-minus-market spread, with HAC inference."""
    dates, prices = _panel(job, "factors", "asset lags", "market growth threshold")
    asset, market, growth = job["asset"], job.get("market", "SPY"), job.get("growth", "VUG")
    require(all(type(s) is str for s in (asset, market, growth))
            and len(prices) == 3 and prices.keys() == {asset, market, growth},
            "THREE_DISTINCT_MATCHED_SERIES_REQUIRED")
    threshold, lags = job.get("threshold", 1.96), job["lags"]
    require(type(threshold) in (int, float) and 0 < threshold <= sys.float_info.max,
            "POSITIVE_FINITE_THRESHOLD_REQUIRED")
    require(type(lags) is int and 0 <= lags <= len(dates) - 3, "INVALID_HAC_LAGS")
    require(len(dates) >= 21, "NEED_AT_LEAST_20_RETURNS")
    try:
        import numpy as np
        from quant_validation import factor_attribution
    except ImportError as exc:
        raise ValueError("FACTOR_ANALYSIS_REQUIRES_NUMPY_AND_SCIPY") from exc

    def returns(levels):
        return [float(Fraction(b) / Fraction(a) - 1) for a, b in zip(levels, levels[1:])]

    y, x, g = (returns(prices[s]) for s in (asset, market, growth))
    spread = [v - m for v, m in zip(g, x)]
    # Midnight UTC is an ordering label only. Inputs establish no arrival times.
    rows = [dict(timestamp=d + "T00:00:00Z", excess_return=r, factors=dict(market=m, spread=s))
            for d, r, m, s in zip(dates[1:], y, x, spread)]
    try:
        design = np.column_stack((np.ones(len(y)), x, spread))
        # The HAC sandwich in factor_attribution inverts the normal matrix.
        well_conditioned = np.linalg.cond(design) < 1 / math.sqrt(np.finfo(float).eps)
        if not well_conditioned:
            cause = (f"{growth} and {market} have identical daily returns" if not any(spread)
                     else "The factors lack enough independent variation")
            raise EvidenceGap("RANK_DEFICIENT_OR_ILL_CONDITIONED_FACTORS",
                              f"{cause}. Verify distinct, varying factors before estimating "
                              "separate exposures or testing alpha.")
        require(np.linalg.matrix_rank(np.column_stack((design, y))) == 4,
                "NO_RESIDUAL_VARIATION_FOR_HAC")
        fit = factor_attribution(rows, ["market", "spread"], lags)
    except (np.linalg.LinAlgError, FloatingPointError) as exc:
        raise ValueError("FACTOR_FIT_UNAVAILABLE") from exc
    coefficients = fit["coefficients"]
    alpha, se = coefficients["intercept"], fit["standard_errors_hac"]["intercept"]
    require(se > 0 and all(math.isfinite(v) for v in (*coefficients.values(), se, alpha / se)),
            "FINITE_COEFFICIENTS_AND_POSITIVE_ALPHA_SE_REQUIRED")
    t = alpha / se
    decision = "POSITIVE" if t > threshold else "NEGATIVE" if t < -threshold else "UNCLEAR"
    position = {"POSITIVE": "above", "NEGATIVE": "below", "UNCLEAR": "inside or on"}[decision]
    note = (f"Daily alpha of {alpha:.6%} gives a HAC t-statistic of {t} "
            f"({lags} lags), {position} the ±{threshold} band. "
            "This intercept depends on the sample window and chosen factors, "
            "so it cannot establish persistent alpha.")
    return dict(decision=decision, alpha=alpha, market_beta=coefficients["market"],
                spread_beta=coefficients["spread"], alpha_se=se, alpha_t=t,
                observations=len(y), note=note)


def _exclusion_note(pool, market, benchmark, dates, params):
    # Report one reproducible example. Do not imply all assets failed for the same reason.
    row = min(pool, key=lambda item: item["symbol"])
    symbol = row["symbol"]
    reason = row["reason"]
    pool_size = "the only candidate" if len(pool) == 1 else f"all {len(pool)} candidates"
    summary = f"The screen excluded {pool_size}, leaving no eligible leader."
    if reason == "MISSING_ENDPOINT_OR_CUTOFF":
        for key, series in ((market, benchmark), (symbol, row["prices"])):
            for i in (-1 - params["lookback"], -1 - params["skip"], -1):
                if series[i] is None:
                    return (f"{summary} "
                            f"Verify the missing adjusted close for {key} on {dates[i]} "
                            "before scoring the affected return window.")
    if reason == "INSUFFICIENT_PAIRS":
        detail = (f"{symbol} has {row['factors']['paired_count']} complete return pairs "
                  f"against a minimum of {params['min_pairs']}")
    else:
        detail = f"market returns paired with {symbol} are constant, so beta is undefined"
    return f"{summary} For example, {detail}."


def momentum(job):
    """Rank skipped returns less the paired OLS market contribution, breaking ties by symbol."""
    controls = "lookback skip beta_days min_pairs"
    dates, prices = _panel(job, "momentum", controls, "market")
    market = job.get("market", "SPY")
    require(type(market) is str and market in prices and len(prices) >= 2,
            "MARKET_AND_ASSETS_REQUIRED")
    params = {k: job[k] for k in controls.split()}
    stock_rankings._parameters("beta-adjusted-momentum", dict(params, top_k=1), len(dates))
    benchmark = prices.pop(market)
    pool = [dict(symbol=k, prices=v) for k, v in prices.items()]
    stock_rankings._paired_momentum(pool, benchmark, dates, params)
    for row in pool:
        # A constant dependent series still has a defined OLS slope of zero
        # if the paired market varies. The underlying screen flags this case
        # separately, after checking endpoints, pair count and market variance.
        if row.get("reason") == "CONSTANT_STOCK_RETURNS":
            lag, skip = params["lookback"], params["skip"]
            row["score"] = stock_rankings._return(row["prices"], lag, skip)
            row["factors"].update(primary_return=float(row["score"]), beta=0.,
                                  benchmark_return=float(stock_rankings._return(benchmark, lag, skip)))
    eligible = [r for r in pool if "score" in r]
    if not eligible:
        raise EvidenceGap("NO_ASSET_WITH_ENDPOINTS_AND_ENOUGH_VARYING_MARKET_PAIRS",
                          _exclusion_note(pool, market, benchmark, dates, params))
    winner = min(eligible, key=lambda r: (-r["score"], r["symbol"]))
    excluded = sorted(r["symbol"] for r in pool if "score" not in r)
    symbol, score, facts = winner["symbol"], float(winner["score"]), winner["factors"]
    pairs, beta = facts["paired_count"], facts["beta"]
    note = (f"{symbol} leads on adjusted return {score:.6%} with beta {beta:.6g} "
            f"from {pairs} of {params['beta_days']} paired intervals. "
            "A short sample or low market variation can make beta unstable.")
    tied = sorted(r["symbol"] for r in eligible if r["score"] == winner["score"])
    if len(tied) > 1:
        leaders = " and ".join(tied) if len(tied) == 2 else f"{len(tied)} assets"
        note = (f"{leaders} tie for the highest adjusted return ({score:.6%}), "
                f"so {symbol} ranks first alphabetically. "
                f"Its beta uses {pairs} paired intervals and may change in a different window.")
    return dict(decision=symbol, score=score, beta=beta, pairs=pairs, excluded=excluded,
                asset_return=facts["primary_return"], market_return=facts["benchmark_return"],
                note=note)
