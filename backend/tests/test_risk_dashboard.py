import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.dashboard import routes as dashboard_routes
from app.main import app
from app.portfolio import routes as portfolio_routes
from app.risk import routes as risk_routes


@pytest.fixture
def prices():
    dates = pd.bdate_range("2022-01-03", periods=125)
    rng = np.random.default_rng(48)
    returns = rng.normal(0, [.021, .008], (len(dates), 2))
    return 100 * pd.DataFrame(1 + returns, index=dates, columns=["SPY", "IEF"]).cumprod()


@pytest.fixture
def api(prices, monkeypatch):
    for module in (dashboard_routes, risk_routes, portfolio_routes):
        monkeypatch.setattr(module, "load_prices", lambda _: (prices, "test fixture", []))
    return TestClient(app)


def post(api, route, body):
    response = api.post(route, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def date_at(prices, i):
    return prices.index[i].date().isoformat()


def test_dashboard_daily_history_against_summary_and_analytical_sample(api, prices):
    body = {"weights": {"SPY": .63, "IEF": .37}, "benchmark": "SPY",
            "as_of": date_at(prices, 100), "estimation_window": 40, "horizon": 3,
            "confidence": .95, "notional": 725000}
    history = post(api, "/api/risk/dashboard/history", body)
    summary = post(api, "/api/risk", body)
    row = history["rows"][-1]
    sample = prices.iloc[:101].pct_change().iloc[-40:] @ np.array([.63, .37])
    horizon_losses = -(1 + sample).rolling(3).apply(np.prod).dropna().to_numpy() + 1
    tail_rank = np.sort(horizon_losses)[::-1]
    tail_count = len(tail_rank)*.05
    assert row["var"] == pytest.approx(tail_rank[int(tail_count)])
    assert row["es"] == pytest.approx((tail_rank[0]+(tail_count-1)*tail_rank[1])/tail_count)
    assert row["volatility"] == pytest.approx(sample.std()*np.sqrt(252))
    assert row["var"] == pytest.approx(summary["metrics"]["historical_var"])
    assert row["es"] == pytest.approx(summary["metrics"]["historical_es"])
    assert history["metadata"]["dataset_id"] == summary["metadata"]["dataset_id"]


def test_future_prices_leave_optimizer_and_dashboard_estimates_unchanged(api, prices):
    cutoff = date_at(prices, 100)
    optimizer_body = {"assets":["SPY","IEF"],"method":"minimum_variance","estimation_window":40,"as_of":cutoff}
    optimizer = post(api, "/api/portfolio/optimize", optimizer_body)
    weights = optimizer["weights"]
    assert sum(weights.values()) == pytest.approx(1)
    settings = {"weights":weights,"as_of":cutoff,"estimation_window":40}
    history = post(api, "/api/risk/dashboard/history", settings)
    risk = post(api, "/api/risk", settings)
    prices.iloc[101:] *= 3
    optimized_again = post(api, "/api/portfolio/optimize", optimizer_body)
    assert optimized_again["weights"] == weights
    repeated_history = post(api, "/api/risk/dashboard/history", settings)
    repeated_risk = post(api, "/api/risk", settings)
    assert repeated_history["rows"] == history["rows"]
    assert repeated_risk["metrics"] == risk["metrics"]


def test_backtest_scores_only_selected_range_with_prior_calibration(api, prices):
    lower = date_at(prices, 80)
    upper = date_at(prices, 104)
    body = {"weights":{"SPY":1},"calibration_assets":["SPY","IEF"],"estimation_window":40,
            "forecast_from":lower,"as_of":upper,"horizon":3}
    result = post(api, "/api/risk/backtest", body)["result"]
    assert len(result["series"]) == 8
    for row in result["series"]:
        assert row["estimation_end"] < row["forecast_start"]
        assert lower <= row["forecast_start"] <= row["date"] <= upper


def test_dependencies_use_selected_estimator_and_handle_constant_assets(api, prices):
    body = {"assets":["SPY","IEF"],"covariance":"rolling","estimation_window":45,
            "rolling_window":15,"pair":["SPY","IEF"]}
    result = post(api, "/api/risk/dashboard/dependencies", body)
    sample = prices.pct_change().tail(20)
    assert result["covariance"]["SPY"]["IEF"] == pytest.approx(sample.cov().loc["SPY","IEF"])
    assert result["rolling_correlation"][-1]["value"] == pytest.approx(sample.tail(15).corr().loc["SPY","IEF"])
    prices["IEF"] = 100
    result = post(api, "/api/risk/dashboard/dependencies", body)
    assert result["correlation"]["SPY"]["IEF"] is None
    assert result["network"] is None
    invalid = api.post("/api/risk/dashboard/dependencies", json={**body,"pair":["SPY","SPY"]})
    assert invalid.status_code == 422
