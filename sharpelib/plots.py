"""Standard Plotly charts."""
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .metrics import drawdown

TEMPLATE = "plotly_dark"


def lines(data, title, ytitle=None, logy=False, height=600):
    """One line per column of a DataFrame (or one Series)."""
    frame = data.to_frame() if data.ndim == 1 else data
    fig = go.Figure([go.Scatter(x=frame.index, y=frame[c], name=str(c)) for c in frame])
    fig.update_layout(template=TEMPLATE, title=title, yaxis_title=ytitle, height=height)
    if logy:
        fig.update_yaxes(type="log")
    return fig


def performance(result, title="Backtest", height=700):
    """Gross and net growth of 1, with the net drawdown below."""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.7, 0.3],
                        vertical_spacing=0.05)
    for name in ["gross", "net"]:
        growth = (1 + result.bars[f"{name}_return"]).cumprod()
        fig.add_scatter(x=growth.index, y=growth, name=name, row=1, col=1)
    dd = drawdown(result.bars.net_return)
    fig.add_scatter(x=dd.index, y=dd, name="net drawdown", fill="tozeroy", row=2, col=1)
    fig.update_yaxes(title="Growth of 1", row=1, col=1)
    fig.update_yaxes(title="Drawdown", tickformat=".1%", row=2, col=1)
    return fig.update_layout(template=TEMPLATE, title=title, height=height)


def trades(prices, trade_log, symbol, height=600):
    """Candlesticks of one asset with its entries and exits."""
    own = trade_log[trade_log.symbol == symbol]
    fig = go.Figure(go.Candlestick(x=prices.index, open=prices.open, high=prices.high,
                                   low=prices.low, close=prices.close, name=symbol))
    fig.add_scatter(x=own.exit_time, y=own.exit_price, name="exit", mode="markers",
                    marker=dict(symbol="x", color="white", size=8), text=own.exit_reason)
    for direction, label, marker, color in [(1, "long entry", "triangle-up", "lime"),
                                            (-1, "short entry", "triangle-down", "red")]:
        side = own[own.direction == direction]
        fig.add_scatter(x=side.entry_time, y=side.entry_price, name=label, mode="markers",
                        marker=dict(symbol=marker, color=color, size=11))
    return fig.update_layout(template=TEMPLATE, title=f"{symbol}: trades", height=height,
                             xaxis_rangeslider_visible=False)

