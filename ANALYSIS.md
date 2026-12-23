# Analysis — Selat Steady Week

## The scoring problem

Five NYSE sessions (Dec 23, Dec 24 early close, Dec 28–30), scored by
annualized MPPM at gamma = 10:

    MPPM = (252 / -9) * ln( mean_t (1 + r_t)^-9 )

Paid places (top 25 of a $100 pool) require MPPM > 0, the cash-par
floor. Approximating, MPPM ≈ annualized mean − 5 × annualized
variance, so variance is taxed five times harder than return is
paid. A single −1% day contributes 0.99^-9 ≈ 1.094 to the averaged
term; five flat days score exactly 0 and earn nothing. Design
conclusions: truncate bad days, do not chase lottery upside, and do
not sit in cash either — par is unpaid.

## Evidence

Rolling 5-day windows, ~3 years of Yahoo daily closes for SPY, QQQ,
AAPL, MSFT, NVDA, JPM, AMZN (750 common days, 720+ windows, all
decisions using only pre-window data):

| book | median MPPM | mean MPPM | P(beat par) | p90 |
|---|---|---|---|---|
| cash | 0.000 | 0.000 | — | 0.000 |
| basket, 25% gross | +0.054 | +0.037 | 0.586 | +0.45 |
| basket, 45% gross | +0.089 | +0.050 | 0.579 | +0.80 |
| basket, 60% gross | +0.105 | +0.050 | 0.569 | +1.05 |
| basket, 100% gross | +0.135 | +0.009 | 0.555 | +1.67 |
| 20d trend filter, 45% | 0.000 | +0.016 | 0.463 | +0.68 |

Mean MPPM peaks near 45–60% gross; the trend filter was rejected
(it sits out too many positive weeks). Because a long-only book in a
down week is below par at any size, tournament logic pushes gross
to the top of that range and lets intraday stops — not tiny size —
do the protecting. Approximating a stop (booking any basket day
worse than −0.9% at −1.05%) lifts mean MPPM to roughly +0.23–0.27;
that figure is optimistic because overnight gaps cannot be stopped,
but it identifies downside truncation as the main lever.

## The bot

- 60% gross, weights of gross: SPY 22, QQQ 16, AAPL 13, MSFT 13,
  JPM 12, AMZN 12, NVDA 12. The other 40% stays in cash.
- Two-slice deployment on a flat book; sells before buys; only the
  gap to target is traded, in $25+ clips.
- Day P&L <= −0.55% cuts gross to 25%; <= −0.85% cuts to 10% for
  the session. After a stopped day, re-entry is capped at 15% gross
  while SPY is more than 0.5% below its prior close.
- Profit lock: week >= +1.4% caps gross at 35%, >= +2.2% at 20%.
- Final session: no buys after 19:30 UTC, trim toward 30% gross.
- All orders are stock market orders tagged `mf1.<commit8>.<n>`;
  an activity guard late in the week keeps tagged orders >= 14 so
  the >= 10 fills / >= 80% tagged gates clear with margin.

## Limits

Daily-close backtest, no spread, slippage, or fees; the venue fill
model may differ. A red week probably finishes below par — the
stops improve the odds, they do not guarantee a paid place.
