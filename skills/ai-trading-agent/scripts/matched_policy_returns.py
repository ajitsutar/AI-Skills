"""Score nonoverlapping, matched research windows against a caller-defined goal."""
import argparse
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path


def read_return(row, key):
    value = row[key]
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"Missing or invalid decimal return for {key}")
    try:
        number = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError(f"Invalid decimal return for {key}") from error
    if not number.is_finite() or number < -1:
        raise ValueError(f"Invalid unleveraged return for {key}")
    return number


def valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def summarize(packet):
    objective, rows = packet["objective"], packet["windows"]
    regime, comparators = objective["regime"], objective["comparators"]
    if not valid_id(regime) or not isinstance(comparators, list) or not all(map(valid_id, comparators)):
        raise ValueError("Supply the regime benchmark ID and comparator IDs")
    if len(set(comparators)) != len(comparators):
        raise ValueError("Duplicate comparator")
    conditions = {k:objective[k] for k in ("up","down","flat")}
    if any(v not in ("profit","beat_all") or (v == "beat_all" and not comparators) for v in conditions.values()):
        raise ValueError("Specify each regime condition and its required comparators")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Supply a nonempty array of matched windows")
    policies = tuple(sorted(rows[0]["strategies"]))
    if "hold" not in policies or len(policies) < 2 or not all(map(valid_id, policies)):
        raise ValueError("Supply holding and at least one candidate policy")
    groups = {k:{"windows":0, "successes":dict.fromkeys(policies,0),
                 "versus_hold":{p:{"challenger_only":0,"hold_only":0} for p in policies if p!="hold"}}
              for k in conditions}
    previous_end = None
    for row in rows:
        if not isinstance(row, dict) or not valid_id(row.get("starting_book_id")):
            raise ValueError("Each matched window requires its frozen starting book")
        start,end = date.fromisoformat(row["start"]), date.fromisoformat(row["end"])
        if start>end or (previous_end is not None and start<=previous_end):
            raise ValueError("Windows must be ordered and nonoverlapping")
        previous_end = end
        if sorted(row["strategies"]) != list(policies):
            raise ValueError("Policy set changed across matched windows")
        returns = {k:read_return(row["benchmarks"], k) for k in set(comparators) | {regime}}
        label = "up" if returns[regime]>0 else "down" if returns[regime]<0 else "flat"
        hurdle = max(returns[k] for k in comparators) if conditions[label]=="beat_all" else Decimal(0)
        group = groups[label]
        group["windows"] += 1
        passed = {k:read_return(row["strategies"],k)>hurdle for k in policies}
        for k, yes in passed.items():
            group["successes"][k] += int(yes)
        for k, pair in group["versus_hold"].items():
            pair["challenger_only"] += int(passed[k] and not passed["hold"])
            pair["hold_only"] += int(passed["hold"] and not passed[k])
    return {"regimes":groups,"total_windows":len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet",type=Path)
    args = parser.parse_args()
    try:
        result = summarize(json.loads(args.packet.read_bytes(),parse_float=Decimal))
    except (TypeError,ValueError,KeyError,OSError) as error:
        parser.exit(2,f"Invalid comparison: {error}\n")
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
