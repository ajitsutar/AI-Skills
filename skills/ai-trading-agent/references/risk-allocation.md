# Low volatility, low beta and minimum variance

Use the first two rules to rank individual stocks. Use the third to set weights for a supplied basket, accounting for how its stocks move together. Estimated risk can change after the decision.

Run `python -B scripts/risk_allocation.py examples/risk-allocation-fictional.json` in the skill folder. The command reads one regular local JSON file up to 128 MiB. It returns the request byte digest with successful calculations. The Python function is `risk_allocation.evaluate(job)`. Both routes are for research only.

## One decision close

Supply exactly `strategy_id`, `source`, `as_of`, `sessions`, `stocks`, `parameters` and the additional fields below. Follow the [stock ranking input checklist](stock-rankings.md#input-checklist) for the source label, dates, symbols, issuer IDs, numeric limits and positive split- and dividend-adjusted prices. Supply exactly one line per issuer. Every series must cover the same consecutive XNYS sessions ending at the stated close. Use a common currency. Require the complete history, including one extra close to calculate the first return. Missing data fail the job. The bundled calendar covers historical sessions, with compatible exchange calendar support required outside its range.

All parameters are integers. `lookback` is the number L of simple close-to-close returns ending at the decision, from 2 to 4,999. Do not trim outliers or subtract a risk-free rate. Check splits, dividends, stale prices and source errors upstream. Confirm that the source vintage, issuer mapping and universe were known by the close. The helper cannot verify these facts from an array of numbers.

| strategy_id | Parameters | Additional top-level fields |
|---|---|---|
| low-total-volatility | lookback, annualization, top_k | None |
| low-beta | lookback, top_k | benchmark_id, benchmark |
| minimum-variance | lookback, annualization, shrink_bps, cap_bps | current_weights |

For volatility, multiply the sample standard deviation with denominator L − 1 by the square root of `annualization`, the declared sessions per year from 1 to 366. This is total variability including market exposure. A flat price history scores zero and merits a liquidity check.

For beta, label the benchmark with a nonempty printable `benchmark_id` and supply matching total-return levels in `benchmark`. Divide the sum of products of centered returns by the sum of squared centered market returns. This is the slope with an intercept. A denominator at or below 1e-48 fails. The lowest signed slope leads, so a negative beta outranks zero. A short window or unusual benchmark can produce unstable estimates.

Both rankings return the metric and its negative as the score. Highest scores lead with symbol ascending on ties. `top_k` from 1 to 50,000 selects at most the available count. Selection uses exact return fractions for the beta and variance calculations before rounding the reported numbers.

## Allocation at scheduled closes

Supply one to 128 stocks. Each of `cap_bps` and `shrink_bps` is from 1 through 10,000 basis points. With sample covariance S of the last L session returns, let m be its mean diagonal and a = shrink_bps / 10,000. Use C = (1 − a)S + a m I. The identity target adds a common risk floor. Reject zero m. Positive shrinkage makes the covariance invertible even with duplicate paths.

Minimize wᵀCw with weights summing to one and every weight between zero and cap_bps / 10,000. Require sufficient aggregate capacity. Start at equal weights and shift weight from the highest marginal cost (Cw) among positive positions to the lowest among positions below the cap. Minimize along that line within both bounds. At convergence no feasible exchange lowers marginal cost by more than 1e-13 times the largest diagonal of C. A binding cap across all positions leaves a unique feasible point. Recheck feasibility and the marginal gap at the final weights. Failure to converge within 50,000 steps returns unavailable. Arithmetic uses 80-digit decimals before output rounding. The annualized estimate is √(annualization × wᵀCw).

Supply `current_weights` as a symbol-to-fraction object for the entire pretrade portfolio. Each weight must be between zero and one. The total must be within 1e-10 of one and is normalized. Use null only for an initial all-cash start. Include departed symbols at their current weights and reconcile symbol changes first. The helper targets zero for departures. It reports buys and sells as positive fractions and turnover as half the absolute weight changes including cash. Initial deployment has turnover one. Trading costs and turnover do not enter the objective.

## Fictional checks

The [sample job](../examples/risk-allocation-fictional.json) uses orthogonal returns. With 20% shrinkage the two diagonal variances are 0.052/3 and 0.148/3. The resulting targets are 74% and 26%, with 24% one-way turnover from equal weights.

For two more checks, start each time from that sample and remove `current_weights`.

- Set `strategy_id` to `low-total-volatility` and replace `parameters` with `{"lookback":4,"annualization":252,"top_k":1}`. MOCKA leads with half the volatility of MOCKB.
- Set `strategy_id` to `low-beta`, use `{"lookback":4,"top_k":1}`, add `"benchmark_id":"FICTIONAL"` and `"benchmark":[100,110,99,108.9,98.01]`. MOCKB leads with beta zero versus one for MOCKA.

## Test on later observations

Predeclare [rebalance dates](rebalance-dates.md), lookback, constraints, benchmarks and costs. On each chosen close, evaluate once with history truncated to that close. Record the vintage, inputs and results. Model a full rebalance from drifted holdings no sooner than the next session, respecting available cash and settlement. Carry the actual positions between resets. Compare against an equal-weight control using the same basket, trade dates and costs on a reserved later period. Report realized volatility, drawdown, return, turnover and cost sensitivity. The helper produces one estimate per call and does not simulate trades, run a schedule or measure future performance.
