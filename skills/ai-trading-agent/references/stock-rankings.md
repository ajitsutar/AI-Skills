# Stock ranking methods

Use one screen to ask which stocks rank highest at the end of a supplied session. These methods operate independently. They do not choose an account, an investment universe, a trading schedule or an allocation.

Run `python -B scripts/stock_rankings.py INPUT.json` from the skill folder. The command reads a local JSON object and prints JSON. The Python entry point is `stock_rankings.evaluate(request)`. There are no strategy presets.

## Input checklist

- `source` is a nonempty, trimmed printable label for the retained evidence. Keep membership, listing histories and any exclusions as known at the decision. A present-day list used in the past can bias the results.
- `sessions` contains 2 to 5,000 consecutive XNYS regular session dates in ascending YYYY-MM-DD order. `as_of` is the final date. The bundled historical calendar works offline. Other dates need compatible coverage from `exchange_calendars`. The caller must verify the latest completed close and when data became available. Future dates are hypothetical.
- `stocks` is a nonempty array of up to 50,000 rows. Give each security a unique uppercase `symbol` (1–16 letters, digits, dots or hyphens, starting with a letter), a stable `issuer_id` (1–80 uppercase letters, digits, dots, colons, underscores or hyphens, starting with a letter or digit) and `prices`. Use a continuous history on a consistent split- and dividend-adjusted basis. Check corporate actions, stale quotes, exceptional jumps and reused symbols before ranking.
- Supply one positive price per session in every price array, subject to the gap rule below. The two turnover methods also require row arrays `raw_close` in USD and `volume` in shares on the same unadjusted basis. Durable strength, beta leadership and beta-adjusted momentum require one top-level `benchmark` array of aligned total-return levels. Multi-benchmark strength takes a `benchmarks` object. Omit unrelated fields.
- Use finite JSON numbers with at most 24 significant digits and 24 fractional places. Prices and benchmark levels range from 1e-12 through 1e15. Volume and the minimum raw price range from zero through 1e15. Duplicate keys, missing sessions and truncated histories fail the request. Only beta-adjusted momentum accepts explicit `null` observations. The CLI accepts a regular non-symlink file up to 128 MiB.
- Choose `strategy` from the table. Supply exactly its `parameters`. Session lags count back from the final close. A return with `lookback=L` and `skip=S` divides the close S sessions ago by the close L sessions ago and subtracts one. Without a skip, use today's close as the numerator.

## Methods

| Strategy | Required parameters | Question |
|---|---|---|
| `liquidity-skip` | `lookback, skip, liquidity_days, pool_size, min_price, fraction_bps` | Which stocks in a high-turnover pool led before the most recent period? |
| `trend-persistence` | `lookback, skip, liquidity_days, pool_size, min_price, secondary, average_days, weights, top_k` | Which liquid stocks gained over two intervals with frequent positive days and still trade above trend? |
| `durable-strength` | `lookback, skip, medium, short, block_days, blocks, top_k` | Does return strength coincide with repeated wins over a benchmark? |
| `beta-leadership` | `lookback, skip, medium, short, beta_days, top_k` | Which leaders also rank highly on recent returns and market sensitivity? |
| `beta-adjusted-momentum` | `lookback, skip, beta_days, top_k` and optional `min_pairs` | How much return remains after subtracting the estimated market contribution? |
| `multi-benchmark-strength` | `horizons, top_k` | Which stocks beat every benchmark at every horizon and retained the largest minimum lead? |
| `rebound-rank` | `lookback, medium, short, top_k` | Which long-term laggards rank better in recent intervals? |
| `recent-return` | `lookback, top_k` | Which stocks gained most or lost least over a single interval? |

Except for `min_price`, `horizons` and `weights`, parameters are positive integers. A skip can be zero. Require short < medium < lookback, skip < lookback and, where applicable, skip < secondary < lookback. Each lag and the product of block length and count must be smaller than the session count. Turnover and moving average windows count closes, including the last. The average window and beta return count must each be at least two. Supply up to 50,000 for pool size and top count.

**Turnover filters.** Multiply each unadjusted close by share volume. Require the last raw close to meet the price floor. Keep up to `pool_size` security lines by highest turnover statistic, resolving ties alphabetically. The skip method uses the trailing arithmetic mean, which must be positive. Rank the pool on the skipped return. Take the requested fraction of the final issuer list rounded up to the next whole name. Use 1 through 10,000 basis points.

The persistence method requires positive turnover on every trailing observation and uses the median. Compute three percentile ranks in the entire retained pool before trend filters. Use the lookback and secondary returns ending at the same skip, and the fraction of strictly positive daily returns between the older and newer closes of the lookback interval. `weights` is an array of three integer parts from 1 through 1,000,000 in that order. Divide their weighted sum by total parts. Require both skipped returns above zero and the latest adjusted close strictly above its trailing arithmetic mean. Fewer qualifiers can leave places empty.

**Benchmark comparisons.** Durable strength equally weights four percentile ranks. Use the skipped lookback return, unskipped medium and short returns, and the number of nonoverlapping blocks in which the stock strictly beat the benchmark. Work backward from the latest close in blocks of `block_days` returns. A tie earns no win.

Beta leadership first combines the percentile ranks of unskipped medium and short returns and the slope of daily simple stock returns on benchmark returns with an intercept over `beta_days` returns. Higher beta ranks higher. A constant benchmark return makes beta unavailable. Rank this combined score again. Average that rank with the ranks of the skipped lookback and unskipped medium returns. This emphasizes medium-term strength twice. The `inner_rank_sum` field reports the sum of the three one-based midranks before reranking.

**Other screens.** Rebound averages the percentile ranks of the negative lookback return and the two unskipped medium and short returns. It favors weaker long-term performance and stronger recent performance without requiring an outright loss or gain. Recent return simply ranks on the unskipped lookback return.

## Beta-adjusted momentum

For each stock, calculate its skipped cumulative return and the benchmark's return over the same `return_start` and `return_end`. Subtract `market_contribution = beta × benchmark_return` from the stock's `primary_return`. Rank the differences from high to low. These are historical decimal returns adjusted for one estimated market exposure. They do not establish alpha.

Estimate beta separately over the final `beta_days` daily returns through the decision close, including the skip period. The output dates `beta_start` and `beta_end` identify the first and last closes used to define that window. On each adjacent session pair, calculate simple returns for both series. Use the slope from a regression with an intercept, dividing the sum of paired centered cross-products by the sum of paired squared benchmark deviations. Negative slopes are allowed. Short samples and low benchmark variance can make estimates unstable.

An explicit `null` removes each affected daily interval from **both** series. Never bridge a gap. The factors `stock_gap_ends` and `benchmark_gap_ends` list the ending session of each affected interval within the beta window. An interval may appear on both lists. The slope uses the remaining `paired_count` intervals. Require every interval by default. To permit gaps, set `min_pairs` from 2 through `beta_days` before screening. Exclude a row for either missing cumulative endpoint, a missing decision close, insufficient pairs or a constant paired return series. Malformed prices still fail the request.

This fictional stock gained 25% through April 4. The benchmark gained 10%. The last two daily returns through April 5 were 25% and 5% for the stock and 10% and 0% for the benchmark. The slope is 2, so the adjusted score is 0.05. Two pairs illustrate the arithmetic only.

```json
{
  "strategy": "beta-adjusted-momentum",
  "source": "Fictional adjusted prices",
  "as_of": "2024-04-05",
  "sessions": ["2024-04-03", "2024-04-04", "2024-04-05"],
  "parameters": {"lookback": 2, "skip": 1, "beta_days": 2, "top_k": 1},
  "benchmark": [100, 110, 110],
  "stocks": [{"symbol": "SYNA", "issuer_id": "ISS1", "prices": [100, 125, 131.25]}]
}
```

## Multi-benchmark strength

Give 2–32 distinct positive session lags in `horizons` and 2–32 benchmark arrays in `benchmarks`. Each distinct reference label follows the same character rules as an issuer ID. Check that the labels identify the intended series and that all histories share the same dates and return basis. Every array must be complete.

Calculate cumulative returns through the decision close. At each horizon the stock must strictly beat the strongest benchmark, which means it beats every reference. The score is the smallest stock return minus benchmark return across all comparisons. A tie or loss excludes the stock. A passing stock may still have lost money. Overlapping horizons share observations.

The output `comparisons` lists benchmark returns by increasing lag. Stock `factors.returns` follow that order. The fields `weakest_horizon`, `weakest_benchmark` and `minimum_excess` identify the binding comparison. Ties use the shortest lag and then alphabetical benchmark label. Both screens use exact fractions before rounding output.

In this fictional example SYNA gains 15% and 38% against the strongest returns of 10% and 26%. Its smaller lead of five percentage points beats SYNB's four-point minimum.

```json
{
  "strategy": "multi-benchmark-strength",
  "source": "Fictional adjusted prices",
  "as_of": "2024-04-05",
  "sessions": ["2024-04-03", "2024-04-04", "2024-04-05"],
  "parameters": {"horizons": [1, 2], "top_k": 1},
  "benchmarks": {"IDXA": [100, 110, 121], "IDXB": [100, 120, 126]},
  "stocks": [
    {"symbol": "SYNA", "issuer_id": "ISS1", "prices": [100, 120, 138]},
    {"symbol": "SYNB", "issuer_id": "ISS2", "prices": [100, 100, 130]}
  ]
}
```

## Output and example

One-based ranks run from lowest to highest with exact midranks for ties. Divide each rank by the line count for its percentile. The final `ranking` runs highest first, breaks score ties by ascending ticker and keeps the first qualifying line per issuer. Single-return scores are decimal returns. Composite scores are weighted averages of percentiles. Printed numeric fields are rounded to floating-point precision. Use the returned order for close scores. Inspect `pool_size`, `exclusions`, `selected` and `requested_count` to detect limited breadth. Empty screens return `NO_QUALIFIERS`. Malformed CLI requests exit with code 2 and `UNAVAILABLE`. The CLI adds `request_sha256` for the exact supplied bytes.

This fictional snapshot selects SYNB. Its gain is 20% over the last two sessions versus 10% for SYNA.

```json
{
  "strategy": "recent-return",
  "source": "Fictional adjusted stock observations",
  "as_of": "2024-04-05",
  "sessions": ["2024-04-03", "2024-04-04", "2024-04-05"],
  "parameters": {"lookback": 2, "top_k": 1},
  "stocks": [
    {"symbol": "SYNA", "issuer_id": "ISS1", "prices": [20, 19, 22]},
    {"symbol": "SYNB", "issuer_id": "ISS2", "prices": [30, 34, 36]}
  ]
}
```

Do not infer orders, cash policy, fill prices or future returns from these ranks. If testing a strategy historically, rebuild the eligible population at each decision and allow no simulated entry before the following session. Check the effect of dropping failed or delisted stocks and account for turnover, fees and settlement separately. Keep actual configurations, holdings and results in private evidence.
