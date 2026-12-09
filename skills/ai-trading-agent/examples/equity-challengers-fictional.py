"""Print a fictional full-window panel for scripts/equity_challengers.py."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from trading_calendar import sessions


def example():
    schedule = sessions("2022-12-01", "2023-12-29", "XNYS")[-252:]
    market = [(i % 5 - 2) / 200 for i in range(252)]
    securities = []
    for index, name in enumerate(("EXAMPLE-A", "EXAMPLE-B", "EXAMPLE-C"), 1):
        returns = [0.7 * m + index * (i % 3 - 1) / 500
                   + (0.0005 * index if 126 <= i < 231 else 0) for i, m in enumerate(market)]
        closes, price = [], 100.0
        for change in returns:
            price *= 1 + change
            closes.append(price)
        securities.append({"id": name, "eligible": True, "closes": closes, "returns": returns})
    return {"as_of": schedule[-1]["close"], "snapshot_at": schedule[-1]["close"],
            "vintage": "as_of_capture", "universe_id": "fictional-three",
            "universe_basis": "dated_membership", "market_id": "fictional-market",
            "currency": "USD", "price_basis": "split_adjusted_close_ex_dividends",
            "return_basis": "simple_total_return_decimal",
            "sessions": [row["date"] for row in schedule], "market_returns": market,
            "securities": securities}


if __name__ == "__main__":
    print(json.dumps(example(), indent=2, allow_nan=False))
