# Annual profitability and cash flows

Use one signal to rank a dated set of issuers. These measures answer different questions. Stable profitability can describe a persistently unprofitable business. Large gross repurchases can coexist with even larger issuance. Cash generation can fall while a company builds new facilities.

## Choose a signal

Let A be the arithmetic mean of the two latest annual closing asset balances. Flows are consolidated totals over the latest full fiscal year. All scores are fractions, with higher scores ranked first.

| Signal | Score | Interpretation |
|---|---|---|
| `profitability-variability` | For each of the latest `years` consecutive fiscal periods divide net income by that period’s closing assets. Return the negative sample standard deviation of these ratios, using divisor `years − 1` for the variance. | Closer to zero means more stable profitability. A constant series scores zero. |
| `net-cash-payout` | (Cash dividends on common shares + gross common share repurchase payments − cash proceeds from common share issuance) / A | Negative values mean issuance proceeds exceeded these payments. |
| `free-cash-productivity` | (Operating cash flow − gross purchases of property, plant and equipment) / A | Higher values indicate more cash generated per unit of assets after these purchases. |
| `repurchase-intensity` | Gross common share repurchase payments / A | This measures spending. Issuance, compensation and splits can change the share count independently. |

Use the [separate annual growth and accruals rankings](filing-challengers.md) for balance-sheet growth or the difference between operating cash flow and accounting earnings. A ratio scaled by assets does not measure yield on the investment’s market price. These methods neither forecast returns nor authorize orders.

## Run a fictional example

Save the following JSON as `sample.json` and run `python -B scripts/filing_signals.py sample.json` from the skill directory. The Python entry point is `evaluate(request)` in `scripts/filing_signals.py` with the skill’s scripts directory on the import path.

```json
{
  "signal": "net-cash-payout",
  "as_of_session": "2024-04-03",
  "securities": [
    {
      "symbol": "Toy-A",
      "issuer_id": "unit-A",
      "identity_on": "2024-03-04",
      "reports": [
        {
          "issuer_id": "unit-A", "accession": "example-one", "currency": "USD",
          "period_start": "2022-01-01", "period_end": "2022-12-31",
          "filed_on": "2023-02-01", "available_on": "2023-02-02",
          "assets": 80, "net_income": 4
        },
        {
          "issuer_id": "unit-A", "accession": "example-two", "currency": "USD",
          "period_start": "2023-01-01", "period_end": "2023-12-31",
          "filed_on": "2024-02-01", "available_on": "2024-02-02",
          "assets": 120, "net_income": 12, "common_dividends": 3,
          "common_repurchases": 5, "common_issuance": 2,
          "operating_cash_flow": 14, "fixed_asset_purchases": 4
        }
      ]
    }
  ]
}
```

The average asset balance is 100. Net payout is 6, so the score is 0.06. Changing only `signal` to `repurchase-intensity` gives 0.05 and `free-cash-productivity` gives 0.10. With `"signal": "profitability-variability"` and `"years": 2`, annual ratios of 0.05 and 0.10 give about −0.035355. Only the variability signal accepts `years`, an integer from 2 to 10 with a default of 3. The others always use two periods.

## Data and decision timing

- Supply one security for each distinct issuer. Use canonical issuer IDs, case-insensitively unique symbols, unique accession identifiers and the same issuer ID in every associated report. Include all relevant annual reports and revisions as complete observations. An empty list is valid. Select the dated universe and any industry exclusions separately. This scorer applies no industry filter.
- Use calendar dates in `YYYY-MM-DD` format in one market time zone. The caller establishes the actual trading session and local close. The identity evidence must precede that session by 1–365 calendar days. Use null if unavailable. Report starts and ends are inclusive. Each period must span 330–400 days and adjacent selected fiscal periods must meet without gaps or overlap. The most recent end must be at most 550 days old.
- `filed_on` is the filing date. `available_on` is the first date this complete version could be used under the study’s evidence policy. Set it no earlier than filing, public dissemination and any required observer or vendor delay. Same-day availability is excluded. For each fiscal end take the latest filing date among versions available before the session. An unresolved tie on a selected period leaves that issuer unscored. Missing fields in a newer selected version never inherit an older value.
- Statement metadata and `assets` are required on every row. For missing amounts or unknown currency use null. Only positive assets and confirmed USD qualify. Use the same units and consolidated scope throughout. Each of the six flow fields in the example may be omitted or null when unavailable. The chosen method requires its own flow inputs only, in the periods in the formula. An explicit zero is data. Gross payments and proceeds must be nonnegative. Only net income and operating cash flow may be negative.
- Use finite JSON numbers with at most 30 coefficient digits, decimal exponent between −24 and 24 inclusive and absolute value at most 10 to the power 24. The CLI reads decimal literals exactly. The Python function accepts integers, finite floats via their string representation and Decimal values within these limits. Rankings use exact fractions, including variance before taking the square root. Displayed scores are rounded to floating point and near-ties can print alike. Exact ties sort by symbol.
- Inspect `supplied`, `scored`, `ranking` and each issuer’s `coverage` reason and selected evidence. Invalid structure, inconsistent dates or invalid amounts reject the request. Incomplete data can leave an issuer without a score. Do not turn an unscored issuer into a zero. The helper does not retrieve or authenticate filings, verify units or provide a trading calendar. Preserve original documents and revision histories, distinguish retrospective reconstruction from contemporaneous capture, and model later execution, costs and delistings separately.
