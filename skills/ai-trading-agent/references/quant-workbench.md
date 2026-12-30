# Quant workbench input and replay contract

From the skill root, run `python -B scripts/research_preflight.py --require-workbench` with the same interpreter you intend to use. Expect `READY` and exit 0 for a verified package with working core imports. On `BLOCKED` (exit 2), read `checks.workbench.next_step`. The no-argument preflight inventories capabilities and can exit successfully with unavailable methods. Use the [first backtest](../README.md#run-a-first-backtest) to exercise a calculation.

Supply known UTC offsets with seconds for the contract cutoff and validation clocks. Preserve when each label and feature actually became available. The same time format applies to factor observations and forward-paper records. Dates alone can reveal contradictions but cannot establish exact decision or receipt times. Fold assignments describe a split plan. Verify that the data used for each completed evaluation was available at its cutoff. A successful import cannot validate a data source or an execution environment.

For a combined prepare, compute and report workflow with retained source bindings,
use [run and report](run-and-report.md). The lower-level interfaces below remain
available; the combined workflow uses the same numerical helpers and defaults.

New helpers are offline except the explicit SEC fetch subcommand. Use the pinned
requirements-tested.txt environment for comparison. They return calculations and
proposals, never orders. `examples/fictional-quant-campaign.json` exercises the
interfaces below; it is synthetic test data, not an investment result.

```text
python scripts/research_preflight.py
python scripts/quant_workbench.py operations
python scripts/quant_workbench.py prepare examples/fictional-quant-campaign.json --output ../runtime/quant.inputs.json
python scripts/quant_workbench.py run ../runtime/quant.inputs.json --output ../runtime/quant.bundle.json
python scripts/quant_workbench.py verify ../runtime/quant.bundle.json
python scripts/quant_workbench.py compare ../runtime/codex.bundle.json ../runtime/muse.bundle.json
```

Choose a runtime directory outside the installed skill, create that parent, and
use a new output filename. Never overwrite a frozen bundle or substitute synthetic
input for a real market request.

## Verifying an archived or regenerated bundle

The workbench and report projector use the same implementation fingerprint. It binds the complete shipped package manifest plus current Python helper sources and JSON resources under profiles, references and templates, by relative path and newline-normalized content. Package integrity and the external Python environment have separate checks. For an older fingerprint, verify with its archived release and compare a fresh run from the current release under the documented tolerances.

A historical vintage job compares an exact inner cutoff to the contract instant. For a date-only query, the latest permitted date is the calendar date in the contract's supplied offset. Publication-day ambiguity stays explicit. A dated forward scenario needs its own appropriately dated contract. HAC inference rejects identical sample returns at any level. Factor attribution reserves the literal column name `intercept` for the fitted intercept and its standard error.

Read the supplied generation and verification records before attributing the
delivered file to a producer. Record the bytes and path of each source receipt
you use. For a workbench bundle, check its embedded input, contract and result
against their canonical JSON digests. Compare any separately supplied frozen
input to the embedded document and the bundle's file bytes to the expected
SHA-256 from the relevant receipt. With the current skill environment, run

```text
python scripts/quant_bundle_evidence.py ARCHIVE.bundle.json --frozen-input INPUT.json --receipt-sha256 EXPECTED_FILE_SHA256
```

Supply only available options. The external input must represent the same
stage as the embedded document. If preparation changed the raw input, verify
the raw file against its own receipt and record the transformation to the
prepared input separately. Report the actual and recorded hashes and any
missing or mismatching evidence. The file hash covers exact bytes. The input,
contract and result hashes cover their respective decoded JSON values.

When provenance identifies a replacement, report both artifact identifiers.
For each generation or verification observation give its source receipt,
operation, reported version or implementation, target artifact digest and
observed outcome. Match the recorded target digest to the relevant bundle.
If a generation log omits that digest, identify the separate record that
connects it to the predecessor, or describe the link as unverified. An old
filename or successful command alone does not identify the replacement.
Record a predecessor whose bytes are unavailable as receipt-reported. Use the
replacement's own verification record and compare any shared input to its
declared digest. Conflicting evidence stays visible. When a single bundle is
supplied with no replacement history, report only the available observations.

Keep the native `quant_workbench.py verify` result with its actual environment.
It performs numerical replay under a matching implementation. For a requested
cross-version comparison, use `run` with the frozen input and a fresh output
path in the current environment. Compare job identities, dispositions and
decisions exactly and numerical outputs under the stated tolerances. Label
that result as a current-version comparison and preserve any historical
implementation mismatch and unresolved provenance in the delivered answer.

Compare stored and freshly generated workbench bundles with
`python scripts/quant_bundle_compare.py STORED.json CURRENT.json --absolute 1e-8 --relative 1e-7`.
Use the agreed tolerances and add `--stored-sha256` and `--current-sha256` when
you have independent file digests. The output identifies both files, their
canonical input, contract and result digests, implementation and environment.
Check `same_input` and `same_contract` before reporting a like-for-like comparison.
The comparison reads stored results. To establish that the current run occurred,
retain its actual run and verification receipts.

Review added and removed jobs, fields and array entries alongside comparisons of
common job IDs. Within a job, array positions retain their original meaning.
Boolean flags, reasons and decisions are compared exactly. Supply
`--exact-field NAME` for additional discrete numerical decisions or identifiers
in the agreed job schema. Numerical leaves use `math.isclose` with
`abs(a-b) <= max(absolute, relative * max(abs(a), abs(b)))`. Report the count
of nonzero deltas and the largest raw absolute difference, its job, JSON pointer
and both values, even when every numeric result meets tolerance. Changes in
structure, categorical outputs and exact decisions remain separate findings.
An empty set of common numbers has no maximum. A completed comparison can
contain material differences.

Label each quoted verifier output with the command, artifact digest, producer
version and source of the recorded stdout. Check the stdout file's own digest
against its receipt when one is supplied. Two commands can print identical
bytes. Attribute each observed stream using its command and target artifact
as well as its digest. A predecessor's stdout belongs in
the predecessor row even when the replacement was verified successfully by a
separate receipt. If the replacement's stdout is missing, attribute only the
outcome its own receipt records. Retain any current strict-verifier mismatch
and any successful verification of the freshly generated bundle as two further
observations. Apply the same labels in the final answer and its structured data.

## Auditing a quantitative operation

Trace each claim to the registered operation in `quant_workbench.py`, its routed function and the input fields that select the branch. For a boundary condition, run small inputs on each side and record the operation, parameters, status, returned values or rejection, and runtime. A missing dependency limits the affected probe. Identify any other claims based only on source inspection.

- **Observation and event times.** For `ops.cash_ladder`, `quant_workbench.run` bounds the opening snapshot’s `as_of` by the envelope cutoff. `investment_ops.cash_ladder` requires each scheduled event’s `available_at` to follow the opening snapshot. A future payment is a scenario input. Its projected balance and date are distinct from evidence that the payment settled. Check which timestamp a different operation actually validates.
- **Currency.** The cash ladder keeps separate balances and floors for each currency. In `risk.scenarios`, `multi_asset_risk.scenario_book` values a foreign equity using the supplied baseline FX rate and its shocked rate. Two shares at EUR 50 and USD 1.20 per EUR have USD 120 of initial value. A 10% fall in EUR with the share price fixed reduces that value to USD 108. This is modeled exposure using supplied rates. A futures position uses the price change times quantity, multiplier and shocked FX.
- **Option limits.** For `risk.option`, `multi_asset_risk.european_option` prices a call at expiry as `max(S − K, 0)`. With positive tenor and zero volatility, the call is `max(S exp(−qT) − K exp(−rT), 0)`; reverse the difference for a put. With S = K = 100, T = 1, q = 0 and r = 5%, the call is about 4.8771. At expiry it is zero. The helper returns null delta, gamma and vega in both branches.

## Envelope and operations

Input: `{schema_version:1, contract:{prompt,purpose,base_currency,horizon_id,as_of}, jobs:[...]}`.
Each job has a unique `id`, an allowlisted `operation` and named-argument `inputs`.
Dates require timezones. New numeric helpers take JSON numbers, decimal returns,
rates/weights/shocks and explicit currencies/frequencies. Existing financial
normalization retains its separate Decimal-string schema. Missing values are not
zero. Inputs cannot supply code, imports, shell commands or executable callbacks.

| Operation | Arguments |
|---|---|
| `validation.folds` | `samples:[{id,start,label_end,feature_available_at}],min_train,test_size,gap_seconds` |
| `validation.tail` | `returns,confidence` (defaults 0.975); empirical loss VaR/ES and drawdown |
| `validation.hac` | `returns,lags`; prespecified serial-correlation lag count |
| `validation.holm` | Complete `p_values:{trial:p},alpha`; familywise adjustment |
| `validation.sharpe` | Net excess `returns,trial_sharpes,effective_trials,iid_assumption_justified`; same unannualized frequency |
| `validation.bootstrap` | `returns,block_length,replications,seed`; seeded circular block interval |
| `validation.factors` | `observations:[{timestamp,excess_return,factors:{name:value}}],factor_names,lags` |
| `derivatives.calculate` | `document`; exact [derivatives contract](derivatives-toolkit.md), declared input availability and information cutoff; projected cashflow dates are not observed settlements |
| `paper.replay` | `document`; [paper event ledger](paper-exchange.md), supplied hypothetical fills and explicit currency/cutoff |
| `platform.assess` | `document`; [host evidence catalog](platform-readiness.md), evidence completeness only, never production certification |
| `timeseries.run` | `document`; [GBM, causal derivatives or fixed-pair OLS](time-series-toolkit.md), nested inputs.as_of must not exceed contract.as_of |
| `validation.promotion` | `evidence,criteria`; complete aligned net-excess trial returns and frozen/test chronology |
| `portfolio.construct` | `document` with allocation contract below |
| `risk.option` | `spot,strike,years,volatility,rate,dividend_yield,right,exercise_style`; European only |
| `risk.bond` | `cashflows:[{years,amount}],zero_rates,spread,callable`; fixed noncallable flows, continuous rates |
| `risk.scenarios` | `positions,scenarios,nav,base_currency`; explicit multipliers, FX and shocks for every position |
| `ops.cash_ladder` | `as_of,settled_balances,reservations,events,floors`; per currency, only confirmed credits |
| `ops.shortfall` | `side,intended_quantity,decision_price,arrival_price,terminal_price,fills,fees` |
| `ops.xirr` | `cashflows:[{at,amount}]`; investor contributions negative, distributions/terminal NAV positive |
| `ops.attribution` | `groups` with beginning portfolio/benchmark weights and returns, including cash |
| `data.sec_extract` | `payload,cik,information_cutoff,concepts:[{name,namespace,tag,unit}]` |
| `data.coverage` | Existing strict `normalization_input`; recomputes actual missing-field tasks |
| `data.normalize_flows` | `document` with explicit source bytes, observations and reviewed mappings; delegates to the installed normalizer; [contract](flow-normalization.md) |
| `backtest.portfolio` | `document` with aligned returns, causal decisions, costs, capacity and benchmark |
| `monitor.assess` | `as_of,observations_at,returns,periods_per_year,forecast_volatility,coverage,execution_cost_bps,reconciliation_difference,limits` |
| `planning.trade_costs`, `planning.cash_plan`, `planning.cash_projection` | Explicit cost units/transaction phase, cash event types/currencies/times, and declared interest assumptions in `document` |
| `planning.budget_sizing`, `planning.friction_context`, `planning.allocation_context` | Explicit sizing, quote/cost roles and portfolio context; [contract](portfolio-decision-calculations.md) |
| `planning.source_budget_sizing` | Whole retained fee/slippage source, currency and cost-object pointers, price rows and quantity scenarios; all supplied costs retained in primary/conditional results; [contract](portfolio-decision-calculations.md) |
| `planning.input_roles`, `planning.reference_comparison` | Supplied semantic roles, bounds and reference exposures without inferred preferences; [contract](planning-input-roles.md) |
| `planning.source_roles` | Whole supplied planning record and explicit source role; preserves unspecified loss basis; [contract](planning-input-roles.md) |
| `planning.dated_projection`, `planning.tax_sensitivity` | Dated flows, denominators and explicit tax assumptions; [contract](portfolio-projection.md) |
| `planning.source_projection`, `planning.source_alternatives` | Whole portfolio source, explicit date/mark/residual policies and scenario flows; preserves original intervening events and comparable post-flow weights; [projection](portfolio-projection.md), [alternatives](planning-comparison.md) |
| `planning.employer_diversification_baseline` | Whole hashed employer/account source; shared retention, net-vest sale and direct-plus-net sale references on one common date and valuation basis; unresolved primary account facts and separate source-price/denominator sensitivities; [contract](employer-reference.md) |
| `planning.alternative_comparison`, `planning.settlement_transfer_paths` | Supplied comparable criteria and date-level timing assumptions; [contract](planning-comparison.md) |
| `planning.settlement_transfer_sweep` | Supplied business-date calendar and transfer conventions; evaluates earlier sale paths without choosing a priority; [contract](planning-comparison.md) |
| `planning.recommendation_context` | Hashed original security rows, retained selection/allocation and explicit field bindings; exposes concentration, dollar-volume scale and fixed-exit risks; [contract](portfolio-decision-calculations.md) |
| `evidence.price_comparison` | `quote`, typed `references`, optional named `conditional_same_basis`; separate reference discount and quote-based appreciation with unknown metadata preserved; [contract](analyst-research.md) |
| `planning.allocate` | Explicit allocation policy; [contract](allocation-policy.md) |
| `planning.vest_reconciliation`, `planning.portfolio_reconciliation` | Grant/share/sale distinctions and declared equity versus identified assets in `document` |
| `planning.cash_reconciliation`, `planning.trade_history_costs`, `planning.session_pnl` | Explicit ledger/P&L basis and timing in `document`; no buying-power or missing-session inference |
| `financial.owner_cash_bridge`, `financial.acquisition_cash` | Explicit financial periods, tax/cash assumptions and cash-flow scope in `document` |
| `financial.reit_reconciliation` | Supplied issuer FFO/AFFO/CFO bridges and optional capex allocation in `document`; [contract](reit-reconciliation.md) |
| `financial.price_scenarios`, `financial.terminal_scenarios`, `financial.corporate_action_return` | Dated price scenarios, whole-year operating model, or split/dividend return contract in `document` |
| `financial.equity_cash_comparison` | Matched exact interval and capital derived after equity entry costs; counterfactual cash role, explicit cash conventions and separately bound terminal timing; [contract](equity-cash-comparison.md) |
| `planning.source_allocation_context` | Whole identity/fund/issuer source records merged before every selected gross-notional exposure; [source adapters](source-exposure.md); explicit denominator, no inferred selections |
| `backtest.dual_sma`, `backtest.dual_sma_variants`, `backtest.opening_range` | `bars,as_of` plus exact declared strategy parameters; variants retained, no algorithm substitution |
| `validation.forward_observations`, `validation.paper_study_forward` | `document`; paper-study adapter also takes `as_of`; declarations and evidence admissibility, not proven live observation |
| `analysis.covariance_comparison`, `analysis.hedge_scenarios`, `analysis.compare_claim` | Explicit matrices, expiry/linear hedge scenarios or typed comparison in `document` |

`ops.attribution` returns an arithmetic Brinson-Fachler decomposition. Its
`selection` component does not establish investment-selection skill or distinguish
market exposure from execution effects. If benchmark weights are absent, do not
promote portfolio weights into observed benchmark weights. An explicitly requested
equal-weight comparison is a conditional scenario: zero allocation/interaction is
then true by construction. Preserve unknown period, currency and benchmark identity;
a blended portfolio result needs compatible sleeve coverage and units.
Bind common currency or value units, matching start/end periods, disjoint sleeve
coverage and comparable valuation/flow conventions before aggregating endpoints
or constructing beginning-value portfolio weights. Missing basis leaves the
primary combined return and blended benchmark unknown. Do not present an
unqualified "Combined" result and then try to repair it with a later caveat.
`ops.attribution` records `aggregation_basis_assessed: false`, an unknown
`observed_combined_performance`, and conditional weighted arithmetic. If a
cross-sleeve scenario is explicitly useful, state its assumed common units,
period and non-overlap immediately beside every aggregate; it never resolves the
source's primary missing basis. Report per-sleeve fee bridges in supplied units
and preserve their benchmark differences as conditional arithmetic.

When endpoint values already include fees, add back only the disclosed fees for
an accounting bridge and do not deduct them again. A loss remaining after that
addback is an unexplained residual, not proven investment loss: spreads, slippage,
timing, market exposure and other costs may still be present. Causal execution or
policy attribution needs linked decisions, fills and the actual mandate. Use
`analysis.compare_claim` and `evidence.operand_compatibility` to preserve missing
comparison dimensions before interpreting benchmark excess.

See [alignment calculation contracts](alignment-calculations.md) for these nested
schemas and implemented limits. `financial.price_scenarios` supports arbitrary dated
holding periods from supplied terminal prices; the annual operating projection in
`financial.terminal_scenarios` deliberately requires a whole number of model years.
Neither interface invents forecasts. The example campaign illustrates operations,
including explicit non-computation examples; it is not a market recommendation
or an exhaustive capability test. Additional planning contracts and their tests
cover the input roles, dated projections and comparisons linked above.

Some arguments have documented defaults in their Python signature. To compare
models, run `operations` to inspect the actual allowlisted signatures and `prepare`
to materialize those defaults in a new input document before computing. Preparation
preserves explicit arguments, does not fill missing observations, and does not
choose portfolio constraints, forecasts or nested strategy settings for the user.
It reports missing required or unknown arguments instead of inventing them.
Each computed job records its resolved-input hash and any defaults applied at run
time. Compare these with the retained raw input, rather than reconstructing an
operation from a prose answer. Prepared inputs with the same contract produce the
same calculation request irrespective of the model that launches them.

Bundles record Python, platform and relevant installed dependency versions. Use
the pinned requirements for a controlled comparison and report remaining platform
differences. A failed optimizer, unsupported operation or missing dependency is an
observed outcome; do not replace it with a claimed successful model computation.
Code replay proves that calculation's reproducibility, not investment effectiveness.

For monthly historical selection and allocation studies, use
[monthly portfolio validation](monthly-portfolio-validation.md) before binding
`backtest.portfolio`. It also routes supplied historical revision records through
the implemented `data.asof_snapshot`; no operation named `data.pit_snapshot` is
provided. For source-bound publication and value-basis windows, use
`data.vintage_eligibility` and [its precision contract](vintage-eligibility.md).
For delisting-event inclusion use `data.terminal_return_coverage` and its
[coverage evidence contract](terminal-return-coverage.md); date coincidence is
not proof that the event is in a price/return series.
Neither operation authenticates historical source availability or
reconstructs missing historical AI decisions.

Use retained named helper facts for numeric conclusions they support, preserving
their units, denominator and horizon. Identify additional calculations and
inference separately and retain supporting calculation code or helper results.
For an optional JSON/Markdown table of retained results, use
[report facts](report-facts.md). The adapter names supported metrics and retains
source pointers, including rejected/nested statuses; it does not replay the job
or establish the validity of selected inputs or a surrounding narrative.

When optional `quant_controls` are chosen for an analytical evaluation, the report's
`quant_evidence` must also declare matching `strategy_setup` and `strategy_version`.
Its trial IDs must exactly match the report's `variants_tried` string list, and
its market `input_data_hashes` must be retained in the report's `input_hashes`
name-to-SHA-256 map. Test windows must match. This prevents unrelated quantitative
evidence from being attributed to a different strategy version; it does not authenticate the
underlying registry or source files by itself.

## Allocation

Document fields: `assets,covariance_ids,covariance,currency,horizon_id,covariance_horizon_id,risk_estimated_at,decision_at,objective,constraints,scenarios`.
Covariance, returns and costs refer to the actual same holding period; no implicit
annualization. The asset order must match covariance and every scenario vector.

Each asset: `id,issuer,groups,currency,instrument_model,eligible,previous_weight,min_weight,max_weight,one_way_cost,impact_coefficient,borrow_cost_per_period,max_trade_weight`.
Instrument model must be `cash_funded_linear`. Bounds allow exit; ineligible names
are forced to zero. A negative bound needs `borrow_available` and `borrow_evidence`.
Capacity is a fraction of NAV derived from actual volume/participation and time.

Constraints: `net_target,gross_cap,gross_turnover_cap,cash_floor,collateral_reserve,risk_aversion,issuer_gross_cap,group_gross_caps`.
Gross turnover is sum of absolute risky-weight changes, not half-turnover. Optional
`volatility_cap` and `tracking_volatility_cap` use the covariance horizon; tracking
also needs asset `benchmark_weight`. Scenarios: `{name,returns,max_loss_fraction}`.
All costs and weights use initial NAV as their denominator. Entry transaction cost
is `sum(one_way_cost * abs(weight - previous_weight) + impact_coefficient *
abs(weight - previous_weight)**1.5)`. Holding-period borrow expense is
`sum(borrow_cost_per_period * max(-weight, 0))`, including existing shorts without
turnover. Both costs enter both supported objectives, every net scenario P&L and
every scenario loss constraint. Borrow is a supplied fixed period rate on the
target short exposure, not a path-dependent daily accrual or recall model.

`entry_transaction_cost_fraction` and `holding_period_borrow_cost_fraction`
separate the components; `estimated_cost_fraction` is their total.
`modeled_return` retains the gross forecast for `robust_return`;
`modeled_net_return` subtracts both costs. Both forecasts are null for
`minimum_risk`, which does not invent an expected return. `scenario_pnl_fraction`
is the weighted scenario return minus both costs.

`cash_after_entry_cost` deducts entry transaction costs. The retained
`cash_after_modeled_cost` field is an alias for this entry cash, and
`free_cash_after_collateral_reserve` deducts collateral from entry cash.
`cash_after_period_borrow_reserve` additionally reserves period borrow;
`free_cash_after_collateral_and_borrow_reserve` deducts collateral and period
borrow. The cash floor must hold both at entry and after that borrow reserve;
the two slacks are `cash_floor` and `cash_floor_after_borrow_reserve`.
Reserving a period fee does not mean it settles at entry. These modeled cash
amounts assume no other holding-period cash flows or cash yield and do not
establish actual settled broker cash. Declared collateral is not a broker margin model.

`minimum_risk` needs no forecast. `robust_return` additionally needs asset
`expected_return,return_uncertainty` and calibration with matching horizon/currency,
holding-period total-return units, frozen/test dates, retained evidence and all
trials. Calibration is a declaration to verify, not engine-proven alpha. The solver
audits actual weights and returns infeasibility rather than relaxing constraints.
Continuous weights still need lot, settlement, tax and broker feasibility checks.

For allocation risk attribution, retain the native `risk_contributions` metric
names, units and denominator, or use its `risk_contribution_summary`. See
[risk contribution units](risk-diagnostics.md#numerically-robust-constrained-allocation)
for signed variance components, Euler volatility components and normalized
variance shares. They are different quantities; total-portfolio attribution is
not tracking-risk attribution. Authored output remains separate from the native
report's calculation and replay evidence.

Cash events may declare `reservation_release` only against a matching debit,
up to that debit and the remaining opening reservation in the same currency.
This consumes an existing hold without charging it twice. Retain order-to-hold
evidence; aggregate currency checks do not prove the reservation belongs to that
order. Omitted releases conservatively keep the hold. Do not count cancelled
orders as spendable until the broker confirms cash is available.

## Backtest, monitoring and primary data

The period simulator requires beginning decisions known before the return interval,
aligned total returns, cash/benchmark returns, tradability, one-way costs, impact,
trade-value capacity and universe/corporate-action evidence. It charges costs before
returns and does not model settlement-funded reinvestment or intraday queue fills.
Its `validated_for_live` remains false. Use strategy_lab for its supported event
simulations and paper-test actual order mechanics separately.

Monitor thresholds are fixed before observing the result. Match the realized-return
window/frequency to forecast volatility. A clear supplementary monitor cannot
authorize an order; a breach cannot silently retune models or raise limits.

SEC acquisition: `python scripts/primary_financial_data.py fetch --cik VERIFIED_CIK --user-agent "CONFIGURED_IDENTITY_AND_CONTACT" --output NEW_DOWNLOAD_DIRECTORY`.
Supply the user's configured SEC contact identity and a verified CIK. Create only
the output parent. Denial/rate limit stops the request; do not rotate identities.
Extract with `python scripts/primary_financial_data.py extract INPUT_JSON`.
Retain original filings for context/accuracy/custom metric review before using
financial_normalize; API values alone cannot clear filing eligibility.

## Cross-model acceptance

Verify both original bundles and their hashes before comparison. Numeric tolerance
is absolute 1e-8 and relative 1e-7; strings, statuses, job order, keys and rejection
decisions must match exactly. Different inputs fail the calculation test. Record
environment differences; pins and code hashes are part of reproducibility.
Linear-algebra failures are recorded per job as `CALCULATION_FAILED` with no
numerical result or fallback; other independent jobs may finish. Invalid inputs
remain `REJECTED_INPUT`. Neither status may be counted as a successful calculation.
Compare the model's routing/explanation separately against a prespecified rubric.
An expected input rejection demonstrates a guard, not a successful investment.
Cross-model consistency, independent source acquisition and strategy performance
are three different validation claims.

## Strategy trial evidence

Use `validation.promotion` for the aligned trial return series. Its
`evidence_scope` reports which observations enter the test, their actual and
declared dates and the source of the selected implementation. For a supplied
implementation, use the selected trial's optional `strategy_implementation`
descriptor with `strategy_id`, `execution_rule`, `known_at`, `implementation_sha256`
and `source_evidence` containing `source_text` and its UTF-8 SHA-256. Preserve
the trial family's `strategy_version` when supplied. A matching source digest
establishes byte identity. Separate run evidence is needed to show that code
generated the returns. The enclosing CLI implementation digest identifies the
analysis helper. If only test returns were supplied, state explicitly which
development, validation and forward observations are missing from the request.
A pre-start freeze and a declaration about test use leave selection history
unverified. Include any separately retained stage or provenance evidence in
the final assessment and identify what it independently verifies.

The legacy `validation.promotion` operation name describes an evidence assessment,
not live activation. All workbench findings are advisory and impose no execution
gates, price-drift thresholds or additional approvals.

## Read the source of a registered operation

For a source-level review, run `python -B scripts/workbench_source.py OPERATION` for each operation being characterized. Read the returned implementation and trace any delegated functions before attributing formulas, temporal safeguards, currency assumptions or model limitations. Cite module, callable, source location and digest. The static reader works without importing optional numerical libraries and reports when it cannot resolve a dynamic mapping. For provenance claims, distinguish a registry entry, its local wrapper, the numerical kernel it calls, and the data license. For example, a local factor regression can dispatch to NumPy least squares and a local PCA can call NumPy SVD. Trace the relevant callable in the implementation before claiming that a library is the only external implementation. Inventory, importability and actual execution establish different things. Separately exercise any attainable runtime branches and retain the actual commands and dependency errors. Treat source inspection and observed execution as separate findings.
