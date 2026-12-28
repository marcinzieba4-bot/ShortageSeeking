# ShortageSeeker

ShortageSeeker looks for things the world is suddenly short of, and owns the companies that sell them. Every 21 trading days it holds the three strongest of the shortages it can detect, one third of the money each. When it detects none, it sits in T-bills.

| | |
|---|---|
| **Instruments** | 51 baskets: shares and ETFs of producers, plus cocoa, coffee, sugar and cotton futures |
| **Positions** | At most three baskets, one third each; the rest in T-bills. Long only, no leverage |
| **Decisions** | Checked every day; re-picked every 21 trading days |
| **Backtest since 2018** | {{cagr}} a year, volatility {{vol}}, Sharpe {{sharpe}}, worst drawdown {{maxdd}} |
| **Same period, S&P 500** | {{spy_cagr}} a year, Sharpe {{spy_sharpe}}, worst drawdown {{spy_maxdd}} |
| **Realistic range** | {{off_min}} to {{off_max}} a year, depending only on which day the 21-day clock starts |
| **Status** | Paper-tracked. Rules fixed on 10 November 2026, live signals since 28 December 2026 |

## The idea

When something runs short, its price and the talk about it move first. The profits of the companies that make it follow over the next quarters, and their shares keep rising while the shortage lasts. The strategy tries to be in during that stretch and out when the shortage ends.

It sits under Discretionary AI because an AI analyst made the judgement calls: which 51 themes can run short, which companies gain from each, and which words count as shortage talk. After that it runs on fixed rules, and nobody overrides them.

## How a shortage is detected

A theme counts as short if **any one** of three sources says so.

| Source | Turns on when | Turns off when |
|---|---|---|
| **Price** of the scarce good (30 monthly series from the World Bank, IMF, BLS and futures) | The 6-month rise is at least 1.5 standard deviations above its own 10-year norm **and** the price is at a 24-month high | The price falls below its 6-month average, or after 24 months |
| **News talk** (Hacker News posts and comments that mention the good together with words like "shortage") | Mentions over 3 months are at least twice their 2-year norm, with at least 5 mentions, and shortage talk outweighs glut talk | Mentions fall back below the norm, or after 24 months |
| **Earnings calls** (S&P 500 companies naming the input as a bottleneck) | At least 3 companies name it, at twice the 2-year norm or more | Mentions fall back below the norm, or after 24 months |

**The earnings-call source is dormant.** The open transcript dataset it reads ends on {{last_call}}. Its last signals were switched off on {{calls_ended}} because the data ran out, not because those shortages had eased. Until a new edition appears, the strategy runs on price and news alone, and the {{calls_only}} themes tracked only through calls cannot fire. In the backtest that version made {{nocalls_cagr}} a year with a Sharpe of {{nocalls_sharpe}} and a {{nocalls_maxdd}} drawdown, which is the fairer guide to what is running today.

## The rules

1. **Every 21 trading days**, list the themes whose shortage is on. Rank them by the 6-month return of their basket and hold the top three, one third each. With fewer than three, the empty thirds stay in T-bills.
2. **Every day**, check the holdings. If a theme's shortage ends, sell it. Its third stays in T-bills until the next re-pick.
3. **If nothing is held** and a shortage turns on, buy it without waiting for the re-pick.
4. **Trade at the next close.** A decision made on one day's closing prices is filled at the closing prices of the next session.
5. **Data counts from the day it is public.** World Bank prices are used from the 5th trading day of the following month, IMF and BLS from the 15th, futures from the 1st, news and calls from the 2nd. If a release is late, the last known signal is kept for up to 10 sessions, and the new figure counts only from the day it arrived.
6. **Costs:** 10 basis points on every purchase and every sale.

There is no stop-loss and no market filter. The research tested both (stops on an earlier version) and neither helped in both halves of the history.

## What the backtest does and does not show

The strategy beat the S&P 500 by a wide margin. Before trusting the size of that margin, consider four things.

- **The baskets were chosen in 2026.** We know today which industries had shortages and which companies survived them. Simply holding all 51 baskets all the time made {{ew_cagr}} a year against {{spy_cagr}} for the S&P 500, so a large part of the outperformance comes from the list, not from the timing. The fairer benchmark is the list itself: Sharpe {{sharpe}} against {{ew_sharpe}}.
- **The shortage filter lowers risk more than it adds return.** Picking the top three of all 51 baskets by momentum, with no shortage test, made {{nofilter_cagr}} a year, but with a {{nofilter_maxdd}} drawdown and a lower Sharpe ({{nofilter_sharpe}}).
- **Start-day luck.** The 21-day clock happens to start on the first session of 2018. Starting it on any of the other 20 days gives between {{off_min}} and {{off_max}} a year, with a median of {{off_med}}. The version shown ranks {{off_rank}} of 21.
- **A few trades make the result.** The ten best trades produced {{top10}} of all gains. Missing one or two of them would change the picture.

The [Backtest](/discretionary-ai/shortageseeker/backtest/index.html) tab has all of these tests, re-run every day.

## Risks

- **Big drawdowns.** Three concentrated baskets of cyclical shares can fall fast. The worst drawdown was {{maxdd}} on this start day and {{off_dd}} on the worst one. The strategy is in a drawdown of {{dd_now}} now.
- **It buys late, and sells late.** A shortage has to show up in monthly data first. Copper, bought in October 2026, lost 25% before the signal ended in December.
- **Technology dependence.** Without chips, memory and other technology themes the backtest makes {{notech_cagr}} a year with a Sharpe of {{notech_sharpe}}.
- **Data dependence.** One of the three sources is already dormant. If another feed stops, its signals end too.
- **Foreign and futures prices.** Some baskets trade in Australia, Canada, Norway, Sweden or Korea, where "the close" is at a different hour. Futures returns use a front-month series that includes jumps when the contract rolls.
- **Simulation detail.** Weights are reset to one third every day at no cost. Letting positions drift instead gives about the same return with more volatility (Sharpe 1.16).

## How to follow it

1. Open **What is on now** in the morning, Warsaw time. If the box at the top lists an order, place it near that day's close.
2. If it lists none, there is nothing to do until the next re-pick, unless a signal ends or, while the strategy is in cash, a new one turns on.
3. Size it for a drawdown of 40–50%.

## The daily refresh

An automated run every morning from Tuesday to Saturday downloads new prices and any new monthly data, checks all signals, re-runs the backtest, and updates these pages.

The backtest can move when old data are revised. The **trading journal** cannot: each day's return, trade and decision is written down once, becomes final two business days later, and is never rewritten. If a later run disagrees, the record stays and the difference is listed under revisions. Entries before 28 December 2026 were rebuilt from the model when the journal was opened and are marked as such.

## The 51 baskets

{{universe}}

Code, data and the full research history: the ShortageSeeking repository (README, versions 1 to 7).
