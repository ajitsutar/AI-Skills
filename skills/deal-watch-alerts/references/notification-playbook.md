# Notification Playbook

Use this reference before sending any external alert.

## Notification Gate

Send external notifications only when all are true:

- candidate is fully verified on the selected offer
- price satisfies the configured threshold for an explicit target; a broad hottest pick without a cap meets the configured selection criteria
- candidate is not a duplicate according to memory and in-thread history
- the user explicitly authorized the configured channel
- the notification body follows channel limits and privacy requirements
- an atomic memory `claim` succeeded for this canonical offer

If any check fails, do not send the alert. Report the outcome under the chat-report rules below. A report, a cheapest row or a "Hottest" heading is not send authorization.

For recurring or potentially concurrent runs, use this sequence with the same memory path, deal JSON, and `--config` on every applicable command:

1. Run `deal_memory.py claim` immediately before sending. Stop when status is `duplicate` or `already_claimed`.
2. Use the returned `deal_key` as the notification provider's idempotency key when supported.
3. Send only through user-authorized channels, tracking the result for each one. One claim protects the complete multi-channel notification transaction.
4. If any channel confirms delivery, run `deal_memory.py commit --claim-id <id>` and record each confirmed, failed, uncertain or skipped channel in the notes. Do not automatically retry any channel.
5. If none confirms delivery, release only when every attempted provider proves it accepted nothing: `deal_memory.py release --claim-id <id> --confirm-no-delivery --reason "<provider evidence>"`. Otherwise retain the pending claim for reconciliation; its advisory expiry never proves nondelivery.

The compatibility `record` command is safe for a single non-concurrent run, but a separate `check` followed by `record` is not a safe notification gate for recurring workers.

## Chat Report

For targeted checks, produce a chat report on every invocation: manual, scheduled, no-match, duplicate-only, blocked, partial or skipped by an overlap/same-date guard. A quiet external channel or "only alert on new deals" governs alerts, not the report.

For a **routine, fully checked, empty hottest scan** with no explicit target outcome, `empty_run_report: brief` (default) gives a short no-picks/coverage note; `silent` permits no user-facing report. Keep the run checkpoint either way. This exception does **not** apply to incomplete or blocked work, a guarded skip, an unresolved send, an explicit target outcome, or the mandatory final expiry report. On the final eligible check, report results or no verified picks, coverage gaps, pending delivery and watch closure status even under `silent`. Do not infer delivery or confirmed schedule deactivation from the report.

For targeted checks and explicit targets in a mixed watch, include an options table even when there is no buy signal. For broad picks, use the same columns where applicable and explain the verified hotness signal:

| Target / option | Seller / marketplace | Item price | Shipping / pickup | Condition / verification | Result / why it fell short | Link |
|---|---|---|---|---|---|---|

- Apply saved exclusions first. Include qualifying and duplicate options, and relevant near-misses per target. Distinguish a documented defect from missing evidence. State what fell short: price gap, missing component, eligibility unknown, out of area, pending, or another specific reason. For many results, disclose the number omitted; if the watch requires all price-only misses, link every distinct one with the amount over cap even when another qualifies.
- Report the cheapest comparable offer verified **on this run** per target, including an above-cap price if appropriate. Use the [verification rules](verification-playbook.md#cheapest-this-run); label the cost basis, shipping (`Not shown` if unknown), pickup limits and conditional benefits separately. Do not rank discovery-only prices. A duplicate may be cheapest; that does not make it new.
- Keep broad picks within `max_items`; fewer or none is valid. Do not promote a near-miss, an explicit target that missed its cap, or a stale winner to fill the list. In a mixed report say "No verified hottest picks this run" when appropriate; still give the explicit target results, once per offer.
- Link a live non-qualifying option only when the exact final page opened this run shows the selected identity, variant, seller, price and active status. Label the defect or unproven requirement. For failed, redirected-to-search, sold, pending, expired or cached-only pages use `Direct listing unverified/unavailable`, optionally a verified navigation link labeled `Search only`. Recheck before recommending or alerting.
- With no reportable options, include one `No options verified` row per target, its reason, and dashes for unknowns. List checked, skipped and incomplete sources and discovery gaps; blocked does not mean out of stock. When a duplicate-run guard skips browsing, put that reason in the table. Any historical fact must carry its original check time and `Prior check; not reverified`; no prior buy link or current ranking. Do not rerun solely to fill a row.
- Informational results do not initiate claims, external alerts or sent-history updates. Apply the normal claim/delivery rules only to a new qualifying alert; post the verified full buy link in chat whenever an external alert is sent. A routine report does not count as a delivery receipt.

When a new deal qualifies, start with:

```text
BUY SIGNAL
```

Include:

- item label and verified attributes
- item price and shipping if shown
- condition evidence
- seller/store
- direct buy link
- external notification status
- memory update status

When a duplicate qualifies, use:

```text
Already alerted
```

Then include current price/status, buy link, and "notification skipped as duplicate."

## SMS Email Gateways

Email-to-SMS gateways often mangle links and long strings. Unless the user explicitly permits URLs in SMS:

- do not include URLs, domains, protocols, tracking IDs, or long product IDs
- keep the body under the configured character limit, usually 70 characters
- use plain ASCII
- end with a chat-link cue such as `Link in chat.`

Example:

```text
BUY: matched kit, all parts verified. Link in chat.
```

Always post the full direct buy link in chat when sending SMS. Never send an SMS-only alert.

## Email

Use plain text unless the available email tool supports richer bodies and the user requested them. Include the direct buy link in normal email unless the user asks to avoid links.

## Webhook

Use webhooks only when the user provides or configures a destination. Do not expose secrets in reports. Prefer environment variables or connector-managed credentials.

## Memory Update

A pre-send pending claim is a short-lived reservation, not an alert record. Add to `alerts_sent` only after a successful authorized notification. Record:

- stable deal key
- store
- product URL
- item label or model
- selected variant fields
- condition
- seller
- price
- notification date/time
- notes with the verification summary

If every external notification provably fails before acceptance, release the pending claim with the explicit nondelivery flag and a concise provider-evidence reason; do not mark the deal as alerted. If one channel succeeds and another fails, commit once with per-channel status and do not resend automatically. If any provider outcome is unknown, leave the claim in place so a later run fails closed until the user verifies provider state. A configured chat connector counts as delivery only when the host confirms that the chat message was posted; otherwise chat alone counts only when the user explicitly says so.
