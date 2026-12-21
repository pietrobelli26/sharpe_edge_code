"""Event-driven backtester, bar by bar."""
from .engine import Result, run_backtest
from .instrument import Instrument
from .strategy import Context, Order, Strategy
