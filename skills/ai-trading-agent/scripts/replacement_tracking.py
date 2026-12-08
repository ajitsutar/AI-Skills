"""Compare individual replacements to a fixed-entry-weight basket over matched sessions."""
import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
from statistics import fmean


def parse_weights(spec):
    weights = {}
    for item in spec.split(","):
        symbol, separator, value = item.partition("=")
        symbol = symbol.strip()
        if not separator or not symbol or symbol in weights:
            raise ValueError("Use each benchmark symbol once in SYMBOL=FRACTION form")
        try:
            weight = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError(f"Invalid weight for {symbol}") from exc
        if not weight.is_finite() or not 0 < weight <= 1 or float(weight) == 0:
            raise ValueError(f"Weight for {symbol} must be finite, positive and at most one")
        weights[symbol] = weight
    if sum(Fraction(w) for w in weights.values()) != 1:
        raise ValueError("Benchmark weights must sum to exactly one")
    return {symbol: float(weight) for symbol, weight in weights.items()}


def read_prices(raw):
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(rows, [])
    if not header or header[0].casefold() != "date":
        raise ValueError("Expected a CSV header beginning with date")
    header[0] = "date"
    symbols = header[1:]
    if not all(s and s == s.strip() for s in symbols) or len(set(header)) != len(header):
        raise ValueError("CSV column names must be unique and nonempty with no outer spaces")
    dates = []
    levels = []
    missing = {s: 0 for s in symbols}
    for row in rows:
        if len(row) != len(header):
            raise ValueError(f"Wrong column count on CSV line {rows.line_num}")
        day = date.fromisoformat(row[0])
        if row[0] != day.isoformat() or (dates and day <= dates[-1]):
            raise ValueError("Dates must be strictly increasing in YYYY-MM-DD form")
        prices = []
        for symbol, cell in zip(symbols, row[1:]):
            if cell.strip():
                price = float(cell)
                if not math.isfinite(price) or price <= 0:
                    raise ValueError(f"Invalid adjusted close for {symbol} on {day}")
            else:
                price = None
                missing[symbol] += 1
            prices.append(price)
        dates.append(day)
        levels.append(prices)
    return symbols, dates, levels, missing


def compare(raw, weight_spec, sessions):
    if isinstance(sessions, bool) or not isinstance(sessions, int) or sessions <= 0:
        raise ValueError("Holding sessions must be a positive integer")
    weights = parse_weights(weight_spec)
    symbols, dates, levels, missing = read_prices(raw)
    absent = sorted(set(weights) - set(symbols))
    if absent:
        raise ValueError("Missing benchmark price columns: " + ", ".join(absent))
    benchmark = [(symbols.index(s), w) for s, w in weights.items()]
    candidates = [(i, s) for i, s in enumerate(symbols) if s not in weights]
    if not candidates:
        raise ValueError("Supply at least one candidate price column outside the benchmark")
    possible = max(0, len(dates) - sessions)
    complete = [None not in row for row in levels]
    starts = [i for i in range(possible) if complete[i] and complete[i + sessions]]
    gaps = {s: [] for _, s in candidates}
    for i in starts:
        returns = [100 * (end / start - 1)
                   for start, end in zip(levels[i], levels[i + sessions])]
        if not all(math.isfinite(r) for r in returns):
            raise ValueError("Price ratio produces a nonfinite holding-period return")
        target = math.fsum(returns[col] * weight for col, weight in benchmark)
        for col, symbol in candidates:
            gaps[symbol].append(returns[col] - target)
    results = []
    if starts:
        for _, symbol in candidates:
            values = gaps[symbol]
            worst = min(values)
            begin = starts[values.index(worst)]
            results.append({
                "symbol": symbol, "mean_absolute_gap_pp": fmean(map(abs, values)),
                "mean_signed_gap_pp": fmean(values), "worst_signed_gap_pp": worst,
                "worst_window_start": dates[begin].isoformat(),
                "worst_window_end": dates[begin + sessions].isoformat(),
            })
        results.sort(key=lambda row: (row["mean_absolute_gap_pp"], row["symbol"]))
    return {
        "schema_version": 1, "csv_sha256": hashlib.sha256(raw).hexdigest(),
        "benchmark_entry_weights": weights, "holding_sessions": sessions,
        "gap_definition": "Candidate return minus fixed-entry-weight basket return, in percentage points.",
        "coverage": {
            "first_date": dates[0].isoformat() if dates else None,
            "last_date": dates[-1].isoformat() if dates else None,
            "session_rows": len(dates), "possible_windows": possible,
            "common_windows": len(starts), "excluded_windows": possible - len(starts),
            "missing_closes_by_symbol": missing,
            "status": "COMPARED" if starts else "NO_COMMON_WINDOWS",
        },
        "candidates": results,
        "limitations": [
            "Input dates define the session calendar. Price adjustment, corporate actions and omitted dates are unverified.",
            "All candidates use identical observed endpoints. Blank endpoints exclude that window for everyone. Intermediate blanks do not affect buy-and-hold returns.",
            "Overlapping windows are dependent. Historical gross returns exclude costs and taxes and do not establish future tracking or tax treatment.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Wide CSV of date and adjusted-close columns")
    parser.add_argument("--weights", required=True, help="Comma-separated SYMBOL=FRACTION entry weights")
    parser.add_argument("--sessions", required=True, type=int, help="Holding-period session intervals")
    args = parser.parse_args(argv)
    try:
        report = compare(args.csv.read_bytes(), args.weights, args.sessions)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, OverflowError, csv.Error) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
