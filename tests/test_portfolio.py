"""Several assets on one account."""
import numpy as np
import pandas as pd
import pytest

from sharpelib.backtest import Order, Strategy, run_backtest

DAYS = pd.date_range("2024-01-01", periods=5)


def asset(*prices, days=None):
    """Flat bars: Open = High = Low = Close."""
    index = DAYS[list(days)] if days else DAYS[:len(prices)]
    return pd.DataFrame({k: prices for k in ["open", "high", "low", "close"]}, index=index, dtype=float)


class Script(Strategy):
    """{day number: {symbol: order}}"""

    def __init__(self, orders):
        self.orders = orders

    def on_close(self, ctx):
        return self.orders.get(DAYS.get_loc(ctx.time), {})


def run(data, orders, **settings):
    return run_backtest(data, Script(orders), capital=1000, **settings)


def test_pairs_share_the_capital():
    r = run({"A": asset(100, 100, 110), "B": asset(50, 50, 45)}, {0: {"A": Order(1), "B": Order(-2)}})
    assert r.bars.equity.iloc[-1] == 1000 + 10 + 10
    assert list(r.trades.symbol) == ["A", "B"]


def test_leverage_cap_scales_new_orders_in_proportion():
    r = run({"A": asset(100, 100), "B": asset(50, 50)}, {0: {"A": Order(15), "B": Order(-10)}},
            max_leverage=1)
    assert dict(r.positions.iloc[-1]) == pytest.approx({"A": 7.5, "B": -5})


def test_leverage_cap_leaves_held_positions_and_reductions():
    data = {"A": asset(100, 100, 100, 100), "B": asset(50, 50, 50, 50)}
    r = run(data, {0: {"A": Order(8)}, 1: {"B": Order(10)}, 2: {"A": Order(2)}}, max_leverage=1)
    assert list(r.positions.A) == [0, 8, 8, 2]
    assert list(r.positions.B) == [0, 0, 4, 4]


def test_order_waits_for_the_next_bar_of_its_asset():
    data = {"A": asset(100, 100, 100, 100), "B": asset(50, 60, days=(0, 3))}
    r = run(data, {0: {"B": Order(1)}})
    assert list(r.positions.B) == [0, 0, 0, 1]
    assert r.trades.entry_price[0] == 60


def test_asset_without_a_bar_is_valued_at_its_last_close():
    data = {"A": asset(100, 100, 100, 100), "B": asset(50, 50, 55, days=(0, 1, 3))}
    r = run(data, {0: {"B": Order(1)}})
    assert list(r.bars.equity) == [1000, 1000, 1000, 1005]


class Spread(Strategy):
    def on_close(self, ctx):
        a, b = ctx.data["A"], ctx.data["B"]
        if len(b) == 0:
            return {}
        side = 1 if a.close.iloc[-1] < 2 * b.close.iloc[-1] else -1
        return {"A": Order(side), "B": Order(-2 * side)}


def test_no_look_ahead_with_different_calendars():
    rng = np.random.default_rng(0)
    days = pd.date_range("2024-01-01", periods=200)
    data = {}
    for symbol, price, keep in [("A", 100, days), ("B", 50, days[3::2])]:
        close = price + rng.normal(size=len(keep)).cumsum()
        data[symbol] = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close},
                                    index=keep)
    cut = {s: df[:days[120]] for s, df in data.items()}
    full, part = (run_backtest(d, Spread()) for d in (data, cut))
    pd.testing.assert_frame_equal(full.bars.iloc[:121], part.bars, check_freq=False)
