# Four price-based stock-selection challengers

Use these four independent rankings to compare long-only stock-selection hypotheses at a decision close. A security can rank highly on one and poorly on another. An investable test also needs a dated universe, portfolio rules, subsequent observations, costs and a matched comparator. The scorer produces security-level ranks.

## What each signal measures

| Identifier | Rule at the decision close | Highest rank goes to |
|---|---|---|
| `close_high_252` | Current split-adjusted closing price divided by the maximum of the last 252 split-adjusted closes, including the current close. Exclude cash distributions from this price series. | The security closest to its trailing closing high. A ratio of 1 means it closes at that high. |
| `market_residual_momentum` | Split the latest 252 daily return observations chronologically into 126 training, 105 evaluation and 21 skipped sessions. Fit the stock return on a constant and the supplied market return in the training window. Average the 105 subsequent daily forecast errors and divide by the training residual standard deviation. | The largest positive average return unexplained by the frozen one-market fit, per unit of training residual risk. |
| `low_idiosyncratic_volatility` | On the latest 63 paired stock and market returns, fit stock return on a constant and the market. Score the negative residual standard deviation. This is a daily fraction. | The smallest observed residual variation, conditional on the specified market proxy. |
| `short_reversal_21` | Compound the last 21 daily stock total returns, including the most recent session. Change the sign of that cumulative return. | The weakest prior 21-session total return. A stock down 10% scores +0.10. |

Both regressions use ordinary least squares with an intercept. Residual standard deviation is the square root of squared residuals summed and divided by `n − 2`. A constant market series leaves the slope unidentified. A perfectly fitted training path leaves residual momentum without a standardization scale. The implementation treats residual deviations within 32 machine epsilons times the largest absolute stock return as numerical zero. A flat residual path can have a measured residual volatility of zero. Verify that underlying prices represent actual trading before interpreting that result.

The market predictor is a specified broad-market total-return series in the same currency. The two regressions use raw simple returns, without subtracting a risk-free series. Market beta can change during the evaluation interval. Sector, size and value exposures can also contribute to a one-factor residual.

## Research behind the choices

**Closing highs.** George and Hwang ranked stocks by price relative to the prior year's high and compared the strongest and weakest groups, including a six-month holding design. Nearness to a high distinguished some stocks with similar trailing returns. A rebound from a large drawdown can produce high return momentum while leaving price far below its annual high. This implementation fixes the window at 252 exchange sessions and uses closing prices. Its long-only outcome depends on the selected breadth, holding period and price basis. A dividend-reinvested index incorporates cash income and can reach a different high. [George and Hwang, *The 52-Week High and Momentum Investing*](https://www.bauer.uh.edu/tgeorge/papers/gh4-paper.pdf)

**Residual momentum.** Blitz, Huij and Martens estimated rolling three-factor regressions on 36 monthly observations and ranked the prior year's residual returns, excluding the latest month and scaling by residual dispersion in the ranking period. They studied a long–short decile spread. The daily one-market challenger here uses an earlier, disjoint fit window and keeps its coefficients and risk scale fixed while measuring subsequent errors. This specification lets a researcher distinguish a market rally from a stock's relative strength with one retained market series. Multi-factor exposure and long-only returns need separate measurement. [Blitz, Huij and Martens, *Residual Momentum*](https://repub.eur.nl/pub/22252/ResidualMomentum-2011.pdf)

**Residual volatility.** Ang, Hodrick, Xing and Zhang found low subsequent average returns for stocks with high historical residual volatility against the Fama–French model. Here the score uses 63 sessions and one market predictor. Stocks exposed to a common industry shock can therefore look individually volatile, and a portfolio of individually low-residual-risk stocks can still concentrate in one industry. Stambaugh, Yu and Yuan found that the volatility–return relationship varied with their measure of overpricing. Measure industry concentration, market beta and both upside and downside relative to the benchmark. [Ang, Hodrick, Xing and Zhang, *The Cross-Section of Volatility and Expected Returns*](https://www.nber.org/papers/w10852) · [Stambaugh, Yu and Yuan, *Arbitrage Asymmetry and the Idiosyncratic Volatility Puzzle*](https://www.nber.org/papers/w18560)

**Short-term reversal.** Jegadeesh documented negative first-order monthly serial correlation in individual equity returns. French's short-term reversal factor uses size and prior-return portfolios and holds opposing legs. The challenger ranks a 21-session return and evaluates only the long side. A low rank under momentum and a high rank under reversal can both be correct because the two signals use different windows. Buying after sharp losses can expose a portfolio to deteriorating fundamentals, wide spreads or unavailable fills. Frazzini, Israel and Moskowitz found short-term reversal particularly sensitive to costs in their institutional trading sample. Report gross and net returns, trades and turnover on the same path. [Jegadeesh, *Evidence of Predictable Behavior of Security Returns*](https://onlinelibrary.wiley.com/doi/10.1111/j.1540-6261.1990.tb05110.x) · [French, short-term reversal factor construction](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library/det_st_rev_factor_daily.html) · [Frazzini, Israel and Moskowitz, *Trading Costs of Asset Pricing Anomalies*](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2294498)

## Run the scorer

From the skill directory, the following commands generate a fully fictional panel with 252 sessions and exercise the file interface. Start with a fresh output filename.

```sh
python -B examples/equity-challengers-fictional.py > fictional-panel.json
python -B scripts/equity_challengers.py fictional-panel.json
```

Each real input supplies these fields.

| Fields | Meaning |
|---|---|
| `as_of`, `sessions` | Exact decision time with a known UTC offset and an ordered list of 1–252 consecutive XNYS session dates through the latest completed close at that time. Use the regular-session calendar, including early closes. |
| `vintage`, `snapshot_at` | Use `as_of_capture` for a snapshot captured by the cutoff, or `retrospective_snapshot` for a later historical reconstruction. The capture timestamp must cover the last close. These are source declarations. Retain the originals and independent capture evidence. |
| `universe_id`, `universe_basis` | Name the supplied stock population. `dated_membership` declares membership applicable to the decision. `fixed_roster` declares a fixed list. Applying a later roster to older prices conditions the result on later membership and survival. Retain the dated member source and identifier changes. |
| `market_id`, `currency`, `price_basis`, `return_basis` | Name the market predictor, give the common currency, set the price basis to `split_adjusted_close_ex_dividends` and the return basis to `simple_total_return_decimal`. Preserve splits, dividends, terminal proceeds and vendor corrections in the source history. |
| `market_returns`, `securities` | Supply one market return per session. Each security row contains a stable `id`, `eligible`, `closes` and `returns`. Both arrays align one-to-one with the session list. A return for the first supplied date needs the previous session's observation upstream. Use JSON `null` for missing cells. |

Compute eligibility from the frozen listing, investability, liquidity and share-class rule. Use `true`, `false` or `null` for eligible, ineligible or unknown. Include expected securities even if they lack observations. The scorer reports the eligible, ineligible, unknown and ranked populations. Each signal needs every observation it uses. A missing recent market return can invalidate residual volatility while leaving the momentum score's skipped window unaffected. A short history can support reversal even when annual-high proximity is unavailable. Higher scores rank first, with exact ties resolved by security ID ascending.

For an in-process historical replay, `score_series(prices, returns, market_returns)` accepts aligned, cutoff-sliced sequences of equal length; missing cells may be `None` or floating-point NaN. Its caller supplies grid and eligibility validation. The `score_panel(document)` entry point also checks the exchange grid, input identities, clocks, series lengths and basis declarations, then emits counts, rankings and a canonical input digest.

## Interpret an evaluation

Freeze breadth, rebalance dates, tradable entry/exit prices, starting capital, cash treatment and per-side cost assumptions before computing future returns. Evaluate all four hypotheses and the same-window comparator. Report missing marks, unfilled orders, failed windows, turnover, after-cost excess and drawdown. Describe a subsequent selection from the four as a development choice. On market rebounds, momentum behavior can differ from its average history. Show the relevant regime windows when the population supports them. Treat any proposed reduction in turnover, such as holding an incumbent beyond the new-entry threshold, as a separate dated specification. [Daniel and Moskowitz, *Momentum Crashes*](https://www.nber.org/papers/w20439) · [Novy-Marx and Velikov, *A Taxonomy of Anomalies and their Trading Costs*](https://www.nber.org/papers/w20721)

## Complementary hypotheses that require other records

Gross profitability is a separate research candidate. Novy-Marx related gross profits divided by total assets to subsequent cross-sectional returns. To evaluate this hypothesis, reconcile gross profit or revenue minus cost of goods sold to the same annual filing, currency and period as the asset observation. Some financial firms lack a comparable gross-profit measure. Record their unavailable denominator or numerator and the resulting coverage. For implemented alternatives using asset growth and operating accruals, see the [filing-based selection methods](filing-challengers.md). [Novy-Marx, *The Other Side of Value*](https://www.nber.org/papers/w15940)

Earnings surprise requires an expectation formed before the report. Chan, Jegadeesh and Lakonishok studied price and earnings momentum separately and found each retained information after controlling for the other in their sample. An analyst-surprise study needs point-in-time forecast snapshots, their fiscal-period and accounting definitions, the first public release of comparable earnings, and the corresponding security identity. A time-series earnings-surprise study needs its own frozen historical expectation model. Report which source and model a study actually used. [Chan, Jegadeesh and Lakonishok, *Momentum Strategies*](https://www.nber.org/papers/w5375)
