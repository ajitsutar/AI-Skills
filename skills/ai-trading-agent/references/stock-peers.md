# Share growth and matched stocks

Use this offline review when a stock's reported share count has risen, when comparing the risks of rebounds, or when testing whether an existing score distinguished large winners from similar losses. A warning invites an investigation. It never triggers a sale, imposes an exclusion or changes portfolio weights.

## Try it without market access

From the installed skill folder, run the fictional [worked example](../examples/stock-peers.json).

```sh
python -B scripts/stock_peers.py examples/stock-peers.json
```

ALFA has 110 basic weighted-average shares against 100 a year earlier. It triggers the 10% warning. BETA and GAMMA are its nearest eligible peers. GAMMA uses diluted figures because the basic pair is missing. DELTA has no eligible filing and no close control. It stays unknown. The example deliberately gives ALFA a fivefold outcome. A warning can coexist with a gain.

Removing the entire `evaluation` field produces the same advisory rows without using future returns. For one company, keep one observation and supply `null` for market and score if unavailable. The warning still works without peers. The assistant prepares these inputs from permitted evidence and returns the findings directly.

## Prepare a dated observation

Start with [filing documents](filing-documents.md) and [historical evidence](research-history.md). For a security screen, choose the universe and the as-of rule first. Keep failed, delisted and unpriced names in the coverage record. Resolve identifiers as of each decision. Use one common share class per issuer and one observation per issuer per decision day. Do not merge different issuers that reused a ticker. Keep the original filing, retrieval record, market source, universe, signal code and score snapshot in the private research record.

Use the exact example keys. The command accepts a strict JSON object with integer `schema_version` 1, nonempty `observations` and optional `evaluation`. It prints JSON to standard output. Dates are YYYY-MM-DD. Supply finite JSON numbers, with returns, growth and volatility expressed as decimal fractions. The absolute magnitude of a nonzero number must be between 1e−30 and 1e30 inclusive. The command rejects decimal tokens that would change value when converted to a Python float and back to its shortest decimal form. Preserve original precision when preparing JSON. A caller passing previously rounded numbers to the Python function cannot recover the original digits. Use null for unavailable fields where allowed. Zero price, zero volatility, zero trading value and nonpositive share counts are invalid. Never invent a small positive substitute.

| Observation field | Meaning |
|---|---|
| `issuer_id`, `as_of` | Stable uppercase printable ASCII issuer key and decision close date. |
| `filings` | List of comparable reports for that issuer. Use an empty list when identity or evidence is unavailable. Select the same duration, share class and reporting basis within the series. |
| `market` | Null or a record of `price` in USD at the close, `median_dollars` over 21 sessions, positive daily return `volatility`, three-calendar-month simple total `return_3m`, and largest one-day natural log total return `max_daily_log_return` over those three months. Use a consistent trailing volatility definition, calendar, currency and adjustment policy across the sample. Keep all five keys even if individual fields are null. |
| `score` | Frozen numeric signal, higher is better. Use null when unavailable. The score is never fitted by this tool. |

### Compare like filing periods

Each filing has one `accession`, its public `filed_on` date, `start` and `end`, `prior_start` and `prior_end`, `basic`, `diluted` and a boolean `verified`. Repeated observations of the same issuer and accession must agree. Supply **weighted-average common shares used for EPS** in actual shares. Both numbers in each pair must come from the same filing, ordered **[current, prior year]**. Use null for a missing pair or member. Never compare basic with diluted, mix quarters and year-to-date values, or substitute period-end shares, public float, dollar amounts or EPS.

Check the original statement, period labels, unit multiplier, split adjustments, amended filings and issuer mapping. Set `verified` true only after checking these against the dated source. The [SEC financial statement data sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) can help locate values. Resolve conflicts against the rendered filing before relying on a warning. The helper validates supplied fields. It cannot authenticate a filing, verify completeness or discover an omitted restatement.

- Allow one full intervening calendar day between filing and signal. The report end must be on or before filing. Choose the latest eligible period end and then its latest filing date. A tie between accessions gives `UNKNOWN`. Later filings cannot fill earlier gaps.
- An end more than 300 calendar days old, unverified evidence, incomplete pairs or incomparable periods give `UNKNOWN`. Corresponding starts and ends must be 350–380 days apart and duration differences at most seven days. Do not fall back to a superseded comparison when the latest is unusable.
- Prefer a complete basic pair. Use a complete diluted pair only if needed. Growth equals current divided by prior, minus one. At or above 0.10 report `WARNING`. Otherwise report `BELOW_THRESHOLD`. At a tenfold or larger difference in either direction, `scale_caution` also requests a second check. A confirmed extreme stays visible. If unresolved, mark the evidence unverified before comparing stocks.

Show growth, basis, counts, dates, accession, source check and gaps. The warning uses the exact supplied count ratio. Displayed growth is approximate, so use the counts to check a borderline result. Rising weighted averages can reflect financing, compensation, acquisitions or the effect of share changes in earlier periods. Investigate the cause and distinguish potential dilution from confirmed issuance. Missing evidence and a below-threshold result have different meanings.

## Who is comparable?

For each warning and, separately, each unknown, compare at most three below-threshold stocks on the same date. Require the same adverse price pattern flag. It is true when the three-month return is at most −30% and at least one day's log return reaches ln(1.10). Supply full-precision returns. A price jump and a log return use different units.

1. Require price and trading dollars each within a factor of four, volatility within a factor of two, and absolute differences in three-month return and maximum daily log return at most 0.15 each.
2. For each ratio use the absolute log ratio divided by the log of its limit. Divide each absolute return difference by 0.15. Compute the Euclidean distance across these five terms at 80-digit decimal precision. Round to 12 decimal places using nearest-even before reporting and sorting, then break ties by ascending issuer ID. This precision rule applies only to distances after eligibility checks. Controls can serve multiple subjects.
3. Show the selected names, distances and input values. Explain any missing fields or lack of close controls. Missing market data never suppresses a valid share warning. Use a separately restricted universe to compare only a given sector or setup. The helper does not enforce sector, size or a five-day rebound.

## Evaluate a historical hypothesis

Keep future results separate. Freeze the observations first. Supply `evaluation.as_of` and `evaluation.outcomes`. Each result references one observation by `issuer_id` and `as_of`, with `entry` strictly after the decision, `exit` on or after entry and no later than evaluation, and `gross` equal to ending wealth divided by initial wealth. All results for one signal day must use the same entry and exit dates. Check actual sessions, pricing, corporate actions, horizons and costs upstream. For a three-month test use the next regular open and the scheduled three-month close, including distributions. A gross multiple of 5 means +400%, 0.5 means −50% and zero represents a confirmed total loss. Use null or omit an outcome when unresolved.

**Share warning comparison.** Report total and measurable counts by group, unmatched subjects, incomplete matches and control reuse. Only subjects with a known outcome and all original peer outcomes enter paired rates. Each subject receives equal weight and its peers share that weight equally. The difference is the subject rate minus the peer rate. A missing peer never gets replaced using hindsight. In the example one of ALFA's two peers lost half, so its peer rate is 50% while ALFA’s is 0%.

**Score comparison.** Separately compare each fivefold finisher with all same-date losses (gross below 1), then with losses of at least half. Require both scores and positive price, trading dollars and volatility. Match prices and volatility within a factor of two and trading dollars within four. These comparisons do not use the share groups, adverse flag or three-peer cap. Ties receive half credit. Average comparisons within each winning start, starts within each winning issuer, then issuers equally. Unmatched winners have null ranks and stay visible. ALFA beats GAMMA and ties BETA, scoring 75% against losses and 50% against severe losses. This measures ordering ability. It does not estimate a stock's probability of winning.

For a before-the-jump test, restrict **both** sides using a predeclared rule, for example no daily gain above 25% in 21 sessions and neither five-session nor 21-session net gain above 25%. Include unmatched cases and compare other start dates. Report missing outcomes and dependence from overlapping windows, reused issuers and common shocks. Treat small samples and searches over many rules as exploratory. Check new data and execution feasibility before drawing portfolio conclusions. Use zero trading costs unless requested and label any uncertainty about actual execution. Use [strategy evaluation](strategy-evaluation.md) for portfolio tests.

The input digests cover canonical JSON content, including list order. They do not certify timing or data quality. This workflow needs only the bundled Python helpers and the standard library. It neither fetches prices nor changes an account.
