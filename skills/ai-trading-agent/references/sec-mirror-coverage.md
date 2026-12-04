# Audit a retained SEC financial-statement mirror

A Dolt SQL API response can stop at a row limit. Check a defined population against an independent count before using the export as a research input. The offline checker reads retained native Dolt responses and verifies their contents at one declared immutable revision.

```sh
python -B -S scripts/sec_mirror_coverage.py examples/sec-mirror-coverage.json --source-root examples/sec-mirror-responses
```

This fictional example covers three filing accessions in two pages. Exit code 0 means every requested mirror scope matched. Code 2 returns either a coverage shortfall or rejected evidence.

## Capture an authorized source

1. Start with the buyer’s requested populations in `expected_scopes`. Give each a distinct ID and specify the SEC mirror table, projected columns and exact-match filters. Supply the same repository owner, repository name and immutable revision for every response. Run the command with an empty `captures` object to print the independent COUNT query and first page query for every expected scope.
2. Submit those SQL strings unchanged to the pinned revision using the buyer’s approved Dolt access. Preserve the original native JSON response bytes. For each saved file, put its relative path and lowercase SHA-256 in the manifest. A count reference is separate from the ordered list of page references. Save source evidence in its own directory.
3. Run the checker after the first page. Use the emitted `next_page_query` for the next keyset page. The ordering key is the SEC accession string `adsh` for the `sub` submissions table. On a SQLite-compatible `num` table, select `mirror_rowid` first. This is the SQL rowid aliased in the output. It identifies rows only within this revision. Confirm rowid support on the selected mirror. No chronological or cross-revision meaning attaches to its numeric value.
4. If a response reports `RowLimit`, an error, a warning, or a short page before the count is reached, inspect the returned diagnostic. Replace that failed or truncated response with a successful bounded page. A smaller page size requires collecting fresh page responses with the new exact SQL and cursor boundaries. Keep prior failed responses as separate evidence. The checker accepts page sizes from 1 to 1,000, up to 4,096 pages across 128 expected scopes, 16 MiB per response and 256 MiB in total. Query narrower independent scopes when a source is larger.

The count query obtains total rows, distinct ordering keys, minimum and maximum from the same table and filters. Each accepted native response must echo the exact repository, revision, query and column names. Retained row filters, strictly increasing keys, cursor continuity, distinct-key count and the first and last key must reconcile. A verified empty scope needs both a zero count and a successful empty first page. A missing count, omitted page, unpublished scope or provider row limit remains visible. Additional requested SEC quarters or tables need their own scopes and revisions. Use one manifest per revision and retain each expected manifest in a multi-quarter study.

`sub` supports the projected fields `adsh, cik, form, filed, period, accepted, name, sic, fy, fp`. `num` supports `mirror_rowid, adsh, tag, version, ddate, qtrs, uom, segments, coreg, value, footnote`. Supply the ordering key first and project every filter column. Filters compare exact source strings. Keep source-specific IDs, leading zeroes, filing amendments, units and dates intact. A fact table without a usable unique key remains unresolved.

A match covers the supplied mirror and selected rows. Hashes bind retained bytes, while a source-controlled response remains a declaration about the database. Issuer history, primary EDGAR accession coverage, acceptance and publication clocks, and access rights require separate evidence. For a primary check, obtain the independently expected EDGAR index population for the same form and period, then reconcile its accession IDs to the mirror through an explicit comparison. This helper records primary population and historical availability verification as false.
