# Portfolio research methods

Use one method at a time. Run the command at the skill root with a private JSON file.

```sh
python -B scripts/portfolio_methods.py INPUT.json
```

Each method evaluates the evidence supplied for a single decision. It does not retrieve data, choose a trading schedule, simulate fills, manage positions or authorize orders. For a historical comparison, rebuild each dated universe and retain each input, exclusion list and result. Test funding delays and missing execution prices separately. Use zero trading costs unless the user explicitly requests a cost assumption or sensitivity.

## Input conventions

- Supply exactly `method`, `source`, `as_of` and the fields listed for that method. Set `source` to a nonempty label identifying the retained evidence. Use a regular XNYS session date in YYYY-MM-DD format for `as_of`.
- When a method needs `sessions`, supply every regular XNYS session in chronological order from the first observation through `as_of`, at most 3,000 entries within 5,000 calendar days. Dates are checked against the bundled [historical calendar](portable-research-replay.md) or the host's exchange calendar outside bundled coverage. The method does not check the host clock. A supplied future scenario is hypothetical.
- A price series is an array of positive, split- and dividend-adjusted closes in one currency aligned to `sessions`. For benchmarks, provide a `benchmarks` object mapping distinct benchmark identifiers to their series. Independently confirm actual release times, especially when a benchmark publishes after the close. Never use later revisions in a simulation of what was known then.
- `stocks` is a nonempty array. Each row requires a unique `symbol`, a stable `issuer_id` and the listed method fields. Use uppercase identifiers of 1 to 80 characters for symbols, issuers, sectors and benchmark keys. Begin with a letter or digit. Letters, digits, dots, underscores, colons and hyphens are allowed. Resolve renames, share classes, sector classification and eligibility as of the decision. A readable input label cannot verify these facts.
- Use JSON numbers, positive integer counts unless otherwise specified, and decimal fractions for losses, thresholds, weights and returns. Numeric inputs accept at most 36 decimal digits and absolute exponent at most 36, with magnitude at most 10¹⁸. The CLI compares decimal values using exact fractions. Displayed weights, ratios and returns are approximations.
- A valid request returns `RESEARCH_ONLY` or `UNRESOLVED`. The CLI includes the request SHA-256. A malformed request returns `UNAVAILABLE` with a nonzero exit. Check status before consuming output. All results have `execution_authorized` set to false. The CLI rejects duplicate keys, nonfinite literals, symbolic links and requests over 16 MiB.

## Monthly benchmark wins

Choose `monthly-benchmark-wins`. Supply `sessions` ending at the last XNYS close of the month, exactly two series in `benchmarks`, and `stocks` with `sector` and `prices`. Set all controls explicitly.

| Field | Meaning |
|---|---|
| `months` | Number of consecutive calendar months to evaluate, up to 150. Include one additional month end as the starting level. |
| `min_wins` | Minimum count from zero through `months`. A win requires strictly beating both benchmarks in the same month. |
| `tie_months` | Trailing complete months for the compounded return tiebreak, at most `months`. |
| `mean_sessions` | At least two closes, including the last. Require a final close strictly above this simple moving average. |
| `slots` | Number of equal target weights, up to 10,000. |
| `sector_cap` | Maximum selected issuers per sector, no greater than `slots`. |

Read the `ranking` in descending order of wins, then descending compounded return, then alphabetical symbol. The audit includes filtered rows. Select qualifying names in that order, skipping already selected issuers and full sectors. Each selected name receives one slot. The `cash_weight` reports the unfilled fraction.

The following fictional example generates an input and evaluates it in memory from the skill root.

```python
import sys
sys.path.insert(0, "scripts")
from portfolio_methods import evaluate
from research_calendar import archived_sessions

days = [r["date"] for r in archived_sessions("2023-12-29", "2024-02-29", "XNYS", None)]
n = len(days)
report = evaluate(dict(
    method="monthly-benchmark-wins", source="Fictional paths", as_of=days[-1],
    sessions=days, months=2, min_wins=1, tie_months=1, mean_sessions=5,
    slots=3, sector_cap=1,
    benchmarks={"REF_A": [100] * n, "REF_B": [80] * n},
    stocks=[dict(symbol="ALFA", issuer_id="ONE", sector="BLUE", prices=list(range(50, 50+n)))]
))
print(report["ranking"], report["cash_weight"])
```

The sole candidate wins both months. Two slots remain in cash.

## Factor sleeves

Choose `factor-sleeves`. Supply `groups` and `stocks` with comparable numeric `quality` and `value` scores for each security. Supply both groups exactly once, in priority order, with 1 to 10,000 slots each. For each group rank by descending score, then alphabetical symbol. Skip issuers already taken within either group. Reserve one equal weight per slot across all groups, leaving unfilled slots in cash. The method selects from supplied scores. Independently review factor definitions, filing availability, universe exclusions and data quality before calling it.

```json
{
  "method": "factor-sleeves",
  "as_of": "2024-02-29",
  "source": "Fictional scores",
  "groups": [{"factor":"value","slots":1},{"factor":"quality","slots":2}],
  "stocks": [
    {"symbol":"ALFA","issuer_id":"ONE","quality":9,"value":8},
    {"symbol":"BRAVO","issuer_id":"TWO","quality":6,"value":2}
  ]
}
```

Value takes ALFA. Quality skips ALFA, takes BRAVO and leaves one slot unfilled.

## Overlapping sleeves

Choose `overlapping-sleeves` to combine independent long-only targets for the same decision date. A security may appear in several sleeves. Sum its contributions and check the resulting issuer exposure before applying any portfolio limits.

- Supply a positive integer `total_units` for the portfolio budget and a nonempty `sleeves` array. Each sleeve requires a unique `sleeve_id`, the same `as_of` as the portfolio, and positive `units` in the portfolio's budget scale. The method rejects an excess over the total. Unassigned budget remains cash.
- Within each sleeve, supply `positions` and explicit `cash_units`, including zero when fully invested. Use **relative units** for position and cash amounts on a scale of your choice within that sleeve. Use integer units up to 10¹⁸ per input. Position units must be positive, and cash units may be zero or positive. An empty positions list requires positive cash units. Never omit missing holdings and normalize the remainder.
- For each position supply `symbol`, `security_id`, `issuer_id` and `units`. Use the uppercase identifier format above. Each symbol maps to one security and each security maps to one symbol and issuer for this date. Include each security once per sleeve. Distinct share classes retain separate security targets and contribute to a common issuer total.

For each sleeve, `relative_units` is the sum of its position units and cash units. Multiply each inner amount by `(sleeve units / total_units) / relative_units`. The resulting contributions are fractions of the entire portfolio. The calculation checks exact conservation before rounding for display. Reconstruct any contribution from the reported integer inputs.

Save this fictional request as `INPUT.json` and run the command above.

```json
{
  "method": "overlapping-sleeves",
  "as_of": "2024-02-29",
  "source": "Fictional target sheets",
  "total_units": 100,
  "sleeves": [
    {
      "sleeve_id": "RED", "as_of": "2024-02-29", "units": 60, "cash_units": 1,
      "positions": [
        {"symbol":"ALFA","security_id":"A1","issuer_id":"ONE","units":2},
        {"symbol":"BRAVO","security_id":"B1","issuer_id":"TWO","units":1}
      ]
    },
    {
      "sleeve_id": "BLUE", "as_of": "2024-02-29", "units": 30, "cash_units": 0,
      "positions": [
        {"symbol":"ALFA","security_id":"A1","issuer_id":"ONE","units":1},
        {"symbol":"ALFA.B","security_id":"A2","issuer_id":"ONE","units":2}
      ]
    }
  ]
}
```

In `targets`, ALFA receives 30% from RED and 10% from BLUE. ALFA.B receives 20%, bringing ONE to 60% in `issuer_weights`. BRAVO receives 15%. RED contributes 15% cash and the unassigned budget contributes another 10%, so `cash_weight` is 25%.

Confirm all targets, identifiers, price bases and underlying signals were available at the same decision time. Matching session dates alone cannot establish that. This snapshot does not resolve changing identifiers, apply position caps, rebalance between dates or account for drift. Check the combined target separately before simulation.

## Benchmark state

Choose `benchmark-state`. Supply `sessions`, one to 50 `benchmarks` and the following controls. The output reports individual comparisons for each series. No particular combination or portfolio action is implied.

- `mean_sessions` and `peak_sessions` count trailing closes, each at least two. Both include the latest close. `above_mean` uses a strict comparison. `mean_distance` is the latest close divided by the mean, minus one.
- `loss_fraction` must be strictly between zero and one. `loss_from_peak` is the positive magnitude of the decline from the highest close, zero at the high. `loss_trigger` includes equality.
- `short_returns` and `long_returns` count trailing simple daily returns. Require at least two in the short window and strictly more in the long window. Include the extra starting close. `volatility_trigger` tests whether the ratio of short to long sample standard deviations reaches or exceeds the positive `volatility_multiple`. Zero long volatility makes the ratio and trigger unknown, reported as `null`.

```json
{
  "method": "benchmark-state",
  "as_of": "2024-02-29",
  "source": "Fictional benchmark",
  "sessions": ["2024-02-26","2024-02-27","2024-02-28","2024-02-29"],
  "benchmarks": {"REF_A":[100,101,100,80]},
  "mean_sessions": 3, "peak_sessions": 2,
  "short_returns": 2, "long_returns": 3,
  "loss_fraction": 0.2, "volatility_multiple": 2
}
```

The last close is below the three-close average and exactly 20% below the two-close peak. The loss flag is true.

## Anchored exclusions

Choose `anchor-exclusions`. Supply `anchor_date` matching the first session, `sessions`, `retain_fraction` strictly between zero and one, and `stocks` in the original ranking order with a `prices` array per stock. Each issuer must appear only once. Include every original candidate on every replay, including unused names. Carry the original anchor and full path until a separately specified reranking.

```json
{
  "method": "anchor-exclusions",
  "as_of": "2024-02-29",
  "source": "Fictional reserve list",
  "anchor_date": "2024-02-27",
  "sessions": ["2024-02-27","2024-02-28","2024-02-29"],
  "retain_fraction": 0.9,
  "stocks": [
    {"symbol":"ALFA","issuer_id":"ONE","prices":[10,8,11]},
    {"symbol":"BRAVO","issuer_id":"TWO","prices":[20,18,21]},
    {"symbol":"CHARLIE","issuer_id":"THREE","prices":[25,null,26]}
  ]
}
```

A close strictly below the first close times `retain_fraction` excludes that issuer from **this list** for the supplied path, even after recovery. The helper audits every path for its first breach and first gap. A known breach suffices to exclude a name even when other observations are missing. A `null` anywhere on the first otherwise surviving path blocks selection. An unresolved later candidate remains visible in the audit. Here BRAVO survives because equality does not exclude it.

The result is `UNRESOLVED` if the list is exhausted or necessary evidence is missing. A breach on this list does not imply an issuer-wide ban or a realized exit price. Check any held position's missing prices independently, even if a new candidate can be identified. Supply already resolved targets to [the allocation check](allocation-check.md) to examine cross-list exposure.
