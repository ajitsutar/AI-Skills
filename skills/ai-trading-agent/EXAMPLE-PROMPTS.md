# AI Trading Agent example prompts

<!-- Generated from references/example-prompts.json with scripts/release_docs.py. -->

Copy a quoted prompt into your chat. Replace any bracketed inputs and attach the records the prompt mentions.
For prompts about orders, execution depends on the task’s permissions and the order types the host and broker support.

- [Beginner](#beginner) — Understand an investment, read a quote or take a first look at a portfolio.
- [Intermediate](#intermediate) — Use holdings, filings or market data to investigate a specific decision.
- [Advanced](#advanced) — Design a test, replay a strategy or audit the evidence behind a result.

## Beginner

<details>
<summary>Browse beginner workflows</summary>

- [Start with the basics](#topic-getting-started)
- [Understand the portfolio you already own](#topic-portfolio-planning)
- [Work with small amounts](#topic-fractional-investing)
- [Match an investment to a deadline](#topic-horizons-and-events)
- [Read the business behind a stock](#topic-business-and-valuation)
- [Read an earnings release and check the story](#topic-ordinary-research-experience)
- [See when two picks are one investment](#topic-issuer-weights)
- [Understand company size and risk](#topic-risk-and-size)

</details>

<a name="topic-getting-started"></a>

### Start with the basics

First-time investors. [personal setup](references/personal-setup.md) · [small account research](references/small-account-research.md) · [portfolio decision calculations](references/portfolio-decision-calculations.md) · [fundamental toolkit](references/fundamental-toolkit.md)

#### Choose a starting point for my savings

> I’m new to investing and might need my savings in three years. Compare keeping the money in cash, buying one stock and owning a diversified fund. Explain the main risk of each choice and ask what else you need to know about my situation.

#### Where did the ending balance come from?

> Suppose I start with $200 and add $25 at the end of each month for six months. Assume zero return and no fees. How much did I contribute? Show the arithmetic, then change the example to one skipped contribution.

#### What do I own when I buy a fund?

> Explain a stock, a bond and an exchange-traded fund using a fictional business. If its share price falls 20%, how does that affect a direct shareholder or a fund that invested 5% in that stock? Assume the fund’s other holdings stay flat.

#### Turn my goals into a research brief

> I’m saving for a purchase in three years. Ask the few questions you need about my timing, cash needs and comfort with losses. Use my answers to write a brief I could reuse when comparing investments.

#### Find out what this installation can do

> Show me which research exercises I can run here with the bundled examples, which need prices or filings, and which need an external connection. Start with one exercise I can finish offline.

#### Understand a recommendation and an order

> Walk me through a fictional recommendation, a paper trade and a filled order. What evidence would I see at each step?

#### Read a company’s statements for the first time

> With the annual report I attach, find sales, profit and cash from operations. Explain each in ordinary language and show where to find its reporting period, currency and units.

#### Read trends without mixing periods

> My fictional business had $120 of revenue for a full year and $35 in the following quarter. What can I compare fairly? Show the additional quarter or year figures that would help.


<a name="topic-portfolio-planning"></a>

### Understand the portfolio you already own

Investors with a list of holdings. [portfolio management](references/portfolio-management.md) · [institutional manager](references/institutional-manager.md) · [portfolio decision calculations](references/portfolio-decision-calculations.md) · [planning input roles](references/planning-input-roles.md) · [portfolio projection](references/portfolio-projection.md) · [planning comparison](references/planning-comparison.md) · [fund comparison report](references/fund-comparison-report.md)

#### Find my largest risks

> Suppose I have $300 in one company, $600 in a broad stock fund and $100 in cash. What share is in each? Explain what else you need to measure my total exposure to that company through the fund.

#### See whether two funds overlap

> I’m considering adding a second fund. Use the dated holdings I attach to identify their common companies and the weight of the overlap. Show how much remains unknown if a fund publishes only its top ten.

#### Put a new contribution to work

> My fictional targets are 60% stocks and 40% bonds. I hold $600 of stocks and $300 of bonds and can add $100. Show how close I can get to my targets using the contribution alone.

#### Review employer-stock concentration

> My salary and part of my portfolio depend on the same employer. Use the holdings and vesting dates I provide to show my current exposure and how it would change at the next vest.

#### Choose a fund for a job

> Compare the two fund fact sheets I attach as possible core holdings. Cover fees, holdings, diversification and differences in what they track. Cite the date of each fact sheet.

#### Plan for a withdrawal

> I need a known amount in six months. Compare using available cash, directing new contributions to cash and selling a holding. List the dates and tax or settlement details that could change the plan.

#### Compare holding a fund with buying another

> Using my dated holdings and the alternative fund’s fact sheet, compare keeping my current fund with buying the alternative. Show issuer overlap, unknown holdings, and the entry or exit costs supported by the quoted spread and my assumptions. Keep the alternative outside my current holdings.


<a name="topic-fractional-investing"></a>

### Work with small amounts

Investors trying fractional shares. [fractional shares](references/fractional-shares.md) · [portfolio management](references/portfolio-management.md) · [execution handoff](references/execution-handoff.md) · [portfolio decision calculations](references/portfolio-decision-calculations.md)

#### Split a small budget

> I have a fictional $60 to split equally among three stocks. Use example prices of $40, $80 and $100. Show the fractional shares, then show what I could buy in whole shares with the same budget.

#### Make one contribution on paper

> Model one $50 contribution to a portfolio with targets of 70% and 30%. Show the dollar amounts and how a minimum order size could leave cash over.

#### Read a fractional fill

> I requested $40 of a stock and my sample receipt shows a partial fill. Explain what the receipt confirms about dollars spent, shares received and any open balance. Flag anything the receipt leaves unclear.

#### Compare a small position after costs

> Use the spread, expected holding period and fees I supply to compare a small tactical position with holding cash. Show the price move needed to cover the estimated cost.

#### Check an account’s fractional trading capability

> I want to buy a fraction of a particular share. Use current broker evidence for the account, security, order type and session to identify eligible instructions, minimums and rounding. Describe how to confirm the eventual fill.


<a name="topic-horizons-and-events"></a>

### Match an investment to a deadline

Investors comparing short and long holding periods. [holding period planning](references/holding-period-planning.md) · [screening and value traps](references/screening-and-value-traps.md) · [equity cash comparison](references/equity-cash-comparison.md)

#### Compare a stock with cash over the same dates

> I may need money in 90 days. Compare a stock with a cash account over those 90 days using my cash yield and estimated trading costs. Show the stock return needed to end ahead.

#### Separate a review date from a sale date

> I want to review a holding in six months and might keep it for years. Build a review plan around the facts that could change my view. Keep unknown event dates open and use the six-month horizon for any cash comparison.

#### Plan around earnings

> Using the dated earnings calendar I provide, compare holding through the announcement with exiting beforehand. Mark dates the company has confirmed and dates that remain estimates.

#### Plan a forced sale

> I need settled cash by [date]. Work backward using the applicable market calendar and settlement assumptions. Identify the last feasible sale date and any gap in the evidence.

#### Interpret a price target against my horizon

> An analyst set a one-year target. I plan to hold for three weeks. Explain how to use that target, which near-term events matter, and what the target alone leaves unknown.


<a name="topic-business-and-valuation"></a>

### Read the business behind a stock

Investors learning to compare companies. [screening and value traps](references/screening-and-value-traps.md) · [financial normalization](references/financial-normalization.md)

#### Compare two businesses in the same industry

> I’ve attached two annual reports. Compare how the companies earn money and what drives their margins, then explain which valuation multiples make sense for both.

#### Investigate a low price-to-earnings ratio

> A stock looks cheap on last year’s earnings. Check recurring profit, debt, dilution and cash generation in the filings. Which findings would strengthen or weaken the case?

#### Build three simple valuation scenarios

> Use my assumptions for sales, margins and the valuation multiple to estimate a low, middle and high value per share. Show which assumption changes the result most.

#### Understand a bank or a property company

> I’m comparing a bank with a real estate investment trust. Show why their reported profits need different checks. For the bank examine credit losses and capital, and for the REIT reconcile its reported funds from operations to earnings.

#### Separate operating results from a one-off

> Using the attached filing, trace a large asset sale or impairment through reported profit and cash flow. Show how including or excluding it changes the comparison with last year.

#### Compare a cyclical company through a cycle

> For the producer I name, compare a high-price year and a low-price year. Estimate earnings at the commodity prices I specify and identify the cost assumptions behind the estimate.

#### Value a proposed acquisition

> Use the deal terms I supply to compare the standalone value with a case that includes expected savings. Show financing, integration costs and how long the savings would have to last.

#### Calculate ratios from reported figures

> From the statements I supply, compute return on assets using average opening and closing assets. Show what happens if only the closing balance is available and which comparisons require a different denominator.


<a name="topic-ordinary-research-experience"></a>

### Read an earnings release and check the story

Investors following a company. [ordinary research workflows](references/ordinary-research-workflows.md) · [research review cycle](references/research-review-cycle.md) · [filing documents](references/filing-documents.md)

#### What changed this earnings season?

> I’ll attach the latest earnings release and the company’s earlier outlook. Compare reported results with that outlook, explain one surprise, and quote the figures that support it. Identify the relevant periods and adjusted figures.

#### Trace a headline back to the filing

> A headline says [company] raised guidance. Find the issuer’s announcement if accessible and check the exact metric, old range and new range. Explain any difference between the headline and the filing.

#### Read an ownership filing

> I have a public ownership filing and an article about it. Find the reported holder, type of security, ownership date and filing date. Explain what the filing tells me about the investor’s position today.

#### Handle a missing earnings exhibit

> Use the filing I attach to summarize the quarter. Its earnings exhibit is missing. Answer what the remaining documents support, and name the figures that require the exhibit.

#### Check an unusual price move

> A company rose sharply on heavy volume. Review the dated news, ownership and short-interest evidence I provide. Which explanations have direct support and which are hypotheses?

#### Review the final research note

> I’ll supply the question, source documents and draft answer. Check the figures and citations, correct material errors and give me a readable answer with any remaining gaps.


<a name="topic-issuer-weights"></a>

### See when two picks are one investment

Investors checking portfolio overlap. [allocation check](references/allocation-check.md)

#### Find the hidden company weight

> Use the fictional allocation example. Explain why two share classes put 65% of the stock portfolio in one company and why the second list uses its third pick.

#### Run out of alternatives

> Remove the last reserve in that example. Show which choice is blocked and why the remaining company does not automatically get the whole portfolio.


<a name="topic-risk-and-size"></a>

### Understand company size and risk

Investors comparing stock characteristics. [market events](references/market-events.md) · [risk allocation](references/risk-allocation.md)

#### Compare company sizes

> Run the fictional market events example. Explain how the share classes count toward company size and what the liquidity filter changes.

#### Explain the risk numbers

> Use a small fictional example to show why a stock can have low beta and still be volatile. Show which benchmark and dates you used.


## Intermediate

<details>
<summary>Browse intermediate workflows</summary>

- [Define the stocks you want to study](#topic-mandates-and-universes)
- [Find candidates and explain their ranks](#topic-discovery-and-ranking)
- [Follow news, earnings and guidance](#topic-news-and-guidance)
- [Read analyst targets and revisions](#topic-analysts-and-information)
- [Check public narratives and disclosures](#topic-social-and-ownership)
- [Compare temporary replacements after a sale](#topic-temporary-replacements)
- [Plan cash around trades and withdrawals](#topic-cash-and-settlement)
- [Measure what a portfolio earned](#topic-performance-and-costs)
- [Refresh a thesis when new information arrives](#topic-research-updates-options-and-setup)
- [Model a publicly disclosed portfolio](#topic-portfolio-following)
- [Save research so it can be updated](#topic-research-memory)
- [Use price and volume indicators](#topic-technical-toolkit)
- [Build a financial model from filings](#topic-fundamental-toolkit)
- [Measure sentiment with source text](#topic-sentiment-toolkit)
- [Compare instruments and hedges](#topic-multi-asset)
- [Run and mark a paper stock portfolio](#topic-paper-stock-screen-rebalance)
- [Choose how a task may act](#topic-execution-modes)
- [Prepare a requested broker handoff](#topic-user-directed-investing)
- [Trade through a simulated session](#topic-intraday)
- [Read order evidence and recover safely](#topic-execution-and-recovery)
- [Interpret public trading and short-interest data](#topic-market-evidence)
- [Study strength around filings and among peers](#topic-market-conditions)
- [Compare stock rankings](#topic-rank-trends)
- [Compare the information available on a date](#topic-dated-comparisons)

</details>

<a name="topic-mandates-and-universes"></a>

### Define the stocks you want to study

Investors planning a screen. [research handoff](references/research-handoff.md) · [research campaign](references/research-campaign.md) · [holding period planning](references/holding-period-planning.md)

#### Choose the starting population

> Compare a screen of the S&P 500 with one of all US-listed common stocks. Explain who is eligible, which date controls membership and what happens to companies that leave.

#### Use my own universe for one study

> Use the attached ticker list for this research question only. Check share classes, duplicate tickers and timing. Return the original count and a reason for every exclusion.

#### Design a screen for my horizon

> I want candidates for [holding period] and have [liquidity or sector constraints]. Put those conditions in a brief I can review before you collect data or rank stocks.

#### Show where a broad screen fell short

> I requested all US exchange-listed stocks including ADRs. Show counts for requested, eligible, fetched, scored and missing names. Preserve the intended universe when historical coverage is incomplete.


<a name="topic-discovery-and-ranking"></a>

### Find candidates and explain their ranks

Investors running a first stock screen. [research campaign](references/research-campaign.md) · [shared default strategy](references/shared-default-strategy.md) · [model independent research](references/model-independent-research.md)

#### Build a shortlist I can inspect

> Use the skill’s filing-based value, quality and momentum profile on my dated universe. Give me the first five names in the computed research queue, their component scores and the facts worth checking next.

#### Explain why two stocks trade places

> Pick two adjacent names from my screen. Show which reported facts and scoring rules decided their order. Explain how missing facts are treated.

#### Search for growth at a reasonable valuation

> Screen my list for profitable growth at a valuation I can justify. Agree on the growth period, peer group and valuation measure before showing the results. Identify possible value traps among the leading names.

#### Recover gaps in a screen

> Several stocks in my supplied screen have missing or stale vendor financials. Try the supported SEC filing route, match the reporting periods, and show what you recovered and what remains unscored.

#### Run a strict filing-only comparison

> Use only the filings available by my decision date. Compare the resulting ranks with those from the latest snapshot and explain changes caused by restatements, missing periods or different share classes.

#### Read the meaning of a top score

> The screen labels a company highly. Show the evidence behind its score and the additional validation needed to translate a ranking into a probability of profit.


<a name="topic-news-and-guidance"></a>

### Follow news, earnings and guidance

Investors monitoring holdings. [news and guidance](references/news-and-guidance.md) · [halt review](references/halt-review.md) · [portfolio event watch](references/portfolio-event-watch.md) · [portfolio event sources](references/portfolio-event-sources.md) · [news driven](references/news-driven.md) · [news confirmation](references/news-confirmation.md)

#### Build a source list for my watchlist

> For the companies I name, find their investor-relations feeds and accessible financial reporting. Show who originated each story, when it appeared and whether you could read the headline, excerpt or article.

#### Run one news update

> I’ve attached my last watchlist update. Check once for newer filings, outlook changes and material news. Group syndicated copies under the original story and tell me which sources were unavailable.

#### Compare two guidance statements

> Compare these two dated outlooks for the same company. Identify the period, currency, accounting basis and old and new ranges. Quote the language that changed.

#### Check a mid-quarter business update

> Since the latest earnings call, has [company] disclosed anything that changes the outlook? Trace each claim to its earliest accessible source and distinguish management guidance from a reporter’s estimate.

#### Interpret a halt and resumption

> Use the exchange notices and issuer announcements I attach to build a timeline of the halt. Identify any interval in which the price could be observed but a trade could not be executed.

#### Give me the raw event evidence first

> The same stock is in my monthly rules-based portfolio and my discretionary portfolio. Check its latest earnings, rating changes and breaking news. Give me the dated raw evidence first so I can form my own BUY, HOLD or SELL. Then show the skill’s opinion and explain what each portfolio mandate allows.

#### Audit the news record behind a conclusion

> For each story used in my sentiment comparison, show the time it became available, its original publisher, the company it actually refers to and the text accessible at the cutoff. Identify repeated, corrected or missing stories.

#### Trace a headline to a possible paper trade

> Run the fictional News-Driven Trading example offline. Show when the article was published, received and scored, why a simulation was proposed and what changed while the assistant waited for approval. Explain how much of the paper budget is still available.

#### Should I wait for a second headline?

> Compare the fictional headlines offline. Explain why two copies of one release count only once. Show how a price target cut changes the decision when an analyst keeps a positive rating. Separate signals from requests and paper fills.


<a name="topic-analysts-and-information"></a>

### Read analyst targets and revisions

Investors comparing outside opinions. [analyst research](references/analyst-research.md) · [analyst source adapter](references/analyst-source-adapter.md)

#### Explain a target-price change

> A broker raised a company’s price target but kept its rating. Use the underlying report or a clearly attributed summary to identify the old target, new target, horizon and rationale.

#### Rebuild a consensus target

> Using my dated table, calculate a comparable forward price-target average. Count each firm once, keep the latest eligible observation, and show how missing horizons or a different share class affect coverage.

#### Reconcile two websites’ averages

> Two sources give different consensus targets. Compare their dates, analyst counts, currencies, share classes and inclusion rules. Explain which differences the supplied records resolve.

#### Distinguish changes in earnings and revenue estimates

> I’ve attached a history of estimate updates. Compare EPS revisions with earlier EPS for the same period, and revenue with earlier revenue. Flag new coverage and revisions with ambiguous attribution.

#### Evaluate an analyst’s track record

> Use the analyst’s dated calls, original horizons and prices I supply to compare outcomes against a benchmark. Review selection bias, incentives and failed calls when interpreting the record.

#### Build a company information map

> For [company], map the filings, guidance, valuation, ownership, forecasts and catalysts I can research. Identify public versus inaccessible sources and which questions each can answer.


<a name="topic-social-and-ownership"></a>

### Check public narratives and disclosures

Investors verifying market commentary. [research methods](references/research-methods.md) · [screening and value traps](references/screening-and-value-traps.md) · [disclosure claims](references/disclosure-claims.md)

#### Investigate a popular investing claim

> Take a bullish claim and a bearish claim about [company] from accessible public discussions. Find the earliest source for each, check them against filings and identify repeated or promotional posts.

#### Was the insider trade a purchase?

> Use the actual public filing and its footnotes to distinguish an open-market purchase from an award, exercise or tax withholding. Show both the transaction date and the filing date.

#### Read two ownership snapshots

> Use these dated public holdings disclosures to compare the position and its portfolio weight. Account for amendments and reporting lag before drawing conclusions about a trade.

#### Check a politician-trading headline

> Identify the filer, family relationship if stated, transaction date, disclosure date and reported value range. Explain what the source establishes about timing and size.

#### Examine a short-squeeze narrative

> Review the short interest, daily short-sale flow and options observations I supply. Put them on a common timeline and explain which facts would support or undermine the proposed squeeze.


<a name="topic-temporary-replacements"></a>

### Compare temporary replacements after a sale

Investors reviewing a proposed tax-loss harvest. [temporary replacements](references/temporary-replacements.md)

#### Cover the exposure from two sales

> I plan to sell two stocks at a loss and park the proceeds in one temporary replacement. Compare candidates against the combined positions, show how the unknown proceeds split affects the choice, and list the transaction history needed for a wash-sale review.

#### Reconcile two replacement suggestions

> One model suggested [A] and another suggested [B]. Use the same sold positions, dates, holding period and exposure measures for both. Explain any differences due to assumptions or missing evidence.


<a name="topic-cash-and-settlement"></a>

### Plan cash around trades and withdrawals

Investors managing dated cash needs. [settled cash planning](references/settled-cash-planning.md) · [quant workbench](references/quant-workbench.md) · [planning input roles](references/planning-input-roles.md) · [portfolio projection](references/portfolio-projection.md) · [planning comparison](references/planning-comparison.md)

#### Can the sale fund the withdrawal?

> I’ll supply an opening settled balance, a sale, a proposed purchase and a withdrawal date. Show the cash available on each date. Also check what happens if I postpone the purchase.

#### Price the cost of a cash buffer

> Compare a fully invested starting portfolio with one that keeps my specified cash reserve. Use the same dates, return assumptions and cash yield, and show what the reserve costs in rising and falling markets.

#### Build a cash ladder in two currencies

> Use my dated balances, currency conversion assumptions, reserved amounts and expected debits. Keep settled cash in each currency visible until a conversion actually occurs in the scenario.

#### Find the first funding shortfall

> Trace these planned orders and settlement dates. Identify the first date on which cash would fall below my floor and the smallest change in timing that closes the gap.


<a name="topic-performance-and-costs"></a>

### Measure what a portfolio earned

Investors reconciling transactions and returns. [portfolio management](references/portfolio-management.md) · [quant workbench](references/quant-workbench.md) · [portfolio decision calculations](references/portfolio-decision-calculations.md) · [tax lot report](references/tax-lot-report.md)

#### Separate my deposit from investment gains

> My account opened at $100, grew to $110, then received a $50 deposit at the close. The next close was $168. Show the investment return over both intervals and reconcile the dollar change.

#### Calculate a return for the money I invested

> Use my dated contributions, withdrawals and ending value to calculate a money-weighted return. Explain how it differs from the time-weighted result and flag cash flows with missing dates.

#### Explain why a portfolio beat its benchmark

> Using my dated holdings, benchmark weights and sector returns, attribute the difference to allocation and stock selection. Show the effect of cash and any unexplained balance.

#### Measure what it cost to execute

> Use the decision quote, fills, fees and unfilled quantity from the attached order. Separate the observed trading cost from the estimated opportunity cost.

#### Compare portfolio sleeves fairly

> Two sleeves began on different dates and both hold one of the same stocks. Use their own quantities, cash, dividends and costs. Show the shared comparison window and which marks are missing.

#### Check whether a high win rate made money

> I’ll supply each trade’s gain or loss and costs. Report the share of profitable trades, average gain, average loss and total net profit. Identify what the sample says about trading at greater size.

#### Compare two tax-lot sale proposals

> Use the original lot quantities, cost basis and holding periods from my statement. For each proposal show realized short- and long-term amounts, retained shares and unsettled cash.


<a name="topic-research-updates-options-and-setup"></a>

### Refresh a thesis when new information arrives

Investors maintaining a research file. [research refresh](references/research-refresh.md) · [options activity](references/options-activity.md) · [workflow setup](references/workflow-setup.md)

#### Update my research once

> Here’s last month’s note and the sources I used. Check for new or corrected material as of [date]. Show what changed, what you rechecked and what remains unknown.

#### Handle a withdrawn source

> One source in my research bundle was corrected or withdrawn. Keep the previous version, trace which conclusions depended on it and recompute only the affected figures.

#### Review a burst of options activity

> Use my option-chain and trade observations. Check the contract, expiration, volume, open interest and timestamps. Give plausible explanations for the activity and identify the trade details the feed cannot reveal.

#### Recheck squeeze pressure after a float change

> Use the dated float estimate, short-interest release and borrow evidence I attach. Align the measurement dates and show how the estimate changes under a plausible float range.

#### Set up a portable local workflow

> Check which parts of this research workflow can run offline here. Demonstrate one available operation, name the inputs missing for the rest, and keep my research in a private folder.


<a name="topic-portfolio-following"></a>

### Model a publicly disclosed portfolio

Investors exploring disclosure-based portfolios. [SKILL](subskills/portfolio-following/SKILL.md) · [portfolio follower sources](references/portfolio-follower-sources.md) · [portfolio disclosure inputs](references/portfolio-disclosure-inputs.md) · [portfolio follower calculations](references/portfolio-follower-calculations.md)

#### What did this manager disclose?

> Using the most recent accessible filing for a public investor I name, show the holdings date, publication date, position sizes and the assets covered by the filing. Flag uncertainty about today’s holdings.

#### Compare two successive disclosures

> Read the original filing and its amendment alongside the next reporting period. Identify genuine position changes, reported corrections and any holdings whose identity or denominator remains uncertain.

#### Turn disclosures into a paper portfolio

> I want to follow two publicly disclosed portfolios on paper. Use information available on each publication date, keep their cash and share quantities separate and show overlapping issuers before calculating combined exposure.

#### Model a long-only inverse recommendation

> Use my dated recommendation list to build the supported long-only inverse selection. Explain the eligible alternatives, missing recommendations and how the proposal differs from a short position.

#### Rebalance a follower portfolio with settled cash

> Using the last disclosed targets and my paper balances, propose exits, trims and purchases. Respect the budget and settlement dates and show any residual cash or unfilled slot.


<a name="topic-research-memory"></a>

### Save research so it can be updated

Investors repeating a research question. [research memory](references/research-memory.md) · [research handoff](references/research-handoff.md)

#### Save a research snapshot

> Save my question, the exact inputs, their dates and the answer in a new private research folder. Show me how to identify the version I used when I revisit it.

#### Resume an unfinished screen

> Pick up my prior full-universe screen from its saved record. Keep successful observations, retry missing inputs and show the before-and-after coverage on the original roster.

#### Compare this month with last month

> Recheck the permitted sources for my portfolio thesis. Explain whether the facts changed, my assumptions changed, or a source became unavailable. Preserve both dated versions.

#### Share a compact research handoff

> Create a short handoff from my saved analysis for a second reviewer. Include the question, input fingerprints, cutoffs, missing observations and reproduction steps. Omit private account details.

#### Distinguish archive integrity from source freshness

> An archived report still matches its saved fingerprint. Which underlying sources have actually been checked again? Report corrections, inaccessible items and the latest verified observation date.

#### Compare a partial refresh across models

> Give two analysis models the same optional partial update, preserved source failures and unchanged prior snapshot. Compare what each recalculated and verify that both retained the original requested universe.


<a name="topic-technical-toolkit"></a>

### Use price and volume indicators

Readers working with daily or intraday bars. [technical toolkit](references/technical-toolkit.md) · [analysis contracts](references/analysis-contracts.md)

#### Read a small indicator chart

> I’ll attach dated prices and volume. Plot a moving average, RSI and ATR using the periods I supply. Explain in plain language what each measures, and identify dates with insufficient history.

#### Compare two volume-weighted prices

> On my intraday bars, compare session VWAP with a VWAP anchored at the event I identify. List the trades or bars included in each calculation and show how the choice changes the result.

#### Test a chart pattern on paper

> Mark the candle patterns and price levels in my data under a rule we state first. Trade only after a confirmed signal and compare the results after costs with simply holding.

#### Inspect a depth snapshot

> Using the timestamped order-book snapshot I attach, show the visible bid, ask, spread and displayed size. Explain which conclusions would require a sequence of snapshots.

#### Compare several indicators on the same bars

> From the same dated OHLCV file, compute my chosen EMA, RSI, MACD, Bollinger bands, ATR, ADX, stochastic, OBV and Ichimoku settings. Show the first usable value for each and how the seed or warmup period affects the comparison.


<a name="topic-fundamental-toolkit"></a>

### Build a financial model from filings

Readers comfortable with financial statements. [fundamental toolkit](references/fundamental-toolkit.md) · [market valuation comparisons](references/market-valuation-comparisons.md) · [analysis contracts](references/analysis-contracts.md) · [stock peers](references/stock-peers.md)

#### Compare accounting screens

> Calculate the applicable Piotroski, Altman and Beneish measures from these annual statements. Identify the exact variants, period and asset denominators, and show which missing inputs prevent a score.

#### Test the growth implied by a price

> Using my share price and cash-flow assumptions, solve for the growth rate implied by a discounted cash flow model. Show how the answer changes with the discount rate and terminal assumptions.

#### Compare three valuation methods

> Apply dividend discount, residual income and sum-of-parts valuation to the company inputs I attach. Keep enterprise, equity and per-share values distinct. Explain when the business or available evidence makes one method inappropriate.

#### Check a forecast against its cash requirements

> I’ll supply an operating forecast with margins, working capital and reinvestment. Reconcile it to free cash flow, then vary the assumptions and show the range of modeled values.

#### Look at the range of possible values

> Using my declared distributions for growth and margins, simulate a range of values with a fixed seed. Give the central estimate, downside percentiles and the assumptions most responsible for the range.

#### Check a jump in weighted-average shares

> In a fictional filing, basic weighted-average shares grew from 80 million to 88 million over comparable quarters a year apart. Would this trigger a warning? Show the calculation, explain what else could cause the change and list what you would verify before calling it dilution.

#### Compare share growth across my holdings

> Review the latest eligible filing for each of my holdings at the supplied decision date. Flag annual growth of at least 10% in weighted-average shares. Show the source, dates, units and whether you used basic or diluted shares. Keep missing data separate and explain what warrants investigation.


<a name="topic-sentiment-toolkit"></a>

### Measure sentiment with source text

Readers comparing company news. [sentiment toolkit](references/sentiment-toolkit.md) · [analysis contracts](references/analysis-contracts.md)

#### Score a story about two companies

> Read the attached excerpt about a supplier and its customer. Score each company separately and point to the language about revenue, margins or guidance that supports each score.

#### Track how language changed

> Compare the two earnings releases I provide. Highlight the passages behind a change in sentiment, and show where conflicting statements or missing text limit the conclusion.

#### Compare two scoring methods

> Use the bundled text baseline on my labeled excerpts. If a local financial classifier is available, compare both methods on the same texts and labels. Show calibration and the kinds of errors each made.

#### Test a blended signal

> Combine the supplied sentiment and fundamental scores with my stated weights. Prespecify how missing observations are handled and compare the blend with each component on later dates.


<a name="topic-multi-asset"></a>

### Compare instruments and hedges

Readers expanding beyond stock portfolios. [multi asset playbook](references/multi-asset-playbook.md) · [quant workbench](references/quant-workbench.md)

#### Map the instruments I hold

> I’ll list the instruments in a fictional portfolio. For each, identify the data needed to value it and which pricing or risk calculations this installation supports.

#### Price an option scenario

> Use a fictional European call with the spot price, strike, expiry, volatility, rate and dividend assumption I supply. Show how its modeled value responds to a lower spot price or higher volatility.

#### Check whether the option model applies

> My option has early exercise, discrete dividends or an unusual deliverable. Identify which features the available models can represent and show the information needed for a useful estimate.

#### Stress bonds, futures and currency exposure

> Use my bond cash flows, futures multiplier and foreign-currency position. Compare their value changes under the interest-rate, underlying-price and exchange-rate shocks I give you.

#### Compare hedging choices

> For my stated exposure and horizon, compare staying unhedged with two proposed hedges. Include the quoted costs, residual risks and any mismatch in currency, maturity or asset basis.

#### Plan for illiquid commitments

> Model the capital calls and distributions I supply alongside the liquid holdings. Show the first date the portfolio could fall short of cash under a slower distribution schedule.


<a name="topic-paper-stock-screen-rebalance"></a>

### Run and mark a paper stock portfolio

Readers testing stock selection before trading. [paper screening and pricing](references/paper-screening-and-pricing.md) · [analyst research](references/analyst-research.md) · [news and guidance](references/news-and-guidance.md) · [financial normalization](references/financial-normalization.md) · [strategy playbook](references/strategy-playbook.md)

#### Build a downside-risk shortlist

> Rank my dated candidates by the stated expected-shortfall rule. Check earnings-calendar coverage, pending deals, shell status and pinned prices. Explain each exclusion before selecting finalists.

#### Handle a missing price at rebalance

> One stock already held has no usable price at rebalance. Carry its shares, check halt status and identify the date of any prior mark the policy permits. Flag the valuation gap. If a new target cannot be purchased, keep its unfilled slot in cash and preserve the original record when a later quote arrives.

#### Review a mixed-source finalist list

> A vendor screen, a filing and an analyst summary disagree about one of my finalists. Match their dates and definitions, including negative-base EPS revisions. Show which inputs support its score.

#### Compare exit rules on common entries

> Use the same paper entries and prices for both exit rules I supply. Include available costs and distinguish a change caused by the exit from one caused by different risk inputs.


<a name="topic-execution-modes"></a>

### Choose how a task may act

Readers setting a paper or broker task mandate. [execution modes](references/execution-modes.md) · [broker integration](references/broker-integration.md) · [host execution integration](references/host-execution-integration.md)

#### Start and inspect a paper task

> Create a paper policy for a new task I identify. Show its task ID, saved mode, permitted instruments and limits. Demonstrate a simulated action after verifying the policy belongs to that task.

#### Explain a bounded autonomous mandate

> Draft an autonomous mandate for a hypothetical monthly strategy. Spell out the allocation, eligible holdings, trading window, capital limit, expiry and handling of missing evidence. Keep this exercise on paper.

#### Change the rules of one task

> I’ll supply a task ID, its saved policy and a proposed change to its selection rule. Show which part of the mandate changes and preserve the existing execution mode. Check the effect on another task with the same ticker.

#### Switch an existing task to approval mode

> For [task ID], verify its current private policy, then change that task to approval mode at my request. Show the saved mode and the exact proposal I would review before any order.

#### Reconcile an uncertain order

> The connector timed out after an order request. Check the saved task policy, broker order status and any fills by identifier before deciding whether an action can be retried.

#### Return a task to paper

> For [task ID], change its saved mode back to paper. Check for existing open orders from earlier activity and report their observed state separately from the mode change.

#### Check an existing proposal against its mandate

> Compare an attached proposal with its original task rules, authority and constraints. Preserve the proposed terms, identify any missing approval and show what action the actual host supports.

#### Combine fixed rules with limited discretion

> On paper, simulate a task that rebalances monthly and may also act on a verified guidance cut. Verify the named task’s policy, budget, size limits and expiry. Label each simulated action with the scheduled rule or event and explain when the mandate calls for holding.

#### Explain the first decision under an autonomous policy

> Compare the same fictional order under paper, approval and autonomous policies using a simulated connector. Specify the task, permitted assets, budget and expiry. At each stage show who may authorize the action and which evidence would establish a fill on a real host.

#### Act on a price drop under the saved policy

> For [task ID], use its own saved policy and the price-drop rule I attach. Check the trigger against the quoted reference and the task’s scope. In paper mode simulate, in approval mode present the exact proposal, and in autonomous mode act only within its standing authority. Report the observed result.


<a name="topic-user-directed-investing"></a>

### Prepare a requested broker handoff

Readers moving from research to a specific proposal. [execution handoff](references/execution-handoff.md) · [fractional shares](references/fractional-shares.md) · [allocation policy](references/allocation-policy.md) · [portfolio decision calculations](references/portfolio-decision-calculations.md)

#### Compare two purchases before I decide

> I’m considering putting [amount] into one of two stocks for [horizon]. Compare their fit, risks and costs, and return a research recommendation for me to review.

#### Prepare a dollar order for review

> Prepare a sample market-order payload for a $45 fractional purchase in a named stock. Preserve the dollar denomination and explain the difference between the research quote and the eventual fill.

#### Preserve a requested limit

> Use my supplied symbol, side, quantity, limit price and duration to prepare a proposal. Show each field against my instruction and identify anything the available host cannot represent.

#### Interpret a broker rejection

> Here is the order request and the broker’s rejection text. Explain the stated reason, the order terms and the evidence of any actual fill. Keep the original request intact for reconciliation.

#### Distinguish one purchase from a recurring instruction

> I’ve asked about investing a fixed amount monthly. Compare a one-time illustrative purchase with the information and explicit authority a recurring task would need.

#### Use my existing order instruction

> Use the single order instruction I attach and this task’s current saved execution policy. Preserve the symbol, side, dollar or share quantity, order type and duration. Honor any approval requirements. Report what the host actually acknowledged or filled, including partial or uncertain outcomes.


<a name="topic-intraday"></a>

### Trade through a simulated session

Readers working with intraday timestamps. [short term trading](references/short-term-trading.md) · [strategy playbook](references/strategy-playbook.md) · [portfolio decision calculations](references/portfolio-decision-calculations.md) · [planning input roles](references/planning-input-roles.md) · [nasdaq night session](references/nasdaq-night-session.md)

#### Prepare a paper session

> Use my intraday mandate, eligible universe and session calendar to build a watchlist. Show the catalyst, liquidity, allowed hours and why each security qualifies on the available evidence.

#### Wait for the opening range to finish

> From the attached bars, identify the completed opening range, the first valid breakout and the first feasible fill under my rule. Show how using an unfinished bar would change the decision.

#### Size and close a paper trade

> For this setup, use my capital, stop rule, spread, fees and loss limit to size a paper position. Replay the close, including an unfilled exit if the evidence ends early.

#### Research an overnight catalyst

> Using my orders and night-session bars, trace a limit order across the session cutoff. Carry only its unfilled quantity where its terms allow. Then test the 09:30 ET opening-range rule independently, after the range completes. Check whether this host supports the requested Nasdaq order terms.


<a name="topic-execution-and-recovery"></a>

### Read order evidence and recover safely

Readers reviewing host and broker records. [execution handoff](references/execution-handoff.md) · [host execution integration](references/host-execution-integration.md) · [broker integration](references/broker-integration.md) · [news intake](references/news-intake.md) · [news classifier](references/news-classifier.md) · [news driven](references/news-driven.md) · [news recovery](references/news-recovery.md) · [news outcomes](references/news-outcomes.md)

#### Check a handoff end to end

> Compare my order instruction, the proposed payload and the host response field by field. Call out a changed symbol, quantity, price limit, denomination or time-in-force.

#### Explain an empty connector response

> The connector returned an empty response. Use the order history and broker identifiers I supply to reconcile its status. Show what remains unknown before considering a retry.

#### Reconcile a partial fill

> My order filled in several pieces. Use their times, quantities, prices and fees to calculate the average fill and remaining quantity. Check the latest order status before closing the record.

#### Check support and privacy before sharing

> Inspect which native tools this host actually exposes. Prepare a redacted research handoff that omits account identifiers, credentials and private order history, while preserving the terms under review.

#### Review old execution records

> Compare these legacy task and order records with the current format. Trace each migrated identifier and status to its original evidence and flag uncertain mappings.

#### Test a news feed before relying on it

> Plan a News-Driven Trading paper window. Compare raw headlines with analyzed push events by publisher ID. Separate heartbeat, coverage, receipt age and decision age. Ask for my budget and risk limits. Demonstrate how the journal handles a correction, a feed gap, a late approval and a missing exit quote. Do not start monitoring or send an order.

#### Measure the price of waiting for evidence

> Use my private news journal and quote history. Compare a single headline, independent confirmation and a selective rule at the same event horizon and after each decision. Show the price move while waiting and benchmark excess. Report unmatched cases, incomplete horizons and feed gaps separately. Reconcile the one paper budget and any pending approvals. Do not start a feed or contact a broker.


<a name="topic-market-evidence"></a>

### Interpret public trading and short-interest data

Readers assessing unusual activity. [market sources](references/market-sources.md) · [market flow](references/market-flow.md) · [source access](references/source-access.md)

#### Investigate a large print

> Review a large trade against the earlier spread, volume and trade sizes in my dated feed. Show how unusual it was, where the quote was stale and what the print reveals about buyer or seller identity.

#### Triangulate a squeeze claim

> Compare the latest available short interest, settlement dates, short-sale volume, borrow indications and float. Mark which are measured positions, transaction flow or indicative quotes.

#### Recheck a corrected trade

> Replay my original print analysis at the earlier cutoff and again after the correction. Show exactly which price or size changed and which earlier conclusions still hold.

#### Resolve a conflicting security identity

> Two share classes map to the same issuer. Use the SEC identity information and dated symbols I provide to show which observations can be joined safely. Keep genuinely ambiguous rows visible.

#### Import a price and volume snapshot

> Using the supplied exchange calendar, map these prices and volumes to sessions. Keep malformed jobs, conflicting export fields and missing rows visible. Show which comparisons have compatible adjustment bases.

#### Investigate a public options-flow alert

> I’ve attached an Unusual Whales public post that calls attention to a trade. Check the original publication, option terms, spread and later corrections against permitted sources. Report any question that requires access beyond the supplied post.


<a name="topic-market-conditions"></a>

### Study strength around filings and among peers

Investors with dated price data. [stock experiments](references/stock-experiments.md) · [strategy catalog](references/strategy-catalog.md)

#### Check an apparent filing reaction

> Use my filings and adjusted prices. Rank the two-session reactions after applying the availability delay. Show filing age, amendments and whether another news event could explain the move.

#### Check peer confirmation

> For this dated stock list, show which leaders beat their nearest peers and which selected pairs move together after accounting for the market.

#### Explain the regime decision

> Classify the last completed session using market drawdown, volatility and breadth. Explain how recovery changes the ranking and identify the data needed to reproduce it.


<a name="topic-rank-trends"></a>

### Compare stock rankings

Investors testing a stock screen. [stock rankings](references/stock-rankings.md) · [strategy catalog](references/strategy-catalog.md)

#### Separate frequency from magnitude

> Use the same dated universe for a trailing return baseline and a trend persistence screen. Show both ranks, exclusions and how often each finalist gained.

#### Check a recovery

> Rank the recent rebounds among longer-term laggards. Show the three underlying returns so I can see whether any selected stock is still falling.

#### Compare liquidity filters

> Compare mean and median dollar volume over my chosen dates. Which companies move in or out of the pool, and what impact does that have on skipped momentum?

#### Separate price strength from market exposure

> Rank these stocks by skipped return after adjusting for market beta. Show both return dates, the benchmark contribution, the paired observation count and every omitted interval.

#### Find the smallest lead

> Which stocks beat every supplied benchmark over every requested horizon? Exclude ties. Show the weakest comparison for each qualifier and explain any exclusions.


<a name="topic-dated-comparisons"></a>

### Compare the information available on a date

Investors with dated records. [company factors](references/company-factors.md) · [market events](references/market-events.md) · [strategy catalog](references/strategy-catalog.md)

#### Check the price of quality

> Rank the companies in my file by blended quality and value within their peer groups. Explain the largest changes when I give more weight to quality.

#### Separate sales from profits

> Compare sales growth with gross profitability for these issuers. Flag companies missing comparable annual periods and show each denominator.

#### Review two event signals

> Compare trailing dividend yield and earnings surprise at my cutoff. Flag incomplete dividend histories and forecasts issued after the announcement. Keep the two rankings separate.


## Advanced

<details>
<summary>Browse advanced workflows</summary>

- [Test a catalog strategy against an incumbent](#topic-strategy-catalog-disclosures)
- [Compare stock-selection rules](#topic-cross-sectional-challengers)
- [Build a point-in-time data set](#topic-market-data)
- [Recover gaps in a historical universe](#topic-historical-coverage-recovery)
- [Compare monthly portfolio policies](#topic-historical-data-and-monthly-experiments)
- [Replay a strategy without hindsight](#topic-backtesting)
- [Validate signals on unseen dates](#topic-statistical-validation)
- [Translate portfolio constraints into holdings](#topic-quant-construction)
- [Model volatility, tails and drawdown](#topic-volatility-and-risk)
- [Estimate factor exposures](#topic-factor-toolkit)
- [Test time-series assumptions](#topic-time-series-research)
- [Price derivatives and reconcile contract cash flows](#topic-derivatives-toolkit)
- [Replay multi-asset paper events](#topic-multiasset-paper)
- [Map a request to an entire source set](#topic-exact-source-coverage)
- [Audit insider transactions and ownership snapshots](#topic-source-bound-insider-disclosures)
- [Compare revisions for a single analyst metric](#topic-metric-specific-revision-delivery)
- [Derive research from original documents](#topic-integrated-original-source-research)
- [Reconcile REIT property and cash-flow disclosures](#topic-original-source-reit-research)
- [Tie calculations and decisions to their sources](#topic-source-bound-research)
- [Turn computed results into traceable facts](#topic-report-facts)
- [Run a calculation and verify its report](#topic-run-and-report)
- [Publish one consistent research result](#topic-canonical-generated-research)
- [Test exactly what a research claim says](#topic-bound-research-claims)
- [Test whether a study supports a specific cash need](#topic-source-study-and-withdrawal-evidence)
- [Check that the analysis answers the mandate](#topic-research-alignment)
- [Verify values in a model’s delivered answer](#topic-checked-model-answers)
- [Replay portable calculations offline](#topic-portable-quant)
- [Compare models on the same evidence](#topic-model-comparison)
- [Qualify a study before relying on it](#topic-quant-research-assurance)
- [Run and review event-driven paper research](#topic-institutional-event-research)
- [Assess a research program](#topic-institutional-research)
- [Evaluate the product a research team would receive](#topic-buyer-qualification-and-answer-review)
- [Evaluate a local research workflow on a fund’s evidence](#topic-local-fund-adoption)
- [Challenge a lead over two benchmarks](#topic-robustness-tests)
- [Audit selection and eligibility](#topic-policy-components)
- [Separate selection from timing](#topic-timing-sensitivity)
- [Evaluate a minimum-variance portfolio](#topic-risk-weight-tests)

</details>

<a name="topic-strategy-catalog-disclosures"></a>

### Test a catalog strategy against an incumbent

Researchers evaluating versioned signals and portfolios. [strategy catalog](references/strategy-catalog.md) · [insider disclosures](references/insider-disclosures.md) · [news universe](references/news-universe.md) · [portfolio event watch](references/portfolio-event-watch.md) · [form4 universe](references/form4-universe.md) · [strategy evaluation](references/strategy-evaluation.md)

#### Choose an implementable rule

> For my proposed test, list the catalog rule IDs and versions relevant to price, filings, insider buying and news. Show which rules run here, which are proposals and which inputs each needs. Identify the portfolio construction I still have to specify.

#### Check a first backtest from the command line

> Check whether the core workbench can load here. If it can, run the fictional dual-SMA example with zero modeled costs in a private output file. Reconcile its first signal, next-open fill and terminal equity. Show the assumptions about data availability and what would change if a close arrived late.

#### Measure who could actually be ranked

> At each decision date, show the requested universe, names kept by any upstream screen, known-eligible names, scores and usable entry quotes. Calculate coverage on both the full roster and the eligible names. Explain where a stock drops out.

#### Rank distinct insider buyers

> Use the fictional Form 4 example first, then show how to supply a dated universe. Rank each common share class by distinct net-buying officers and directors minus distinct net sellers. Explain repeated trades by one owner, amendments, confirmed zero activity and incomplete filing coverage.

#### Compare three kinds of news evidence

> For my dated issuer list, compare the headline, excerpt and permissioned full-text rules on the evidence available at the cutoff. Group syndicated copies, flag an ambiguous issuer mention and distinguish a neutral score from absent text or a failed feed.

#### Compare a late-start challenger fairly

> My equal-slot paper challenger started after the incumbent. Construct a total-return benchmark from the incumbent’s independently reconciled holdings and cash at the challenger’s first fill. Replay the registered challenger on that same grid. If a required mark is missing, identify what prevents the comparison.

#### Find the peers that stayed ahead

> Two registered paper portfolios take turns leading. From their holdings and dated marks, report the top peer per interval and cumulatively. Separately count which portfolios beat the benchmark that interval, are ahead since entry, or were ahead at every close. Show a peer leader even on a date when all trail the benchmark.

#### Account for an empty slot and a near tie

> In my registered three-slot paper portfolio one stock lacks a usable entry price and another must be rounded down to whole shares. Show funded shares, residual cash, dividends, fees and net return. Preserve decimal marks in a near tie and explain why mismatched entry clocks prevent a peer comparison.


<a name="topic-cross-sectional-challengers"></a>

### Compare stock-selection rules

Researchers testing a new equity signal. [equity challengers](references/equity-challengers.md) · [filing challengers](references/filing-challengers.md) · [stock peers](references/stock-peers.md)

#### Compare four price signals and two filing signals

> Using the same dated constituents, compare high-price proximity, residual momentum, residual volatility, short-term reversal, asset growth and accruals against my incumbent. Match holding windows and costs. Show turnover, concentrations, missing history and which rules kept their advantage on later periods.

#### Freeze a momentum rule before choosing stocks

> Test this hypothesis on my dated US stock universe. At each month-end select up to ten stocks that beat the supplied growth-index total return over the prior month, rank them by that return, and allocate one tenth per name. Freeze missing-slot, tie, cost and next-entry rules first. Compare rolling one-year net results with the index and disclose overlap and alternative lookbacks tested.

#### Find comparable stocks for a rebound

> Use my dated rebound screen and filings to compare high share-growth stocks with similar lower-growth peers. Show the three nearest qualifying names where possible, distances, unmatched stocks and controls used more than once. Keep unknown share growth separate. Do not exclude a holding on this warning alone.

#### Test a score against severe losses

> Run the fictional stock-peers example. Explain why the same score ranks differently against all matched losers and against those that lost at least half. Then describe what to freeze before repeating this on historical data and how to count repeat winners and missing outcomes.


<a name="topic-market-data"></a>

### Build a point-in-time data set

Researchers preparing prices, filings and identifiers. [data and analytics](references/data-and-analytics.md) · [financial normalization](references/financial-normalization.md) · [quant workbench](references/quant-workbench.md) · [quant data contracts](references/quant-data-contracts.md) · [source access](references/source-access.md) · [nasdaq night session](references/nasdaq-night-session.md)

#### Audit a single return series

> Start with my dated price file. Check session order, duplicate dates, gaps and adjustment basis. Trace a large jump to a split, dividend, genuine return or unresolved event before using it in a model.

#### Trace revised prices and fundamentals

> I have two snapshots for the same issuer. Compare observation, publication and capture times, then show which revisions were eligible at each earlier cutoff. Preserve the original values.

#### Normalize financial statements

> From the supplied SEC facts, reconstruct trailing flows with compatible fiscal windows, units and currencies. Reconcile shares and price to the earnings-yield calculation. Show missing components and competing definitions.

#### Link a company through a ticker change

> Using the dated identifier history I supply, match the company and share class across the symbol change. Check a potential ticker reuse and carry any unresolved identity gap into the eligibility report.

#### Check a night-session price

> Map these Nasdaq overnight bars to the declared session and trading date. Inspect timestamps, daylight saving transitions and any session without a valid close.

#### Compare data providers

> Compare a free source with an existing subscription for the horizon I name. If the provider is down or access has expired, document the failure, cutoff and resulting gaps. Use an allowed free or offline fallback only when my source instructions permit it.


<a name="topic-historical-coverage-recovery"></a>

### Recover gaps in a historical universe

Researchers maintaining security histories. [historical coverage recovery](references/historical-coverage-recovery.md)

#### Repair a gap within a storage budget

> I’ll supply the archive, missing-session report, private storage root and cap. Separate ticker changes, delistings, missing filings and missing quotes. Retrieve only the needed permitted records and compare coverage before and after on the same names and sessions.

#### Audit eligibility after an identity repair

> For a repaired symbol, trace the old and new share-class identifiers through the required lookback. Show the first decision at which each signal has enough history and the dates where held positions can be valued.


<a name="topic-historical-data-and-monthly-experiments"></a>

### Compare monthly portfolio policies

Researchers running repeated portfolio experiments. [backtest data storage](references/backtest-data-storage.md) · [compact evidence](references/compact-evidence.md) · [monthly portfolio validation](references/monthly-portfolio-validation.md) · [portfolio policy profiles](references/portfolio-policy-profiles.md)

#### Compare policy choices before a pilot

> Compare holding my starting basket with cost-aware rotation, event-driven trading, volatility-targeted exposure, relative-strength sector rotation, risk-budgeted sizing and benchmark-aware active management. Freeze my horizons, regime reference, benchmarks and costs first. Compare paired windows and explain which decisions changed the outcome.

#### Resume a bounded download

> My historical download stopped halfway through. Check the retained manifest against the request, resume missing pieces inside the stated cap and report unresolved datasets. Preserve existing verified observations.

#### Reuse an archive at a new cutoff

> I want another host to reproduce this study. Export the permitted compact inputs, dates, stock identities and hashes, then verify the fresh extraction. Explain which observations would require a new capture at a later cutoff.

#### Compare fixed baskets with monthly rebalancing

> From the same frozen initial holdings, compare holding with a rule that recomputes targets monthly. Reconcile each signal, next feasible trade, settlement, cost and unfilled slot before attributing the return difference.

#### Keep a large experiment reviewable

> Run my specified large calculation using the retained data and storage budget. Return a compact record of inputs, code identity, parameters, outputs and missing evidence that another reader can verify.

#### Test the equity budget against position limits

> Use these volatility estimates to target a 92% equity allocation across four assets. Require at least 9% and at most 34% per asset. Report any binding constraints, cash and the feasibility check.


<a name="topic-backtesting"></a>

### Replay a strategy without hindsight

Researchers with dated prices and rules. [quant workbench](references/quant-workbench.md) · [research methods](references/research-methods.md) · [strategy playbook](references/strategy-playbook.md) · [nasdaq night session](references/nasdaq-night-session.md)

#### Replay a daily trend rule

> Use the daily trend or dual-moving-average rule I specify. Identify the first completed signal and the first feasible subsequent execution. Compare net results with holding the same eligible securities.

#### Check the default trading costs

> Backtest my strategy against its benchmark with the default assumptions. Show how much you deduct for trading costs and separate any loss caused by a gap before the next open.

#### Request a specific trading cost

> Repeat the same test charging 10 basis points per side on the dollars traded. Keep all other modeled trading costs at zero. Show the change in final value and total fees.

#### Test a paper portfolio after costs

> Replay my dated target portfolios with cash, spreads, fees, trade-size limits and a total-return benchmark. Show the turnover, maximum drawdown and periods of underperformance.

#### Audit unusually strong results

> A backtest shows high annual returns. Check what the selector knew at each cutoff, how failed and delisted names entered the sample, and how many alternate rules were tried. Recalculate with wider costs and a later start.

#### Compare daily and intraday fills

> Use the same opening-range rule and show what can be inferred from daily bars versus completed intraday bars. Trace a night-to-morning decision through the actual exchange sessions.

#### Prepare a forward paper study

> Freeze the rule, population, horizon, entry clock, benchmark and evaluation measure. Define the minimum records needed at each future decision so a reviewer can reconstruct the performance afterward.


<a name="topic-statistical-validation"></a>

### Validate signals on unseen dates

Researchers estimating the reliability of a result. [quant research](references/quant-research.md) · [quant workbench](references/quant-workbench.md) · [research methods](references/research-methods.md) · [experiment registry](references/experiment-registry.md)

#### Build causal evaluation folds

> Use my dated samples, feature-availability times and label end dates to create expanding training and test windows. Purge overlapping labels, apply the stated embargo and list any future features that would leak into training.

#### Measure uncertainty across overlapping periods

> My rolling one-year windows start one month apart. Estimate uncertainty using a dependence-aware method and report a disjoint-window sensitivity. Explain the effective evidence for outperformance.

#### Account for a large strategy search

> I tried several hundred rules on the same history. Report the full trial count, failed variants, selection criterion and applicable multiple-testing adjustment. Reserve an untouched period for the chosen rule where one exists.

#### Register and revisit a challenger

> Record the original hypothesis, portfolio rules and scoring measure before evaluating it. Keep revisions and abandoned attempts in the journal, identify overlapping evaluations and compare the challenger with the incumbent on matching data.

#### Separate replication from forward evidence

> Using my research journal, show which predictions were captured before their outcomes, which rows were reconstructed later and which decisions still lack outcome marks.

#### Check attribution and robustness

> Use my strategy and factor returns to estimate factor exposure. Test sensitivity to the chosen dates and costs while holding the prespecified model fixed, and report each attempted variation.

#### Analyze a strategy with little trade history

> Using the registered minimum-trade and drawdown requirements and my retained performance marks, assess a promising paper result. Show which tests it passes, which evidence is still thin and which observations were used to choose the rule.


<a name="topic-quant-construction"></a>

### Translate portfolio constraints into holdings

Researchers building allocations. [quant workbench](references/quant-workbench.md) · [institutional manager](references/institutional-manager.md) · [report facts](references/report-facts.md)

#### Find a feasible allocation

> Using my asset exposures, covariance matrix and mandate, solve for an allocation within the issuer, group, gross, net, cash, turnover and liquidity limits I provide. Compare with equal weighting and identify binding limits.

#### Explain an infeasible mandate

> My allocation solver failed. Identify the conflicting constraints using the supplied data. Show what would change if I relaxed one named limit and label that result as a separate scenario.

#### Test return and covariance assumptions

> Review my return calibration, sample length and shrinkage choice. Rerun the optimizer under the alternative risk assumptions and show how weights and estimated risk move.

#### Control tracking risk and capacity

> Against my benchmark, calculate active exposures and modeled tracking risk. Stress the costs and capacity of the required trades, including a smaller account or wider spread.

#### Convert weights into a funded proposal

> Use my capital, prices, lot increments, cash reserve and fees. Report desired and feasible holdings with their units. For signed research weights, explain what account permissions and financing would be needed to implement them.


<a name="topic-volatility-and-risk"></a>

### Model volatility, tails and drawdown

Researchers interpreting portfolio risk. [garch volatility](references/garch-volatility.md) · [quant workbench](references/quant-workbench.md) · [portfolio management](references/portfolio-management.md) · [risk diagnostics](references/risk-diagnostics.md)

#### Compare a volatility model with a simple baseline

> Fit GARCH(1,1) to my audited prices with the innovation distribution I specify. Show convergence, stationarity and residual checks, then compare holdout QLIKE with a baseline over the same horizon.

#### Check asymmetric volatility forecasts

> Compare the asymmetric models the installed environment supports on the same data and dates. Explain where the downside response differs and any fit that failed its diagnostics.

#### Stress loss and concentration together

> Calculate historical tail loss and contributions to portfolio variance using my holdings and covariance assumptions. Run the supplied stress scenarios and identify the largest sources of loss.

#### Investigate a risk-limit breach

> Replay the reported breach using the original positions, parameters and time horizon. Show how much depends on a model assumption and what the evidence supports as a change to future research.

#### Combine conditional variance paths

> Use the asset variance paths, correlations and declared full-notional weights. Show the supported portfolio horizons, failed component fits and any withdrawal risk that depends on cash availability.


<a name="topic-factor-toolkit"></a>

### Estimate factor exposures

Researchers working with cross-sectional and factor data. [factor toolkit](references/factor-toolkit.md) · [analysis contracts](references/analysis-contracts.md)

#### Normalize within sectors

> Winsorize the supplied metrics within their dated sectors at my chosen quantiles, then compute population z-scores. Report small or constant groups and missing issuers.

#### Explain factor exposure

> Fit three- and five-factor Fama–French models to frequency- and currency-matched returns. Report per-period alpha, loadings and residual variation alongside the sample used.

#### Separate a signal from style risk

> Using my factor exposures, covariance matrix and specific variances, decompose portfolio risk and residualize my ranking against the declared styles. Explain how the resulting ranks changed.

#### Explore financial structure out of sample

> Fit the supplied transformation or clustering method only on the training data. Apply the frozen parameters to a later cross-section and show which features drive the differences.


<a name="topic-time-series-research"></a>

### Test time-series assumptions

Researchers working with price paths and pairs. [time series toolkit](references/time-series-toolkit.md)

#### Simulate a price path under a declared model

> Use my geometric Brownian motion assumptions, grid and seed. Compare sampled moments with the model’s analytic values and identify whether the drift is a real-world assumption or a pricing input.

#### Measure a trend as it unfolds

> Estimate the trend and its changes from my dated series using only observations available by each date. Show the lag, units and response to the largest move.

#### Normalize a fixed pair

> Freeze the pair, training interval and hedge-ratio method before computing the spread. Apply the same normalization to later observations and show where missing quotes interrupt the series.


<a name="topic-derivatives-toolkit"></a>

### Price derivatives and reconcile contract cash flows

Researchers familiar with derivative contracts. [derivatives toolkit](references/derivatives-toolkit.md) · [multiasset platform](references/multiasset-platform.md)

#### Price an American option and check the grid

> Use my strike, exercise style, expiry, continuous dividend yield and rates with a CRR tree. Compare several step counts. Identify features of the actual contract the model cannot price.

#### Recover implied volatility from a premium

> Given the observed premium per underlying unit and my chosen model, solve for volatility within the specified bracket. Show whether the tolerance was reached or the premium is outside the model’s range.

#### Reconcile an FX forward

> Compute the covered-interest forward using my domestic and foreign rates and compounding assumptions. Show the currency orientation, forward points and impact of any omitted basis or costs.

#### Reconcile clean and dirty bond prices

> Discount my complete fixed-rate, noncallable bond cash flows under the stated yield convention. Show accrued interest, clean and dirty value and the impact of a different day-count convention.

#### Reconcile futures variation margin

> Use the daily settlement series, multipliers, ticks, quantities and fees. Show the cash change on each day, including a negative settlement price if present.


<a name="topic-multiasset-paper"></a>

### Replay multi-asset paper events

Researchers auditing trade and settlement scenarios. [paper exchange](references/paper-exchange.md) · [platform readiness](references/platform-readiness.md) · [multiasset platform](references/multiasset-platform.md)

#### Reconcile a multi-asset ledger

> Replay my synthetic equity, bond, crypto, futures and FX events. Reconcile cash, receivables, positions and fees in their original currencies before translating the account.

#### Test a cancellation and restart

> In a paper scenario an order was partially filled before cancellation and the session stopped. Resume from the saved record, reconcile the fills once and report remaining exposure.

#### Model an explicit option exercise

> Using my supplied exercise event, contract terms and deliverable, show the resulting cash and positions. Identify any missing assignment or settlement evidence.

#### Check platform coverage by asset class

> For each instrument in the proposed paper mandate, separate valuation, paper replay and actual broker support. Verify which order types the present host exposes.


<a name="topic-exact-source-coverage"></a>

### Map a request to an entire source set

Researchers checking the completeness of a research brief. [source coverage](references/source-coverage.md)

#### Account for every topic and source

> Here are my original question and the complete source bundle. List each requested topic, show the source passages that address it and identify missing, inaccessible or ambiguous evidence. Deliver the verified Markdown and JSON reports together.


<a name="topic-source-bound-insider-disclosures"></a>

### Audit insider transactions and ownership snapshots

Researchers reading original disclosure rows. [insider disclosures](references/insider-disclosures.md) · [source coverage](references/source-coverage.md)

#### Check the units in an insider filing

> I’ll supply a filing with multiple transactions and footnotes. Preserve the code, date, security class, mechanism, currency and units on each row. Calculate totals only for rows whose quantities and units can be combined.

#### Compare reported holdings and amendments

> Use both original snapshots and the amendment. Identify the correct reporting period, entity and ownership basis. Which apparent changes can be traced to corrections, and which remain unexplained?


<a name="topic-metric-specific-revision-delivery"></a>

### Compare revisions for a single analyst metric

Researchers working with dated estimates. [analyst revisions](references/analyst-revisions.md) · [source coverage](references/source-coverage.md)

#### Reconstruct analyst revisions from sources

> For every firm and analyst in my supplied history, match a new target, EPS estimate or revenue estimate with an earlier figure for that metric and period. Check an apparent initiation against older coverage. Deliver the verified table with exclusions.

#### Distinguish target levels from target changes

> The latest table contains targets but few revision events. Report forward targets under their stated currencies and horizons. Identify which firms have enough evidence for a dated change and where the prior observation is missing.


<a name="topic-integrated-original-source-research"></a>

### Derive research from original documents

Researchers retaining filings, estimates and valuation inputs. [supplied research](references/supplied-research.md) · [analyst sources](references/analyst-sources.md) · [reit reconciliation](references/reit-reconciliation.md)

#### Build comparable target cohorts

> Use the original reports and their manifest to construct a target cohort at my cutoff. Compare it with the latest visible targets. Preserve revisions with unknown publication times or horizons as unresolved inputs.

#### Trace a REIT measure back to its source

> Reconcile reported FFO, AFFO and cash from operations using the original REIT disclosures. Identify where capital spending might overlap, and show how the result changes under each supported treatment.

#### Test a valuation claim against the actual objective

> My draft says that a historical ratio proves the stock is undervalued. Trace the source facts and reproduce the ratio, then evaluate the cash-flow and terminal assumptions that the valuation would require.


<a name="topic-original-source-reit-research"></a>

### Reconcile REIT property and cash-flow disclosures

Researchers evaluating real estate issuers. [supplied research](references/supplied-research.md) · [reit reconciliation](references/reit-reconciliation.md) · [reit sources](references/reit-sources.md) · [final report](references/final-report.md) · [original source lineage](references/original-source-lineage.md)

#### Trace individual REIT operands

> Use the original reports to build a table of each figure’s definition, entity, period, currency and source. Reconcile recurring capital costs across FFO, AFFO and operating cash where the issuer provides the detail.

#### Interpret a property percentage correctly

> A property disclosure gives a percentage with an unclear denominator. Compare the source wording, property count, ownership share and reporting cutoffs. Identify any scope or amount that cannot be recovered.

#### Deliver the verified REIT report

> From the supplied manifest, build the source-bound REIT result and verify the Markdown and JSON delivered to me. Keep unresolved capex overlap and property attribution visible in both.


<a name="topic-source-bound-research"></a>

### Tie calculations and decisions to their sources

Researchers building an auditable decision. [source bound workflow](references/source-bound-workflow.md) · [evidence semantics](references/evidence-semantics.md) · [ranking alignment](references/ranking-alignment.md)

#### Bind a calculation to its actual operands

> Here are the original inputs, a normalization table and a proposed calculation. Trace each input back to its file and field. Identify unused material inputs, gaps in dates and any inference the source never made.

#### Check price and earnings identity

> Trace the share count, earnings claimholders, price date and currency behind this valuation multiple. Show whether these quantities refer to the same issuer, class and reporting basis.

#### Compare rankings with different inputs

> Two analysts named the same stock. Reproduce their scorers against the retained inputs and dated cutoffs. Identify which rankings, scores and selection decisions genuinely agree.

#### Handle imprecise events and review dates

> The supplied event is dated only to a quarter and the portfolio needs a later cash review. Preserve that timing precision, trace the cash events and mark the earliest supported review date.

#### Audit a projection offline

> Use only my supplied files to reproduce the report. Verify reported figures against saved calculation outputs, record missing dependencies and distinguish a missing source from a calculation that remains unsupported.


<a name="topic-report-facts"></a>

### Turn computed results into traceable facts

Researchers preparing reports for another reader. [report facts](references/report-facts.md)

#### Trace a research number to a result file

> Use my completed quant bundle to create a table of reportable facts. Beside each value, show its units, source field, run identity and any interpretation the source leaves unresolved.

#### Explain a public-company ranking queue

> Use the retained value, quality and momentum output to explain the order of candidates. Cite the exact fields supporting the ordering and preserve the unresolved data rows.

#### Attach labels to selected outputs

> I’ll specify the fields and labels my report needs. Map each label to the retained result, declare any units that I supplied, and verify the resulting Markdown and structured facts together.


<a name="topic-run-and-report"></a>

### Run a calculation and verify its report

Researchers using the offline quant workbench. [run and report](references/run-and-report.md) · [desk workflows](references/desk-workflows.md)

#### Run the operations in a supplied request

> Use my workbench request and its original source files. Resolve each operation, parameter and input field, then deliver the numerical report and its verification result from a new private folder.

#### Explain a partly computable request

> Run the supported jobs from my request even if another job lacks a required input. Show results, defaults and unmet dependencies per job. Check the final prose against what actually ran.

#### Report several analyst cohorts

> Using the local source rows, report comparable forward targets by issuer, currency, basis and horizon. Keep fair-value estimates, historical trading ranges and access records in their own categories.

#### Compare requested and proposed order fields

> Using the original source pointer and the proposed payload, trace differences in size, denomination, order type, duration and price limit. Record the comparison as a private advisory report.

#### Check whether a model followed its evidence

> Compare a model’s answer with its retained report. Score numerical replay, source selection, complete artifacts and interpretation separately so agreement on one number does not decide the entire review.

#### Run one offline report

> Use the fictional raw CSV risk request in the desk guide with --raw risk. Explain the unit conversion and what happens if a price row is duplicated. Then use the prepared fictional risk example in desk.py. Explain how the second-worst loss contributes to expected shortfall, then show the JSON input I can adapt. Replace a close with null and tell me exactly what to verify before measuring risk. Restore the original example, copy its dates to the optional sessions list, then remove the same middle session from dates, prices and sessions. Does the independent calendar catch the gap?

#### Compare annual revenue as of a date

> Use the offline revenue example to explain which filing was available at the cutoff. Move the cutoff past the revised filing and compare both accessions and the growth decision. Explain why a lookalike digit in an accession must stop revision selection.

#### Review factor uncertainty

> Run the desk factors example and explain the two exposures and uncertainty around the intercept. Explain why the result cannot establish persistent alpha. Then make the style and market series identical and explain why the estimate is blocked.

#### Diagnose a missing price

> Run the momentum example. Explain the lookback and why one name drops out. Show the effect of an interior gap on adjacent pairs without filling any prices. Then duplicate the leading history under another symbol and explain how the tie is resolved.

#### Trace the first modeled fill

> Run the crossover example. Trace the first completed signal to its next open and explain why the last signal changes no holdings. Return the reproducible report.


<a name="topic-canonical-generated-research"></a>

### Publish one consistent research result

Researchers delivering both prose and structured output. [final report](references/final-report.md) · [issuer evidence](references/issuer-evidence.md)

#### Verify a report before exporting it

> Using my supplied original documents, prepare the supported analytical sections, inspect the calculated results, and correct any resolvable field mappings. Export the verified Markdown and JSON from the same frozen preparation.

#### Compare two funding estimates on their own bases

> Trace both amounts to their source, currency, period and account scope. Show the shortfall or surplus on compatible amounts, flag point-in-time versus annual changes, and keep unsupported comparisons open.

#### Write a conditional investment thesis

> Use the issuer and event evidence I attach to define facts that justify review and facts that would invalidate the thesis. Label my chosen thresholds, preserve the flexible horizon and trace each conclusion to the corresponding result.


<a name="topic-bound-research-claims"></a>

### Test exactly what a research claim says

Researchers challenging a draft conclusion. [scenario claims](references/scenario-claims.md) · [source claims](references/source-claims.md) · [news evidence](references/news-evidence.md) · [report claims](references/report-claims.md) · [reit sources](references/reit-sources.md) · [final report](references/final-report.md)

#### Find a counterexample to a scenario claim

> On the finite parameter range I supply, test whether a condition is necessary or sufficient for my stated return or value objective. Show counterexamples for the individual conditions and their combination.

#### Check the meaning of an accounting claim

> Trace a claim about profit, per-share earnings or a property fraction through the original source fields. Check the denominator, entity and period and explain whether the asserted label is justified.

#### Count all the evidence behind a consensus

> Use my complete dated source set and declared search terms to examine all matching analyst and guidance records. Document exclusions, later revisions and observations whose publication time is unresolved.

#### Check a final conclusion against the run

> I will provide the original sources, saved helper results and the report to deliver. Verify each quantitative conclusion, objective and unit in the actual output files. Point to claims that change the objective or extend beyond the sampled scenarios.


<a name="topic-source-study-and-withdrawal-evidence"></a>

### Test whether a study supports a specific cash need

Researchers connecting data quality to portfolio outcomes. [quant data contracts](references/quant-data-contracts.md) · [holdings event ledger](references/holdings-event-ledger.md) · [risk diagnostics](references/risk-diagnostics.md) · [experiment registry](references/experiment-registry.md)

#### Check data coverage for a withdrawal study

> For my security histories, feature definitions and dated membership list, map the lookbacks, entry prices, held-position marks and terminal coverage needed for the study. Compare using the historical roster with using today’s roster.

#### Reconcile cash through actions and taxes

> Replay my holdings through the recorded corporate actions, accruals, cash payments, trade settlements and withdrawal. Keep uncertain event taxes open and reconcile the cash change at the withdrawal date.

#### Assess a withdrawal under modeled risk

> Use my conditional variance paths and full-notional weights to compare loss scenarios with the withdrawal goal. Show cash available without selling and the horizons supported by the model.

#### Retain the experiment’s actual outcome

> Run my declared experiment once in a new private directory. Preserve its inputs, journal transitions, outputs, errors and incomplete attempts. Summarize what ran and what still needs evidence.


<a name="topic-research-alignment"></a>

### Check that the analysis answers the mandate

Research reviewers tracing decisions and cash flows. [research alignment](references/research-alignment.md) · [run and report](references/run-and-report.md) · [portfolio decision calculations](references/portfolio-decision-calculations.md) · [planning input roles](references/planning-input-roles.md) · [portfolio projection](references/portfolio-projection.md) · [planning comparison](references/planning-comparison.md) · [flow normalization](references/flow-normalization.md)

#### Audit a model’s interpretation of my request

> Trace my universe, horizon, scoring rule, source choices and exit conditions to the fields actually used. Identify supplied data the model ignored, defaults it assumed and acquisition gaps that affected the answer.

#### Rebuild a purchase and withdrawal timeline

> Replay my proposed buys, fees, sale settlements, intermediate withdrawal and interest accrual. Show the cash trough on the actual event dates and the difference between selected size and affordable size.

#### Reconcile a stock vest and a partial account

> Use the supplied gross vest, withholding, shares delivered and cash posting. Reconcile known account equity, position concentration and the full-account denominator. Label the scope of any session or lifetime return.

#### Reconcile a deal’s value and its cash impact

> Trace purchase consideration, assumed debt, cash acquired and transaction costs to the deal disclosures. Explain the spread between stated deal value and acquirer cash use, including unresolved components.

#### Check terminal value against reinvestment

> Use my forecast, terminal growth, reinvestment and return assumptions. Reconcile owner cash flow and show sensitivities both for value and for the distinct investment-return objective.

#### Audit a strategy replay and its claims

> Check the split and dividend basis, complete moving-average or opening-range signal, first tradable bar, costs and return period. Match any claimed forward observations to captured predictions, and identify missing model or risk evidence.


<a name="topic-checked-model-answers"></a>

### Verify values in a model’s delivered answer

Reviewers comparing calculations and narrative. [model alignment hardening](references/model-alignment-hardening.md) · [source bound workflow](references/source-bound-workflow.md) · [model independent research](references/model-independent-research.md)

#### Verify a supplied request end to end

> Run the supported offline request in a fresh private directory. Return the recorded input identity and the generated results, verify the exported files, and show which operations were actually executed.

#### Catch a plausible order-sizing mistake

> Using the supplied price, cash, trade increment and fees, calculate both the chosen order and the largest affordable order. Reconcile gross value, costs, net proceeds or debit and remaining cash for each.

#### Challenge a concentration percentage

> A model reports the weight of one issuer from an incomplete account. Recompute the issuer dollars and share of known equity. Identify the missing denominator needed to claim a full-account percentage.

#### Compare two verification receipts

> The two reports show matching hashes. Check the algorithm, exact files, object boundaries and canonicalization before claiming the full inputs match. Separate source identity, current execution and successful export.


<a name="topic-portable-quant"></a>

### Replay portable calculations offline

Quant researchers comparing environments. [portable quant](references/portable-quant.md) · [costed bar replay](references/costed-bar-replay.md) · [vintage eligibility](references/vintage-eligibility.md) · [terminal return coverage](references/terminal-return-coverage.md)

#### Run the bundled portable example

> Use examples/portable-workbench.json with the workbench prepare, run and verify steps. For each job show the inputs, calculation result or missing dependency. Keep the output local and preserve the package identity.

#### Bound historical value eligibility without invented times

> Using these original values, revisions, publication bounds and price basis, show the earliest and latest dates each value could have been used. Keep an unknown first publication time as a bound.

#### Include a delisting return exactly once

> My price series may already contain a terminal loss. Use the event-specific provider record to determine whether to apply the delisting return. Report the unresolved cases and the effect on portfolio performance.

#### Compare three optional scientific operations

> Use the bundled ARIMA, cointegration and European-option examples as input templates. Preserve declared model order, dependent series, option assumptions and units. Return a separate status for every job this environment can run.

#### Compare a named sentiment baseline

> Run the VADER example on my dated English text. Preserve the input order and model identity, then compare its scores with my labels and the supplied alternative.

#### Replay bars including execution costs

> Use the bundled costed-bar example as a template for my prices, trades, cash and costs. Show the time of each decision and execution, any unavailable fills and the final net equity.

#### Check portability on a constrained host

> Run the host preflight, then attempt one supported calculation. Report dependency versions, missing optional operations and the offline fallback that actually ran.

#### Select the available financial revision

> One issuer released a financial figure and later revised it. Using the supplied vintage table, select the value actually available at my decision cutoff and show how using the revised figure would change the calculation.


<a name="topic-model-comparison"></a>

### Compare models on the same evidence

Researchers designing a blind comparison. [model independent research](references/model-independent-research.md) · [quant workbench](references/quant-workbench.md) · [research handoff](references/research-handoff.md) · [PROVENANCE](PROVENANCE.md) · [SOURCES](SOURCES.md) · [THIRD PARTY NOTICES](THIRD-PARTY-NOTICES.md)

#### Prepare a blind comparison packet

> Freeze my original research question, calculation inputs, parameters, decision cutoff and package version. Prepare the participant inputs and separate evaluator material. Preserve the first answer from each model.

#### Explain different picks on identical data

> Compare the two models’ selected securities with their saved numerical outputs. Check eligible universe, score formula, ties, defaults and final selection. Identify where the paths first diverge.

#### Compare independent data collection

> Let each model collect permitted observations for the same question and cutoff. Record source access, missing observations and selected vintages, then compare their results with a shared frozen-input replay.

#### Assess the strength of agreement

> From the sealed outputs, distinguish matching inputs, identical calculations, similar rankings and shared opinions. Show what additional observations would support a performance claim.


<a name="topic-quant-research-assurance"></a>

### Qualify a study before relying on it

Quant reviewers assessing research readiness. [quant research assurance](references/quant-research-assurance.md) · [quant data contracts](references/quant-data-contracts.md) · [release acceptance](references/release-acceptance.md) · [maintaining the skill](references/maintaining-the-skill.md) · [portable research replay](references/portable-research-replay.md)

#### Check the data my strategy actually needs

> Freeze my universe, lookbacks, decision and execution times and valuation policy. Make a grid of required observations by security and date. Identify which prices are observed, modeled, stale or missing and which decisions depend on them.

#### Audit the dates throughout one research run

> Start with a clean mandate from this request. Compare financial period age, first public availability, price timestamps, event calendars, review horizon and forced-exit assumptions across the tools used. Report any conflicting clocks.

#### Challenge an optimized result

> Compare the allocation with sample, EWMA and conditional volatility estimates. Stress tail losses, correlations and costs, and show which findings survive the alternative assumptions.

#### Trace a multiple to its claimholders

> Using original financial and market records for my peers, reconcile enterprise and equity values, earnings basis, reporting periods and share classes. Identify modeled labels and unsupported cash addbacks.

#### Check capital-preservation claims

> Compare my conditional objectives with the supplied cash flows and explicitly sampled valuation scenarios. Search for counterexamples and report which boundaries follow from arithmetic versus uncertain assumptions.

#### Recover an offline research run

> Use only my frozen files and package instructions to reproduce the study on this host. Keep acquisition offline, preserve uncomputable jobs, and show the smallest additional input that would close each material gap.

#### Review the evidence for a changed release

> From the candidate and prior verified release, identify changed behavior, affected examples, and impact on the existing P1/P2/P3 cases. Preserve original prompts, outcomes and evidence and run the relevant regression fixtures.

#### Quantify what a missing field prevents

> Given my source observations and normalization results, list unavailable fields by issuer and period. Show which could be recovered from an allowed original source and which remain unsupported by the calculation.


<a name="topic-institutional-event-research"></a>

### Run and review event-driven paper research

Researchers evaluating an event-driven process. [institutional research](references/institutional-research.md) · [source bound workflow](references/source-bound-workflow.md) · [costed bar replay](references/costed-bar-replay.md) · [research operations](references/research-operations.md) · [review packet](references/review-packet.md) · [institutional acceptance](references/institutional-acceptance.md)

#### Build an event research brief

> For my declared universe and horizon, use dated evidence to frame competing explanations for the event, a contrary observation, invalidation conditions and a review date. Record accessible flow and squeeze evidence where relevant.

#### Challenge the event strategy design

> Before calculating its returns, review my event rule for revisions, survivorship, repeated threshold searches, borrow and spread assumptions. Specify what the test could establish about the rule.

#### Replay the bundled paper example

> Run the institutional paper demo in a new private directory. Check the first recorded responses, restart behavior, valuations and net results. Identify which evidence comes from the fictional fixture.

#### Register and resume a research workflow

> Register my explicit sources, universe, cadence, reviewer and baselines for this research exercise. Inspect a supplied interrupted run, reuse verified captures, and compare the completed full snapshot with an incremental replay at the same cutoff.

#### Evaluate reviewer usefulness

> Use the fixed roster and prespecified protocol to compare unaided and assisted case outputs. Include missing cases, reviewer time, delayed outcomes and the agreed quality measure. Report economic returns separately.

#### Prepare an offline review packet

> Seal the declared roster, criteria, original responses, sources and retained computations. Verify the dependencies and keep participant inputs separate from evaluator evidence. Return the completed readable brief and review findings.

#### Check a specific installation

> On the named host, review the actual package, runtime, data coverage, source permissions, restart and recovery evidence against the operating runbook. Identify the unexercised capabilities and requirements the institution would need to supply.


<a name="topic-institutional-research"></a>

### Assess a research program

Portfolio managers and research leads. [institutional manager](references/institutional-manager.md) · [capabilities and limits](references/capabilities-and-limits.md)

#### Run a portfolio-manager review

> Use the supplied mandate, exposures, liquidity and strategy evidence to prepare a decision memo. Prioritize the questions that could change an allocation and identify who can resolve them.

#### Design a historical-data coverage plan

> For my strategy and horizon, map membership, prices, corporate actions, filings and revisions to the original records and dates required. Distinguish recoverable history from facts that would need prospective capture.

#### Design two validation studies

> I want to test analyst skill and news sentiment separately. For each, specify the prediction timestamp, label, horizon, baseline, costs and controls for revisions or repeated observations.

#### Review a research operation for adoption

> Use only the actual host evidence, frozen samples, support terms and observed recovery exercises. Distinguish calculational correctness, operational readiness and the evidence for economic benefit.


<a name="topic-buyer-qualification-and-answer-review"></a>

### Evaluate the product a research team would receive

Research leads and prospective buyers. [answer review](references/answer-review.md) · [buyer qualification](references/buyer-qualification.md) · [institutional acceptance](references/institutional-acceptance.md) · [INSTALL](INSTALL.md)

#### Review the delivered answer

> Compare the actual Markdown and structured answer with my original request and sources. Itemize missing topics, wrong units and unsupported conclusions. Apply the review tolerance we agreed before opening the answers.

#### Compare workflows on quality and cost

> Using fixed cases and the retained unaided and assisted outputs, compare task time, material errors and run costs. Show the sample size, comparable tasks and any missing observations.

#### Prepare a buyer’s qualification brief

> For the named team and host, map the skill’s documented functions to calculations that were actually exercised, data rights, runtime support, operational ownership and unresolved requirements. Summarize what the available evidence supports buying.

#### Set up a pilot evaluation

> Use a permitted local environment and a fictional case first. Record installation identity, supported operations, observed failures and a reproducible review criterion before trying the prospective workflow.


<a name="topic-local-fund-adoption"></a>

### Evaluate a local research workflow on a fund’s evidence

Teams validating historical data and performance. [research history](references/research-history.md) · [linux scientific runtime](references/linux-scientific-runtime.md) · [buyer qualification](references/buyer-qualification.md) · [sec mirror coverage](references/sec-mirror-coverage.md) · [filing visibility](references/filing-visibility.md) · [strategy evaluation](references/strategy-evaluation.md)

#### Rebuild the universe at the decision date

> Using the supplied membership history, filings and revisions, reconstruct the eligible roster at my cutoff. Show late observations, known exits, missing source captures and which affected scores can be computed.

#### Verify a capped filing export

> From the same fixed SEC mirror revision, compare the declared row count with the ordered pages actually captured. Show the exact covered population and gaps from an interrupted query or row cap.

#### Check whether a filing was visible in time

> Reconcile the accession inventory with the dated feed captures. Mark filings witnessed before the decision, filings witnessed later and intervals where availability remains uncertain.

#### Review measured costs and performance

> Using the retained orders and fills, estimate cohort shortfall at feasible entries. Reconcile strategy and benchmark marks over the registered return windows, including fees and dividends. Identify the gaps that limit the comparison.

#### Test a daily activity limit

> Use the supplied account snapshot, working orders, executions and proposed order to calculate projected order count and gross turnover for the session. Distinguish this research check from actual broker permission.


<a name="topic-robustness-tests"></a>

### Challenge a lead over two benchmarks

Researchers testing a return hurdle. [benchmark robustness](references/benchmark-robustness.md) · [allocation check](references/allocation-check.md)

#### Measure the stronger benchmark

> Compare every fully observed rolling year with the stronger of my two total-return benchmarks. Show 10, 20 and 30 point hit rates, separate profitable years, and count distinct downturns.

#### Challenge a fitted result

> Freeze my training cutoff and compare later results. Stress the best months, include unresolved trials and label any fit that saw the outcomes. Do not turn fitted weights into orders.

#### Audit a ranked replacement list

> Use the dated issuer roster and my stopped names to replay reserve choices. Show aggregate and distinct-issuer targets, mark drift and identify any proposed purchase that depends on stale identity evidence.


<a name="topic-policy-components"></a>

### Audit selection and eligibility

Researchers designing portfolio rules. [portfolio methods](references/portfolio-methods.md) · [strategy catalog](references/strategy-catalog.md)

#### Count matched wins

> Count only complete months in which a stock beat both benchmarks. Apply my minimum win count, trend filter and sector cap. Show the unfilled weight.

#### Trace overlapping factors

> Start from my dated quality and value scores. Compare each selection order and explain which candidates were displaced when two share classes had the same issuer.

#### Reconstruct eligibility

> Check every backup candidate since its anchor date. Distinguish an observed breach from an unresolved price gap and show how either affects selection.

#### Combine portfolios that share holdings

> Use my dated sleeve budgets and relative position units. Show how much each sleeve contributes to every security, add up issuer exposure across share classes and reconcile all cash.


<a name="topic-timing-sensitivity"></a>

### Separate selection from timing

Researchers comparing portfolio rules. [rebalance dates](references/rebalance-dates.md) · [selection signals](references/selection-signals.md) · [filing signals](references/filing-signals.md)

#### Check timing sensitivity

> Keep the stock signal fixed. Test every feasible offset in my rebalance interval and report the median outcome, the range and every missing price.

#### Assess a return path

> Compare return continuity and volatility-adjusted trend on the same historical universe. Show which leaders fall out when the lookback changes.

#### Check the accounting history

> Rank profitability stability using the annual statements that were available at the cutoff. Explain exclusions and which issuers have incomplete history.


<a name="topic-risk-weight-tests"></a>

### Evaluate a minimum-variance portfolio

Researchers with dated constituent and return histories. [risk allocation](references/risk-allocation.md) · [strategy catalog](references/strategy-catalog.md) · [rebalance dates](references/rebalance-dates.md)

#### Test the allocation

> Estimate long-only minimum-variance weights at each rebalance with my position cap. Compare with equal weights over the next period after turnover costs. Show any failures to estimate or converge.

#### Challenge a low-risk ranking

> Compare the low-beta and low-total-volatility rankings on identical dates and report their overlap. Test sensitivity to the estimation window without choosing it from the final period.

[Skill guide](README.md) · [How examples are maintained](references/maintaining-the-skill.md)
