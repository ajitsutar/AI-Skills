"""Rank four fixed stock research signals on aligned daily closes and total returns."""
import argparse
import json
import math
from numbers import Real
from pathlib import Path
import sys

from quant_data_contracts import day, digest, instant, require, text
from report_facts import strict_json
from research_calendar import research_zone
from trading_calendar import sessions as exchange_sessions

SIGNALS = ("close_high_252", "market_residual_momentum",
           "low_idiosyncratic_volatility", "short_reversal_21")
METHOD = "equity-price-challengers-1"


def window(values, size, *, price=False):
    if len(values) < size:
        return None
    result = []
    for value in values[-size:]:
        if isinstance(value, bool) or not isinstance(value, Real):
            return None
        try:
            value = float(value)
        except OverflowError:
            return None
        if not math.isfinite(value) or (value <= 0 if price else value < -1):
            return None
        result.append(value)
    return result


def market_fit(stock, market):
    """Centered one-factor OLS with an intercept. Sigma uses n-2 degrees of freedom."""
    n = len(stock)
    market_mean, stock_mean = math.fsum(market) / n, math.fsum(stock) / n
    dx = [x - market_mean for x in market]
    dy = [y - stock_mean for y in stock]
    ssx = math.fsum(x * x for x in dx)
    if min(market) == max(market) or ssx == 0 or not math.isfinite(ssx):
        return None
    beta = math.fsum(x * y for x, y in zip(dx, dy)) / ssx
    residuals = [y - beta * x for x, y in zip(dx, dy)]
    sigma = math.hypot(*residuals) / math.sqrt(n - 2)
    if not math.isfinite(beta) or not math.isfinite(sigma):
        return None
    # An exactly affine path evaluated in binary arithmetic may leave roundoff.
    noise = 32 * sys.float_info.epsilon * max(map(abs, stock))
    return stock_mean, market_mean, beta, (0.0 if sigma <= noise else sigma)


def score_series(prices, returns, market_returns):
    """One security on a caller-aligned grid ending at the decision close.

    Missing cells may be None or NaN. Results are higher-is-better, or None
    if the signal cannot be computed. Input verification and ranks are in score_panel.
    """
    require(len(prices) == len(returns) == len(market_returns), "SERIES_LENGTH_MISMATCH")
    scores = dict.fromkeys(SIGNALS)
    closes = window(prices, 252, price=True)
    if closes is not None:
        scores["close_high_252"] = closes[-1] / max(closes)
    recent = window(returns, 21)
    if recent is not None:
        change = math.prod(1 + r for r in recent) - 1
        if math.isfinite(change):
            scores["short_reversal_21"] = -change
    # Each fit uses its own window. A gap affects only the signals that use it.
    for signal, stock, market, length in (
        ("low_idiosyncratic_volatility", returns, market_returns, 63),
        ("market_residual_momentum", returns[-252:-21], market_returns[-252:-21], 231),
    ):
        y, x = window(stock, length), window(market, length)
        if y is None or x is None:
            continue
        try:
            if signal == "low_idiosyncratic_volatility":
                fit = market_fit(y, x)
                if fit is not None:
                    scores[signal] = -fit[3]
            else:
                fit = market_fit(y[:126], x[:126])
                if fit is not None and fit[3] > 0:
                    mean_y, mean_x, beta, sigma = fit
                    residual_sum = math.fsum((a - mean_y) - beta * (b - mean_x)
                                             for a, b in zip(y[126:], x[126:]))
                    value = (residual_sum / 105) / sigma
                    if math.isfinite(value):
                        scores[signal] = value
        except (OverflowError, ValueError):
            # Nonrepresentable arithmetic leaves this score unavailable.
            continue
    return scores


def score_panel(document):
    """Check a single XNYS decision grid and rank the supplied eligible securities."""
    fields = {"as_of", "snapshot_at", "vintage", "universe_id", "universe_basis", "market_id",
              "currency", "price_basis", "return_basis", "sessions", "market_returns", "securities"}
    require(isinstance(document, dict) and set(document) == fields, "EXPECTED_PANEL_FIELDS")
    for field in ("universe_id", "market_id", "currency"):
        text(document[field], field.upper() + "_REQUIRED")
    require(document["price_basis"] == "split_adjusted_close_ex_dividends" and
            document["return_basis"] == "simple_total_return_decimal", "PRICE_OR_RETURN_BASIS_MISMATCH")
    require(document["universe_basis"] in ("dated_membership", "fixed_roster"), "UNKNOWN_UNIVERSE_BASIS")
    cutoff, captured = instant(document["as_of"]), instant(document["snapshot_at"])
    vintage = document["vintage"]
    require(vintage in ("as_of_capture", "retrospective_snapshot"), "UNKNOWN_DATA_VINTAGE")
    if vintage == "as_of_capture":
        require(captured <= cutoff, "SNAPSHOT_AFTER_AS_OF")
    days = document["sessions"]
    require(isinstance(days, list) and 1 <= len(days) <= 252, "SUPPLY_LAST_1_TO_252_XNYS_SESSIONS")
    for entry in days:
        day(entry)
    end = cutoff.astimezone(research_zone("America/New_York")).date().isoformat()
    schedule = exchange_sessions(days[0], end, "XNYS")
    completed = [row for row in schedule if instant(row["close"]) <= cutoff]
    require(days == [row["date"] for row in completed], "EXPECTED_COMPLETE_GRID_THROUGH_DECISION")
    require(captured >= instant(completed[-1]["close"]), "SNAPSHOT_BEFORE_FINAL_CLOSE")
    market = document["market_returns"]
    require(isinstance(market, list) and len(market) == len(days), "MARKET_GRID_LENGTH_MISMATCH")
    securities = document["securities"]
    require(isinstance(securities, list), "SECURITY_ROWS_REQUIRED")
    records, seen = [], set()
    for row in securities:
        require(isinstance(row, dict) and set(row) == {"id", "eligible", "closes", "returns"},
                "EXPECTED_SECURITY_FIELDS")
        identifier = text(row["id"], "SECURITY_ID_REQUIRED")
        require(identifier not in seen, "DUPLICATE_SECURITY_ID")
        seen.add(identifier)
        eligible = row["eligible"]
        require(eligible is None or type(eligible) is bool, "ELIGIBILITY_MUST_BE_TRUE_FALSE_OR_NULL")
        for name in ("closes", "returns"):
            require(isinstance(row[name], list) and len(row[name]) == len(days), "SECURITY_GRID_LENGTH_MISMATCH")
        scores = score_series(row["closes"], row["returns"], market) if eligible else dict.fromkeys(SIGNALS)
        records.append({"id": identifier, "eligible": eligible, "scores": scores})
    records.sort(key=lambda row: row["id"])
    rankings, counts = {}, {}
    eligible_count = sum(row["eligible"] is True for row in records)
    for name in SIGNALS:
        scored = [row for row in records if row["scores"][name] is not None]
        scored.sort(key=lambda row: (-row["scores"][name], row["id"]))
        rankings[name] = [row["id"] for row in scored]
        counts[name] = {"ranked": len(scored), "eligible_without_score": eligible_count - len(scored)}
    return {"method": METHOD, "input_sha256": digest(document), "as_of": document["as_of"],
            "snapshot_at": document["snapshot_at"], "vintage": vintage, "universe_id": document["universe_id"],
            "universe_basis": document["universe_basis"], "market_id": document["market_id"],
            "currency": document["currency"], "session_count": len(days), "last_session": days[-1],
            "eligibility_counts": {"supplied": len(records), "eligible": eligible_count,
                                   "ineligible": sum(r["eligible"] is False for r in records),
                                   "unknown": sum(r["eligible"] is None for r in records)},
            "coverage": counts, "rankings": rankings, "securities": records,
            "limits": "Ranks describe supplied data and declared eligibility. Coverage authenticity, tradability, subsequent returns and costs require separate evidence."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    try:
        result = score_panel(strict_json(parser.parse_args().panel.read_bytes()))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        parser.exit(2, str(error) + "\n")
