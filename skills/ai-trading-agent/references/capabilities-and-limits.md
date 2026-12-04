# Quantitative capabilities and limits

Use this guide to scope a research request and identify missing data or models.
It describes the current implementation, not a release review or test report.
Research findings are advisory; native host and broker tools own execution.

| Workflow | Available methods | Inputs or capabilities that remain external |
|---|---|---|
| Reproducible research | VQM profiles, universe and issuer mapping, frozen inputs, hashes, replay and comparison | Source coverage, comparable acquisition cutoffs and economic interpretation |
| Financial evidence | SEC acquisition/extraction, normalization, bank/REIT adapters and correction overlays | Filing interpretation, sector supplements, missing facts and historical vintages |
| Risk and construction | GARCH families, covariance analysis, constrained continuous allocation, tail loss and scenarios | Calibration, horizon-appropriate inputs, comprehensive integer/tax-lot and margin optimization |
| Strategy evaluation | Chronological folds, purging, HAC, block bootstrap, Holm, Sharpe diagnostics and factor attribution | Complete trial records, untouched outcomes and sufficient forward evidence |
| Simulation and costs | Portfolio and completed-bar simulations, capacity assumptions and execution-shortfall analysis | Tick/order-book replay, queue priority and empirical impact/borrow calibration |
| News and analysts | Configured feeds, deterministic text triage, guidance comparison and observed-cohort arithmetic | Exhaustive publisher access, calibrated sentiment alpha and independently measured analyst skill |
| Portfolio accounting | Cash ladders, TWR, XIRR, attribution, tax-lot suggestions and potential wash-sale flags | Audited NAV, comprehensive taxes, complete multi-account records and fund administration |
| Order handoff | Preserve requested market, dollar or fractional intent; explain observed outcomes | Native authentication, supported order schemas, actual execution and order-state handling |

The [offline run/report helpers](run-and-report.md) connect explicit quant inputs,
separate analyst cohorts and advisory handoff comparisons to retained artifacts.
They reduce manual copying, but do not infer the correct source/operation from an
arbitrary prompt or verify every claim in a model's answer. Source acquisition,
extraction, custom-strategy identity and economic interpretation remain distinct
work that cannot be declared complete from matching helper output alone.

## Historical data and strategy evidence

For a historical study, define security identifiers, membership intervals, delistings,
corporate actions, financial vintages, publication availability, retrieval times and
data-use rights. Today's constituents and restated fundamentals do not establish a
point-in-time historical database. Quantify missing coverage rather than backdating
current downloads or silently using survivors only.

Freeze the universe, signals, horizon, rebalance/exit rules, cost model, benchmarks,
variants and assessment criteria before examining evaluation outcomes. Compare
simple baselines under the same assumptions and include failed variants. Account
for serial dependence, overlapping labels, multiple testing and missed or partial
fills. See [research methods](research-methods.md), [strategy evaluation](strategy-evaluation.md)
and [quant methods](quant-research.md).

Keep three claims separate: a method is implemented, its investment effectiveness
is supported by empirical evidence, and its external data/infrastructure is available.
Software tests or model agreement establish neither alpha nor future returns.
The package has no calibrated Strong Buy classifier or demonstrated universal alpha.

## External scope

### Evidence from the current deployment

For a deployment assessment, cite the inventory entry and implementation file for each sampled capability. Inspect the corresponding shipped test to identify its actual runner and imports. Many modules use Python's standard-library `unittest`. From the skill root, a reproducible check of the cash-planning capability is `python -B -m unittest discover -s tests -p test_trade_cash_schedule.py -v`. Select a test that exercises the capability being assessed. Keep private test scratch outside the installed skill.

Record the command, interpreter, module, number of tests run, failures, skips and exit code. A zero-test discovery leaves the capability unverified. Report a missing dependency only when the selected module actually requires it. If this host cannot execute commands, report which files were inspected and retain any independently supplied test receipt with its originating host and version. Limit a sampled success to the exercised path. Investment outcomes, deployment reliability and external provider rights each require their own observations.

Public news polling is not an exchange-quality low-latency feed. Accessible headlines
are not complete reports. Record missing sources and measured timing rather than
claiming all-source access or guaranteed event-to-order latency.

The allocator is not a comprehensive multi-period tax optimizer. Supported option,
bond, futures and FX scenarios do not imply full exotic-option, counterparty/XVA,
credit-default or broker-margin engines. Match the implemented method and supplied
inputs to the instrument; explain unsupported cases without inventing calculations.

Independent host services provide authentication, custody, order submission,
reconciliation, monitoring and recovery. The skill does not create an always-on
execution service or impose ticket, spread, volatility or funding gates. The
task's own persistent policy separately governs paper, approval or autonomous
host behavior. Every new task defaults to paper, with no global policy. The policy
must match the actual current task identity; only an explicit user request changes
that task's mode, leaving other tasks unchanged.
See [host integration](host-execution-integration.md).

## Event-driven research software

The [institutional event pilot](institutional-research.md) now implements an
explicit protocol, source-bound brief, portfolio/cost context, immutable local
journal and descriptive usefulness/return review. [Market sources](market-sources.md)
and [flow diagnostics](market-flow.md) keep availability, coverage and positioning
measures separate. The bundled end-to-end example is synthetic. HF01–HF10 real
acceptance remains unestablished: elapsed prospective observations, actual data
rights, another host and deployment evidence cannot be supplied by software tests.

### Assess a deployment from local and external evidence

Run `python -B scripts/research_preflight.py --assess-deployment` from the installed skill. The ordinary preflight inventories a research calculation, paper event replay and the native handoff formatter. The assessment command also exercises one named fictional test for each. Cite each capability's guide, implementation, test, observed count and result, including skips and failures. Identify which interpreter and dependencies were actually available. Explain the handoff result in terms of the payload preserved and the boundary where the host would take over. The paper replay uses supplied fills.

When original evidence is available, append `--acceptance INPUT.json --evidence-root DIRECTORY`.
The [local adoption workflow](buyer-qualification.md#replay-a-local-adoption-review) checks the installed package identity and reports each supplied component. A data/rights source mismatch invalidates both corresponding rows. A missing counterpart leaves the source-rights link unestablished. Review the retained assessment's scope, cutoff and missing components before relying on a result.

For the actual deployment, report the source entitlement and permitted uses, universe and historical coverage, and the host/account assets, tools, order schema, permissions and observable outcomes. Identify who owns data operations, native integration, monitoring, reconciliation and incident recovery. Where a deployment-specific record or named owner is unavailable, identify the evidence that would resolve the gap. Treat suggested roles as unconfirmed. Evaluate investment effectiveness separately using independent dated or prospective after-cost outcomes and a benchmark.
