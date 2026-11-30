# Deal watch prompt examples

Choose a starter below. Replace bracketed values; the unbracketed examples use fictional requirements you can change. For follow-ups, name the existing watch so another watch isn't changed. In Codex use `$deal-watch-alerts`; in a standalone Claude Code installation use `/deal-watch-alerts`. Schedules and delivery channels require host support.

| I want to... | Start here |
|---|---|
| Track one item, the hottest deals, or both | [Start a watch](#start-a-watch) |
| Control which sites, sellers, and local listings are checked | [Choose sources](#choose-sources) |
| Verify bundles, discounts, subscriptions, or bookings | [Define what qualifies](#define-what-qualifies) |
| See links, compare prices, or control duplicate alerts | [Reports and alerts](#reports-and-alerts) |
| Change, pause, finish, or test a watch | [Manage a watch](#manage-a-watch) |

## Start a watch

**One target.** Specify what must match, which price to compare, and where the report goes.

> Use $deal-watch-alerts to create a watch called Compact Kit. Check daily at 9 am America/Los_Angeles for a new compact waterproof kit, model [model], with both inserts included. Alert at USD 80 or less before tax; show shipping separately. Discover eligible sellers that ship to my region. Report in this chat only. Don't buy anything.

**Hottest deals, no target or price cap.** Five is the default maximum; fewer is a valid result.

> Use $deal-watch-alerts to watch the hottest verified deals in [market] every six hours until [YYYY-MM-DD], using [timezone] for the end date. Start with credible deal feeds and discover additional sources. Show up to three picks. Explain the discount against a documented usual price, popularity in its voting window, or a verified deadline. Don't personalize from prior chats. Give me a brief chat report if nothing qualifies; no external alerts.

**Broad picks plus explicit targets.** Explicit targets keep their own requirements and don't consume the broad-pick limit.

> Use $deal-watch-alerts to create a mixed watch, Weekend Finds, running Saturdays at 10 am [timezone]. Show up to four hottest picks, plus separate results for [target A] at or below [cap and currency] and [target B] strictly below [cap and currency]. For B accept earlier generations only if compact and waterproof. Exclude [brand] from everything. Report in chat. Don't move an over-budget target into the hottest list.

## Choose sources

**Start with my sources and expand.**

> For Compact Kit, check [merchant A] first and [marketplace B] second. Treat them as starting points, not a limit. Search the exact configuration and use the results to find specialists, resale marketplaces and credible deal feeds. Include public sale communities only where the item and fulfillment fit. Tell me which sources you checked, skipped or couldn't finish.

**Use only my list.**

> For this watch use only [allowed feed] and [allowed merchant]. Don't discover other sites. Open active deal posts before following referrals, and only follow them to an allowed merchant. Skip paused domains, their aliases and subdomains even if a post links there.

**Compare nearby pickup with shipping.**

> For [watch], also consider public used listings within 20 miles of [city]. Show pickup and shipped options separately. Check approximate location, active status, seller, grade and included parts on the actual listing. Unknown distance isn't within radius; unknown shipping isn't free. Don't message private sellers.

**Plan before browsing.**

> For [watch], show the proposed source plan and why each source fits. Distinguish configured seeds from discovered leads and respect pauses. Do not open offer pages, dispatch workers, change the configuration, or send alerts. A plan isn't completed coverage.

> For an offline preview, use only these supplied hosts and aliases: [list]. Show which are eligible, excluded, paused or outside my exact allowlist. Do not search. If my allowlist is empty, check nothing rather than switching to open discovery.

## Define what qualifies

| Situation | Prompt to add to a watch |
|---|---|
| Selected variant and condition | “For [target], require [size], [capacity], [color] and [condition evidence]. Recheck them after changing seller or grade. Don't combine one option's price with another's specifications.” |
| Required box contents | “The selected bundle must explicitly include [component] and two [accessories] at the quoted price. If the seller doesn't list them, say ‘not verified for this bundle.’ A standard-box description or photo isn't enough.” |
| Delivered cost or quantity | “My cap is [amount and currency] delivered for **two** units, not per unit. Include mandatory fees, shipping and applicable tax. If one charge is unknown, don't claim the cap is met.” |
| Limited promotion, clearance or free gift | “Verify the deadline, available quantity, eligible variant and total due. Show any free item separately; don't deduct its supposed resale value.” |
| Multi-step purchase | “Consider discounted balance from one seller redeemed at another. Show each step's price, stock, membership, local delivery option and redemption limits. Show total cash needed including fees and unused balance separately. Reject the chain if any step or final stock is unverified; don't buy or redeem the balance.” |
| Conditional coupon or payment stack | “Separate the public price from the headline that requires account status, existing credit, two codes and a payment method. Name every condition and show which discounts actually combine. If not reproducible, report it as conditional only, not a qualifying price.” |
| Rebate, rewards, trade-in or financing | “Compare cash due today with any later benefit. Show a rebate deadline, eligible trade-in grade or financing commitment where applicable. Don't treat a monthly installment, points, or ‘up to’ credit as the item's price.” |
| Member or account-specific offer | “I qualify for [membership] for this watch only. Verify the member price for my selected offer. Label it as restricted; show the public price if verified. Don't assume I also qualify for a targeted coupon or disclose private account details in alerts.” |
| Subscription or trial | “Compare the first three billing periods of [tier] against [cap]. Show what's due today, promo duration, next bill, first regular renewal date and amount, minimum term, fees and cancellation deadline. Flag unknown terms; don't enroll.” |
| Tickets, travel, or a service booking | “Watch [event or itinerary] on [dates] for two people, [seat or service class], with a total cap of [amount and currency] including mandatory fees. Verify availability for both together and the cancellation terms. A per-person teaser doesn't qualify. Don't reserve or book.” |

## Reports and alerts

**Show the best verified options, including misses.**

> Run [watch] once now without changing its schedule. Show the cheapest comparable offer verified **this run** for each target, its seller, price, shipping, and exact live link. Also link every buyable offer that met everything except price and show how far over cap it was. Keep missing evidence, sold listings and duplicates separate. If nothing could be verified, explain the coverage gap instead of recycling yesterday's link.

**Adjust empty reports, not alert thresholds.**

> For my broad-only hottest watch, keep a routine, fully checked empty scan silent. Still report blocked or incomplete checks, unresolved sends and the final check. Don't drop explicit target results if I add a target later.

**Choose a delivery channel.** Use only the channel you intend; destinations below refer to your own preconfigured connections. Don't paste credentials or webhook secrets into a prompt.

| Desired delivery | Prompt for an existing watch |
|---|---|
| Chat only | “Post verified matches in this chat. Keep near-misses in the report; don't email, text or call a webhook.” |
| Email | “Also email new verified matches to [authorized recipient], subject [subject]. Include the live offer link in chat and email. Don't email duplicates or routine reports.” |
| SMS via email gateway | “Use my configured email-to-SMS destination for new verified matches only. Keep the body under 70 characters with no URL and end with ‘Link in chat.’ Post the full link here too.” |
| Webhook | “Send new verified matches to my configured webhook using its secret from [environment variable name]. Never print the secret. Also post the verified link here. Report a failed or uncertain send without automatically sending again.” |

**Set what counts as a new deal.**

> For [watch], alert again on the same offer only below the lowest price you already alerted, not below the last observed price. Treat a genuinely different verified seller or condition as a separate offer. Ignore tracking parameters but preserve variant-specific URL parameters. Keep the existing sent history.

> For [other watch], alert just once per offer even if its price falls. Show later qualifying duplicates as “Already alerted” in chat; don't send a second external alert.

> For [watch], treat a change to verified shipping or availability as materially new only when configured in its offer identity. Preserve meaningful variant parameters, currency and required seller fields. Reconcile existing history before changing keys so an old alert isn't repeated under a new name.

**Explain a suppressed alert without sending.**

> Check why [watch] didn't notify me about [offer]. Distinguish a duplicate from an outstanding claim, missing identity, or an older record needing migration. Don't clear a claim, mark anything sent, or change history to make the check pass.

**Reconcile an uncertain delivery.**

> An alert timed out on [watch]. Check the existing claim and provider evidence. If one channel confirmed delivery, record the partial outcome; if none confirmed and one is uncertain, leave the claim pending. Release only if every attempted channel demonstrably accepted nothing. Don't resend merely because time passed.

## Manage a watch

**Amend without starting over.**

> Update [watch] as of [local date]: add [source], remove [old target], add [new target, required attributes, cap and currency], and exclude [brand], [product] and [category] from all results, including bundles and referrals. Record the dated change and update the effective settings. Keep the schedule, destinations, sent history and every other preference unchanged.

**Pause or resume deliberately.** These are alternatives, not steps to run together.

> I bought what I needed. Pause the entire [watch] now, including every target. Keep its settings and history. Don't do one last scan or send an alert.

> Resume [paused watch] on its saved schedule only if it hasn't expired. Keep its targets and dedup history; don't replay missed checks.

**Set an end date.**

> Set [watch] to expire on [YYYY-MM-DD] in [timezone]. On its first eligible run on or after that date, make one final check, report even if empty, then stop and confirm the schedule was paused. Don't restart a paused watch just to finish it.

**Test without side effects.**

> Validate the [example hottest config](examples/hottest.json) and rank its [fictional candidates](examples/hottest-candidates.json) offline. In disposable test state, simulate a claim, confirmed delivery, duplicate check and expiry. Show the decisions; don't browse, send anything, touch real watch memory or create a schedule.

> For the same fixture, first show all eligible candidates without a cap, then rank the configured number of broad picks. Keep explicit targets separate. Explain missing signals and ties; a simulated result doesn't verify a live offer or a working notification channel.

**Handle a blocked source.**

> On the next authorized run of [watch], use its assigned isolated session and overlap guard. If a merchant requests a human check, stop that source and continue independent eligible sources when safe. Report the gap and verify cleanup of run-owned resources; never reuse personal tabs or bypass the challenge.

For field names and defaults, see the [config schema](references/config-schema.md). For worked examples with expected decisions rather than prompts, see the [offer evaluations](references/offer-evaluations.md) and [discovery evaluations](references/discovery-evaluations.md).
