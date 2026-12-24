#!/usr/bin/env python3
"""Selat Leveraged Momentum — predicted-stocks-week-01, v2.

Tournament logic: after day one the paid-25 bar (MPPM gamma=10
~5.2 and rising) sat far above what a 60%-gross basket can reach,
so this version runs the recipe the top of the board proved:
leveraged-ETF momentum at 175% notional (~490% effective gross)
with a hard intraday downside stop doing the protecting instead
of small size. MPPM gamma=10 punishes variance, so the stop caps
a bad split near -3% while upside stays uncapped until the week
is banked (+12% cumulative trims to 60% notional, +16% to 30%).

Targets (% of equity): TQQQ 85, SOXL 55, NVDL 35.
Rules per tick (every ~20 min inside NYSE sessions):
  - day P&L <= -3.0%  -> cut to 20% notional for the session
  - day P&L <= -1.8%  -> halve target notional
  - cumulative week >= +12% -> 60% notional; >= +16% -> 30%
  - Dec 24 last hour (long Christmas gap): trim to 130% notional
  - Dec 30 last hour: if week >= +8%, trim to 50% notional
  - rebalance only outside a 6%-of-equity band per symbol
Every race order is a market stock order tagged
mf1.<commit8>.<n> with a persistent counter. State lives outside
the repo (BOT_STATE); the API key comes from the environment.
DRY_RUN=1 prints intended orders and sends nothing.
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

API = "https://api.predicted.gg"
TARGETS = {"TQQQ": 0.85, "SOXL": 0.55, "NVDL": 0.35}
SESSIONS = {
    "2026-12-24": ("14:30", "18:00"),   # early close, Christmas Eve
    "2026-12-28": ("14:30", "21:00"),
    "2026-12-29": ("14:30", "21:00"),
    "2026-12-30": ("14:30", "21:00"),
}
BAND = 0.06          # rebalance band, fraction of equity
STOP_DAY = -0.030    # hard intraday stop
SOFT_DAY = -0.018    # halve exposure
WEEK_START = 100000.0


def log(msg):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{stamp}] {msg}", flush=True)


def http_json(url, key=None, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data)
    req.add_header("Accept-Encoding", "identity")
    if key:
        req.add_header("Authorization", "Bearer " + key)
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def yahoo_price(symbol):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{symbol}?range=1d&interval=5m")
    try:
        doc = http_json(url)
        meta = doc["chart"]["result"][0]["meta"]
        price = meta.get("regularMarketPrice")
        return float(price) if price else None
    except Exception as err:
        log(f"price fetch failed {symbol}: {err}")
        return None


class Desk:
    def __init__(self):
        self.key = os.environ["CT_API_KEY"]
        self.commit8 = os.environ["RACE_COMMIT8"]
        self.state_path = os.environ.get("BOT_STATE", "bot-state.json")
        self.dry = os.environ.get("DRY_RUN") == "1"
        self.state = self._load_state()

    def _load_state(self):
        try:
            with open(self.state_path) as fh:
                return json.load(fh)
        except Exception:
            return {"counter": 0, "day": None, "day_start_equity": None,
                    "prev_close_equity": None, "stopped_day": None,
                    "orders_sent": 0}

    def save_state(self):
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(self.state, fh, indent=2)
        os.replace(tmp, self.state_path)

    def account(self):
        doc = http_json(API + "/v1/account", key=self.key)
        return float(doc["equity"]), float(doc["cash"])

    def positions(self):
        doc = http_json(API + "/v1/positions", key=self.key)
        held = {}
        for row in doc.get("items", []):
            qty = float(row["qty"])
            if qty:
                held[row["symbol"]] = {
                    "qty": qty,
                    "mark": float(row["mark_price"]),
                    "value": float(row["market_value"]),
                }
        return held

    def order(self, side, symbol, qty):
        self.state["counter"] += 1
        tag = f"mf1.{self.commit8}.{self.state['counter']}"
        if self.dry:
            log(f"DRY {side} {symbol} qty={qty:.4f} id={tag}")
            return True
        payload = {
            "symbol": symbol,
            "side": side,
            "qty": f"{qty:.4f}",
            "type": "market",
            "asset_class": "stock",
            "time_in_force": "day",
            "client_order_id": tag,
        }
        try:
            doc = http_json(API + "/v1/orders", key=self.key,
                            payload=payload)
            status = doc.get("status", "?")
            log(f"{side} {symbol} qty={qty:.4f} id={tag} status={status}")
            if status in ("accepted", "filled", "new", "open"):
                self.state["orders_sent"] += 1
                return True
            return False
        except Exception as err:
            # Never retry a POST: a disconnect may still have landed.
            log(f"order failed {side} {symbol}: {err}")
            return False


def session_now(now):
    day = now.strftime("%Y-%m-%d")
    window = SESSIONS.get(day)
    if not window:
        return None
    hhmm = now.strftime("%H:%M")
    if window[0] <= hhmm < window[1]:
        return day, window
    return None


def target_scale(day, hhmm, day_pnl, week_pnl, stopped):
    """Fraction of the 175% notional target to hold right now."""
    if stopped:
        return 0.20 / 1.75
    scale = 1.0
    if day_pnl <= SOFT_DAY:
        scale = min(scale, 0.5)
    if week_pnl >= 0.16:
        scale = min(scale, 0.30 / 1.75)
    elif week_pnl >= 0.12:
        scale = min(scale, 0.60 / 1.75)
    if day == "2026-12-24" and hhmm >= "17:00":
        scale = min(scale, 1.30 / 1.75)   # Christmas gap trim
    if day == "2026-12-30" and hhmm >= "20:00" and week_pnl >= 0.08:
        scale = min(scale, 0.50 / 1.75)   # bank a good week
    return scale


def tick():
    now = datetime.now(timezone.utc)
    found = session_now(now)
    if not found:
        if os.environ.get("DRY_RUN") == "1" and \
                os.environ.get("FORCE_SESSION") == "1":
            found = (now.strftime("%Y-%m-%d"), ("14:30", "21:00"))
        else:
            log("outside race sessions; nothing to do")
            return
    day, _window = found
    hhmm = now.strftime("%H:%M")
    desk = Desk()
    equity, cash = desk.account()
    held = desk.positions()
    st = desk.state
    if st["day"] != day:
        st["day"] = day
        st["day_start_equity"] = st.get("prev_close_equity") or equity
        if st["stopped_day"] != day:
            st["stopped_day"] = None
    day_pnl = equity / st["day_start_equity"] - 1
    week_pnl = equity / WEEK_START - 1
    if day_pnl <= STOP_DAY and st["stopped_day"] != day:
        st["stopped_day"] = day
        log(f"HARD STOP day_pnl={day_pnl:+.3%} -> cut to 20% notional")
    stopped = st["stopped_day"] == day
    scale = target_scale(day, hhmm, day_pnl, week_pnl, stopped)
    log(f"equity={equity:.2f} cash={cash:.2f} day={day_pnl:+.3%} "
        f"week={week_pnl:+.3%} scale={scale:.3f} "
        f"notional_target={1.75 * scale:.1%}")
    prices = {}
    for symbol in set(TARGETS) | set(held):
        if symbol in held:
            prices[symbol] = held[symbol]["mark"]
        else:
            prices[symbol] = yahoo_price(symbol)
    # Sells first: exit anything not in the leveraged roster and
    # trim overweight names, freeing margin before buys.
    sells, buys = [], []
    for symbol, pos in held.items():
        want = TARGETS.get(symbol, 0.0) * scale * equity
        diff = pos["value"] - want
        if diff > BAND * equity or (symbol not in TARGETS and diff > 50):
            sells.append((symbol, min(pos["qty"],
                                      diff / pos["mark"])))
    dead = st.get("dead_symbols", [])
    weights = dict(TARGETS)
    for symbol in dead:
        weights["TQQQ"] += weights.pop(symbol, 0.0)
    for symbol, weight in weights.items():
        want = weight * scale * equity
        have = held.get(symbol, {}).get("value", 0.0)
        diff = want - have
        if diff > BAND * equity and prices.get(symbol):
            buys.append((symbol, diff / prices[symbol]))
    for symbol, qty in sells:
        if qty > 0:
            desk.order("sell", symbol, qty)
            time.sleep(1)
    for symbol, qty in buys:
        # Ladder big clips into two slices to soften one print.
        clips = [qty / 2, qty / 2] if qty * prices[symbol] > 30000 \
            else [qty]
        for clip in clips:
            if not desk.order("buy", symbol, clip):
                fails = st.setdefault("buy_fails", {})
                fails[symbol] = fails.get(symbol, 0) + 1
                if fails[symbol] >= 2 and \
                        symbol not in st.setdefault("dead_symbols", []):
                    st["dead_symbols"].append(symbol)
                    log(f"{symbol} buy failed twice; dropping symbol")
            time.sleep(1)
    st["prev_close_equity"] = equity
    desk.save_state()
    log(f"tick done orders_sent={st['orders_sent']} "
        f"counter={st['counter']}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "tick":
        tick()
    else:
        print("usage: bot.py tick")
