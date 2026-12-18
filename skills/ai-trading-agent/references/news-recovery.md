# Recover a bounded news reader

Use `scripts/news_recovery.py` for an authorized, finite paper research window on one host. It wraps the [InstNews intake](news-intake.md) transport and overlap checks. Check access rights, provider limits, all traffic sharing the quota and the agreed test window first. Choose the base reader for stop-on-gap behavior. Never run both on the same feed at once.

## Start one reader

Choose an existing private local directory outside the skill. Give every invocation for the feed the same dedicated lock path there. With explicit network permission, a short example from the skill directory is

```text
python scripts/news_recovery.py --allow-network --lock-path PRIVATE_DIR/reader.lock --polls 8 --interval 4 --idle 90 --max-retries 2
```

The equivalent Python iterator is `news_recovery.iter_recovering_instnews(polls=8, interval=4, idle=90, max_retries=2, lock_path=private_path, allow_network=True)` with `scripts` on the import path. Consume it promptly and use `contextlib.closing` when breaking early. The reader creates or reuses an empty lock file. Leave the file in place. The OS releases the exclusive lock on handle closure or process death. A second reader using this file fails before fetching. Never replace or delete it to force a restart. Keep its directory private and stable, avoid forks inheriting the handle and avoid network or synced filesystems. This lock cannot coordinate other paths, hosts or uncooperative clients.

* **Checks** range from 2 to 1200. Idle checks, retries and baselines all consume the same budget. Each check makes at most one request. The optional final stop notice makes none.
* **Regular sessions** run from the scheduled XNYS open inclusive to close exclusive, with holidays and early closes. `news_calendar.sessions` uses `trading_calendar` and extends its bundled fallback through 2027 for hosts without the calendar dependencies. Missing or invalid coverage stops the reader. Confirm unscheduled closures, halts and actual market availability independently.
* **Waits** are in seconds after the consumer returns. The active interval defaults to 3 and ranges from 3 to 60. Outside the session there are no requests. The idle wait defaults to 90, must exceed the interval and cannot exceed 900. A check can miss the opening minutes. Record that delay.
* **Retries** default to 3 total across the run, configurable from 0 to 10. After a timeout, unexpected read error, unverifiable page, lost overlap, receipt gap or throttle, the next wait is `min(300, interval × 2^k)` where `k` is the number of retries already scheduled. HTTP 429 raises that wait to at least 60 seconds. Use a stricter service limit whenever required. The intake transport does not expose response headers. If variable server delays must be observed, set retries to zero and verify the next permitted time separately. A disputed item, other HTTP failure, reversed receipt clock or unavailable calendar stops collection for reconciliation.

## Interpret and retain the stream

Each JSON line includes `checked_at` in UTC and `next_wait_s` for the next check, or null when none is scheduled. A receipt or processing delay beyond twice the active interval breaks continuity. An in-flight page completing at or beyond close cannot emit signals.

1. **GAP** has no events. Immediately append a `gap` at actual detection time in the [paper journal](news-driven.md). Cancel outstanding requests, stop new entries, reconcile corrections and keep servicing exits. `SESSION_CLOSED` can lead into idle checks. `RUN_ENDED` closes a still-active reader when the budget runs out.
2. **IDLE** has no events. It records a closed-session check. The next open starts from scratch.
3. **BASELINE** discards the entire first page at startup and after every interruption. Verify current article access and reconcile pending state before marking the journal `ready`. The reader remembers publisher IDs across retries. Never advance an old cursor through an outage or promote backfilled stories to fresh events.
4. **OK** is the only batch that can contain new events. Apply the normal identity, freshness, model, quote and paper approval rules. A heartbeat or empty page of new events cannot establish complete article delivery.

Retain `gap_since` from the last verified receipt, or the first failed attempt if there was none. It persists through further failures and the next baseline. Close that unverified window at the baseline's `received_at`. For example, after a receipt at 14:31:00 UTC, a throttle three seconds later and a fresh baseline at 14:32:04, record 64 seconds of unverified wall time. Separately intersect with authorized session hours. Leave unresolved windows open. Track missing stories against independently checked coverage. CLI exit code 1 indicates an unplanned gap even if recovered. Code 0 can include an entirely idle window.

## Supervise within the authorized host

Keep a persistent, private day tape of checks, original receipts, source and event IDs, corrections, retries, journal checkpoints and delivery outcomes. Serialize and durably commit updates. Reconcile across runs and day boundaries before resuming. Preserve deduplication and open obligations. Replay for audit only.

The reader has no background service, hard wall-clock timeout or automatic process restart. The host must enforce the authorized end time, bound restart attempts and watch for missing heartbeats using the announced wait plus a finite allowance for transport and processing. On a stall, hard death, truncated output or early cancellation, record a gap from the last durable receipt through a verified new baseline. Record detection and actual restart times separately. Verify the prior owner has stopped before replacing it. A stale heartbeat alone cannot release a lock.

Across invocations, enforce at least the configured interval after the last completed request and any longer pending backoff. After HTTP 429 or an uncertain last request, wait at least 60 seconds from detection and honor any longer provider limits. A fresh invocation cannot infer previous delays from the lock file. Resume only inside the authorized window with a fresh baseline and reconciled day tape. Report unavailable supervision and uncovered periods explicitly. This helper never submits orders or starts a scheduler.
