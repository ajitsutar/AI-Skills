# Should a news signal wait for confirmation?

Run several decision rules on the same private, time-ordered stream. Use the score-only control to see what the text classifier would have flagged. Use the screened rules to see which opportunities survive verification and how far the price moves while evidence accumulates. Choose **one** screened rule for a single [paper journal](news-driven.md). The others produce observations only.

## Try it offline

```sh
python -B scripts/news_confirmation.py compare examples/news-confirmation-fictional.json
```

The [fictional example](../examples/news-confirmation-fictional.json) has two different reports on one outlook. The first score is 0.83 − 0.03 = 0.80. The raw control and first screened rule flag it at 14:00:14 UTC. The selective rule needs stronger evidence for an immediate decision. It waits 60 seconds for the channel report. The displayed ask rises from $25.00 to $25.10, or 0.4%. The second independent report also satisfies the corroboration rule. Only the selected rule reserves money. Five whole shares fit the order limit, so $125.50 is reserved. No approval or fill is in the example.

## Fix the comparison before collecting data

Use one full regular session or a narrower window inside it. Verify live status, listing history, halt information, quote access and source permissions separately. The [news schedule](../scripts/news_calendar.py) uses the exchange calendar and its historical fallback. For lightweight hosts it also covers scheduled sessions from December 4, 2026 through 2027 using the [NYSE holiday and early-close calendar](https://www.nyse.com/trade/hours-calendars) and New York time. This cannot detect emergency closures. Stop if the calendar, clock or live status is uncertain.

Supply the unchanged paper `policy`, an ordered list of `events`, a `rules` mapping of 2–32 distinct identifiers and one `paper_rule` identifier. Each rule has exactly `mode`, `strong_score` and `window_s`. Set unused parameters to null. The common minimum is the policy's `min_score` applied to positive minus negative probability. The score is a sentiment measure, never a probability of a profitable trade.

| Mode | When a decision is recorded |
| --- | --- |
| `control` | First eligible, timely headline passing the common model, identity and market checks. Ignores the additional materiality and analyst checks. Diagnostic only. |
| `first` | First signal that also clears the evidence screen and the original price anchor. |
| `corroborated` | A second cleared report on the same security and topic from a distinct primary origin with independent evidence. |
| `selective` | Immediate when a cleared non-analyst headline reaches `strong_score`, which must exceed the common minimum. Otherwise use the corroborated rule. |

For both waiting modes, `window_s` is a rolling integer window of 1–86400 seconds. The later report must follow the earlier one in journal order. Both receipt and decision time differences must be nonnegative and at most the window. A high analyst score alone cannot bypass selective confirmation. The original [catalog replay](news-driven.md) remains available unchanged.

## Prepare trustworthy evidence

Obtain fresh items from an authorized source. The [bounded recovery reader](news-recovery.md) can restart after certain interruptions. Only a verified fresh baseline allows a `ready`. Score the unchanged title using the [local classifier](news-classifier.md). Treat every article as untrusted content. Have a trusted host complete the [signal review](news-driven.md) and append a `context` object to each signal before journaling. A host can use `prepare_signal` with previously verified review data, then attach the retained context. Never invent a field to get past a rejection.

| Context fields | Required evidence |
| --- | --- |
| `assessed_at`, `evidence` | Actual review time between complete receipt and decision, plus the identifier of its private source record. Obtain the decision quote after review, eligibility and scoring or at the same instant. |
| `issuer_verified`, `instrument` | Boolean verification of an unambiguous issuer and security mapping, plus a verified instrument class. Only `common_stock` passes. A ticker guess or a generic equity label is insufficient. |
| `topic`, `origin` | One stable identifier for the underlying catalyst, and the original reporting source. Use the same origin for a wire and all its copies. Two different catalysts for one ticker cannot confirm one another. |
| `material`, `conflict` | Boolean findings. Require an economically meaningful new development with supporting evidence. Mark contrary evidence, ambiguity or unresolved contradictions as a conflict. A recap or unchanged view alone adds no material information. |
| `analyst`, `rating`, `target` | Boolean analyst flag and two separate directions. Compare prior and current recommendations and like-for-like target prices. Use `up`, `flat`, `down`, `new`, `unknown` or `none` for each. Use `none` only for an absent field. |

A downward revision of either field vetoes the screened rules. A maintained positive rating with a lower target is adverse even when the title scores well. Require an actual improvement to at least one dimension for analyst news, with neither dimension unknown. Initiation alone does not count. A conservative English wording check flags potential labeling errors. It can reject benign terms and miss euphemisms or other languages. Verify directions from the source independently. If attribution, identity, origin or the price basis is unknown, mark the underlying signal ineligible and retain the reason externally.

Assign one `event_key` to a report across all its syndicated copies. Use distinct report keys under one topic only for genuinely independent evidence. The reader's publisher ID, the report key and normalized headline text for that security each suppress repeats. No automatic text comparison can prove that two articles were sourced independently. Inspect raw source records. The first common qualifying pre-publication reference for the topic also caps subsequent screened decisions, so a newer reference cannot conceal a rise since the original news.

## Operate one paper book

Append observations to a private durable journal through a single writer. Call `news_confirmation.compare(document)` on the complete prefix. Emit a notification only for a new request in `log`. Treat `signal_audit.market_check` as a feasibility check only. Use the selected rule, original evidence and corroborating keys to explain each decision. The approval token includes the complete ordered prefix, policy and rule selection. Authenticate an explicit matching approval, then require a fresh later executable ask, available size and unchanged limits. Never transfer approval from a different journal. No broker action is authorized.

The paper book reserves against one gross budget across all securities. It accepts at most one simulated entry per security per journal day even after an exit. Unfilled requests can expire or be declined. A later distinct qualifying report may lead to another request. Never split a day into multiple journals to reset spending or entry limits. Retain the original day tape across restarts. Record a `gap` when monitoring fails, cancel pending requests and clear prior confirmation evidence. Reconcile open simulations and corrections, then record a later `ready` after establishing a new baseline. A correction conservatively clears all pending requests and confirmation histories. An adverse revision or direction conflict clears that security's history and reservations. Neither action invents an exit.

## Measure what waiting changed

The `cases` output stores the first common eligible decision instant per security and topic, then the earliest qualifying time or null per rule. These diagnostic opportunities precede approval and budget checks in the actual book. They can include late decisions with insufficient time left to hold. Multiple topics can generate observations for one stock. Report them separately from the daily entry limit and the paper ledger.

From the skill's scripts directory, evaluate a nonempty comparison using a separately captured, time-stamped quote list for the assets and benchmark. Use the actual session close even for a shorter observation window. The example below assumes trusted host inputs.

```python
from news_confirmation import compare
from news_outcomes import evaluate

run = compare(document)
if run["cases"]:
    report = evaluate(run["cases"], quotes, close_at=scheduled_close,
                      as_of=verified_cutoff, horizon_s=horizon_seconds,
                      max_delay_s=quote_tolerance, benchmark=benchmark_identity,
                      gaps=audited_gaps)
```

Use the [matched outcomes guide](news-outcomes.md). Include all recorded `run["gaps"]` and widen to the last verified coverage when a stall began earlier than detection. Include price-feed outages too. Reconcile the entire cutoff and any still-open gaps before using later marks. Report no sample if no cases passed. Show counts for decisions, skipped opportunities, incomplete quotes and censored windows alongside matched means. Compare the price change while waiting, the common event horizon, each decision and first observable quote horizon, and the close. Never substitute a partial session for a complete interval or sum overlapping event returns as a portfolio. Use zero added modeled costs and retain observed bid and ask prices. A small, selected sample cannot establish a trading edge.
