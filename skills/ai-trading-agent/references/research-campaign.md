# Reproducible research campaign (v4.1.1)

New runs first lock the explicit mandate through [research-handoff.md](research-handoff.md).
That helper also enforces current primary-release evidence and final order. Do not
publish a discretionary replacement list as the skill's computed selection.

Read this first for ranked fundamental stock requests, including “top N buys.”
Intraday retains its registered signal/bar workflow: a daily fundamental queue is
not a day-trade entry signal. The requested count and holding period are configurable.

## Two distinct outputs

**Official research candidates:** execute the public acquisition/scoring helpers
below. Publish `research_candidates` in its exact order with coverage, gaps and
the `VENDOR_APPROXIMATION_NOT_FILING_VERIFIED` label. Models cannot replace these
members with preferred, familiar or already-reviewed stocks. These are research
priorities, not Eligible, Strong Buy or validated investment recommendations.

**Investment eligibility:** use the existing primary, normalization, event,
exact-horizon and risk procedures in queue order. The strict `vqm-fundamental`
schema-2 route remains unchanged and is reported separately. Vendor facts cannot
satisfy primary evidence by relabeling. If none clears the bar, say so. A candidate
overlap pass is not agreement on ten recommended buys.

The public queue is a named, shipped strategy stage, not an improvised fallback.
It retains the corporate/financial Value/Quality/Momentum formulas and equal family
weights, with a distinct vendor accounting/taxonomy contract. Banks and equity
REITs without specialized capital/FFO inputs remain explicitly unranked. Attempt
every universe member, including missing-data cases; report the scored subset.
Do not claim a complete index-wide investment ranking when some members are missing.

## Executable workflow

### Explicit offline runs

An offline task must not call a network acquisition helper merely because its
transport happens to work. `--universe-only` still downloads membership for a
preset such as `sp500` or `us-listed`; it is not an offline switch.

The host/capture harness can enforce this collector's declared run boundary by
setting `AI_TRADING_NETWORK_MODE=offline` in every child process and retaining
that setting in its command receipt. The collector rejects network-capable CLI
and imported entry points with `NETWORK_DISABLED_BY_RUN_CONTRACT` before a
request. Invalid values fail closed. No CLI flag overrides the environment.
The unset or explicit `online` value preserves existing acquisition behavior;
it does not itself authorize network access contrary to the user's task.

Offline `--universe-only --universe <retained-local.json>` and membership-only
resume remain local operations. Missing supplied membership remains missing;
do not switch to a preset to fill it. Parsers and other local calculations remain
available. This guard covers this collector and inherited subprocess context,
not arbitrary programs or malicious environment changes. It is not an OS
network sandbox; record actual host isolation separately.

On resume, the original research contract remains frozen for source/checkpoint
identity. Its network mode and acquisition label describe the original run,
not the current attempt. `resume-receipt.json/attempt` records the current mode,
requested scope and acquisition path; completed snapshots repeat these under
`acquisition_attempt` and label `contract_role` explicitly. Provider-job and
reused-checkpoint counts describe execution, not the number of HTTP requests.
An online full resume after offline membership preparation may acquire missing
provider components; an offline membership-only resume cannot acquire them.

Choose a unique output-directory path outside the skill, but do not create that
directory: the collector creates it and rejects an existing path. Create its
parent if needed and save the exact user prompt in a separate UTF-8 file outside
the output directory, without previous picks, scores or model output. Use the actual timezone-bearing
decision time. Both models must resolve to the same last completed XNYS close,
universe, horizon descriptor and exact prompt. The contract is saved before fetching.

```text
python scripts/research_preflight.py
python scripts/public_research_fetch.py --output /outside-skill/run-A --decision-at <timezone-bearing-now> --hold P1Y --prompt-file /outside-skill/prompt.txt
python scripts/public_research.py rank /outside-skill/run-A/snapshot.json /outside-skill/run-A/result.bundle.json --count <requested-count-or-finite-universe-size>
python scripts/public_research.py verify /outside-skill/run-A/result.bundle.json
```

`P1Y` is an example, not a fixed default or a maximum. Resolve the actual holding
clock through `horizon_review.py`; the public helper only records the descriptor.
No output count is hard-coded. Keep absent `count` and pure-ranking `capital` null
in the locked mandate. The scorer CLI still takes a positive display bound: for
an unbounded request use the frozen universe security count (at least one), not an
invented selection target. `research_handoff.evaluate` applies that bound itself
and distinguishes exhaustive review from meeting a user-specified count. With no
earnings instruction, the lock documents `allow_with_disclosure`; unknown risk and
early-exit preferences remain `unspecified`, not inferred constraints.
Follow [the mandatory universe rule](../SKILL.md#mandatory-default-stock-universe).
An unspecified stock universe requires the full `us-listed` membership; an
analyst-news shortlist, output count or time pressure cannot replace it. Preserve
applicable user-scoped overrides and record their source instruction. Announce
the default without asking; require explicit user agreement before narrowing it.
Incomplete acquisition remains incomplete rather than a smaller completed screen.

New runs default to `--universe-preset us-listed`:
all U.S. exchange-listed stocks including listed ADRs. For an explicitly requested
S&P 500 screen add `--universe-preset sp500`. These presets are mutually exclusive
with `--universe`. Other universes can use `--universe` with a dated
JSON object containing `universe_id`, `source`, and `rows` of `symbol`, `issuer_id`,
`name`. Read `profiles/public-vqm-discovery-v1.json` before using its results.

The default adapter joins Nasdaq Trader's Nasdaq-listed and other-exchange-listed
directories, validates their schema and creation date against the last completed
session, and preserves raw records and exclusion reasons. It includes every listing
exchange code without a fixed whitelist, flags ambiguous instruments and requires
provider EQUITY confirmation before scoring. Current directory coverage is not
certified historical membership. Issuer names are provisional identities; reconcile
share classes and ADR ratios during primary review. Fund, test, preferred, warrant,
right, bundled-unit and debt records stay in the inventory, outside the stock queue.
Use `--universe-only` to inspect membership without requesting financial data; this
does **not** constitute a completed stock screen. `--resume` retains the frozen
universe and completed per-security checkpoints, including after an interrupted
collection. An explicit changed universe on resume is rejected; start a new run.
If collection stopped on a component-store lock, resume the frozen run, inspect
its recovery receipt, and reconcile requested, acquired and scored counts before
using a ranking. See [component-store recovery](backtest-data-storage.md).
New-date runs collect all components by default. Explicit user opt-in can use
[partial-fetch](partial-fetch.md) with a supplied verified parent bundle and
current retained source-index checks. It never silently discovers a host's cache
or reduces the current universe to previous winners. Resume and partial fetch
cannot be combined: resume preserves the original contract and source times.

The S&P preset retains fresh constituents and its official SPY fund-proxy check.
For every stock in the chosen universe the adapter obtains Yahoo quarterly
statements, quotes and history. Obtain estimates and
numeric EPS trends during the ordered candidate review; neither enters this score.
Review membership differences, fund residuals, provider errors and actions.
Raw Close is used for price/ADV, Adj Close for 252/21 momentum, with auto_adjust
and repair both false. Market cap/EV are explicitly vendor proxies. Publication
timing and restatements are not certified: this is not a historical backtest.
Use current internet acquisition, not an old Claude test or cached ranking.
For user-requested research retention, follow [research-memory.md](research-memory.md):
preserve old evidence and reuse verified unchanged primary facts while refreshing
time-sensitive inputs and recomputing the full ranking under a new contract.
Report directory inventory, included stocks, unresolved classifications, acquired,
ranked and reviewed counts separately. Do not describe a partial public-VQM ranking
as the best of all listed stocks: non-USD financials, missing history and specialized
accounting remain explicit gaps. A large universe can require a lengthy acquisition;
preserve provider rate limits and resume rather than substituting an index.

Version 4.1 changes membership acquisition and adds security-type gates; factor
weights/formulas are unchanged. Old bundles keep their original code/hash contract:
replay them with their saved scorer version, never rewrite hashes to make them pass.

If dependencies/provider access fail, retain the incomplete run and exact error.
Do not fabricate data, infer missing zeros or invent a replacement score. A source
or profile change requires a new disclosed contract. Shared-data replay remains
a different test from independently acquiring public data. The adapter spaces
requests and retries a rate limit once after a one-minute backoff. A repeated
limit pauses further requests. Resume this same run later with `--resume`, the
same prompt, hold and decision-close convention. It retries failed components
only and writes a new `retry-NNN/snapshot.json`, preserving the old snapshots.
Rank that new snapshot into a new result file. A pull with an unresolved acquisition
error that could affect ranking cannot pass the overlap test even if its partial
lists happen to match. Financial failures for a security already excluded by a
successful but insufficient price-history response are retained and disclosed but
do not block comparison: no financial value could make that security rankable.
Failed or empty history requests always block. A successfully acquired statement with missing accounting fields remains
an explicit scoring exclusion, distinct from a failed provider request.

## Optional history-first acquisition

For a large new public-VQM run, `--history-first` is an optional request-saving
mode. The default still requests all five components. This option retains the
entire universe and attempts fresh company info and full price/action history
before financial statements. It omits fresh income, balance and cash-flow
requests only when a successful, nonempty, structurally valid price response
fails the scorer's exact `MISSING_HISTORY_SESSIONS` check. The current profile
cannot rank that security regardless of its financial statements. A failed,
empty or malformed price response does not qualify for the omission.

```text
python scripts/public_research_fetch.py --output /research/new-run --decision-at <timezone-bearing-now> --hold <actual-hold> --prompt-file /research/prompt.txt --universe-preset us-listed --history-first
```

Skipped components have explicit `not_requested` provenance and a retained
history/profile receipt; they are not current financial observations or provider
failures. Previously successful same-run components and valid explicit
partial-fetch reuse are preserved. Report financial-coverage omissions alongside
the normal exclusions and gaps. This mode does not establish investment
eligibility or reject a company's investment thesis.

Collection mode is part of the frozen acquisition contract. Resume with the same
mode and original decision time; do not change a running collector or upgrade its
code mid-run. Resume continues to retry failed components without replacing
successful checkpoints. An omitted mode in a legacy contract means the original
full-financial collection, subject to the existing code-hash compatibility check.

More workers alone cannot remove the shared component-call spacing. Keep the
documented provider retry/backoff and pause behavior; do not use parallelism,
account changes or proxy changes to bypass a provider limit. Logical component
calls can contain several HTTP requests inside the provider library, so distinguish
component counts from measured network calls and wall time. Do not promise a
speedup without a matched measurement. Larger reductions may require supported
provider batching or the existing source-checked portable partial-fetch route;
hidden model memory, a TTL or an unchanged quote is not such evidence.

## Common review coverage and definitions

Review the computed queue in order, beginning with the requested candidate count.
Keep a coverage register linking each issuer to latest filings/releases, normalized
earnings/cash flow, balance sheet, value traps, analyst evidence, numeric revisions,
events, horizon valuation and risk. Retain sources, periods, calculations and gaps.
`public_research.review_frontier` exposes skipped higher-ranked names. For a separate
eligible comparison, continue down the queue when a candidate fails an evidence
gate. Never silently backfill the official research list or equate unreviewed
companies with rejected investment theses.

Use `scripts/research_report_checks.py` on the report's numeric claims:

- Derive P/E from the displayed price and exact EPS period/basis. Do not call
  vendor forwardPE that quotient. Next fiscal year is not automatically NTM.
- At selection and rebalance use the [executable earnings exclusion](evidence-semantics.md#earnings-exclusions-for-a-paper-screen)
  for an adopted event gate and the [corporate-action and range screen](screening-and-value-traps.md#a-lowest-es-or-low-volatility-equity-screen)
  before lowest-ES ranking. Retain excluded names and their reasons.
- Use the [provider EPS and recommendation signal](analyst-research.md#screen-a-finalist-list-for-provider-eps-revisions-and-rating-mix)
  for adopted 30/90-day revisions and a non-vacuous favorable recommendation mix.

- Numeric EPS revisions compare the same fiscal bucket now and 90 days earlier.
  Analyst target changes, ratings and company guidance are separate measures.
  With a nonpositive base, retain the signed change and no percentage.
- Label revenue/EPS/FCF growth and EBITDA/operating/net margins separately.
- Confirm event dates against issuer announcements first, then regulatory sources;
  vendor estimates remain estimates. Retain URL, publication date and checked time.
  New primary confirmation supersedes an estimate for that event.
- For terminal scenarios declare the financial period, accounting basis and
  whether the exit multiple uses trailing/current/forward earnings at exit.
  A later earnings year is not automatically better. Checks validate arithmetic,
  not the economic merit of chosen multiples or cash-flow assumptions.
- If all valuation cases show gains, include a separately justified adverse price
  sensitivity. Lower AFFO/FCF yields mean multiple expansion, not a valuation
  stress. Keep distributions, dilution, leverage and costs explicit; no case is
  a guaranteed floor or an estimated probability without independent evidence.

Narrative discretion belongs in explanations and labeled alternative views. If
the user explicitly requests discretionary final stock selection, comply and
label it separately; it carries no 80% promise. Do not tune the scorer after seeing
either model's picks. “Maximum gain” and “strong recommendation” do not authorize
invented expected returns or unavailable Strong Buy confidence.

## Muse/Codex acceptance test

Give each model the complete skill, exact prompt and common cutoff convention.
Each independently acquires public inputs and executes these same helpers. Keep
the first model's picks hidden until the other has frozen its result. Obtain the
original bundle, acquisition receipts, command/exit evidence and model/version
when available. A repeated ticker list is not proof of execution.

```text
python scripts/public_research.py compare /outside-skill/codex/result.bundle.json /outside-skill/muse/result.bundle.json
```

Comparison replays both bundles, rejects different mandates/universes/profiles,
and requires two complete requested-length unique-issuer lists. Overlap is shared
issuers / requested count, with an acceptance target of 0.80. It reports scores,
exclusions, exact-order agreement and whether the input hashes are identical.
Actual execution/source receipts must establish independent acquisition; different
hashes alone do not. Short or empty lists cannot pass.

Report numerical candidate overlap, agreement on evidence/eligibility decisions,
and investment-performance validation separately. None of these implies the others.
A passing run proves its measured result for that date and contract, not future
80% agreement, predictive accuracy, or ten Strong Buy recommendations.

## Mandatory default stock universe

For an open-ended stock-discovery or stock-pick request, if the user has not
specified a universe in the current request or applicable conversation instructions,
you MUST use **all U.S. exchange-listed stocks, including U.S.-listed foreign
ordinary shares and ADRs**, with `--universe-preset us-listed`. Apply this default
without asking the user to choose a universe. State it briefly before acquisition.
The existing collector already uses this preset by default; pass it explicitly
for a new run so the invocation and retained universe evidence are unambiguous.

Terms such as "hottest", "best", "today", "analyst picks", "undervalued" and
"positive sentiment" describe selection criteria or timing; they do NOT authorize
a smaller universe. A requested output count (one pick, top five, etc.) is NOT an
input-universe limit. Do not substitute S&P 500, recent analyst actions, news-search
results, familiar names or a fixed finalist list for the default discovery universe.
Analyst/news searches enrich candidate review; they do not define membership.

A user-specified universe takes precedence: for example S&P 500, a sector, a
portfolio or a supplied list. A request to analyze named stocks is scoped to those
stocks and does not trigger a full-market scan. Preserve an applicable earlier
explicit scope until the user changes it. Document the instruction supplying any
nondefault scope; do not attribute an assistant-selected shortcut to the user.

Runtime cost, missing dependencies, failed feeds, rate limits or incomplete data
do NOT authorize narrowing the universe. Repair or resume feasible acquisition
and report the actual limitation. If narrowing would help, obtain the user's
explicit agreement before using it as the discovery scope. A labeled convenience
shortlist is still not a substitute for the requested screen. Preserve checkpoints;
an incomplete run must not claim a market-wide winner or a completed comparison.

Retain the universe preset/identity, dated membership evidence and attempted,
scored and unscored coverage. Report multiple share classes, unique issuers,
exclusions and missing data. Universe membership is not the same as scoring
coverage; sector-input gaps do not remove members or imply an investment rejection.
This default is exchange-listed equities, not every security traded in the U.S.:
OTC, funds, preferreds and other instrument types require an explicitly appropriate
scope and workflow. There is no fixed top-N or mandatory finalist list length.

## Recover Yahoo statement gaps with free SEC filings

Use the EDGAR fallback when a frozen public Value, Quality and Momentum screen
has missing Yahoo financial statements and the requester wants a filing-backed
comparison. Retain the original snapshot or verified ranking bundle. The
comparison keeps its roster, issuer grouping, decision clock, price history
and factor formulas. Source the two nightly archives through the existing
[SEC bulk workflow](financial-normalization.md#research-a-set-of-finalists).
Use a retained SEC ticker/exchange table that was available by the decision
time. Supply its actual timestamp, including the offset. A current table does
not establish a historical ticker mapping.

Run the following from the skill directory. Replace paths and ISO timestamps
with the corresponding evidence and choose a new private output directory.

```text
python scripts/edgar_vqm.py rank FROZEN_RANK.json TICKER_EXCHANGE.json companyfacts.zip submissions.zip NEW_OUTPUT --identity-as-of IDENTITY_TIMESTAMP
```

If a frozen bundle names an earlier scorer, provide `--historical-scorer PATH`
with the original published `scripts/public_research.py`. The helper checks
its hash and verifies that the current baseline reproduces the entire original
result before comparing scores. A raw snapshot can be used directly when
there is no archived result to verify.

The default `--scope empty-statements` measures recovery of empty financial
statements. Use `--scope all-statement-gaps` for a separate run when the
request also covers missing cells in statements Yahoo returned.
Read the original and revised issuer counts and candidate lists in
`NEW_OUTPUT/report.json`. Count shared classes as one issuer and show rank
changes among previously scored peers. Document which filings supplied
eligible financial inputs and which exclusions still apply. SEC statements
cannot supply a missing history of exchange prices. Corporate cash flow needs
operating cash flow and comparable gross capital spending for each required
quarter. Keep narrower measures, cumulative periods without a supported
quarter derivation, ambiguous mappings and information published after the
cutoff out of the score. For a missing balance sheet, use comparable reported
debt or common equity only when the filing supports the lease or preferred
stock treatment. An omitted balance does not establish zero.
The result uses the disclosed mixed-source policy.

With only a Yahoo acquisition-error summary, use the same archives to measure
filing coverage. This mode needs the original decision timestamp.

```text
python scripts/edgar_vqm.py probe ERROR_SUMMARY.json TICKER_EXCHANGE.json companyfacts.zip submissions.zip NEW_OUTPUT --identity-as-of IDENTITY_TIMESTAMP --cutoff DECISION_TIMESTAMP
```

Report the number of error-list tickers, resolved SEC issuers and qualifying
cash-flow histories. A filing can disclose annual cash flow, semiannual
figures or non-USD amounts without supplying four comparable USD quarters. An increase in scored issuers requires the full ranking
input and replay. [SEC company facts and submissions](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

## Repeating a paper stock screen

Before ranking or rebalancing, freeze the universe, information cutoff, event window, holding period, expenses, and source fallbacks. Check the [common anchor and daily marking policy](paper-screening-and-pricing.md). Resolve incomplete calendars, review pending corporate actions and price pinning before a low-risk rank, then apply the requested [analyst checks](analyst-research.md) and [filing review](financial-normalization.md). Carry each exclusion and source limitation into the decision record. An earlier common price date does not move the decision timestamp, the forward event window, or the information available at selection.
