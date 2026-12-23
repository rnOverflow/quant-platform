"""
The order in which the user types tickers must not change the results.

yfinance is stubbed, so these tests need no network. Like the real library,
the stub returns its columns in alphabetical order, whatever order was asked for.
"""
import numpy as np
import pandas as pd
import pytest

from analytics import portfolio_metrics
from analytics.optimizer import compute_optimization
from analytics.portfolio_metrics import compute_full_metrics
from analytics.risk_engine import compute_var_metrics

# (daily mean return, daily volatility): AAPL is calm, TSLA is wild.
STOCKS = {"^GSPC": (0.0004, 0.008), "AAPL": (0.0005, 0.01), "TSLA": (0.0015, 0.04)}


@pytest.fixture(autouse=True)
def stub_yfinance(monkeypatch):
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2024-01-01", periods=500)
    closes = {
        ticker: 100 * np.exp(np.cumsum(rng.normal(mean, vol, len(dates))))
        for ticker, (mean, vol) in STOCKS.items()
    }

    def download(tickers, **kwargs):
        columns = pd.MultiIndex.from_product([["Close"], sorted(tickers)])
        data = np.column_stack([closes[t] for t in sorted(tickers)])
        return pd.DataFrame(data, index=dates, columns=columns)

    monkeypatch.setattr(portfolio_metrics.yf, "download", download)


def test_var_is_the_same_in_either_ticker_order():
    a = compute_var_metrics(["AAPL", "TSLA"], [0.1, 0.9])
    b = compute_var_metrics(["TSLA", "AAPL"], [0.9, 0.1])

    for method in ("historical_var", "parametric_var", "conditional_var"):
        assert a["var_metrics"]["daily"][method] == pytest.approx(
            b["var_metrics"]["daily"][method]
        )


def test_risk_decomposition_pairs_each_weight_with_its_ticker():
    decomp = compute_var_metrics(["TSLA", "AAPL"], [0.9, 0.1])["risk_decomposition"]

    assert dict(zip(decomp["tickers"], decomp["weights"])) == pytest.approx(
        {"TSLA": 0.9, "AAPL": 0.1}
    )


def test_optimization_labels_volatility_with_the_right_ticker():
    result = compute_optimization(["TSLA", "AAPL"])

    assert result["volatilities"]["TSLA"] > result["volatilities"]["AAPL"]
    assets = {a["ticker"]: a["volatility"] for a in result["individual_assets"]}
    assert assets["TSLA"] > assets["AAPL"]


@pytest.mark.parametrize("strategy", ["minimum_variance", "maximum_sharpe"])
def test_optimized_weights_are_the_same_in_either_ticker_order(strategy):
    a = compute_optimization(["AAPL", "TSLA"])[strategy]
    b = compute_optimization(["TSLA", "AAPL"])[strategy]

    assert dict(zip(a["tickers"], a["weights"])) == pytest.approx(
        dict(zip(b["tickers"], b["weights"])), abs=1e-3
    )


def test_expected_returns_are_the_same_in_either_ticker_order():
    a = compute_optimization(["AAPL", "TSLA"])["expected_returns"]
    b = compute_optimization(["TSLA", "AAPL"])["expected_returns"]

    assert a == pytest.approx(b)


def test_full_metrics_with_benchmark_are_the_same_in_either_ticker_order():
    a = compute_full_metrics(["AAPL", "TSLA"], [0.1, 0.9])
    b = compute_full_metrics(["TSLA", "AAPL"], [0.9, 0.1])

    assert a["metrics"] == pytest.approx(b["metrics"])
