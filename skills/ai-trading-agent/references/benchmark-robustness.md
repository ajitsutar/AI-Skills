# Paired benchmarks and robustness checks

Use this offline diagnostic to ask how often an investment cleared the stronger of two total-return benchmarks by a specified number of percentage points. Keep the full trial population, including delayed executions, neighboring parameters, cost stresses and failed variants. A favorable result alone cannot establish that a strategy will work in a new market.

## Compare supplied indices

Run from the skill folder. Keep inputs and outputs private. The helper reads one JSON file and writes JSON to standard output. It needs no account access or remote service.

```sh
python -B scripts/benchmark_robustness.py levels REQUEST.json
```

The required keys are `as_of` (an offset-aware timestamp), `hurdles_pp` (one to twelve distinct positive numbers), `benchmarks` (exactly two series) and `trials` (one to 500 series). Each series includes an `id`, a three-letter uppercase `currency`, a `basis` and an ordered array of `marks`. Use distinct IDs across all series. All currencies and instants must match. Use `reinvested_total_return_index` for each benchmark and `net_total_return_index` for each trial. Trial levels must already reflect costs, distributions and the removal of external cash flows. Never substitute raw account values that include deposits or withdrawals.

A mark looks like `{"at":"2023-12-29T21:00:00Z","available_at":"2023-12-29T21:05:00Z","level":"102.25"}`. Include 13 to 721 consecutive XNYS month-end closing observations, including the opening mark. Include the actual close time even on shortened sessions. Use finite positive levels, allowing a zero only at the final mark. The helper verifies the exchange calendar via [the local calendar implementation](../scripts/trading_calendar.py). Outside the bundled historical coverage, the optional calendar packages are required. The observation may become available after the close but never before valuation or after `as_of`. All timestamps need a known UTC offset. Avoid a clock exactly at the closing bell if real sources are published later.

If a trial becomes unpriceable, use an explicit JSON `null` level at each affected mark. The timestamp of availability then records when the gap was known. Keep all unobservable subsequent holdings unresolved. A restarted experiment gets a different trial ID. A missing benchmark, duplicate observation, shortened series or inappropriate partial month fails validation.

### Fictional input

This Python example, run from the skill folder, prints a complete request. Save it as a private JSON file. In the last rolling year the portfolio loses 5%, yet clears the stronger benchmark by 10 percentage points.

```python
import json
import sys
sys.path.insert(0, "scripts")
from trading_calendar import sessions

days = sessions("2022-12-01", "2023-12-31")
grid = list({d["date"][:7]: d["close"] for d in days}.values())

def series(name, final, basis):
    marks = [dict(at=t, available_at=t, level=v) for t, v in zip(grid, [100] * 12 + [final])]
    return dict(id=name, currency="USD", basis=basis, marks=marks)

index = "reinvested_total_return_index"
print(json.dumps(dict(
    as_of="2024-01-02T20:00:00Z", hurdles_pp=[10, 20, 30],
    benchmarks=[series("A", 80, index), series("B", 85, index)],
    trials=[series("fictional", 95, "net_total_return_index")],
    remove_best_months=3)))
```

## Extend a registered comparison

```sh
python -B scripts/benchmark_robustness.py catalog REQUEST.json --registry PRIVATE_DIR
```

Start from the [catalog comparison request](strategy-catalog.md) with `as_of` and `runs`. Add `secondary_benchmark` (one benchmark series in the format above), `hurdles_pp` and optionally `remove_best_months`. This route invokes the original registered comparison and retains it under `catalog_comparison`. Its checks on actual retained artifacts, timing, accounting, allocations, common population and benchmark still apply. The second index is a supplied diagnostic outside the registered ranking. Retain its source and disclose when it was chosen.

The first and last funded marks must be XNYS month-end closes, with every intervening month-end close present. The registered grid may contain intervening marks. Only the monthly closes enter the new diagnostics. Use a cutoff on or after all result recording times. The helper reconstructs normalized levels from cumulative net time-weighted returns and benchmark returns. For a different holdout test or independent launches use the `levels` mode separately.

## Read the output

- Each window uses the portfolio's 12-month percentage return minus the larger of the two benchmark percentage returns for those same dates. Compare **percentage points** with each hurdle, including equality. Decimal comparisons allow a rounding tolerance of 1e-40 percentage points. The two benchmark returns follow input order. JSON decimal results are strings.
- `rolling` includes every overlapping twelve-month window. `calendar` includes only December-close to December-close windows. Both operate on a continuing investment. Opening and ending partial calendar years cannot score as full years. `up` and `down` require both benchmarks strictly positive or both strictly negative. All other combinations, including a zero return, are `mixed`.
- Compare `hits`, `profitable`, `profitable_hits`, and `ties` with the stronger benchmark. An unknown mark anywhere in a window makes the trial outcome unknown. `optimistic_hits` grants every such unknown a hit. The observed floor is `MISSED` if any known window fails, `MET` if every planned window is known and passes, otherwise `UNKNOWN`. Mean and worst leads use known windows only.
- `overlapping_down_clusters` merges falling periods with overlapping return intervals. `monthly_drawdowns` records separate high-water-mark declines through recovery or the sample end. Monthly sampling hides intramonth losses. These descriptive clusters and episodes cannot establish statistical independence.
- `full_horizon` provides cumulative percentage change and compound annual growth based on month count. For incomplete paths full-horizon returns, drawdowns and best-month diagnostics are unavailable. `remove_best_months` replaces the largest positive portfolio months with the higher benchmark return **for each affected month**. The default is three, zero disables it and the maximum is the number of months. It can increase returns when a benchmark did even better.
- Use `trial_count`, `complete_paths` and `distinct_complete_paths` to disclose the scale of a search. Equal normalized level histories count once for the distinct-path statistic. Neither a large trial count nor a count of different outcomes measures independent bets. No statistical significance is claimed.

## Optional controls in levels mode

For fresh annual starts, add an `annual_launches` array of independently replayed outcomes. A row has exactly `id` (matching a trial), `currency`, `start` and `end` (consecutive December month-end clocks), `available_at` and `net_return_pct`. Use 12.5 for a 12.5% gain and include new launch costs. Omitted full years count as unknown in `fresh_launches`. The checker cannot verify that holdings actually restarted.

Set `fit_through` to an exact grid timestamp with at least 12 months before it and 12 months following. It doubles as the information cutoff. The helper locks the highest-growth available trial through that mark, breaking ties in input order. Fit and later windows share a boundary valuation but no monthly return. Every benchmark fit mark must be known by that cutoff. A late or missing trial mark in training excludes that trial from selection. Later missing levels cannot disqualify a trial retroactively.

With `optimize_hindsight: true`, up to 200 fit-eligible paths, NumPy and SciPy, the helper also fits a hypothetical allocation. It uses nonnegative initial shares summing to one and lets each strategy drift without transfers. For a proposed common lead, the end value of every fit window must cover the starting value multiplied by the stronger benchmark's growth factor plus the proposed lead in decimal units. Bisection and linear feasibility approximate the largest such lead. It measures the replayed outcome with the fitted fractions held fixed into the later block. A missing positively weighted sleeve leaves the blend unpriced from then on. Numerical failure or missing dependencies make the request unavailable.

The hindsight allocation is an overfitting demonstration. Even clean separation by date cannot remove earlier design choices informed by the later data. Preserve the request bytes and the returned SHA-256, source histories, decision rules, universe, revisions and excluded attempts. A digest cannot authenticate inputs or certify search completeness. No mode produces trading authorization.
