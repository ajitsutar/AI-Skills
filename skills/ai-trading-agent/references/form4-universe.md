# Rank net insider buying breadth

Use this workflow to compare direct reported insider purchases and sales across a dated common-stock universe. It runs on demand with Python's standard library. `insider-net-breadth` v1.0.0 ranks common share classes by the number of distinct net-buying officers/directors minus distinct net sellers. Equal scores sort by symbol. The output supplies issuer-level evidence and individual scores. Portfolio selection, weights, rebalance timing and any performance test are separate choices. [Strategy catalog](strategy-catalog.md)

## Run and reproduce

From the skill directory, run the fictional source example with a new private output directory outside the skill:

```sh
python -B scripts/form4_universe.py import examples/form4-universe-fictional.json examples/form4-universe-sources PRIVATE_BUNDLE
python -B scripts/form4_universe.py replay PRIVATE_BUNDLE
```

The example's one officer buys ten and sells three shares of common stock. The class receives +1. Additional purchases by the same officer within the window leave that owner's contribution at +1 while their net shares stay positive. Reported transactions, including separately filed same-day lots, remain visible. Zero net shares contributes zero.

For a current run, prepare a request with the same fields, set the private `AI_TRADING_SEC_USER_AGENT` environment variable to an identifying client/contact header, then invoke:

```sh
python -B scripts/form4_universe.py capture REQUEST.json NEW_PRIVATE_BUNDLE --max-requests 2000
```

The optional request budget counts network attempts. One sequential process works from each issuer's SEC submissions endpoint, including declared historical pages whose date ranges overlap the requested window. It deduplicates accessions, follows eligible Forms 4 and 4/A to raw primary XML in the SEC Archives and removes the SEC viewer prefix. Every requested source has a URL, outcome and byte fingerprint when acquired. Denied sources, exceeded budgets and unavailable pages leave coverage open. Capture uses a local shared request lock across runs under the same OS user and temporary directory, spaces requests by at least 250 ms and stops the affected host on a 403 or both SEC hosts on a 429. Coordinate with other software using the same outbound network. This workflow performs no background polling. A fresh output directory preserves earlier evidence on a retry. [SEC access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) · [Submissions API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

The request contains the offset-aware `as_of`, a `universe_id`, a `timing_basis` and one member per distinct ticker. For each member, supply the exact as-of spelling and `security_titles` for that class. Include dated `issuer_cik` and `identity_on` when known. Dated identities must precede the decision date by 1–365 days. With no supplied CIK, the workflow checks the SEC issuer directory. For an older decision use a retained directory and a matching `identity_snapshot` with `sha256` and offset-aware `observed_at`. A directory captured after the cutoff cannot establish an earlier identity. The filing's issuer CIK and the matched class title control assignment. Include explicit `excluded_security_titles` to identify other known classes. Ambiguous eligible titles, including an unmapped other class, withhold affected scores. Retain the source of each title and identity mapping. [SEC identity fields](market-sources.md)

## Availability and coverage

Both modes examine reports with SEC filing dates in the 90 complete New York calendar days immediately preceding the decision date. This date window deliberately excludes all same-day filings. A late-reported transaction enters by its filing date. The method does not use the transaction date to make a disclosure available earlier.

* `reported_filing_day` reconstructs from filing dates. Its former-date results are retrospective estimates. The original dissemination instant is unknown. A retained issuer submissions page needs an observation reaching the cutoff date or a subsequent filing on that page to demonstrate temporal reach. An imported frozen page can be bound to its observation with `inventory_snapshots`, keyed by the exact main page filename with `sha256` and `observed_at`. Do not infer the observation from the local file modification time.
* `witnessed` additionally requires a retained public observation at or before the exact decision cutoff for each inventory page and filing used. Pass `--witnesses FILE.json` on import or capture. The object has `inventories` keyed by page filename, with `sha256`, `observed_at` and `covered_through`, and `filings` keyed by dashed accession, with `sha256` and `observed_at`. An inventory witness must reach at least the start of the decision date in New York and precede the decision. A filing witness must follow any known acceptance time and match the actual XML bytes. Retain independent support for these declarations. Hashes prove byte equality; an acceptance timestamp alone does not prove public visibility. [Filing visibility](filing-visibility.md)

`import` reads SEC-shaped input files locally. Use `CIK##########.json` for each issuer's main submissions JSON, exact SEC basenames for historical pages, `ACCESSION.xml` for each body (with dashes), and optionally `company_tickers_exchange.json` for a dated directory. Archive original provider captures when normalizing another source to this shape. Replay reads the bundled sources and request, verifies the recorded hashes and recomputes the saved result without network access. Keep the entire bundle and its externally recorded manifest hash.

A `no_filings` zero means the temporally covered issuer submissions inventory has zero in-scope filings. `no_qualifying_transactions` means the reviewed filings have zero qualifying transactions. A `scored` zero can arise from buyers and sellers balancing. `partial` carries a null score, with dates, input pages and specific reasons. The issuer submissions source can contain omissions or later corrections. A well-formed local census cannot establish complete original dissemination.

## Row and amendment policy

Rank direct ownership in Table I only. Require matching P/acquired or S/disposed codes, officer or director status and positive reported share quantity. Count signed shares by reporting-owner CIK within a single eligible class. Preserve awards, tax withholding, exercises, indirect and derivative transactions as outside the rule. A multi-owner filing with a qualifying transaction and ambiguous row attribution withholds the affected score. A filing's plan flag is preserved at filing level. SEC code P or S can represent either an open-market or a private transaction. These codes do not establish motive or a discretionary trade. [SEC Form 4 instructions](https://www.sec.gov/files/form4.pdf)

The default for an in-window 4/A with unresolved economic effect is an unranked issuer. A single quantity correction can be applied when the source form identifies the original filing date and exactly one original row matches the corrected owner, mapped class, transaction date, direct/indirect status, code and direction. Supply one `amendment_links` row with `original_accession`, `original_row`, `original_sha256`, `amendment_accession`, `amendment_row` and `amendment_sha256`. Both relevant filings must be in the window, the original date must precede the amendment date, and the amendment must contain exactly one transaction row. Row indexes refer to the retained parser's zero-based Table I rows followed by derivative rows. A competing, chained or same-date change, partial row mapping or cross-window original leaves the issuer unresolved. No correction changes an earlier cutoff.

## Compare historical inventories

```sh
python -B scripts/form4_universe.py check-quarters PRIVATE_BUNDLE 2025q1_form345.zip 2025q2_form345.zip
```

Use the original SEC quarterly Form 3/4/5 ZIP files for the applicable date range. The checker reads `SUBMISSION.tsv`, restricts to Forms 4 and 4/A, dated issuer CIK and the replay's filing-date window, then reports accessions in both sources and each side's unmatched accessions. Include adjacent quarterly editions when filings at a quarter boundary may have entered a later posting. Missing editions and disjoint populations can yield mismatches. A quarterly ZIP supports a retrospective completeness check. It does not authenticate intraday availability or substitute for missing XML. [SEC quarterly insider datasets and filing cutoff convention](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets)
