"""Horizon-neutral long-only research targets from a completed-session snapshot."""
import argparse
from datetime import date
from functools import lru_cache
import json
import math
from pathlib import Path
from statistics import covariance, mean, stdev


PROFILES = Path(__file__).resolve().parents[1] / "profiles"
IDS = ("cost-aware-rotation", "event-driven-trading", "volatility-targeted-exposure",
       "relative-strength-sector-rotation", "risk-budgeted-sizing", "benchmark-aware-active")


@lru_cache(maxsize=6)
def profile(name):
    if name not in IDS:
        raise ValueError("Unknown optional profile")
    data = json.loads((PROFILES / (name + "-v1.json")).read_bytes())
    if (data["profile_id"] != name or data["version"] != "1.0.0"
            or data["execution_authorized"] is not False or data["activation"] != "explicit_opt_in"):
        raise ValueError("Inconsistent profile definition")
    return data


def finite(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def history(snapshot, symbol, length):
    values = snapshot.get("returns", {}).get(symbol, ())
    if len(values) < length:
        return None
    tail = values[-length:]
    return tail if all(finite(x) and x >= -1 for x in tail) else None


def cum_return(returns):
    return math.prod(1 + value for value in returns) - 1


def candidate_names(snapshot, old, weights, depth):
    return family_candidates(snapshot, snapshot.get("families", {}).get(old), weights, depth)


def family_candidates(snapshot, family, weights, depth):
    issuers = snapshot.get("issuers", {})
    if not family or any(not issuers.get(symbol) for symbol in weights):
        return []
    excluded = {issuers[symbol] for symbol in weights}
    queue = snapshot.get("ranks", {}).get(family, [])
    return [symbol for symbol in queue[:depth] if issuers.get(symbol) and issuers[symbol] not in excluded]


def swap(weights, old, new):
    changed = dict(weights)
    weight = changed.pop(old)
    if new:
        changed[new] = weight
    return changed


def cost_rotation(s, weights, p):
    best = None
    hurdle = p["buffer"] + 2 * s["bps"] / 10000
    length = p["lookback"]
    for old in sorted(weights):
        queue = s.get("ranks", {}).get(s.get("families", {}).get(old), [])
        past = history(s, old, length)
        if old not in queue or queue.index(old) < p["incumbent_rank"] or past is None:
            continue
        for new in candidate_names(s, old, weights, p["challenger_depth"]):
            fresh = history(s, new, length)
            if fresh is None:
                continue
            estimated = (cum_return(fresh) - cum_return(past)) * min(s["remaining"], length) / length
            choice = (-estimated, old, new)
            if estimated > hurdle and (best is None or choice < best):
                best = choice
    if best is None:
        return weights, "No eligible switch exceeded the estimated cost and uncertainty allowance"
    _, old, new = best
    return swap(weights, old, new), f"Rank and trailing return spread justify replacing {old} with {new}"


def event_trading(s, weights, p, replacements, vacancy_fills, cash_exits):
    directions = {}
    for symbol, e in s.get("events", {}).items():
        if (isinstance(e, dict) and e.get("kind") == p["event_kind"]
                and isinstance(e.get("id"), str) and e["id"].strip()
                and e.get("available_on") == s["as_of"] and e.get("direction") in (-1, 1)
                and not isinstance(e.get("direction"), bool) and finite(e.get("change"))
                and e["direction"]*e["change"] >= p["minimum_absolute_change"]):
            directions[symbol] = e["direction"]
    changed = dict(weights)
    vacant = s.get("vacancies", {})
    for slot, row in vacant.items():
        if (not isinstance(slot,str) or not slot or not isinstance(row,dict) or not row.get("family")
                or not finite(row.get("weight")) or row["weight"] < 0):
            raise ValueError("Invalid funded vacancy")
    if math.fsum(row["weight"] for row in vacant.values()) > 1 - sum(weights.values()) + 1e-9:
        raise ValueError("Vacant slot budgets exceed available cash")
    for slot, row in sorted(vacant.items()):
        new = next((t for t in family_candidates(s,row["family"],changed,p["challenger_depth"])
                    if directions.get(t) == 1),None)
        if new and row["weight"] > 0:
            changed[new] = row["weight"]
            vacancy_fills[new] = slot
    for old in sorted(weights):
        if directions.get(old) != -1:
            continue
        occupied = {**weights, **changed}
        new = next((t for t in candidate_names(s, old, occupied, p["challenger_depth"])
                    if directions.get(t) == 1), None)
        changed = swap(changed, old, new)
        if new:
            replacements[new] = old
        else:
            cash_exits[old] = s.get("families", {}).get(old)
    return changed, ("New qualifying filings change the portfolio or fill a funded vacancy"
                     if changed != weights else "No actionable new filing for holdings or funded vacancies")


def sector_rotation(s, weights, p):
    ranking = s.get("sector_momentum", {})
    sectors = s.get("sectors", {})
    valid = {k:row for k, row in ranking.items() if isinstance(row, dict)
             and all(finite(row.get(field)) and row[field] >= -1 for field in ("r21", "r63"))}
    n = len(valid)
    if n < p["minimum_groups"]:
        return weights, "Insufficient groups with complete sector returns"
    ordered = [sorted(valid, key=lambda k:(-valid[k][field], k)) for field in ("r21", "r63")]
    leaders = set.intersection(*(set(order[:math.ceil(n * p["leader_fraction"])]) for order in ordered))
    laggards = set.intersection(*(set(order[math.ceil(n / 2):]) for order in ordered))
    matches = []
    for old in sorted(weights):
        if sectors.get(old) not in laggards:
            continue
        queue = s.get("ranks", {}).get(s.get("families", {}).get(old), [])
        for new in candidate_names(s, old, weights, p["challenger_depth"]):
            if sectors.get(new) in leaders:
                matches.append((queue.index(new), old, new))
                break
    if not matches:
        return weights, "No eligible same-family rotation between confirmed groups"
    _, old, new = min(matches)
    return swap(weights, old, new), f"Sector leadership supports replacing {old} with {new}"


def capped(scores, total, cap):
    """Allocate pro rata subject to an absolute issuer cap. Infeasible excess stays cash."""
    active = {k:v for k,v in scores.items() if v > 0}
    left = min(total, cap * len(active))
    result = {k:0.0 for k in scores}
    while active and left > 1e-12:
        denominator = sum(active.values())
        over = [k for k, v in active.items() if left * v / denominator > cap]
        if not over:
            for k, v in active.items():
                result[k] = left * v / denominator
            break
        for k in over:
            result[k] = cap
            del active[k]
            left -= cap
    return result


def risk_parity(histories, shrink):
    n = len(histories)
    cov = [[covariance(x, y) * (1.0 if i == j else 1 - shrink)
            for j, y in enumerate(histories)] for i,x in enumerate(histories)]
    if any(cov[i][i] <= 1e-16 for i in range(n)):
        return None
    # Coordinate descent solves Sigma*x = 1/x before normalizing to a risk budget.
    x = [1 / math.sqrt(cov[i][i]) for i in range(n)]
    for _ in range(128):
        change = 0.0
        for i in range(n):
            linear = sum(cov[i][j] * x[j] for j in range(n) if j != i)
            root = math.hypot(linear, 2 * math.sqrt(cov[i][i]))
            new = 2/(root+linear) if linear >= 0 else (root-linear)/(2*cov[i][i])
            change = max(change, abs(new/x[i]-1))
            x[i] = new
        if change <= 1e-9:
            return x
    return None


def allocate(s, weights, p, name):
    symbols = sorted(weights)
    total = sum(weights.values())
    length = p["lookback"]
    paths = [history(s, sym, length) for sym in symbols]
    if any(x is None for x in paths):
        return weights, "Incomplete aligned stock history"
    invested = [weights[t]/total for t in symbols]
    combined = [sum(a*b for a,b in zip(invested, row)) for row in zip(*paths)]
    if name == "volatility-targeted-exposure":
        risk = stdev(combined)*math.sqrt(252)
        target = min(1.0, p["annual_target"]/risk) if risk > 0 else 1.0
        if abs(target-total) < p["exposure_band"]:
            return weights, "Inside exposure band"
        return dict(zip(symbols, [v*target for v in invested])), "Scale the invested sleeve to the volatility target"
    if name == "risk-budgeted-sizing":
        raw = risk_parity(paths, p["shrinkage"])
        if raw is None:
            return weights, "Insufficient independent risk estimates"
        target = capped(dict(zip(symbols, raw)), total, p["issuer_cap"])
    else:
        mix = s.get("benchmarks")
        if (not isinstance(mix, dict) or not mix or any(not isinstance(k, str) or not k.strip()
                or not finite(v) or v <= 0 for k, v in mix.items())
                or not math.isclose(sum(mix.values()), 1, abs_tol=1e-9)):
            raise ValueError("Supply the benchmark role IDs and positive weights summing to one")
        refs = [(weight, history(s, key, length)) for key, weight in sorted(mix.items())]
        if any(path is None for _,path in refs):
            return weights, "Incomplete aligned benchmark history"
        benchmark = [math.fsum(w*path[i] for w,path in refs) for i in range(length)]
        scale = stdev(benchmark)
        if not scale or any(stdev(x) == 0 for x in paths):
            return weights, "Undefined historical correlation"
        scores = {k:max(0, covariance(h, benchmark)/(stdev(h)*scale)) for k,h in zip(symbols, paths)}
        if not any(scores.values()):
            return weights, "No positive benchmark-correlated tilt"
        tilt = capped(scores, total, p["issuer_cap"])
        if abs(sum(tilt.values())-total) > 1e-9:
            return weights, "Infeasible invested benchmark tilt under the cap"
        trials = []
        for fraction in p["blend_grid"]:
            mix = {k:weights[k]*(1-fraction)+tilt[k]*fraction for k in symbols}
            active = [sum(mix[k]*r for k,r in zip(symbols,row))-v for row,v in zip(zip(*paths),benchmark)]
            trials.append((stdev(active)*math.sqrt(252),fraction,mix))
        best = min(trials, key=lambda item:(item[0],item[1]))
        if trials[0][0]-best[0] <= p["minimum_tracking_error_reduction"]:
            return weights, "Estimated tracking-error improvement below threshold"
        target = best[2]
    if max(abs(target[k]-weights[k]) for k in symbols) < p["weight_band"]:
        return weights, "Inside weight-change band"
    return target, ("Reweight using covariance risk contributions" if name=="risk-budgeted-sizing"
                    else "Reduce measured tracking error to the benchmark blend")


def decide(profile_id, snapshot):
    """Return a research target. Input histories share one ordered session calendar."""
    config = profile(profile_id)
    date.fromisoformat(snapshot["as_of"])
    weights = snapshot["holdings"]
    if (not isinstance(weights,dict) or any(not isinstance(k,str) or not k or not finite(v) or v < 0
                                           for k,v in weights.items()) or sum(weights.values()) > 1+1e-9):
        raise ValueError("Holdings must be nonnegative unleveraged weights")
    if type(snapshot["remaining"]) is not int or snapshot["remaining"] < 0 or type(snapshot["weekly"]) is not bool:
        raise ValueError("Invalid review date or remaining trading-session count")
    weights = {k:v for k,v in weights.items() if v > 0}
    reason = "Outside review cadence or no remaining invested decision"
    target = weights
    replacements,vacancy_fills,cash_exits = {},{},{}
    has_vacancies = profile_id=="event-driven-trading" and snapshot.get("vacancies")
    if (weights or has_vacancies) and snapshot["remaining"] > 0 and (snapshot["weekly"] or config["cadence"]=="daily"):
        p = config["parameters"]
        if profile_id=="cost-aware-rotation":
            if not finite(snapshot.get("bps")) or not 0 <= snapshot["bps"] < 10000:
                raise ValueError("Supply a valid per-side cost estimate in basis points")
            target,reason = cost_rotation(snapshot, weights, p)
        elif profile_id=="event-driven-trading":
            target,reason = event_trading(snapshot, weights, p, replacements, vacancy_fills, cash_exits)
        elif profile_id=="relative-strength-sector-rotation":
            target,reason = sector_rotation(snapshot, weights, p)
        else:
            target,reason = allocate(snapshot, weights, p, profile_id)
        if profile_id in ("cost-aware-rotation","relative-strength-sector-rotation") and target != weights:
            replacements[next(iter(target.keys()-weights.keys()))] = next(iter(weights.keys()-target.keys()))
    if snapshot["remaining"] == 1:
        keys = weights.keys() | target.keys()
        selling = any(target.get(k,0) < weights.get(k,0)-1e-12 for k in keys)
        buying = any(target.get(k,0) > weights.get(k,0)+1e-12 for k in keys)
        if selling and buying:
            target,reason = weights,"Insufficient remaining sessions for both sale and funded purchase"
            replacements.clear()
            vacancy_fills.clear()
            cash_exits.clear()
    return {"weights":target, "reason":reason, "replacements":replacements,
            "vacancy_fills":vacancy_fills, "cash_exits":cash_exits}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=IDS)
    parser.add_argument("snapshot",type=Path)
    args = parser.parse_args()
    print(json.dumps(decide(args.profile,json.loads(args.snapshot.read_bytes())),indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
