# Strategy catalog, coverage and test records

Use the catalog to identify a reusable rule and its exact version before assessing a requested universe. A value factor, the VQM composite that uses it, and an allocator applied to the resulting stocks answer different questions. The catalog identifies each as a component, signal, screen, portfolio, policy or benchmark. A dated private strategy may use several catalog entries. Retain that campaign's original identifier and evidence when mapping it. An alias in the catalog applies to a specific variant and version.

## Discover a definition

Run these commands from the skill directory. They use the local Python standard library.

```sh
python -B scripts/strategy_catalog.py list
python -B scripts/strategy_catalog.py show close-high-252 --version 1.0.0
python -B scripts/strategy_catalog.py verify
```

The [strategy definitions](../profiles/strategy-catalog-v1.json) record the hypothesis, rule, data contract, version, guide and applicable executable entry point. The guide and referenced profiles supply details such as lookback, skip, peers, ties, weights and trade cadence. A signal-only entry deliberately leaves portfolio construction to a registered test. `implemented` identifies bundled calculation logic. `specified` can describe a defined rule awaiting an implementation. `draft` identifies an economic hypothesis with unresolved choices. Only implemented variants can carry scored observations in this version of the helper. The search inventory and scoring status contain no performance ordering.

The price and annual-filing rankings, VQM and its component scores, expected-shortfall and analyst screens, technical trading baselines, six portfolio policies, equal weighting and disclosure followers appear separately. The insider breadth rule and the three news rules identify the exact observation used. Issuer disclosure, headline, excerpt and permissioned full text have different coverage and information content. Size, dividend yield, growth, gross profitability, low beta and other research proposals retain their implementation status.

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

## Preserve a published version

The definition digest covers the expanded rule and data contract including the canonical JSON hashes of named profiles. The implementation digest uses the existing portable workbench identity across the package manifest, Python helpers and JSON resources. An unrelated package upgrade can therefore change the implementation digest. Replay an old trial with its retained package and manifest. The digest establishes software identity, while evidence of actual execution and predictive performance belongs to the trial.

Add a new variant or version when formulas, component/gate definitions, sources, weights or timing change. Retain earlier records in the catalog. For a release, run `python -B scripts/strategy_catalog.py check-history PRIOR-CATALOG.json` against the previous verified catalog to detect reassignment or removal of an existing definition/version. Run `verify` on the new package to check guides, implementation files and pinned profile semantics. The version-history check needs the independently retained prior input and cannot by itself detect every change in the behavior of executable code.
