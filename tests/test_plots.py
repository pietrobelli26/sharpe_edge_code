from scenarios import FLAT, bars, run
from sharpelib import plots
from sharpelib.backtest import Order


def test_charts_are_built():
    rows = [FLAT, FLAT, FLAT]
    result = run(rows, {0: Order(1), 1: Order(0)})
    assert len(plots.performance(result).data) == 3
    assert len(plots.trades(bars(*rows)["X"], result.trades, "X").data) == 4
    assert len(plots.lines(result.bars.equity, "Equity").data) == 1

