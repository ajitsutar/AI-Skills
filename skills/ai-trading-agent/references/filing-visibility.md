# Check filing visibility at a decision cutoff

Use this workflow when a historical screen needs accession-level evidence that a public feed listed a filing by a specified time. A filing’s SEC acceptance, the monitor’s detection and the first supported public observation of its archive can have three different times. Report them separately.

Run the fictional example offline from the skill directory.

```sh
python -B -S scripts/filing_visibility.py examples/filing-visibility/manifest.json
```

The example has four accessions. One appears in an archive witnessed by the decision time. A second has an early detection timestamp in a snapshot witnessed later. A third was first detected after the decision. The fourth has neither a detection nor a known acceptance clock.

## Prepare the inputs

1. Define the intended population, such as filing dates, forms and amendment treatment. Reconcile its coverage using the underlying records. Retain an inventory CSV with one accession per row. Required columns are `accession` and `accepted_utc`. Leave an unavailable acceptance time blank. An inventory may contain additional columns. Use the exact SEC identifier as text in dashed form or its full 18-digit compact form. A duplicate identifier rejects the input, including when it appears in both forms. Keep separate accessions for amendments.
2. Retain the original monitor snapshots. The CSV format takes `accession,source,detected_utc`. A blank detection time records a feed row with an unknown clock. The checker accepts offset-aware RFC 3339 timestamps to microsecond precision and compares UTC instants inclusively. It counts only the literal conventional channel labels `Rss` and `Efts`. Out-of-scope conventional rows and other channels have separate counts.
3. For an original Datamule filing-detections-speed `websocket.parquet` file, specify `datamule_parquet` and run the same command without `-S` in an environment with PyArrow available. That adapter expects string `accession`, string `source` and int64 UTC epoch seconds `detected_time`. It restores omitted leading zeroes in the vendor’s compact digit strings before joining. Generic CSVs require the full identifier. Other Parquet schemas require separate evidence preparation. A normalized CSV binds the supplied CSV bytes. Preserve the originals and transformation separately when using an export.
4. Supply the archive witness as a separate pinned JSON file. Its `snapshot_sha256` must match the exact observation file. Use `basis: public_observation` for a source-backed observation of those bytes at a public location. Record the observation clock in `observed_at` and identify the underlying event or receipt in `source_ref`. For a repository snapshot, first match the public server event to its repository and exact commit, then verify the file at that revision. A later observation establishes an upper bound. Earlier availability remains open. Use `basis: publisher_timestamp` for a nominal timestamp such as an uncorroborated commit date, or set the manifest’s `witness` to `null` when its vintage is unknown.
5. Assemble the manifest as in the example. Set the research `cutoff`, describe the `scope`, and pin the inventory, each snapshot and each available witness using SHA-256 from trusted acquisition evidence. Give each snapshot a unique ID. File references are relative to the manifest directory, or to an explicit `--source-root DIRECTORY`. Retain the manifest and report together and compare the reported manifest digest to the reviewed original when replaying.

## Interpret the report

`visibility_counts` partitions the supplied accession denominator. `acceptance_counts` counts known acceptance by or after cutoff and missing clocks independently. An accession can have witnessed pre-cutoff feed visibility while its reported SEC acceptance time is missing. Each row records the earliest supplied conventional detection and the earliest detection in a pre-cutoff witnessed archive. Look up the snapshot ID on each detection to see its input digest and witness evidence.

| Visibility | Evidence for the cutoff |
|---|---|
| `witnessed_by_cutoff` | A conventional detection and the public observation of its containing archive both fall at or before cutoff. |
| `precutoff_detection_witnessed_later` | An archive witnessed after cutoff reports a pre-cutoff detection. |
| `precutoff_detection_archive_unconfirmed` | A pre-cutoff detection has only an unconfirmed archive vintage. |
| `only_after_cutoff` | Every supplied conventional detection has a known clock after cutoff. |
| `no_detection` | The supplied conventional feeds contain no row for the accession. |
| `unknown_detection_time` | A conventional row lacks a clock and no known detection resolves visibility by cutoff. |
| `clock_conflict` | A detection precedes its recorded acceptance or postdates a public observation of its containing archive. Review the reported clocks and issues before using the row. |

The report preserves every distinct scoped accession/channel/instant per snapshot. Exact repeated rows increment the snapshot’s duplicate count. Multiple channels and repeated polls still count as one accession in the denominator. Where snapshots differ, inspect their individual rows. A public witness and a nominal publisher clock are tagged separately. Missing snapshots leave coverage open. The CLI returns zero for a completed replay with gaps or conflicts and returns 2 for invalid input. File hashes verify byte identity. Source authenticity, witness declarations, completeness and access rights require independent evidence.

The scope is feed metadata. Filing-body bytes, financial values, investor or participant access, the globally earliest publication and an all-filings denominator each require additional evidence. For retained statement values and their capture conditions, use the [statement workflow](historical-coverage-recovery.md). For later revisions, use [research history](research-history.md).

The checker accepts up to 16 snapshots and 250,000 total observation rows, including out-of-scope records, plus up to 250,000 inventory rows. Each inventory or snapshot file is limited to 32 MiB. Group larger studies into explicit scopes and preserve their separate denominators.
