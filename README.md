# A VIX rule after the paper

[![We Tested the VIX Rule From a Paid Paper. Here's What Survived.](https://img.youtube.com/vi/nGYLKF1YXnY/maxresdefault.jpg)](https://www.youtube.com/watch?v=nGYLKF1YXnY)

**Watch the episode:** [We Tested the VIX Rule From a Paid Paper. Here's What Survived.](https://www.youtube.com/watch?v=nGYLKF1YXnY) (6 min)

**Claim tested:** "our framework generated a 10.8% CAGR net of fees, while being active on only 14% of trading days."
Concretum Research, *A Profitable Strategy for Short-Term Traders: How to use VIX Index for Mean-Reverting SPY Opportunities*,
Substack, 25 Jun 2026 (backtest Jan 2007 to Jun 2026). Linked from [their X post](https://x.com/ConcretumR/status/2070176072931353055) the same day.

The idea is old and simple. When the VIX (the market's "fear gauge", built from S&P 500 option prices) jumps,
stocks have often fallen too far, too fast. Buy SPY at the close, sell into the rebound.
Concretum describe three parts in public: a VIX signal for "volatility bursts", position sizing that adds on
"prolonged weakness", and an exit "designed to capture a potential market rebound". Orders go in as market-on-close.

**The catch:** the actual entry, sizing and exit rules are behind a paywall. Nobody outside can check the 10.8%.

**Why this one:** a named research shop, a dated public claim, and a strategy family with a clean "before and after".
The best-known public version of the same idea, Larry Connors and Cesar Alvarez's *VIX Stretches* rule, was printed in a book
in late 2008. That gives us 19 years before publication and 18 after, on free data.

We ask three things.
Did the published VIX rule keep working after the book came out?
Can anyone get to 10.8% from Concretum's public description?
And what happened in the months since Concretum's article?

## Reproduce

```
make reproduce        # builds .venv (Python 3.12) on first use, downloads the data, then runs (about 35 s)
make docker           # or in Docker (python:3.12-slim), nothing else needed. DOCKER=podman works too
```

The data is not ours to redistribute, so the first run downloads it into `data/`.
`data.sha256` fingerprints the copy behind the numbers below (FRED pulled 19 Nov 2026, to 17 Nov 2026; Ken French CRSP vintage 202609).
FRED requests are pinned to that end date. If a file no longer matches you get a WARNING, and the numbers may move a little.
`make data` downloads again and updates the fingerprint.

## How it works

**Data.** VIX close: Cboe via FRED (`VIXCLS`), 1990 onward.
The "SPY" we trade is the whole US stock market from the Ken French data library (CRSP, value-weighted, dividends included), through 30 Sep 2026.
After that date we extend it with FRED's S&P 500 index (`SP500`, price only) to 17 Nov 2026.
Cash earns the 1-month T-bill (Ken French), then the 3-month T-bill (FRED `DTB3`).
We planned SPY prices from Stooq. On 19 Nov 2026 Stooq's download answered with a JavaScript bot check, so we used open data instead.
We do not use Yahoo.

**Engine** (`engine.py`, our code). A strategy sets a target weight at each close.
Two fills, both reported:
- *at the signal close*, a market-on-close order, the way both strategies are published;
- *one close later*, so no same-day information can leak in.

The second matters here. The VIX closes at 4:15 pm New York time, 15 minutes after stocks.
Filling at the 4:00 pm close with a signal built from the 4:15 pm VIX is a small look-ahead. Real traders read the VIX a few minutes before 4:00.
The truth sits between our two fills.
Golden test: buy-and-hold run through the engine equals compounding the raw returns by hand (checked on every run).

**Costs** (`costs.py`, the house S3 model): 5 bps of the value traded on every buy and every sell (10 bps a round trip), no commission.
Stress test: 20 bps a side. Cost sweep: 0 to 40 bps a side.

**A. The published rule** (`strategies.connors_vix_stretch`), exactly as printed, nothing tuned:
1. SPY closes above its 200-day average;
2. the VIX closes 5% or more above its 10-day average, 3 or more days in a row;
3. buy on the close;
4. sell on the close when SPY's 2-day RSI (Wilder's) closes above 65.

Judged before the book (1990-2008) and after it (2009 to Nov 2026).
Random-timing test: the same number of trades, with the same lengths, started on random days, 2,000 times.
If the VIX timing means anything, the rule should beat most of those random tries.

**B. Our reconstruction of Concretum's public description** (`strategies.vix_burst`). This is our guess, not their system.
- burst signal: VIX more than 10%, 15% or 25% above its 5, 10 or 20-day average;
- sizing: buy one unit, add a unit on every lower close, up to 1, 2 or 3 units;
- exit: the first up close, a close above the 5-day average, or 2-day RSI above 65;
- total size 1x or 2x (leverage).

That is 3 x 3 x 3 x 3 x 2 = **162 settings**, every one counted and saved in `results/trials_part_b.csv`.
The setting with the best Sharpe on 2007-2018 is frozen, then run on 2019 to the article date and after it.
Deflated Sharpe (Bailey & Lopez de Prado 2014) for picking the best of 162.

**C. The pre-set rules**, written in `study.py` before the first run and printed with the results:
- Concretum's own number: CAN'T REPRODUCE, decided before any run, because the rules are not public.
- Part A, after the book, 5 bps a side: HOLDS UP if the average trade beats T-bills with t >= 2, beats random timing (p < 0.05),
  and is still positive filled one close later. DOESN'T if t < 1 or p > 0.20. PARTLY otherwise.
- Part B: HOLDS UP if the frozen pick's test Sharpe beats 0 and the market, and its Deflated Sharpe is at least 0.95.
  DOESN'T if its test Sharpe is 0 or below. PARTLY otherwise.
- The months after Concretum's article (26 Jun to 17 Nov 2026, 101 trading days) are reported for both. They are never used to choose anything.

Files: `study.py` (parts A-C, every number), `strategies.py`, `engine.py`, `costs.py`, `data.py`, `charts.py`, `results/`.

## Results

**A. VIX Stretches, the published rule** (5 bps a side unless noted; "avg trade" is the return above T-bills per trade)

| Period | | CAGR | Sharpe | Max drawdown | Days in market | Trades | Avg trade | t-stat |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Before the book, 1990-2008** | rule | 6.1% | **0.49** | -8% | 7% | 100 | **0.44%** | **3.7** |
| | rule, one close later | 5.9% | 0.49 | -7% | 7% | 100 | 0.41% | 2.8 |
| | market, bought and held | 7.3% | 0.27 | -51% | 100% | | | |
| **After the book, 2009-Nov 2026** | rule | 2.9% | **0.21** | -33% | 9% | 130 | **0.28%** | **1.2** |
| | rule, one close later | 1.8% | 0.08 | -32% | 9% | 130 | 0.13% | 0.6 |
| | market, bought and held | 14.6% | 0.76 | -34% | 100% | | | |
| Last 10 years, Nov 2016-Nov 2026 | rule | 2.6% | 0.06 | -33% | 10% | 79 | 0.11% | 0.3 |
| | rule, one close later | 1.3% | -0.07 | -32% | 10% | 79 | -0.06% | -0.2 |
| Concretum's window, Jan 2007-Jun 2026 | rule | 2.7% | 0.17 | -33% | 9% | 133 | 0.25% | 1.1 |
| | market, bought and held | 11.2% | 0.55 | -55% | 100% | | | |

- **Random timing:** before the book the rule's trades beat 99% of random tries (p = 0.013).
  After the book, 82% (p = 0.18). In the last 10 years, half (p = 0.51): no better than a coin.
- **The average trade shrank by about a third** after the book (0.49% to 0.33% before costs), and the t-stat fell from 3.7 to 1.2.
- **One bad trade:** bought 4 Mar 2020 on the first leg of the Covid crash, sold 24 Mar 2020: -22%.
  That single trade is most of the -33% drawdown, in a rule that is in the market 9% of the time.
- **Costs:** after the book the rule makes 3.6% a year before costs, 2.9% at 5 bps a side, about T-bills (1.4%) at 15 bps, and loses money at 30 bps.
  It trades about 7 round trips a year, so 5 bps a side costs about 0.7 points a year.
- Pre-set rule after the book: t = 1.2, random timing p = 0.18. **PARTLY.**

**B. Our best guess at Concretum's rules** (162 settings, 5 bps a side)

| | CAGR | Sharpe | Max drawdown | Days in market | Trades |
|---|---:|---:|---:|---:|---:|
| Chosen on 2007-2018 | 10.1% | 0.53 | -36% | 13% | 226 |
| Market, 2007-2018 | 7.4% | 0.42 | -55% | | |
| **Test, 2019 to 25 Jun 2026** | **9.1%** | **0.39** | -34% | 12% | 133 |
| Test, filled one close later | **-7.7%** | -0.37 | | | |
| **Market, test years** | **17.2%** | **0.75** | | | |

- The pick: VIX 10% over its 10-day average, one unit, sell on the first up close, **2x leverage**. The best Sharpe on the design years happened to use leverage.
- **None of the 162 settings reached 10.8% a year** over Concretum's window (Jan 2007-Jun 2026), after costs.
  Best with 2x leverage: 9.8%. Best without leverage: 6.5%. Whatever gets their number is in the part we cannot see.
- All 162 made money in the test years. None beat the market's Sharpe there.
- Deflated Sharpe of the pick on 2007-2018, as the best of 162: **0.85** (needs 0.95). It does not clear the luck bar.
- **One close late, the pick goes from +9.1% a year to -7.7%.** Its trades last under two days on average. Most of the gain comes in the first day after the signal close,
  so the fill time is the whole strategy.
- Pre-set rule: test Sharpe above 0 but below the market's, Deflated Sharpe 0.85. **PARTLY.**

**After Concretum's article, 26 Jun to 17 Nov 2026** (101 trading days, reported, not judged)

| | Trades | Return over the window | Market over the window |
|---|---:|---:|---:|
| VIX Stretches, at the close | 4 | +5.3% (all 4 won) | -0.4% |
| VIX Stretches, one close later | 4 | -5.2% (all 4 lost) | |
| Our best guess, at the close | 7 | +8.7% | |
| Our best guess, one close later | 7 | +13.5% | |

So far the idea has worked since the article, while the market went nowhere.
That is 4 to 7 trades, and the one-close-later column flips sign for one rule and not the other. It is too short to call either way.
We will re-run at 12 months (June 2027).

Charts: `vix_rule_example.png` (the rule, live, Jun-Nov 2026), `equity_vix_stretches.png`, `edge_before_after.png`, `random_timing.png`,
`cost_sweep.png`, `drawdown_vix_stretches.png`, `grid_vs_claim.png`, `one_close_late.png`, `equity_reconstruction.png`.
Every trade of the published rule: `results/trades_vix_stretches.csv`.

## Verdict

**Concretum's 10.8%: CAN'T REPRODUCE.** The rules are paywalled, so the number cannot be checked by anyone outside.
That is not an accusation: the result may be right. It is a statement about what a reader can verify.
From their public description we tried 162 versions and none got there, with or without leverage.

**The public VIX rule it builds on: PARTLY.** Before Connors and Alvarez printed it in 2008, buying the VIX spike was a real edge
(t = 3.7, better than 99% of random timing, about a sixth of the market's drawdown).
After the book the edge per trade fell by about a third and stopped being distinguishable from luck (t = 1.2).
In the last 10 years it is gone: the trades did no better than random days.
It still made money most years, with small drawdowns except March 2020, but the market bought and held made five times as much.

**Our take:** a VIX dip-buy is real but small, it lives in the minutes around the close, and the public version got crowded after it was printed.
A 10.8% version may exist. You cannot check it from the outside.

What would change it: Concretum publishing the rules (or the Python code their article says is coming), which we would run through this repo unchanged.
Also a year or more of live trades after 25 Jun 2026, and intraday data to fill at 3:50 pm instead of bracketing it with two daily fills.

## Data and limits

- The traded series is the whole US market (CRSP), not SPY itself. SPY tracks the S&P 500, which is about 80% of it. No fund fee is deducted.
  The last 7 weeks (1 Oct-17 Nov 2026) come from the S&P 500 price index, which leaves out dividends (about 0.15 points over those weeks).
- Fills are at daily closes. A market-on-close order fills at the closing auction price, which our "at the close" fill matches.
  The VIX close (4:15 pm) is 15 minutes after that, so "at the close" flatters both rules a little, and "one close later" undercounts them.
- RSI is Wilder's, as Connors uses. The 10-day and 200-day averages include the signal day.
  Where the book's wording is ambiguous ("closes above 65"), we used the plain reading.
- Weights stay fixed during a trade. The small daily rebalancing that implies is not charged.
- Sharpe ratios use returns above T-bills. Annual figures assume 252 trading days.
- Trials we ran: Part A, 1 rule (2 fills x 3 cost levels and an 8-step cost sweep, all reported, none chosen).
  Part B, 162 settings, chosen on 2007-2018 Sharpe only. We changed no rule after seeing results. We added the "Concretum's window" row to Part A
  after the first run, to compare like with like.

## Prior work (this is not our discovery)

- Larry Connors and Cesar Alvarez, *Short Term Trading Strategies That Work*, TradingMarkets, 2008 (2nd edition Wiley, 2012). The VIX Stretches rule.
- Concretum Research, *A Profitable Strategy for Short-Term Traders*, 25 Jun 2026. The claim. Rules paywalled.
- Zarattini, Aziz and Mele, *The Volatility Edge: A Dual Approach for VIX ETNs Trading*, 2025. Concretum's public VIX research, a different strategy (VIX ETNs).
- McLean and Pontiff (2016), *Does Academic Research Destroy Stock Return Predictability?*, Journal of Finance 71(1), 5-32. Published edges shrink.
- Bailey and Lopez de Prado (2014), *The Deflated Sharpe Ratio*, Journal of Portfolio Management 40(5), 94-107.

## Licences

- Our code (`*.py`, `Makefile`, `Dockerfile`): MIT, see `LICENSE`. Third-party notes: `NOTICE`.
- Data: Cboe VIX, S&P 500 and T-bill series via FRED (Federal Reserve Bank of St. Louis); Kenneth R. French Data Library
  (Copyright Eugene F. Fama and Kenneth R. French, built from CRSP). None of it is included here; `make reproduce` downloads it.
- Engine: our own (`engine.py`). Also numpy, pandas, scipy (BSD), matplotlib (PSF-style). No GPL or AGPL code is used.
- Fonts: Inter (SIL Open Font License 1.1, `fonts/OFL-Inter.txt`). Anton is used for chart titles only if installed locally.

Education, not advice.
