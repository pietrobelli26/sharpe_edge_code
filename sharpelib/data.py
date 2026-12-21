"""Data format of the backtester: {symbol: DataFrame}, sorted time index, columns
open, high, low, close (optional: volume, spread and any other)."""
import yfinance as yf

from .backtest.engine import PRICE_COLUMNS


def load_yfinance(symbols, start=None, end=None, interval="1d"):
    """Adjusted prices from Yahoo Finance."""
    data = {}
    for symbol in symbols:
        df = yf.download(symbol, start=start, end=end, interval=interval,
                         auto_adjust=True, progress=False, multi_level_index=False)
        df.columns = df.columns.str.lower()
        if df.empty:
            raise ValueError(f"No data for {symbol}")
        data[symbol] = df.dropna(subset=PRICE_COLUMNS)
    return data
