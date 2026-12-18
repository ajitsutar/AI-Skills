# Compare news decision times

Use `scripts/news_outcomes.py` for an offline question. How much did the quoted ask change while each policy waited, and what happened to the bid afterward? These are **research diagnostics**. They establish no fill, profit, available budget or execution authority. Additional modeled trading costs are zero. The observed bid and ask remain distinct.

## Prepare the comparison

Freeze the event population, decision rules, benchmark, horizon, maximum delay and cutoff before inspecting outcomes. Reconcile duplicate stories into one stable case per event and security. Keep rejected events, periods of lost coverage and null decisions. Bind each decision to the original evidence available by that instant. Check receipt, score and review times, source provenance, corrections, listing and exit dates, actual trading status and price basis for both instruments. A policy that uses later evidence needs a later decision. Never backdate a decision to the original publication.

Call `evaluate(cases, quotes, *, close_at, as_of, horizon_s, max_delay_s, benchmark, gaps=())` with the skill's `scripts` directory on the Python path. Use offset-aware RFC 3339 instants with seconds and at most six fractional digits. The [news calendar](../scripts/news_calendar.py) checks the regular XNYS session and exact scheduled close, including short days. Confirm actual exchange status separately.

* Each case has a unique `case_id`, `symbol`, `security_id`, `anchor_at` and `decisions`. Use the same initial information clock across policies, for example the first verified receipt. The anchor must fall within the session and before close. Every case must name the same two or more policies. Each value is a decision instant from the anchor through the earlier of close and `as_of`, or null for no decision by then. Preserve the reason privately.
* Supply one list of observed [journal quotes](news-driven.md#journal-contract-and-rules) for all securities and a distinct `benchmark` identified by `symbol` and `security_id`. Prices are positive integer cents and sizes are positive integer thousandths of a share for usable quotes. Only executable, uncrossed, two-sided quotes qualify. Unobserved rows, ambiguous security mappings and duplicate exchange instants for one security in the selected tape are errors. Supply one resolved quote stream per instrument.
* Pass integer `horizon_s` from 1 to 86,400 and integer `max_delay_s` from 0 to 86,400. Use a delay appropriate for the data and horizon. Pass all known feed, eligibility or market interruptions as `gaps` with `start_at` inclusive and `end_at` exclusive. A null end covers the rest of the observation window. Each gap applies to every case. Split unrelated tapes into separate evaluations when coverage differs. Any gap from anchor through the sampled endpoint, including a gap before the decision, invalidates that comparison. An empty list cannot prove continuous coverage.

## Read the clocks

At the anchor and each decision use the first qualifying ask in local availability order. Exchange time must be at or after the target, with local availability by target plus the delay. Equal timestamps are allowed for this diagnostic. The [paper workflow](news-driven.md) separately requires a new quote after approval. A late older update cannot replace a newer exchange quote. For simultaneous arrivals only the most recent exchange instant is current. Ignore pre-open observations and quotes first available after the cutoff or close.

Use the same forward selection rule for horizon bids. For the closing bid use the **latest** quote known by close, with age at most the delay. An invalid current book cannot be replaced by a previous favorable quote. This is a closing quote mark, distinct from an official closing auction price.

| Field | Start ask | Endpoint |
| --- | --- | --- |
| `waiting` | First qualifying ask from the anchor | Policy entry ask |
| `anchor_horizon` | Policy entry | Bid from anchor plus horizon, common to all policies |
| `decision_horizon` | Policy entry | Bid from that decision plus horizon |
| `entry_horizon` | Policy entry | Bid from local entry quote availability plus horizon |
| `close` | Policy entry | Closing bid |

Each case also reports `first_quote` and its own `anchor_horizon` and `close` measured from that first ask. A positive waiting change means the ask rose while waiting. A negative value means it fell. An identical first and entry observation gives zero waiting change. Every other interval needs a new exchange observation for each instrument strictly after the starting asset quote became available. A target at or before entry is too late for an interval. A target beyond close is truncated and excluded even when a closing mark exists.

At each asset quote's availability, or at close for the closing mark, take the latest benchmark quote already known at that clock. Require its age from exchange time to be at most `max_delay_s`. Keep both timestamps to inspect asynchronous sampling. Never move the asset selection to obtain benchmark coverage. An endpoint can be delayed within the bound, so actual elapsed time can differ from the nominal horizon.

Compute each fractional change as endpoint price divided by start ask minus one. Excess change is asset change minus benchmark change over those matched clocks. Check `status` before use. Missing, stale, unusable, pending, interrupted and truncated observations have null changes. A skipped policy has `NO_DECISION`. For each metric, `paired` lists the case IDs with `OK` results for **every** policy. Its equal-weight arithmetic means use only that intersection and are null when empty. Report the total case count, each policy's coverage counts, matched count and exclusions alongside each mean. The sets can differ across metrics. These conditional comparisons can omit difficult opportunities and cannot estimate the overall value of a policy or causality.

## Fictional example

Run this snippet with the skill's `scripts` directory as the working directory.

```python
from news_outcomes import evaluate

def clock(s):
    return f"2025-04-08T19:59:{s:02d}Z"

asset = dict(symbol="FICT.A", security_id="sample-issue")
index = dict(symbol="FICT.B", security_id="sample-reference")
cases = [dict(asset, case_id="event", anchor_at=clock(0),
              decisions={"early": clock(0), "later": clock(4)})]
quotes = []
for second, ask, reference in [(0, 100, 200), (4, 110, 202), (10, 116, 204), (14, 121, 206)]:
    for identity, price in [(asset, ask), (index, reference)]:
        quotes.append(dict(identity, at=clock(second), available_at=clock(second),
                           bid_cents=price - 1, ask_cents=price, bid_milli=2000,
                           ask_milli=1500, observed=True, executable=True))
report = evaluate(cases, quotes, close_at="2025-04-08T20:00:00Z", as_of=clock(14),
                  horizon_s=10, max_delay_s=2, benchmark=index)
later = report["cases"][0]["policies"]["later"]
```

The ask rises from 100 to 110 cents while the later policy waits. Its 10% increase exceeds the benchmark's 1% rise by 9 percentage points. The common bid is 115 cents and the later decision's horizon bid is 120 cents. The closing mark remains pending. See the [synthetic tests](../tests/test_news_outcomes.py) for delayed availability, missing coverage and early closes.

The helper cannot reconstruct missing stories, authenticate clocks, establish listing continuity, verify settlement or assess capital constraints. Preserve evidence privately. Require those checks separately for any [historical study](historical-coverage-recovery.md) or [paper replay](news-driven.md).
