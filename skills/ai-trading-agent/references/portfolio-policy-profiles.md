# Optional portfolio management policies

Use any one of these versioned research profiles for a portfolio and holding period supplied by the caller. They operate on the current holdings after the opening fills. Record the actual starting shares, residual cash, session calendar, end date, all benchmark roles, cost basis and selected profile before the first decision. Each profile is opt-in. Every live action also follows the existing task policy and broker capabilities.

| Profile | Decision |
|---|---|
| [Cost-aware rotation](../profiles/cost-aware-rotation-v1.json) | At the final close of each exchange week, consider incumbents ranked below ten against unheld issuers in their original family's top five. Estimate the challenger’s advantage from its 21-session total return minus the incumbent’s, multiplied by the fraction of 21 sessions remaining, capped at one. Require this momentum-based estimate to exceed twice the supplied per-side trading cost plus one percentage point of uncertainty. Make at most one switch, choosing the largest qualifying spread. Symbol order breaks exact ties. This estimate has no claimed predictive calibration. |
| [Event-driven trading](../profiles/event-driven-trading-v1.json) | Each close, process newly available issuer filings showing diluted EPS at least 20% lower than the comparable prior-year period. Scale the change by the absolute prior EPS. Process qualifying held symbols in ascending order. Allocate their proceeds to the first unheld same-family top-20 issuer with a newly available positive change of at least 20% that day. Otherwise reserve the actual net sale proceeds for that slot. A later qualifying positive filing in its family can refill it. A missing or zero prior EPS supplies no signal. This profile’s reproducible event is a reported financial result. An analyst revision, news story or guidance change would require a separately specified and tested event definition. |
| [Volatility-targeted exposure](../profiles/volatility-targeted-exposure-v1.json) | Weekly, calculate realized volatility of the current invested sleeve using its normalized current weights and 21 aligned daily total returns, annualized by the square root of 252. Target 15% annual volatility with 0–100% equity. Trade when the resulting total exposure differs by at least five percentage points. Keep relative stock weights. A fully cash book needs a separate opening instruction. |
| [Relative-strength sector rotation](../profiles/relative-strength-sector-rotation-v1.json) | Weekly, rank at least four consistently classified sector or industry baskets separately on trailing 21- and 63-session compounded total returns. A holding in the bottom half on both windows can move to an unheld same-family top-20 issuer in a group in the top quarter on both. Make one switch with the best challenger family rank, then incumbent and challenger symbols as tie-breaks. Declare the classification, effective dates and how group returns are calculated. |
| [Risk-budgeted sizing](../profiles/risk-budgeted-sizing-v1.json) | Weekly, estimate covariance over 63 aligned daily total returns and shrink off-diagonal terms halfway toward zero. Solve the equal-risk-contribution allocation, then cap each stock at 25% of NAV. Redistribute excess proportionately among uncapped names. Unallocatable excess stays in cash. Caps can prevent exact risk parity. Trade if the largest absolute position change reaches two percentage points. |
| [Benchmark-aware active](../profiles/benchmark-aware-active-v1.json) | Weekly, construct the caller’s benchmark blend from one or more positive weights summing to one. Over 63 sessions, tilt the existing holdings toward positive correlation with this blend, subject to a 25% cap on each tilt weight. Test 0%, 25%, 50%, 75% and 100% of the move from current weights to tilted weights. Choose the smallest blend among ties at the lowest sample tracking error. Require a reduction exceeding 0.50 percentage points in annualized tracking error and a position change of at least two percentage points. This rule seeks benchmark alignment and carries no forecast of positive excess return. |

## Compute a decision

Run `python scripts/portfolio_policy_profiles.py PROFILE_ID SNAPSHOT.json`. The result has a target equity weight by symbol and a reason. Omitted exposure stays in cash. Identical incoming and outgoing weights mean retain the shares. The tool neither transmits orders nor changes a task’s mode.

Common inputs are `as_of` (completed regular session, ISO date), `remaining` (number of future executable regular sessions in the chosen window), `weekly` (whether this close is the last session in the exchange week), and `holdings` (positive symbol weights against total NAV, including cash in the denominator). Supply eligibility, universe, horizon and operational constraints on the task. The portfolio may contain any number of eligible stocks.

Supply the following inputs for the applicable profile:

* `ranks` maps each family to its ordered list of eligible symbols, `families` maps incumbents to their entry family, and `issuers` provides stable identifiers for held and replacement symbols. Use one common decision cutoff for all ranks. Unknown ranks or identities cannot establish a qualifying switch.
* `returns` maps each stock or benchmark ID to a date-aligned series of consecutive daily total returns, oldest first, measured through the decision close. Exclude stale marks, non-executable synthetic prices, or mismatched calendars. Missing or short histories leave affected decisions unevaluated.
* `bps` is the caller’s per-side trading-cost estimate in basis points. Set it to zero for new studies unless the user explicitly requests trading costs. A zero commission schedule can coexist with spreads, slippage or regulatory fees. Separate frictionless results from modeled or realized costs in the report.
* `events` maps each symbol to a dated filing record with `kind` equal to `comparable_reported_diluted_eps_yoy`, `id`, `available_on`, `direction` (+1 or −1) and `change` (signed YoY fraction). Bind records to actual publication evidence, comparable accounting basis and fiscal period. Process each record once on its first eligible session, using the first complete eligible session after publication if intraday availability is uncertain. Resolve contradictions and duplicate filings before using a signal. An unconfirmed event leaves the holding eligible for review.
* For the event profile, `vacancies` maps unique sold-slot IDs to `family` and `weight` (that slot’s available net proceeds divided by decision NAV). Allocate funded vacancies in ascending slot order before processing new negative holdings. The result maps new symbols to original holdings in `replacements`, fresh cash exits to families in `cash_exits`, and later buys to funded slot IDs in `vacancy_fills`. Reconcile actual fills and commissions before updating slot balances.
* `sectors` maps each issuer’s symbol to its then-current group. `sector_momentum` maps group names to `{"r21":0.02,"r63":0.04}` fractions. Both compounded returns must be finite and at least −100% for a basket to count toward the four-group minimum. Report incomplete or unresolved classifications. Avoid reconstructing a historical group with its present-day membership.
* `benchmarks` for the tracking-error profile maps the caller’s reference IDs to their explicit blend weights, e.g. `{"broad":0.7,"growth":0.3}`. The same IDs must appear in `returns`. Identify what each series actually tracks and its income convention.

For a close-known target, determine sale shares and buy cash budgets from the decision-close NAV and marks. Model sales no earlier than the next tradable open. When sales fund purchases, use actual net proceeds and permitted buying power at the following tradable open, scaling budgets proportionately when needed. Freeze competing signals while those orders remain unresolved. A mixed sale and purchase needs at least two future sessions. At the final mark report account value and the agreed liquidation-cost convention. External orders and mandatory corporate actions are attributed separately. Match execution assumptions in comparisons and record actual fills in a live task.

## Compare or choose profiles

A quant can choose one profile for an explicitly stated horizon and adjust only on a prospective, documented rule. Record the decision date, selected policy, benchmark assumptions, risk limits, market evidence and reason before returns in that window are known. The host can autonomously execute a selected policy under its existing authorization. A future change to the chosen profile starts a dated decision record. Use a single policy at a time unless the ordering, conflicts, costs and fallback of a combination were explicitly defined and tested. Standalone results give no measured return for an untested combination.

Keep a buy-and-hold paper comparator with identical opening fills. Use `python scripts/matched_policy_returns.py INPUT.json` to score the regime and benchmark hurdle the caller supplied. The comparison format accepts any named benchmark series and any number of candidates. Different cost settings or horizons receive their own input. A window's starting-book ID identifies its separately retained opening record. Examples below use fictional decimal returns.

```json
{
  "objective": {
    "regime": "broad", "comparators": ["broad", "growth"],
    "up": "beat_all", "down": "profit", "flat": "profit"
  },
  "windows": [{
    "start": "2024-04-01", "end": "2024-04-05", "starting_book_id": "example",
    "benchmarks": {"broad": "0.008", "growth": "0.011"},
    "strategies": {"hold": "0.010", "cost-aware-rotation": "0.012"}
  }]
}
```

`profit` requires strictly positive net return. `beat_all` requires strictly exceeding every supplied comparator’s total return. Classify regimes using the unrounded return of the designated reference. Report sample size, win count, paired disagreements with holding, profit and loss severity, turnover, costs and unavailable data. The eventual sign of the reference return is available for evaluation only.
