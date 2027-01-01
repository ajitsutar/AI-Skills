# One research question, one report

Start in the skill directory. Each line below runs a complete fictional example. The command selects a local interpreter, checks the numerical libraries and time zone, validates the supplied history and prints a Markdown report. It does not submit orders, install packages or fetch data.

| Question | Command | Check on the example |
|---|---|---|
| Did annual revenue growth clear my hurdle? | `python -I -B scripts/desk.py --example revenue` | Growth is 12%. The later filing is unavailable. |
| Is the historical loss tail within my limit? | `python -I -B scripts/desk.py --example risk` | The worst daily loss is 6%. The tail includes half of the next loss. |
| How much of daily return moved with the market and style? | `python -I -B scripts/desk.py --example factors` | The regression uses 32 returns and two lags. |
| Which asset leads after adjusting for market exposure? | `python -I -B scripts/desk.py --example momentum` | TWO lacks a starting price and leaves the ranking. |
| When would a moving-average signal have filled? | `python -I -B scripts/desk.py --example crossover` | Two fills. The final signal has no following open. |

## Join CSV exports

Use `python -I -B scripts/desk.py --raw NAME - --json` with a single JSON request on standard input, or replace the dash with its path. Set `workflow` to NAME. Supply `files` as an object mapping arbitrary unique labels to CSV **text**, plus the fields below at the top level. The command never opens a path from a CSV or from `files`. Include only the required tables. Keep the original files and the exact JSON bytes for replay.

| NAME | Additional fields |
|---|---|
| `revenue` | `ticker`, ten-digit string `cik`, one US GAAP tag `concept`, offset timestamp `as_of`, fractional `hurdle` |
| `risk` | `start`, `cutoff`, `weights` by ticker summing to one, confidence `p`, fractional budget `es_limit` |
| `factors` | `start`, `cutoff`, `asset`, `market`, style proxy `growth`, `lags`, absolute t-statistic `threshold` |
| `momentum` | `start`, `cutoff`, `market`, list of other tickers `candidates`, `lookback`, `skip`, `beta_days`, `min_pairs` |
| `crossover` | `start`, offset close timestamp `as_of`, `symbol`, `fast`, `slow`, `initial_cash` |

Use ISO dates for both inclusive session endpoints. Numeric parameters are JSON numbers. For example, this fictional two-session request gives a 2% daily loss against a 3% limit. Two days illustrate the calculation only.

```json
{
  "workflow": "risk", "start": "2024-01-02", "cutoff": "2024-01-03",
  "weights": {"ONE": 1}, "p": 0.95, "es_limit": 0.03,
  "files": {
    "ids": "id,ticker,divisor\nA,ONE,100",
    "hours": "day,bell,end,stamp,receipt\n01/02/2024,2024-01-02T14:30:00Z,2024-01-02T21:00:00Z,2024-01-02T21:00:00Z,2024-01-02T21:00:00Z\n01/03/2024,2024-01-03T14:30:00Z,2024-01-03T21:00:00Z,2024-01-03T21:00:00Z,2024-01-03T21:00:00Z",
    "marks": "id,day,open,high,low,close,adj,volume\nA,01/03/2024,1000,1000,980,980,980,50\nA,01/02/2024,1000,1000,1000,1000,1000,50"
  }
}
```

**Daily prices.** Supply these exact headers in any column order. Tables can arrive unsorted.

- One `id,ticker,divisor` table with a one-to-one mapping for the window. Verify the security history separately. A reused ticker needs disambiguation before import.
- One `day,bell,end,stamp,receipt` table listing every expected session. Use New York session dates in MM/DD/YYYY and offset timestamps for open, close, bar and availability. Bar and availability must equal the close. Confirm the actual receipt independently. Every included session and its hours must match the bundled calendar.
- One or more `id,day,open,high,low,close,adj,volume` tables. Divide prices by the instrument divisor for USD. Use `adj` for adjusted closes. Crossover scales open, high and low by `adj / close`, with volume in shares. This produces synthetic adjusted opens for research. The adjustment ratio uses closing information. Verify its effective date and vintage independently before interpreting any opening fill. Crossover checks the full bar. The other three use only adjusted closes. An absent row, empty mark or `NA` is a gap. Only momentum can use incomplete histories, under its pair and exclusion rules. No interpolation.

**Annual filings.** Supply one `issuer,accn,filed,accepted,form` table and one `issuer,accn,tag,unit,multiplier,begin,end,amount` table. Use ten-digit issuer IDs, original ASCII accession strings in 10-2-6 digit groups separated by hyphens and ISO dates. Join the issuer and accession together. Multiply each qualifying USD amount by its multiplier. Use the annual selection rules below. A filed date becomes usable at the next New York midnight. If supplied, an acceptance timestamp needs an offset and must fall between period end and filing date inclusive in New York. It never advances availability. Verify the issuer-to-ticker mapping separately.

Use positive powers of ten for divisors and multipliers, including one and decimal fractions. Use plain decimal CSV values with at most 24 digits on each side of the decimal point. Existing range checks still apply. Overprecise annual dollar amounts and crossover closes that would change on conversion to the working numeric format block the report. A malformed schema or join can block the entire import, including unparseable date keys. Data after the cutoff never supplies a return or a filing revision. Use the prepared route below for other layouts, with a documented conversion.

The raw launcher checks the selected interpreter, package ranges, time zone and numerical imports on each call. Four workflows probe linear algebra. Factors, prepared runs and `--check` use the broader statistics and optimization probe. A raw success establishes only the requested workflow. The output hashes the original request including its CSV texts. For `BLOCKED`, preserve the reason and missing fields and check the source before retrying.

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

For `risk`, `factors` and `momentum`, give sorted unique ISO `dates`, a matching inclusive `cutoff` and `closes` mapping each symbol to aligned positive adjusted prices. Provide an explicit null for a missing observation. Only momentum permits retained gaps. Use a consistent series and adjustment basis for all names. Do not forward-fill. The desk calendar covers 2000-01-01 through 2028-12-31. It combines the original regular XNYS history with a separately verified extension from 2026-12-04 using exchange_calendars 4.13.2 and the [NYSE schedule](https://ir.theice.com/press/news-details/2025/NYSE-Group-Announces-2026-2027-and-2028-Holiday-and-Early-Closings-Calendar/). Daily desk reports block an analysis window outside that range. A sorted `sessions` list adds a consistency check and cannot extend the range. Omitting a day from both prices and the supplied calendar still blocks a report. Check actual closures against exchange notices, especially for projected sessions. Supply complete structure even for later records, whose values do not enter the calculation.

**Precision.** Daily panel prices must be between 1e-12 and 1e15 inclusive. After JSON decoding the decimal representation must have at most 24 digits and exponent at least −24. JSON fractions use binary floating point on input. Display rounding can conceal small differences. Use the returned decision and full numeric fields, and check borderline results against original source precision.

**Risk.** Supply matching nonnegative `weights` totaling exactly one, `p` from 0.5 through 0.9999 and an `es_limit` from zero through one. Buy at first close and hold fixed shares. Daily loss is minus the simple portfolio return. The empirical quantile is the smallest loss with cumulative mass at least p. Expected shortfall averages the largest (1-p) times the number of returns, prorating the last observation. BREACH requires a strict excess over the limit after converting expected shortfall and the limit to binary64. Values indistinguishable at that precision count as equal. WITHIN does not establish future safety. See [risk and validation](quant-research.md).

**Factors.** Supply `asset`, `market` (default SPY), `growth` (default VUG), exactly those three price histories, integer `lags` from 0 through n-2 and an optional positive `threshold` (default 1.96). For at least 20 daily returns, regress the asset's simple return on a constant, the market return and growth minus market, with a zero risk-free rate. Bartlett HAC uses both directions with weights 1-j/(lags+1) and covariance correction n/(n-3). Compare the intercept divided by its standard error with the positive and negative threshold. Inside or at the boundaries the result is UNCLEAR. Singular, ill-conditioned and zero-residual fits cannot support this test. Return dates designate ordering only. An intercept depends on this sample and these controls. Even a significant estimate cannot establish persistent alpha.

**Momentum.** Supply `market` (default SPY), at least one candidate, `lookback`, `skip`, `beta_days` and `min_pairs`. Use integer session counts with 0 <= skip < lookback and 2 <= min_pairs <= beta_days. Both windows must fit. The horizon spans t-lookback to t-skip for cutoff t. Subtract beta times market return from asset return over that horizon. OLS beta with an intercept uses only complete adjacent market and asset return pairs in the final beta_days intervals through t. Drop missing endpoints or cutoff marks, insufficient pairs and undefined market variance. A flat asset against a varying market has zero beta. Alphabetical order breaks an exact score tie. The note identifies a tie for first place before display rounding. Report the leader and exclusions. The ranking cannot identify omitted securities.

### Annual revenue

Set `workflow` to `revenue`. Supply `ticker`, issuer `cik` as a string, one US GAAP revenue tag in `concept`, growth `hurdle`, offset-aware `as_of` and a matching SEC companyfacts `payload`. The ticker is a label. Verify the CIK and concept independently. Use ASCII digits for the CIK and the three accession groups of 10, 2 and 6 digits separated by hyphens. Check any lookalike character against the filing before submitting a correction. Use USD 10-K or 10-K/A periods of 350-380 inclusive days. A filing becomes eligible at midnight in New York on the following calendar day. Compare the two latest distinct annual ends available. Keep the greatest filing date and then accession for each end. A conflicting value on the same revision blocks the calculation. EXPAND means growth strictly exceeds the hurdle. REVIEW includes equality. Reconcile context, amendments, acquisitions and any missing intervening year before treating the growth as comparable. This date policy cannot establish the actual dissemination time.

### Moving-average replay

Set `workflow` to `crossover`. Supply `symbol`, offset-aware `as_of` at the last included close, integer periods 0 < `fast` < `slow`, optional positive `initial_cash` (default 100) and consecutive regular daily `bars`. Each bar has positive OHLC and volume, session open and close, timestamp and explicit availability as shown in the sample. The timestamp, availability and session close must be the same instant. All included sessions must fall within the bundled range above and match exchange hours, including early closes.

Begin in cash. Use simple averages of the latest completed closes. No trade on the first complete window. A move in the fast-minus-slow difference from nonpositive to positive targets full investment, from nonnegative to negative targets cash. Fill at the next supplied open using fractional shares with no cash interest. Ignore redundant trades and leave a final signal unfilled. Equity and drawdown use close marks. A modeled open is an assumption about execution. A final signal that would change holdings remains unfilled without the next open.
