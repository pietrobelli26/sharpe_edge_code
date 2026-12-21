# sharpelib

Shared code of the notebooks. The backtester is explained in [`backtester_demo`](../notebooks/backtester_demo/backtester_demo.ipynb).

## Example

```python
from sharpelib import metrics, plots
from sharpelib.backtest import Instrument, Order, Strategy, run_backtest
from sharpelib.data import load_yfinance

class AboveAverage(Strategy):
    def prepare(self, data):
        data["SPY"]["average"] = data["SPY"].close.rolling(200).mean()
        return data

    def on_close(self, ctx):
        bar = ctx.data["SPY"].iloc[-1]
        return {"SPY": Order(100 if bar.close > bar.average else 0)}

data = load_yfinance(["SPY"], start="2015-01-01")
result = run_backtest(data, AboveAverage(), capital=100_000,
                      instruments={"SPY": Instrument(commission_pct=0.0001)})

metrics.performance(result)
plots.performance(result)
```

## Data

`{symbol: DataFrame}` with a sorted time index and the columns `open, high, low, close`.
A `spread` column (price units) and any extra column are optional. Any source works.
`data.load_yfinance(symbols, start, end, interval)` downloads adjusted prices from Yahoo Finance in this format.

## Strategy

- `prepare(data)`: adds indicators once. It sees the whole series, so it must not look ahead.
- `on_close(ctx)`: returns `{symbol: Order}`. `ctx` has `time`, `data` (up to the current bar), `positions` and `equity`.
  Before its first bar, an asset has empty data.

## Order

Target position of one asset: the engine trades the difference from the current one.
A new order replaces the previous one, including its stop, target and time exit, so a trailing stop is a new order with a new `stop`.
Assets not returned are unchanged. An order waits for the next bar of its asset.

| Field | Meaning |
| --- | --- |
| `qty` | signed quantity (0 closes) |
| `stop` | stop loss, market order |
| `take_profit` | limit order |
| `max_bars` | exit at the open after this number of bars of the asset |

## Instrument

All fields are optional. Defaults: no costs, `multiplier` 1.

| Field | Meaning |
| --- | --- |
| `multiplier`, `lot_step`, `min_lot` | value of a price point, quantity step and minimum |
| `commission_pct`, `commission_per_unit` | fraction of notional, amount per unit |
| `spread`, `spread_pct`, `slippage`, `slippage_pct` | price units, fraction of price |
| `holding_long`, `holding_short` | annual rate on notional, positive = paid |

## Timing of a bar

```
    bar t                    bar t+1
 ├──────────────┤        ├──────────────────────┤
                ▲        ▲                      ▲
            close of t   open of t+1        close of t+1
```

- **Close of t:** the strategy decides and returns `Order(qty, stop, take_profit)`.
- **Open of t+1:** 1. holding cost of the position carried, 2. gap or time exit, 3. the order is executed.
- **During t+1:** stop (market) and take profit (limit). If both are touched, the stop is assumed.
- **Close of t+1:** the account is valued and the strategy decides again.

## Execution rules

- Decision and sizing at the close, market execution at the next open of that asset. With a gap, the actual risk differs from the planned one.
- Prices are mid: half a spread per side. Slippage applies to market orders only.
- Stop and target trigger on the closing side of the spread.
- Gaps are filled at the open. Stop and target in the same bar: stop, unless the open is already past the target.
- No entry if the open is already past the stop or target.
- One net position per asset (netting): an opposite order reduces, closes or reverses it. For independent positions on the same instrument, pass its data under two keys.
- Shared capital, one currency. A position still open at the end is logged as `end_of_data`, valued at the last close.
- `run_backtest(..., max_leverage=1)` scales down new orders beyond that gross notional / equity.

## Output

- `result.bars`: `equity`, `gross_return`, `net_return` and the costs paid in the bar: `commission`, `spread`, `slippage`, `holding`.
  Gross returns are the same trades with the costs added back.
- `result.positions`: quantity per asset at each close.
- `result.trades`: one row per trade, from flat to flat or to a reversal. Columns: `symbol`, `direction`, `entry_time`, `exit_time`,
  `entry_price` (average), `exit_price`, `qty` (maximum), `gross_pnl`, the four costs, `net_pnl`, `r_multiple`, `mae`, `mfe`, `bars`
  and `exit_reason` (`signal`, `stop`, `take_profit`, `time`, `end_of_data`).
  R is the net PnL over the risk at entry (distance to the stop); MAE and MFE are price distances.

## Metrics

`metrics.performance(result)` returns a table with gross and net columns, computed on daily returns (intraday bars are compounded by day):
`cagr_pct`, `volatility_pct`, `sharpe` (zero risk-free rate), `sharpe_se` and `sharpe_t_stat` (Lo, i.i.d. returns),
`max_drawdown_pct`, `max_drawdown_days`, `avg_drawdown_pct`, `avg_drawdown_days` (per drawdown, peak to recovery, calendar days),
`skewness`, `kurtosis` (normal = 3), `time_in_market_pct`.

`metrics.trade_statistics(result.trades)`: `trades`, `win_rate_pct`, `payoff_ratio` (average win / average loss), `profit_factor`, `average_pnl`, `average_r`.

- Values ending in `_pct` are already multiplied by 100.
- Use `periods_per_year=365` for assets traded every day.
- The single functions (`cagr`, `sharpe`, `drawdown`, `drawdown_episodes`...) take a return series and give fractions.

## Plots

- `plots.performance(result)`: gross and net growth of 1, net drawdown.
- `plots.trades(prices, result.trades, symbol)`: candlesticks with entries and exits.
- `plots.lines(data, title)`: one line per column.

Tests: `pytest` from the repository root.
