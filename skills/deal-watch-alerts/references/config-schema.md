# Deal Watch Configuration

Use this reference when creating or updating a reusable deal-watch configuration. YAML is convenient for humans; JSON is better for scripts. Keep secrets, phone numbers, and email addresses out of committed examples unless the user explicitly wants them stored.

## Modes and amendments

Omit `mode` to keep the original targeted watch and its alert identity unchanged. Set `mode: hottest` for a broad discovery watch: it needs neither `items` nor a threshold. [Open-ended example (JSON)](../examples/hottest.json) is runnable offline, uses only synthetic sources, and authorizes no external delivery. To add a specific target to that watch, use the same item shape as below without replacing the broad scan.

| Field | Meaning |
|---|---|
| `max_items` | Positive integer; default 5 broad picks. This is a ceiling, not a quota. Explicit target outcomes are separate. |
| `hotness` | Criteria list: `discount` (comparison against an evidenced usual price, not just MSRP), `popularity` (votes or engagement in context), `time_sensitivity` (verified deadline or limited availability). Show the signal and its source; missing evidence is not a positive signal. |
| `empty_run_report` | `brief` by default or `silent` for a routine empty hottest scan. Never hide failures, target outcomes or the final expiry report. |
| `exclusions` | Optional object with `brand`, `product`, `category` lists. They apply to **all** candidates, not just broad picks. Normalize case and whitespace, use supported aliases and category membership, and inspect bundle components; do not treat a missing relevant classification as proof of eligibility. Do not report excluded offers as near-misses. These are additional to domain restrictions. |
| `amendments` | Append a local `date` and human-readable `change` for each authorized change. In the same edit update the effective fields (sources, target, preference or exclusion); do not infer settings by replaying free text. Keep the watch name, memory location, prior sent keys and lifecycle checkpoint stable. |
| `expires_at` | Optional local calendar date (`YYYY-MM-DD`) in the watch's configured scheduler timezone. Without it the existing schedule is unchanged. On the first eligible run whose local date is on or after it, reconcile pending sends, perform one final check, report even if empty and disable future checks. Persist completion even when scheduler control is unavailable; disclose any unconfirmed pause. A late delivery is not permission to replay intermediate runs. |

## Running the open-ended example

No migration, re-keying, or new validator step is required for an existing targeted watch. Keep its original runner and use these additional run controls when adopting the new fields. An authorized change to sources, preferences or expiry is not permission to change notification channels or resume a paused schedule.

From the skill directory, these commands exercise policy only. The fixture contains an invented observation, not a live or sendable offer.

```sh
python -B scripts/watch_run.py validate --config examples/hottest.json
python -B scripts/watch_run.py plan --config examples/hottest.json --today 2030-01-20 --state example-final.json
python -B scripts/watch_run.py rank --config examples/hottest.json --today 2030-01-20 --state example-final.json --candidates examples/hottest-candidates.json
```

For a real run use the actual local date, the watch's own durable state path, and fresh observations. The parent verifies each selected offer, deduplicates multiple referrals and supplies its `offer`, exclusion classifications, and positive evidence-based scores (0 to 100 on comparable scales) for the configured signals. Keep the underlying source and observation with the run. The helper trusts `verified: true`; it does **not** verify pages or infer discounts. Missing signals contribute zero; ties keep input order. `rank` returns broad picks under `selected`, explicit matches under `targets` for a mixed watch, plus rejected and over-limit indices. Only eligible picks go to the existing alert workflow, never the fixture.

Hold the existing per-watch overlap guard through the final run. `plan` returns `final_due` on the first eligible date at or after expiry without a final receipt: run the check and record the final report, even if coverage is partial. Reconcile any pending report/send with its existing checkpoint before another attempt; uncertain delivery is not permission to resend. Only after confirmed final reporting, call `finalize --report-confirmed` with the same config, local date and state. Then pause that schedule using the host's supported control and verify it. A subsequent `finalized` result skips all discovery and notifications, including if pausing the scheduler failed. The helper never pauses an automation itself. Never complete a watch merely because its end date arrived while it was paused.

## Example targeted configuration

```yaml
watch_name: "short-human-name"
mode: "targeted"  # Optional; old configs need no migration.
browser:
  mode: "headless"
  isolation: "dedicated_profile"
  profile_id: "short-human-name"
  overlap_policy: "fail_closed"
  continue_on_source_error: true
  navigation_timeout_seconds: 45
  settle_seconds: 3
  checkpoint_file: "./deal_scan_checkpoint.json"
memory:
  file: "./deal_alert_memory.json"
  duplicate_policy: "stable_key"
  treat_lower_price_as_new: true
  strip_tracking_parameters: true
  key_fields:
    - "store"
    - "product_id_or_url"
    - "item_id"
    - "model"
    - "variant"
    - "condition"
    - "seller"
    - "currency"
  required_key_fields:
    - "store"
    - "product_id_or_url"
    - "item_id"
    - "model"
    - "variant"
    - "condition"
    - "seller"
source_scope: "discover"  # Use "only_listed" for an explicit allowlist.
sources:
  - name: "Example merchant"
    type: "retailer"
    enabled: true
    urls:
      - "https://example.com/product"
    search_queries:
      - "exact item search query"
items:
  - id: "item-1"
    label: "Target A"
    threshold:
      amount: 100  # Synthetic fixture; use the user's cap.
      currency: "USD"
      comparator: "<="
    required:
      identity_terms: ["Target A"]
      attributes:
        format: "compact"
      included_items: ["component A"]  # Must be listed on this selected offer.
      reject_terms: ["incomplete"]
    condition:
      accepted_labels: ["Good", "Excellent", "Premium"]
      evidence_required:
        exterior: "light wear or better"
      reject_labels: ["Fair", "Acceptable", "Poor", "Parts only"]
notifications:
  chat:
    enabled: true
  email:
    enabled: false
    to: []
    subject: "Deal"
  sms_email_gateway:
    enabled: false
    to: null
    subject: "Deal"
    max_chars: 70
    no_urls: true
  webhook:
    enabled: false
    url_env: null
```

## Field Guidance

- `watch_name`: stable name for automation logs, memory files, and summaries.
- `browser.mode`: use `headless` for unattended checks unless the user explicitly requires a visible browser.
- `browser.isolation`: use `dedicated_profile` for a watch-specific authenticated profile or `per_run_profile` for an isolated run copy. Never point at the user's everyday browser profile.
- `browser.profile_id`: stable, watch-specific identifier. Different automations must not share one profile.
- `browser.overlap_policy`: use `fail_closed` when a profile is already active, or `isolated_copy` only when the launcher can safely create independent run profiles. Do not coordinate unrelated watches with one global browser lock.
- `browser.continue_on_source_error`: when true, checkpoint the failed source, restart the isolated worker if needed, and continue. Browser-isolation or authentication-integrity failures still stop the run.
- `browser.navigation_timeout_seconds` and `browser.settle_seconds`: bound page waits. A timeout or blank page becomes `unverifiable`, never `no_match`.
- `browser.checkpoint_file`: absolute path for recurring automations. Write source status after every source so a later failure does not erase completed coverage.
- `memory.file`: path to JSON memory. Use an absolute path for recurring automations.
- `memory.duplicate_policy`: currently only `stable_key` is supported.
- `memory.treat_lower_price_as_new`: must be YAML/JSON boolean `true` or `false`, not a quoted string. When true, only a price below the best prior alert for the same offer is new; increases remain duplicate.
- `memory.strip_tracking_parameters`: must be a boolean. It removes fragments and common ad/tracking query parameters from fallback URL identity while preserving meaningful query parameters.
- `memory.key_fields`: non-empty list of fields that define the same offer. `price` is handled by the lower-price policy and is ignored here; `currency` is always added. The configured fields must produce at least one populated non-currency identity value. Add `shipping` or `availability` only when a change should define a materially different offer.
- `memory.required_key_fields`: optional subset of `key_fields` that must be populated before computing, claiming, or committing an alert key. Use it for seller, condition, selected variant, and other evidence whose absence could otherwise create an unstable key. Omit only fields genuinely optional for that watch.
- `source_scope`: use `discover` by default; save `only_listed` when the user restricts the watch to named sites. An existing restriction still applies if this field is absent.
- `sources`: optional seeds in discovery mode; required in allowlist mode. Include eligible user-required entries. The saved sources are not a worker roster or a coverage record: derive the eligible, deduplicated domain plan anew before each run's assignments (see `SKILL.md`). Do not persist discovered merchants as new watch settings without authorization.
- `sources[].type`: use `retailer`, `marketplace`, `deal_aggregator`, `search`, or `api`.
- `sources[].priority`, `location`, `radius_miles` and `fulfillment_preference`: honor existing priorities and any user-specified area or pickup preference. Do not infer an address or contact sellers.
- `sources[].urls`: direct product, search, or saved-filter URLs. Prefer direct product URLs when variants matter.
- `sources[].search_queries`: exact search queries to use when direct URLs fail or when discovery is needed.
- `items[].threshold.comparator`: use `<=` for "at or below"; use `<` only for strict "below".
- `items[].required.identity_terms`: terms that must describe the selected offer or final merchant page.
- `items[].required.attributes`: configured item-specific fields. Do not assume the set; use whatever matters for the item.
- `items[].required.included_items`: accessories/components the selected offer must explicitly include. Distinguish explicitly absent from unlisted/unverified; neither satisfies the requirement.
- `items[].required.reject_terms`: terms that disqualify a candidate even if the title looks promising.
- `items[].condition`: omit if condition is irrelevant, but never omit if the user cares about refurbished, open-box, used, ticket view, seat obstruction, expiration date, warranty, or similar quality rules.
- `notifications`: configure only channels the user explicitly authorizes.

## Stable Deal Key

In a hottest watch, pass the **unchanged** verified broad offer to the memory helper with `deal_kind: frontpage`, `store`, `final_url`, `title`, `currency` and numeric `price`. Use the canonical merchant destination and stable deal title, not the referring frontpage, referral URL, countdown or vote count. No fictitious item ID, condition or variant is needed. Identity and sent price are separate so price increases remain duplicates under the existing directional policy. Use the same memory file and config for every claim and commit.

An added explicit target uses the targeted key even when `mode: hottest`; leave off `deal_kind: frontpage`. Route a matching offer only once. When an amendment changes how a previously reported offer is classified, reconcile the existing sent/claimed entry before notifying under a different key; a mode change alone is not a new deal.

Build a stable key from fields that define whether a user would consider the alert materially new:

```text
offer identity: store | product_id_or_final_url | item_id | selected_variant_fields | condition | seller | currency
alert key: offer identity + normalized price when lower-price repeats are enabled
```

Do not put `price` in `key_fields`; `treat_lower_price_as_new` handles it directionally so a decrease can alert while an increase does not. Currency is always part of identity. The helper canonicalizes case/whitespace and structured variants, sorts meaningful URL query parameters, and excludes fragments and common tracking parameters by default. Never use session IDs, estimated tax, page-load timestamps, or ad click IDs as identity.

For concurrent or recurring runs, call `deal_memory.py claim` immediately before sending and `commit` after any confirmed delivery. Release only when every attempted provider proves it accepted nothing; leave partial or ambiguous transactions committed or pending as described in `notification-playbook.md`. Claim expiry is advisory and never clears a claim automatically. Pass the same `--config` to `key`, `check`, `claim`, `commit`, and `record`; changing policy between operations changes the keys.

The memory helper and browser worker solve different races. Memory claims suppress duplicate notifications. Browser isolation prevents profile corruption and cross-run page interference. Configure both; never rely on the memory lock to make a shared Chrome profile safe.

## Candidate Result Shape

Use this shape when handing candidates to `scripts/deal_memory.py`:

```json
{
  "store": "Example merchant",
  "product_id": "A",
  "product_url": "https://merchant.example/offers/a",
  "item_id": "item-1",
  "model": "Target A",
  "variant": {
    "format": "compact"
  },
  "condition": "Refurbished - Good",
  "seller": "Example Seller",
  "price": 90,
  "currency": "USD"
}
```

## Example User Prompt

```text
Use $deal-watch-alerts to watch:
- Use hottest mode with discovery from credible current deal feeds.
- Exclude the makers and categories in my saved config, not my chat history.
- Also check my explicitly configured target against its own cap and required contents.
- Notify: post in chat and send SMS through my email-to-SMS gateway
- Memory file: ./deal_alert_memory.json
```
