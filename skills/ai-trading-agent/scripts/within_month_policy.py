"""Legacy input adapter for archived matched-window packets."""
import argparse
from decimal import Decimal
import json
from pathlib import Path

from matched_policy_returns import summarize as matched_summary


POLICIES = ("hold", "exit_to_cash", "exit_and_replace")


def summarize(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Supply a nonempty array of matched windows")
    # These literal column names and sign rules belong to the archived input format.
    objective = {"regime":"spy", "comparators":["spy","vug"], "up":"beat_all", "down":"profit", "flat":"profit"}
    windows = [{"start":r["start"], "end":r["end"], "starting_book_id":r["starting_book_id"],
                "benchmarks":{k:r[k] for k in ("spy","vug")}, "strategies":{k:r[k] for k in POLICIES}} for r in rows]
    result = matched_summary({"objective":objective, "windows":windows})
    result["regimes"] = {"spy_"+k:v for k,v in result["regimes"].items()}
    return result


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
