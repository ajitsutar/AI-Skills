# Compare stock signals

These are independent research calculations on aligned daily data. Each request uses one rule, with no embedded portfolio, weighting scheme or trading schedule. Run `python -B scripts/selection_signals.py INPUT.json` from the skill directory, or call `selection_signals.evaluate(request)`. See [the strategy catalog](strategy-catalog.md) for the matching identifiers and [rebalance dates](rebalance-dates.md) to study sensitivity to decision timing.

## Prepare a snapshot

Use the [stock ranking input checklist](stock-rankings.md#input-checklist) for source, as_of, sessions, stocks, symbol, issuer_id and prices. Give **one security per issuer**. Resolve multiple listings with information known at the cutoff, before computing a cross-sectional statistic. Use consecutive regular XNYS sessions ending at as_of. Supply positive adjusted closes including dividends on one currency basis. Keep the actual listing identity, membership vintage, corporate actions, missing observations and source availability with the evidence. No fundamental, sector, tax or liquidity inference follows from a price rank.

Set strategy and the exact parameters in the table, plus integer top_k from 1 through 50,000. Only down-market-shortfall, market-sensitivity and two-factor-residual take a top-level benchmark. Only two-factor-residual also takes second_index. These are positive total-return index levels on the same grid and currency. Omit other fields. Number ranges and file limits match stock rankings. All counts are positive integers unless otherwise indicated. Days are trading sessions.

## Rules

Let R(L,S) = price at lag S divided by price at lag L, minus one. Use S = 0 when omitted. A lag of zero means today. L must exceed S. Each lag and daily return count needs an extra opening observation in the history. Standard deviation uses the sample denominator unless otherwise specified. Daily returns are simple close-to-close fractions. Larger scores rank higher. Exact ties break alphabetically by symbol.

| Strategy | Other parameters | Score |
|---|---|---|
| return-continuity | lookback, skip, pool_bps | Screen on R(lookback,skip). In the same interval multiply its sign by the fraction of up days minus the fraction of down days. Flat days count in the denominator. A negative trend can also be consistent. |
| trend-pullback | lookback, short, pool_bps | Screen on R(lookback), then prefer the most negative R(short) using its negative as score. Require short below lookback. |
| multi-horizon-strength | lags | Average ascending one-based return ranks with tied values sharing the average of the ranks they occupy. Give 2 to 32 distinct lags. |
| historical-volatility | lookback | Negative standard deviation of daily returns over at least two observations, in daily units. Flat prices can reflect stale marks. |
| market-sensitivity | lookback | Slope of daily stock returns on market returns with intercept, using at least two observations. High slopes lead. This is raw beta and says nothing about the quality of the fit. |
| down-market-shortfall | lookback | On market-negative days only, take the negative square root of the mean squared negative part of stock return minus market return. Outperformance contributes zero. Small samples can give misleading ties. |
| volatility-contraction | short, lookback | Negative ratio of recent to longer daily standard deviation. Require 2 ≤ short < lookback. Both windows end at the decision. Low values of the ratio may reflect illiquidity. |
| volatility-adjusted-trend | lookback, secondary, skip, risk_days | Divide R(lookback,skip) and R(secondary,skip) by daily volatility over risk_days through today. Standardize each column cross-sectionally using population deviation, then average the two z-scores. A constant column contributes zero. Require skip < secondary < lookback. |
| multi-speed-trend | pairs, risk_days, clip | For each pair [a,b], divide the ratio of the last a to last b arithmetic mean closes minus one by daily volatility times √b. Clamp to [−clip,clip] and average. Give 1–32 distinct pairs with 1 ≤ a < b ≤ number of closes and an integer clip from 1 to 100. |
| two-factor-residual | training, evaluation, skip | Fit an intercept and two slopes on the training period using both supplied index returns. Score the mean subsequent prediction error over evaluation divided by the training residual standard error with training minus three degrees of freedom. Require at least four training observations. |

For the two pooled rules take the highest pool_bps basis points of the population, rounding up, with pool_bps between 1 and 10,000. Alphabetical ties apply at the boundary. Only survivors enter the second stage. skip may be zero. risk_days requires at least two returns. For the two-factor regression use the final training + evaluation + skip returns, in that chronological order. Fit once per snapshot. Do not use skipped returns in fitting or scoring. A second index that is nearly redundant can make slope estimates unstable.

Unresolved inputs fail the entire calculation. No negative market days, a required volatility divisor or residual scale at most 1e-24, or market centered sum of squares at most 1e-48 for beta prevents the corresponding calculation. A two-factor design fails if the training centered Gram determinant is at most 1e-20 times the product of its diagonal terms. Standardization drops deviations at most 1e-24. The beta and historical volatility rules use exact fractions for slopes and variances. Square roots and other calculations use 96-digit decimal arithmetic. Constant training factors fail in either position. Output numbers are rounded to floating point after selection. Check exclusion reasons, actual selected count and source. A requested count above available names returns only those available. Trades would require a later session, feasible execution and separate authority.

## Fictional example

```json
{
  "source": "Invented illustration",
  "strategy": "down-market-shortfall",
  "as_of": "2023-11-27",
  "sessions": ["2023-11-22", "2023-11-24", "2023-11-27"],
  "benchmark": [20, 18, 21],
  "stocks": [
    {"symbol": "MOCKA", "issuer_id": "ISS1", "prices": [30, 24, 28]},
    {"symbol": "MOCKB", "issuer_id": "ISS2", "prices": [50, 48, 49]}
  ],
  "parameters": {"lookback": 2, "top_k": 1}
}
```

Only the first return enters. MOCKA lost 20% while the benchmark lost 10%, so its score is −0.10. MOCKB lost 4%, which scores zero and ranks first. A winning rank can still accompany an absolute loss.

The numerical fixtures in [test_selection_signals.py](../tests/test_selection_signals.py) cover every rule. Use historical snapshots with actual timing and costs before drawing portfolio conclusions. A signal score does not predict a specific return or cap losses.
