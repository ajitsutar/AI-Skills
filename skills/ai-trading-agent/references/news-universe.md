# Universe news sentiment

Rank a dated equity universe using headlines, excerpts or verified full text. Use the corresponding strategy ID from the [strategy catalog](strategy-catalog.md). The three variants can produce different scores for the same issuer. The inputs are stock identities, dated aliases, a source list and retained source snapshots. The outputs are ranked issuer scores, issuer-level coverage, the sources actually observed by each cutoff and the hashes of scored evidence. A rank describes the available text. It provides no estimate of a future return.

## Run a retained example

From the skill directory, run:

```sh
python -B scripts/news_universe.py replay examples/news-universe-fictional.json examples
```

The fictional headline feed includes two scored issuers and one without a matching story. Use any private source root and matching request file for actual research. Each successful capture names its source, observation time, relative path and original SHA-256. Replay re-parses those bytes without a network connection. Keep the request and its checksum alongside the original captures. A checksum verifies the supplied bytes, while the source declarations and clocks require independent evidence.

## Collect publisher and wire feeds

For a first pass, create a private `universe.json` with a strategy ID, an empty list of cutoffs to use the actual collection time, a local retention basis applicable to the chosen sources and dated issuer aliases. Use aliases supported by the issuer identity evidence. A short ticker that doubles as an ordinary English word often produces false matches.

```json
{
  "strategy_id": "news-headline-sentiment",
  "cutoffs": [],
  "retention_basis": "Record the applicable private feed-use and retention basis here.",
  "members": [
    {"id": "EXAMPLE", "from": "2024-01-01", "through": null,
     "known_at": "2023-12-28T20:00:00Z", "aliases": ["Fictional Example Industries"]}
  ]
}
```

```sh
python -B scripts/news_universe.py publisher-plan universe.json yahoo-finance cnbc motley-fool bloomberg-markets marketwatch benzinga newswire pr-newswire globenewswire > plan.json
python -B scripts/news_universe.py collect plan.json private-capture --state private-feed-state.json
python -B scripts/news_universe.py replay private-capture/request.json private-capture
```

The [publisher and press-wire presets](../profiles/financial-news-feeds-v1.json) select RSS feeds and official publisher news sitemaps. A news sitemap supplies publisher-dated titles only. Yahoo uses groups of up to twenty ticker IDs per feed query. For provider-specific symbols, add a `yahoo_symbols` mapping from issuer ID to Yahoo ticker to the universe file. Pick sources appropriate for the study and review the generated plan. Newswire.com, PR Newswire and GlobeNewswire are separate providers. A working feed establishes access to its returned material. An article link may lead to a different publisher, a subscription page or an excerpt. Record unavailable or restricted sources and continue with the available ones. Preserve a release's origin when comparing it with independent editorial reporting.

For subsequent one-shot captures, use a new private destination, reuse the state filename and pass `--prior private-capture/request.json` for the previous packet. This retains earlier verified bytes, including evidence for a source that reports an unchanged response. A carried observation keeps its original availability clock. Stored polling state independently governs when each source is due. Multiple snapshots form an observed history; their absence between collection times remains a coverage gap.

## Custom sources and evidence levels

Configure additional public issuer, publisher, wire or exchange RSS/Atom feeds using the example request's source fields. A source's scope is the list of issuers for which the source was checked. Scope by itself never proves attribution. For each source declare the tiers that may be scored and, separately, the basis for retaining the entire raw response privately. Select another source if local retention of the returned bytes is unavailable. Leave the permitted list empty if retention is unavailable. Local capture is optional and requires the host's network capability; feed acquisition uses the existing requests-based poller and honors its backoff. The collector keeps source material in a new private directory.

- `news-headline-sentiment` reads the feed's title. `news-excerpt-sentiment` reads its actual summary. A missing summary cannot inherit a headline score.
- For `news-fulltext-sentiment`, a `licensed_text` capture contains authorized UTF-8 article bytes, with the source's explicit publication time and URL. For a permitted feed that syndicates complete bodies, set `full_feed_bodies` to true and declare the `fulltext` tier. The parser uses an inline RSS content:encoded or Atom content element. Verify the source actually supplies the complete body before using this setting.
- A `sec_document` source uses an explicit SEC Archives document URL, supplied publication time and form type. The workflow retains and re-extracts the selected filing or exhibit. `sec_submissions` metadata can locate a filing but has no article score. SEC requests use the host's private identifying User-Agent; public publisher requests use a separate application identifier.
- GDELT DOC can supply discovery leads. Its provider-seen time alone cannot establish publication. The parser records a result cap when a response reaches the configured limit. For other capped feeds, set `result_cap` to the known limit. Feed changes, coverage gaps and parser failures remain visible.

## Timing, scoring and missing evidence

Supply UTC decision dates through offset-aware cutoffs. Membership and aliases have inclusive UTC civil-date bounds and a separate knowledge timestamp. Use disjoint membership rows when the same issuer's alias list changes. An unobserved identification cannot enter an earlier selection. A source snapshot must have been observed by the cutoff. The latest observed revision of a source item is used. Publication must be known, within the preceding seven days and no later than the observation. Preserve conflicting revisions for investigation. Where historic coverage is unavailable, begin collecting forward.

The deterministic [sentiment toolkit](sentiment-toolkit.md) scores unambiguous clauses of text matching a single dated issuer. A document's polarity is the mean of its scored clauses. Source weights are equal. Publication age has a 72-hour half-life. Identical normalized text and publication time count once across sources. Different renditions sharing one article URL also count as one event. To group known wire rewrites, supply `event_groups` entries with a stable `id`, the distinct article `urls` and the time the link became known. Each event gets one aggregate weight using the maximum of its constituent text weights. Other similar stories can remain separate until there is evidence of syndication. Scores rank descending with issuer ID breaking ties.

No matched story, unavailable text, ambiguous entity, missing publication time and no lexical score can all produce a null score. A numeric zero requires observed offsetting or neutral scored evidence. A ranking can coexist with partial source coverage. Check the issuer and source rows at each cutoff before comparing families across universes.
