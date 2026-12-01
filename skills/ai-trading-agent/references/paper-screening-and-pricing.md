# Replaying a paper screen and its daily marks

Freeze the eligible universe, exchange sessions, observation cutoff, source IDs, currency, 
price basis and thresholds before selection. Run the same rules at a rebalance. Keep 
original observations and later revisions as separate captures. A carried value is a 
bookkeeping mark. Exclude it from returns used to rank volatility, from execution prices 
and from limit or stop triggers. Reconcile dividends and splits consistently with the 
chosen price basis.

## One portfolio mark

Run `python scripts/paper_pricing.py mark mark.json`. The top-level fields below
identify a single series. Each bar repeats the same symbol, provider, currency and
basis. Supply the close for the completed exchange session, its actual observation
timestamp and its retained source identifier. The default session timezone is
America/New_York, with a default 16:00 regular close. Supply the applicable
`session_close_at` timestamp for an early close, or both `session_timezone` and
`session_close_at` for another exchange. Apply the same session conventions to
every member and the panel. Review the stock's status after the session closes.
Use the optional `session_closes` map from ISO session date to offset-aware
closing timestamp for previous sessions with a different close, or for all
previous sessions on another exchange. Historical bars also require post-close captures.

```json
{
  "symbol":"EXAMPLE","provider":"feed-A","currency":"USD","basis":"adjusted_close",
  "session":"2026-04-02","as_of":"2026-04-02T21:00:00Z",
  "bars":[{"symbol":"EXAMPLE","provider":"feed-A","currency":"USD","basis":"adjusted_close",
           "session":"2026-04-01","close":25,"observed_at":"2026-04-01T20:15:00Z","source_id":"bars-1"}],
  "status_check":{"symbol":"EXAMPLE","session":"2026-04-02","observed_at":"2026-04-02T20:30:00Z",
                  "source_id":"exchange-status-review","status":"NO_HALT_OR_DELISTING_OBSERVED"}
}
```

The helper uses the latest eligible capture for each session, keeps before/after 
values for changed closes, and returns the prior bar date and status evidence with
each carry. A missing bar alone cannot establish a halt or ordinary thin trading.
An unresolved halt/delisting review leaves the mark unresolved. Save the original
output with its cutoff and produce a separate rerun to show a later revision.

## One common selection anchor

Use `python scripts/research_preflight.py --anchor-check panel.json` before ranking.
Supply `requested_session`, the ordered `completed_sessions` from the adopted exchange
calendar (requested session first), `universe`, `series` (one mark-format input for
each symbol, including missing ones), and the common `as_of`, `provider`, `currency`
and `basis`. Use captures available by the actual decision clock. The check returns
missing symbols at every attempted date. It blocks an incomplete anchor by default.
When the mandate permits a prior completed close and the requested date is missing
for **every** member, set `allow_previous_complete: true`. The recorded actual
anchor must cover the entire supplied universe. For an almost-empty feed, the mandate may also freeze
`fallback_max_coverage_fraction` before seeing the data (for example 0.01 permits
fallback with at most 1% coverage). Keep both attempted counts. Every eligible name
still needs a close on the chosen date; never move one name back in isolation. Use that
anchor for comparative screening features and disclose the date of the universe itself.
For performance, start the investable benchmark at the strategy's entry clock.
A later constituent list or source vintage can still introduce look-ahead.

## Comparing paper trials

**Design.** Where the mandate leaves the design open, distinguish the investment hypothesis
(for example, earnings revisions or relative strength) from implementation choices
(eligibility, concentration, sizing, holding period and exits). Evaluate families and their
variants on one dated opportunity set when they share a universe and cutoff. Cache the
per-name inputs once, then apply each registered rule. Keep missing observations, empty
baskets and residual cash visible. Retain the definition of each signal: an explicit
broker rating upgrade and an upward earnings-estimate revision measure different events.
Attribute a difference to a particular choice only in a comparison that holds the other
material choices fixed. Treat new insights from another run as a new dated design.

**Audit the clocks.** For each run identify the data cutoff, when holdings were actually
locked, entry, exit or mark, and any periods spent in cash. A prior-close signal and a
later retrieval of an opening bar do not establish that the holdings were fixed before
that open. Label a reconstructed entry or an unverified decision time explicitly.
Record the investable universe, entry/mark adjustment basis, corporate actions, share
rounding, cash return and costs for each book. Check that a close-triggered exit has a
feasible execution time. If contemporaneous execution cannot be supported, describe the
assumed fill and test the next available tradable price when available.

**Reconcile the dollars.** Rebuild equity from shares, marks, cash and liabilities on
each reporting date. For periods without external flows, session profit is ending equity
minus prior equity, and the session return divides that difference by prior equity.
When a position spans an ex-dividend date, check that successive price snapshots use
a consistent return basis. For shares entitled to the distribution, use a consistently adjusted series
or recognize the dividend receivable with as-traded prices and transfer it to cash when
paid. A split changes share units. Reconcile both events independently and count each once.
Cumulative profit uses initial capital. With deposits or withdrawals, reconcile their
amounts and timing before comparing performance. Distinguish open-position gains at the
mark from realized proceeds and any cost to liquidate. Count profitable, losing, flat
and unscored books separately. Report distinct holdings with quantities and cash alongside
the number of named rules. Different exit rules can produce identical holdings to date.
Summing alternative portfolios represents separately funded accounts.

**Match the comparison.** Align benchmark entry, exposure and exit clocks, starting
capital, whole or fractional shares, cash and costs with the strategy. For example, a
benchmark at 100 on the signal close, 105 at entry and 106 at the final mark earned
0.95% from entry and 6% from the signal close. A strategy earning 2% from entry beats
the first benchmark. Label the 6% as market context. Report any absolute-profit and
benchmark-win counts on the specified basis, including ties.
Keep any mandate-specified buy-and-hold benchmark alongside the exposure-matched control.

When one book holds overnight and another exits daily, compare their native results first.
With opening marks and reconciled corporate actions, split carried-position profit into
prior-close-to-open and open-to-close dollars. For a same-hours sensitivity, retain each
book's stock choices and cash sleeve, use a common capital denominator, and model the
same entry/exit costs. Label this modeled result separately from recorded fills. If
opening marks, costs or comparable holdings are missing, identify the comparison those
inputs would support and leave it unresolved. Preserve the frozen forward ledgers and
disclose when either team first saw the other run's evidence.

## Task-specific inputs

For an explicitly requested GARCH fit or GARCH-based sizing run
`python scripts/research_preflight.py --require-garch`. A nonzero exit means the
requested operation is unavailable. In a host that permits dependency installation,
use the release's pinned environment; otherwise report the missing capability.
Continue other independent operations. An observed variance or tail estimate must
retain its own method name. See [GARCH](garch-volatility.md).

Use [earnings and event evidence](evidence-semantics.md) and [screening risks](screening-and-value-traps.md)
before ranking a low-risk portfolio. An adopted event exclusion or risk screen
governs eligibility within that study. The host and its task policy govern broker actions.
