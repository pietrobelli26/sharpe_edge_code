"""Order execution and exits, without costs."""
import numpy as np
import pandas as pd
import pytest

from scenarios import FLAT, bars, only_trade, run
from sharpelib.backtest import Order, Strategy, run_backtest


def test_entry_at_next_open_and_mark_to_market():
    r = run([FLAT, (102, 106, 101, 105)], {0: Order(2)})
    assert list(r.bars.equity) == [1000, 1006]
    assert only_trade(r).entry_price == 102
    assert only_trade(r).exit_reason == "end_of_data"


@pytest.mark.parametrize("qty, stop, target, bar, price, reason", [
    (1, 95, None, (99, 100, 94, 96), 95, "stop"),                  # touched intrabar
    (1, 95, None, (90, 92, 88, 91), 90, "stop"),                   # gap: worse price
    (1, None, 105, (101, 106, 100, 104), 105, "take_profit"),
    (1, None, 105, (108, 109, 107, 108), 108, "take_profit"),      # gap: better price
    (1, 95, 105, (100, 106, 94, 100), 95, "stop"),                 # both touched: stop
    (1, 95, 105, (107, 108, 94, 100), 107, "take_profit"),         # open already past the target
    (-1, 105, None, (101, 106, 100, 104), 105, "stop"),
    (-1, None, 95, (99, 100, 94, 96), 95, "take_profit"),
])
def test_stop_and_take_profit(qty, stop, target, bar, price, reason):
    r = run([FLAT, FLAT, bar], {0: Order(qty, stop=stop, take_profit=target)})
    t = only_trade(r)
    assert (t.exit_price, t.exit_reason) == (price, reason)
    assert r.bars.equity.iloc[-1] == 1000 + qty * (price - 100)


def test_stop_is_active_on_the_entry_bar():
    t = only_trade(run([FLAT, (100, 101, 90, 100)], {0: Order(1, stop=95)}))
    assert (t.exit_price, t.bars, t.r_multiple) == (95, 0, -1)


@pytest.mark.parametrize("order", [Order(1, stop=95), Order(1, take_profit=92)])
def test_no_entry_if_the_open_is_past_an_exit_level(order):
    r = run([FLAT, (94, 96, 93, 95)], {0: order})
    assert r.trades.empty and r.bars.equity.iloc[-1] == 1000


def test_time_exit():
    t = only_trade(run([FLAT, FLAT, FLAT, (103, 104, 102, 103), FLAT], {0: Order(1, max_bars=2)}))
    assert (t.exit_price, t.bars, t.exit_reason) == (103, 2, "time")


def test_trailing_stop_applies_from_the_next_bar():
    r = run([FLAT, (100, 110, 99, 109), (109, 110, 103, 104)],
            {0: Order(1, stop=90), 1: Order(1, stop=105)})
    t = only_trade(r)
    assert (t.exit_price, t.exit_reason) == (105, "stop")     # bar 1 traded below 105 and did not exit


def test_reversal():
    r = run([FLAT, FLAT, (104, 105, 103, 104), (101, 102, 100, 101)], {0: Order(1), 1: Order(-2)})
    first, second = r.trades.iloc[0], r.trades.iloc[1]
    assert (first.net_pnl, first.exit_reason, second.direction, second.entry_price) == (4, "signal", -1, 104)
    assert r.bars.equity.iloc[-1] == 1000 + 4 + 6


def test_scaling_in_and_out():
    r = run([FLAT, FLAT, (110, 111, 109, 110), (120, 121, 119, 120)],
            {0: Order(1), 1: Order(3), 2: Order(0)})
    t = only_trade(r)
    assert t.entry_price == pytest.approx((100 + 2 * 110) / 3)
    assert (t.qty, t.net_pnl) == (3, pytest.approx(40))


def test_gap_stop_drops_an_order_in_the_same_direction():
    r = run([FLAT, FLAT, (90, 91, 89, 90)], {0: Order(1, stop=95), 1: Order(1, stop=80)})
    assert only_trade(r).exit_reason == "stop" and r.positions.X.iloc[-1] == 0


def test_gap_stop_still_executes_a_reversal():
    r = run([FLAT, FLAT, (90, 91, 89, 90)], {0: Order(1, stop=95), 1: Order(-1)})
    assert list(r.trades.direction) == [1, -1] and r.positions.X.iloc[-1] == -1


class Momentum(Strategy):
    def prepare(self, data):
        data["X"]["mean"] = data["X"].close.rolling(10).mean()
        return data

    def on_close(self, ctx):
        bar = ctx.data["X"].iloc[-1]
        if ctx.positions["X"] == 0 and bar.close > bar["mean"]:
            return {"X": Order(1, stop=bar.close - 3, take_profit=bar.close + 5, max_bars=8)}
        return {}


def test_past_results_do_not_change_when_future_bars_are_removed():
    rng = np.random.default_rng(0)
    close = 100 + rng.normal(size=300).cumsum()
    open_ = np.r_[100, close[:-1]] + rng.normal(scale=0.3, size=300)
    df = pd.DataFrame({"open": open_, "high": np.maximum(open_, close) + 1,
                       "low": np.minimum(open_, close) - 1, "close": close},
                      index=pd.date_range("2024-01-01", periods=300))
    full, part = (run_backtest({"X": d}, Momentum()).bars for d in (df, df.iloc[:200]))
    pd.testing.assert_frame_equal(full.iloc[:200], part)


def test_input_data_is_not_modified():
    data = bars(*[FLAT] * 20)
    run_backtest(data, Momentum())
    assert list(data["X"].columns) == ["open", "high", "low", "close"]
