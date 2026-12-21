"""Performance metrics. Use periods_per_year=365 for assets traded every day."""
import numpy as np
import pandas as pd


def daily_returns(returns):
    """Compound intraday returns by day."""
    return (1 + returns).groupby(returns.index.date).prod() - 1


def cagr(returns, periods_per_year=252):
    return (1 + returns).prod() ** (periods_per_year / len(returns)) - 1


def volatility(returns, periods_per_year=252):
    return returns.std() * np.sqrt(periods_per_year)


def sharpe(returns, periods_per_year=252):
    """Zero risk-free rate."""
    if returns.std() == 0:
        return np.nan
    return returns.mean() / returns.std() * np.sqrt(periods_per_year)


def drawdown(returns):
    equity = (1 + returns).cumprod()
    return equity / equity.cummax().clip(lower=1) - 1       # initial capital is the first peak


def max_drawdown(returns):
    return drawdown(returns).min()


def drawdown_episodes(returns):
    """Depth and duration in days of each drawdown, from the peak to the recovery (or the last day)."""
    dd = drawdown(returns)
    underwater = dd < -1e-12                                 # float noise after a recovery
    episode_id = (underwater != underwater.shift(fill_value=False)).cumsum()[underwater]
    dates, rows = dd.index, []
    for _, episode in dd[underwater].groupby(episode_id):
        first, last = dates.get_loc(episode.index[0]), dates.get_loc(episode.index[-1])
        peak, recovery = dates[max(first - 1, 0)], dates[min(last + 1, len(dates) - 1)]
        rows.append({"depth": episode.min(), "days": (recovery - peak).days})
    return pd.DataFrame(rows, columns=["depth", "days"])


def sharpe_se(returns, periods_per_year=252):
    """Lo (2002) standard error of the annualized Sharpe ratio, for i.i.d. returns."""
    periodic_sharpe = returns.mean() / returns.std()
    return np.sqrt(periods_per_year * (1 + periodic_sharpe ** 2 / 2) / len(returns))


def sharpe_t_stat(returns, periods_per_year=252):
    return sharpe(returns, periods_per_year) / sharpe_se(returns, periods_per_year)


def time_in_market(positions):
    """Fraction of bars closing with a position in at least one asset."""
    return (positions != 0).any(axis=1).mean()


def performance(result, periods_per_year=252):
    """Gross and net metrics of a backtest, on daily returns. Kurtosis: normal = 3."""
    table = {}
    for name in ["gross", "net"]:
        returns = daily_returns(result.bars[f"{name}_return"])
        episodes = drawdown_episodes(returns)
        table[name] = {"cagr_pct": 100 * cagr(returns, periods_per_year),
                       "volatility_pct": 100 * volatility(returns, periods_per_year),
                       "sharpe": sharpe(returns, periods_per_year),
                       "sharpe_se": sharpe_se(returns, periods_per_year),
                       "sharpe_t_stat": sharpe_t_stat(returns, periods_per_year),
                       "max_drawdown_pct": 100 * episodes.depth.min(),
                       "max_drawdown_days": episodes.days.max(),
                       "avg_drawdown_pct": 100 * episodes.depth.mean(),
                       "avg_drawdown_days": episodes.days.mean(),
                       "skewness": returns.skew(),
                       "kurtosis": returns.kurt() + 3,           # normal = 3
                       "time_in_market_pct": 100 * time_in_market(result.positions)}
    return pd.DataFrame(table)


def trade_statistics(trades):
    pnl = trades.net_pnl
    losses = -pnl[pnl < 0].sum()
    return pd.Series({"trades": len(trades),
                      "win_rate_pct": 100 * (pnl > 0).mean(),
                      "payoff_ratio": pnl[pnl > 0].mean() / -pnl[pnl < 0].mean(),    # average win / average loss
                      "profit_factor": pnl[pnl > 0].sum() / losses if losses else np.nan,
                      "average_pnl": pnl.mean(),
                      "average_r": trades.r_multiple.mean()})
