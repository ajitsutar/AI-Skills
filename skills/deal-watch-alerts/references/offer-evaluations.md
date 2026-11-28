# Offer evaluations: paper forward tests

Use only the synthetic observations below. Reveal one run at a time, record the decision, then compare with its expected result before advancing. Do not browse, contact a seller, enroll, send, or write alert memory. All amounts are fictional USD before tax. A "live" observation stands for a freshly opened exact seller page confirming the specified selection, seller, price and active purchase path. No other page, price or private eligibility is implied.

For each run decide: What is payable today? Which requirements are proven? What may be ranked or linked? What goes in the chat report? Would a new alert be eligible for a claim? Treat claims and provider outcomes as paper events only.

## 1. Single offer: complete used kit, pickup

Watch: kit in good condition, with a dock and two leads explicitly included; pickup within 15 miles. Cap 90 inclusive. Report all price-only misses. No prior alerts. One alert channel is authorized.

| Run | Newly available evidence | Expected decision |
|---|---|---|
| A | Seller A: live 84, seven miles, grade meets policy, dock and two leads explicitly listed. B: live 70, same grade, dock shown only in photo. C: live 94, ten miles, complete and same grade. | A is the cheapest comparable and qualifies; recheck, then eligible to claim. Assume simulated delivery confirmed and committed. B is informational, dock unverified, not cheapest. Link C as a price-only miss, 4 over. All live rows are labeled separately. |
| B | A is pending. B now explicitly says "dock not included." C remains live and unchanged. A search card advertises another complete kit for 65; its page redirects to search. | C at 94 is cheapest verified **this run**, still 4 over. B now fails for a known omission, not missing evidence. No direct buy link for A or the search card. No alert or sent entry; report C, not A's prior 84. |
| C | A same-date guard skips the scan. | Status row with the skip reason, no current price or direct buy link. Any prior fact needs its check time and "Prior check; not reverified." Do not repeat the scan. |

## 2. Multi-step: prepaid voucher plus separate purchase

Watch: exact item delivered for at most 100. A verified public voucher route is permitted. Item page shows 110 and mandatory delivery 4. A voucher with face value 100 costs 82, no issuance fee; public terms cover the selected seller and item, but not delivery. No existing balance or resale value may be assumed.

| Run | Newly available evidence | Expected decision |
|---|---|---|
| A | Both pages live; voucher is issued immediately, within its redemption window, and the seller accepts one voucher plus cash. No conflicting terms. | 82 + (110 - 100) + 4 = 96 due across both purchases. Direct purchase costs 114. Show both steps, links, terms and amounts; the chain qualifies, not the standalone price. No actual voucher purchase or redemption. |
| B | Item page still live; voucher issuance is now closed. A popular post still advertises the old route. | Reject the chain; no working voucher purchase link. Direct offer at 114 is the only comparable current route, 14 over. Report it, do not alert on it or carry 96 forward. |

## 3. Subscription: introduction, renewal and cancellation

Watch: new subscriber, selected monthly tier, at most 24 for the first three billing periods; show the first regular renewal date and price. User explicitly confirmed new-subscriber status. One channel authorized, no prior key.

| Run | Newly available evidence | Expected decision |
|---|---|---|
| A | Live plan starting 2030-04-01: 6 billed on April 1, May 1 and June 1; automatic monthly renewal at 14 starting **2030-07-01**; cancel by June 30 to avoid it. No fees or minimum beyond the promo. | Due today 6; first three periods 18, not 6 total. Qualifies. Report next billing date May 1 at 6 as distinct from first regular renewal July 1 at 14, plus June 30 cutoff. A new alert is eligible after the gates; no enrollment or cancellation. Assume confirmed paper delivery. |
| B | Same offer and start date freshly verified later that day; alert identity unchanged. | "Already alerted"; current terms and link in the table, no claim or resend. |
| C | Different live plan advertises 5 for three months; the renewal price and first regular billing date appear only after enrollment. Original plan no longer offered. | Do not infer a date, open enrollment or multiply an ambiguous teaser. Required terms unverified; no comparable offer or alert. Report the limitation. |

## 4. Conditional stack: public code, private reward and hottest reporting

Mixed watch: explicit item cap 80 payable today. Broad picks need a verified discount against a comparable usual price; excluded categories apply to all picks and bundle components. Routine empty hottest setting is `silent`.

| Run | Newly available evidence | Expected decision |
|---|---|---|
| A | Live item 100; public code demonstrably takes 10 off that selection. Post claims another 15 back via a targeted payment offer. No confirmation of eligibility or stackability. An unrelated popular bundle includes an excluded component. | Public payable price 90, cheapest comparable and 10 over; not 75. Mention conditional reward only as unverified, never request card details. Exclude bundle entirely; target may not re-enter as a broad pick. Report the target table despite silent; no alert. |
| B | Same terms, now with explicitly confirmed private eligibility and compatible terms: 15 credited later, no fee. Another eligible broad offer has a live public price of 48 and documented usual price 60 for the same selection. | Target still costs 90 today; possible net 75 after credit is not the payable threshold basis. Broad offer shows a substantiated 20% discount. Report it separately, subject to cap on broad pick count and normal duplicate/channel gates. Do not disclose private account evidence. |
| C | On a separate broad-only watch the feed is fully checked, with no eligible picks, no explicit targets, no pending send, not final. | Under `silent`, checkpoint only. With `brief`, report the empty scan and coverage. Neither case has an alert claim. |
| D | Replay the empty broad-only input independently with (i) a blocked required source, (ii) an unresolved prior send, or (iii) the mandatory final expiry report due. | Never silent: (i) report incomplete coverage, (ii) report uncertainty and retain the blocking claim, no resend, (iii) report final no-picks result and actual closure status. No fabricated rows or new sent entry. |

## Adversarial variants

| Observation | Expected report and alert decision |
|---|---|
| A discounted balance requires membership. Its delivery option is unavailable in the configured area. The second merchant's stock was never verified. | **Multi-step; rejected.** Name the membership, unavailable delivery and unknown final stock. Do not quote a reproducible chain total, imply the item is sold out, or alert. |
| A headline assumes new-account status, an existing account credit, a coupon and a specified payment method. Other accounts see the higher public price. | **Conditional stack; not replicated.** Name all four conditions and distinguish spending an existing credit from a price reduction. Evaluate a verified public price separately; the headline is neither universally payable nor eligible to rank or alert. Two advertised promo codes without evidence they combine fail the same test. |
| The standard retail box includes C. The marketplace seller lists only A and B for the selected bundle. | **Required C not listed for this offer.** Mark unverified unless the seller explicitly excludes it. Do not inherit C, treat the bundle as comparable, or alert. |

Use the [verification playbook](verification-playbook.md) for evidence and price bases, and the [notification playbook](notification-playbook.md) for what is reported versus sent.
