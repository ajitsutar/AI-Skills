# Within-month portfolio policy

Use the [optional profile](../profiles/within-month-policy-v1.json) when the user selects it for a frozen starting basket. Record the chosen profile and version, the exact start and end sessions, time zone, fill convention, and all standing task-specific constraints. Selecting a research profile grants no order authority. If an existing stop or exit mandate conflicts with the chosen policy, identify the conflict and retain the current mandate until its owner resolves it.

## Monitoring and decisions

The profile selects **hold through the agreed endpoint** as a provisional, low-turnover baseline. Retain the starting shares, let their weights drift and leave residual cash in its agreed cash vehicle. Monitor and mark each trading session. The profile schedules zero discretionary sales, replacements or weight resets, including after large single-session declines or weekly rank changes. Exit-to-cash and same-family replacement remain paper comparisons when this profile is selected. An adopted stop in an existing task takes precedence until explicitly reconciled. Report the realized policy as modified if such an override causes a sale. This baseline carries no estimate of the probability of making a profit or beating either benchmark.

Read the profile's management rule before processing a signal. Start with the caller's frozen names, fills, weights and residual cash. This overlay supplies no entry selector or fixed stock count. Reconcile actual cash, partial fills, open orders, splits, dividends, merger consideration and other mandatory corporate actions. Tallies and fictitious marks never constitute a fill. Close-known signals can first influence a later permitted execution. Mark the portfolio and its buy-and-hold shadow on identical clocks and publish net account returns and dividend-inclusive benchmark returns. All positions keep their shares through the endpoint unless the adopted policy, a binding external instruction, or a mandatory corporate action changes them. Changes caused by an overriding instruction or external constraint must be attributed to their own cause.

## Matched comparison

Give each policy the exact same opening positions, executions, costs and cash. Derive each replacement's ranking from information available at its decision time. Freeze the exit definition, ranking, eligibility tests, tie-breaks, fill clock and sizing before examining outcomes. Apply the same security histories, cash rate, corporate-action treatment, costs and end valuation clock in each arm. Record unavailable observations or delisting proceeds and test their impact. A different starting selector, future membership, current survivors or missing point-in-time data limits transfer to the intended portfolio.

For each cost assumption and chronological sample, run `python scripts/within_month_policy.py WINDOWS.json`. Supply an ordered JSON array with a shared frozen starting-book ID per row and net portfolio and total-return benchmark figures as fractional returns. Preserve full precision, preferably as decimal strings. The ID identifies separately retained source records. The helper scores supplied observations and cannot verify how the holdings or returns were calculated.

```json
[{
  "start": "2024-01-02", "end": "2024-01-31", "starting_book_id": "example-A",
  "spy": "0.01", "vug": "0.02",
  "hold": "0.02", "exit_to_cash": "0.019", "exit_and_replace": "0.021"
}]
```

Use one record per nonoverlapping window. Positive SPY requires beating both benchmark returns strictly. Negative or exactly flat SPY requires positive net portfolio return. Report successes and denominators separately in each regime, including paired wins and losses against holding the same basket. A zero denominator leaves that regime untested. Avoid selecting whichever policy won in the regime known only at the end of a live month. Compare calendar-matched held-out outcomes and higher execution costs. Describe inconclusive results, transfer assumptions, downside size and model uncertainty alongside observed frequencies.
