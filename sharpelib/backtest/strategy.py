"""What a strategy receives and what it sends back."""
from dataclasses import dataclass

import pandas as pd


@dataclass
class Order:
    """Target position of one asset. It replaces the previous order."""
    qty: float                                     # signed, 0 = flat
    stop: float | None = None                      # market order
    take_profit: float | None = None               # limit order
    max_bars: int | None = None                    # time exit


@dataclass
class Context:
    """State at the close of the current bar."""
    time: pd.Timestamp
    data: dict          # {symbol: DataFrame up to the current bar}
    positions: dict     # {symbol: signed quantity}
    equity: float


class Strategy:
    def prepare(self, data):
        """Add indicators, without look-ahead."""
        return data

    def on_close(self, ctx):
        """Return {symbol: Order}. Missing symbols keep position and exits."""
        raise NotImplementedError
