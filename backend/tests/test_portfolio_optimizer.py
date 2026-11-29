"""Analytical optimizer references and API workflow checks."""
from itertools import product

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.portfolio.optimizer import PortfolioOptimizer
from app.portfolio.schemas import OptimizationRequest


def prices_from_returns(values, tickers):
    paths = np.vstack([np.ones(len(tickers)), np.cumprod(1 + values, axis=0)]) * 100
    return pd.DataFrame(paths, index=pd.bdate_range("2024-01-02", periods=len(paths)), columns=tickers)


@pytest.fixture
def diagonal_prices():
    spread = np.tile(np.asarray(list(product([-.01, .01], [-.02, .02]))), (10, 1))
    return prices_from_returns(spread, ["SPY", "IEF"])


def optimize(prices, method, **overrides):
    request = OptimizationRequest(assets=list(prices), method=method, estimation_window=40,
                                  **overrides)
    return PortfolioOptimizer(prices, "Analytical test fixture", request).optimize()


@pytest.mark.parametrize(("method", "expected"), [
    ("equal_weight", .5), ("minimum_variance", .8), ("risk_parity", 2/3),
    ("maximum_diversification", 2/3),
])
def test_portfolio_objectives_against_diagonal_closed_form(diagonal_prices, method, expected):
    result = optimize(diagonal_prices, method)
    assert result["weights"]["SPY"] == pytest.approx(expected, abs=3e-6)
    assert sum(result["weights"].values()) == pytest.approx(1)
    assert result["diagnostics"]["max_constraint_violation"] <= 1e-7
    if method == "risk_parity":
        assert result["diagnostics"]["max_risk_budget_error"] < 1e-6


def test_mean_variance_stationary_point_and_efficient_frontier(diagonal_prices):
    assumptions = {"method": "custom", "annual_returns": {"SPY": .04, "IEF": .07}}
    result = optimize(diagonal_prices, "mean_variance", expected_returns=assumptions, risk_aversion=5)
    periods = 252
    a = periods*.01**2*40/39
    b = periods*.02**2*40/39
    expected = (b + (.04-.07)/5)/(a+b)
    assert result["weights"]["SPY"] == pytest.approx(expected, abs=1e-6)
    points = result["frontier"]
    assert points[0]["weights"]["SPY"] == pytest.approx(.8, abs=1e-6)
    assert points[-1]["expected_return"] == pytest.approx(.07)
    for point in points:
        w = (point["expected_return"]-.07)/(.04-.07)
        assert point["annualized_volatility"] == pytest.approx(np.sqrt(w*w*a+(1-w)**2*b), abs=1e-7)
    assert np.all(np.diff([point["annualized_volatility"] for point in points]) >= -1e-8)


def test_minimum_cvar_agrees_with_independent_tail_minimum():
    loss = np.tile([[.10, 0.], [0., .20], [-.01, -.01], [-.01, -.01]], (10, 1))
    prices = prices_from_returns(-loss, ["SPY", "IEF"])
    result = optimize(prices, "minimum_cvar", confidence=.95)
    # Each adverse event has probability .25, so the worst 5% is max(.10*w, .20*(1-w)).
    assert result["weights"]["SPY"] == pytest.approx(2/3)
    assert result["historical_es"] == pytest.approx(1/15)
    assert result["diagnostics"]["solver"] == "HiGHS"


def test_joint_asset_class_turnover_and_partial_weight_override(diagonal_prices):
    requested = {"default_weight": {"minimum": .1, "maximum": .9},
                 "asset_weights": {"SPY": {"maximum": .55}},
                 "asset_classes": {"Equities": {"minimum": .4}, "Fixed income": {"maximum": .6}},
                 "previous_weights": {"SPY": .5, "IEF": .3, "GLD": .2}, "max_turnover": .21}
    result = optimize(diagonal_prices, "minimum_variance", constraints=requested,
                      expected_returns={"method": "custom", "annual_returns": {"SPY": .02, "IEF": .09}})
    for point in [result, *result["frontier"]]:
        w = point["weights"]
        assert .4 - 1e-7 <= w["SPY"] <= .55 + 1e-7
        assert .1 - 1e-7 <= w["IEF"] <= .6 + 1e-7
        assert (abs(w["SPY"]-.5) + abs(w["IEF"]-.3) + .2)/2 <= .21 + 1e-7
    assert result["weights"]["SPY"] == pytest.approx(.55)
    assert result["asset_class_exposure"]["Equities"] == pytest.approx(.55)
    assert result["turnover"] == pytest.approx(.2)


@pytest.mark.parametrize("method", ["minimum_variance", "mean_variance", "risk_parity",
                                     "maximum_diversification", "minimum_cvar"])
def test_zero_turnover_fixes_existing_holdings(diagonal_prices, method):
    constraints = {"previous_weights": {"SPY": .6, "IEF": .4}, "max_turnover": 0.}
    result = optimize(diagonal_prices, method, constraints=constraints)
    assert result["weights"] == pytest.approx({"SPY": .6, "IEF": .4})
    assert result["turnover"] == pytest.approx(0)
    if method == "risk_parity":
        assert result["diagnostics"]["max_risk_budget_error"] > .1
        assert any("not attained" in warning for warning in result["diagnostics"]["warnings"])


def test_equal_weights_require_feasibility_and_infeasible_bounds_fail(diagonal_prices):
    with pytest.raises(ValueError, match="equal weights"):
        optimize(diagonal_prices, "equal_weight", constraints={"asset_weights": {"SPY": {"maximum": .4}}})
    with pytest.raises(ValueError, match="infeasible"):
        optimize(diagonal_prices, "minimum_variance", constraints={"default_weight": {"maximum": .4}})
    with pytest.raises(ValueError, match="exactly the selected assets"):
        optimize(diagonal_prices, "mean_variance", expected_returns={"method": "custom", "annual_returns": {"SPY": .03}})


def test_one_asset_and_zero_return_frontier(diagonal_prices):
    result = optimize(diagonal_prices[["SPY"]], "risk_parity", expected_returns={"method": "zero"})
    assert result["weights"] == {"SPY": 1.}
    assert len(result["frontier"]) == 1
    assert result["expected_return"] == 0.


@pytest.mark.parametrize("covariance", ["sample", "rolling", "ewma", "ledoit_wolf"])
def test_optimizer_api_to_existing_risk_api_with_bundled_data(monkeypatch, tmp_path, covariance):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    request = {"assets": ["SPY", "IEF"], "method": "minimum_variance", "covariance": covariance,
               "estimation_window": 20, "benchmark": "SPY", "confidence": .975,
               "constraints": {"default_weight": {"minimum": .1}}}
    with TestClient(app) as client:
        response = client.post("/api/portfolio/optimize", json=request)
        assert response.status_code == 200, response.text
        optimized = response.json()
        risk_response = client.post("/api/risk", json={
            "weights": optimized["weights"], "covariance": covariance, "estimation_window": 20,
            "benchmark": "SPY", "confidence": optimized["confidence"],
        })
        frontier = client.post("/api/portfolio/efficient-frontier", json=request)
    assert risk_response.status_code == 200, risk_response.text
    assert frontier.status_code == 200, frontier.text
    assert frontier.json()["frontier"] == optimized["frontier"]
    risk = risk_response.json()
    assert risk["metadata"]["dataset_id"] == optimized["metadata"]["dataset_id"]
    assert risk["metrics"]["annualized_volatility"] == pytest.approx(optimized["annualized_volatility"])
    assert risk["metrics"]["historical_es"] == pytest.approx(optimized["historical_es"])
    assert risk["metrics"]["beta"] == pytest.approx(optimized["benchmark"]["beta"])


def test_api_infeasibility_contract(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    with TestClient(app) as client:
        response = client.post("/api/portfolio/optimize", json={"assets": ["SPY", "IEF"],
                               "constraints": {"asset_classes": {"Equities": {"minimum": .8},
                                                                "Fixed income": {"minimum": .8}}}})
        missing_holdings = client.post("/api/portfolio/optimize", json={"assets": ["SPY"],
                                       "constraints": {"max_turnover": .1}})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "PORTFOLIO_OPTIMIZATION_FAILED"
    assert missing_holdings.status_code == 422


def test_zero_weight_risk_handoff_uses_invested_shrinkage_universe(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    request = {"assets": ["SPY", "IEF", "GLD"], "covariance": "ledoit_wolf", "estimation_window": 20,
               "constraints": {"asset_weights": {"GLD": {"maximum": 0}}}}
    with TestClient(app) as client:
        optimized = client.post("/api/portfolio/optimize", json=request)
        assert optimized.status_code == 200, optimized.text
        allocation = optimized.json()
        risk = client.post("/api/risk", json={"weights": allocation["weights"],
                           "covariance": request["covariance"], "estimation_window": 20})
    assert risk.status_code == 200, risk.text
    assert allocation["weights"]["GLD"] == 0
    result = risk.json()
    assert set(result["risk_contributions"]) == {"SPY", "IEF"}
    assert result["metrics"]["annualized_volatility"] != pytest.approx(allocation["annualized_volatility"])
