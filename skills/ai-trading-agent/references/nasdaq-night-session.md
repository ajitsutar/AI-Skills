# Nasdaq overnight equity research

Select the `nasdaq_23_5` profile for the Nasdaq Stock Market (XNAS). Nasdaq announced its first Night Session for Sunday, December 6, 2026 at 21:00 New York time, for the Monday, December 7 trade date. Recheck the exchange’s implementation and trading notices for the date of a live request. A calendar classifies the scheduled window. Establish venue operations, symbol status, broker access and feed coverage separately. [Nasdaq implementation notice](https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2026-72) · [Exchange FAQs](https://www.nasdaq.com/docs/nasdaq-global-trading-hours-faqs)

## Clock and coverage

Run `python scripts/trading_calendar.py session --profile nasdaq_23_5 --at 2026-12-06T21:15:00-05:00`. Keep both the timestamp with offset and the designated trade date. This example is Sunday evening in New York and belongs to Monday. On an ordinary full day the Night Session ends at 03:55 ET, premarket starts at 04:00, regular trading runs from 09:30 to 16:00, and postmarket ends at 20:00. The next eligible night starts at 21:00. Check holidays, early closes and special notices before using a boundary. Use the calendar for the relevant venue and product.

Run `python scripts/trading_calendar.py night-bars INPUT.json` to compare a supplied observation grid with scheduled night bars. Record the feed, interval, start/end labeling, cutoff and partial-bar convention. A full night spans 415 minutes. At 15-minute resolution it contains 27 whole bars and a final ten-minute interval. Report a regular-hours-only feed as unable to observe the night. A timestamp alone establishes neither executable liquidity nor a fill.

For example, this fictional feed has the first 15-minute bar and is missing the second at the decision cutoff. Supply bar-end timestamps with their UTC offsets.

```json
{
  "start_date": "2026-12-07",
  "end_date": "2026-12-07",
  "interval_minutes": 15,
  "through": "2026-12-06T21:30:00-05:00",
  "feed_coverage": {"kind": "night", "source": "fictional XNAS night feed"},
  "observed": ["2026-12-06T21:15:00-05:00"],
  "partial_bar": "include"
}
```

## Research and backtests

Date each catalyst by when it became available. Attribute prints to their actual session, keep later news out of earlier rankings, and compare overnight momentum, volume and spreads using matching session windows and feed coverage. Keep regular-session official closes and the 09:30 opening range distinct. A night high can inform the next morning’s brief without becoming part of the opening range. Use the [intraday brief](short-term-trading.md) and [market-flow calculations](market-flow.md) for their input contracts. Start with available free sources and label unavailable night observations.

The `opening-range` operation of `scripts/strategy_research.py` accepts `"session_profile": "nasdaq_23_5"` in its parameter file for a mixed-session backtest. Supply offset-aware, end-labelled OHLCV bars of the declared interval. The result reports the count of source bars by session. It selects regular bars against the exchange’s opening and closing times and interprets `trade_start` as an index into the selected regular bars.

## Paper orders and broker handoff

For a paper replay, supply the night session and observed or fictional event evidence, identify executable order terms, and account for partial fills and expiry. An open night-only order expires at the session cutoff. Carry any filled position and its cost basis forward. A later order requires its own instruction and support.

For a proposed handoff, run `python scripts/execution_handoff.py --xnas-night night-context.json` with the intended order on standard input. Check the broker route, account access, instrument eligibility, venue operation, trading status and exact order terms. A generic extended-hours flag leaves night eligibility unknown. Keep hypothetical evidence labeled throughout the review. [Nasdaq equity trading rules](https://listingcenter.nasdaq.com/rulebook/nasdaq/rules/Nasdaq%20Equity%204)
