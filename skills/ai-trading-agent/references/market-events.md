# Capitalization, dividends and earnings surprises

Choose one ranking question per run. Size measures issuer equity value, yield measures past regular payouts relative to price, and earnings surprise measures the gap between an original announcement and a consensus available beforehand. None estimates an expected investment return.

## Run and inspect

Run from the skill folder with standard Python.

```sh
python -B scripts/market_events.py examples/market-events-fictional.json
```

For a different job, save either JSON example below and pass its path instead. Python callers can import `evaluate(job)` from `market_events` with the skill's scripts folder on the import path. The CLI adds `request_sha256` for the exact input bytes. Save them with the output and evidence records. Both interfaces return versioned, research-only results. Invalid requests fail. The CLI exits with code 2 for rejected input.

Use one row per issuer and preselect one representative common security using information available at the cutoff. Use stable issuer IDs and distinct symbols. Keep the supplied population and every exclusion with the result. Each score ranks highest first using exact ratios, with symbol ascending for ties. Output numbers are rounded for display. `ranking` includes all scored rows and `selected` includes at most `top_k` (a positive integer through 1,000,000). Do not replace excluded rows with neutral scores. These are selection rules only. Model entry after the decision, liquidity, costs, sizing, exits, corporate actions and validation separately.

## Shared evidence rules

- `as_of` is the decision instant. Supply RFC 3339 instants with an offset, including for market closes, ex dates at session open and actual release times. Age limits are elapsed hours or 24-hour days, inclusive. Use positive integers for these limits.
- `source` identifies a retained snapshot. Each row's `available_at` is when the identity mapping and the version of its inputs used here were available, no later than the decision. Use USD for *all* monetary amounts on a row. Do not mix currencies, unit scales, share classes or accounting series. A share basis identifies the split adjustment vintage. Use a price without dividend adjustments.
- Set `complete` to true only with verified coverage through the relevant cutoff, including the price snapshot or the disclosure history. Use false for unverified coverage. Keep the required fields and use empty lists for unavailable collections. Null price, share count, turnover, regular payout or EPS values mean missing observations. Use positive prices and amounts for actual cash events. EPS can be negative or zero.
- Coverage, source identity, trading calendars, issuer mappings, normalization and event classifications are caller attestations. The helper checks declared dates and units, not upstream truth. Conflicting fields, malformed inputs and duplicate identifiers may reject the request. For an ordinary exclusion, inspect the reason in `exclusions`. A short selection can reflect gaps.

## Small capitalization

In `size`, use all distinct outstanding common share classes and a common completed `price_at`. For each class use its own price and positive whole share count as of `shares_at`, expressed on the same split vintage as that price. Count each economic class once. Avoid double counting depositary receipts or listings of the same class. Exclude the issuer if an unlisted class cannot be valued. Do not use float, weighted average EPS shares or a class count scaled in millions.

The score is the negative sum over classes of USD price times total shares outstanding. Reject repeated class symbols. Require the representative class in the complete roster. Its `turnover_usd` is the median daily dollar value traded over the last 20 completed sessions through that close, including days of zero trading. Supply a positive `min_turnover_usd`, a `max_price_hours` through 168 and a `max_shares_days` through 550. Require turnover at least the threshold and share count dates no later than the close. Both ages are measured against the decision instant.

In the bundled [fictional example](../examples/market-events-fictional.json), Toy-A represents two classes worth 500,000 and 900,000 combined into 1,400,000. Toy-C is selected with 1,200,000. Filtering for turnover still leaves execution and concentration risk.

## Trailing dividend yield

In `dividend-yield`, add regular gross cash per share with ex instants in `(as_of − 365 days, as_of]`. Exclude special payments, noncash distributions and announced future dividends. The input ledger accepts only regular or special cash distributions. Supply the final known version of each distinct event once. A covered empty ledger means zero. An unknown payout history must have `complete` false. Require each qualifying distribution available by the snapshot, on the same share basis and ex by the close used for the price. Apply the same price age convention as size.

Divide by the closing price. The example gives 0.025, or 2.5%. A high yield can reflect a price collapse or precede a dividend cut.

```json
{
  "strategy_id": "dividend-yield",
  "as_of": "2025-04-15T22:00:00Z",
  "source": "fictional-cash-history",
  "parameters": {"top_k": 1, "max_price_hours": 24},
  "securities": [{
    "symbol": "Toy-A", "issuer_id": "toy-one", "currency": "USD", "complete": true,
    "available_at": "2025-04-15T21:00:00Z", "price_at": "2025-04-15T20:00:00Z",
    "price": 20, "share_basis": "april-units",
    "dividends": [
      {"id": "regular-1", "kind": "regular", "ex_at": "2025-01-10T14:30:00Z",
       "available_at": "2025-01-02T15:00:00Z", "cash": 0.5, "share_basis": "april-units"},
      {"id": "extra-1", "kind": "special", "ex_at": "2025-02-10T14:30:00Z",
       "available_at": "2025-02-03T15:00:00Z", "cash": 1, "share_basis": "april-units"}
    ]
  }]
}
```

## Earnings surprise

In `earnings-surprise`, supply quarterly consensus snapshots and earnings releases. Group by exact fiscal `period_end` (YYYY-MM-DD) using one comparable series across issuers. Choose the latest quarter released by the decision. Take its earliest release even if a correction follows. Use the original EPS and announcement instant. Missing, tied, incomparable or unavailable original results exclude the issuer, with no fallback to an earlier quarter. Require `horizon_days` from release to decision and `max_forecast_days` from forecast observation to release, both through 365.

Use either `GAAP_DILUTED` or `ADJUSTED_DILUTED` consistently. For adjusted EPS, also verify consistent adjustment definitions at source. A matching consensus has the same period, basis and split vintage and both its timestamp and availability strictly precede the announcement. Use the most recent matching observation. An unresolved tie excludes the issuer. Require absolute forecast EPS at least the positive `min_abs_eps`. This limits unstable percentage changes near zero.

Score = (actual EPS − forecast EPS) / absolute forecast EPS. The example gives +0.25 because a loss of 0.30 was smaller than the expected loss of 0.40. After-hours disclosures may affect the next tradable price before entry. Validate separately against a dated benchmark.

```json
{
  "strategy_id": "earnings-surprise",
  "as_of": "2025-04-15T22:00:00Z",
  "source": "fictional-consensus-history",
  "parameters": {"top_k": 1, "horizon_days": 30, "max_forecast_days": 60,
                 "min_abs_eps": 0.05, "eps_basis": "GAAP_DILUTED"},
  "securities": [{
    "symbol": "Toy-A", "issuer_id": "toy-one", "currency": "USD", "complete": true,
    "available_at": "2025-04-15T21:00:00Z",
    "releases": [{
      "period_end": "2025-03-31", "released_at": "2025-04-15T20:10:00Z",
      "available_at": "2025-04-15T20:11:00Z", "eps": -0.30,
      "eps_basis": "GAAP_DILUTED", "share_basis": "april-units"
    }],
    "forecasts": [{
      "period_end": "2025-03-31", "forecast_at": "2025-04-14T13:00:00Z",
      "available_at": "2025-04-14T14:00:00Z", "eps": -0.40,
      "eps_basis": "GAAP_DILUTED", "share_basis": "april-units"
    }]
  }]
}
```
