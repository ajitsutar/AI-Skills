# Check issuer exposure and replacements

Run the [fictional allocation](../examples/allocation-check.json) from the skill folder.

```text
python -B scripts/allocation_check.py examples/allocation-check.json
```

Two ranked lists choose different classes of the same issuer. The second list also contains an issuer subject to a stop. The distinct-issuer policy uses its third choice. In the marked holdings, the first two lots still represent 65% of the supplied book together. The proposed weights are 50% each. The 60% limit in this example is illustrative. Review the warning before adopting a proposal.

## Evidence to prepare

- Set `as_of` and `roster_at` to the same known, offset-aware decision instant. Bring current issuer mappings and eligibility for the decision, including any re-entry from an older list. Each `ranked_at` must be no later than the decision. Old rankings do not establish current eligibility.
- The `roster` contains a unique entry per symbol with a stable `issuer_id` and `state`. Use `eligible`, `excluded`, `halted`, `stopped` or `unknown`. A stop disqualifies the entire issuer including other supplied classes until the caller supplies evidence of a reset. Maintain exit history externally. This tool does not monitor prices or decide when to lift a stop.
- Supply unique `slot_id` values in priority order and integer allocation `units`. Each `ranked` list contains candidate symbols and the issuer IDs known at ranking. Use uppercase IDs with ASCII letters, digits, dots, colons, dashes or underscores, beginning with a letter or digit. Maximum length is 80.
- `combine` allows separate slots to point to one issuer, reports the overlap and combines exposure. `distinct` keeps the earlier slot and searches the later list for a different eligible issuer. Known exclusions skip to the next candidate. A missing, changed or unknown identity at the point of selection blocks that slot. An exhausted list never reintroduces a stopped security. An unresolved slot suppresses the entire proposed allocation. Slot diagnostics are retained to investigate the failure.
- For current exposure, include all marked long stock lots in scope once each with unique `lot_id`, aligned `marked_at` and positive integer `value_units` in one currency and scale. Use an empty list if unavailable. Portfolio weights refer to the supplied stock book, excluding cash and other investments. Integer weights and marks may be up to 10^18. Keep accounts separate. Summarize shared-issuer exposure across portfolios separately without pooling their funds or orders.
- `limit_bps` is an explicit concentration limit from 1 to 10000 basis points or null. A weight above the limit prompts review. Exact equality is allowed. The tool does not cap weights or redistribute a breach. `current` is null for unknown held identity or absent marks. `proposed` covers the ranked choices only. The two denominators can differ.

`REVIEW` flags overlap, limits or existing holdings requiring attention. `UNRESOLVED` indicates missing decisions or unverified holding evidence. An otherwise complete result is `RESEARCH_ONLY`. The input digest binds the supplied values without certifying issuer identity, completeness, tradability, marks, available cash or transaction costs. Never infer a broker order, a sell instruction or a fill from this diagnostic.

The decision date is supplied by the caller and can be hypothetical. This helper does not check the host clock. For a current decision, independently verify the latest completed regular session, the observation time and the input source. Label future scenarios as hypothetical.
