# Example prompts: learning, investing, trading and quantitative research

<!-- Generated from references/example-prompts.json with scripts/release_docs.py. -->

427 examples across 60 workflows, from first-time investing to quantitative research.

Start any prompt with **Use the ai-trading-agent skill.** Replace
bracketed inputs with your own data. Choose a section below; you do not need to
read or run the entire catalog. Examples describe requests you can make, not
additional investment rules or permission to trade.

Research and paper calculations are broader than live execution support.
Research and risk diagnostics are advisory. User-requested execution belongs
to native host/broker tools. Some advanced examples produce a research plan or a gap
assessment because the required data, model or validated adapter is absent.
Read the linked workflow for each section and the [README](README.md) for scope.

## Choose a workflow

| Workflow | Audience | Examples |
|---|---|---:|
| [Discover and test disclosure-driven strategies](#discover-and-test-disclosure-driven-strategies) | Equity and portfolio researchers | 5 |
| [Compare stock-selection strategies](#compare-stock-selection-strategies) | Equity researchers | 1 |
| [Compare temporary replacements](#compare-temporary-replacements) | Investors planning a temporary rotation or a tax-loss harvest | 2 |
| [Keep readable and structured research consistent](#keep-readable-and-structured-research-consistent) | Researchers delivering reproducible supplied-source analysis | 4 |
| [Research from a retained original-source corpus](#research-from-a-retained-original-source-corpus) | Analysts reviewing supplied disclosures and analyst notes | 3 |
| [Event-driven institutional paper research](#event-driven-institutional-paper-research) | Research analysts, portfolio managers and reviewers | 13 |
| [Public flow, positions and squeeze evidence](#public-flow-positions-and-squeeze-evidence) | Event-driven researchers and day traders | 12 |
| [Research quality and reproducible releases](#research-quality-and-reproducible-releases) | Quantitative researchers and maintainers | 19 |
| [Per-task policy modes and autonomous workflows](#per-task-policy-modes-and-autonomous-workflows) | Users of Muse or another permitted execution host | 13 |
| [Getting started and learning](#getting-started-and-learning) | Beginner | 10 |
| [Research mandates and stock universes](#research-mandates-and-stock-universes) | Beginner to advanced | 7 |
| [Stock discovery and reproducible ranking](#stock-discovery-and-reproducible-ranking) | Intermediate to quant | 9 |
| [Business analysis, valuation and value traps](#business-analysis-valuation-and-value-traps) | Intermediate to expert | 8 |
| [Holding periods, catalysts and event risk](#holding-periods-catalysts-and-event-risk) | Intermediate | 6 |
| [News, sentiment and between-quarter guidance](#news-sentiment-and-between-quarter-guidance) | Intermediate to quant | 11 |
| [Analyst reports, consensus and financial information](#analyst-reports-consensus-and-financial-information) | Intermediate to expert | 10 |
| [Social hypotheses, ownership and disclosure context](#social-hypotheses-ownership-and-disclosure-context) | Intermediate | 5 |
| [Portfolio planning and investor decisions](#portfolio-planning-and-investor-decisions) | Beginner to expert | 8 |
| [Fractional shares and recurring contributions](#fractional-shares-and-recurring-contributions) | Beginner to quant; execution depends on verified broker support | 6 |
| [Quantitative portfolio construction](#quantitative-portfolio-construction) | Quant | 9 |
| [Volatility forecasting and portfolio risk](#volatility-forecasting-and-portfolio-risk) | Advanced to quant | 8 |
| [Market-data quality and financial normalization](#market-data-quality-and-financial-normalization) | Advanced to quant | 13 |
| [Statistical research and model validation](#statistical-research-and-model-validation) | Quant | 11 |
| [Backtesting and paper-validation design](#backtesting-and-paper-validation-design) | Advanced to quant | 8 |
| [Multi-asset research, pricing and hedging](#multi-asset-research-pricing-and-hedging) | Advanced to quant; research scope | 9 |
| [Cash, settlement and funding](#cash-settlement-and-funding) | Intermediate to quant | 6 |
| [Performance accounting, execution costs and attribution](#performance-accounting-execution-costs-and-attribution) | Intermediate to quant | 8 |
| [Day trading and supervised paper sessions](#day-trading-and-supervised-paper-sessions) | Intermediate to expert | 9 |
| [Recommendations and requested market handoffs](#recommendations-and-requested-market-handoffs) | All levels; actual broker support and user authorization required | 9 |
| [Host integration and observed outcomes](#host-integration-and-observed-outcomes) | Expert; broker and authorization dependent | 10 |
| [Saved research and incremental refresh](#saved-research-and-incremental-refresh) | All levels | 9 |
| [Cross-model reproducibility and audits](#cross-model-reproducibility-and-audits) | Advanced to quant | 7 |
| [Institutional research workflows and capability development](#institutional-research-workflows-and-capability-development) | Expert to quant | 7 |
| [Traceable report facts](#traceable-report-facts) | Investors, research authors and quantitative reviewers | 3 |
| [Bound inputs and computed reports](#bound-inputs-and-computed-reports) | Research authors, traders and quantitative reviewers | 7 |
| [Request fidelity and accounting alignment](#request-fidelity-and-accounting-alignment) | Investors, portfolio analysts and quantitative reviewers | 19 |
| [Source-bound calculations and evidence meaning](#source-bound-calculations-and-evidence-meaning) | Investor to quant | 10 |
| [Reproducible technical indicators and charts](#reproducible-technical-indicators-and-charts) | Intermediate to quant | 5 |
| [Accounting quality and explicit valuation models](#accounting-quality-and-explicit-valuation-models) | Intermediate to expert | 6 |
| [Evidence-bound sentiment scores and validation](#evidence-bound-sentiment-scores-and-validation) | Intermediate to quant | 5 |
| [Fundamental factors and statistical structure](#fundamental-factors-and-statistical-structure) | Quant | 4 |
| [Explicit multi-asset valuation and settlement research](#explicit-multi-asset-valuation-and-settlement-research) | Quant | 5 |
| [Multi-asset paper accounting and platform evidence](#multi-asset-paper-accounting-and-platform-evidence) | Quant | 5 |
| [Explicit time-series scenarios and diagnostics](#explicit-time-series-scenarios-and-diagnostics) | Quant | 3 |
| [Portable quant methods without a backend](#portable-quant-methods-without-a-backend) | Quantitative researcher | 12 |
| [Checked calculations and model comparisons](#checked-calculations-and-model-comparisons) | Intermediate to advanced | 6 |
| [Compressed historical data and staged portfolio experiments](#compressed-historical-data-and-staged-portfolio-experiments) | Research users and quantitative analysts | 7 |
| [Historical identity and coverage recovery](#historical-identity-and-coverage-recovery) | Research users and quantitative analysts | 2 |
| [Public portfolio following](#public-portfolio-following) | Investors comparing public disclosures and follower strategies | 6 |
| [Source study and withdrawal evidence](#source-study-and-withdrawal-evidence) | Researchers working from supplied offline data | 4 |
| [Check research claims against retained evidence](#check-research-claims-against-retained-evidence) | Researchers working with supplied source records and declared models | 9 |
| [Original-source REIT research and final reports](#original-source-reit-research-and-final-reports) | Researchers reviewing supplied REIT disclosures | 3 |
| [Delivered-answer review and buyer qualification](#delivered-answer-review-and-buyer-qualification) | Research leads, analysts and teams evaluating a deployment | 5 |
| [Exact-source information coverage](#exact-source-information-coverage) | Researchers mapping supplied evidence to original requested topics | 1 |
| [Metric-specific analyst revision delivery](#metric-specific-analyst-revision-delivery) | Researchers comparing original analyst events and target histories | 2 |
| [Source-bound insider and institution disclosure delivery](#source-bound-insider-and-institution-disclosure-delivery) | Researchers reviewing supplied transaction rows and institutional snapshots | 2 |
| [Ordinary research with review and correction](#ordinary-research-with-review-and-correction) | Investors and researchers asking complete questions without managing internal tools | 5 |
| [Research updates, options evidence and host setup](#research-updates-options-evidence-and-host-setup) | Researchers refreshing earlier work or assessing event evidence on their chosen host | 6 |
| [Screen and mark a paper equity portfolio](#screen-and-mark-a-paper-equity-portfolio) | Researchers using free sources and retained observations | 4 |
| [Replay a local fund research workflow](#replay-a-local-fund-research-workflow) | Research and deployment reviewers | 6 |

## Discover and test disclosure-driven strategies

**Audience:** Equity and portfolio researchers. Guides: [strategy catalog](references/strategy-catalog.md), [insider disclosures](references/insider-disclosures.md), [news universe](references/news-universe.md), [portfolio event watch](references/portfolio-event-watch.md).

### 1. Audit the coverage behind a strategy comparison

> Show the exact strategy definitions and record their coverage at each decision. Compare the full universe denominator with the prespecified eligible and finalist populations before linking the separate test results.

### 2. Find which portfolios stayed ahead

> Use the registered accounting and benchmark evidence to compare net returns on matching dates. Report how many portfolios beat the benchmark on each date, which stayed ahead and how unfilled slots, costs or gaps affected the comparison.

### 3. Replay insider buying breadth

> Use my dated universe and the retained Form 4 population to rank net buying by officers and directors. Explain unknown files, amendments, and zero qualifying activity for each class.

### 4. Compare issuer news across publishers and wires

> Capture the selected public feeds once, distinguish headlines from permitted article text and identify duplicate releases. Replay issuer sentiment and show which sources were unavailable at the cutoff.

### 5. Independently review managed holdings

> At this review's cutoff, check each held stock for reported earnings and guidance, attributed analyst upgrades or downgrades, and material breaking news. Open the retained source evidence before viewing the skill recommendation. Record my independent BUY, HOLD or SELL with citations and confidence, compare both views, and explain what the sleeve's existing mandate allows.


## Compare stock-selection strategies

**Audience:** Equity researchers. Guides: [equity challengers](references/equity-challengers.md), [filing challengers](references/filing-challengers.md).

### 6. Compare six independent equity rankings

> Use the supplied decision-date constituents, corporate-action history and annual filings to compare closing-high proximity, residual momentum, residual volatility, reversal, asset growth and accruals against my incumbent. Show missing names, matched net returns, sector concentration and turnover across multiple market periods.


## Compare temporary replacements

**Audience:** Investors planning a temporary rotation or a tax-loss harvest. Guides: [temporary replacements](references/temporary-replacements.md).

### 7. Replace several sales with one holding

> I plan to sell two holdings at a loss and reinvest both lots of proceeds in one stock until I buy them back. Compare candidates against the combined exposure, show how the unknown proceeds split affects the choice, and identify the account activity needed to check for wash sales.

### 8. Reconcile two replacement picks

> Two analysts suggested different temporary replacements. Recover their scopes, dates and objectives, rerun the comparison on matching inputs, and show whether the difference survives a change in lookback.


## Keep readable and structured research consistent

**Audience:** Researchers delivering reproducible supplied-source analysis. Guides: [final report](references/final-report.md), [issuer evidence](references/issuer-evidence.md).

### 9. Export one canonical analytical response

> Compose supported supplied-source research with STRUCTURED_RESEARCH_ONLY, then export and verify the canonical response. Deliver both generated artifacts unchanged. Keep diagnostic ratios separate from reported EPS, retain unknowns and source bindings, and identify requested work that the supported sections cannot cover.

### 10. Review preparation before finalizing research

> Prepare the supplied terminal research and inspect its retained execution results before finalizing the hash-pinned preparation. Resolve feasible input-mapping errors in a new preparation while preserving failed attempts. Declare supported assumptions explicitly rather than inventing missing source facts. Keep valid negative returns and unknown findings distinct from execution failures; do not overwrite an existing first answer.

### 11. Compare funding with original scope retained

> Bind the supplied issuer record and derive the funding comparison from retained source amounts and compatible dimensions. Distinguish equality from shortfall, a point-to-point share change from an annual rate, and a leverage diagnostic from contractual covenant compliance. Keep business context and monitoring hypotheses separate from proven valuation conditions.

### 12. Retain conditional thesis reviews and rolling plans

> Build a proposed research plan from the supplied issuer and event evidence. Separate conditions for reviewing the thesis from conditional invalidation criteria, identify source-bound thresholds versus analyst assumptions, and keep the review cadence distinct from the available event-calendar horizon. Retain unknowns and do not adopt a live schedule or execution policy.


## Research from a retained original-source corpus

**Audience:** Analysts reviewing supplied disclosures and analyst notes. Guides: [supplied research](references/supplied-research.md), [analyst sources](references/analyst-sources.md), [reit reconciliation](references/reit-reconciliation.md).

### 13. Derive analyst cohorts from originals

> Use the complete supplied original-source manifest and its fixed hash to derive supported analyst target records at [CUTOFF]. Keep latest observed targets separate from the requested comparable horizon cohort, retain newer unresolved revisions and unsupported sources, and generate and replay the source-bound report. Do not manufacture publication, observation, price-basis or horizon metadata.

### 14. Reconcile REIT measures without assumed basis

> Reconcile [ORIGINAL REIT RECORDS] using a separately pinned source corpus. Bind each amount and supported accounting dimensions to its own original record. Report conditional arithmetic and missing holder, period or unit dimensions together, and verify the generated report from retained originals before using it.

### 15. Distinguish a return diagnostic from a valuation thesis

> Run the supplied terminal scenarios and inspect the generated objective-specific report. Keep after-cost capital preservation, modeled return, economic feasibility and DCF discount closure separate. Explain any derived alternative probes with their held assumptions; do not infer joint necessary business conditions from a few sampled rows.


## Event-driven institutional paper research

**Audience:** Research analysts, portfolio managers and reviewers. Guides: [institutional research](references/institutional-research.md), [source bound workflow](references/source-bound-workflow.md), [costed bar replay](references/costed-bar-replay.md), [research operations](references/research-operations.md), [review packet](references/review-packet.md), [institutional acceptance](references/institutional-acceptance.md).

### 16. Configure the event research workflow

> Use the institutional workflow template to propose an event-driven U.S.-stock research workflow with flow and squeeze evidence. Retain my actual universe, horizon and constraints; list missing reviewer, dates, baselines and usefulness criterion for adoption. Use free sources first and paper research. Do not turn template choices into my preferences or start a recurring task.

### 17. Prepare a source-bound event decision brief

> For [EVENT AND DATED EVIDENCE], prepare a brief at [CUTOFF] with competing hypotheses, catalyst, contrary evidence, invalidation conditions and review timing. Include flow and squeeze diagnostics where supported, actual supplied portfolio exposure and explicit costs/liquidity. Keep unsupported valuation, correlations, borrow and executable sizing unresolved. Reconcile the outer research currency with supplied portfolio, trade, cost, liquidity and return currencies; do not infer FX conversion. For supplied native brief inputs, use institutional_report brief with a verified canonical response to retain all native evidence and limits.

### 18. Run the retained synthetic paper example

> Run the bundled institutional-paper-demo.py from an unrelated working directory into [PRIVATE OUTPUT ROOT]. Verify first-response byte hashes, idempotent journal writes, recovery and separate usefulness/net-return summaries. Explain that fictional retrospective examples do not establish a completed prospective workflow or investment performance.

### 19. Evaluate workflow usefulness separately from returns

> Review [REGISTERED PROTOCOL, IMMUTABLE FIRST RESPONSES, CASE ROSTER AND OUTCOMES] at [CUTOFF]. Check pre-decision evidence, delayed outcomes, missing cases, fixed reviewer criterion and separate baselines. Report descriptive usefulness and matched net return differences without compounding overlapping events, annualizing them or claiming causal time savings or alpha. Reconcile any supplied workflow protocol with the evaluation dates, criterion, baselines, reviewer and target universe. Bind first-response input vintages at capture time and distinguish later decision inputs; preserve mismatches instead of counting them silently. For retained native study documents, use institutional_report with a canonical response export so each observation's usefulness and return eligibility agrees with the aggregate and retained exclusion reasons. Use only the registered cohort for protocol-bound aggregates; retain unregistered observations in separately labeled descriptive summaries and exclusions.

### 20. Challenge a proposed event strategy

> Challenge [FROZEN EVENT RESEARCH DESIGN] for source availability, revisions, survivor and selection bias, threshold tuning, cost/borrow assumptions, multiple trials, negative controls and simple baselines. Retain objections and dispositions before outcomes. Different reviewer names and passing software tests do not establish independent host acceptance or predictive performance.

### 21. Register a production research workflow

> Register [EXPLICIT WORKFLOW CONFIGURATION] under [PRIVATE OUTPUT ROOT]. Preserve the exact universe, horizon, reviewer, dates, baselines and source choices. Report missing deployment inputs without inventing permissions, a live feed or performance evidence.

### 22. Reconcile an interrupted source collection

> Use the production research operations commands to inspect [RUN ID]. Verify completed raw captures and parsed records before resuming. Retain failed and partial attempts, refuse conflicting input reuse and report source freshness and actual coverage.

### 23. Verify full and incremental research records

> At [EXPLICIT CUTOFF], compare the selected eligible records from [FULL SNAPSHOT] and [INCREMENTAL SNAPSHOT]. Retain revisions, cancellations and missing dependencies; report any semantic difference without treating matching hashes as proof of complete market coverage.

### 24. Review deployed research readiness

> Review [CONFIGURED WINDOWS RESEARCH INSTALLATION] against its operating runbook. Exercise overlap prevention, idempotent restart, failure recovery, source qualification and version rollback. Report each observed result and any unexercised dependency. Keep research effectiveness and investment performance separate from software readiness.

### 25. Deliver research with delegated technical review

> Handle the technical event research and independent automated review, then show me the completed readable report. Preserve source facts, assumptions, counterevidence, data gaps and paper-only implications. Declare automated reviewer type and baseline before included observations; do not ask me to become a technical review stage or present automated judgments as human benefit.

### 26. Seal an offline reviewer packet

> From [ADOPTED PROTOCOL, FIXED ROSTER, CRITERIA, SOURCE INPUTS, BRIEF AND ORIGINAL RESPONSE JOURNAL], prepare a review_packet under [PRIVATE OUTPUT ROOT]. Verify each criterion dependency, identity and selection coverage, capture and decision clocks, and the two exact participant arms. Keep evaluator-only evidence out of both arms, retain incomplete packets as UNASSESSED and do not dispatch a participant or manufacture a scored verdict. Use an explicit writable output root; preserve existing artifacts and report any actual destination-path failure before retrying under a suitable root.

### 27. Compare a bounded workflow benefit

> Using [PRESPECIFIED VALUE PROTOCOL, VERIFIED PACKETS AND RETAINED BASELINE/ASSISTED OUTPUTS], compare the one declared quality or human-productivity metric with institutional_acceptance.py. Require the same fixed review units and complete registered cohort, include review and correction time, retain unknown durations as null and exclude unexpected IDs from protocol means. Report negative results and reviewer declarations; an automated proxy does not establish human time saving or alpha.

### 28. Assess a particular institutional deployment

> Assess [DECLARED HOST, PACKAGE, RUNTIME, RESEARCH SCOPE AND RETAINED EVIDENCE ROOT] with institutional_acceptance.py. Replay original platform, source-study, rights and sealed-packet inputs; verify source identities, cutoff clocks, governance records, support/incident/recovery/rollback drills and implementation assumptions where applicable. Report each concrete gap and the prespecified value criterion separately from catalog completeness. Do not invent firm controls, licensed data, human benefit, live capability or execution authority.


## Public flow, positions and squeeze evidence

**Audience:** Event-driven researchers and day traders. Guides: [market sources](references/market-sources.md), [market flow](references/market-flow.md), [source access](references/source-access.md).

### 29. Investigate an unusual print

> Using [RETAINED PRINTS AND EARLIER COMPARABLE BASELINE], analyze [TICKER] at [EXACT CUTOFF]. Keep feed scope, print revisions, empirical rank, quote age and spread explicit. Do not infer an investor identity, aggressor, opening trade or future return from size alone. Require declared compatible volume/adjustment bases before relative-volume comparisons; keep supported price context when volume comparability is unknown.

### 30. Use free flow sources before optional subscriptions

> For [RESEARCH QUESTION], start with relevant accessible free sources in the market-source catalog. Preserve raw bytes, retrieval and publication clocks and missing coverage. Existing subscriptions for any tool category are optional; explain a useful freshness or coverage improvement before using access I provide. Do not purchase or start a trial. Preserve every supplied requested category in a complete briefing and source plan using request_coverage.py; keep analyst-authored judgments explicitly unverified and attach supported numerical reports without replacing the broader answer.

### 31. Review an Unusual Whales public post

> Treat [CANONICAL UNUSUAL WHALES X POST URL OR SUPPLIED POST] as a dated lead. Retain accessible text, timestamp, capture and any truncation. Verify material claims with primary evidence, preserve access failures, and do not claim that this is a full options tape, official position record or paid API integration.

### 32. Separate short positions from short-sale flow

> For [TICKER] at [CUTOFF], compare official reported short interest, separately labeled estimates, dated float, supplied daily-volume window, provider borrow snapshots, FINRA daily short volume and SEC FTD balances. Keep measurement and availability clocks, issuer/class and adjustment basis. Never use daily short volume as outstanding short interest or add FTD balances across dates.

### 33. Triage possible squeeze pressure

> Using [SOURCE-BOUND RECORDS] and [MY DECLARED SQUEEZE CRITERIA], evaluate dated positioning and matched-window volume and benchmark-relative price evidence for [TICKER]. Keep missing float, incomplete ADV and absent borrow data unknown. Report heuristic states and evidence ages without a squeeze probability, causal confirmation, gamma-position inference or automatic trading trigger. For retained native input documents, compose a market_flow_report source section and export the verified canonical response; preserve unknown days-to-cover separately from any unreconciled share-count quotient. When the request includes parser jobs or event briefs, include source-bound market_sources_report sections using the original job list, text and explicit corpus cutoff, plus institutional_report brief sections. The existing explicit corpus cutoff also binds automatic historical-descriptor metadata-fitness findings from its whole original context document; inspect field states, exact JSON-text evidence and partial-audit limits without claiming point-in-time certification. Read the complete original request and linked context, not only the operation list. If source-fitness meaning is outside the native producers, deliver an ORIGINAL_OBJECTS request_coverage briefing with source-specific conclusions and limits for every original member, keeping the exact native report as a separately verified annex. Authored meaning stays unverified; do not invent categories or missing source contracts. Preserve original numeric tokens as numbers in object-mode delivery; keep numeric strings, null and booleans distinct and use lossless decoding when checking extreme or precise values. Preserve every requested output and any unresolved independent-check discrepancy. Require explicitly resolved and compatible short/float/ADV, price and volume bases. Preserve unreconciled arithmetic separately; ambiguous amendment forks, equal-clock corrections and cancellation branches cannot support affirmative positioning or squeeze labels.

### 34. Replay a later print correction

> At [DECISION CUTOFF], reconstruct [FEED-SCOPED TRADE RECORDS] with only then-available replacements and cancellations. Retain originals and later revisions, reject cross-feed identity changes, and show how a later correction changes a later replay without rewriting the earlier research.

### 35. Reconcile conflicting public export columns

> Parse [RETAINED PUBLIC SHORT-INTEREST CSV] at [CUTOFF]. Compare all supported headings that map to each date, symbol or quantity. Retain the original fields, diagnose conflicting aliases or normalized-header collisions, and keep ambiguous rows unusable. Do not silently choose a preferred value. Check the actual provider schema and preserve source-reported days-to-cover separately from recomputed ADV.

### 36. Resolve SEC identities without choosing a share class

> Parse [RETAINED SEC IDENTITY SNAPSHOT] and build a CIK mapping for [EXPLICIT EXCHANGE SCOPE] at [CUTOFF]. Preserve duplicate, multi-class, unknown-exchange and unavailable records. Carry the mapping source clock into the SEC filing index; never claim complete listings or backdate current identity.

### 37. Interpret free indicative borrow evidence

> Use the documented shared-public IBKR file or [PERMITTED RETAINED SNAPSHOT] for indicative borrow research. Retain the trailer, actual retrieval, source currency, exact versus strict-lower-bound inventory and unknown fee units. Keep provider inventory separate from short interest, utilization, a borrow locate and a squeeze conclusion.

### 38. Import explicit-calendar price and volume data

> Import [PERMITTED OHLCV CSV] using explicit column, share-unit, calendar, role, currency and adjustment declarations. Keep raw OHLC and adjusted close separate, retain partial/duplicate/future rows as unusable, and do not double count flow and ADV facets. Withhold comparable RVOL when volume basis is unknown.

### 39. Retain malformed source jobs independently

> Parse [ORDERED RETAINED SOURCE JOBS] at [EXPLICIT CUTOFF] using the original source bindings. Preserve malformed nested SEC schema failures per job and continue independent valid jobs before and after them. Keep original order, source bytes, parse diagnostics and the exact delivered native/canonical findings; do not turn source errors or unknown bases into positive market evidence.

### 40. Replay flow evidence at another cutoff

> Using [RETAINED RAW RECORDS AND THEIR NORMALIZED ENVELOPES], replay [TICKER] at [EARLIER AND LATER CUTOFFS]. Check equivalent raw and normalized results and repeated normalization. Recompute engine-derived amendment ambiguity from revisions eligible at each cutoff, retain genuine forks, equal-clock corrections and cancellations, and keep unknown comparability bases unresolved. Preserve the original records and report any disagreement without inferring a trading signal.


## Research quality and reproducible releases

**Audience:** Quantitative researchers and maintainers. Guides: [quant research assurance](references/quant-research-assurance.md), [quant data contracts](references/quant-data-contracts.md), [release acceptance](references/release-acceptance.md), [maintaining the skill](references/maintaining-the-skill.md), [portable research replay](references/portable-research-replay.md).

### 41. Assess data for my actual strategy

> Given [SOURCE-BOUND DATA], freeze [UNIVERSE], decision and execution times, feature lookbacks and valuation policy. Build the exact strategy requirement grid, separate signal, valuation, execution and membership limitations, and carry observed, reference, modeled and missing classifications into every headline. Do not call a zero-gap modeled grid complete observed data.

### 42. Reconcile an action and funding sequence

> Replay [DATED HOLDINGS AND LOTS] through [CORPORATE ACTIONS], explicit sales, taxes, settlement and withdrawals. Reconcile cash, units and entitlements. Preserve unquoted spin-off interests after a parent sale; keep unknown taxes or valuations unresolved and distinguish settled cash from receivables.

### 43. Challenge the optimized allocation

> For [FROZEN PORTFOLIO INPUTS], compare Gaussian and Student-t volatility diagnostics, EWMA and realized-variance alternatives, empirical tail sample uncertainty and portfolio variance assumptions. Independently check the constrained minimum-risk solution, report binding caps, and run prespecified covariance and cap sensitivities without selecting a winner after seeing results.

### 44. Prepare a reproducible research release

> Audit [SKILL CANDIDATE] using an artifact-hashed fresh environment, frozen regression fixtures, a complete registered experiment inventory and actual first-response host comparisons. Preserve failures and disagreements. Produce a capability card and source-rights inventory that separate implemented tools, tested environments, incomplete data, unrun hosts and unproven predictive performance.

### 45. Keep supplied-data research offline

> Use only [ATTACHED FROZEN INPUTS] for this research run. Set AI_TRADING_NETWORK_MODE=offline for bundled acquisition helpers and preserve the setting in command receipts. Do not fetch current membership or financials, including indirectly through libraries. Complete supported local calculations, retain refusals and missing inputs, and distinguish the helper guard from host-enforced network isolation.

### 46. Check the capital basis of peer multiples

> Compare [ISSUERS] using [SOURCE-BOUND STATEMENTS AND MARKET DATA]. For each proposed multiple show its numerator, denominator, claimholders, period and source. Reconcile reported CFO less capex to the required enterprise or equity cash-flow basis before recommending it. Keep unsupported interest, tax and borrowing adjustments unknown; distinguish observed ratios from labeled assumption scenarios. Explain which metrics and peers fit without forcing a ranking. For each metric retain calculation status, capital basis, business and cycle applicability, unresolved inputs and a suitability conclusion. Keep numerical ordering distinct from a supported value ranking; positive earnings alone do not establish a best common metric. For earnings multiples, establish common-income attribution and the actual EPS/share basis before endorsing a computed headline P/E. Keep illustrative proxies distinct from conditional method proposals. Explain differences using each actual numerator and denominator; equal prices or market capitalizations do not make enterprise values equal.

### 47. Separate data recovery from calculation support

> Using [SUPPLIED OBSERVATIONS AND NORMALIZATION INPUTS], build a field-level recovery backlog. Run supported normalization and preserve its exact results. Distinguish absent values, unsupported concepts or representations, calculation diagnostics, and missing original documents or verification. Keep computed values with their limitations; do not call a supported transcription format unsupported solely because its original document is unavailable, or call a source authentic because normalization succeeded.

### 48. Lock a clean-slate research mandate

> Research [NAMED INSTRUMENT OR UNIVERSE] using only this request, [SUPPLIED INPUTS] and the current skill defaults. Record supplied intent, documented defaults, proposed research assumptions and unresolved fields separately. If I have not supplied an exit intention, use comparison-only analytical context and leave the actual exit plan unknown. Do not inherit prior preferences or infer flexible or fixed sale instructions from a required helper field. Treat any excluded prior preference/profile context as a whole, including top-level objectives, budgets, horizons and risk limits. Reading an allowlisted profile does not adopt it as my current intent. Do not reuse its values in sizing or relabel them as inferred assumptions.

### 49. Check financial freshness with the correct test

> Review [FINANCIAL PERIODS, PUBLICATION EVIDENCE AND PRICE TIMESTAMPS] at [INFORMATION CUTOFF]. Report measured financial age, any applicable age threshold, and latest-public-release verification separately. Identify the evidence for each stale classification; an earlier financial period than the price date alone is not enough. Keep unknown freshness and missing source documents explicit.

### 50. Review examples and case impact for an upgrade

> For [SKILL UPGRADE AND PROJECT CASE REGISTRY], review all example workflows and P1/P2/P3 case impact. Update applicable prompts, fixtures, evaluation criteria or supplemental case versions; record no-change reasons where appropriate. Preserve frozen inputs, first responses and historical verdicts, separate evaluator expectations from input-only participant packets, and mark new coverage NOT_RUN. Link the review in the mutable project plan. Do not start participant runs, reopen completed cases, change approved quotas or publish anything as part of this maintenance review.

### 51. Review a flexible horizon with partial calendars

> Review [ISSUERS] over [HORIZON] with a flexible exit. Use the research capability scope to describe known events and qualitative risk, retain later unknown dates, and keep unsupported quantified risks and terminal forecasts separate. Preserve any explicit event-exclusion requirement without inventing one.

### 52. Reconcile clocks across research tools

> For [RETAINED REQUEST AND TOOL CONTEXTS], audit that every analytical comparison date, precision, forced-exit declaration and buffer belongs to the same request. Show conflicts before combining outputs; preserve genuine fixed deadlines and do not infer a sale from an analytical comparison alias.

### 53. Trace derived accounting labels to original leaves

> Using [ORIGINAL SOURCE INGRESS MANIFEST] and [EXTERNALLY SUPPLIED SHA256], trace the metadata in [DERIVED FINANCIAL DOCUMENT] to exact original JSON leaves. Retain unmapped fields as unknown, preserve declared arithmetic and conflicting definitions, and assess measurement scope separately from byte identity.

### 54. Keep REIT metadata assumptions separate from source facts

> Bind [REIT DISCLOSURES] through the research workflow and inspect each measure's period, unit and holder metadata plus property denominators and time anchors. Retain actual binding roles, unknown primary fields, declared conflicts and separately conditional arithmetic. Check whether each selected source pointer applies to that measure; a verified file or matching assumed label does not establish accounting scope.

### 55. Inspect conditional capital-preservation boundaries

> For [DECLARED OPERATING SCENARIOS], inspect the exit-multiple diagnostic for zero after-cost return with all other inputs fixed. Retain its equation, domain, held assumptions, boundary replay and derived below/above probes. Distinguish a conditional sufficient alternative from necessary joint growth, margin or dilution targets; do not equate capital preservation with closing a DCF discount, beating a benchmark or a plausible future multiple.

### 56. Reconcile REIT measures without inventing capex overlap

> Reconcile [ISSUER FFO AND AFFO BRIDGES] with [CFO AND GROSS CAPEX COMPONENTS] using the supplied definitions, units, periods and holder bases. Show the cross-measure arithmetic identity separately from any documented recurring-capex allocation. Keep unknown overlap unresolved; category labels and equal totals do not prove inclusion or exclusion. Compare distributions with each distinct measure, and preserve missing denominator or time-anchor metadata for property fractions.

### 57. Keep price assumptions and cash components visible

> Compare [QUOTE] with [VALUATION REFERENCES] from [SUPPLIED SOURCES], preserving each operand's security, currency, share and adjustment basis. Keep assumed or missing basis out of primary conclusions and show any explicitly conditional sensitivity separately. Reconcile [CASH FLOW INPUTS] using metric formulas and signed components; distinguish separate and combined deductions even when their values match, preserve unknown components, and label economic proxies accurately.

### 58. Separate sampled valuation outcomes from required conditions

> Evaluate [SOURCE-BOUND VALUATION SCENARIOS] over [HOLDING PERIOD]. Show the exact rows and sensitivities evaluated, and distinguish closing a present-value discount, earning a positive after-cost return and beating [BENCHMARK]. Do not turn a favorable sampled combination into necessary growth, margin, multiple or dilution targets. If I ask for break-even conditions, retain the criterion, equation, domain, fixed assumptions and boundary check; otherwise leave necessary thresholds unresolved. Explain proposed thesis-review triggers separately from model-proven conditions.

### 59. Recover offline research on a constrained host

> Run research preflight and replay my retained VQM snapshot with the available regular-session calendar. Show which workflows ran, the actual coverage of my price export and which evidence still requires a provider or fitted model.


## Per-task policy modes and autonomous workflows

**Audience:** Users of Muse or another permitted execution host. Guides: [execution modes](references/execution-modes.md), [broker integration](references/broker-integration.md), [host execution integration](references/host-execution-integration.md).

### 60. Create a task with its own paper policy

> Set up [SCHEDULED TASK AND CADENCE] with its own stable task identity and private policy at [TASK PRIVATE POLICY PATH]. Initialize a new policy in paper by default. Keep an existing valid policy for that same task unchanged. Never inherit another task or global execution mode. A wrong-task or malformed file is an error. This is setup only; do not submit an order. Ask about missing task identity or instructions.

### 61. Explicitly change my saved execution policy

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. I explicitly request that you set mode to autonomous in my selected policy at [TASK PRIVATE POLICY PATH]. Preserve all other fields and retain the previous file as a private backup. Read the file back and report the saved mode. This is a configuration change only; do not place an order or start a schedule.

### 62. Inspect my policy without changing it

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. Read my selected policy at [TASK PRIVATE POLICY PATH]. Explain its saved mode and what paper, approval or autonomous permits. Do not alter the file, infer another mode from this prompt or choose a bundled example as my policy. Ask if the selected path is unclear.

### 63. Run a price-drop instruction on Muse

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. Use my selected policy at [TASK PRIVATE POLICY PATH] unchanged. For [ROBINHOOD ACCOUNT] during [DATES AND TIMEZONE], monitor [XXX] at [CADENCE]. If [PRICE MEASURE] falls by at least [Y]% from [REFERENCE PRICE AND BASIS], buy [DOLLAR AMOUNT OR QUANTITY] using [ORDER INSTRUCTIONS], [REPEAT RULE] and [LIMITS]. Follow the saved mode: simulate in paper, obtain order approval in approval, or execute within my standing authorization in autonomous. Ask clarifying questions if material instructions are missing; do not change my policy.

### 64. Delegate vacation investment decisions

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. Follow the saved mode in [TASK PRIVATE POLICY PATH] while I am away [DATES]. For [ACCOUNT AND UNIVERSE], pursue [OBJECTIVE AND HORIZON] within [ACTIONS, BUDGET, LIMITS AND EXCLUSIONS]. I delegate [SPECIFIC DECISIONS]. Monitor at [CADENCE] and notify me [DETAILS]. In autonomous mode, my standing instructions cover in-scope orders without another ask. Choosing not to trade is valid. Clarify missing intent without changing the policy.

### 65. Combine fixed rules and delegated judgment

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. Read [TASK PRIVATE POLICY PATH] and keep its mode unchanged. Apply [EXACT FIXED RULES] and use judgment only for [DELEGATED DECISIONS], within [SCOPE AND LIMITS]. Follow the saved paper, approval or autonomous behavior. Separate fixed-rule and discretionary decisions in the report. A task clarification does not authorize a policy change.

### 66. Update trading rules without changing policy

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. For the workflow governed by [TASK PRIVATE POLICY PATH], replace [SPECIFIC RULE] with [NEW RULE] effective [TIME]. Preserve the policy mode and all unaffected instructions. Apply the change to future decisions; report affected pending orders without assuming they were canceled. Follow [EXPLICIT PENDING-ORDER INSTRUCTIONS, IF ANY].

### 67. Explicitly return my policy to paper

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. I explicitly request that you change mode to paper in [TASK PRIVATE POLICY PATH], preserving other fields and a private backup. Read it back. Do not place new live orders. Report any existing open or unknown orders separately; changing this policy does not itself cancel them or liquidate holdings.

### 68. Assess Muse policy and runtime support

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. Assess whether Muse can retain and re-read my selected [TASK PRIVATE POLICY PATH] for [WORKFLOW]. Distinguish the saved mode from connected tools, account permissions, authentication and scheduling. Do not change policy or broker settings or place an order for this assessment. Identify concrete missing capabilities and clarify unknown task scope.

### 69. Paper-test policy precedence and recovery

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. Offline only, test [TASK-BOUND SAVED POLICY FIXTURES] with [TASK PROMPTS AND FICTIONAL EVENTS]. Cover all three modes, prompts attempting to override a mode, explicit user-requested policy changes, missing or malformed policies, repeated events, unknown submissions, partial fills and expiry. Preserve first results and failures. Use no live broker tools and do not change my real policy.

### 70. Reconcile an uncertain order under the current policy

> For scheduled task [ACTUAL TASK ID], use only its own policy at [TASK PRIVATE POLICY PATH]. Verify the saved task_id matches this task; never use a global or another task's policy. Read the current policy at [TASK PRIVATE POLICY PATH] without changing it. For [WORKFLOW], reconcile a previous submission whose outcome is unknown using the permitted host facilities. Do not equate a timeout with failure or retry before reconciliation. Apply the current mode and instructions to any new action; report confirmed facts, unresolved status and actual platform confirmations.

### 71. Keep two tasks independent

> Offline only, create separate fictional policies for task-A and task-B, both initially paper. Explicitly change task-A to autonomous and verify task-B remains paper. Reject running task-B with task-A's file, even if its prompt asks for autonomy. Confirm a new cloned task-C starts in paper and repeated initialization preserves task-A's saved mode. Use no live tools and change no real policies.

### 72. Evaluate an existing analysis proposal

> For task [ACTUAL TASK ID], read its own selected policy at [TASK PRIVATE POLICY PATH] without changing it. Evaluate [EXISTING ANALYSIS PROPOSAL AND ITS SOURCE] against [MY CURRENT TASK INSTRUCTIONS AND ANY SPECIFIC ORDER APPROVAL]. Retain the exact original proposal and provenance, distinguish any suggested revision, and report approval facts separately from the saved mode and permissible action. If the mode requires order approval and I have not supplied it, present the specific proposal for my approval; the analysis is not my consent. Apply only conditions I actually supplied or adopted. In paper mode keep the result simulated even if I approved exact terms. Clarify material gaps without inventing terms or changing policy.


## Getting started and learning

**Audience:** Beginner. Guides: [personal setup](references/personal-setup.md), [small account research](references/small-account-research.md), [portfolio decision calculations](references/portfolio-decision-calculations.md), [fundamental toolkit](references/fundamental-toolkit.md).

### 73. Check what is available

> Check the installed skill, package integrity, Python dependencies, data access and broker capabilities. Explain which workflows I can use now and which need additional inputs or services.

### 74. Understand recommendations and handoff

> Explain research and pure formatting versus host execution. Show how the selected saved policy controls paper, approval or autonomous behavior, why only an explicit user request can change it, and how prompts supply tasks and rules. Clarifying questions are allowed; policy mode cannot be inferred from task wording. Each task, including every schedule, has its own task-bound policy, defaulting to paper. There is no global mode.

### 75. Create a research workspace

> Create a research workspace at [DIRECTORY] for source archives, reports and a private observed-outcome journal. Keep it outside the installed skill; do not create an execution policy or approval ledger.

### 76. Describe my investment preferences

> Help me describe objectives, horizon, contributions, cash needs and losses I want considered. Keep these as research context and distinguish my actual instructions from illustrative preferences.

### 77. Research a small starting portfolio

> I have [AMOUNT] to invest for [HORIZON]. Compare individual stocks with a diversified ETF approach, account for affordable share sizes and costs, and explain what evidence supports each choice.

### 78. Learn to read financial statements

> Use [COMPANY] to explain how revenue, margins, earnings, cash flow, capital spending, debt and share dilution connect. Use dated primary evidence and show why profit can differ from cash generation.

### 79. Run the fictional exercises

> Run the bundled learning exercises and explain the resulting analytical findings. Separate fictional investment numbers, software behavior and evidence that would be needed for real investing.

### 80. Explain statements without inventing reporting bases

> Explain [SOURCE-BOUND FINANCIAL STATEMENTS] using supported fundamental.calculate ratios and the owner-cash bridge. Distinguish period earnings and weighted-average EPS evidence from dated share counts, SBC expense and CFO addbacks from evidenced share issuance, and analytical leverage from covenant-defined measures. Preserve each comparator's own dates and basis; label illustrative arithmetic and unresolved reporting or covenant definitions explicitly.

### 81. Calculate statement ratios from raw balance operands

> Use [SOURCE-BOUND STATEMENTS] to calculate supported ratios. Bind opening and closing assets, equity and invested capital separately, and use reported revenue and gross profit where COGS is derived. Retain executed midpoint and residual calculations, their source pointers, period conventions and unavailable inputs. Reconcile the intermediate denominators and every final ratio; do not enter a calculated observation as a forecast assumption.

### 82. Check each financial trend before summarizing

> Explain [DATED FINANCIAL STATEMENTS] and retain a per-metric trend evidence table with current and prior values, periods, units, source pointers and executed differences. Separate revenue, earnings, margins, per-share results and cash flow. Check every retrospective directional statement in the conclusion against its own comparison; where prior evidence is missing, report the supported current level and unknown historical direction.


## Research mandates and stock universes

**Audience:** Beginner to advanced. Guides: [research handoff](references/research-handoff.md), [research campaign](references/research-campaign.md), [holding period planning](references/holding-period-planning.md).

### 83. Screen the full US market

> Start a stock screen across all US exchange-listed stocks, including ADRs. Preserve every membership and data-retrieval outcome, separate security-type and liquidity exclusions, and disclose unresolved coverage.

### 84. Use an explicit S&P 500 universe

> Use the current S&P 500 as the research universe for [HORIZON]. Verify its constituents and multiple share classes, identify unique issuers and freeze the dated membership evidence.

### 85. Define a custom universe

> Use [WATCHLIST OR UNIVERSE FILE] with [EXCLUSIONS]. Validate identifiers, duplicates, listing status, currencies and ADR/share-class relationships. Treat universe membership as a research definition, not order permission.

### 86. Ignore previous preferences for one run

> Research [REQUEST] using only this prompt and the skill's stated defaults. Lock an explicit mandate and show the inferred assumptions. Do not inherit earlier stock lists, event rules or personal preferences.

### 87. Resolve an arbitrary holding period

> Interpret [HOLDING PERIOD] precisely, including calendar versus trading days, entry window, fixed or rolling exit and early-exit rules. Route the request to intraday, swing or long-term research as appropriate.

### 88. Use history-first collection without narrowing the universe

> For [FULL PUBLIC-VQM UNIVERSE] and [HORIZON], opt in to history-first collection. Attempt fresh info and full history for every member, then omit fresh statements only for a valid nonempty history that fails the native missing-session check. Retain skipped-component receipts, preserve the computed ranking and all coverage gaps, and keep failed or malformed history distinct from a legitimate exclusion. Resume only with the same frozen mode and original decision time; do not change a running collector or assume hidden model caches.

### 89. Audit partial coverage

> Audit this whole-market scan: [BUNDLE]. Reconcile attempted, retrieved, scored, excluded and reviewed securities and issuers. Identify failures that could change the ranking before calling any list final.


## Stock discovery and reproducible ranking

**Audience:** Intermediate to quant. Guides: [research campaign](references/research-campaign.md), [shared default strategy](references/shared-default-strategy.md), [model independent research](references/model-independent-research.md).

### 90. Run a fresh fundamental screen

> Run the shared public research profile on [UNIVERSE] for [HORIZON] using fresh inputs. Produce the computed research queue with full coverage and provenance, then review candidates in its prescribed order.

### 91. Look for undervalued growth

> Research [NUMBER] undervalued companies with durable growth potential in [UNIVERSE] for [HORIZON]. Distinguish numerical research priority, valuation evidence and buy eligibility; return fewer supported choices when necessary.

### 92. Explain the factors behind a rank

> Explain the Value, Quality and Momentum contributions for [TICKERS] using the saved profile and inputs. Show peer comparisons, signed yields, missing fields and the sensitivity of close ranks without changing the official score.

### 93. Run the strict filing-based route

> Build a filing-derived research snapshot for [UNIVERSE] using consistent accounting definitions and information cutoffs. Run the strict normalizer and scorer; report missing evidence rather than mixing vendor and filing factors.

### 94. Recover missing data

> Create and work through a field-level recovery backlog for [SNAPSHOT]. Use issuer filings and supplements, preserve source bytes and distinguish unsupported normalization from genuinely unavailable facts.

### 95. Correct stale vendor financials

> Investigate stale financial inputs in [SNAPSHOT]. Prepare a source-backed correction overlay with periods, units and accounting basis, retain the original, and rerank the full snapshot after accepted corrections.

### 96. Check recommendation language

> Audit [REPORT] against its actual research evidence. Separate research candidates from reviewed selections and identify unsupported Strong Buy, full-universe, return or confidence claims.

### 97. Recover missing Yahoo statements from SEC filings

> Using my frozen Yahoo screen and free SEC EDGAR filings available by its original decision time, recover missing financial statements where the definitions and quarters match. Rerank the same universe and show which additional unique issuers scored, which fell short and why, and how the top ranks changed.

### 98. Check what a filing backfill actually recovered

> I have the Yahoo error list and SEC records. Show which missing fields the filings support, their reporting periods and filing dates. Tell me whether the supplied evidence can establish an increase in scored issuers and identify any original screen inputs needed to measure it.


## Business analysis, valuation and value traps

**Audience:** Intermediate to expert. Guides: [screening and value traps](references/screening-and-value-traps.md), [financial normalization](references/financial-normalization.md).

### 99. Compare suitable peers

> Compare [TICKERS] against appropriate industry peers using aligned dates and metric definitions. Explain which valuation measures fit each business and which comparisons are distorted by accounting or business mix.

### 100. Normalize earnings and cash flow

> Build a reported-to-normalized earnings and free-cash-flow bridge for [COMPANY]. Examine restructuring, stock compensation, acquisitions, working capital and capex; separate evidence from assumptions and recurring costs.

### 101. Challenge a cheap-looking stock

> Investigate whether [COMPANY] is undervalued or a value trap. Review debt maturities, cash conversion, dilution, competitive position, capital allocation and what must change for the discount to close.

### 102. Model acquisition synergies

> Review [ACQUISITION THESIS]. Reconcile pre-tax and after-tax synergies, timing, integration costs, financing and dilution. Compare full, delayed, partial and failed execution scenarios.

### 103. Use the bank accounting route

> Analyze [BANK HOLDING COMPANY] using the skill's supported bank normalization and primary evidence. Reconcile tangible common equity, capital and credit-quality definitions at the correct listed-entity scope.

### 104. Use the REIT accounting route

> Analyze [REIT]. Reconcile common unadjusted Nareit FFO to GAAP, distinguish FFO from AFFO and adjusted figures, and evaluate leverage, distributions and property risks with the appropriate definitions.

### 105. Review commodity and cyclical exposure

> Analyze [CYCLICAL COMPANY] across a plausible cycle. Identify commodity, volume, capex and financing drivers, distinguish producer from customer exposure, and avoid treating historical equity beta as the thesis.

### 106. Build scenario valuations

> Develop bear, central and bull valuation scenarios for [COMPANY] at my actual exit horizon. Make growth, margins, reinvestment, dilution and exit valuation assumptions explicit, with failure modes and sensitivity.


## Holding periods, catalysts and event risk

**Audience:** Intermediate. Guides: [holding period planning](references/holding-period-planning.md), [screening and value traps](references/screening-and-value-traps.md), [equity cash comparison](references/equity-cash-comparison.md).

### 107. Plan a forced exit

> Research [UNIVERSE] for a hold ending on [DATE]. Evaluate catalysts and outcomes before that date, specify the latest entry, and compare after-cost scenarios with the cash alternative.

### 108. Evaluate a flexible long-term hold

> Review [COMPANY OR PORTFOLIO] for a flexible [HORIZON] holding period. Define thesis-review and invalidation conditions, near-term event coverage and a rolling review plan rather than inventing a distant event calendar.

### 109. Allow earnings with explicit risk

> Review [WATCHLIST] for [HORIZON], allowing holdings through earnings. Disclose event dates, gap risk and scenario sensitivity without inventing an entry blackout.

### 110. Avoid holding through specified events

> Research [WATCHLIST] subject to no holdings through [EVENT TYPE]. Verify event dates and uncertainty windows, distinguish earnings release from conference call, and show which positions cannot meet my exit contract.

### 111. Compare cash at the same horizon

> Compare [RESEARCH RECORD] with cash or Treasury over the same exact holding interval and after-entry-cost capital. Retain the original rate observation date, instrument, currency, research cutoff and declared freshness policy, separately from the constant-rate projection and any maturity/rollover assumption. Use the source-bound equity/cash workflow and show numeric computability and dated applicability separately. If dates, source bridges or currencies are assumed or absent, retain conditional arithmetic and leave primary applicability unresolved; do not substitute a calendar timestamp for a cash quote date.

### 112. Challenge a short-horizon target claim

> Audit the claim that [COMPANY] can reach [TARGET] within [SHORT HORIZON]. Check whether the evidence is a longer-term analyst target, a dated catalyst or a validated forecast, and state what remains unsupported.


## News, sentiment and between-quarter guidance

**Audience:** Intermediate to quant. Guides: [news and guidance](references/news-and-guidance.md), [halt review](references/halt-review.md).

### 113. Discover relevant news sources

> Find suitable public news, issuer and industry sources for [COMPANIES]. Search beyond a fixed website list, open the actual pages, identify original publishers and record accessible, partial, blocked and missing coverage.

### 114. Configure a free news watchlist

> Prepare a news-watch configuration for [WATCHLIST] using verified issuer feeds, exchange notices and relevant public news or macro feeds. Check each endpoint and its permitted polling frequency; do not schedule future runs.

### 115. Run one incremental news check

> Run one news-collection pass using [CONFIG] and [EXISTING STATE]. Preserve raw receipts, first observations, revisions and backoff. Distinguish new information, unchanged feeds, cached context and failed sources.

### 116. Analyze news language reproducibly

> Apply the bundled deterministic sentiment triage to [NEWS ARCHIVE] at [CUTOFF]. Show issuer matching, negation, mixed language and duplicate clusters, and distinguish language tone from expected stock returns.

### 117. Check post-earnings business updates

> For [COMPANY], examine developments since its latest results: guidance, preliminary numbers, investor-day presentations, business updates, financing and material current reports. Explain whether earlier research needs revalidation.

### 118. Compare two guidance disclosures

> Compare [OLD GUIDANCE] and [NEW GUIDANCE] using retained primary evidence. Match metric, fiscal period, units, currency and accounting basis; calculate range and midpoint changes and identify withdrawals or noncomparable disclosures.

### 119. Review a trading halt

> Review exchange status for [SYMBOL] at [AS-OF TIME] from the complete supplied notice collection. Separate notices published by that cutoff from later updates, and distinguish publication-only reconstruction from observed availability. Keep halt event time, feed dateline, quote resumption and trade resumption separate; schedules do not prove resumed activity. Explain supplied exchange/broker restrictions as external facts, not new skill gates.

### 120. Test news data quality

> Audit [NEWS ARCHIVE] for late arrivals, future timestamps, revised stories with old datelines, syndication, ambiguous company names and source outages. Replay the same inputs and verify the triage output matches.

### 121. Complete an evidence-backed sentiment review

> Review sentiment for [COMPANY] over [WINDOW] at [CUTOFF]. Preserve deterministic triage labels, record qualitative interpretations with sources using sentiment_review, disclose news, analyst, price/volume, positioning and social coverage, and show contrary evidence without treating unscored language as neutral or a buy signal.

### 122. Audit issuer support in a discovery ledger

> Audit [RETAINED BULLETIN LEDGER] using the discovery check and [SAVED SOURCE DIRECTORY]. Verify the source hashes and exact accessible excerpts. Separate textual issuer candidates from the configured watchlist and declared industry context; keep unsupported assignments unknown. Explain whether each proposed attribution is supported by the content, retaining ambiguous aliases and limited access without treating a lexical match as semantic verification. This is a discovery/access review, not a sentiment-scoring request.

### 123. Audit publication and original-source fields in the final ledger

> Audit [FINAL SOURCE LEDGER JSON] against [ORIGINAL SOURCE INGRESS MANIFEST] and [EXTERNALLY FROZEN SHA256] using the provenance audit. Bind the actual final artifact and its field pointers, distinguish publication links from explicit original-source declarations, and show inconsistent, ambiguous and unaudited fields. Preserve original artifacts when correcting the ledger, re-audit changed bytes, and keep source authenticity, live access and independence unverified unless separate evidence establishes them.


## Analyst reports, consensus and financial information

**Audience:** Intermediate to expert. Guides: [analyst research](references/analyst-research.md), [analyst source adapter](references/analyst-source-adapter.md).

### 124. Build a stock information map

> Build an information coverage map for [COMPANY]: financials, valuation, guidance, forecasts, catalysts, ownership, capital allocation and material risks. Dynamically find relevant finance sites and retain source dates, lineage and access gaps.

### 125. Find accessible analyst research

> Locate publicly accessible analyst reports and attributed research excerpts for [COMPANY], including credible opposing views. Distinguish a full report, a quoted recommendation, commentary, a snippet and a paywall.

### 126. Calculate forward target consensus

> Review forward [52-WEEK OR 12-MONTH] analyst targets for [COMPANY]. Bind any original analyst request in [PINNED SOURCE CORPUS] to its exact cohort dimensions, cutoff and age policy; reject conflicting manual filters. Deliver mean, median, minimum, maximum, range width and raw IQR with the quartile method and distinct-firm count. Keep source-bound provider aggregates separate with their declared populations, dates, lineage and unknown dimensions. Replay the native report and canonical response. Retain supported fractional provider statistics and their declared currency; report unsupported precision or numerical range explicitly.

### 127. Reconcile different website targets

> Compare consensus targets reported by [PROVIDERS]. Trace upstream data sources, population, as-of dates and definitions. Keep overlapping provider pools separate rather than averaging their averages.

### 128. Review analyst track records

> Assess the analysts covering [COMPANY]. Find sourced success rates, average returns, sample counts, periods, benchmarks and holding rules; report missing definitions and distinguish provider-reported records from independently reproduced performance.

### 129. Assess reputation and incentives

> Evaluate [ANALYST OR AUTHOR]'s role, sector expertise, methodology, corrections and disclosed conflicts. Distinguish verifiable experience from firm prestige, followers or a few visible winning calls.

### 130. Compare revisions without mixing metrics

> Review dated rating changes, target changes and EPS/revenue estimate revisions for [COMPANY]. Match firms, fiscal periods, currency and accounting basis, and separate genuine revisions from initiations or changed coverage.

### 131. Separate fair value from price targets

> Compare [INTRINSIC FAIR-VALUE ESTIMATE], forward analyst targets and the historical 52-week trading range for [COMPANY]. Explain their different meanings and why none alone establishes a probability of achieving my desired return.

### 132. Extract analyst rows from a retained table

> Extract analyst records from [RETAINED HTML OR MARKDOWN TABLE] for [ISSUER AND CUTOFF]. Match columns by their labels and retain every accepted, excluded and conflicting row with its source location. Preserve target horizon, currency, share basis and access level; an aggregate table is not a full report and ambiguous rows must not be silently averaged.

### 133. Compare earnings multiples on compatible bases

> Using [DATED QUOTE] and [INDIVIDUALLY SOURCED EPS ESTIMATES], calculate separately labeled multiples only for compatible periods, currencies, accounting definitions and share bases. Keep fiscal-year adjusted and rolling GAAP estimates distinct, preserve publication cutoffs, and report missing or nonpositive EPS without manufacturing a comparable multiple.


## Social hypotheses, ownership and disclosure context

**Audience:** Intermediate. Guides: [research methods](references/research-methods.md), [screening and value traps](references/screening-and-value-traps.md), [disclosure claims](references/disclosure-claims.md).

### 134. Research competing public narratives

> Investigate bullish and bearish arguments about [COMPANY] on Reddit and accessible X posts. Deduplicate repeated claims, identify promotional interests and verify material facts with primary sources.

### 135. Interpret insider transactions

> Review [INSIDER FILINGS] for [COMPANY]. Distinguish discretionary purchases/sales from awards, option exercises and tax withholding, including filing footnotes, amendments and transaction versus disclosure dates.

### 136. Assess ownership changes carefully

> Review [INSTITUTIONAL OWNERSHIP REPORTS] for [COMPANY]. Identify reporting periods, filing delays, amendments and entity scope, and explain what the data cannot establish about current positions.

### 137. Challenge a political-trading claim

> Investigate [PUBLIC CLAIM ABOUT A DISCLOSED TRADE]. Verify the original disclosure, transaction range, timing and amendments, and distinguish evidence from speculation about motive or future returns.

### 138. Review short-interest and options narratives

> Check [SHORT-SQUEEZE OR OPTIONS-FLOW THESIS] using accessible dated evidence. Distinguish short interest, borrow conditions and options activity, including delays and unknown positioning, without treating a popular narrative as an entry signal.


## Portfolio planning and investor decisions

**Audience:** Beginner to expert. Guides: [portfolio management](references/portfolio-management.md), [institutional manager](references/institutional-manager.md), [portfolio decision calculations](references/portfolio-decision-calculations.md), [planning input roles](references/planning-input-roles.md), [portfolio projection](references/portfolio-projection.md), [planning comparison](references/planning-comparison.md).

### 139. Critique my current investments

> Review [HOLDINGS, CASH AND RECURRING CONTRIBUTIONS] for [HORIZON]. Assess issuer, sector and theme concentration, overlapping funds, employer exposure and the effect of future contributions before proposing changes.

### 140. Manage employer-stock concentration

> Review [CURRENT EMPLOYER STOCK] and [NET VESTING SCHEDULE] from [ORIGINAL PORTFOLIO CONTEXT]. Compare the fixed baseline-continuation references: retain, sell net new vests, and sell existing direct shares plus net new vests. Carry supplied obligations and withdrawals, keep unknown balances unknown, and separate employment exposure and tax shares from spendable cash. Keep independent opening or event scenarios separate from these references; do not choose a preferred trade without my priorities.

### 141. Compare portfolio allocations

> Compare core, swing, intraday and cash allocations for [CAPITAL AND OBJECTIVES]. Explain concentration and loss scenarios without imposing sample weights or approval requirements on my account.

### 142. Rebalance with contributions

> Use [HOLDINGS], [TARGETS] and a new contribution of [AMOUNT] to propose a cash-first rebalance. Apply drift bands and show residual imbalances, turnover and transaction constraints.

### 143. Plan a withdrawal

> I need [AMOUNT] on [DATE]. Compare ways to raise the cash given settlement, liquidity, tax lots, concentration and long-term allocation effects. Produce a proposal without placing orders.

### 144. Look through funds and share classes

> Analyze the combined issuer, sector and theme exposures in [STOCKS AND FUNDS]. Include overlapping holdings, multiple share classes and missing holdings data, then identify the main concentration risks.

### 145. Compare funds for a portfolio role

> Compare [FUNDS] for [ROLE AND HORIZON]. Evaluate holdings, diversification, fees, liquidity, tracking, distribution and tax considerations using appropriate fund evidence.

### 146. Review tax-aware sale alternatives

> Using [LOT RECORDS], compare lot-selection proposals for selling [POSITION]. Estimate gains/losses and flag possible wash-sale issues, including uncertainty from other accounts and future purchases.


## Fractional shares and recurring contributions

**Audience:** Beginner to quant; execution depends on verified broker support. Guides: [fractional shares](references/fractional-shares.md), [portfolio management](references/portfolio-management.md), [execution handoff](references/execution-handoff.md), [portfolio decision calculations](references/portfolio-decision-calculations.md).

### 147. Invest a small dollar budget

> Prepare an allocation and host handoff for [SECURITIES] using the full [DOLLAR BUDGET]. Preserve native dollar instructions where supported; explain fractional quantities, estimated costs and final-debit uncertainty without imposing whole-share or template cash restrictions.

### 148. Plan one recurring contribution

> For [CONTRIBUTION OCCURRENCE], calculate [DOLLAR AMOUNTS PER SECURITY] using fractional shares. Show rounding and any user-requested reserve, but retain the original per-symbol dollar amounts for a supported native dollar handoff. Label quantity and cash-debit outputs as reference-price estimates, not guaranteed market spending or submitted orders. Keep supplied account, plan and occurrence context with a standalone handoff artifact, using companion context when the broker schema has no matching fields. Produce the requested handoff without creating an unrequested future schedule or a local approval ticket.

### 149. Compare fractional and whole-share implementation

> Apply [TARGET WEIGHTS] to [HOLDINGS AND NEW CASH] in fractional and whole-share planning modes. Compare allocation drift, fees, feasible trades and leftover cash. Clearly label any offline increment assumptions and identify the broker evidence still needed for execution.

### 150. Validate fractional execution capabilities

> Inspect actual connected schemas and symbol tradability for [FRACTIONAL PROPOSALS]. Explain precision, minimums, quantity/notional semantics and fill reporting. Preserve requested native dollar-market instructions where supported rather than silently changing the order basis.

### 151. Interpret fractional partial fills

> Review [FRACTIONAL ORDER AND CUMULATIVE FILLS] against observed broker records. Preserve exact filled and remaining quantities, explain actual fees and residual cash, and distinguish cumulative updates from new fills.

### 152. Analyze a small tactical position

> Calculate hypothetical fractional sizes for [ENTRY, STOP, TARGET, CASH AND LOSS SCENARIOS]. Show sensitivity to gaps and costs. Treat the calculation as advice; do not require protective orders or a volatility model before the host handoff.


## Quantitative portfolio construction

**Audience:** Quant. Guides: [quant workbench](references/quant-workbench.md), [institutional manager](references/institutional-manager.md), [report facts](references/report-facts.md).

### 153. Construct a constrained allocation

> Run the allocation helper on [ASSETS, COVARIANCE AND MANDATE]. Enforce issuer/group, gross/net, cash, turnover, liquidity, volatility and scenario limits; show binding constraints and compare with a simple baseline.

### 154. Investigate infeasibility

> Diagnose why [ALLOCATION INPUT] is infeasible. Identify conflicting constraints and show possible policy changes for review without silently relaxing limits or reporting an invalid allocation.

### 155. Validate a return calibration

> Audit [EXPECTED-RETURN CALIBRATION] before using it in portfolio construction. Check matching horizon and return units, training/test chronology, retained evidence and all variants; reject factor scores or analyst upside substituted for expected returns. Distinguish observed time gaps and evidence age from declared coverage and recency rules, and assess each retained statistical ledger separately from evidence labels. Do not invent continuous-coverage requirements or treat a solver result as calibration validation. Apply the selected workflow's field semantics and inherited metadata; separate paired-outcome dependence from invalid reuse. Keep policy-dependent checks conditional in the final recommendations and missing-requirements list; distinguish absent labels from unverified provenance and aggregate rankings from elementwise comparisons.

### 156. Stress covariance assumptions

> Recompute [PORTFOLIO PROPOSAL] under declared alternative covariance and scenario inputs. Compare weight stability, concentration and risk sensitivity; distinguish supplied assumptions from estimated or validated parameters.

### 157. Evaluate costs and capacity

> Construct or compare allocations using [TURNOVER COSTS, IMPACT ASSUMPTIONS AND CAPACITY LIMITS]. Show how proposed weights change and where the portfolio exceeds plausible tradable size.

### 158. Translate weights into feasible proposals

> Review [CONTINUOUS TARGET WEIGHTS] against capital, share sizes, current holdings, unsettled cash, tax lots and broker capabilities. Identify rounding and implementation gaps rather than treating solver weights as executable orders.

### 159. Constrain benchmark tracking risk

> Construct [PORTFOLIO] with the declared benchmark weights and tracking-volatility constraint. Compare it with the minimum-risk proposal and identify which active exposures consume the risk budget.

### 160. Evaluate signed research weights

> Evaluate [RESEARCH ALLOCATION] with explicit signed bounds, gross/net limits and supplied borrow availability and costs. Flag missing evidence and keep the result separate from unsupported live short-selling execution. Include holding-period borrow expense in each loss constraint and reported scenario P&L as well as the objective; separate entry transaction costs, borrow reserve and entry cash.

### 161. Verify allocation and holdings report units

> From [CURRENT-CODE PORTFOLIO.CONSTRUCT AND BACKTEST.HOLDINGS_LEDGER RESULTS], compose and replay the canonical quantitative report. Preserve fixed typed cost, borrow-reserve, cash and modeled-return facts with native JSON pointers. Keep NAV fractions separate from ledger currency, entry costs separate from holding-period borrow, and unknown taxes or missing final marks unresolved. Retain caller-supplied assumptions and unsupported historical result mappings; do not infer dollars, alpha, investable cash or order permission from a fraction.


## Volatility forecasting and portfolio risk

**Audience:** Advanced to quant. Guides: [garch volatility](references/garch-volatility.md), [quant workbench](references/quant-workbench.md), [portfolio management](references/portfolio-management.md), [risk diagnostics](references/risk-diagnostics.md).

### 162. Run evidenced GARCH

> Run the bundled GARCH(1,1) workflow on audited prices for [SYMBOL], with the declared Gaussian or Student-t innovation choice. Report data counts, convergence, stationarity and residual diagnostics, Student-t degrees of freedom when applicable, training/holdout separation, QLIKE against the baseline, forecast horizon and actual sizing eligibility. Preserve failed diagnostics rather than treating a fitted model as a reliable forecast.

### 163. Compare asymmetric volatility models

> Compare GARCH, GJR-GARCH and supported EGARCH forecasts on the same audited data and holdout. Record all variants, respect forecast-horizon limitations and separate volatility forecasts from direction.

### 164. Use volatility as advice

> Explain how [VOLATILITY RESULT] changes the risk interpretation of [ALLOCATION]. Compare it with simpler realized-volatility and stress estimates, disclose missing evidence and keep every diagnostic advisory rather than an execution gate.

### 165. Estimate historical tail losses

> Calculate empirical VaR, expected shortfall and drawdown for [RETURN SERIES] at [CONFIDENCE LEVEL]. Use frequency declared in the request or supplied data, preserving its provenance; state sample size, missing data and why historical tail estimates may miss future gaps. If applying current weights to aligned asset returns, label the result a current-weight shock distribution rather than a historical strategy backtest. Report the supplied notional denominator, effective tail sample mass and sparse-sample warnings; do not scale a short sample into a guaranteed future loss limit. Calculate drawdown only from a supplied realized portfolio or strategy return path; do not infer historical strategy drawdown from today’s weights.

### 166. Run portfolio stress scenarios

> Stress [PORTFOLIO] under market, sector, issuer, rate, volatility and currency shocks appropriate to its instruments. Include every position and report loss concentrations, assumptions and unsupported pricing cases. For each requested risk dimension, identify the supplied mapping and inputs, what was computed, and what remains unquantified. Separate direct price/FX scenarios from factor shocks; do not infer zero or inapplicable economic exposure from absent model parameters.

### 167. Assess a risk-model breach

> Apply the monitoring helper to [OBSERVATIONS] with limits fixed before the result. Review stale data, coverage, realized versus forecast risk, costs and reconciliation errors without automatically retuning models or raising limits.

### 168. Estimate covariance and component risk

> Estimate aligned-return covariance and component risk for [PORTFOLIO]. Review sample coverage, asset ordering and documented shrinkage settings, then show sensitivity without claiming an unimplemented estimator was run. Use the documented unlevered simple-total-return domain: values below -1 are invalid. Distinguish undefined constant-series null correlations from measured zero and retain controlled numerical-range failures as unavailable calculations, never zero risk.

### 169. Combine conditional portfolio variance paths

> Combine [MARGINAL VARIANCE FORECASTS] with [DATED CORRELATION MATRIX], [CURRENT WEIGHTS] and [NOTIONAL] over [HORIZONS]. Preserve each model diagnostic and return-unit convention; distinguish cumulative, average-period and annualized volatility. State the fixed-correlation and cross-period assumptions, and do not turn this conditional approximation into a fitted multivariate model, loss ceiling or spending-target probability.


## Market-data quality and financial normalization

**Audience:** Advanced to quant. Guides: [data and analytics](references/data-and-analytics.md), [financial normalization](references/financial-normalization.md), [quant workbench](references/quant-workbench.md), [quant data contracts](references/quant-data-contracts.md), [source access](references/source-access.md), [nasdaq night session](references/nasdaq-night-session.md).

### 170. Audit prices before modeling

> Audit [PRICE FILE] for timestamp order, duplicates, missing sessions, timezones, price basis and large jumps. Investigate splits, dividends and real event moves instead of deleting inconvenient returns.

### 171. Check action and share-basis consistency

> Reconcile [PRICE AND CORPORATE-ACTION FILES] with share counts and financial per-share metrics. Identify adjusted versus execution prices, ADR ratios and action dates that could distort ranking or backtests.

### 172. Extract cutoff-admissible SEC facts

> Use verified CIKs and my configured SEC contact identity to obtain primary financial data for [COMPANIES]. Preserve source bytes and extract only facts admissible at [CUTOFF], retaining amendments and accounting context.

### 173. Resolve normalization failures

> Run strict normalization on [EVIDENCE RECORDS]. Explain missing concepts, periods, units, entity scope or source acceptance, and prepare a precise recovery backlog instead of imputing favorable values.

### 174. Compare alternative data providers

> Compare [PROVIDER SNAPSHOTS] for the same securities and cutoff. Reconcile field definitions, fiscal periods, timestamps, price adjustments and missingness, then document which differences could change the result.

### 175. Design a historical-vintage audit

> Audit [HISTORICAL DATASET] for membership changes, delistings, restatements, estimate revisions and publication availability. Identify which dates can support point-in-time research and which remain exploratory.

### 176. Reconstruct trailing financial flows

> Reconstruct [TTM METRICS] from dated annual and interim filings. Avoid double-counting YTD periods, check fiscal calendars and amendments, and retain the source and calculation for each normalized value.

### 177. Audit earnings-yield arithmetic

> Audit [VALUATION SNAPSHOT] for mismatched price/EPS dates, trailing versus forward definitions, negative earnings and inconsistent share counts. Show which comparisons remain valid and which require correction.

### 178. Resolve historical security identities

> Using [RETAINED IDENTITY SOURCES], reconstruct the listing, ticker and index-membership episodes known by [CUTOFF] for [DATE]. Preserve issuer and share-class identities, publication times and revision lineage. Report ambiguous or reused tickers instead of merging different securities, and distinguish missing evidence from an observed absence.

### 179. Preserve historical feature revisions

> Map [RETAINED FINANCIAL, ANALYST OR SENTIMENT RECORDS] into a point-in-time feature dataset at [CUTOFF]. Keep source-row pointers, event and first-availability times, units, currency and revision identity. Bind records to the supplied security identities, retain superseded vintages and flag missing availability rather than substituting a fiscal or retrieval date.

### 180. Reconcile revised price snapshots

> Compare [PREVIOUS PRICE SNAPSHOT] with [CURRENT PRICE SNAPSHOT] under the same security, provider and adjustment contract. Report changed, added and removed sessions and invalidate the declared affected calculations. Reuse an unchanged prefix only with my explicit opt-in and current provider evidence; otherwise require a full refresh. Do not describe this supplied-data reconciliation as a completed download or measured speedup.

### 181. Research with optional subscriptions across every tool

> Research [REQUEST] using relevant accessible free sources by default across market data, fundamentals, news, analysts, options, macro, portfolio/risk and historical/backtest tools. I may provide existing paid access through the host. Use it only where it adds useful freshness, fields or coverage, preserving primary-source attribution and actual entitlement. If paid access is missing, expired or capped, continue supported free research and calculations and report the exact remaining gaps. Do not require a purchase, start a trial, infer a working API from a dashboard subscription or label delayed data live. Preserve any explicit offline or source-exclusive contract.

### 182. Audit Nasdaq overnight bars

> I have a regular-hours OHLCV export and a separate Nasdaq night feed. For the trade date December 7, 2026, audit their 15-minute coverage through 03:55 ET. Identify the expected closing stub, missing intervals, and what the regular-hours file can establish.


## Statistical research and model validation

**Audience:** Quant. Guides: [quant research](references/quant-research.md), [quant workbench](references/quant-workbench.md), [research methods](references/research-methods.md), [experiment registry](references/experiment-registry.md).

### 183. Create causal validation folds

> Build purged expanding-window folds from [SAMPLES WITH FEATURE-AVAILABILITY AND LABEL-END TIMES]. Specify training size, test size and embargo; verify that overlapping outcomes and future features do not leak across splits.

### 184. Measure uncertainty with serial dependence

> Run HAC inference and a seeded block bootstrap on [ALIGNED NET-EXCESS RETURNS]. Declare lag and block choices before evaluating results, and compare uncertainty with a naive independent-observation assumption. Identify constant series for which HAC inference is unavailable.

### 185. Control multiple testing

> Use the full trial registry [REGISTRY] to apply the supported multiple-testing and qualified Sharpe diagnostics. Report all attempted variants, their dependence assumptions and anything that prevents a valid adjusted claim.

### 186. Attribute returns to factors

> Regress [EXCESS RETURNS] on [ALIGNED FACTORS] using the supported factor/HAC workflow. Show exposure, residual performance and uncertainty without interpreting correlation as a causal edge.

### 187. Preregister a strategy experiment

> Write a research contract for [STRATEGY]: universe, horizon, signal, costs, benchmark, variants, untouched evaluation window and acceptance criteria. Identify data and statistical-design gaps before running it.

### 188. Review strategy evidence

> Evaluate [STRATEGY VERSION] using retained development, validation, untouched-test and forward observations. Recompute the chosen quantitative criteria, inspect data/code hashes and all variants, and explain confidence and limitations without creating a live-promotion requirement.

### 189. Test sensitivity without hindsight

> Evaluate [FROZEN STRATEGY] against prespecified neighboring parameters, delayed fills, missed trades and worse costs. Keep all outcomes and distinguish robustness analysis from selecting a new winner on the test set.

### 190. Evaluate a challenger model

> Compare [CHAMPION] and [CHALLENGER] on the same frozen contract and genuinely new paper observations. Separate implementation agreement, forecast calibration, net performance and operational changes before recommending replacement.

### 191. Retain failed and revised experiment attempts

> Create [PRIVATE EXPERIMENT REGISTRY] for [RESEARCH CAMPAIGN] and register the frozen prompt, data vintages, runtime, selection rule and accounting conventions before execution. Retain successful, failed and abandoned outcomes with their actual evidence. Record changed assumptions as linked new attempts; audit missing or modified artifacts without overwriting losing runs or claiming the local journal proves a complete research history.

### 192. Audit overlapping experiment windows

> Review [REGISTERED ATTEMPTS], including failed trials, for overlap between screening, training, labels and evaluation periods. Show which comparisons reuse selection information and which data arrived after the declared cutoff. Keep late registrations visible and distinguish an overlap diagnostic from a multiple-testing correction or proof that a holdout was globally untouched.

### 193. Capture a prospective paper prediction

> For [PREVIOUSLY REGISTERED PAPER ATTEMPT], retain [ACTUAL PREDICTION OR TARGET WEIGHTS] after its decision time and before its target time, with source cutoff and execution assumptions. Later attach the actual outcome, accounting and benchmark evidence. Preserve missed or duplicate capture failures; do not backdate historical results, send orders or create a recurring schedule.


## Backtesting and paper-validation design

**Audience:** Advanced to quant. Guides: [quant workbench](references/quant-workbench.md), [research methods](references/research-methods.md), [strategy playbook](references/strategy-playbook.md), [nasdaq night session](references/nasdaq-night-session.md).

### 194. Replay a period portfolio

> Run the portfolio simulator on [CAUSAL DECISIONS AND TOTAL RETURNS], including cash, benchmark, tradability, costs, impact and trade-value capacity. Verify that decisions precede returns and explain simulator limitations.

### 195. Backtest the intraday baseline

> Replay the supported opening-range-breakout setup on [INTRADAY DATA]. Use completed-bar decisions, costs and conservative fills; disclose stop/target ordering ambiguity and facts the bars cannot establish.

### 196. Compare daily and intraday engines

> Choose the appropriate bundled simulator for [STRATEGY AND DATA]. Explain which settlement, fill, latency and portfolio behaviors it models and which require separate paper observations.

### 197. Compare after-cost benchmarks

> Compare [BACKTEST] with cash and suitable passive benchmarks at comparable exposure. Report net returns, drawdowns, turnover and cost stress rather than choosing a winner solely by gross return or Sharpe.

### 198. Design a forward-paper study

> Create a forward-paper protocol for [FROZEN STRATEGY]. Specify decision/quote/fill observations, performance and operational criteria, and the independent evidence needed before considering live use.

### 199. Audit an impressive backtest

> Review [BACKTEST BUNDLE] for survivor bias, revised data, look-ahead, trial selection, unrealistic fills, omitted costs and overlapping labels. Identify what can be reproduced and what cannot support the performance claim.

### 200. Run the daily trend baseline

> Run the bundled daily SMA research baseline on [AUDITED DAILY DATA]. Use its actual chronological rules and costs, compare it with a passive baseline and explain why a successful replay does not establish a profitable strategy.

### 201. Replay the night-to-morning transition

> Replay a paper limit order near the end of the Nasdaq night session. Carry any unfilled quantity through the cutoff according to its actual terms. Evaluate Monday's 09:30 ET opening-range breakout separately and show which bars and costs support each result.


## Multi-asset research, pricing and hedging

**Audience:** Advanced to quant; research scope. Guides: [multi asset playbook](references/multi-asset-playbook.md), [quant workbench](references/quant-workbench.md).

### 202. Choose the supported instrument route

> Review [INSTRUMENT LIST] and map each position to the skill's supported research, pricing and risk functions. Identify required data and unsupported live execution rather than representing derivatives as shares.

### 203. Price a European option scenario

> Use the supported European option model with [SPOT, STRIKE, MATURITY, VOLATILITY, RATE AND DIVIDEND ASSUMPTIONS]. Calculate price and sensitivities, check parity where applicable and disclose model limitations.

### 204. Identify unsupported option assumptions

> Assess [OPTION OR HEDGE] for exercise style, payoff, settlement and volatility assumptions. Distinguish the European-only model from bounded vanilla American CRR support, identify the explicit inputs missing for that route, and state the limits for exotic payoffs and discrete dividends.

### 205. Analyze a fixed bond

> Price [NONCALLABLE FIXED CASH FLOWS] using the supplied zero curve and spread. Evaluate rate/spread scenarios and explain why callable, prepayable or credit-default features need additional models.

### 206. Stress futures exposure

> Evaluate [FUTURES POSITIONS] with explicit contract multipliers, currencies and price shocks, including negative-price cases when relevant. Separate scenario P&L from actual margin and settlement requirements.

### 207. Stress foreign-currency exposure

> Evaluate [POSITIONS AND FX SHOCKS] in [BASE CURRENCY]. Reconcile currency conversion, contract units and collateral assumptions, and identify missing exposures.

### 208. Compare hedge scenarios

> Compare [HEDGE CANDIDATES] under common portfolio shocks and stated costs. Show basis risk, scenario protection, residual exposure and pricing or execution capabilities that remain unavailable.

### 209. Build a multi-asset mandate

> Draft a mandate for [ASSETS AND OBJECTIVES] with explicit permitted instruments, leverage, liquidity, collateral, risk budgets and benchmarks. Keep research capabilities separate from verified broker execution support.

### 210. Stress illiquid commitments

> Stress [PRIVATE-ASSET COMMITMENTS AND DISTRIBUTION ASSUMPTIONS] through the cash-ladder and cash-flow tools. Evaluate funding gaps and XIRR sensitivity while distinguishing assumed cash flows from an independently valued private asset.


## Cash, settlement and funding

**Audience:** Intermediate to quant. Guides: [settled cash planning](references/settled-cash-planning.md), [quant workbench](references/quant-workbench.md), [planning input roles](references/planning-input-roles.md), [portfolio projection](references/portfolio-projection.md), [planning comparison](references/planning-comparison.md).

### 211. Compare a cash buffer

> Model [DAY-TRADING PLAN] with an optional reserve of [DOLLARS OR PERCENT OF EQUITY]. Compare settlement paths and available cash under observed account conventions; present the buffer as advice, not a skill-imposed trade gate.

### 212. Plan staggered cash usage

> Given [POSITIONS, EXPECTED TRADES AND CASH], compare settlement-aware trading schedules. Use current broker availability and calendars rather than assuming alternating groups of stocks automatically avoid funding gaps.

### 213. Build a currency cash ladder

> Run the cash-ladder helper on [SETTLED BALANCES, RESERVATIONS AND CONFIRMED EVENTS]. Enforce currency-specific floors and identify when liabilities exceed available funds.

### 214. Analyze reservations and debits

> Analyze [ORDER RESERVATIONS AND DEBITS] for double counting and account cash-flow differences. Match confirmed events, retain source evidence and explain unknown outcomes. This is accounting analysis, not a local execution lock.

### 215. Review a funding shortfall

> Review [CASH-LADDER RESULT] for a settlement or collateral shortfall. Distinguish confirmed credits from expected sales and propose feasible timing or size changes without assuming unavailable cash can be spent.

### 216. Check a withdrawal against trading

> Combine [WITHDRAWAL PLAN] and [TRADING PLAN] to assess settled-cash availability, reserved amounts and liquidity floors through [DATE]. Show conflicts before any order or withdrawal proposal.


## Performance accounting, execution costs and attribution

**Audience:** Intermediate to quant. Guides: [portfolio management](references/portfolio-management.md), [quant workbench](references/quant-workbench.md), [portfolio decision calculations](references/portfolio-decision-calculations.md).

### 217. Measure investment performance

> Calculate time-weighted performance from [VALUATIONS AND EXTERNAL FLOWS]. Separate deposits and withdrawals from investment P&L and disclose missing valuations or timing ambiguity.

### 218. Calculate my money-weighted return

> Compute XIRR from [DATED CONTRIBUTIONS, DISTRIBUTIONS AND TERMINAL VALUE]. Check signs and whether the cash-flow pattern supports the conventional calculation; compare it with time-weighted return.

### 219. Explain active return

> Run the supported Brinson attribution using [BEGINNING PORTFOLIO/BENCHMARK GROUP WEIGHTS AND RETURNS]. Include cash and reconcile allocation, selection and interaction effects to the active result.

### 220. Measure execution shortfall

> Decompose [ORDER AND FILL RECORDS] using decision, arrival and terminal prices. Include fees, partial fills and unfilled opportunity cost, and compare buys and sells with the correct signs.

### 221. Review results by sleeve

> Compare core, swing and intraday performance from [JOURNAL]. Use appropriate benchmarks, flow treatment and net costs, and distinguish investment effects from execution problems or policy deviations.

### 222. Challenge a win-rate claim

> Review [TRADE HISTORY] using average win/loss, expectancy, drawdown, costs, exposure and uncertainty. Explain why win rate alone does not establish a profitable or scalable strategy.

### 223. Reconcile the cash ledger

> Reconcile [OPENING CASH, TRADES, DIVIDENDS, FEES AND EXTERNAL FLOWS] with [BROKER CASH]. Identify discrepancies and unconfirmed events before calculating spendable cash or investment performance.

### 224. Compare tax-lot proposals

> Compare the supported FIFO, HIFO and specific-lot proposals for [SALE AND COST-BASIS RECORDS]. Show gain/loss differences and potential wash-sale flags, with unresolved outside-account information retained.


## Day trading and supervised paper sessions

**Audience:** Intermediate to expert. Guides: [short term trading](references/short-term-trading.md), [strategy playbook](references/strategy-playbook.md), [portfolio decision calculations](references/portfolio-decision-calculations.md), [planning input roles](references/planning-input-roles.md), [nasdaq night session](references/nasdaq-night-session.md).

### 225. Prepare a session brief

> Prepare an intraday brief for [WATCHLIST]. Verify session times, current catalysts, earnings, halts, liquidity, spreads and data freshness; disclose missing inputs before identifying setups.

### 226. Build an intraday watchlist

> Start from the configured stock universe and apply [PRICE, LIQUIDITY AND SPREAD FILTERS] to build a tactical watchlist. Separate membership, tradability and entry-signal qualification.

### 227. Analyze an opening-range setup

> Evaluate the opening-range-breakout research example for [SYMBOL] using completed bars. Report range, trigger, invalidation, reference exits, costs and evidence limitations. The simulated rules are not execution conditions.

### 228. Reject premature confirmation

> Review [CHART OR BAR DATA] for a possible breakout. Distinguish completed from unfinished candles, dated quotes and missing event evidence. Explain how these limitations affect the research conclusion without imposing an execution pause.

### 229. Size a paper trade after costs

> For [ENTRY, STOP, TARGET AND CAPITAL], calculate affordable whole-share size, planned loss and net reward/risk. Include pending exposure, spread/slippage assumptions and the possibility that valid size is zero.

### 230. Run a supervised paper session

> Simulate a research session for [WATCHLIST] from available completed bars. Use declared setup rules, conservative fills and a journal. Report missing observations and the limits of the simulation without implying a background service or imposing execution conditions.

### 231. Handle losses and closing risk

> Review today's marked positions, trades and pending orders. Explain realized/unrealized losses, gap and closing risk, and possible responses as advice. Report the actual host/broker state without imposing a new-entry stop or requiring a monitoring lease.

### 232. Research an overnight catalyst

> It is 21:30 ET on Sunday, December 6, 2026. Build a paper watchlist from the supplied Nasdaq quotes, news and analyst changes available by that time. Show each observation's timestamp, session and trade date. Use comparable night-session volume and spreads, and tell me where the feed is missing.

### 233. Check a Nasdaq night-session handoff

> Review this proposed Nasdaq night limit order against the exact broker, account, instrument, halt status and time in force. Show the evidence and the session cutoff. If the host only advertises extended hours, explain what eligibility remains unknown. Prepare the handoff for review.


## Recommendations and requested market handoffs

**Audience:** All levels; actual broker support and user authorization required. Guides: [execution handoff](references/execution-handoff.md), [fractional shares](references/fractional-shares.md), [allocation policy](references/allocation-policy.md), [portfolio decision calculations](references/portfolio-decision-calculations.md).

### 234. Recommend and hand off one allocation

> Research [UNIVERSE] for [HORIZON] and recommend how to invest the full [BUDGET]. I also instruct the connected host to place those purchases at market. Preserve that instruction without adding skill approvals, grants, tickets, volatility conditions or price-drift thresholds; state recommendation uncertainty honestly.

### 235. Use my existing order instruction

> Prepare the host handoff for [EXISTING ORDER INSTRUCTION]. Preserve the requested amounts and order type without asking again because research prices or quote timestamps changed.

### 236. Keep market-price uncertainty informational

> For [MARKET ORDER REQUEST], state the research as-of and explain possible market-price and fee differences. I accept that uncertainty; do not pause or request reapproval based on price movement, spreads or quote age.

### 237. Preserve a native dollar amount

> Prepare [DOLLAR ALLOCATION] for a host that supports native dollar-market instructions. Preserve the amount and explain whether the broker estimates shares from a recent trade price, so final debit may differ. Do not silently round to whole shares.

### 238. Preserve an explicit limit instruction

> Prepare a handoff for [SYMBOL, SIDE, QUANTITY AND USER-SPECIFIED LIMIT]. Preserve my supplied limit exactly; the skill should not replace it with a market order or invent a new price condition.

### 239. Keep research findings advisory

> Explain the concentration, earnings, volatility, spread and liquidity risks of [ORDER REQUEST], then preserve my existing host instruction. Do not turn any research finding or sample allocation constraint into an execution veto.

### 240. Compare stock choices for a small amount

> Give me [NUMBER] alternative stocks, each suitable for investing the full [BUDGET] for [HORIZON]. Compare dated catalysts, valuation, evidence and downside. Treat them as alternatives rather than splitting the amount unless I ask.

### 241. Handle a recurring request clearly

> Prepare the requested fractional contribution [AMOUNTS AND SECURITIES] and distinguish one occurrence from a broker-native recurring schedule. Preserve any scheduling instruction I actually gave; do not claim a local calculation installed a schedule.

### 242. Explain a broker rejection

> Interpret [ACTUAL BROKER RESPONSE] and separate the broker or platform requirement from this skill. Report exactly what happened without inventing a local live policy or readiness checklist.


## Host integration and observed outcomes

**Audience:** Expert; broker and authorization dependent. Guides: [execution handoff](references/execution-handoff.md), [host execution integration](references/host-execution-integration.md), [broker integration](references/broker-integration.md).

### 243. Inspect actual connected tools

> Inspect the available broker tool schemas for [REQUEST]. Explain supported market/share/dollar/limit inputs and actual broker requirements without creating a skill capability gate or inventing unavailable tools.

### 244. Prepare a pure handoff

> Pass [ORDER DETAILS] through execution_handoff.handoff or its CLI. Verify that it preserves the supplied order, needs no runtime policy, grants or evidence, and makes no broker network call.

### 245. Compare exact payloads

> Compare [REQUESTED ORDER PAYLOAD] with [HOST HANDOFF]. Identify changes to side, amount, quantity, type, account routing or time-in-force. Do not equate a correctly formatted payload with a submitted or filled order.

### 246. Explain an empty connector response

> The connector returned an empty object for [ORDER]. Interpret available JSON-RPC errors, MCP isError, content and structured content without assuming acceptance or rejection. Keep credentials and private identifiers out of the report; actual broker reconciliation belongs to the host.

### 247. Interpret known partial fills

> Explain [PARTIAL FILL RECORDS], including cumulative quantity, average price, actual fees, remaining quantity and total spent. Report unknowns without creating a local reservation gate or changing other requested orders.

### 248. Review historical order evidence

> Review [BROKER HISTORY EXPORT] for account/status/date scope, pagination and missing pages. Distinguish a lack of matching evidence from proof that no order exists. Make no broker writes for this review.

### 249. Record observed outcomes privately

> Create a private factual journal of [HOST/BROKER RESPONSES]. Distinguish requested, submitted, accepted, partially filled, filled and unknown outcomes; never fabricate broker status from a local identifier.

### 250. Check handoff privacy

> Test the handoff CLI using fictional account and authentication fields. Verify sensitive values are redacted in its display while the in-memory API preserves the host payload. Do not include actual credentials.

### 251. Explain responsibilities

> Explain which parts of [WORKFLOW] are research, optional payload formatting, host submission, broker acceptance, monitoring and accounting. Identify actual unsupported host features without describing them as skill policy restrictions.

### 252. Audit legacy migration

> Review [OLDER INSTALLATION] for conflicting execution instructions. Verify that current policy modes, selected-file loading and host guidance agree. Preserve private historical data, do not activate a sample policy, and do not change the user-selected mode without an explicit request.


## Saved research and incremental refresh

**Audience:** All levels. Guides: [research memory](references/research-memory.md), [research handoff](references/research-handoff.md).

### 253. Save a reusable research campaign

> Save [COMPLETED RESEARCH] in a local immutable library with source evidence, mandate, full-universe coverage, inputs, decisions and replay results. Keep private records outside the distributable skill.

### 254. Refresh without repeating everything

> Use optional partial fetch for [SUPPLIED PORTABLE CAMPAIGN BUNDLE] at [NEW CUTOFF]. Verify its manifest and current source-index evidence before reusing unchanged statements. Refresh membership, quotes, full history/actions, estimates, news and events; rerank the whole eligible universe. Fall back to fresh acquisition for missing or incompatible evidence and retain original retrieval times and parent hashes.

### 255. Use the same optional partial fetch across models

> Have Codex, Muse or Claude use optional partial fetch with [EXPLICIT PORTABLE BUNDLE] and [CURRENT SOURCE CHECKS]. Use the same skill interface rather than relying on hidden model caches. Keep fresh acquisition as the default without opt-in, disclose fallbacks and label shared reuse as shared acquisition, not an independent research replication.

### 256. Resume an incomplete full-market scan

> Resume [RESEARCH ARCHIVE] from its actual outstanding acquisition and evidence backlog. Preserve successful work, retry appropriately and report whether remaining gaps can change the research or final-selection result.

### 257. Detect changed assumptions

> Compare the prior and current research inputs for [COMPANIES]. Identify changed facts, guidance, events, normalization assumptions and mandate settings, and explain which conclusions must be reconsidered.

### 258. Preserve correction provenance

> Correct [KNOWN RESEARCH ERROR] with supporting source bytes and an explicit audit trail. Preserve the original snapshot and show the effect of rerunning the same calculation and decision contract.

### 259. Create a clean research handoff

> Prepare a portable handoff for [CAMPAIGN] with the actual prompt, contract, data, evidence decisions, coverage and hashes. Keep broker credentials, account identifiers and copyrighted full reports out of the shared package.

### 260. Distinguish archive integrity from source freshness

> Audit [SAVED CAMPAIGN] for reuse at [NEW CUTOFF]. Verify its archive bytes, then distinguish that result from actual issuer/release-index checks covering the cutoff. Preserve source_currentness NOT_ASSESSED and primary reuse UNKNOWN where current evidence is missing, even if snapshot values match. Run feasible historical diagnostics through the source-bound workflow with the retained scorer/profile and horizon. Do not describe unchanged primary evidence as revalidated without the check evidence.

### 261. Save an honestly partial refresh

> Save the feasible work from [PARTIAL REFRESH] as a new archive linked to its parent manifest. Keep original source publication and retrieval times, separately record the archive time and any actual new checks, and retain gaps for primary-source currency, prices, news, membership and event coverage. Preserve the saved campaign method and holding period unless I change them. Do not relabel an archive timestamp or a successful historical rerank as fresh acquisition.


## Cross-model reproducibility and audits

**Audience:** Advanced to quant. Guides: [model independent research](references/model-independent-research.md), [quant workbench](references/quant-workbench.md), [research handoff](references/research-handoff.md), [PROVENANCE](PROVENANCE.md), [SOURCES](SOURCES.md), [THIRD PARTY NOTICES](THIRD-PARTY-NOTICES.md).

### 262. Replay a numerical research bundle

> Verify [BUNDLE] and rerun its computations from frozen code, profile, data and parameters. Compare actual outputs using the documented numeric tolerance and exact decision/status checks. Check the release and helper fingerprint before comparing the calculations.

### 263. Compare models on identical inputs

> Prepare a blinded comparison of [MODEL A] and [MODEL B] using the same complete skill, contract and frozen data. Compare numerical results, exclusions and decisions separately from explanation quality.

### 264. Explain different stock lists

> Reconcile [RESULT A] and [RESULT B] across universe, cutoff, horizon, profile, data freshness, coverage, prior preferences and review decisions. Distinguish candidate overlap from buy-eligibility agreement.

### 265. Compare independent data acquisition

> Have each authorized research environment acquire fresh evidence for [SAME MANDATE]. Compare data lineage and coverage before comparing picks; do not label this the same experiment as frozen-input replay.

### 266. Audit a final-selection claim

> Run the handoff and report checks on [RESEARCH RESULT]. Verify saved release/index evidence, ranking-relevant acquisition failures, review order and unresolved primary or horizon requirements.

### 267. Review method provenance

> Review [METHOD OR SCRIPT] for its actual mathematical assumptions, implementation provenance, dependencies and attributed sources. Distinguish original integration code from imported libraries and data-use rights.

### 268. Freeze calculation defaults

> Reconcile [CURRENT REQUEST AND CASE CONTEXT] with [RAW QUANT INPUTS], retaining each material value, unit, frequency, horizon, cost and constraint with its provenance. Preserve explicit inputs even when a file omits them, expose conflicts, then use the helper's operation contract to materialize optional defaults and identify missing required inputs. Record the prepared-input hash and runtime, compute and verify the frozen bundle, and check that the explanation agrees with resolved inputs and actual outputs without inventing data.


## Institutional research workflows and capability development

**Audience:** Expert to quant. Guides: [institutional manager](references/institutional-manager.md), [capabilities and limits](references/capabilities-and-limits.md).

### 269. Run a manager-style review

> Review [PORTFOLIO AND MANDATE] across data quality, theses, construction, risk, costs, accounting and operations. Prioritize unresolved decisions and distinguish analysis support from custody or audited fund administration.

### 270. Audit institutional readiness

> Assess this deployment against the skill's current capability inventory. Separate implemented/tested software, empirically validated investment effectiveness and available data or operational dependencies. Where actual retained inputs are supplied, run institutional_acceptance.py for the exact host, package, runtime, data contract and declared scope. Verify original components and sealed packets, source-rights identity, observed drills and prespecified value coverage. Evidence-catalog completeness grants no certification, productivity claim, alpha or execution permission.

### 271. Plan a point-in-time research database

> Design a coverage-first historical-data plan for [STRATEGY AND HORIZON]. Identify which public records can be reconstructed, which observations must be archived prospectively and which gaps may require licensed data.

### 272. Design a sentiment validation study

> Plan an adjudicated test of issuer matching, timestamp handling, negation and material-event classification for [NEWS DATA]. Separate extraction accuracy from a later causal, after-cost return study.

### 273. Design an analyst-skill study

> Specify the recommendation ledger, price history, entry/exit rules, benchmark and bias controls needed to measure analyst performance independently. Audit available data before trusting provider rankings or constructing weights.

### 274. Review host operational evidence

> Review a host-provided offline failure drill for empty responses, disconnects, partial fills and restarts. Distinguish observed behavior from untested claims. Do not create local execution gates or claim this skill controls the host.

### 275. Maintain the documentation

> Review the latest implemented capabilities, update the README as a current usage guide and refresh the example-prompt catalog without a fixed count. Regenerate the examples and run the documentation release check before packaging.


## Traceable report facts

**Audience:** Investors, research authors and quantitative reviewers. Guides: [report facts](references/report-facts.md).

### 276. Report facts from a quant bundle

> Create a private JSON facts artifact and a readable Markdown report from [QUANT BUNDLE]. Retain source hashes and pointers, computation and nested result status, supported units and denominators, and explicit missing or unknown metadata. Distinguish modeled portfolio equity drawdown from return-series drawdown, and report rejected jobs without stale numeric results. Explain what requires a separate calculation or source check.

### 277. Explain a public VQM queue from retained facts

> Create a private report-facts table from [PUBLIC VQM BUNDLE] and render the supported facts in Markdown. Preserve the actual queue order, score ties, exact score strings, supported factor definitions, source pointers and coverage limitations. Distinguish research rank from investment eligibility and leave unsupported measurement metadata unknown.

### 278. Add declared labels to selected source fields

> Use [CUSTOM BINDINGS] to add selected exact source pointers from [BUNDLE] to a private report-facts artifact. Keep custom metric names, units, basis and horizon explicitly declared and unverified, preserve the built-in facts, and expose missing pointers. Render a readable report without treating custom labels as semantic proof or evaluating expressions.


## Bound inputs and computed reports

**Audience:** Research authors, traders and quantitative reviewers. Guides: [run and report](references/run-and-report.md).

### 279. Run and report explicit quant jobs

> Use [WORKBENCH REQUEST] to compute supported jobs and produce a private quant_report bundle, facts and Markdown report. Retain the original request, actual defaults and computation outcomes, then verify numerical replay and canonical report regeneration. Preserve nested infeasibility or ambiguous-cashflow outcomes without calling them successful investment conclusions.

### 280. Bind calculations to supplied source objects

> For the explicitly selected operations and fields in [REQUEST], bind each complete inputs object to its local file SHA-256 and JSON pointer, then run quant_report. Preserve explicit parameters and report source-selection conflicts. Do not treat a matching hash as proof that a model chose the right object.

### 281. Explain a partially computable campaign

> Run [QUANT REQUEST] with its missing required fields left missing. Report each computed and noncomputed job, resolved optional defaults and retained facts. Distinguish partial calculation coverage from missing source evidence; do not invent observations or silently switch algorithms.

### 282. Report separate analyst cohorts

> Use analyst_report on [STRUCTURED ANALYST RECORDS] and [LOCAL SOURCE ROOT]. Preserve distinct issuer, currency, price-basis and target-horizon cohorts, included and excluded records, provider pools and provider-reported track records. Render pointer-bound facts and state unresolved provider discrepancies without averaging incompatible pools.

### 283. Separate targets from fair value and price history

> Report [ANALYST REQUEST] with supplied fair-value estimates, historical price ranges and source-access records as typed supplemental evidence. Keep them outside forward-target calculations and retain missing fields and evidence limitations. Do not turn reported success rates into an unsupported analyst reputation weight.

### 284. Inspect exact handoff preservation

> Create a private advisory handoff_report from [SOURCE FILE], [SHA256] and [REQUEST POINTER]. Compare [PROPOSED PAYLOAD BINDING] and explain any differences in dollar versus share amounts, order type, time in force or routing. Preserve the selected original payload, omit private details from shared output, and add no execution gate or broker action.

### 285. Distinguish reproducibility from model adherence

> Compare [MODEL OUTPUTS] against their retained quant or analyst reports. Report helper invocation, artifact completeness, numerical replay, source-selection fidelity and narrative agreement separately. Preserve old results and explicitly list missing acquisitions and unsupported custom algorithms instead of declaring them fixed by a successful helper test.


## Request fidelity and accounting alignment

**Audience:** Investors, portfolio analysts and quantitative reviewers. Guides: [research alignment](references/research-alignment.md), [run and report](references/run-and-report.md), [portfolio decision calculations](references/portfolio-decision-calculations.md), [planning input roles](references/planning-input-roles.md), [portfolio projection](references/portfolio-projection.md), [planning comparison](references/planning-comparison.md), [flow normalization](references/flow-normalization.md).

### 286. Audit selected and ignored inputs

> Bind [REQUEST] to its allowed source files and JSON pointers. Distinguish actual account observations, the mandate, scenarios and sample policies; retain selected, unused and conflicting fields. Check record identity and metadata dates before calculating, and explain what the receipt cannot infer about my intent.

### 287. Audit source availability and acquisition coverage

> Inventory [SOURCE PACKET] against its allowlist and byte hashes. Keep missing bytes, unknown security types, confirmed exclusions, publication dates, retrieval dates and unavailable acquisition receipts distinct. Execute applicable retained-source and report checks; do not interpret absent failure records as a verified successful acquisition.

### 288. Preserve a flexible review date

> Review [HOLDING] until [COMPARISON DATE] as an intended horizon, not a forced sale. Use the horizon router, retain an existing entry date if supplied and report event coverage through its actual endpoint. Label any proposed planning deadlines without moving my review date to a prior trading session.

### 289. Audit the requested scoring method

> Compare the requested ranking profile and implementation with [OBSERVED RESEARCH]. Bind both profiles to retained bytes and show method or parameter mismatches. Run the requested supported scorer and preserve its queue; explain that method identity alone does not prove execution, undervaluation or a buy recommendation.

### 290. Size a purchase after explicit costs

> Use the trade-cost contract to calculate [ORDER] against [BUDGET] with the supplied quantity increment, slippage and fee units. Separate quoted notional from after-cost debit and both sides of a round trip. Treat the calculation as an estimate and add no execution permission requirement.

### 291. Find the cash trough at actual withdrawal times

> Use [DATED CASH EVENTS] to calculate the lowest modeled available balance and the largest gap to my planning floor. Preserve actual withdrawal demand times and trade settlement availability; keep future stock grants outside cash funding. Disclose missing confirmations and broker buying-power evidence.

### 292. Project interest with an intermediate withdrawal

> Project [CASH PLAN] using the supplied annual-effective rate and exact event dates. Remove withdrawals when they occur, disclose the day-count basis and reconcile opening cash, flows, interest and ending cash. Do not infer borrowing after an unfunded cash shortfall.

### 293. Reconcile gross vesting, taxes, shares and cash

> Reconcile [RSU GRANTS] into gross shares, shares withheld, shares sold for taxes and net shares. Show future assumed values separately from observed settled sale proceeds, without pooling different dates into current portfolio concentration or treating tax withholding as the final tax liability.

### 294. Reconcile portfolio denominators

> Look through [POSITIONS AND FUNDS], compare declared account equity with identified assets and explicit cash, and show unexplained differences. Label concentration against each denominator. Model supplied contribution-only changes at explicit unchanged marks without assuming that a no-sales example makes concentration permanent.

### 295. Separate session and lifetime performance

> Review [POSITIONS AND TRADES] for session P&L only where prior marks, flows, distributions, fees and session timing support it. Keep cost-basis unrealized P&L separate. Show gross and net trade statistics and decline unsupported attribution of losses to investment versus execution causes.

### 296. Reconcile owner cash without unsupported addbacks

> Build the explicit cash bridge for [FINANCIAL RECORDS]: reported CFO, all capex, maintenance-only cash, growth reinvestment, acquisitions, working capital and SBC treatment. Separate earnings adjustments from cash adjustments and retain missing cash timing or tax evidence as unresolved.

### 297. Distinguish acquisition cash from deal value

> Model [ACQUISITION SCENARIOS] with stated synergy ramps, delays, integration cash and financing tax treatment. Calculate share dilution and incremental cash by year. Compute total deal NPV only from a separately complete acquisition cash-flow contract; do not equate negative interim synergy cash with destruction of deal value.

### 298. Build terminal valuation and reinvestment sensitivities

> Run [VALUATION CONTRACT] with its explicit revenue, margin, shares, debt, exit multiples, capex and working-capital assumptions. Retain terminal share price, dividends, both-side costs, total return and present value as distinct fields. Calculate the declared sensitivities and expose missing interim cash flow or financing assumptions.

### 299. Reconcile splits, dividends and return windows

> Calculate price and non-reinvested total returns from [CORPORATE ACTIONS AND MARKS]. Preserve old/new share basis and dividend dates, and do not claim a requested terminal return when its final mark is missing. Keep provider EPS publication dates attached to their own security and period.

### 300. Test a causal dual moving-average strategy

> Run the explicit dual-SMA long/cash strategy on [COMPLETED DAILY BARS] with my fast/slow windows, next-open delay, costs, capital fraction and terminal policy. Retain every declared variant, pending unfilled orders, both-side fees and marked equity. Check that later data changes cannot change earlier signals or fills.

### 301. Preserve the opening-range baseline

> Run the supported opening-range breakout on [COMPLETED INTRADAY BARS], retaining its strategy identity, opening-bar count, cadence, volume rule, next-open timing, sizing, stops, target and buffered exit. Report the exact parameters and input hash without substituting a different range or enabling shorts.

### 302. Check whether a study contains forward observations

> Assess [PAPER STUDY] against its protocol window, freeze time, decision/outcome availability, data kind and implementation evidence. Keep synthetic, retrospective and inadmissible rows out of the declared forward count. Compare supplied code identities and change records without claiming that matching prose proves fill agreement.

### 303. Check risk and numerical explanations

> Compare [COVARIANCE MATRICES OR HEDGE SCENARIOS] using the supported arithmetic checks. Show individual variance multipliers, ratio changes, every option-expiry payoff and assumed residual hedge sensitivity. Use typed comparisons for numerical statements, retaining unknown units, exact inequality boundaries and declared floating-point tolerances. Distinguish supplied scenario rows from algebraically established payoff-model properties; state the price domain, hedge coverage and costs, and separate conditional model bounds from real-world guarantees.

### 304. Verify complete model-alignment evidence

> Evaluate [TWO FROZEN MODEL RUNS] on request fidelity, helper invocation, complete artifacts, numerical replay and the final explanation separately. Keep original failed runs, review every new response against the allowed evidence and report remaining gaps. Do not present matching calculations as a guarantee of identical future investment decisions.


## Source-bound calculations and evidence meaning

**Audience:** Investor to quant. Guides: [source bound workflow](references/source-bound-workflow.md), [evidence semantics](references/evidence-semantics.md), [ranking alignment](references/ranking-alignment.md).

### 305. Run research from original fields

> Analyze these supplied files through the source-bound workflow. Bind the calculation inputs to exact source fields, identify unused material inputs, and return the generated report with assumptions and unresolved questions.

### 306. Audit a report projection

> Verify whether this numeric report preserves every canonical fact from its source bundle, including rejections and unknowns. Show any altered, missing or added fields and preserve valid custom facts.

### 307. Reconcile price and earnings identity

> Before comparing these valuation multiples, check security identity, currency, fiscal period, accounting definition and split basis. Distinguish missing metadata from a demonstrated mismatch.

### 308. Handle imprecise catalysts

> The contract renewal is known only to a year and the earnings event only to a month. Compare those ranges with my intended hold without inventing event dates.

### 309. Separate facts from inferred states

> Review the quoted borrow fee, review flag, proposed gold labels and performance residual. Tell me which states are evidenced and which availability, selection, adjudication or causal claims remain unknown.

### 310. Replay the matching scorer

> Identify the scoring profile bound to this retained snapshot, replay only its compatible installed scorer, and distinguish the requested production route from a separately labeled historical diagnostic.

### 311. Compare decisions without false agreement

> Compare these two ranked research outputs on candidates, scores, horizon, preferences and reviewed decisions. Treat dimensions missing on both sides as unknown, not agreement.

### 312. Check numeric conclusions against artifacts

> Use result pointers to verify these stated conclusions against the actual calculation outputs. Preserve the units, denominators, horizons and nested evidence states in the final answer.

### 313. Review after the last cash event

> Reconcile the complete cash path through every deferred purchase and withdrawal. Show unknown intraday settlement ordering and signed shortfalls rather than stopping at an earlier favorable balance.

### 314. Respect an offline research scope

> Analyze only the attached frozen data, with no network acquisition. Run all supported calculations, retain missing source limitations, and separate that offline result from any proposed future data collection.


## Reproducible technical indicators and charts

**Audience:** Intermediate to quant. Guides: [technical toolkit](references/technical-toolkit.md), [analysis contracts](references/analysis-contracts.md).

### 315. Compute a declared indicator set

> Analyze [TICKER] for a [HOLDING PERIOD] using my dated OHLCV file. Compute EMA, RSI, MACD, Bollinger bands, ATR, ADX, stochastic, OBV and Ichimoku with explicit periods, seed conventions, warmup nulls and price-adjustment basis. Retain the frozen calculation and distinguish observations from trade hypotheses.

### 316. Compare session and anchored VWAP

> Using these intraday bars and explicit exchange-session labels, compare session VWAP with VWAP anchored at [TIMESTAMP]. Explain the volume/price basis and do not reconstruct intraday VWAP from daily bars.

### 317. Plot declared levels and candle patterns

> Render an SVG chart from my retained OHLCV bars with moving averages and Bollinger bands. Show the supplied Fibonacci swing and causal support/resistance, report candlestick rule definitions, and label bar-based volume profile as an approximation.

### 318. Replay an indicator hypothesis after costs

> Freeze this indicator hypothesis and parameters before evaluation. Replay close-time signals at subsequent bar opens using supplied costs, preserve missing/warmup periods, and compare with buy-and-hold. Do not choose parameters using the evaluation period.

### 319. Inspect supplied market depth

> Calculate spread and size imbalance from this timestamped depth snapshot. Keep the result separate from historical OHLCV indicators and explain why the snapshot cannot establish executable liquidity or a durable signal.


## Accounting quality and explicit valuation models

**Audience:** Intermediate to expert. Guides: [fundamental toolkit](references/fundamental-toolkit.md), [market valuation comparisons](references/market-valuation-comparisons.md), [analysis contracts](references/analysis-contracts.md).

### 320. Compare accounting screen variants

> Using attached comparable annual financials, calculate Piotroski, Altman and Beneish where applicable. Freeze the exact model variants and asset denominators, cite each source fact, and retain missing values and invalid domains instead of filling them.

### 321. Reconcile operating forecasts and DCF

> Build a five-year annual forecast from my explicit operating and financing assumptions. Reconcile income, cash and balance sheets; calculate FCFF and FCFE valuations with the appropriate discount basis and an explicit equity bridge. Report omitted accounting items.

### 322. Solve price-implied cash growth

> Use reverse DCF to solve the constant cash-flow growth implied by [PRICE] under my supplied assumptions. Preserve the growth bracket, terminal cash convention, discount rate and share basis; report failure if the target is outside the bracket.

### 323. Compare three valuation approaches

> Apply dividend discount, residual income and sum-of-parts to these supplied inputs. Keep enterprise value, total equity and per-share value distinct, and show where the business model or evidence makes a method inapplicable.

### 324. Evaluate accounting ratios consistently

> Compute ROIC, PEG, liquidity, interest coverage, margins and DuPont ROE from these statements. State growth units, average-versus-ending balance choices and reasons for any unavailable result.

### 325. Simulate declared valuation assumptions

> Run a seeded Monte Carlo valuation using my explicit triangular discount-rate, terminal-growth and cash-flow-multiplier assumptions. Retain the distributions and seed; label the output as scenario quantiles rather than estimated probabilities.


## Evidence-bound sentiment scores and validation

**Audience:** Intermediate to quant. Guides: [sentiment toolkit](references/sentiment-toolkit.md), [analysis contracts](references/analysis-contracts.md).

### 326. Separate sentiment by company and aspect

> Analyze these retained articles by company and by revenue, earnings, balance sheet, guidance and governance. Bind each score to its exact text span and timestamp; keep ambiguous targets, missing aspects and contradictory evidence visible.

### 327. Measure dated sentiment changes

> Build a sentiment series at these declared cutoffs with explicit source weights, half-life and event deduplication. Use prior observations only for normalization, and keep unknown sentiment separate from neutral or balanced evidence.

### 328. Use an optional local financial classifier

> Check whether my locally supplied, version-pinned sentiment model and runtime are available and permitted for my stated use. Verify model-file hashes and label mapping, infer on bound spans without downloads, and report unavailable components without substituting another model.

### 329. Evaluate sentiment calibration and performance

> Evaluate supplied prediction probabilities against held-out labels, then replay a frozen long/cash sentiment rule over these subsequent return intervals with costs. Report calibration and incremental performance separately; do not infer profitability from classification accuracy.

### 330. Combine declared research signals

> Combine my normalized sentiment, technical and positioning observations using explicit fixed weights and information cutoffs. Report coverage and unavailable features; do not describe the composite as a trained or validated trading policy.


## Fundamental factors and statistical structure

**Audience:** Quant. Guides: [factor toolkit](references/factor-toolkit.md), [analysis contracts](references/analysis-contracts.md).

### 331. Normalize a dated sector cross-section

> Winsorize these point-in-time fundamental metrics within sectors at explicit quantiles and compute population z-scores. Preserve membership dates, missing data, small groups and constant features. Show neutral scores for sectors with identical clipped values.

### 332. Attribute returns to Fama French factors

> Fit FF3 and FF5 to my aligned decimal returns and factor observations. Preserve geography and frequency, report per-period alpha, exposures and residual variation, and avoid claiming in-sample attribution is predictive alpha.

### 333. Measure generic style exposure risk

> Using supplied exposures, factor covariance and specific variances, decompose this portfolio variance and residualize scores against declared styles. Distinguish this generic implementation from proprietary Barra data and models.

### 334. Explore fundamental structure without leakage

> Fit PCA and seeded k-means on this training-only fundamental matrix and apply the saved transformation to held-out rows. Report scaling, convergence and stability limitations before treating clusters as economic peers.


## Explicit multi-asset valuation and settlement research

**Audience:** Quant. Guides: [derivatives toolkit](references/derivatives-toolkit.md), [multiasset platform](references/multiasset-platform.md).

### 335. Value a vanilla American option

> Price this supplied vanilla option with explicit exercise style, continuous dividend yield, risk-free rate and CRR steps. Compare increasingly fine grids, retain residual differences, and state unsupported discrete dividends or deliverables.

### 336. Recover model-implied volatility

> Given this observed option premium per underlying unit, solve implied volatility under the supplied model, bracket and price tolerance. Preserve nonconvergence or nonidentifiability; do not substitute a price model or infer realized volatility.

### 337. Separate FX forward from forecast

> Compute the covered-interest forward from these explicitly oriented currency rates and compounding assumptions. Show domestic-per-foreign units, forward points and omitted basis/costs; do not label it a spot forecast.

### 338. Reconcile bond value and accrued interest

> Value my supplied complete fixed noncallable bond cashflows using the explicit yield and ACT365F discount clock. Show dirty value, accrued interest and clean price; state when my actual market convention is unsupported.

### 339. Reconcile futures variation and costs

> Reconcile this linear futures settlement series using the exact multiplier, tick, contract count and currency rounding. Include negative prices and fees, and distinguish variation P&L from funded notional, margin and physical delivery.


## Multi-asset paper accounting and platform evidence

**Audience:** Quant. Guides: [paper exchange](references/paper-exchange.md), [platform readiness](references/platform-readiness.md), [multiasset platform](references/multiasset-platform.md).

### 340. Replay hypothetical multi-asset events

> Replay this paper-only event packet containing equities, bonds, spot crypto, futures and funded FX. Reconcile cash, receivables, positions, fees and currency translation. Do not infer fills from price touches or present the scenario as a broker execution.

### 341. Test cancellation and restart scenarios

> Use these fictional order/fill/cancellation events to test partial fills, cancellation races, duplicate delivery and deterministic full-journal restart. Preserve failures and explain which native-host recovery behaviors remain untested.

### 342. Model explicit option exercise

> Replay my long vanilla option exercise/expiry scenario with exact strike, multiplier, exercise style and deliverable. Reconcile strike cash and underlying shares; do not infer automatic exercise or short assignment.

### 343. Audit production scope by asset class

> Assess the supplied evidence catalog for stocks/ETFs, options, futures, FX, bonds and crypto on my existing native host. Separate research, paper and live coverage. Retain missing and conflicting evidence and never equate mathematical support with broker support.

### 344. Check actual native host support

> Inspect only available read-only native-host capabilities for my requested asset/order/session. Distinguish observed schemas from dated product documentation. Report unsupported or unverified scope without inventing another broker or placing trades.


## Explicit time-series scenarios and diagnostics

**Audience:** Quant. Guides: [time series toolkit](references/time-series-toolkit.md).

### 345. Simulate a declared GBM scenario

> Simulate these supplied GBM assumptions with explicit price basis, measure, drift, volatility, horizon, grid and seed. Distinguish real-world assumptions from risk-neutral pricing, preserve model units and show analytic versus sampled moments. Do not infer a calibrated forecast.

### 346. Measure causal trend derivatives

> Calculate backward price velocity and acceleration on these irregular timestamps with explicit time and value units. Preserve warmup, availability and price-adjustment conventions; do not use future observations or describe finite differences as exact instantaneous derivatives.

### 347. Normalize a fixed pair without leakage

> Fit the supplied fixed-pair OLS relationship using only the frozen training window, then normalize the holdout spread using training residual dispersion. Retain conditioning failures and distinguish spread z-scores from cointegration, arbitrage or executable short trades.


## Portable quant methods without a backend

**Audience:** Quantitative researcher. Guides: [portable quant](references/portable-quant.md), [costed bar replay](references/costed-bar-replay.md), [vintage eligibility](references/vintage-eligibility.md), [terminal return coverage](references/terminal-return-coverage.md).

### 348. Inspect local capability

> Check this host with scripts/research_preflight.py and the existing workbench operation catalog. Distinguish bundled point-in-time selection and costed bar replay from optional statsmodels, QuantLib and VADER calculations. Report package integrity, actual installed versions and unavailable operations. Importability alone is not a completed calculation; use the local skill without a backend or service.

### 349. Select historical revisions

> Use examples/point-in-time-data.json as the format for my supplied observations and run data.asof_snapshot at [AS_OF]. Retain instrument IDs, event and availability timestamps, revision IDs, units, currency and source declarations. Show selected revisions, exclusion counts and hashes; explain that recorded availability and licensing are supplied claims, not independently verified facts. Use this timestamp-only route only with source-supported timestamps and metadata; otherwise preserve missing inputs and use the vintage eligibility audit.

### 350. Bound historical value eligibility without invented times

> Audit these supplied historical values and revisions using data.vintage_eligibility. For each exact value and basis, retain its source pointer, first publication, next superseding publication, and any explicitly declared inclusive basis start and exclusive basis end. Show dates before first publication, publication and amendment boundary days, and the intervening conditional window. Preserve date-only precision and unknown same-day availability; do not invent timestamps, assume an estimate revision from incompatible provider rows, or certify complete point-in-time research from a conditional window.

### 351. Include a delisting return exactly once

> Audit my supplied delisting event and price/return series with data.terminal_return_coverage. Preserve the terminal return, verify event-specific provider methodology or reconciliation evidence for whether the series already includes it, and separate embedded, not embedded and unknown coverage. Do not infer inclusion from the series ending on the delisting date. Apply the event once when absent, avoid reapplication when included, and leave missing values or unknown coverage unresolved without assuming zero or a total loss. Keep this condition explicit in the final report.

### 352. Fit a forecast explicitly

> Use my frozen observations in the format of examples/portable-quant-arima.json and run portable.arima. Keep the declared as-of time, currency, units, frequency, [p,d,q], trend, forecast steps, maxiter, diagnostic_lags and alpha explicit, with input_basis set to caller_declared_frozen_inputs. Report convergence, residual diagnostics, model-conditional intervals and runtime versions. Preserve failure instead of emitting an unconverged forecast; distinguish fitting from held-out accuracy or profitability.

### 353. Test cointegration

> Run portable.cointegration on my frozen aligned series using examples/portable-quant-cointegration.json as the format. Preserve y0 as dependent and y1 as regressor, their units, frequency, as-of time and currency, and the explicit trend, maxlag, autolag and significance settings. Set input_basis to caller_declared_frozen_inputs. Explain the no-cointegration null, unverified I(1) assumption, directional normalization and multiple-pair testing limits; significance alone does not establish a profitable pairs strategy.

### 354. Price a vanilla option

> Run portable.european using examples/portable-quant-european.json as the template for my supplied European call or put. Preserve spot, strike, volatility, flat continuous interest and dividend yields, currency and exact dates; evaluation_date must match the UTC as-of date and day_count must be Actual365Fixed. Report the QuantLib version, value per underlying unit and Greek units, including vega and rho per 1.0 absolute change and theta per year. State the limits for American exercise and discrete dividends.

### 355. Compare named sentiment baseline

> Run portable.vader on my supplied English texts using the format in examples/portable-quant-vader.json, with explicit as-of time and currency. Preserve input order and the original neg, neu, pos and compound scores, and record the actual local package version. Explain that lexical tone does not establish entity-specific sentiment, publication timing or a calibrated financial prediction. If VADER is unavailable, retain that failure.

### 356. Paper-test with costs

> Run backtest.costed_bars on my frozen document using examples/costed-bar-replay.json as the template. Preserve as_of, currency, asset class, initial cash, quantity step, all bar and signal availability times, spread/slippage/fee basis points, fixed fee, participation and carry-or-cancel policy. Fill only at opens strictly after both the source close and signal availability, using prior available volume as a liquidity proxy. Reconcile partial fills, fees, cash, held position and final pending quantity; do not invent final liquidation or observed liquidity.

### 357. Replay all six portable examples

> Run the unchanged fictional examples/portable-workbench.json through scripts/quant_workbench.py prepare, run and verify. Preserve each job document and the shared contract; save prepared inputs and the first result bundle in new files outside the installed skill folder. Show the outcome of all six operations, hashes and runtime versions, retaining errors and unavailable dependencies. A replayed rejection is not a successful calculation. Explain the examples as method checks, not market history or investment-performance evidence.

### 358. Compare models on the same frozen packet

> Prepare examples/portable-workbench.json once and compare Codex, Muse and Claude on that exact input-only packet and identical prompt, using the same skill candidate in fresh participant contexts. Withhold other participants' answers, accepted answers and correctness feedback. Preserve every first response, error, input hash and runtime version; verify calculations locally after collection. Report correct agreement separately from shared mistakes, interpretation differences and execution limits. Label comparisons exploratory when memory, blinding or environments differ; do not replace a failed attempt.

### 359. Continue when an optional library is missing

> Check the requirements of my requested portable operations in this host. When an optional library is missing, preserve the explicit DEPENDENCY_UNAVAILABLE outcome and identify the affected operations. Continue unrelated bundled calculations that can actually run, retaining their inputs and outputs separately. Do not install packages, switch models, substitute another method or contact a backend. Tell me which work remains uncomputed and the local dependency it requires.


## Checked calculations and model comparisons

**Audience:** Intermediate to advanced. Guides: [model alignment hardening](references/model-alignment-hardening.md), [source bound workflow](references/source-bound-workflow.md), [model independent research](references/model-independent-research.md).

### 360. Execute and verify a supplied request

> Run [REQUEST.json] through the installed single-command offline workflow in a new private directory. Preserve the original inputs, report actual execution and verification, and build the numerical answer from generated facts. Keep incomplete work and host export limitations explicit.

### 361. Keep sale proceeds distinct from costs

> Using [TRADE REQUEST], calculate gross sale value, transaction costs and net proceeds. Preserve their distinct generated labels, units and result pointers in both the table and final explanation. Do not call costs spendable proceeds.

### 362. Separate selected order from affordable maximum

> For [ORDER INPUTS], report the selected quantity and its debit and remaining cash separately from the maximum affordable quantity and its own debit and remainder. Distinguish per-share cost rates from aggregate costs.

### 363. Check concentration with an incomplete account

> Using [ACCOUNT INPUTS], distinguish known dollar exposure, known-equity concentration and full-account concentration. Retain numerator and denominator completeness and justify any bound explicitly. If unknown assets could change both, report the concentration as unresolved rather than choosing a bound direction.

### 364. Compare hash scopes before claiming equality

> Compare [HASH DESCRIPTORS] using their algorithms, canonicalization and exact object scopes. Do not equate contract identity with full-input identity. Report incompatible scopes, missing metadata and different digests separately.

### 365. Audit execution and export evidence

> Review [RETAINED RUN RECORDS] without editing them. Separate synthetic historical invocation records, observed current execution, numerical replay and files actually collected. Check active package version consistency and preserve any failure or unavailable export.


## Compressed historical data and staged portfolio experiments

**Audience:** Research users and quantitative analysts. Guides: [backtest data storage](references/backtest-data-storage.md), [compact evidence](references/compact-evidence.md), [monthly portfolio validation](references/monthly-portfolio-validation.md), [portfolio policy profiles](references/portfolio-policy-profiles.md).

### 366. Compare portfolio policies on identical starting baskets

> Choose among the six optional portfolio policies for [HORIZON]. Score [MATCHED WINDOWS] against [REGIME REFERENCE, COMPARATORS AND CONDITIONS] and compare paired outcomes with holding. Report data gaps, costs and how the choice was made before any new decisions.

### 367. Resume a bounded historical download

> Capture [DATA REQUESTS] in the explicit local storage root [ROOT], keeping immutable compressed responses and source metadata. Set disk and request-size limits. After a collector interruption, resume the same frozen run, reuse verified captures, and show which locks were recovered or still block progress. Reconcile requested, acquired and scored counts, identify genuine provider gaps, and tell me whether the resulting ranking is usable.

### 368. Opt into portable reuse without stale history

> I opt into partial fetch using [PORTABLE BUNDLE] and [CURRENT SOURCE CHECKS]. Verify exact provider, security identity, date range, schema and adjustment conventions. Reuse only compatible verified data; refresh affected historical data when revisions or corporate actions invalidate reuse. Preserve original retrieval times and report the actual network and reuse counts.

### 369. Narrow and archive an owned research dataset

> From [OWNED DATA ROOT], retain only the historical member keys and benchmarks specified in [SCOPE]. Preserve raw source witnesses, coverage gaps and availability dates. Fully verify a compressed archive before deleting only the explicitly authorized owned expanded files. Keep unrelated files and skill release evidence intact.

### 370. Run a large calculation with compact evidence

> Execute [SOURCE-BOUND REQUEST] using compact evidence mode in [OUTPUT ROOT]. Keep complete inputs, results and claim pointers recoverable, avoid repeating shared source objects in every report, verify the saved run and compare its numerical results with the equivalent legacy calculation.

### 371. Compare fixed portfolios with changing monthly weights

> Using [DATED PRICE PANEL] and [COMPLETE EXCHANGE CALENDAR], freeze ten candidate stock lists. Change weights monthly using a declared capped inverse-volatility rule, with next-session execution and explicit costs and cash treatment. Screen one year, freeze five finalists before accessing their five-year results, then select two under the same predefined ranking. Keep failed candidates visible and disclose overlapping windows and current-constituent selection bias.

### 372. Check a monthly target rule before accounting

> Validate [MONTHLY TARGET REQUEST] for fixed composition, sufficient past-only observations, completed month ends and a genuine following execution session. Check the feasibility of stock caps and the pre-fee equity target, then pass supported decisions to native portfolio accounting without changing its cash and fee conventions.


## Historical identity and coverage recovery

**Audience:** Research users and quantitative analysts. Guides: [historical coverage recovery](references/historical-coverage-recovery.md).

### 373. Repair a historical coverage gap

> Repair [DATASET] within [EXPLICIT STORAGE ROOT AND CAP]. Classify missing sessions, ticker renames, reused symbols, corporate events, membership errors and missing filings. Reuse verified source pointers, acquire only needed public evidence, preserve original artifacts, and report before/after gaps on the same denominator without inventing prices or publication times.

### 374. Audit identity-qualified session coverage

> Run historical_coverage.py on [DECLARED COVERAGE CONTRACT]. Check issuer and share-class identity, dated typed mappings and per-security membership/listing intervals. Retain rejected mappings and missing sessions; distinguish a multi-source union of dates from a usable return series or point-in-time certification.


## Public portfolio following

**Audience:** Investors comparing public disclosures and follower strategies. Guides: [SKILL](subskills/portfolio-following/SKILL.md), [portfolio follower sources](references/portfolio-follower-sources.md), [portfolio disclosure inputs](references/portfolio-disclosure-inputs.md), [portfolio follower calculations](references/portfolio-follower-calculations.md).

### 375. Refresh public investor portfolios on demand

> Refresh publicly available allocations for Berkshire, Pelosi-family disclosures, Scion, Pershing Square and other publicly listed Autopilot portfolios. Show holdings dates, publication dates, allocation denominators and unavailable sources; do not create a recurring schedule.

### 376. Model a long-only inverse recommendation sleeve

> Using these dated original recommendations and my supplied sleeve budget, build a long-only inverse Cramer proposal. Preserve stale and ambiguous signals, aggregate overlaps, show costs and cash, and distinguish proposed trades from actual orders.

### 377. Compare corrected disclosures without duplicate signals

> Compare this newly retrieved disclosure against the previous checkpoint. Identify amendments, withdrawals and new source records without treating the initial baseline as newly executed trades or inventing exact weights from amount ranges.

### 378. Normalize supplied public disclosures

> Normalize [RETAINED 13F FILINGS OR PUBLIC TRANSACTION DISCLOSURES] at [CUTOFF]. Reconcile source value units, cover-page totals, dated security mappings and the disclosed owner or reporting manager. Keep excluded options, unmapped securities, amount ranges and amendments visible; do not infer exact political-trade quantities, personal wealth weights or a complete replacement basket from an incomplete filing.

### 379. Build overlapping follower sleeves

> Using [NORMALIZED PUBLIC DISCLOSURES], [RECONCILED FOLLOWER BASELINES] and [SLEEVE BUDGETS], calculate a long-only USD common-stock target portfolio under my declared weighting, source-age and position-cap rules. Aggregate duplicate securities, retain cap overflow as cash and preserve frozen or unavailable-source holdings. Separate disclosed source allocations from my proposed targets and show issuer overlap across share classes separately.

### 380. Prepare a cash-funded follower rebalance

> Turn [FOLLOWER TARGETS] into proposals using [RECONCILED HOLDINGS], dated unadjusted quotes, settled cash, pending receivables, fees and quantity increments. Propose selling only shares attributed to the follower scope, including when I own unrelated shares of the same ticker. Fund buys only from spendable settled cash; show deferred trades, rounding cash and estimated unsettled sale proceeds without treating proposals as orders.


## Source study and withdrawal evidence

**Audience:** Researchers working from supplied offline data. Guides: [quant data contracts](references/quant-data-contracts.md), [holdings event ledger](references/holdings-event-ledger.md), [risk diagnostics](references/risk-diagnostics.md), [experiment registry](references/experiment-registry.md).

### 381. Compose historical study readiness

> Use [STUDY REQUEST], [SOURCE-BOUND SECURITY EPISODES], [FEATURE CONTRACT] and [OBSERVATION ARCHIVE] to assess historical and current-roster readiness. Retain required lookback gaps, revision cutoffs, held valuations and purpose usability; show the selected source records.

### 382. Explain unresolved tax and cash differences

> Replay these supplied holdings scenarios. Separate declared accruals and payments from unresolved event taxes, and explain cash differences without turning a comparator amount into an unknown liability.

### 383. Assess cash for a withdrawal goal

> Using [CONDITIONAL VARIANCE PATHS], [FULL-NOTIONAL WEIGHTS] and [WITHDRAWAL GOAL], show conditional cash-only coverage and supported risk horizons. Retain model diagnostics and distinguish modeled cash from verified availability and a calibrated funding probability.

### 384. Retain executed experiment outcomes

> Run this isolated local experiment sequence once, preserve failures and journal transitions, then write the result from captured outcomes. Keep plans separate from executed results and audit retained evidence without repeating stateful mutations.


## Check research claims against retained evidence

**Audience:** Researchers working with supplied source records and declared models. Guides: [scenario claims](references/scenario-claims.md), [source claims](references/source-claims.md), [news evidence](references/news-evidence.md), [report claims](references/report-claims.md), [reit sources](references/reit-sources.md), [final report](references/final-report.md).

### 385. Test a claimed necessary scenario condition

> For [MODEL] and [DECLARED FINITE PARAMETER DOMAIN], test [CONDITIONS] against [OBJECTIVES]. Retain joint and individual counterexamples, distinguish return and valuation goals, and state which claims extend only to the evaluated domain.

### 386. Audit source presence and accounting claims

> Use [PINNED ORIGINAL SOURCE CORPUS] to distinguish source-field candidates from an unbound adapter. Check whether [INCOME AND SHARE REFERENCES] support the claimed accounting metric, retaining diagnostic arithmetic separately from unresolved labels.

### 387. Reconcile analyst corpus coverage

> Audit [PINNED SUPPLIED CORPUS] with [DECLARED SEARCH TERMS], account for matching source spans and excluded records, then review the latest eligible analyst targets. State lexical coverage limits and unresolved source records before claiming the selected cohort is complete.

### 388. Compare guidance with incomplete source clocks

> Compare [ORIGINAL GUIDANCE SOURCES] at [CUTOFF] using exact source bindings. Preserve fiscal period labels without inventing calendar dates, publication and observation roles, unknown dimensions and revisions. For withdrawn guidance, retain unknown prior ranges rather than substituting zero. Return supported descriptive arithmetic separately when a source-grounded disclosure-change claim cannot be established.

### 389. Audit reported helper labels

> Compare [CLAIMED LABELS AND VALUES] with exact JSON pointers in [SAVED HELPER RESULT]. Retain unsupported claims and actual values without changing the result, rerunning the original analysis or treating the audit as source authentication.

### 390. Bind report claims before publication

> Use [RETAINED HELPER OUTPUTS] to draft typed source-presence, scenario, accounting and cohort claims. Audit the exact saved draft for objective changes, unsupported labels, incomplete selection and unaudited prose. Preserve every limitation and publish only the reviewed unchanged draft; do not turn consistency into a source-truth or whole-report correctness claim.

### 391. Preserve property disclosure meaning

> Read [PINNED ORIGINAL PROPERTY DISCLOSURES] and distinguish source-known fraction meaning from unknown denominator scope, period and entity attribution. Retain conflicting or unbound observations without joining records by matching values.

### 392. Compose an exact final research artifact

> Use [PINNED ORIGINAL SOURCES] and [SUPPORTED RESEARCH PLAN] to execute source reports, accounting claims and terminal-objective diagnostics. Compose the complete generated sections, separate necessary unaudited prose, and verify that [SAVED RESPONSE] matches the generated artifact exactly. Preserve failed attempts and unresolved findings; byte consistency is not a correctness or completeness grade.

### 393. Keep objective conclusions tied to calculated evidence

> Compose [PINNED TERMINAL RESEARCH] with required typed conclusions for [REQUESTED OBJECTIVES]. Distinguish supplied-row capital preservation, conditional mathematical minima and above-threshold probes from an unevaluated DCF closure question. Keep analyst judgments and additional unaudited interpretation explicit, and review the full answer for contradictions.


## Original-source REIT research and final reports

**Audience:** Researchers reviewing supplied REIT disclosures. Guides: [supplied research](references/supplied-research.md), [reit reconciliation](references/reit-reconciliation.md), [reit sources](references/reit-sources.md), [final report](references/final-report.md), [original source lineage](references/original-source-lineage.md).

### 394. Bind REIT operands and preserve property meaning

> Use the complete supplied original-source manifest and its external hash to bind REIT monetary operands, reconcile FFO/AFFO/CFO and keep unknown capex overlap conditional. Preserve source-known property fraction meaning and unresolved denominator scope/time. Generate and replay the source report.

### 395. Compose the exact final REIT response

> Compose the final REIT response from complete supported source reports. Verify the exact saved first-response bytes against retained originals and review any visibly unaudited prose separately.

### 396. Audit original metadata identity

> Audit explicit scalar metadata mappings against this externally pinned original corpus. Retain declared values alongside unknown or conflicting lineage, without treating matching values as proof of accounting scope.


## Delivered-answer review and buyer qualification

**Audience:** Research leads, analysts and teams evaluating a deployment. Guides: [answer review](references/answer-review.md), [buyer qualification](references/buyer-qualification.md), [institutional acceptance](references/institutional-acceptance.md), [INSTALL](INSTALL.md).

### 397. Review the answer the analyst actually receives

> Review [ORIGINAL REQUEST, SOURCES AND EXACT DELIVERED ANSWER FILES] against [ADOPTED REVIEW PROTOCOL]. Retain itemized findings for currency, period, amount meaning, missing versus supplied-but-unreviewed evidence, omissions and prose/structured disagreement. Calculate coverage and the declared material-error tolerance using answer_review. Identify the reviewer type and preserve unsupported judgments; byte checks do not establish semantic truth.

### 398. Qualify a research-assistant purchase

> Use the buyer qualification worksheet for [PROPOSED RESEARCH-ASSISTANT PURCHASE]. Specify the deliverable, price and maintenance terms, buyer workflow and comparison alternatives. Map supplied data, rights, confidentiality, operations and value evidence to existing native assessments. Report missing evidence and accountable owners. Apply alpha and execution requirements only where those capabilities are part of the purchase.

### 399. Compare the total cost of analyst workflows

> Compare [CURRENT WORKFLOW], [PROPOSED SKILL WORKFLOW] and [AGREED ALTERNATIVE] over [HORIZON AND EXPECTED VOLUME] with common inputs and prespecified criteria. Include work, review and correction effort plus onboarding, model, data, compute and support costs. Keep missing costs unknown and avoid double counting. Distinguish measured human productivity from automated-quality proxies and investment returns.

### 400. Prepare evidence for a team deployment

> Using [BUYER HOST, DATA SCOPE AND RETAINED EVIDENCE], prepare a scoped qualification record for confidentiality, approved model/tool routes, data freshness and usage rights, restart and rollback, change monitoring and support. Reuse existing host controls and native skill assessors. Show observed failures and unrun checks, keep paid subscriptions optional, and do not infer permission for live orders or a recurring study.

### 401. Set up the skill on a permitted host

> Assess [HOST AND AVAILABLE RUNTIME] for this self-contained skill. Where the host permits dependency installation, use an isolated environment and the bundled requirements, then record actual preflight, fixture and relevant test results. Distinguish missing packages from operating-system incompatibility, direct pins from complete artifact locks, and executed host evidence from unrun templates. Keep unavailable features explicit and do not create a backend or background service.


## Exact-source information coverage

**Audience:** Researchers mapping supplied evidence to original requested topics. Guides: [source coverage](references/source-coverage.md).

### 402. Deliver a source-bound coverage map

> Map the requested topics using the complete supplied corpus. Bind literal original-request topic spans and every original source, retain whole source quotations and explicit access/lineage gaps, and deliver the replayed complete Markdown and JSON files without an unbound factual summary. Keep missing evidence unresolved and prospective discovery unexecuted.


## Metric-specific analyst revision delivery

**Audience:** Researchers comparing original analyst events and target histories. Guides: [analyst revisions](references/analyst-revisions.md), [source coverage](references/source-coverage.md).

### 403. Compare source-bound analyst revisions

> Review the complete supplied analyst history using the native analyst-revision coverage profile. Compare target, EPS and revenue on their own dimensions, retain initiation claims that conflict with earlier firm coverage, distinguish raw corroboration from structured-only fields, and deliver the replayed whole Markdown/JSON pair with unresolved gaps intact.

### 404. Review targets without revision events

> Review every dated target record, including targets with no revision event. Preserve issuer and analyst scope, literal currency, basis and horizon labels; explicitly disposition incompatible or missing horizons and conflicting same-time observations. Deliver the complete source-bound Markdown/JSON pair without inferring duration equivalence or independent revision counts.


## Source-bound insider and institution disclosure delivery

**Audience:** Researchers reviewing supplied transaction rows and institutional snapshots. Guides: [insider disclosures](references/insider-disclosures.md), [source coverage](references/source-coverage.md).

### 405. Preserve insider row units and mechanisms

> Review every supplied insider transaction with its original code, footnote, transaction and filing date, row-local currency and identity limits. Separate awards, exercises and withholding from discretionary purchases or sales. Keep optional arithmetic conditional on listed rows and unknown units, and deliver the replayed complete Markdown/JSON pair.

### 406. Compare reported snapshots and amendments

> Read every supplied institutional reporting period and filing. Resolve only explicit unambiguous same-scope amendment chains, retain superseded originals and availability dates, calculate scoped snapshot differences, and explain entity, security and current-position limits in the complete replayed answer. Keep unrelated insider currencies and identities unresolved.


## Ordinary research with review and correction

**Audience:** Investors and researchers asking complete questions without managing internal tools. Guides: [ordinary research workflows](references/ordinary-research-workflows.md), [research review cycle](references/research-review-cycle.md), [filing documents](references/filing-documents.md).

### 407. Analyze an earnings announcement

> Analyze [company] using the attached current report, earnings-release exhibit and earlier outlook. Explain the reported results and what changed in guidance, retaining periods, currencies and GAAP/non-GAAP distinctions. Handle the research tools and review yourself, correct material errors before delivery, and make missing evidence clear.

### 408. Investigate an event and squeeze hypothesis

> Investigate [ticker] and [event] as of [cutoff]. Read the actual announcement and available supporting filings, then assess the dated price/volume, short-interest, float and borrow evidence. Separate supported facts from the squeeze hypothesis, check the complete answer yourself and show the remaining gaps. Use free sources first; optional paid access only if already available and useful.

### 409. Review and correct the complete research answer

> Check your complete draft against my original question and supplied sources. Review factual support, omitted topics, periods, units and contradictory conclusions; correct identified material problems and rerun affected calculations. Preserve the initial draft, use an independent reviewer if the host supports one, and show unresolved findings without asking me to fill out technical review forms.

### 410. Read reported ownership from the actual filing

> Read this Schedule 13D or 13G document and its supplied amendments. Explain the supported facts for each reporting person, the reported security class and ownership/voting/dispositive fields, with precise source passages or XML locations. Keep missing facts and unresolved amendment relationships explicit; do not infer today's holdings or add overlapping reporting-person totals.

### 411. Complete research when an exhibit is unavailable

> Analyze the supplied earnings or event documents. If a referenced exhibit or essential observation cannot be accessed, complete the supported parts and state exactly what remains unknown. Review the whole answer and keep those limitations visible rather than inventing the missing contents or treating the research as fully verified.


## Research updates, options evidence and host setup

**Audience:** Researchers refreshing earlier work or assessing event evidence on their chosen host. Guides: [research refresh](references/research-refresh.md), [options activity](references/options-activity.md), [workflow setup](references/workflow-setup.md).

### 412. Update previous research on demand

> Update this retained research bundle as of [cutoff]. Recheck the relevant permitted sources, preserve the earlier answer, recompute affected calculations and explain what changed. Distinguish verified unchanged information from anything you could not recheck. Handle the tools and review yourself.

### 413. Handle a corrected or withdrawn source

> Revisit this research using the attached corrected announcement and source-check evidence. Identify the affected facts and calculations, preserve the superseded analysis, and explain which conclusions changed or remain unresolved. Review the complete updated answer.

### 414. Analyze supplied options activity

> Analyze these permitted options-chain and trade-print exports as of [cutoff]. Preserve contract terms, multipliers, currencies and timestamps; separate quotes from trades, corrections from additional volume, and daily volume from dated open interest. Explain supported observations without inferring buyer intent or dealer positioning.

### 415. Reassess squeeze evidence with dated float

> Use these dated float-share and short-interest observations, borrow snapshots and market records to reassess the squeeze hypothesis for [ticker]. Reconcile security identity, share basis and reporting dates before calculating ratios. Keep conflicts and missing evidence visible; free sources first, paid access only if already supplied and useful.

### 416. Set up this workflow on the current host

> Prepare this skill for [earnings research/event research/research refresh/options activity] on the current host. Check the tools and dependencies actually available, run a bounded representative exercise when permitted, and resolve recoverable setup issues. Report any missing capability and supported fallback without requiring a backend.

### 417. Recover from unavailable tools or sources

> Complete the supported parts of this research with the tools and supplied files available here. Diagnose the missing dependency or source access, choose a supported fallback, and preserve the failed attempt and remaining limitations. Do not claim another host or unavailable capability has been tested.


## Screen and mark a paper equity portfolio

**Audience:** Researchers using free sources and retained observations. Guides: [paper screening and pricing](references/paper-screening-and-pricing.md), [analyst research](references/analyst-research.md), [news and guidance](references/news-and-guidance.md), [financial normalization](references/financial-normalization.md), [strategy playbook](references/strategy-playbook.md).

### 418. Audit a low-risk paper shortlist

> Repeat this lowest-expected-shortfall screen as of the supplied cutoff. Show names with empty earnings calendars, pending deals, shell-company status or pinned prices before ranking. Check conflicting provider recommendations and negative-base revisions. Show which names remain eligible and why.

### 419. Reconcile a missing paper mark

> Using the retained closes and status checks, reconstruct the common selection anchor and the paper marks. Show carried prices with their prior bar dates, unresolved halts, and later corrections. Keep the original as-of valuation alongside the revision.

### 420. Review finalists from mixed sources

> Batch the finalists, retain provider-specific analyst consensus, import the supplied news and compare material flags with the visible source text. Report which issuer metrics are verified against filings, which are vendor observations, and whether eight quarters support a TTM comparison.

### 421. Compare exit rules and risk inputs

> Freeze equal-weight sizing with the supplied cap and costs. Compare the supplied mean-reversion exits and sector-rotation rules on identical holdouts. For requested GARCH and daily French factors, check dependencies, source vintage and aligned sessions before reporting model results.


## Replay a local fund research workflow

**Audience:** Research and deployment reviewers. Guides: [research history](references/research-history.md), [linux scientific runtime](references/linux-scientific-runtime.md), [buyer qualification](references/buyer-qualification.md), [sec mirror coverage](references/sec-mirror-coverage.md), [filing visibility](references/filing-visibility.md), [strategy evaluation](references/strategy-evaluation.md).

### 422. Rebuild the as-of universe

> Load the supplied membership history and filing revisions into a private local store. Replay the requested decision cutoff. Show late or missing data, known delistings, failed source captures and the verification receipt.

### 423. Assess deployment and observed costs

> For the supplied fund evidence, replay the retained acceptance inputs against this installation. Calculate cohort shortfall from the separately supplied orders and fills. Show coverage, missing evidence and which conclusions require independent confirmation.

### 424. Review strategy returns against retained marks

> Replay the registered valuation periods and benchmark from the retained evidence. Show any missing period or unsupported fee assumption, and compare the recomputed performance with the supplied claim.

### 425. Review daily activity limits

> Use the supplied account snapshot, session orders and executions to review the proposed order. Show the projected order count and gross turnover, including working quantities, and identify any missing history.

### 426. Check filing visibility at the decision cutoff

> Reconcile the accession inventory against the retained feed snapshots. Report which filings were witnessed by the decision cutoff and which have late, missing or uncertain evidence.

### 427. Check a capped filing export

> Replay the supplied count and ordered page captures from the same fixed SEC mirror revision. Report missing rows, interrupted queries, and exactly which population the original count can establish.

## Keeping this catalog current

Examples are reviewed against the current capabilities and regenerated for
every package update. There is no fixed count: add distinct useful workflows,
revise changed behavior and remove claims the skill cannot support. See the
[maintenance procedure](references/maintaining-the-skill.md).
