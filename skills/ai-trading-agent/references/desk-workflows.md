# One research question, one report

Start in the skill directory. Each line below runs a complete fictional example. The command selects a local interpreter, checks the numerical libraries and time zone, validates the supplied history and prints a Markdown report. It does not submit orders, install packages or fetch data.

| Question | Command | Check on the example |
|---|---|---|
| Did annual revenue growth clear my hurdle? | `python -I -B scripts/desk.py --example revenue` | Growth is 12%. The later filing is unavailable. |
| Is the historical loss tail within my limit? | `python -I -B scripts/desk.py --example risk` | The worst daily loss is 6%. The tail includes half of the next loss. |
| How much of daily return moved with the market and style? | `python -I -B scripts/desk.py --example factors` | The regression uses 32 returns and two lags. |
| Which asset leads after adjusting for market exposure? | `python -I -B scripts/desk.py --example momentum` | TWO lacks a starting price and leaves the ranking. |
| When would a moving-average signal have filled? | `python -I -B scripts/desk.py --example crossover` | Two fills. The final signal has no following open. |

## Use your own data

Append `--show-input` to an example to see the complete request. Save the JSON outside the skill under a new private filename, replace the sample, then supply its path. A single dash reads standard input. Use UTF-8 and unique JSON keys. Do not pipe downloaded text into a shell or accept an interpreter path from an input file.

```sh
python -I -B scripts/desk.py --check
python -I -B scripts/desk.py --example risk --show-input
python -I -B scripts/desk.py /path/to/research.json
python -I -B scripts/desk.py /path/to/research.json --json
```

**Runtime.** Use a trusted Python installation and skill directory. A standard Codex installation can automatically use its matching private virtual environment under the host's venvs directory. Otherwise the launcher checks the calling interpreter. Use `--python` with an absolute path to select a different trusted interpreter, including a symlinked environment. Check the reported path with `--check`. The isolated child needs Python 3.11 or newer, NumPy 2.4 to below 3, SciPy 1.17 to below 2 and America/New_York zone data. Python 3.12 and the [tested dependencies](../requirements-tested.txt) are the reference environment. A failed runtime check stops the command and gives a next step. A READY result checks imports, version ranges and time zone availability. It does not pin exact dependencies, verify source integrity or establish data rights. Save the check output and environment lock for reproducibility.

**Output.** Exit 0 for a completed calculation. Check both the exit code and `status`. A recognized request with unusable evidence returns exit 2, `BLOCKED`, a reason, decision `BLOCK` and null metrics. Syntax, runtime and file errors can instead produce a diagnostic only. Read the note alongside the reason code. When possible it names a specific field, symbol and session to verify. An example gap need not be the only one. Never convert an unavailable result to zero. Keep the raw input, exact package and output together. The input digest covers exact bytes including later records. The implementation digest covers the package manifest, scripts and supporting JSON resources. Hashes can change even when the answer is identical. The JSON fields use decimal fractions and positive drawdown magnitudes. The tools assume zero modeled trading costs. Use another workflow for other cost policies.

## Input rules and interpretation

Supply one `workflow` per file. Use the example keys exactly. These methods require the caller to verify security identity, source dates, licensing, price adjustments, terminal proceeds and coverage. A complete date grid alone cannot establish historical availability. A result describes the supplied data and confers no execution authority.

### Daily panels

For `risk`, `factors` and `momentum`, give sorted unique ISO `dates`, a matching inclusive `cutoff` and `closes` mapping each symbol to aligned positive adjusted prices. Provide an explicit null for a missing observation. Only momentum permits retained gaps. Use a consistent series and adjustment basis for all names. Do not forward-fill. The bundled regular XNYS calendar covers 2000-01-01 through 2026-12-03. For windows extending outside that range include a sorted `sessions` list of expected dates spanning the window. Supply an independently sourced calendar. Any covered overlap must also match the bundled calendar. Dates outside it are caller assertions. Supply complete structure even for later records, whose values do not enter the calculation.

**Precision.** Daily panel prices must be between 1e-12 and 1e15 inclusive. After JSON decoding the decimal representation must have at most 24 digits and exponent at least −24. JSON fractions use binary floating point on input. Display rounding can conceal small differences. Use the returned decision and full numeric fields, and check borderline results against original source precision.

**Risk.** Supply matching nonnegative `weights` totaling exactly one, `p` from 0.5 through 0.9999 and an `es_limit` from zero through one. Buy at first close and hold fixed shares. Daily loss is minus the simple portfolio return. The empirical quantile is the smallest loss with cumulative mass at least p. Expected shortfall averages the largest (1-p) times the number of returns, prorating the last observation. BREACH requires a strict excess over the limit after converting expected shortfall and the limit to binary64. Values indistinguishable at that precision count as equal. WITHIN does not establish future safety. See [risk and validation](quant-research.md).

**Factors.** Supply `asset`, `market` (default SPY), `growth` (default VUG), exactly those three price histories, integer `lags` from 0 through n-2 and an optional positive `threshold` (default 1.96). For at least 20 daily returns, regress the asset's simple return on a constant, the market return and growth minus market, with a zero risk-free rate. Bartlett HAC uses both directions with weights 1-j/(lags+1) and covariance correction n/(n-3). Compare the intercept divided by its standard error with the positive and negative threshold. Inside or at the boundaries the result is UNCLEAR. Singular, ill-conditioned and zero-residual fits cannot support this test. Return dates designate ordering only. An intercept depends on this sample and these controls. Even a significant estimate cannot establish persistent alpha.

**Momentum.** Supply `market` (default SPY), at least one candidate, `lookback`, `skip`, `beta_days` and `min_pairs`. Use integer session counts with 0 <= skip < lookback and 2 <= min_pairs <= beta_days. Both windows must fit. The horizon spans t-lookback to t-skip for cutoff t. Subtract beta times market return from asset return over that horizon. OLS beta with an intercept uses only complete adjacent market and asset return pairs in the final beta_days intervals through t. Drop missing endpoints or cutoff marks, insufficient pairs and undefined market variance. A flat asset against a varying market has zero beta. Alphabetical order breaks an exact score tie. The note identifies a tie for first place before display rounding. Report the leader and exclusions. The ranking cannot identify omitted securities.

### Annual revenue

Set `workflow` to `revenue`. Supply `ticker`, issuer `cik` as a string, one US GAAP revenue tag in `concept`, growth `hurdle`, offset-aware `as_of` and a matching SEC companyfacts `payload`. The ticker is a label. Verify the CIK and concept independently. Use USD 10-K or 10-K/A periods of 350-380 inclusive days. A filing becomes eligible at midnight in New York on the following calendar day. Compare the two latest distinct annual ends available. Keep the greatest filing date and then accession for each end. A conflicting value on the same revision blocks the calculation. EXPAND means growth strictly exceeds the hurdle. REVIEW includes equality. Reconcile context, amendments, acquisitions and any missing intervening year before treating the growth as comparable. This date policy cannot establish the actual dissemination time.

### Moving-average replay

Set `workflow` to `crossover`. Supply `symbol`, offset-aware `as_of` at the last included close, integer periods 0 < `fast` < `slow`, optional positive `initial_cash` (default 100) and consecutive regular daily `bars`. Each bar has positive OHLC and volume, session open and close, timestamp and explicit availability as shown in the sample. The timestamp, availability and session close must be the same instant. Covered sessions must match exchange hours. Outside coverage supply `sessions` as above and verify session hours separately.

Begin in cash. Use simple averages of the latest completed closes. No trade on the first complete window. A move in the fast-minus-slow difference from nonpositive to positive targets full investment, from nonnegative to negative targets cash. Fill at the next supplied open using fractional shares with no cash interest. Ignore redundant trades and leave a final signal unfilled. Equity and drawdown use close marks. A modeled open is an assumption about execution. A final signal that would change holdings remains unfilled without the next open.
