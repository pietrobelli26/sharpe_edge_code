import numpy as np
import pandas as pd
import pytest

from scenarios import FLAT, run
from sharpelib import metrics
from sharpelib.backtest import Order


def series(*values, freq="D"):
    return pd.Series(values, index=pd.date_range("2024-01-01", periods=len(values), freq=freq))


def test_return_metrics():
    r = series(0.1, -0.1)
    assert metrics.cagr(r, periods_per_year=2) == pytest.approx(-0.01)
    assert metrics.volatility(r, periods_per_year=2) == pytest.approx(0.2)
    assert metrics.sharpe(r) == pytest.approx(0)
    assert np.isnan(metrics.sharpe(series(0.0, 0.0)))


def test_drawdown_starts_from_the_initial_capital():
    assert list(metrics.drawdown(series(-0.1, 0.5, -0.2))) == pytest.approx([-0.1, 0, -0.2])


def test_intraday_returns_are_compounded_by_day():
    r = series(0.1, 0.1, 0.1, freq="12h")
    assert list(metrics.daily_returns(r)) == pytest.approx([0.21, 0.1])


def test_backtest_summary():
    result = run([FLAT, FLAT, (110, 111, 109, 110)], {0: Order(1), 1: Order(0)}, commission_per_unit=1)
    table = metrics.performance(result)
    assert table.gross.cagr_pct > table.net.cagr_pct
    assert table.net.time_in_market_pct == pytest.approx(100 / 3)
    stats = metrics.trade_statistics(result.trades)
    assert (stats.trades, stats.win_rate_pct, stats.average_pnl) == (1, 100, 8)


def test_drawdown_episodes():
    r = series(-0.1, 0.0, 0.2, -0.05, 0.0, 0.0)
    episodes = metrics.drawdown_episodes(r)
    assert list(episodes.days) == [2, 3]                 # the second one is not recovered
    assert list(episodes.depth) == pytest.approx([-0.1, -0.05])


def test_no_drawdown():
    assert metrics.drawdown_episodes(series(0.1, 0.1)).empty


def test_sharpe_standard_error_and_t_stat():
    r = series(*([0.01, -0.005] * 126))                  # one year of daily returns
    periodic_sharpe = r.mean() / r.std()
    assert metrics.sharpe_se(r) == pytest.approx(np.sqrt(252 * (1 + periodic_sharpe ** 2 / 2) / 252))
    assert metrics.sharpe_t_stat(r) == pytest.approx(metrics.sharpe(r) / metrics.sharpe_se(r))


def test_time_in_market():
    positions = pd.DataFrame({"A": [0, 1, 1, 0], "B": [0, 0, 1, 0]})
    assert metrics.time_in_market(positions) == 0.5


def test_payoff_ratio():
    trades = pd.DataFrame({"net_pnl": [30.0, 10.0, -10.0, -30.0, -20.0], "r_multiple": 0.0})
    stats = metrics.trade_statistics(trades)
    assert (stats.payoff_ratio, stats.win_rate_pct) == (1.0, 40)
