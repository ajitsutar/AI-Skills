"""Evaluate one cross-sectional research signal on a dated snapshot."""
from __future__ import annotations

import argparse
from decimal import Context, Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from handoff_report import strict_json
from quant_data_contracts import require
from stock_rankings import _change, _fields, _rank_sum, _series, _snapshot


PARAMETERS = {
    "return-continuity": "lookback skip pool_bps",
    "volatility-adjusted-trend": "lookback secondary skip risk_days",
    "multi-speed-trend": "pairs risk_days clip",
    "multi-horizon-strength": "lags",
    "down-market-shortfall": "lookback",
    "two-factor-residual": "training evaluation skip",
    "trend-pullback": "lookback short pool_bps",
    "volatility-contraction": "short lookback",
    "historical-volatility": "lookback",
    "market-sensitivity": "lookback",
}
MARKET = {"down-market-shortfall", "two-factor-residual", "market-sensitivity"}
D = Decimal


def mean(x):
    if all(t == x[0] for t in x):
        return x[0]
    return sum(x) / len(x)


def deviation(x, adjustment=1):
    center = mean(x)
    return (sum((v - center) ** 2 for v in x) / (len(x) - adjustment)).sqrt()


def changes(x):
    return [(b - a) / a for a, b in zip(x, x[1:])]


def valid(strategy, p, n):
    _fields(p, PARAMETERS[strategy] + " top_k")
    for k, x in p.items():
        if k == "pairs":
            require(type(x) is list and 1 <= len(x) <= 32 and all(
                type(pair) is list and len(pair) == 2 and all(type(v) is int for v in pair)
                and 1 <= pair[0] < pair[1] <= n for pair in x)
                and len({tuple(pair) for pair in x}) == len(x), "INVALID_SPEEDS")
        elif k == "lags":
            require(type(x) is list and 2 <= len(x) <= 32 and all(
                type(v) is int and 0 < v < n for v in x) and len(set(x)) == len(x), "INVALID_LAGS")
        else:
            minimum = {"skip": 0, "training": 4, "risk_days": 2}.get(k, 1)
            maximum = {"top_k": 50000, "pool_bps": 10000, "clip": 100}.get(k, n - 1)
            require(type(x) is int and minimum <= x <= maximum, "INVALID_" + k.upper())
    if "lookback" in p:
        require(p["lookback"] > p.get("short", p.get("secondary", p.get("skip", 0))), "INVALID_ORDER")
    if "secondary" in p:
        require(p["secondary"] > p["skip"], "INVALID_SKIP")
    if strategy == "two-factor-residual":
        require(p["training"] + p["evaluation"] + p["skip"] < n, "INSUFFICIENT_RETURNS")
    if strategy in {"market-sensitivity", "historical-volatility"}:
        require(p["lookback"] >= 2, "NEED_TWO_RETURNS")
    if strategy == "volatility-contraction":
        require(p["short"] >= 2, "NEED_TWO_RETURNS")


def residual(y, x, z, p):
    a, b, c = (p[k] for k in ("training", "evaluation", "skip"))
    end = len(y) - c
    train, test = slice(end - a - b, end - b), slice(end - b, end)
    def center(v):
        m = mean(v[train])
        return [t - m for t in v[train]], mean(v[test]) - m
    require(len(set(x[train])) > 1 and len(set(z[train])) > 1, "DEPENDENT_FACTORS")
    u, du = center(x)
    v, dv = center(z)
    w, dw = center(y)
    def dot(j, k):
        return sum(l * r for l, r in zip(j, k))
    uu, uv, vv = dot(u, u), dot(u, v), dot(v, v)
    determinant = uu * vv - uv ** 2
    require(determinant > uu * vv * D("1e-20"), "DEPENDENT_FACTORS")
    uw, vw = dot(u, w), dot(v, w)
    beta = (uw * vv - vw * uv) / determinant
    gamma = (vw * uu - uw * uv) / determinant
    eps = [r - beta * t - gamma * s for r, t, s in zip(w, u, v)]
    scale = (dot(eps, eps) / (a - 3)).sqrt()
    require(scale > D("1e-24"), "UNRESOLVED_RESIDUAL_RISK")
    return (dw - beta * du - gamma * dv) / scale


def compute(method, p, prices, market, second):
    n = p.get("lookback")
    if method in {"market-sensitivity", "historical-volatility"}:
        # Exact ratios keep a constant shift or permutation from breaking a tie.
        y = changes([Fraction(v) for v in prices[-n-1:]])
        if method == "historical-volatility":
            center = mean(y)
            variance = sum((v - center) ** 2 for v in y) / (n - 1)
            return -(D(variance.numerator) / D(variance.denominator)).sqrt()
        x = market[-n:]
        center = mean(x)
        denom = sum((v - center) ** 2 for v in x)
        require(denom > D("1e-48"), "FLAT_MARKET")
        return sum((v - center) * w for v, w in zip(x, y)) / denom
    r = changes(prices)
    if method == "down-market-shortfall":
        losses = [min(D(0), a - b) for a, b in zip(r[-n:], market[-n:]) if b < 0]
        require(losses, "NO_NEGATIVE_MARKET_RETURNS")
        return -mean([v ** 2 for v in losses]).sqrt()
    if method == "two-factor-residual":
        return residual(r, market, second, p)
    if method == "volatility-contraction":
        long = deviation(r[-n:])
        require(long > D("1e-24"), "FLAT_STOCK")
        return -deviation(r[-p["short"]:]) / long
    if method == "multi-horizon-strength":
        return [_change(prices, lag) for lag in p["lags"]]
    if method == "trend-pullback":
        return _change(prices, n), -_change(prices, p["short"])
    if method == "return-continuity":
        k = p["skip"]
        earlier = r[-n:len(r) - k]
        ret = _change(prices, n, k)
        balance = sum((v > 0) - (v < 0) for v in earlier)
        return ret, D(balance * ((ret > 0) - (ret < 0))) / len(earlier)
    scale = deviation(r[-p["risk_days"]:])
    require(scale > D("1e-24"), "FLAT_STOCK")
    if method == "volatility-adjusted-trend":
        return [_change(prices, lag, p["skip"]) / scale for lag in (n, p["secondary"])]
    clip = D(p["clip"])
    values = [(mean(prices[-a:]) / mean(prices[-b:]) - 1) / (scale * D(b).sqrt())
              for a, b in p["pairs"]]
    return mean([min(clip, max(-clip, v)) for v in values])


def evaluate(request):
    """Rank one line per issuer, failing the snapshot on invalid inputs."""
    with localcontext(Context(prec=96)):
        require(type(request) is dict and type(request.get("strategy")) is str
                and request["strategy"] in PARAMETERS, "UNKNOWN_SIGNAL")
        method = request["strategy"]
        _fields(request, "source as_of sessions stocks parameters strategy" +
                (" benchmark" if method in MARKET else "") +
                (" second_index" if method == "two-factor-residual" else ""))
        p = request["parameters"]
        doc = {key: request[key] for key in ("sessions", "as_of", "source", "stocks")}
        doc.update(strategy="recent-return", parameters={"lookback": 1, "top_k": 1})
        cutoff, pool, _, exclusions = _snapshot(doc)
        n = len(request["sessions"])
        valid(method, p, n)
        require(len({r["issuer_id"] for r in pool}) == len(pool), "ONE_LINE_PER_ISSUER")
        market = None
        if method in MARKET:
            levels = _series(request["benchmark"], n)
            if method == "market-sensitivity":
                levels = [Fraction(v) for v in levels[-p["lookback"]-1:]]
            market = changes(levels)
        second = changes(_series(request["second_index"], n)) if "second_index" in request else None
        values = [compute(method, p, row["prices"], market, second) for row in pool]
        first = {}
        indices = list(range(len(pool)))
        if "pool_bps" in p:
            count = (len(pool) * p["pool_bps"] + 9999) // 10000
            order = sorted(indices, key=lambda i: (-values[i][0], pool[i]["symbol"]))
            exclusions.extend(dict(symbol=pool[i]["symbol"], reason="OUTSIDE_POOL") for i in order[count:])
            indices = order[:count]
            first = {i: float(values[i][0]) for i in indices}
            scores = [v[1] for v in values]
        elif method == "multi-horizon-strength":
            cols = list(zip(*values))
            scores = [D(v) / (2 * len(cols)) for v in _rank_sum(cols, [1] * len(cols))]
        elif method == "volatility-adjusted-trend":
            scores = [D(0)] * len(values)
            for col in zip(*values):
                avg, std = mean(col), deviation(col, 0)
                if std > D("1e-24"):
                    scores = [a + (v - avg) / std / 2 for a, v in zip(scores, col)]
        else:
            scores = values
        ranks = []
        for i in sorted(indices, key=lambda j: (-scores[j], pool[j]["symbol"])):
            rec = dict(symbol=pool[i]["symbol"], issuer_id=pool[i]["issuer_id"], score=float(scores[i]))
            if i in first:
                rec["screen_return"] = first[i]
            ranks.append(rec)
        return dict(strategy=method, status="RESEARCH_ONLY", as_of=request["as_of"], cutoff=cutoff,
                    source=request["source"], ranking=ranks, selected=ranks[:p["top_k"]],
                    exclusions=exclusions, earliest_entry="NEXT_SESSION", execution_authorized=False)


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
