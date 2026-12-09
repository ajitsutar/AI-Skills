# Annual asset growth and operating accruals

Rank two long-only equity hypotheses independently at a decision close. The asset growth signal favors firms that expanded their balance sheets least over the latest year. The operating accruals signal favors firms whose reported operating cash flow exceeded net income by the largest amount relative to average assets. A profitable company can have weak cash conversion, and a contracting company can be in financial distress.

| Signal | Score, highest first |
|---|---|
| `asset_growth` | One minus current total assets divided by prior-year total assets. A 10% contraction scores +0.10. |
| `operating_accruals` | Current annual operating cash flow minus current annual net income, divided by the arithmetic mean of current and prior year-end assets. Positive values indicate cash flow above earnings. |

Cooper, Gulen and Schill documented a negative relationship between prior asset growth and subsequent stock returns. Sloan examined the persistence of the cash and accrual components of earnings. This annual operating cash flow variant uses a cash-flow statement estimate. Hribar and Collins showed that deriving accruals indirectly from changes in balance-sheet accounts can introduce measurement errors, particularly around acquisitions or divestitures. The skill's existing quality composite also uses cash conversion. This ranking isolates that component on annual filings. [Cooper, Gulen and Schill](https://doi.org/10.1111/j.1540-6261.2008.01370.x) · [Sloan](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2598) · [Hribar and Collins](https://doi.org/10.1111/1475-679X.00041)

## Inputs and timing

Run `python -B scripts/filing_challengers.py examples/filing-challengers-fictional.json`. The same interface supports one or many names.

- Supply the actual decision session, verified listing-to-issuer mapping date and all relevant annual filings and revisions for each issuer. Each report identifies its issuer, accession, fiscal year end, filing date, SIC, currency, total assets, annual consolidated net income and annual consolidated operating cash flow. Use consistent USD units and scope across every amount and both years. Missing values use JSON null. The numerical input range for nonzero amounts is 1e−100 to 1e100 in absolute value.
- The mapping observation must precede the cutoff by 1–365 calendar days. The latest filing date for each fiscal period must precede the decision session. With date-only evidence this defers same-day filings to a later session. Multiple accessions on the latest eligible date for either fiscal period leave both ranks unresolved. A subsequent restatement is eligible only after its own disclosure date.
- Use the two latest distinct fiscal periods available then. Require 330–400 days between the two ends and a latest end at most 550 days old. Both total assets must be positive. Exclude an unknown or financial current SIC (6000–6999) and pairs without confirmed USD. Missing annual income or cash flow suppresses only the accruals score. A numeric zero is observed data.
- Share classes can share an issuer and financials. Supply each ticker once. The output gives ranked score, issuer and ticker, with ties sorted by ticker, plus a coverage row per security. The caller specifies any issuer concentration limits and maps each traded listing to its own price history.
- These checks operate on supplied declarations. Retain the originals, unit/period selection and dated universe; verify amendment coverage, filing-feed availability and delisting proceeds. A period-end date alone supplies no evidence about when a filing could be traded. A date-only archive reconstructed today supports a qualified historical simulation.

For a portfolio comparison, register the universe, holding interval, trade lag, friction, cash treatment and benchmark before inspecting returns. Compare net outcomes on identical dates and show missing eligible names and both favorable and unfavorable windows. [Price-based challengers](equity-challengers.md)
