# SharpeEdge – Code

Companion code for the **SharpeEdge** YouTube channel, which covers algorithmic trading and quantitative research in Python.

📺 **YouTube:** [SharpeEdge](https://www.youtube.com/@SharpeEdge)

Each video has its own folder in [`notebooks/`](notebooks/) with the Jupyter notebook shown on screen, so you can follow along, run it yourself and experiment with it. Code shared by the notebooks lives in [`sharpelib/`](sharpelib/) (see its [manual](sharpelib/README.md)), with its tests in [`tests/`](tests/).

## How it works

- Every video folder is **independent** from the others: pick the video you are interested in and open its notebook.
- All the dependencies, including `sharpelib` itself, are installed from a single [`requirements.txt`](requirements.txt), and every notebook uses only relative paths, so it runs from scratch on any machine.
- Market data comes from [`yfinance`](https://github.com/ranaroussi/yfinance), from the [Kenneth French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) or from public Kaggle datasets, all downloaded automatically by the notebooks.

## Getting started

```bash
git clone https://github.com/pietrobelli26/sharpe_edge_code.git
cd sharpe_edge_code

python -m venv .env
source .env/bin/activate        # Windows: .env\Scripts\activate

pip install -r requirements.txt
jupyter lab
```

Open the notebook of the video you want and run it top to bottom.

> `TA-Lib` (used only by `notebooks/logistic_regression/`) ships precompiled wheels on most platforms. If `pip` has to build it from source, install the C library first (for example `brew install ta-lib` on macOS) or see the [TA-Lib install guide](https://github.com/TA-Lib/ta-lib-python#installation).

## Repository structure

| Folder | Topic | Video |
| --- | --- | --- |
| [`logistic_regression/`](notebooks/logistic_regression/) | Logistic regression for trading signals | [Watch](https://youtu.be/jh4OlQQUaMc) |
| [`signal_filter_svm/`](notebooks/signal_filter_svm/) | Meta-labeling with SVM | [Watch](https://youtu.be/1_0d1peItok) |
| [`prop_firm_monte_carlo/`](notebooks/prop_firm_monte_carlo/) | Simulation of prop firm challenges | [Watch](https://youtu.be/DTVjwgob_E8) |
| [`live_monitoring/`](notebooks/live_monitoring/) | Monitoring a live strategy | [Watch](https://youtu.be/CWOhChDdnn4) |
| [`kalman_trend_filter/`](notebooks/kalman_trend_filter/) | Trend filtering with a Kalman filter | [Watch](https://youtu.be/nhY9xfK540Q) |
| [`portfolio_management/`](notebooks/portfolio_management/) | Portfolio management | [Watch](https://youtu.be/XDnnBQqvQlE) |
| [`market_regimes/`](notebooks/market_regimes/) | Market regimes classification | [Watch](https://youtu.be/dzGEf3QWmXU) |
| [`pairs_trading/`](notebooks/pairs_trading/) | Pairs trading | [Watch](https://youtu.be/_yrv7kb_CRY) |
| [`chart_patterns/`](notebooks/chart_patterns/) | Chart patterns recognition | [Watch](https://youtu.be/VfGSTkoqh2I) |
| [`statistics_trading/`](notebooks/statistics_trading/) | Probability and statistics for trading | [Watch](https://youtu.be/kI0GG24V2so) |
| [`backtester_demo/`](notebooks/backtester_demo/) | The event-driven backtester of `sharpelib` | [Watch](https://youtu.be/xwrg_JENTIk) |
| [`capm_alpha_beta/`](notebooks/capm_alpha_beta/) | CAPM, alpha and beta | [Watch](https://youtu.be/C7Og9oKxjno) |

## Disclaimer

This repository is for **educational purposes only** and is not financial advice. The backtests in the notebooks are demonstrations of a technique, not validations of a tradable strategy. Past performance does not guarantee future results; trading involves risk of loss.

## License

Released under the [MIT License](LICENSE).
