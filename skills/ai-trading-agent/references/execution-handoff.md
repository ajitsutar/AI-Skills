# Pure formatting and policy-aware host handoff

The formatter prepares a payload; it does not dispatch an order or grant authority.
Research diagnostics remain advisory. The host separately follows the user's
selected [execution policy](execution-modes.md): paper, approval or autonomous.
Prompts supply order instructions and scope, and cannot silently change the mode.
An explicit user request is required for any persisted mode change.

## What to hand over

For recurring dollar instructions, use the [source-bound recurring intent
route](fractional-shares.md#an-unmapped-dollar-intent-artifact). Retain the full
original instruction and fixture, bind explicit currency evidence with intent
scope, and deliver the generated summary. Missing adapter input is unresolved
mapping, not proof the user omitted a currency. Hashes bind bytes, not semantic
scope, authorization or native capability. The lower-level constructor remains
an unbound economic formatter; no route adds an execution gate.

Include the requested instrument, side, dollar amount or quantity, order details
and relevant context already given. Preserve an explicit limit instruction. For a
purchase without a specified type, use a market-order handoff preference. Do not
silently round small allocations to whole shares or change dollar instructions
into fixed quantities. Native dollar inputs may be converted to shares at a recent
price; exact spending or a hard final debit is not guaranteed merely by that name.

`scripts/execution_handoff.py` is a pure local formatter with `handoff(payload)`
and a JSON-stdin CLI. It preserves the supplied broker payload in memory and
returns advisory handoff information without contacting a broker. CLI output
redacts private account/authentication fields. It requires no policy file,
ledger, grant, ticket, model output or data threshold. Use real host tool schemas
when mapping an action; do not invent unavailable parameters or tool names.

For an optional private receipt binding a specific source file/hash/pointer to
this exact payload, or comparing a proposed payload with it, see
[handoff preservation](run-and-report.md#handoff-preservation). Differences are
reported without changing the original handoff or imposing an execution condition.

Research helpers can validate their own inputs, report missing evidence or decline
to calculate an unsupported statistic. Those are mathematical/data limitations,
not execution gates. Likewise, a score or an Eligible/Watch research label is not
a broker permission. A failed volatility fit does not prevent the host handoff.

## Outcome reporting

When explaining a handoff, identify what the request states, what the host
would need to map a concrete order, and what actually ran. A request to explain
a dollar-denominated market order establishes the sizing basis and order type.
Record the side, instrument, amount, specific currency and broker payload only
when supplied. Keep each unspecified term visible.
Label any payload you construct to illustrate the explanation as an example.

Describe monitoring and post-fill accounting as separate steps.

- **Monitoring** follows order and fill updates. Report each observed status,
  executed quantity and remaining open quantity with its evidence and time.
  A partial fill can coexist with an outstanding order.
- **Post-fill accounting** reconciles each confirmed execution once against
  the position change and cash debit or credit, including the reported price,
  quantity, fees, currency and settlement status. For example, a confirmed
  partial purchase of two shares at USD 10 with a USD 0.20 fee adds two shares
  and represents a USD 20.20 outlay under those assumed terms. The unfilled
  remainder contributes no position. Keep the settlement date and settled
  cash balance unknown until evidence supports them.

For a conceptual request, label both steps as illustrative when no order or
fill was observed. Preserve that attribution in the answer and any structured
companion. This explanation requires no broker call or balance update.

Report the actual host/broker outcome: proposed, submitted, acknowledged, partial,
filled, rejected or unknown as supported by its evidence. A zero exit code, empty
object or absence from one query does not establish whether an order exists.
Keep full broker evidence private and distinguish reported facts from inference.
The skill does not orchestrate retries, cancellations, reconciliation or background
monitoring; those belong to the actual host/broker workflow. It does not modify
old runtime databases or broker orders during an upgrade.

Under an autonomous policy, do not ask again for an already-authorized action.
Under approval, require order approval; under paper, do not submit live orders.
Actual host/platform/broker confirmations remain external requirements.

Execution-time price changes, quote age and research-to-market price drift do not
trigger a skill threshold, pause or repeat approval. Preserve the user's accepted
market-price uncertainty; state the research as-of time without making it a
condition for the host handoff.

The optional mode formatter reads the selected policy and preserves task context;
it is not an execution result. Its advisory flags cannot bypass the policy or
prevent an otherwise authorized action on a host that permits it. The original
pure handoff API remains policy-free because formatting performs no transaction.

Each execution task, including each schedule, has a separate policy bound to its
stable `task_id`. New tasks default to paper; no global mode or other task's policy
may supply authority. Verify the current task identity against its file before
actions. Only an explicit user request changes that task's mode. Initialization
creates paper only when absent and preserves an existing valid matching policy;
invalid or wrong-task files are errors. See [per-task policy](execution-modes.md).

## Document native submission capabilities

For a requested capability review, run `python -B scripts/execution_handoff.py --describe-submission` with a JSON object on standard input. An empty object reports missing evidence. Provide `host_order_operation`, `account_instrument_order_entitlement` and `task_order_authority` separately when evidenced. Each entry takes a status of `SUPPORTED`, `UNSUPPORTED` or `UNKNOWN` and a short nonsecret `basis`. Report all three observations in the handoff explanation. For the account observation, identify which instrument and order basis the actual account may submit. Authentication, cash, an accepted payload shape and a tool listing alone leave that account entitlement unknown. Use only observations already authorized for that task. The diagnostic does not execute an order.

### Explain a dollar-denominated market handoff

For a conceptual workflow that asks for a native dollar market handoff, run
`python -B scripts/execution_handoff.py --describe-submission --order-basis native-dollar-market`
with the available submission evidence on standard input. An empty JSON object leaves those
observations unknown. Explain the requested denomination in the delivered answer even when
the workflow supplies no symbol, amount or host schema. A host that supports the requested
basis receives the native dollar amount. A future broker conversion into a number of shares
depends on the actual execution and price. If the host supports only share quantities or the
schema is unknown, report that limitation and preserve the original dollar intent.

When formatting a supplied market payload, pass it through the ordinary formatter and retain
the exact native amount value. The denomination summary identifies a contradictory sizing field
when an explicit basis was requested. Keep the evidence and any conflict visible. The formatter
performs no submission, conversion or entitlement check.
