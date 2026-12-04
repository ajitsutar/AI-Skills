"""Aggregate implementation shortfall for a registered single-currency order cohort."""
import argparse
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re

from institutional_acceptance import MAX_BYTES, _json, exact, text, clock
from investment_ops import implementation_shortfall
from quant_common import require, scalar


def replay(doc):
    exact(doc, ("as_of", "currency", "expected_order_ids", "orders"), "cohort")
    as_of = clock(doc["as_of"])
    require(isinstance(doc["currency"], str) and re.fullmatch("[A-Z]{3}", doc["currency"]), "CURRENCY_REQUIRED")
    expected = doc["expected_order_ids"]
    require(type(expected) is list and expected and all(type(i) is str and i.strip() for i in expected),
            "REGISTERED_ORDER_IDS_REQUIRED")
    require(len(set(expected)) == len(expected), "DUPLICATE_EXPECTED_ORDER")
    require(type(doc["orders"]) is list, "ORDERS_ARRAY_REQUIRED")
    expected_set, seen, fill_ids, results, totals = set(expected), set(), set(), [], []
    for row in doc["orders"]:
        exact(row, ("id", "instrument", "currency", "side", "quantity", "decision", "arrival", "horizon_at",
                    "terminal_price", "fills", "fees", "source"), "order")
        oid = text(row["id"], "id")
        require(oid in expected_set and oid not in seen, "UNKNOWN_OR_DUPLICATE_ORDER")
        seen.add(oid)
        text(row["source"], "source")
        text(row["instrument"], "instrument")
        require(row["side"] in ("buy", "sell") and row["currency"] == doc["currency"], "SIDE_OR_CURRENCY")
        qty = scalar(row["quantity"], "quantity", 1e-12)
        horizon = clock(row["horizon_at"])
        require(horizon <= as_of, "INCOMPLETE_HORIZON")
        for key in ("decision", "arrival"):
            exact(row[key], ("at", "price"), key)
        decision, arrival = row["decision"], row["arrival"]
        start, received = clock(decision["at"]), clock(arrival["at"])
        require(start <= received <= horizon, "INCONSISTENT_ORDER_CLOCKS")
        for item in (decision["price"], arrival["price"], row["terminal_price"]):
            if item is not None:
                scalar(item, "price", 1e-12)
        if row["fees"] is not None:
            scalar(row["fees"], "fees", 0)
        fills = row["fills"]
        require(type(fills) is list, "FILLS_ARRAY_REQUIRED")
        for fill in fills:
            exact(fill, ("id", "at", "quantity", "price"), "fill")
            fid = text(fill["id"], "fill_id")
            require(fid not in fill_ids, "DUPLICATE_FILL")
            fill_ids.add(fid)
            require(received <= clock(fill["at"]) <= horizon, "FILL_OUTSIDE_ORDER_WINDOW")
            scalar(fill["price"], "price", 1e-12)
            scalar(fill["quantity"], "quantity", 1e-12)
        # Quantities are decimal broker units. Compare them without an absolute
        # float tolerance that could swallow an entire small fractional order.
        unfilled = Fraction(Decimal(str(row["quantity"]))) - sum(Fraction(Decimal(str(f["quantity"]))) for f in fills)
        require(unfilled >= 0, "OVERFILL")
        missing = [label for label, value in (("decision_price", decision["price"]), ("arrival_price", arrival["price"]),
                                              ("fees", row["fees"])) if value is None]
        if unfilled and row["terminal_price"] is None:
            missing.append("terminal_price")
        item = {"id": oid, "instrument": row["instrument"], "source": row["source"], "missing": missing}
        if not missing:
            # With zero remainder, the terminal benchmark has zero economic weight.
            terminal = row["terminal_price"] if row["terminal_price"] is not None else decision["price"]
            costs = implementation_shortfall(row["side"], qty, decision["price"], arrival["price"], terminal,
                                             fills, row["fees"])
            require(all(math.isfinite(v) for v in costs.values() if isinstance(v, float)), "COST_OVERFLOW")
            item.update(costs=costs)
            totals.append((qty * decision["price"], costs["total_shortfall"]))
        results.append(item)
    missing_orders = sorted(expected_set - seen)
    aggregate = None
    if len(totals) == len(expected):
        notional = math.fsum(n for n, _ in totals)
        total = math.fsum(c for _, c in totals)
        require(math.isfinite(notional) and math.isfinite(total), "AGGREGATE_OVERFLOW")
        aggregate = {"intended_notional": notional, "total_shortfall": total,
                     "shortfall_bps": total / notional * 10000}
    return {"status": "COHORT_COMPUTED" if aggregate else "INCOMPLETE_COHORT", "as_of": doc["as_of"],
            "currency": doc["currency"], "missing_orders": missing_orders, "orders": results,
            "aggregate": aggregate, "execution_authorized": False,
            "scope": "Costs against supplied raw marks, fills, fees and expected IDs. Positive values are costs. "
                     "Source completeness and broker records require independent reconciliation."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        require(args.input.stat().st_size <= MAX_BYTES, "INPUT_SIZE_LIMIT")
        raw = args.input.read_bytes()
        result = replay(_json(raw))
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0 if result["aggregate"] else 2
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as exc:
        parser.exit(2, f"execution_cost_replay: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
