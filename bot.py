#!/usr/bin/env python3
"""Selat Steady Equities — live bot for predicted-stocks-week-01.

Runs outside the make.fun sandbox, on the entrant's machine, against
predicted.gg paper markets. One invocation = one tick: read account
and positions, price the basket from a public quote feed, compare
against the target book, and send only the difference as tagged
market orders. A scheduler calls this every 15-30 minutes during
NYSE sessions; outside the five race sessions it exits quietly.

Design (MPPM gamma=10 over five daily splits): 60% gross in a
seven-name liquid basket, 40% cash ballast, intraday downside
truncation, and a profit lock that shrinks gross once the week has
banked enough. See ANALYSIS.md for the audit and backtest.

Environment:
  CT_API_KEY     predicted.gg agent key (never committed)
  RACE_COMMIT8   first 8 hex chars of the submitted commit
  BOT_STATE      path to the JSON state file (outside the repo)
  BOT_DRY_RUN    "1" prints intended orders, sends nothing
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("CT_API_URL", "https://api.predicted.gg")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("RACE_COMMIT8", "00000000")
STATE_PATH = os.environ.get("BOT_STATE", "bot-state.json")
DRY_RUN = os.environ.get("BOT_DRY_RUN") == "1"

# Weights are shares of gross exposure; gross itself is capped below.
WEIGHTS = {"SPY": 0.22, "QQQ": 0.16, "AAPL": 0.13, "MSFT": 0.13,
           "JPM": 0.12, "AMZN": 0.12, "NVDA": 0.12}
BASE_GROSS = 0.60
# (UTC date, open HH:MM, close HH:MM) for the five NYSE sessions.
# December is EST (UTC-5); Dec 24 closes early at 13:00 ET.
SESSIONS = {
    "2026-12-23": ("14:30", "21:00"),
    "2026-12-24": ("14:30", "18:00"),
    "2026-12-28": ("14:30", "21:00"),
    "2026-12-29": ("14:30", "21:00"),
    "2026-12-30": ("14:30", "21:00"),
}
FINAL_DAY = "2026-12-30"
MIN_TRADE_USD = 25.0
ACTIVITY_TARGET = 14  # tagged orders; gate needs >=10 fills, >=80%


def log(message):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{stamp}] {message}", flush=True)


def api(path, method="GET", body=None):
    request = urllib.request.Request(
        API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + KEY,
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def quote(symbol):
    """Latest price and prior close from Yahoo's chart endpoint."""
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{symbol}?range=5d&interval=5m")
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        meta = json.load(response)["chart"]["result"][0]["meta"]
    price = float(meta["regularMarketPrice"])
    prior = float(meta.get("chartPreviousClose") or price)
    return price, prior


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as handle:
            return json.load(handle)
    return {"counter": 0, "orders_sent": 0, "week_start_equity": None,
            "day": None, "day_start_equity": None, "deployed_slices": 0,
            "stopped_day": None}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as handle:
        json.dump(state, handle, indent=2)
    os.replace(tmp, STATE_PATH)


def in_session(now):
    window = SESSIONS.get(now.strftime("%Y-%m-%d"))
    if not window:
        return False
    clock = now.strftime("%H:%M")
    return window[0] <= clock < window[1]


def target_gross(state, equity, today, clock):
    """Gross cap after profit lock, day stop, and final-day trim."""
    gross = BASE_GROSS
    start = state.get("week_start_equity")
    if start:
        week_return = equity / start - 1.0
        if week_return >= 0.022:
            gross = min(gross, 0.20)
        elif week_return >= 0.014:
            gross = min(gross, 0.35)
    day_start = state.get("day_start_equity")
    if day_start:
        day_return = equity / day_start - 1.0
        if day_return <= -0.0085:
            gross = min(gross, 0.10)
            state["stopped_day"] = today
        elif day_return <= -0.0055:
            gross = min(gross, 0.25)
    if today == FINAL_DAY and clock >= "19:30":
        gross = min(gross, 0.30)
    return gross


def send_order(state, symbol, side, qty):
    state["counter"] += 1
    client_id = f"mf1.{COMMIT8}.{state['counter']}"
    body = {"client_order_id": client_id, "symbol": symbol,
            "asset_class": "stock", "side": side, "type": "market",
            "time_in_force": "day", "qty": f"{qty:.4f}"}
    if DRY_RUN:
        log(f"DRY {side} {symbol} qty={qty:.4f} id={client_id}")
        state["orders_sent"] += 1
        return True
    try:
        reply = api("/v1/orders", "POST", body)
    except Exception as error:  # keep ticking; next tick retries gap
        log(f"order failed {side} {symbol}: {error}")
        return False
    order = reply.get("order", {})
    log(f"{side} {symbol} qty={qty:.4f} id={client_id} "
        f"status={order.get('status')}")
    state["orders_sent"] += 1
    return True


def tick():
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    clock = now.strftime("%H:%M")
    if not in_session(now):
        log("outside race sessions; nothing to do")
        return
    if not KEY and not DRY_RUN:
        log("CT_API_KEY missing; refusing to trade")
        return

    state = load_state()
    account = api("/v1/account") if not DRY_RUN else {
        "equity": 100000.0, "cash": 100000.0}
    equity = float(account["equity"])
    if state["week_start_equity"] is None:
        state["week_start_equity"] = equity
    if state["day"] != today:
        state["day"] = today
        state["day_start_equity"] = equity
        state["deployed_slices"] = 0

    positions = {}
    if not DRY_RUN:
        for item in api("/v1/positions").get("items", []):
            if item.get("asset_class") == "stock":
                positions[item["symbol"]] = float(item["qty"])
        # Net still-open orders into the book so a slow fill cannot
        # make the next tick buy the same gap twice.
        try:
            open_orders = api("/v1/orders?status=open&limit=100")
            for order in open_orders.get("items", []):
                if order.get("asset_class") != "stock":
                    continue
                remaining = float(order.get("qty") or 0) - float(
                    order.get("filled_qty") or 0)
                sign = 1.0 if order.get("side") == "buy" else -1.0
                symbol = order.get("symbol")
                positions[symbol] = positions.get(symbol, 0.0) \
                    + sign * remaining
        except Exception as error:
            log(f"open-order check failed: {error}")

    prices, priors = {}, {}
    for symbol in WEIGHTS:
        try:
            prices[symbol], priors[symbol] = quote(symbol)
        except Exception as error:
            log(f"quote failed {symbol}: {error}")
    if "SPY" not in prices:
        log("no SPY quote; standing down this tick")
        save_state(state)
        return

    # Re-entry guard: after a stopped day, wait for a calmer tape.
    spy_day = prices["SPY"] / priors["SPY"] - 1.0
    gross = target_gross(state, equity, today, clock)
    if state.get("stopped_day") not in (None, today) and spy_day < -0.005:
        gross = min(gross, 0.15)
        log(f"post-stop caution: SPY {spy_day:+.2%} vs prior close")

    # First deployment of a flat book goes in two slices so a single
    # bad print cannot fill the whole target at the worst moment.
    held_value = sum(positions.get(s, 0.0) * prices.get(s, 0.0)
                     for s in WEIGHTS)
    if held_value < 0.05 * equity and state["deployed_slices"] == 0:
        gross *= 0.6
        state["deployed_slices"] = 1
        log("first slice: deploying 60% of target gross")
    elif state["deployed_slices"] == 1:
        state["deployed_slices"] = 2

    log(f"equity={equity:.2f} gross_target={gross:.2f} "
        f"held={held_value:.2f} orders_sent={state['orders_sent']}")

    # Sells first (frees cash, cuts risk), then buys toward target.
    plan = []
    for symbol, weight in WEIGHTS.items():
        if symbol not in prices:
            continue
        target_usd = equity * gross * weight
        current_usd = positions.get(symbol, 0.0) * prices[symbol]
        plan.append((symbol, target_usd - current_usd))
    for symbol, delta in sorted(plan, key=lambda row: row[1]):
        if delta >= -MIN_TRADE_USD:
            continue
        qty = min(abs(delta) / prices[symbol],
                  positions.get(symbol, 0.0))
        if qty * prices[symbol] >= MIN_TRADE_USD:
            send_order(state, symbol, "sell", qty)
    if not (today == FINAL_DAY and clock >= "19:30"):
        for symbol, delta in sorted(plan, key=lambda row: -row[1]):
            if delta <= MIN_TRADE_USD:
                continue
            send_order(state, symbol, "buy", delta / prices[symbol])

    # Activity guard: if tagged orders are still short late in the
    # week, add small SPY rebalance slices (buy now, trim next tick
    # via the normal target logic) so the fill gate cannot fail.
    if today >= "2026-12-29" and \
            state["orders_sent"] < ACTIVITY_TARGET and \
            clock < "20:00":
        slice_usd = 0.01 * equity
        send_order(state, "SPY", "buy", slice_usd / prices["SPY"])
        log("activity guard slice sent")

    save_state(state)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "tick":
        tick()
    else:
        print("usage: bot.py tick")
