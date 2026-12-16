"""Rank stocks on absolute risk or estimate a constrained minimum-variance target."""
from __future__ import annotations

import argparse
from decimal import Context, Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

from handoff_report import strict_json
from quant_data_contracts import require, text
from selection_signals import changes, compute, mean
from stock_rankings import _fields, _number, _series, _snapshot


PARAMETERS = {
    "low-total-volatility": "lookback annualization top_k",
    "low-beta": "lookback top_k",
    "minimum-variance": "lookback annualization shrink_bps cap_bps",
}
D = Decimal
TOL = D("1e-13")


def _validate(job):
    require(type(job) is dict and type(job.get("strategy_id")) is str and
            job["strategy_id"] in PARAMETERS, "UNKNOWN_RISK_METHOD")
    method = job["strategy_id"]
    extra = {"low-beta": " benchmark benchmark_id", "minimum-variance": " current_weights"}
    _fields(job, "strategy_id source as_of sessions parameters stocks" + extra.get(method, ""))
    p = job["parameters"]
    _fields(p, PARAMETERS[method])
    for name, value in p.items():
        limit = {"top_k": 50000, "annualization": 366, "lookback": 4999}.get(name, 10000)
        require(type(value) is int and (2 if name == "lookback" else 1) <= value <= limit,
                "INVALID_" + name.upper())
    snapshot = {k: job[k] for k in ("source", "sessions", "stocks", "as_of")}
    snapshot.update(strategy="recent-return", parameters={"lookback": 1, "top_k": 1})
    cutoff, rows, _, _ = _snapshot(snapshot)
    require(len({r["issuer_id"] for r in rows}) == len(rows), "ONE_LINE_PER_ISSUER")
    require(p["lookback"] < len(job["sessions"]), "INSUFFICIENT_HISTORY")
    return cutoff, sorted(rows, key=lambda row: row["symbol"])


def _rank(job, rows):
    p = job["parameters"]
    beta = job["strategy_id"] == "low-beta"
    market = None
    result = {}
    if beta:
        require(text(job["benchmark_id"], "BENCHMARK_ID_REQUIRED").isprintable(), "INVALID_BENCHMARK")
        levels = _series(job["benchmark"], len(job["sessions"]))
        market = changes([Fraction(v) for v in levels[-p["lookback"]-1:]])
        result["benchmark_id"] = job["benchmark_id"]
    ranked = []
    for row in rows:
        if beta:
            score = -compute("market-sensitivity", p, row["prices"], market, None)
        else:
            score = compute("historical-volatility", p, row["prices"], market, None) * D(p["annualization"]).sqrt()
        ranked.append((score, row))
    ranked.sort(key=lambda pair: (-pair[0], pair[1]["symbol"]))
    field = "beta" if beta else "annualized_volatility"
    ranking = [dict(symbol=r["symbol"], issuer_id=r["issuer_id"], score=float(score),
                    **{field: float(-score)}) for score, r in ranked]
    return dict(result, ranking=ranking, selected=ranking[:p["top_k"]])


def _dot(x, y):
    return sum(a * b for a, b in zip(x, y))


def _covariance(rows, lookback, shrink):
    """Shrink sample covariance toward the mean variance times the identity."""
    history = []
    for row in rows:
        returns = changes(row["prices"][-lookback-1:])
        center = mean(returns)
        history.append([x - center for x in returns])
    n = len(rows)
    cov = [[D(0)] * n for _ in rows]
    for i, x in enumerate(history):
        for j in range(i + 1):
            cov[i][j] = cov[j][i] = _dot(x, history[j]) / (lookback - 1)
    target = sum(cov[i][i] for i in range(n)) / n
    require(target > 0, "FLAT_UNIVERSE")
    return [[v * (1 - shrink) + (shrink * target if i == j else 0)
             for j, v in enumerate(row)] for i, row in enumerate(cov)]


def _solve(cov, cap):
    """Pairwise exact line search. Stop only at a feasible exchange optimum."""
    n = len(cov)
    require(cap * n >= 1, "INFEASIBLE_WEIGHT_CAP")
    w = [D(1) / n] * n
    scale = max(cov[i][i] for i in range(n))
    costs = [_dot(row, w) for row in cov]

    def exchange(marginal):
        if n * cap == 1:
            return 0, 0, D(0)
        sell = max((i for i in range(n) if w[i] > 0), key=marginal.__getitem__)
        buy = min((i for i in range(n) if w[i] < cap), key=marginal.__getitem__)
        gap = max(D(0), marginal[sell] - marginal[buy]) / scale
        return sell, buy, gap

    for step in range(50001):
        i, j, gap = exchange(costs)
        if gap <= TOL:
            costs = [_dot(row, w) for row in cov]
            i, j, gap = exchange(costs)
            if gap <= TOL:
                require(all(0 <= v <= cap for v in w) and abs(sum(w) - 1) <= TOL,
                        "INFEASIBLE_TARGET")
                return w, _dot(costs, w), gap, step
        if step == 50000:
            break
        curvature = cov[i][i] + cov[j][j] - 2 * cov[i][j]
        require(curvature > 0, "UNRESOLVED_CURVATURE")
        delta = min(w[i], cap - w[j], (costs[i] - costs[j]) / curvature)
        w[i] -= delta
        w[j] += delta
        costs = [v + delta * (row[j] - row[i]) for v, row in zip(costs, cov)]
    raise ValueError("OPTIMIZER_DID_NOT_CONVERGE")


def _prior(value):
    if value is None:
        return {}
    require(type(value) is dict and 1 <= len(value) <= 50000, "INVALID_CURRENT_WEIGHTS")
    prior = {}
    for symbol, weight in value.items():
        require(type(symbol) is str and re.fullmatch(r"[A-Z][A-Z0-9.-]{0,15}", symbol),
                "INVALID_CURRENT_SYMBOL")
        prior[symbol] = _number(weight, zero=True)
        require(prior[symbol] <= 1, "INVALID_CURRENT_WEIGHT")
    total = sum(prior.values())
    require(abs(total - 1) <= D("1e-10"), "CURRENT_WEIGHTS_MUST_SUM_TO_ONE")
    return {k: v / total for k, v in prior.items()}


def _allocate(job, rows):
    p = job["parameters"]
    prior = _prior(job["current_weights"])
    cap = D(p["cap_bps"]) / 10000
    require(len(rows) <= 128, "TOO_MANY_ASSETS")
    require(cap * len(rows) >= 1, "INFEASIBLE_WEIGHT_CAP")
    cov = _covariance(rows, p["lookback"], D(p["shrink_bps"]) / 10000)
    weights, variance, gap, steps = _solve(cov, cap)
    target = {row["symbol"]: w for row, w in zip(rows, weights)}
    changes_by_name = {k: target.get(k, 0) - prior.get(k, 0) for k in sorted(set(prior) | set(target))}
    buys = sum(max(0, d) for d in changes_by_name.values())
    sells = sum(max(0, -d) for d in changes_by_name.values())
    return dict(target_weights={k: float(v) for k, v in target.items()},
                changes={k: float(v) for k, v in changes_by_name.items()},
                turnover=float((buys + sells + (0 if prior else 1)) / 2),
                buys=float(buys), sells=float(sells),
                estimated_annualized_volatility=float((variance * p["annualization"]).sqrt()),
                solver=dict(steps=steps, scaled_exchange_gap=float(gap), tolerance=float(TOL)))


def evaluate(job):
    """Compute one dated research signal or allocation, without taking action."""
    with localcontext(Context(prec=80)):
        cutoff, rows = _validate(job)
        method = job["strategy_id"]
        result = _allocate(job, rows) if method == "minimum-variance" else _rank(job, rows)
        return dict(result, strategy_id=method, strategy_version="2.0.0", status="RESEARCH_ONLY",
                    as_of=job["as_of"], source=job["source"], cutoff=cutoff, parameters=dict(job["parameters"]),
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
    except (ValueError, TypeError, ArithmeticError, ImportError, OSError, RecursionError) as exc:
        print(json.dumps(dict(status="UNAVAILABLE", reason=str(exc), execution_authorized=False)))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
