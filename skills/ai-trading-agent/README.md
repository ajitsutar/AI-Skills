# AI Trading Agent

AI Trading Agent gives an AI assistant a repeatable way to research stocks, review a portfolio and test investment strategies. Ask a question in ordinary language, such as “Does this earnings release change the case for owning this stock?” The assistant can go back to the filing, compare the reported figures with prior guidance and show which facts support its judgment. For numerical work, the skill includes Python tools that can run the same calculation again on the same inputs.

It fits an investor who wants to inspect a recommendation, a portfolio manager who needs to review several holdings, or a researcher comparing a trading rule with a benchmark. You get the instructions, calculation tools, strategy definitions, worked examples and tests in one folder. You supply the AI host and the records or market-data access your question requires.

**Trading costs default to zero.** New simulations and position sizes use zero commissions, transaction fees, spread penalties, slippage and market impact unless you ask for them. For example, ask for “10 basis points per side” to charge 0.1% on each purchase and sale. Account reviews keep actual fills and charges. Timing, missed trades and liquidity constraints still matter.

## How soon could I have acted on a headline?

[News-Driven Trading](references/news-driven.md) compares the time a story appeared with the time your assistant actually received and scored it. Replay the fictional example offline or use a supported host to monitor a defined window. Review the exact headline, model score, spread, price move and remaining paper budget before approving a simulation. A later quote determines the simulated fill. The journal separates missed opportunities, unfilled requests, open positions and realized results. Live data, a suitable local model and sustained operation depend on the host.

Is waiting for a second report worthwhile? [Compare headline rules](references/news-confirmation.md) on the same stream. See which opportunities disappear when you require independent evidence, how far the price moves while you wait and whether the stock subsequently beats a benchmark. A target cut can disqualify a bullish headline. Missing quotes, feed outages and short sessions stay visible in the report.

## Try it on a decision you recognize

After loading the skill, paste this prompt. The example uses fictional holdings and needs no account connection.

> I have $600 in a stock fund and $300 in a bond fund. I can add $100. My target is 60% stocks and 40% bonds. Show my weights before and after the contribution, where the money would go, and whether I need to sell anything. Assume no fees or price changes.

A checkable answer starts with $900 invested, about 66.7% in stocks and 33.3% in bonds. Putting the full contribution in the bond fund brings the portfolio to $600 in stocks and $400 in bonds, exactly on target with no sale. With your own holdings, you can add constraints such as a cash reserve, fees or a minimum purchase size and ask how they change the plan.

Choose more [beginner prompts](EXAMPLE-PROMPTS.md#beginner), [intermediate portfolio and company research](EXAMPLE-PROMPTS.md#intermediate), or [advanced strategy and audit examples](EXAMPLE-PROMPTS.md#advanced).

## What you can use it for

| Decision | What you provide | What you can inspect |
|---|---|---|
| Which companies deserve a closer look? | A market or ticker list, a holding period and any constraints | A ranked research shortlist, the value, quality and momentum inputs behind it, missing observations and downside risks. The default search covers U.S. exchange-listed stocks, including listed foreign ordinary shares and ADRs. [Universe and coverage](SKILL.md#mandatory-default-stock-universe) |
| Has the share count grown unusually fast? | Comparable periods from the same filing and, for peer comparisons, a dated list of stocks with market data | A warning at 10% annual growth, the counts behind it, similar stocks and missing evidence. With historical outcomes, test whether your score distinguished large winners from severe losses. [Share growth and matched stocks](references/stock-peers.md) |
| Should I revisit a holding after news? | Holdings and each portfolio’s rules, plus accessible earnings releases, analyst actions or news | A dated evidence packet and a BUY, HOLD or SELL research opinion for each portfolio. Read the raw sources first to form your own view. The same stock can call for a different response in a rules-based portfolio and a discretionary one. [Holding review](references/portfolio-event-watch.md) · [Sentiment review](references/news-and-guidance.md#complete-the-sentiment-review) |
| What would this portfolio change cost or expose me to? | Holdings, fund disclosures, target weights, cash and applicable trading costs | Company overlap across funds, concentration, estimated quantities, residual cash and the effect of a proposed rebalance. Missing fund holdings remain visible in the result. [Portfolio decisions](references/portfolio-management.md) · [Fund comparisons](references/fund-comparison-report.md) |
| Did we beat both benchmarks often enough? | Aligned monthly net portfolio values and two total-return series | [Measure the margin](references/benchmark-robustness.md) over the stronger benchmark. See how many calendar years and downturns you actually observed, and how much the best months mattered. |
| Do several picks expose me to one company? | Dated issuer mappings, portfolio marks and ranked replacements | [Check concentration](references/allocation-check.md), overlap across share classes and what happens if a reserve list runs out. |
| Which firms look inexpensive relative to their quality? | Dated annual statements, peer groups and valuation inputs | [Blend value and quality, check sales growth or rank gross profitability](references/company-factors.md) |
| How do small companies, dividends and earnings surprises compare? | Share classes, prices, distributions or timestamped forecasts and releases | [Review each stock ranking and its data requirements](references/market-events.md) |
| Does low volatility imply low exposure to the market? | Aligned adjusted prices and an appropriate benchmark | [Compare volatility and beta, or calculate long-only minimum-variance weights](references/risk-allocation.md) |
| Does a result depend on when I rebalance? | Trading sessions, decision dates and, for turnover rules, prior positions or ranks | [Compare calendars, rank retention and weight bands](references/rebalance-dates.md) before testing performance |
| Are the leaders sensitive to my choice of signal? | Comparable adjusted prices, matched benchmarks or dated annual filings | Compare [price signals](references/selection-signals.md) and [filing signals](references/filing-signals.md) separately |
| Do the leaders depend on how I measure momentum? | An as-of stock universe, adjusted closes and, where needed, trading volume and a benchmark | [Compare rankings](references/stock-rankings.md) based on liquidity, trend persistence, market sensitivity or recent rebounds |
| Which stocks consistently led both benchmarks? | Dated sector and issuer mappings, stock prices and two matched total return series | [Count same-month wins](references/portfolio-methods.md), test trend and sector limits, and identify unfilled positions |
| Which stocks beat each reference over every requested period? | Aligned adjusted closes and dated benchmark series | [Compare each horizon](references/stock-rankings.md) and inspect the smallest margin of outperformance |
| How much market exposure explains recent returns? | Paired stock and benchmark prices with a declared skip and estimation window | [Estimate beta and adjust returns](references/stock-rankings.md) using only paired daily observations |
| How much do my portfolios hold in common? | Target holdings, sleeve allocations, security identifiers and cash | [Combine overlapping positions](references/portfolio-methods.md) and see each group's contribution to each holding |
| Are my minimum and maximum weights feasible? | Positive volatility estimates, bounds and an equity budget | [Compute inverse-volatility targets](references/monthly-portfolio-validation.md) and reconcile residual cash |
| What might explain a stock's recent strength? | Dated prices, benchmark series and, for the filing study, known reports | [Explore three experimental rankings](references/stock-experiments.md) based on filing reactions, peer leadership or market conditions. Inspect the inputs and exclusions before testing a trading rule. |
| Did a strategy beat the alternative I could actually hold? | A dated universe, a selection rule, a benchmark and comparable price and accounting records | A paper comparison that accounts for costs, dividends and uninvested cash. See which portfolios beat the benchmark at each close and which stayed ahead throughout. [Strategy catalog](references/strategy-catalog.md) · [Performance evaluation](references/strategy-evaluation.md) |

For specialist work, the skill also supports financial-statement valuation, technical indicators, factor analysis, portfolio risk and selected derivatives calculations. The workflow index links each task to its inputs and methods. [Workflow index](references/README.md) · [Quantitative capabilities and limits](references/capabilities-and-limits.md)

## Evaluate it before you rely on it

Try the bundled offline comparison. Two fictional portfolios each start with 100, invest 50 in one stock and keep 50 in cash. Each receives a dividend of 1 and incurs a cost of 1. The table shows **cumulative net returns from entry**.

| Observation | Closing-high strategy | Short-reversal strategy | Benchmark |
|---|---:|---:|---:|
| First close | +6% | +2% | +4% |
| Second close | +4% | +10% | +6% |

Each close has one benchmark winner. They are different portfolios, so **zero stayed ahead at both closes**. You can reproduce this distinction without a market-data subscription or brokerage connection. From a private research directory, run the following with Python 3.11 or newer. Substitute the installed script’s path and use a new output directory.

```sh
python -B "/path/to/ai-trading-agent/examples/strategy-catalog-compare-fictional.py" first-comparison
```

The script prints the comparison and saves the inputs and experiment records in `first-comparison`. Those records let you trace the result to the holdings, dates and costs. The exercise uses invented selections and prices. To evaluate an investment edge, repeat the test with appropriately dated data, realistic costs and a period held out from strategy selection. [Worked example and replay instructions](references/strategy-catalog.md#compare-net-performance-on-matched-dates) · [Buyer evaluation worksheet](references/buyer-qualification.md)

For a desk evaluation, pick a question your team has already answered. Give the assistant the same dated holdings or filings, then compare its citations, arithmetic and handling of missing data with the analyst’s work. Record how long the review takes and which steps still require your own feeds, judgment or controls.

## Set it up on your host

Install the complete `ai-trading-agent` folder in your host’s skills directory. In Codex, select `$ai-trading-agent`. In Claude Code, invoke `/ai-trading-agent` after standalone installation. For Muse or another host that accepts skill packages, follow its supported import method and check which tools it can use. Keep account records, research inputs and generated reports in a separate private directory. [Installation and packaging](INSTALL.md) · [Host setup](references/workflow-setup.md)

- **Research runtime.** The skill runs on demand and needs no dedicated backend. The offline example above uses the Python standard library. Some quantitative methods need optional libraries. The research preflight reports what your environment can run. [Portable replay](references/portable-research-replay.md)
- **Data access.** Start with supplied documents and accessible public sources. Check publication dates, price adjustments and missing coverage for the decision at hand. Real-time feeds, licensed research, complete historical membership and data-redistribution rights depend on the sources you bring. [Source access](references/source-access.md)
- **Trading authority.** New execution tasks default to paper. On a host with permitted broker tools, approval mode requires order approval. Autonomous mode can act within the authority you explicitly give that task. The host and broker handle authentication, submission and fill confirmation. Installing the skill grants no account access. [Task modes](references/execution-modes.md) · [Broker handoff](references/broker-integration.md)

The repository-authored software and documentation use the MIT License. Keep its copyright notice and license with copies. The distribution carries no warranty or support agreement. Third-party software, publisher content and market data carry their own terms. [License](LICENSE) · [Third-party notices](THIRD-PARTY-NOTICES.md) · [Provenance](PROVENANCE.md) · [Sources](SOURCES.md)
