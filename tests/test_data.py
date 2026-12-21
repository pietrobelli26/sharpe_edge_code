import pandas as pd

from sharpelib import data


def test_yfinance_data_is_converted_to_the_backtester_format(monkeypatch):
    raw = pd.DataFrame({"Open": [1, None], "High": [2, 2], "Low": [1, 1], "Close": [2, 2], "Volume": [5, 5]},
                       index=pd.date_range("2024-01-01", periods=2))
    monkeypatch.setattr(data.yf, "download", lambda *args, **kwargs: raw.copy())
    df = data.load_yfinance(["X"])["X"]
    assert list(df.columns) == ["open", "high", "low", "close", "volume"] and len(df) == 1
