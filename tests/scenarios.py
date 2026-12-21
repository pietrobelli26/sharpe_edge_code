"""Hand-checkable scenarios."""
import pandas as pd

from sharpelib.backtest import Instrument, Strategy, run_backtest

FLAT = (100, 101, 99, 100)


def bars(*rows):
    index = pd.date_range("2024-01-01", periods=len(rows))
    return {"X": pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index, dtype=float)}


class Script(Strategy):
    """{bar number: order}"""

    def __init__(self, orders):
        self.orders = orders

    def on_close(self, ctx):
        i = len(ctx.data["X"]) - 1
        return {"X": self.orders[i]} if i in self.orders else {}


def run(rows, orders, **instrument):
    instruments = {"X": Instrument(**instrument)} if instrument else None
    return run_backtest(bars(*rows), Script(orders), capital=1000, instruments=instruments)


def only_trade(result):
    assert len(result.trades) == 1
    return result.trades.iloc[0]
