"""Audit ranked stock allocations, eligibility evidence and combined exposure offline."""
import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import re

from point_in_time_data import strict_load
from quant_data_contracts import digest, instant, require


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), "EXPECTED_FIELDS " + names)


def identifier(value):
    require(type(value) is str and re.fullmatch(r"[A-Z0-9][A-Z0-9._:-]{0,79}", value),
            "UPPERCASE_IDENTIFIER_REQUIRED")
    return value


def positive(value):
    require(type(value) is int and 0 < value <= 10**18, "POSITIVE_INTEGER_REQUIRED")
    return value


def records(items, schema, allow_empty=False):
    require(type(items) is list and (allow_empty or items), "ARRAY_REQUIRED")
    for item in items:
        fields(item, schema)
        yield item


def weight(units, total):
    return {"units": units, "total_units": total, "weight": float(Fraction(units, total))}


def exposures(amounts, cap):
    if not amounts:
        return None
    total = sum(amounts.values())
    return {
        "by_issuer": {issuer: weight(amount, total) for issuer, amount in sorted(amounts.items())},
        "largest": weight(max(amounts.values()), total),
        "over_limit": None if cap is None else sorted(
            issuer for issuer, amount in amounts.items() if amount * 10000 > cap * total)
    }


def evaluate(request):
    fields(request, "as_of roster_at issuer_policy limit_bps roster slots holdings")
    as_of = instant(request["as_of"])
    require(instant(request["roster_at"]) == as_of, "RECHECK_ROSTER_AT_DECISION")
    policy = request["issuer_policy"]
    require(policy in ("combine", "distinct"), "ISSUER_POLICY_REQUIRED")
    cap = request["limit_bps"]
    if cap is not None:
        require(positive(cap) <= 10000, "LIMIT_EXCEEDS_100_PERCENT")
    roster = {}
    stopped = set()
    for row in records(request["roster"], "symbol issuer_id state"):
        symbol, issuer = identifier(row["symbol"]), identifier(row["issuer_id"])
        require(symbol not in roster, "DUPLICATE_SECURITY")
        state = row["state"]
        require(state in ("eligible", "excluded", "halted", "stopped", "unknown"),
                "INVALID_ELIGIBILITY_STATE")
        roster[symbol] = issuer, state
        if state == "stopped":
            stopped.add(issuer)

    # Marks are aggregated across sleeves. Never infer an issuer from the ticker alone.
    current = Counter()
    held_ids = set()
    issues = []
    for row in records(request["holdings"], "lot_id symbol issuer_id marked_at value_units", True):
        lot = identifier(row["lot_id"])
        require(lot not in held_ids, "DUPLICATE_LOT")
        held_ids.add(lot)
        require(instant(row["marked_at"]) == as_of, "UNALIGNED_MARK")
        symbol, issuer = identifier(row["symbol"]), identifier(row["issuer_id"])
        fact = roster.get(symbol)
        if fact is None or fact[0] != issuer or fact[1] == "unknown":
            issues.append({"lot_id": lot, "reason": "UNVERIFIED_HOLDING"})
        elif fact[1] != "eligible" or issuer in stopped:
            issues.append({"lot_id": lot, "reason": "REVIEW_EXISTING_HOLDING"})
        current[issuer] += positive(row["value_units"])

    # Validate even unused reserves. Preserve input order and count repeated issuers.
    slots = set()
    counts = Counter()
    targets = Counter()
    selected = []
    unresolved = []
    for slot in records(request["slots"], "slot_id ranked_at units ranked"):
        key = identifier(slot["slot_id"])
        require(key not in slots, "DUPLICATE_SLOT")
        slots.add(key)
        require(instant(slot["ranked_at"]) <= as_of, "FUTURE_RANKING")
        units = positive(slot["units"])
        options = []
        seen = set()
        for item in records(slot["ranked"], "symbol issuer_id", True):
            symbol, issuer = identifier(item["symbol"]), identifier(item["issuer_id"])
            require(symbol not in seen, "REPEATED_SECURITY_IN_RANKING")
            seen.add(symbol)
            options.append((symbol, issuer))
        skips = []
        for idx, (symbol, issuer) in enumerate(options, 1):
            fact = roster.get(symbol)
            if fact is None or fact[0] != issuer or fact[1] == "unknown":
                unresolved.append({"slot_id": key, "reason": "UNVERIFIED_CANDIDATE",
                                   "symbol": symbol, "rank": idx, "skipped": skips})
                break
            reason = "stopped" if issuer in stopped else fact[1]
            if reason == "eligible" and policy == "distinct" and issuer in targets:
                reason = "issuer_already_used"
            if reason != "eligible":
                skips.append({"symbol": symbol, "issuer_id": issuer, "reason": reason})
                continue
            targets[issuer] += units
            counts[issuer] += 1
            selected.append({"slot_id": key, "symbol": symbol, "issuer_id": issuer,
                             "rank": idx, "units": units, "skipped": skips})
            break
        else:
            unresolved.append({"slot_id": key, "reason": "RESERVES_EXHAUSTED", "skipped": skips})
    # A partial selection must never look like a renormalized investable portfolio.
    combined = None if unresolved else exposures(targets, cap)
    marked = None if any(i["reason"] == "UNVERIFIED_HOLDING" for i in issues) else exposures(current, cap)
    overlap = sorted(k for k, n in counts.items() if n > 1)
    breached = any(x and x["over_limit"] for x in (combined, marked))
    status = ("UNRESOLVED" if unresolved or (issues and marked is None) else
              "REVIEW" if issues or breached or overlap else "RESEARCH_ONLY")
    return {"status": status, "input_sha256": digest(request), "as_of": request["as_of"],
            "issuer_policy": policy, "limit_bps": cap, "current": marked, "proposed": combined,
            "overlapping_issuers": overlap, "holding_flags": issues, "unresolved": unresolved,
            "slot_diagnostics": selected, "execution_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    try:
        result = evaluate(strict_load(parser.parse_args().input.read_bytes()))
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (OSError, TypeError, ValueError, RecursionError, OverflowError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
