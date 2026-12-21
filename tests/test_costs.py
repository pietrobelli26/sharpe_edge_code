"""Costs and contract specifications."""
import numpy as np
import pytest

from scenarios import FLAT, Script, bars, only_trade, run
from sharpelib.backtest import Instrument, Order, run_backtest

ROUND_TRIP = {0: Order(2), 1: Order(0)}


def test_commission_on_notional_and_per_unit():
    r = run([FLAT, FLAT, FLAT], ROUND_TRIP, commission_pct=0.01, commission_per_unit=0.5)
    assert list(r.bars.commission) == [0, 3, 3]
    assert only_trade(r).net_pnl == -6


def test_spread_and_slippage():
    r = run([FLAT, FLAT, FLAT], ROUND_TRIP, spread=0.4, slippage=0.1)
    t = only_trade(r)
    assert (t.entry_price, t.exit_price) == pytest.approx((100.3, 99.7))
    assert (t.spread, t.slippage, t.net_pnl) == pytest.approx((0.8, 0.4, -1.2))


def test_spread_column_replaces_the_spread_setting():
    data = bars(FLAT, FLAT, FLAT)
    data["X"]["spread"] = 1.0
    r = run_backtest(data, Script(ROUND_TRIP), capital=1000, instruments={"X": Instrument(spread=9)})
    assert only_trade(r).spread == 2


def test_stop_is_triggered_by_the_bid_and_filled_at_its_level():
    r = run([FLAT, FLAT, (100, 101, 95.4, 100)], {0: Order(1, stop=95)}, spread=1)
    assert only_trade(r).exit_price == 95


def test_take_profit_pays_no_slippage():
    r = run([FLAT, FLAT, (100, 106, 99, 100)], {0: Order(1, take_profit=105)}, spread=1, slippage=0.2)
    assert only_trade(r).exit_price == 105


@pytest.mark.parametrize("qty, rate, cost", [(2, {"holding_long": 0.365}, 0.6),
                                             (-2, {"holding_short": -0.365}, -0.6)])
def test_holding_cost_follows_calendar_time(qty, rate, cost):
    data = bars(FLAT, FLAT, FLAT)
    data["X"].index = data["X"].index[:2].append(data["X"].index[1:2] + np.timedelta64(3, "D"))
    r = run_backtest(data, Script({0: Order(qty)}), capital=1000, instruments={"X": Instrument(**rate)})
    assert r.bars.holding.iloc[-1] == pytest.approx(cost)


def test_multiplier():
    r = run([FLAT, FLAT, (110, 111, 109, 110)], {0: Order(1)}, multiplier=50)
    assert r.bars.equity.iloc[-1] == 1500


@pytest.mark.parametrize("asked, traded", [(0.37, 0.3), (-0.3, -0.3), (0.19, 0.0)])
def test_lot_step_and_minimum(asked, traded):
    r = run([FLAT, FLAT], {0: Order(asked)}, lot_step=0.1, min_lot=0.2)
    assert r.positions.X.iloc[-1] == traded


def test_trade_log_and_bars_agree_after_scaling_and_reversal():
    rows = [FLAT, FLAT, (110, 111, 109, 110), (105, 106, 104, 105), (95, 96, 94, 95), (98, 99, 97, 98)]
    orders = {0: Order(1), 1: Order(3), 2: Order(1), 3: Order(-2), 4: Order(0)}
    r = run(rows, orders, spread=0.5, slippage=0.1, commission_pct=0.001, holding_long=0.05)
    t, b = r.trades, r.bars
    assert t.net_pnl.sum() == pytest.approx(b.equity.iloc[-1] - 1000)
    assert (t.gross_pnl - t[["commission", "spread", "slippage", "holding"]].sum(axis=1)).values == \
        pytest.approx(t.net_pnl.values)
    for name in ["commission", "spread", "slippage", "holding"]:
        assert t[name].sum() == pytest.approx(b[name].sum())


def test_typo_in_the_instrument_symbol_is_reported():
    with pytest.raises(KeyError):
        run_backtest(bars(FLAT), Script({}), instruments={"Y": Instrument()})
