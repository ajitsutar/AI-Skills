# Broker handoff

The host's connected broker tools perform requested transactions. Before a host
action, follow the selected persistent policy mode: paper stays simulated,
approval requires order approval, and autonomous uses standing authority within
scope. Only an explicit user instruction can change that policy. Research
diagnostics and the pure handoff formatter add no numerical gates or grants.

Robinhood's [Trading with your agent](https://robinhood.com/us/en/support/articles/trading-with-your-agent/)
describes available capabilities. Actual connected tool schemas and responses
are authoritative for that host/account; documentation is a discovery aid. Do not
invent an approval-setting tool or require an unavailable preview field. If review
and submission schemas differ, map their actual economic fields rather than
assuming identical arguments or a broker-provided request hash.

## Orders and amounts

Pass the user's instrument, side, amount/quantity and order preference to the host.
Use market execution as the handoff preference when an investment instruction
omits the order type; preserve an explicit limit. Discover actual support for
fractional quantities, native dollar amounts, TIF and sessions. Do not silently
replace an unsupported order with different economics.

### Nasdaq overnight equity orders

For an explicit Nasdaq Stock Market (XNAS) night request, check the session
before applying the ordinary market-order preference. Nasdaq announced a
December 6, 2026 start at 9 p.m. ET. The initial session ends at 3:55 a.m. ET.
Outstanding quantities are cancelled then. A 4 a.m. premarket order requires
a separate instruction and fresh broker evidence. Preserve an incompatible
market, pegged or auction request and report the conflict. The Nasdaq listing
symbol alone establishes neither a route nor overnight access. Check actual
venue status, account entitlement, broker routing, instrument eligibility,
halts and the exact order terms. [Nasdaq operational notice](https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2026-72)
and [member FAQ](https://www.nasdaq.com/docs/nasdaq-global-trading-hours-faqs).

Run `python scripts/execution_handoff.py --xnas-night context.json` with the
original order JSON on standard input. A plain limit plan uses `symbol`,
`side`, `quantity`, `order_type`, `limit_price` and `time_in_force`. The
assessment recognizes `SDAY` (System Hours Day designated for the night
session) and `IOC` (immediate or cancel) when the broker confirms the terms.
The ordinary direct exchange order takes 1 to 999,999 whole shares under
Rule 4703(b). A retail fractional or dollar instruction needs a verified broker mapping.
After Hours, On Open and On Close TIFs are unavailable. Other unmapped
instructions need the exact native contract. Retail “day” and “GTC” labels
do not establish a Nasdaq designation. [Nasdaq Equity 4, rule 4703](https://listingcenter.nasdaq.com/rulebook/nasdaq/rules/Nasdaq%20Equity%204).

The context is a snapshot. Supply its offset timestamp in `at`, `venue` as
`XNAS`, `instrument` matching the order, `asset_class` (`equity` or `etf`),
`time_in_force` matching the requested terms, and `evidence_mode` (`observed`
or `hypothetical`). In `checks`, give each of `venue_session_open`,
`broker_route`, `account_access`, `instrument_eligible`, `trading_active` and
`order_terms` a `status` of `SUPPORTED`, `UNSUPPORTED` or `UNKNOWN` and a
short source reference in `basis`. Under `checks.order_terms.terms` transcribe
the economics covered by that source. For example, an observation for a
fictional twenty-share sale could carry
`{"venue":"XNAS","asset_class":"equity","symbol":"DEMO","side":"sell","quantity":"20","order_type":"limit","limit_price":"64.25","time_in_force":"SDAY"}`.
Use decimal strings or JSON integers for price and quantity. Missing terms or
an unsupported qualifier leave the terms unverified. A different side, size,
limit or other bound value is a conflict. Keep account-specific evidence private.
An omitted check is unknown. The formatter reports status as of that snapshot
and preserves the original order. A published timetable alone supplies none
of these operational checks.

For an offline night-only replay, set `session_profile` to `nasdaq_23_5` in
the ordinary `paper_exchange.py` input. Each order must use a priced limit
and explicit `time_in_force: "SDAY"`. Each order and supplied fill must carry
its own `night_evidence` snapshot using the context above, timestamped at the
event. A partial fill's snapshot attests to the original order quantity and
limit. The fill event separately states the quantity and price of that fill.
Quote events must identify `venue: "XNAS"` and `feed_coverage` with
`kind: "night"` and a named `source`. Record simulated assumptions as
hypothetical. A regular-session price, an unsourced feed or a touched limit
cannot establish a fill. The replay models resting SDAY orders, cancels
remaining quantities at the scheduled boundary, and reports actual quantities
from the supplied hypothetical fills. IOC execution timing requires a
different simulation.

Native dollar input may be converted into shares using a recent trade price.
The final market fill and fees can differ from the submitted dollar value. Report
actual fills and costs; a local amount is not proof of a broker-enforced debit cap.
Cash, settlement, tradability and broker-specific account/approval requirements
come from the broker/platform in addition to the selected policy mode. Observations can inform
advice and the host handoff without creating duplicate local gates.

## Responses and uncertainty

Use the full available response to distinguish submission, acknowledgment, fills,
rejection and unknown state. An empty object or zero process exit does not prove
an order's outcome. Official history and account evidence can clarify it through
the host's workflow. The skill does not manage order retries, locks, ledgers,
cancellation races or state transitions.

Authentication and private identifiers stay within the host/broker environment.
The skill does not contain an OAuth client or an undocumented trading endpoint.
See [execution-handoff.md](execution-handoff.md) and
[host-execution-integration.md](host-execution-integration.md).

For policy-selected operation, follow [execution modes](execution-modes.md).
Prompts specify the work, not the mode. Under an autonomous policy, an in-scope
authorized action on a permitted host uses real broker tools without another
skill-created per-order ask. A model may clarify missing intent but cannot change
the policy itself. Host restrictions and broker confirmation requirements apply;
no local mode change disables them or permits an alternate execution route.

Each execution task, including each schedule, has a separate policy bound to its
stable `task_id`. New tasks default to paper; no global mode or other task's policy
may supply authority. Verify the current task identity against its file before
actions. Only an explicit user request changes that task's mode. Initialization
creates paper only when absent and preserves an existing valid matching policy;
invalid or wrong-task files are errors. See [per-task policy](execution-modes.md).

## Reconcile a supplied partial-fill snapshot

Use `python -B scripts/fill_snapshot.py SNAPSHOT.json` for a read-only, private calculation from an order snapshot. Supply requested quantity, cumulative filled quantity and known average price, fee, side and currency. An order identifier, side, fee currency or time appearing only on a different request or position cannot fill a missing field. Report remaining quantity and gross quote units separately from implied signed cash; actual cash postings need their own evidence. After an interruption, reconcile independent positions, open orders, incremental or cumulative fill events and sleeve/cash postings as of their observation times. Check stable IDs and cumulative totals across restart before interpreting a repeated event or an empty response. Record observations, stale data, mismatches and missing host evidence without resending an uncertain order.

## Reconciling an interrupted observation

For each uncertain request, identify the stable client request ID, any broker order ID, instrument and observation time. Retrieve the authoritative order and execution history for that identity, including late fills, partials and corrections. Keep unrelated positions and orders on their own records. Compare before- and after-restart snapshots with the event sequence and deduplicated execution IDs. Repeating the same recorded event should leave cumulative quantity, fees, cash postings and position unchanged. Report any missing snapshot or identity as an open check. The offline drill can test replay against its recorded observations. Only the host or broker can resolve an unknown real order.

When a source event wraps a broker snapshot, pass the complete event to the calculator. Inventory the identifier fields that actually appear inside the snapshot and retain their original field names. An enclosing observation timestamp describes the observation; it does not establish execution time. Distinguish an identifier present on this snapshot from proof that it identifies a different uncertain request. In prose and structured output, cross-check every assertion of a missing identifier or timestamp against those recorded locations.
