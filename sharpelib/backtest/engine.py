"""Each timestamp: holding cost, open (gaps, time exit, pending orders), intrabar stop/target, close (strategy).

Prices are mid. Stop and target trigger on the closing side of the spread.
An asset without a bar at a timestamp keeps its pending order and is valued at its last close.
"""
from dataclasses import dataclass
from typing import NamedTuple

import pandas as pd

from .account import Account
from .instrument import Instrument
from .position import COST_NAMES, TRADE_COLUMNS, Position
from .strategy import Context

PRICE_COLUMNS = ["open", "high", "low", "close"]


@dataclass
class Result:
    bars: pd.DataFrame        # equity, returns, costs
    positions: pd.DataFrame   # quantity of each asset
    trades: pd.DataFrame


class Bar(NamedTuple):
    number: int
    time: pd.Timestamp
    open: float
    high: float
    low: float
    close: float
    half_spread: float


def _check_data(data, instruments):
    if set(instruments) - set(data):
        raise KeyError(f"Instruments without data: {set(instruments) - set(data)}")
    for df in data.values():
        if not (df.index.is_monotonic_increasing and df.index.is_unique):
            raise ValueError("The index must be sorted and without duplicates")
        if df[df.columns.intersection(PRICE_COLUMNS + ["spread"])].isna().any().any():
            raise ValueError("Prices and spread must not contain missing values")


def _read_bars(df, instrument):
    """{time: Bar}"""
    spreads = df["spread"].to_numpy() if "spread" in df else [None] * len(df)
    columns = [df[name].to_numpy() for name in PRICE_COLUMNS]
    rows = enumerate(zip(df.index, *columns, spreads))
    return {time: Bar(number, time, open_, high, low, close, instrument.half_spread(open_, spread))
            for number, (time, open_, high, low, close, spread) in rows}


def run_backtest(data, strategy, capital=100_000, instruments=None, max_leverage=None):
    """`data` = {symbol: OHLC DataFrame}, `instruments` = {symbol: Instrument}.

    All assets share the capital. `max_leverage` caps gross notional / equity on new orders.
    """
    instruments = instruments or {}
    data = strategy.prepare({symbol: df.copy() for symbol, df in data.items()})
    _check_data(data, instruments)

    positions = {s: Position(s, instruments.get(s, Instrument())) for s in data}
    feeds = {s: _read_bars(df, positions[s].instrument) for s, df in data.items()}
    timeline = pd.DatetimeIndex(sorted(set().union(*(df.index for df in data.values()))))
    account = Account(positions, capital, max_leverage)
    pending, last_bar = {}, {}
    equity_history, position_history = [], []

    for time in timeline:
        current = {s: feed[time] for s, feed in feeds.items() if time in feed}
        account.start_bar()

        # 1. holding cost and forced exits
        exited_sides = {}
        for symbol, bar in current.items():
            if symbol in last_bar:
                account.charge_holding(positions[symbol], last_bar[symbol], bar)
            exited_sides[symbol] = account.exit_at_open(positions[symbol], bar)

        # 2. pending orders
        prices = {s: bar.close for s, bar in last_bar.items()}
        prices.update({s: bar.open for s, bar in current.items()})
        equity = account.equity(prices)
        orders = {s: pending.pop(s) for s in current if s in pending}
        targets = {}
        for symbol, order in orders.items():
            target = account.target_of(positions[symbol], order, current[symbol], exited_sides[symbol])
            if target:
                targets[symbol] = target
        for symbol, (qty, reason) in account.cap_leverage(targets, prices, equity).items():
            account.execute(positions[symbol], orders[symbol], qty, reason, current[symbol])

        # 3. intrabar exits
        for symbol, bar in current.items():
            account.exit_intrabar(positions[symbol], bar)

        # 4. close
        last_bar.update(current)
        equity = account.equity({s: bar.close for s, bar in last_bar.items()})
        quantities = {s: p.qty for s, p in positions.items()}
        equity_history.append({"equity": equity, **account.bar_costs})
        position_history.append(quantities)

        history = {s: data[s].iloc[:last_bar[s].number + 1 if s in last_bar else 0] for s in data}
        new_orders = strategy.on_close(Context(time, history, dict(quantities), equity))
        if set(new_orders) - set(data):
            raise KeyError(f"Orders for unknown symbols: {set(new_orders) - set(data)}")
        pending.update(new_orders)

    for symbol, position in positions.items():
        if position.qty:
            bar = last_bar[symbol]
            account.trades.append(position.record_open_trade(bar.close, bar.time, bar.number))

    bars = pd.DataFrame(equity_history, index=timeline)
    previous_equity = bars.equity.shift(1, fill_value=capital)
    bars["net_return"] = bars.equity / previous_equity - 1
    bars["gross_return"] = bars.net_return + bars[COST_NAMES].sum(axis=1) / previous_equity
    return Result(bars[["equity", "gross_return", "net_return", *COST_NAMES]],
                  pd.DataFrame(position_history, index=timeline),
                  pd.DataFrame(account.trades, columns=TRADE_COLUMNS))
