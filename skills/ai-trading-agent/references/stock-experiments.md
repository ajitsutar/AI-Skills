# Experimental stock rankings

Use `python -B scripts/stock_experiments.py INPUT.json` at the skill root for one **research-only** snapshot. The script reads a local file and prints JSON. It does not download data, persist a portfolio, create a schedule or authorize trades. Keep the file and results outside the skill. The same helper is callable as `stock_experiments.evaluate(document)` with the bundled scripts on the Python path.

These experiments test different questions. Does strength around a filing persist? Does a strong stock have support from related stocks? Should market stress or a rebound change which stocks rank highest? Treat each as a separate hypothesis. No performance or advantage is assumed.

## Prepare the same dated universe for each comparison

Supply one JSON object. Use only the fields for the chosen operation.

| Field | Contract |
|---|---|
| `strategy` | `filing-reaction`, `peer-leadership` or `market-regime` |
| `source` | Nonempty label identifying a retained input bundle with its as-of constituent list, issuer mapping, price basis and filing sources. Keep sources and data rights in the research record. |
| `as_of` | Last completed US regular session in YYYY-MM-DD form. The decision uses that close. |
| `sessions` | Exactly 253 consecutive XNYS session dates in ascending order ending on `as_of`. |
| `benchmarks` | Object with exactly `SPY` and `VUG` price arrays. Both serve as references only. |
| `stocks` | Nonempty list of current eligible stock rows. Each has `symbol`, `issuer_id`, `prices` and, only for the filing strategy, `filings`. |
| `top_k` | Integer number of stocks to rank into the basket, 1 through 100. |
| `calendar` | Optional object containing a `source` label and 253 offset-aware regular-session `closes` aligned to `sessions`. See calendar limits below. |

All three rankings use USD **total-return adjusted closing prices**. Supply one number for each session in every array. Positive prices from 1e-12 to 1e12 are accepted. Fractions such as 0.05 represent 5% in outputs. The issuer mapping, currency, price convention, corporate actions, declared universe, completeness of reports and actual availability by the cutoff are caller responsibilities. A digest binds the submitted JSON content. It cannot establish those facts.

Choose a single share class per issuer using a fixed rule before ranking. Use upper-case US ticker strings starting with a letter, up to 16 characters, with digits, dots and hyphens allowed. Supply a separate, stable issuer ID using up to 80 upper-case letters, digits, periods, colons, underscores or hyphens, starting with a letter or digit. Duplicate issuer IDs, duplicate symbols and the two benchmark symbols are rejected. The helper cannot independently classify other tickers as stocks or identify symbol reuse. Check the historical security identity through the entire window and reconcile it again at entry.

The bundled historical XNYS calendar covers 2000-01-01 through 2026-12-03. Beyond that range the helper uses the host's `exchange_calendars` when available. If that package or time-zone data is missing outside the archive, an explicit host calendar can supply the dates. Use offset-aware timestamps with seconds, such as `2024-12-24T18:00:00Z`. Supplied closes must correspond to 1 or 4 pm New York time, agree with accessible calendar records and be ordered weekdays no more than ten days apart. A supplied-only calendar is labeled unverified. Check holidays, special closures, actual close times and gaps independently. Never infer the grid from the observations being tested.

## Filing reaction

Every stock requires `filings`, an array of original and amended 10-Q and 10-K reports. Use an empty list for no known reports and preserve coverage gaps separately. Each report requires the following fields.

| Field | Meaning |
|---|---|
| `form` | `10-Q`, `10-K`, `10-Q/A` or `10-K/A` |
| `accession` | Unique retained report identifier |
| `filed_on` | Official filing date in YYYY-MM-DD form |
| `accepted_at` | Offset-aware acceptance timestamp with seconds |
| `known_at` | Earliest evidenced availability to the simulated research process, at or after acceptance |
| `concurrent_events` | List of other known material events in the return window. Use an empty list for a review finding none and null for unreviewed. |

Use the later of the official filing date and the New York acceptance date. Require that date to be at least two sessions before the signal and that the report be known by the signal close. Override the minimum filing-date lag with the top-level integer `delay_sessions` from 2 to 63. The lag applies to the effective date. The separate availability check compares the exact timestamp to the close.

Pick the most recent eligible effective date and then latest acceptance instant. Exclude the issuer if that selection is ambiguous, an amendment, or older than `max_age_days` calendar days. The default is 120 and the allowed integer range is 1 through 120. No older filing replaces a rejected latest selection. A report still outside the decision clock cannot supersede an available report. Test alternative 30- and 60-day limits separately.

Let t be the first session strictly **after** the effective date. The reaction is the stock's adjusted return from close t−2 through close t minus the arithmetic mean of SPY and VUG returns over those same two sessions. A filing on Friday with no intervening holiday uses Thursday to Monday. A weekend filing uses the same pair. The window can contain moves before public acceptance, a takeover or unrelated news. The result measures association only. Measure earnings surprises and realized investment returns separately.

The ranking shows the window, report, age, components and event check. `CONFOUNDED` and `UNKNOWN` selected names are flagged for review and remain in the raw ranking. Preserve the unfiltered result before testing any exclusion policy. Check repeated selections from the same accession and the influence of individual rebalances.

## Peer leadership and crowding

Supply at least 13 distinct issuers. Regress each stock's last 126 simple daily returns against SPY returns with an intercept. For each stock, take the 12 other stocks with the highest Pearson correlations of regression residuals, rounded to 12 decimal places. Break ties by ascending symbol. A near-constant market or degenerate residual vector invalidates the calculation. Pairwise comparison time grows quadratically with universe size.

Average three cross-sectional ranks of the following quantities.

1. The stock's trailing 126-session return.
2. The median 63-session return across its 12 peers.
3. Its own 63-session return minus that peer median.

The result shows the peer symbols and correlations. A positive relative gap describes leadership. A negative gap identifies a laggard, which can be studied as a separate reversal hypothesis. `crowded_pairs` reports every selected pair with residual correlation strictly above 0.45, even if the pair did not make one another's nearest 12. This warning does not remove a stock. Correlation is a proxy and provides no evidence of actual ownership. Compare with a no-peer momentum control using identical dates, stock count and costs.

## Market stress and recovery

Recompute the following state at each chosen close without using future prices or realized benchmark classifications.

- **Stress** applies if SPY is at least 8% below its highest close over 126 closes, fewer than 40% of the stocks have a positive 63-session return, or SPY's 21-session daily volatility is greater than 1.6 times its 126-session volatility. Average ranks of lower 126-session beta to SPY, lower 63-session daily volatility and higher 63-session return.
- **Recovery** takes precedence when stress is present and SPY has gained more than 4% over 10 sessions and is more than 6% above its lowest close over 63 closes. Average ranks of lower 126-session return, higher 10-session return and higher 5-session return.
- **Normal** applies otherwise. Rank by the stock's 126-session return.

Volatility uses sample standard deviation of simple daily returns without annualization. Beta uses the centered return cross-product divided by SPY's centered sum of squares. A stress rank needs positive market variation. The rules are long-only and cannot ensure protection in a selloff.

## Read and replay

Component ranks are ascending, one-based, tied at their average position and divided by the number of stocks. Higher composite scores rank first. Raw returns and composite scores have different units. Ties in the final ranking use ascending ticker. `ranking` retains all eligible scores. If fewer than `top_k` names qualify, the result is `UNRESOLVED` with an empty `basket`. Otherwise the first `top_k` symbols receive equal target weights. A missing price or invalid input rejects the request. Never replace a missing observation by deleting a future loser.

For a weekly or monthly paper test, choose the clock and stock count in advance, rank a fresh snapshot after the last session close of every interval and target equal weights on the next regular session at the earliest. Record drift, actual price availability, trading costs, initial entry, replacement failures and corporate events outside this helper. Test delayed buys. Use zero trading costs by default and test higher costs only on request. Retain each input hash, ranking and exclusion. Compare the same universe without the experimental component. Follow [quantitative research assurance](quant-research-assurance.md) for chronological evaluation and limits.

## Try a synthetic snapshot

The following example runs at the skill root in Python. It creates no files. The price jump is inside a two-session filing window. Both benchmarks are flat, so the score should be approximately 0.10.

```python
import sys
sys.path.insert(0, "scripts")
from research_calendar import archived_sessions
from stock_experiments import evaluate

dates = [r["date"] for r in archived_sessions("2023-01-01", "2024-12-31", "XNYS", None)][-253:]
report = dict(form="10-Q", accession="DEMO", filed_on="2024-12-27",
              accepted_at="2024-12-27T16:30:00-05:00",
              known_at="2024-12-27T21:45:00Z", concurrent_events=None)
stock = dict(symbol="ALFA", issuer_id="ALFA01",
             prices=[100] * 251 + [110, 110], filings=[report])
doc = dict(strategy="filing-reaction", as_of=dates[-1], sessions=dates,
           source="Synthetic prices and issuer record", top_k=1,
           benchmarks={"SPY": [100] * 253, "VUG": [100] * 253}, stocks=[stock])
print(evaluate(doc)["ranking"][0])
```

The decision date is supplied by the caller and can be hypothetical. This helper does not check the host clock. For a current decision, independently verify the latest completed regular session, the observation time and the input source. Label future scenarios as hypothetical.
