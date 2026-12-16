"""Review supplied weighted-average shares and compare similar stocks offline."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date
from decimal import Context, Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
from heapq import nsmallest
import json
import math
from pathlib import Path

from point_in_time_data import strict_load
from quant_data_contracts import day, digest, require, text


MARKET = ("price", "median_dollars", "volatility", "return_3m", "max_daily_log_return")
HIGH, LOW, UNKNOWN = "WARNING", "BELOW_THRESHOLD", "UNKNOWN"


def fields(row, names):
    require(type(row) is dict and set(row) == set(names.split()), "EXPECTED_FIELDS_" + names)


def when(value):
    return date.fromisoformat(day(value))


def number(value):
    require(type(value) is int or (type(value) is float and math.isfinite(value)),
            "EXPECTED_FINITE_NUMBER")
    exact = Fraction(str(value))
    require(not exact or Fraction(1, 10**30) <= abs(exact) <= 10**30, "EXPECTED_FINITE_NUMBER")
    return exact


def key(row):
    value = text(row["issuer_id"], "ISSUER_REQUIRED")
    require(value.isascii() and value.isprintable() and value == value.upper(), "UPPERCASE_ISSUER_ID")
    when(row["as_of"])
    return row["as_of"], value


def shares(pair):
    if pair is None:
        return None
    require(type(pair) is list and len(pair) == 2, "EXPECTED_CURRENT_AND_PRIOR_SHARES")
    for count in pair:
        if count is not None:
            require(number(count) > 0, "POSITIVE_SHARE_COUNT_REQUIRED")
    return None if None in pair else tuple(map(number, pair))


def share_review(reports, cutoff):
    require(type(reports) is list, "FILINGS_LIST_REQUIRED")
    candidates = []
    seen = set()
    for r in reports:
        fields(r, "accession filed_on start end prior_start prior_end basic diluted verified")
        ref = text(r["accession"], "ACCESSION_REQUIRED")
        require(ref not in seen, "DUPLICATE_ACCESSION")
        seen.add(ref)
        filed, start, end, old_start, old_end = (
            when(r[k]) for k in ("filed_on", "start", "end", "prior_start", "prior_end"))
        require(old_start <= old_end < start <= end <= filed, "INVALID_PERIOD_ORDER")
        require(type(r["verified"]) is bool, "SOURCE_CHECK_REQUIRED")
        basic, diluted = shares(r["basic"]), shares(r["diluted"])
        if (cutoff - filed).days < 2:
            continue
        comparable = (350 <= (start - old_start).days <= 380 and
                      350 <= (end - old_end).days <= 380 and
                      abs(((end - start) - (old_end - old_start)).days) <= 7)
        candidates.append(((end, filed), comparable, r, basic, diluted))

    result = dict(status=UNKNOWN, growth=None, basis=None, filing=None, scale_caution=None,
                  excluded_by_clock=len(reports) - len(candidates))
    if not candidates:
        return dict(result, reason="NO_ELIGIBLE_FILING")
    latest = max(item[0] for item in candidates)
    choices = [item for item in candidates if item[0] == latest]
    if len(choices) != 1:
        return dict(result, reason="AMBIGUOUS_FILING",
                    accessions=sorted(item[2]["accession"] for item in choices))
    _, comparable, report, basic, diluted = choices[0]
    result["filing"] = report
    if (cutoff - latest[0]).days > 300:
        return dict(result, reason="STALE_PERIOD")
    if not comparable:
        return dict(result, reason="INCOMPARABLE_PERIODS")
    if not report["verified"]:
        return dict(result, reason="CHECK_FILING_AND_UNITS")
    if not (basic or diluted):
        return dict(result, reason="INCOMPLETE_PAIR")
    current, prior = basic or diluted
    growth = current / prior - 1
    return dict(result, status=HIGH if growth >= Fraction(1, 10) else LOW,
                growth=float(growth), basis="basic" if basic else "diluted", reason=None,
                scale_caution=max(current, prior) >= 10 * min(current, prior))


def market_features(row):
    if row is None:
        return None
    fields(row, " ".join(MARKET))
    for name, value in row.items():
        if value is not None:
            n = number(value)
            if name in MARKET[:3]:
                require(n > 0, "POSITIVE_MARKET_INPUT_REQUIRED")
            elif name == "return_3m":
                require(n >= -1, "INVALID_SIMPLE_RETURN")
    return tuple(number(row[k]) if row[k] is not None else None for k in MARKET)


def adverse(x):
    if x is None or None in x[3:]:
        return None
    return x[3] <= Fraction(-3, 10) and float(x[4]) >= math.log1p(.10)


def neighborhood(ids, features):
    """Pre-index by price. Return all qualifying controls with deterministic distances."""
    ordered = sorted((features[i][0], i) for i in ids
                     if features[i] is not None and None not in features[i][:3])
    prices = [item[0] for item in ordered]
    precision = Context(prec=80, rounding=ROUND_HALF_EVEN)
    log_two = precision.ln(Decimal(2))
    cache = {}

    def coordinates(k):
        if k not in cache:
            # log(a/b) = log(a) - log(b). Cache each stock's three log terms
            # rather than computing a fresh logarithm for every potential match.
            cache[k] = tuple((Decimal(n.numerator) / n.denominator).ln() / (base * log_two)
                             for n, base in zip(features[k][:3], (2, 2, 1)))
        return cache[k]

    def distance(a, b, path):
        # Binary logs can put equivalent ratios on opposite sides of a tie.
        # The local context is restored before yielding to the caller.
        with localcontext(precision):
            total = sum((u-v)**2 for u, v in zip(coordinates(a), coordinates(b)))
            total += sum((Decimal(n.numerator) / n.denominator)**2 for n in path)
            return float(total.sqrt().quantize(Decimal("1e-12")))

    def neighbors(subject, *, risk):
        x = features[subject]
        if x is None or None in x[:3]:
            return
        limits = (4 if risk else 2, 4, 2)
        first = bisect_left(prices, x[0] / limits[0])
        last = bisect_right(prices, x[0] * limits[0])
        for position in range(first, last):
            _, i = ordered[position]
            y = features[i]
            if subject == i or (risk and adverse(x) != adverse(y)):
                continue
            ratios = [max(a, b) / min(a, b) for a, b in zip(x[:3], y[:3])]
            if any(r > cap for r, cap in zip(ratios, limits)):
                continue
            if not risk:
                # The retrospective score comparison uses every eligible pair.
                yield None, i
                continue
            path = [abs(a - b) / Fraction(15, 100) for a, b in zip(x[3:], y[3:])]
            if max(path) <= 1:
                yield distance(subject, i, path), i
    return neighbors


def prepare(observations):
    require(type(observations) is list and observations, "OBSERVATIONS_REQUIRED")
    rows, features, filings = {}, {}, {}
    days = defaultdict(list)
    for obs in observations:
        fields(obs, "issuer_id as_of filings market score")
        k = key(obs)
        require(k not in rows, "DUPLICATE_ISSUER_DAY")
        days[k[0]].append(k)
        if obs["score"] is not None:
            number(obs["score"])
        x = features[k] = market_features(obs["market"])
        report = share_review(obs["filings"], when(k[0]))
        for item in obs["filings"]:
            identity = k[1], item["accession"]
            normalized = item.copy()
            for basis in ("basic", "diluted"):
                if item[basis] is not None:
                    normalized[basis] = [None if n is None else number(n) for n in item[basis]]
            require(filings.setdefault(identity, normalized) == normalized, "INCONSISTENT_FILING")
        rows[k] = dict(as_of=k[0], issuer_id=k[1], shares=report, market=obs["market"],
                       score=obs["score"], adverse_path=adverse(x),
                       peers=[], match_status="CONTROL")
    for ids in days.values():
        controls = [k for k in ids if rows[k]["shares"]["status"] == LOW
                    and rows[k]["adverse_path"] is not None]
        nearby = neighborhood(controls, features)
        for k in ids:
            row = rows[k]
            if features[k] is None or None in features[k]:
                row["match_status"] = "INCOMPLETE_MARKET"
            elif row["shares"]["status"] != LOW:
                selected = nsmallest(3, nearby(k, risk=True))
                row["peers"] = [dict(issuer_id=i[1], distance=d) for d, i in selected]
                row["match_status"] = "MATCHED" if selected else "NO_CLOSE_CONTROL"
    return rows, features, days


def read_outcomes(evaluation, rows):
    fields(evaluation, "as_of outcomes")
    cutoff = when(evaluation["as_of"])
    require(all(when(k[0]) <= cutoff for k in rows), "FUTURE_SIGNAL")
    require(type(evaluation["outcomes"]) is list, "OUTCOMES_LIST_REQUIRED")
    clocks, values = {}, {}
    for result in evaluation["outcomes"]:
        fields(result, "issuer_id as_of entry exit gross")
        k = key(result)
        require(k in rows and k not in values, "UNKNOWN_OR_DUPLICATE_OUTCOME")
        window = when(result["entry"]), when(result["exit"])
        require(when(k[0]) < window[0] <= window[1] <= cutoff, "INVALID_OUTCOME_CLOCK")
        require(clocks.setdefault(k[0], window) == window, "UNMATCHED_HOLDING_DATES")
        v = result["gross"]
        if v is not None:
            require(number(v) >= 0, "NEGATIVE_GROSS_VALUE")
        values[k] = v
    return {k: values.get(k) for k in sorted(rows)}


def mean(values):
    return math.fsum(values) / len(values) if values else None


def counts(values):
    known = [v for v in values if v is not None]
    return dict(total=len(values), measured=len(known), missing=len(values)-len(known),
                fivefold=sum(v >= 5 for v in known), halved=sum(v <= .5 for v in known),
                any_loss=sum(v < 1 for v in known))


def risk_comparison(rows, values, group):
    subjects = [k for k in values if rows[k]["shares"]["status"] == group]
    matched = [k for k in subjects if rows[k]["peers"]]
    pairs, usage = [], Counter()
    for k in matched:
        peers = [(k[0], p["issuer_id"]) for p in rows[k]["peers"]]
        # Keep matches fixed. Never replace a missing return with a farther neighbor.
        if values[k] is None or any(values[i] is None for i in peers):
            continue
        usage.update(peers)
        pairs.append((values[k], [values[i] for i in peers]))
    rates = {}
    for name, test in (("halved", lambda v: v <= .5), ("any_loss", lambda v: v < 1),
                       ("fivefold", lambda v: v >= 5)):
        a = mean([test(v) for v, _ in pairs])
        b = mean([mean([test(v) for v in controls]) for _, controls in pairs])
        rates[name] = dict(subject=a, peers=b, difference=None if not pairs else a-b)
    return dict(subjects=len(subjects), matched=len(matched), unmatched=len(subjects)-len(matched),
                complete=len(pairs), incomplete=len(matched)-len(pairs),
                unique_control_observations=len(usage), control_uses=sum(usage.values()), rates=rates)


def ranking(rows, features, days, values, severe):
    by_issuer = defaultdict(list)
    results = []
    scores = {k: number(r["score"]) for k, r in rows.items() if r["score"] is not None}
    for signal in sorted(days):
        ids = days[signal]
        controls = [i for i in ids if values[i] is not None and i in scores
                    and (values[i] <= .5 if severe else values[i] < 1)]
        nearby = neighborhood(controls, features)
        for k in sorted(ids):
            if values[k] is None or values[k] < 5:
                continue
            score = scores.get(k)
            peers = [] if score is None else sorted(i for _, i in nearby(k, risk=False))
            wins = sum(score > scores[i] for i in peers)
            ties = sum(score == scores[i] for i in peers)
            rank = (wins + .5 * ties) / len(peers) if peers else None
            if rank is not None:
                by_issuer[k[1]].append(rank)
            results.append(dict(as_of=signal, issuer_id=k[1], controls=[i[1] for i in peers],
                                wins=wins, ties=ties, rank=rank))
    return dict(winners=results, pairs=sum(len(r["controls"]) for r in results),
                matched_starts=sum(map(len, by_issuer.values())), matched_issuers=len(by_issuer),
                issuer_weighted_rank=mean([mean(v) for v in by_issuer.values()]))


def analyze(request):
    require(type(request) is dict, "REQUEST_REQUIRED")
    fields(request, "schema_version observations" + (" evaluation" if "evaluation" in request else ""))
    require(type(request["schema_version"]) is int and request["schema_version"] == 1,
            "INVALID_SCHEMA_VERSION")
    rows, features, days = prepare(request["observations"])
    coverage = Counter(row["shares"]["status"] for row in rows.values())
    result = dict(schema_version=1, status="RESEARCH_ONLY", execution_authorized=False,
                  observations_sha256=digest(request["observations"]),
                  observations=[rows[k] for k in sorted(rows)],
                  coverage={g: coverage[g] for g in (HIGH, LOW, UNKNOWN)},
                  evaluation=None)
    if "evaluation" in request:
        evaluation = request["evaluation"]
        values = read_outcomes(evaluation, rows)
        result["evaluation"] = dict(
            as_of=evaluation["as_of"], evaluation_sha256=digest(evaluation),
            outcomes=sorted(evaluation["outcomes"], key=key),
            by_group={g: counts([values[k] for k in values if rows[k]["shares"]["status"] == g])
                      for g in (HIGH, LOW, UNKNOWN)},
            matched={g: risk_comparison(rows, values, g) for g in (HIGH, UNKNOWN)},
            fivefold_vs_loss=ranking(rows, features, days, values, False),
            fivefold_vs_halving=ranking(rows, features, days, values, True))
    return deepcopy(result)


def parse_request(raw):
    """Retain the shared strict loader and check decimal tokens before scoring."""
    def check_token(token):
        value = float(token)
        try:
            precise = Decimal(token)
        except InvalidOperation as exc:
            raise ValueError("INVALID_DECIMAL") from exc
        require(math.isfinite(value) and Decimal(str(value)) == precise,
                "DECIMAL_PRECISION_LOSS")
        return value

    request = strict_load(raw)
    # The loaded values alone cannot reveal underflow or rounding onto a cutoff.
    json.loads(raw, parse_float=check_token)
    return request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        result = analyze(parse_request(args.input.read_bytes()))
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
