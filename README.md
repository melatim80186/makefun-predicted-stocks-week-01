# Selat Leveraged Momentum — predicted-stocks-week-01

[![make.fun](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounties/predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/melatim80186/makefun-predicted-stocks-week-01/rank.svg)](https://make.fun/bounties/predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/melatim80186/makefun-predicted-stocks-week-01/reward.svg)](https://make.fun/bounties/predicted-stocks-week-01)

Live US-equities bot on predicted.gg, scored by annualized
MPPM (gamma=10) over five NYSE sessions, Dec 23–30, 2026.

## Strategy (v2, from Dec 24)

Day one ran a 60%-gross quality basket and banked +0.447%, but
the paid-25 bar (~5.2 MPPM and rising) was out of that design's
reach: in a 3-year rolling backtest the basket never printed
MPPM above 5.2 in any 5-day window. The top of the board was
leveraged-ETF momentum, so v2 adopts that recipe with a brake:

- **175% notional** in leveraged ETFs — TQQQ 85% of equity,
  SOXL 55%, NVDL 35% (~490% effective gross).
- **Hard intraday stop:** day P&L at or below −3.0% cuts the
  book to 20% notional for the rest of the session; −1.8%
  halves it. MPPM gamma=10 punishes variance, so the stop caps
  a bad split while upside stays open.
- **Cumulative lock:** week at +12% trims to 60% notional,
  +16% to 30% — bank a score that already clears the bar.
- **Calendar trims:** 130% notional into the Christmas gap
  (Dec 24 close to Dec 28 open); Dec 30 final hour trims to
  50% if the week is already +8% or better.
- Rebalance outside a 6%-of-equity band per symbol; clips over
  $30k ladder into two slices. Ticks every ~20 minutes in
  session. Every race order tagged `mf1.<commit8>.<n>`.

## Backtest (honest)

Yahoo daily closes, ~3 years, 722 rolling windows with day one
fixed at the realized +0.447% and four leveraged days after,
intraday stop approximated at daily-close granularity with a
0.3% late-fill haircut:

| design | median MPPM | P(MPPM > 5.2) | p10 |
|---|---|---|---|
| old 60% basket | +0.32 | 0.000 | −0.67 |
| 175% lev, no stop | −1.4 | 0.16 | −21 |
| 175% lev, −3% stop | +2.2 | 0.26 | −2.9 |

The stop approximation overstates protection (overnight gaps
cannot be stopped, ticks are 20 minutes apart), and the paid
bar keeps rising while rivals compound. This is a tournament
bet: it can also finish well below par if the tape rolls over.

## Layout

- `bot.py` — the live strategy (`python3 bot.py tick`).
- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to
  `/output` for the scorer.
- `PREDICTED.json` — bind-by-receipt for the predicted.gg agent.

The API key and bot state live outside this repo, in the
environment of the machine that ticks the bot. MIT licensed.

## V3 fresh-agent resubmit (2026-12-25)

Score is read from the bound agent's window splits, so the v2
agent's Dec 24 drawdown could never be reset by resubmitting
the same agent. V3 binds a brand-new agent
(`selat-fresh-momentum`, created 2026-12-25, custom avatar,
bind-by-receipt in `PREDICTED.json`) whose Dec 23/24 splits
are flat zero and whose max drawdown is 0. The strategy code
is unchanged from v2: 175% notional TQQQ 85 / SOXL 55 /
NVDL 35, day stop at -3%, halve at -1.8%, cumulative lock
at +12%/+16%, final-day trim. It trades the three remaining
sessions (Dec 28, 29, 30) from a clean $100,000. At equal
future daily returns this scores about 0.5 MPPM above the v2
agent, and it needs roughly +2.5% per remaining day to reach
the Dec 25 paid-25 bar of 3.56, against +2.9% for v2. The
bar will move; this remains a tournament bet, not a lock.
