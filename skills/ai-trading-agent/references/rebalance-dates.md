# Rebalance dates, rank retention and weight drift

Choose one calculation per request. Use the calendar methods to compare schedules without confusing a change in the first observation with a change in frequency. Use rank retention to test whether a holding still qualifies for a slot. Use weight drift to measure how far the current allocation has moved and how much turnover a hypothetical reset would require.

Run from the skill root with a private JSON file.

```sh
python -B scripts/rebalance_dates.py INPUT.json
```

Python callers can put `scripts` on the import path and call `rebalance_dates.evaluate(request)`. Supply exactly the fields for one method. Each requires `method`, a nonempty printable `source` label without surrounding whitespace, and `as_of`, an XNYS session date in YYYY-MM-DD form. Output includes `status` equal to `RESEARCH_ONLY`, the method and source, the cutoff, and false values for `execution_authorized` and `source_authenticity_verified`. The CLI returns the SHA-256 of the request bytes. It rejects duplicate JSON keys, nonfinite literals, symbolic links and files over 16 MiB. Invalid CLI inputs return `UNAVAILABLE` and a nonzero exit code.

These are independent diagnostics. They do not fetch prices, verify when observations became public, change a schedule or submit orders. Use only evidence available by the decision cutoff. Reconstruct eligibility, corporate actions, delayed execution, unsettled balances, fees and failed fills in a separate replay. Keep the full set of tested phases and compare results over the same dates. An apparently good phase chosen after inspecting results needs independent testing.

## Calendar methods

Supply `sessions`, `every` and `phase`. Include every regular XNYS session in chronological order from the first observation through `as_of`. Use 1 to 3,000 dates spanning at most 5,000 calendar days. Dates are checked against the [bundled historical calendar](portable-research-replay.md) or the host exchange calendar outside bundled coverage. The supported year filter is 1900–2200, subject to available calendar coverage. Early closes count as sessions. Validate actual exchange disruptions separately. Historical calendars can reflect closures that traders learned about later. Verify announcement times before assuming a shifted decision was possible.

Use integers for counts and offsets. Set `every` between 1 and 3,000 and `phase` between 0 and `every - 1`. Starting at zero, keep a period when its number modulo `every` equals `phase`. The first supplied session anchors the count. Restarting with a different first observation can change the phase. No initial date is inserted automatically. The result gives the chronological decision `dates` within the supplied span, their `count`, and `skipped` periods where the requested date is unavailable. Dates are review opportunities. A decision using closing evidence requires a later executable price.

### Session intervals

Use `session-phase`. Number the supplied trading sessions. The following fictional example selects July 2. The exchange was closed on July 4.

```json
{"method":"session-phase","source":"Calendar illustration","as_of":"2024-07-05",
 "sessions":["2024-07-01","2024-07-02","2024-07-03","2024-07-05"],"every":3,"phase":1}
```

### Calendar months

Use `month-phase` and add `offset`, an integer from 0 to 30. Count calendar months from the first session's month. Offset zero selects the final session of a selected month, one selects the preceding session and so on. A month with too few sessions is reported as YYYY-MM in `skipped`. A partial first or last month is evaluated against its actual calendar, and dates outside the supplied span are omitted. The following example selects March 26. The final session was March 28.

```json
{"method":"month-phase","source":"Short month illustration","as_of":"2024-03-28",
 "sessions":["2024-03-25","2024-03-26","2024-03-27","2024-03-28"],
 "every":7,"phase":0,"offset":2}
```

### Calendar weeks

Use `week-phase`. Add `weekday` from 0 for Monday to 4 for Friday, and `holiday` equal to `previous`, `next` or `skip`. Number Monday–Friday calendar weeks from the first session's week. A closed requested date can shift to the nearest open session in the specified direction within the same week. If the rule skips or no session exists in that direction, `skipped` lists the unavailable nominal date. No fallback crosses into another week. The example shifts July 4 to July 3.

```json
{"method":"week-phase","source":"Holiday illustration","as_of":"2024-07-05",
 "sessions":["2024-07-01","2024-07-02","2024-07-03","2024-07-05"],
 "every":3,"phase":0,"weekday":3,"holiday":"previous"}
```

The calendar can check the full first and last month or week beyond the supplied dates. The calculation uses that extra range for session placement only. It truncates decision dates to the supplied range without inventing a month end or substituting a different eligible session at the boundary. An omitted decision outside that range does not count as a holiday or unavailable offset.

## Rank retention

Use `rank-retention`. Supply three arrays of unique stable issuer identifiers, each with at most 10,000 entries. For these lists and the weight maps below, use uppercase letters, digits, dots, underscores, colons or hyphens. Begin with a letter or digit and use 1 to 80 characters. Reconcile share classes and ticker changes first.

- `ranked` contains the eligible population in descending preference. Resolve ties before calling. Rank starts at one.
- `incumbents` lists current holdings. `removed` must list exactly the incumbents absent from the eligible ranking. Independently verify their ineligibility. Missing evidence alone cannot establish removal.
- `slots` is an integer from 1 to 10,000 and must accommodate the existing holdings. `exit_rank` is the largest rank that still retains an incumbent, between `slots` and 10,000 inclusive.

Keep eligible incumbents at or above the cutoff in preference order. Fill vacancies in current rank order, skipping retained names. The result returns `retained`, `added`, their concatenation `selected`, `dropped` in former holding order, the supplied `removed` and a count of `unfilled` slots. An empty ranking requires explicit removal of all incumbents. This operation assigns no portfolio weights. The example retains C1, adds A1 and B1, and drops E1 and Q1.

```json
{"method":"rank-retention","source":"Fictional ranking","as_of":"2024-07-05",
 "ranked":["A1","B1","C1","D1","E1"],"incumbents":["C1","E1","Q1"],
 "removed":["Q1"],"slots":3,"exit_rank":4}
```

## Weight drift

Use `drift-band`. Both `current` and `target` map 1 to 10,000 identifiers to nonnegative weights summing exactly to one. Supply JSON numbers as decimal fractions. Include a consistent explicit cash key if balances form part of the allocation. An omitted key has zero weight in that map. The tool cannot distinguish an intentional zero from an incomplete snapshot. Verify the entire position set first.

For each identifier define the gap as current minus target. Let D be the largest absolute gap. Set fractional inputs so that `0 <= destination < threshold <= 1`. When D reaches or exceeds `threshold`, the new weight is target plus the gap multiplied by `destination / D`. A zero destination fully restores the target. Otherwise this moves all weights proportionally so the largest residual gap equals the destination. Below the threshold the current weights remain unchanged. A partial reset can leave a positive holding even when its target is zero. Handle mandatory removals separately.

`triggered` records the mathematical threshold comparison. Output includes `max_drift`, `resulting_drift`, proposed `weights` and `one_way_turnover`, half the sum of absolute proposed weight changes. This excludes transaction costs and price movement. The CLI uses exact fractions of decimal inputs for comparisons, with at most 36 decimal digits and absolute decimal exponent at most 36. Displayed fractions are approximations. The example reaches the boundary, proposes 0.47 in A1 and 0.53 in B1, and has one-way turnover of 0.04.

```json
{"method":"drift-band","source":"Fictional allocation","as_of":"2024-07-05",
 "current":{"A1":0.51,"B1":0.49},"target":{"A1":0.43,"B1":0.57},
 "threshold":0.08,"destination":0.04}
```
