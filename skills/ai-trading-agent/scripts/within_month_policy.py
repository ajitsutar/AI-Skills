"""Score matched, nonoverlapping portfolio windows on an asymmetric benchmark goal."""

import argparse
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path


POLICIES = ("hold", "exit_to_cash", "exit_and_replace")


def read_return(row, key):
    value = row[key]
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"Missing or invalid decimal return: {key}")
    try:
        number = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError(f"Invalid decimal return: {key}") from error
    if not number.is_finite() or number < -1:
        raise ValueError(f"Invalid unleveraged return: {key}")
    return number


def summarize(rows):
    """Report regime counts and paired disagreements on one cost/sample specification."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("Supply a nonempty array of matched windows")
    regimes = {}
    for label in ("spy_down", "spy_up", "spy_flat"):
        regimes[label] = {
            "windows": 0,
            "successes": dict.fromkeys(POLICIES, 0),
            "versus_hold": {
                policy: {"challenger_only": 0, "hold_only": 0}
                for policy in POLICIES if policy != "hold"
            },
        }
    previous_end = None
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("starting_book_id"), str) or not row["starting_book_id"].strip():
            raise ValueError("Each window needs its shared frozen starting-book identifier")
        start, end = date.fromisoformat(row["start"]), date.fromisoformat(row["end"])
        if start > end or (previous_end is not None and start <= previous_end):
            raise ValueError("Windows must be ordered and nonoverlapping")
        previous_end = end
        spy, vug = read_return(row, "spy"), read_return(row, "vug")
        label = "spy_up" if spy > 0 else "spy_down" if spy < 0 else "spy_flat"
        hurdle = max(spy, vug) if spy > 0 else Decimal(0)
        group = regimes[label]
        group["windows"] += 1
        passed = {policy: read_return(row, policy) > hurdle for policy in POLICIES}
        for policy, won in passed.items():
            group["successes"][policy] += int(won)
        for policy, differences in group["versus_hold"].items():
            differences["challenger_only"] += int(passed[policy] and not passed["hold"])
            differences["hold_only"] += int(passed["hold"] and not passed[policy])
    return {"regimes": regimes, "total_windows": len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("windows", type=Path, help="JSON array with one record per common starting basket and window")
    args = parser.parse_args()
    try:
        rows = json.loads(args.windows.read_bytes(), parse_float=Decimal)
        result = summarize(rows)
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.exit(2, f"Invalid comparison: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
