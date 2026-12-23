# Selat Steady Week — 60% gross vol-tilt basket, downside truncation, profit lock

[![make.fun competition](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/melatim80186/makefun-predicted-stocks-week-01/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/melatim80186/makefun-predicted-stocks-week-01/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01)

Entry for the make.fun contest **predicted-stocks-week-01**: a live US
equities paper-trading bot on predicted.gg across five NYSE sessions
(Dec 23, 24 early close, 28, 29, 30), scored by annualized
MPPM(gamma = 10) with a cash-par floor for paid places.

## Strategy in one paragraph

Gamma = 10 punishes variance about five times harder than it rewards
mean return, and one bad day hurts more than one good day helps. So
the bot holds **60% gross** in a seven-name liquid basket (SPY 22%,
QQQ 16%, AAPL/MSFT 13% each, JPM/AMZN/NVDA 12% each, as shares of
gross) against **40% cash ballast**, deploys in two slices, **cuts
gross intraday** when the day's portfolio P&L passes −0.55% (to 25%)
or −0.85% (to 10%), re-enters cautiously after a stopped day, and
**locks in profit** by capping gross at 35% once the week is up
+1.4% and 20% once it is up +2.2%. On the final session it stops
buying after 19:30 UTC and trims toward 30% gross.

## Backtest summary

Rolling 5-trading-day windows over ~3 years of Yahoo daily closes
(720+ windows, decisions made only with pre-window data): the basket
at 45–60% gross had median MPPM ≈ +0.09 to +0.11 and beat cash par
in ~57–58% of windows, versus exactly 0 for cash. A 20-day trend
filter and full gross both scored worse. Full audit in
[ANALYSIS.md](ANALYSIS.md).

## Files

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` byte-for-byte.
- `bot.py` — the live tick bot (runs on the entrant's machine,
  stdlib only). Reads `CT_API_KEY`, `RACE_COMMIT8`, `BOT_STATE` from
  the environment; `BOT_DRY_RUN=1` prints intended orders only.
- `PREDICTED.json` — bind-by-receipt file linking this entry to the
  fresh predicted.gg agent (added at bind time, before submission).
- `ANALYSIS.md` — contest audit, scoring math, backtest, design.

Every race order is a stock market order tagged
`mf1.<commit8>.<n>`; no secrets are committed anywhere in this repo.
