# Capture current sources for portfolio event review

Give the collector each holding's symbol, issuer name and useful aliases. Supply the correct issuer CIK for SEC filing and accounting data. Specify industry terms for headlines with potential read-through. Confirm the issuer and share class from the portfolio before using its evidence. Keep the private request, captured bytes and assessments outside the skill.

A minimum one-holding request uses the sources available on the host.

```json
{
  "as_of": "latest",
  "retention_basis": "Permitted private research use of these public sources",
  "lookback_days": 120,
  "holdings": [
    {"symbol":"EXM","company":"Example Manufacturing","aliases":["Example Manufacturing Corp."],
     "issuer_cik":"123","industry_terms":["industrial bearings"]}
  ]
}
```

The example is fictional. Replace the sample symbol, issuer and CIK before capture. The default lookback is 60 calendar days. A 120-day window can include a recently completed reporting cycle. Independent freshness limits in the decision mandate govern which events inform a current assessment.

```sh
python -B scripts/portfolio_event_sources.py capture REQUEST.json NEW_PRIVATE_BUNDLE
python -B scripts/portfolio_event_sources.py replay NEW_PRIVATE_BUNDLE
```

The default request checks the per-stock Finviz public analyst-action table and nine publisher presets from the news profile. The IDs are `yahoo-finance`, `cnbc`, `motley-fool`, `bloomberg-markets`, `marketwatch`, `benzinga`, `newswire`, `pr-newswire` and `globenewswire`. Yahoo requests use up to 20 symbols per batch. The Motley Fool and Newswire.com use publisher-dated sitemap headlines. To narrow the default news selection, add e.g. `"publishers":["yahoo-finance","motley-fool","globenewswire"]`. Network denials, unavailable feeds, rate limits and invalid pages appear as source gaps. A rate limit or HTTP 403 stops subsequent attempts on that host in the run. Network capture uses Requests. Parsing and replay use the Python standard library.

The stock quote page can link directly to an issuer release. By default the collector inspects the displayed news list, matches a reported-results headline to the issuer and wire, and follows at most one same-site public syndicated release per holding. The discovery page stays in the bundle with the matching title and issuer-release URL. The public ratings table preserves observed actions and civil publication dates. Initiations, reiterations and target revisions have different meanings from upgrades and downgrades. A full-portfolio scan can return no recent actions for an individual issuer in its visible table.

For each issuer with a CIK the collector checks SEC submissions and US-GAAP company facts. Set the existing `AI_TRADING_SEC_USER_AGENT` to an identifying agent with a real contact for SEC requests. An 8-K item 2.02, 10-Q, 10-K or 20-F is a filing notice. Look up its exhibits or reported values. Matched quarterly or annual EPS and revenue facts retain the reported period, units, basis, acceptance accession and comparable prior-year values where available. A numeric year-over-year comparison requires matching period lengths and an unambiguous prior observation available by the reported acceptance. The retained SEC clock index is independently hash-linked. A current-quarter release can precede tagged financial statements.

To supplement or replace the defaults, provide an explicit `sources` list. Each source needs its own `id`, `symbols`, public HTTPS `url` and `adapter`. Use `issuer_release` for a named issuer's results document, `issuer_rss` for a single issuer's press feed, `publisher_rss` or `publisher_sitemap` for one or more holdings, `ratings_table` for a supported Finviz per-stock table, and `sec_submissions` / `sec_facts` for the SEC's CIK-specific endpoints. To enable same-site wire discovery on an explicitly configured Finviz stock page, set `"discover_issuer_release":true`. Filings and regulator notices outside the supported schema can be retained and reviewed independently.

When the latest release is missing, check the official investor-relations or SEC filings index and review the associated issuer release, 8-K exhibit 99.1, or issuer-attributed syndicated copy. Include the concrete public release URL as an `issuer_release` source and run a new capture. Where the native host has legitimate access but the HTTP collector encounters an access restriction, import a permitted original source file with its actual observation receipt. Use the named public publisher feeds and record the issuer or sector search terms for breaking developments. Feeds and sitemaps cover bounded headline lists. A keyword match, article about another issuer, forecast or conference-call schedule needs assessment based on the actual source.

The issuer-release adapter extracts a matched results headline and, on supported layouts, explicit fiscal sections, GAAP and non-GAAP diluted EPS, revenue, comparable prior-year EPS and new guidance ranges. Unrecognized layouts may provide only the headline and the retained source text. A new guidance range has no inferred raise or cut. The collector does not generate consensus forecasts. For an earnings-surprise comparison, obtain independent point-in-time consensus evidence captured before the report with matching metric, fiscal period, units and accounting basis. Never substitute the prior year's results for market expectations. When a syndicated page prints a local date/time without a timezone, the event retains its civil date. A separately verified primary source can corroborate the printed clock via an optional `publication_witness` object on the release source with `at` (offset-aware timestamp), `zone` (IANA zone for the visible clock) and `url`. Keep that witness's evidence available for independent verification.

## Import and independently inspect original data

Use an explicit offset-aware request `as_of` and a `sources` list. Keep one original `SOURCE_DIR/<source-id>.raw` per successful source. Record the observation receipt in `SOURCE_DIR/captures.json`, keyed by the source ID, with `status:"ok"`, `url`, `observed_at` and `sha256`. A failed observation can use `status:"unavailable"`, `url`, `observed_at` and a short `detail`. An import trusts the supplied observation receipt and verifies its digest. A source first seen after the decision cutoff cannot enter that decision's evidence.

```sh
python -B scripts/portfolio_event_sources.py import REQUEST.json SOURCE_DIR NEW_PRIVATE_BUNDLE
python -B scripts/portfolio_event_sources.py replay NEW_PRIVATE_BUNDLE
python -B scripts/portfolio_event_watch.py MANDATE.json NEW_PRIVATE_BUNDLE/evidence.json --evidence-only
python -B scripts/portfolio_raw_view.py NEW_PRIVATE_BUNDLE raw/issuer-release.raw "$SHA256" --format text --find "revenue" --limit 2000
```

Replace the sample raw path and digest with the inventory or event values. `manifest.json` records the resolved request, source endpoints and captures. `evidence.json` indexes each source in `source_files` with status, first observation time, URL, relative raw path, byte length, SHA-256 and parse outcome. Each observation has a source URL, underlying event identifier, raw file pointer, byte digest and item, block or accession locator. The viewer verifies the digest before it pages through the captured data. Read these originals and record a separate assessment before opening the deterministic decision. Source access failures and partial public coverage belong in both assessments. Continue with [portfolio event review](portfolio-event-watch.md).
