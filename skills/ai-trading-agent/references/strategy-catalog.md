# Strategy catalog, coverage and test records

Use the catalog to identify a reusable rule and its exact version before assessing a requested universe. A value factor, the VQM composite that uses it, and an allocator applied to the resulting stocks answer different questions. The catalog identifies each as a component, signal, screen, portfolio, policy or benchmark. A dated private strategy may use several catalog entries. Retain that campaign's original identifier and evidence when mapping it. An alias in the catalog applies to a specific variant and version.

The [News-Driven Trading policy](news-driven.md) uses individual headline arrival times, price checks and a paper budget. To investigate the timing of a paper request, [compare headline rules](news-confirmation.md) separately using additional verified evidence. The three cross-sectional news sentiment signals remain available for ranking issuers on a different time scale.

## Choose a calculation

These independent methods use version `1.0.0`. Each guide includes a fictional input. For a ranking, report the decision date, the eligible population and any exclusions. For an allocation, reconcile the target weights and cash to the total portfolio.

| Question | Strategy ID | What to inspect |
|---|---|---|
| How much of each stock’s gain remains after adjusting for market sensitivity? | [`beta-adjusted-momentum`](stock-rankings.md) | Return interval, paired beta observations and dropped intervals |
| Which stocks led every reference over every requested period? | [`multi-benchmark-strength`](stock-rankings.md) | Smallest return advantage and the comparison that determined it |
| How much of a holding comes from each portfolio? | [`overlapping-sleeves`](portfolio-methods.md) | Contributions to each security, issuer totals and cash |
| Can a portfolio meet its minimum and maximum weights? | [`bounded-inverse-volatility`](monthly-portfolio-validation.md) | Feasibility, individual pre-fee targets and residual cash |

The beta calculation subtracts one estimated market contribution over the specified interval. For standardized daily forecast errors use `market-residual-momentum`. The strict benchmark screen compares cumulative returns. For a count of winning calendar months use `monthly-benchmark-wins`. If groups must exclude shared issuers during selection, use `factor-sleeves`. The overlap calculation starts with already selected holdings.

To run a method, copy the corresponding JSON example to a private file outside the skill directory. Use either stock screen as `ranking.json`. Run the matching command from the skill directory. The weights command requires NumPy and a new output path.

```sh
python -B scripts/stock_rankings.py ../ranking.json
python -B scripts/portfolio_methods.py ../sleeves.json
python -B scripts/monthly_experiment.py weights ../volatility.json --output ../targets.json
```

## Discover a definition

Run these commands from the skill directory. They use the local Python standard library.

```sh
python -B scripts/strategy_catalog.py list --current
python -B scripts/strategy_catalog.py list
python -B scripts/strategy_catalog.py show close-high-252 --version 1.0.0
python -B scripts/strategy_catalog.py verify
```

The [strategy definitions](../profiles/strategy-catalog-v1.json) record the hypothesis, rule, data contract, version, guide and applicable executable entry point. The guide and referenced profiles supply details such as lookback, skip, peers, ties, weights and trade cadence. A signal-only entry deliberately leaves portfolio construction to a registered test. `implemented` identifies bundled calculation logic. `specified` can describe a defined rule awaiting an implementation. `draft` identifies an economic hypothesis with unresolved choices. Only implemented variants can carry scored observations in this version of the helper. The search inventory and scoring status contain no performance ordering.

The price and annual-filing rankings, VQM and its component scores, expected-shortfall and analyst screens, technical trading baselines, six portfolio policies, equal weighting and disclosure followers appear separately. The insider breadth rule and the three news rules identify the exact observation used. Issuer disclosure, headline, excerpt and permissioned full text have different coverage and information content. Use `list --current` for one row per strategy ID, choosing the highest numeric version. Plain `list` includes every historical definition. For IDs with more than one version, always specify the version in a lookup. The original 1.0.0 drafts remain available for audit and cannot accept scores. Use 2.0.0 for the nine methods below.

| Guide | Strategy IDs | Output |
|---|---|---|
| [Company factors](company-factors.md) | `quality-value-blend`, `growth`, `gross-profitability` | A peer-relative blend or an individual accounting measure |
| [Market events](market-events.md) | `size`, `dividend-yield`, `earnings-surprise` | A dated stock ranking |
| [Risk allocation](risk-allocation.md) | `low-total-volatility`, `low-beta`, `minimum-variance` | A risk ranking or a constrained set of weights |

Run an example from the skill folder. Use the matching guide to change the inputs and parameters when switching IDs.

```sh
python -B scripts/strategy_catalog.py show growth --version 2.0.0
python -B scripts/company_factors.py examples/company-factors-fictional.json
python -B scripts/market_events.py examples/market-events-fictional.json
python -B scripts/risk_allocation.py examples/risk-allocation-fictional.json
```

Retain the input, result and exact definition identity. If assessing coverage, record the original members and their individual outcomes. A score is evidence of calculation only. A weight needs a separate execution and evaluation record. The workflow importer below is limited to the documented disclosure and news formats.

## Select a reusable method

Use [selection signals](selection-signals.md) for price paths and benchmark risk, [filing signals](filing-signals.md) for annual accounting data, and [rebalance dates](rebalance-dates.md) for calendar choices or conditions for changing a portfolio. Run the script named in the entry with one local JSON file. Use the selected ID in the strategy, signal or method field described by its guide. Evaluate each method separately. The historical-volatility calculation supplies a specific sample estimator. The low-beta rule prefers lower slopes, whereas the market-sensitivity screen prefers higher slopes. Keep the choice of direction explicit.

Use [stock rankings](stock-rankings.md) for liquidity screens, skipped returns, trend persistence, market sensitivity, rebound candidates and trailing winners. Pass the strategy ID as `strategy` to `scripts/stock_rankings.py`. Use [portfolio methods](portfolio-methods.md) for monthly benchmark wins, separate factor groups, market conditions or reserve eligibility. Pass the ID as `method` to `scripts/portfolio_methods.py`. In each case the script takes one local JSON file. The operation in the catalog identifies the evaluator and its selected method.

Start with the dated population and establish when every input was available. Record parameter choices and calendar conventions before comparing results. Evaluate one date at a time. To test a portfolio, preserve the full set of decisions, account for execution delays, gaps, costs and dividends, and reconcile the resulting path with the registered comparison. A ranking alone cannot establish a return.

When sharing a method, document the general rule, inputs, assumptions and synthetic tests. Keep private combinations, deployment settings, source lists, accounts and performance records out of published examples.

## Test a stock hypothesis and challenge the result

The experimental entries `filing-reaction`, `peer-leadership` and `market-regime` use [stock experiments](stock-experiments.md). An implemented ranking needs a separate test plan, actual price coverage and a cost convention before reporting performance. Check overlapping share classes or ranked replacements with [the allocation diagnostic](allocation-check.md). Use [the two-benchmark comparison](benchmark-robustness.md) for matched return hurdles and selection sensitivity. A supplemental benchmark does not change registered criteria.

## Assess the requested population on every cutoff

```sh
python -B scripts/strategy_catalog.py assess examples/strategy-catalog-coverage-fictional.json
```

The [fictional request](../examples/strategy-catalog-coverage-fictional.json) includes the broad dated roster, the prespecified upstream finalist filter and all three outcomes. One company has a score and a separately observed execution price, one eligible finalist lacks data, and one was outside the finalist set. Broad coverage is 1/3, known-eligible coverage is 1/2, and the result applies only to the preselected subset.

Supply every expected decision using offset-aware `decision_at`, unique `members`, and observations with `id`, `state` and `reason`. Use the complete declared roster even when a source fails. Missing observation rows default to `not_attempted`. An empty expected roster can represent a real empty universe. Retain the underlying membership evidence so that an incomplete roster cannot masquerade as the entire market.

| State | Meaning |
|---|---|
| `scored` | Eligible, with an observed score. Source-specific rules can define a genuine zero. |
| `executable` | Scored and the required execution observations exist. A modeled execution price and an actual fill have distinct provenance. |
| `unavailable` | Eligible, but a required input or calculation was unavailable. |
| `eligibility_unknown` | Eligibility could not be determined, for example due to an ambiguous identifier. |
| `not_attempted` | No assessment was attempted. |
| `rule_excluded` | Outside a rule declared before examining the result. Record the specific gate. |
| `preselected_out` | Outside the separately identified upstream filter. This requires `population=preselected_subset` and a versioned, hash-identified upstream selection. |

The output reports each date's expected population, attempted count, known eligible, unknown eligibility, ranked count and observed execution coverage. The two coverage fractions divide scored names by all members and by known eligible names. An undefined denominator is null. `COMPLETE` means complete scoring among eligible names on the declared scope. `PARTIAL` means that scores exist alongside missing scores or unresolved names/dates. `BLOCKED`, `UNASSESSED` and `NO_ELIGIBLE_MEMBERS` distinguish failed coverage, absent assessments and a dated set with no eligible members. These states do not authenticate a provider's completeness or verify scores, prices or fills. A fully scored finalist population retains `PRESELECTED_SUBSET_ONLY`.

Declare preselection data vintages with an ID, SHA-256 and availability timestamp. A vintage dated after a decision is explicitly flagged as retrospective for that date. For a forward test with changing membership, add `universe_policy` with `id`, `version` and the hash of the frozen selection policy. On each session supply `membership_evidence` with its `sha256` and `available_at`. Before membership is known, register empty member and observation lists with null membership evidence. The scheduling and selection policy pins stay fixed as evidence arrives. The dated membership digest and terminal coverage then identify the actual population. Archive membership evidence separately. A late membership vintage also marks the affected decision retrospective.

## Import an insider or news workflow's coverage

Use `import-workflow PLAN.json --result RESULT.json` with the output from [Form 4 research](insider-disclosures.md) or [universe news research](news-and-guidance.md). The plan contains `assessment` in the format above plus `sources`, an ordered list of objects with `sha256` and `scope`. Pin the actual output file bytes. For more than one result file, repeat `--result` in the same order. Supply the desired strategy ID/version, dates and all expected members in advance. Leave observations empty except for separately evidenced prespecified exclusions.

- For Form 4, scope takes the exact `universe_id` and `timing_basis` from the run. Thus a historical reported-filing-day reconstruction remains labeled as such. An observed zero can rank after a complete inventory. A missing XML row or a mapping conflict retains its gap.
- For news, scope takes the exact input plan's `input_sha256` and the returned `coverage_scope`. The importer retains the configured-source scope, per-issuer coverage notes, unavailable text or score, unknown membership and numerical neutral scores. A truncated or failed feed can coexist with a score from another source.
- The helper checks the result file hash and exact ID/version, compares the reported ranking with the coverage values, reconciles incoming members and dates to the declared roster, and emits `assessment_request` plus the derived `assessment`. Producer scores alone supply no execution observations. The imported request binds the result digest separately from the inputs that were known at preregistration.
- Retain the original raw-source bundle and run the originating replay as well. This conversion checks the retained output and its scope. It does not establish the authenticity or completeness of source material.

## Register a test and link an outcome

For a complete offline example, choose a new directory outside the skill and run the following from the skill directory. The example preregisters the three-name population, runs the actual headline scorer on a fictional feed, imports coverage, simulates a single purchase using explicitly fictional prices, records its result and links the completed trial. The last two commands repeat the positive import and link without altering the journal.

```sh
python -B examples/strategy-catalog-link-fictional.py ../fictional-catalog-run
python -B scripts/strategy_catalog.py import-workflow ../fictional-catalog-run/import-plan.json --result ../fictional-catalog-run/news-result.json
python -B scripts/strategy_catalog.py link-run ../fictional-catalog-run/link.json --registry ../fictional-catalog-run
```

1. Build a plan with the chosen exact version, upstream scope, eligibility, expected decisions, membership or dynamic policy, data vintage declarations and empty observations. Run `assess` to obtain the outcome-independent `registration_binding` and `universe_sha256`.
2. Register an [experiment attempt](experiment-registry.md) before calculating returns. Put the binding in `selection.catalog`. Set the attempt's `universe_sha256` and `data_vintages` to the assessed values in the same order. Add `selection.portfolio_contract` with explicit nonempty terms for `depth`, `weighting`, `rebalance`, `entry_exit`, `settlement`, `corporate_actions`, `evaluation_metric` and `validation_method`. The experiment contract already includes accounting, costs, cash, dividends, benchmark, validation window, embargo and trial purpose. Include policy IDs and pinned parameter choices in the relevant terms. A score-only observation is not a completed portfolio test.
3. Reassess the realized coverage on those cutoffs. Record the terminal numerical result in its own JSON with `catalog_assessment_sha256` equal to the final assessment hash, and use the journal's ordinary result command with the accounting and benchmark evidence. Retain failed and abandoned attempts. Bind actual streamed observations in their dated captures, separate from the preselection vintages.
4. Run `python -B scripts/strategy_catalog.py link-run LINK.json --registry PRIVATE_REGISTRY`. `LINK.json` contains `attempt_id` and `assessment` (the final **request**, not its summary). The command verifies the journal and retained artifact bytes, exact definition, implementation, universe, input vintages, and the completed result's coverage pin. It reports the registered window, timing assessment and result artifact references. It does not independently recalculate returns.

Include all signal cutoffs inside the registered evaluation window. For a first purchase at the next open, register the relevant decision close as the beginning of evaluation and identify the subsequent economic entry under the portfolio contract. Compare like populations, cutoffs, portfolio conventions, benchmark and windows before placing runs in a performance table. A finalist method can support a conditional comparison or a fully replayed two-stage strategy when the upstream history exists. Keep the selection and evaluation evidence for every attempted variant.

## Compare net performance on matched dates

Run the [fictional two-portfolio example](../examples/strategy-catalog-compare-fictional.py) from the skill directory. It creates a new private journal and writes the comparison request there. Repeat the report at any time with the second command.

```sh
python -B examples/strategy-catalog-compare-fictional.py ../fictional-comparison
python -B scripts/strategy_catalog.py compare-runs ../fictional-comparison/compare.json --registry ../fictional-comparison
```

Both portfolios start at 100, invest 50 in one share and keep their second slot in cash. Each receives one unit of dividend and incurs one unit of cost. The benchmark gains 4% on the first date and 6% cumulatively on the second. The first portfolio gains 6% and then finishes up 4%. The second gains 2% and finishes up 10%. One portfolio leads on each date, and neither leads on both. The prices and selections are invented. The example demonstrates the accounting and winner count.

For your own comparison:

1. Before examining outcomes, register each trial as above. Add `selection.performance_protocol` with `schema_version: 1`, `phase` (`test` or `forward_paper`), `currency`, the exact `benchmark` identifier used in the conventions, `slot_count` and an ordered UTC `expected_marks` grid from economic entry to the terminal mark. Specify the funded equal-slot rule, residual cash, clock, costs, dividends and settlement terms in the contract. Optional `cash_reserve_fraction` holds back a fixed fraction of NAV before dividing the invested capital into slots. Optional `quantity_step` rounds shares down to a declared increment and leaves the difference in cash. The registration CLI records fractional reserve and quantity-step inputs as exact decimal strings. When calling the Python API, pass a string for any exact fractional sizing operand. Keep every attempted variant in the registry.
2. Record the linked result and its two source artifacts. The portfolio artifact supplies the strategy ID/version, phase, currency, source and cost basis, dated NAV marks, interval gross P&L, costs, external flows and the allocations held. Each allocation identifies its decision, economic entry, cash, share quantities, opening and closing prices and per-share cash dividends. Use prices on a consistent share basis that excludes separately credited dividends. Keep an unchanged share quantity between decisions. Register a valuation boundary at each allocation change that the model can represent. The benchmark artifact supplies its identifier, currency, phase, reinvested total-return basis and level at every matching instant. The example writes both formats.
3. Give `compare-runs` a JSON object with an offset-aware `as_of` cutoff and `runs`, a list containing the `attempt_id` and final `assessment` request for each trial. One trial suffices to compare a challenger with its benchmark. The helper reads the registered artifact bytes, reconciles the holdings and unfilled cash slots to NAV, and uses the [performance checker](strategy-evaluation.md) to calculate returns. Read the coverage, registration timing and any reasons that prevent a comparison alongside the numerical results. The cutoff must be at or before the time the comparison runs and must include the availability time of the marks. Every completed result must be recorded after all of its supporting marks are available. A historical reconstruction can be journaled later. Forward-paper comparisons also require registration before evaluation starts and the completed journal entry by the cutoff.
4. Read `by_date[].benchmark_comparison` for the denominator and the IDs and counts ahead during each interval and cumulatively from entry. The checker reads monetary marks and benchmark levels as exact decimal inputs, whether supplied as JSON numbers or quoted decimals. Benchmark ties within the reported numerical tolerance are excluded from outperformers. Use `benchmark_persistence.ahead_at_every_close_to_date` for portfolios ahead of the benchmark at every reported close. The separate `interval_winners` and `cumulative_winners` identify leaders among the submitted portfolios, including when all trailed the benchmark. These are repeated observations of the same portfolios. A winning-date count cannot establish a probability of future outperformance.

Check the actual stock IDs screened out upstream on each decision date. Equal counts or a shared screen description can hide different populations. `INCOMPARABLE_RUNS:preselected_out` means the exclusions differ. Run the trials again on the same dated inputs. Exclusions made by the competing rules themselves can differ. An `UNASSESSED` or `BLOCKED` session stops comparison with `UNRANKABLE_CATALOG_SESSION`. Restore the missing evidence before comparing. A verified empty eligible set can leave slots in cash at a decision in an otherwise ranked trial. Check partial coverage separately before interpreting any lead.

The helper supports fully funded equal-slot portfolios with recorded holdings, including a new allocation at a registered grid boundary. Match the valuation grid, decision and entry times, population, dated membership, economic conventions, currency and benchmark levels across peer attempts. A separately verified, flow-adjusted incumbent NAV series can serve as the common total-return benchmark. Document its construction and use identical economic timestamps for all challengers. Other sizing policies require their own accounting evidence and replay. A journal can retain a historical reconstruction. To substantiate a signal or an actual fill, inspect the dated membership, raw lookback and corporate-action history, the strategy calculation, and the quote or broker receipt separately. A consistent NAV series alone cannot reveal a missing observation in an earlier lookback, prove how a top-ranked name was chosen, or authenticate the benchmark feed.

## Preserve a published version

The definition digest covers the expanded rule and data contract including the canonical JSON hashes of named profiles. The implementation digest uses the existing portable workbench identity across the package manifest, Python helpers and JSON resources. An unrelated package upgrade can therefore change the implementation digest. Replay an old trial with its retained package and manifest. The digest establishes software identity, while evidence of actual execution and predictive performance belongs to the trial.

Add a new variant or version when formulas, component/gate definitions, sources, weights or timing change. Retain earlier records in the catalog. For a release, run `python -B scripts/strategy_catalog.py check-history PRIOR-CATALOG.json` against the previous verified catalog to detect reassignment or removal of an existing definition/version. Run `verify` on the new package to check guides, implementation files and pinned profile semantics. The version-history check needs the independently retained prior input and cannot by itself detect every change in the behavior of executable code.
