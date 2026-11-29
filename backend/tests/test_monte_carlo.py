"""Analytical, distributional, leakage and API checks for Monte Carlo risk."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scipy.stats import norm

from app.config import settings
from app.main import app
from app.portfolio.optimizer import PortfolioOptimizer
from app.portfolio.schemas import OptimizationRequest
from app.risk.tail import estimate_tail
from app.simulation import routes
from app.simulation.engine import calibrate, simulate
from app.simulation.models import (
    covariance_factor, eligible_block_starts, gaussian, historical_bootstrap, student_t,
)
from app.simulation.paths import maximum_drawdowns, portfolio_paths
from app.simulation.schemas import SimulationRequest
from app.simulation.statistics import convergence, tail


@pytest.fixture
def prices():
    rng = np.random.default_rng(91)
    returns = rng.normal(size=(440, 3)) @ np.array([[.02, .004, -.006], [0., .007, .003], [0., 0., .013]])
    levels = np.vstack([np.ones(3), np.cumprod(1+returns, axis=0)])*100
    return pd.DataFrame(levels, columns=["SPY", "IEF", "GLD"], index=pd.bdate_range("2023-01-02", periods=len(levels)))


def run(prices, request):
    calibrated = calibrate(prices, "Test fixture", request, require_covariance=request.model != "bootstrap")
    outcome = simulate(request, calibrated, request.model)
    outcome["metadata"].pop("elapsed_ms")
    return outcome


@pytest.mark.parametrize("model", ["gaussian", "student_t", "bootstrap"])
def test_seed_reproducible_and_prefix_is_nested(prices, model):
    request = SimulationRequest(weights={"SPY": .6, "IEF": .4}, simulations=2000, horizon=10, model=model,
                                bootstrap_method="moving_block", seed=17)
    first = run(prices, request)
    assert first == run(prices, request)
    assert first["metrics"] != run(prices, request.model_copy(update={"seed": 29}))["metrics"]
    prefix = run(prices, request.model_copy(update={"simulations": 1000}))
    assert first["convergence"][0] == prefix["convergence"][0]
    assert first["convergence"][-1]["var"] == first["metrics"]["var"]["estimate"]
    assert first["convergence"][-1]["expected_shortfall"] == first["metrics"]["expected_shortfall"]["estimate"]


@pytest.mark.parametrize("student", [False, True])
def test_parametric_sample_moments(student):
    mean = np.array([.001, -.002])
    covariance = np.array([[.0004, .00016], [.00016, .0009]])
    rng, radial = np.random.default_rng(8), np.random.default_rng(27)
    n = 90_000
    factor = covariance_factor(covariance)
    values = (student_t(rng, radial, n, 1, mean, factor, 10) if student else gaussian(rng, n, 1, mean, factor))[:, 0]
    np.testing.assert_array_less(abs(values.mean(axis=0)-mean), 5*np.sqrt(np.diag(covariance)/n))
    measured = np.cov(values.T)
    # Gaussian covariance CLT; Student-t fourth moments increase uncertainty.
    inflation = np.sqrt(1.6) if student else 1.
    standard_error = np.sqrt((np.outer(np.diag(covariance), np.diag(covariance)) + covariance**2)/n)
    np.testing.assert_array_less(abs(measured-covariance), 5*inflation*standard_error)


def test_covariance_factor_handles_singular_zero_and_indefinite():
    covariance = np.array([[.02, .02, 0], [.02, .02, 0], [0, 0, 0]])
    factor = covariance_factor(covariance)
    np.testing.assert_allclose(factor@factor.T, covariance, atol=1e-15)
    draws = gaussian(np.random.default_rng(21), 20, 2, np.zeros(3), factor)
    np.testing.assert_array_equal(draws[:, :, 0], draws[:, :, 1])
    np.testing.assert_array_equal(draws[:, :, 2], 0)
    with pytest.raises(ValueError, match="positive semidefinite"):
        covariance_factor(np.array([[1., 2.], [2., 1.]]))


def test_portfolio_rebalancing_and_drawdown_reference():
    draws = np.array([[[.2, 0.], [-.1, .1], [.3, -.1]]])
    weights = np.array([.5, .5])
    buy_hold = [.5*1.2+.5, .5*(1.2*.9+1.1), .5*(1.2*.9*1.3+1.1*.9)]
    np.testing.assert_allclose(portfolio_paths(draws, weights).ravel(), buy_hold)
    np.testing.assert_allclose(portfolio_paths(draws, weights, 1).ravel(), [1.1, 1.1, 1.21])
    np.testing.assert_allclose(portfolio_paths(draws, weights, 2).ravel(), [1.1, 1.09, 1.199])
    np.testing.assert_allclose(maximum_drawdowns(np.array([[.9, .98, .81, 1.1], [1.1, .88, .99, 1.3]])), [.19, .2])
    with pytest.raises(ValueError, match="invalid"):
        portfolio_paths(np.array([[[-1., .2]]]), weights)


def test_iid_and_moving_block_bootstrap_preserve_vectors_and_gaps():
    historical = np.array([[1., 10.], [2., 20.], [3., 30.], [np.nan, 40.], [5., 50.], [6., 60.]])
    np.testing.assert_array_equal(eligible_block_starts(historical, 2), [0, 1, 4])
    np.testing.assert_array_equal(eligible_block_starts(historical, 3), [0])
    for length in (1, 2):
        draws = historical_bootstrap(np.random.default_rng(47), 300, 5, historical, length,
                                     eligible_block_starts(historical, length))
        assert draws.shape == (300, 5, 2)
        np.testing.assert_array_equal(draws[:, :, 0]*10, draws[:, :, 1])
        assert np.isfinite(draws).all()
        if length == 2:
            np.testing.assert_array_equal(draws[:, [1, 3], 0]-draws[:, [0, 2], 0], 1.)


def test_tail_fractional_mass_and_constant_distribution():
    losses = np.repeat(np.linspace(.2, -.3, 10), 100)
    var, es = tail(losses, .95)
    assert var["estimate"] == pytest.approx(.2)
    assert es["estimate"] == pytest.approx(.2)
    var, es = tail(losses, .90)
    assert var["estimate"] == pytest.approx(.2-(.5/9))
    assert es["estimate"] == pytest.approx(.2)
    zero = convergence(np.zeros(3000), .99)
    assert [v["simulations"] for v in zero] == [1000, 2000, 3000]
    assert all(v["var_interval_95"] == (0., 0.) and v["expected_shortfall"] == 0 for v in zero)


def test_monte_carlo_gaussian_agrees_with_phase_three_one_period_var(prices):
    request = SimulationRequest(weights={"SPY": .65, "IEF": .35}, simulations=45_000, horizon=1, confidence=.975)
    output = run(prices, request)
    historical = prices[["SPY", "IEF"]].pct_change().tail(request.estimation_window) @ pd.Series(request.weights)
    analytical = estimate_tail(historical, request.confidence, 1, "gaussian")
    v, es = output["metrics"]["var"], output["metrics"]["expected_shortfall"]
    z = norm.ppf(request.confidence)
    theoretical_se = historical.std() * np.sqrt(request.confidence*(1-request.confidence)/request.simulations) / norm.pdf(z)
    assert v["estimate"] == pytest.approx(analytical["var"], abs=5*theoretical_se)
    assert es["estimate"] == pytest.approx(analytical["expected_shortfall"], abs=5*es["standard_error"])
    assert output["metrics"]["monetary_var"] == pytest.approx(v["estimate"]*request.notional)
    assert len(output["paths"]["sample_paths"]) == 8


@pytest.mark.parametrize("method", ["gaussian", "student_t", "bootstrap"])
def test_point_in_time_calibration_and_simulated_outputs_ignore_future(prices, method):
    cutoff = prices.index[-30]
    changed = prices.copy()
    changed.loc[changed.index > cutoff, "SPY"] *= 100
    request = SimulationRequest(weights={"SPY": .6, "IEF": .4}, simulations=1000, horizon=4,
                                as_of=cutoff.date(), model=method, seed=11)
    expected = run(prices.loc[:cutoff], request)
    assert run(prices, request) == run(changed, request) == expected
    assert expected["metadata"]["estimation_end"] == cutoff


@pytest.mark.parametrize("method", ["equal_weight", "minimum_variance", "mean_variance", "risk_parity",
                                    "maximum_diversification", "minimum_cvar"])
def test_optimized_portfolio_reuses_phase_one_weights_and_covariance(prices, method):
    cutoff = prices.index[-60].date()
    request = SimulationRequest(optimizer={"assets": ["SPY", "IEF", "GLD"], "method": method},
                                simulations=1000, horizon=2, covariance="ledoit_wolf", as_of=cutoff)
    result = run(prices, request)
    inputs = OptimizationRequest(assets=["SPY", "IEF", "GLD"], method=method, return_frequency="daily",
                                 estimation_window=request.estimation_window, covariance="ledoit_wolf")
    optimizer = PortfolioOptimizer(prices.loc[:pd.Timestamp(cutoff)], "Test fixture", inputs)
    reference = optimizer.optimize(include_frontier=False)
    assert result["metadata"]["weights"] == reference["weights"]
    assert result["metadata"]["covariance_details"] == reference["metadata"]["covariance"]
    assert result["metadata"]["calibration_assets"] == inputs.assets


@pytest.mark.parametrize("changes", [
    {"simulations": 999}, {"simulations": 100_001}, {"horizon": 0}, {"horizon": 253},
    {"degrees_of_freedom": 2}, {"seed": -1}, {"confidence": .96}, {"block_length": 1},
    {"strategy": "periodic"}, {"weights": {"SPY": .7}}, {"calibration_assets": ["IEF"]},
    {"notional": 0}, {"rebalance_interval": 1}, {"loss_threshold": 1.1},
])
def test_invalid_parameters(changes):
    with pytest.raises(ValueError):
        SimulationRequest(**({"weights": {"SPY": 1}} | changes))


def test_insufficient_history_and_contiguous_blocks(prices):
    request = SimulationRequest(weights={"SPY": 1.}, simulations=1000, horizon=2)
    with pytest.raises(ValueError, match="20 complete"):
        run(prices.iloc[:19], request)
    method = request.model_copy(update={"model": "bootstrap", "bootstrap_method": "moving_block", "block_length": 40})
    with pytest.raises(ValueError, match="contiguous"):
        run(prices.iloc[:35], method)
    monthly = prices.resample("ME").last()
    with pytest.raises(ValueError, match="daily returns"):
        run(monthly, request)


def test_zero_volatility_and_metadata(prices):
    prices = prices.assign(SPY=100.)
    request = SimulationRequest(weights={"SPY": 1.}, simulations=1000, horizon=14, notional=500.)
    result = run(prices, request)
    metrics = result["metrics"]
    for value in ("var", "expected_shortfall", "mean_return", "loss_probability"):
        assert metrics[value]["estimate"] == 0.
    assert metrics["median_terminal_value"] == 500.
    assert metrics["excess_kurtosis"] is None
    assert all(value == 500. for value in result["paths"]["percentiles"]["50"])


def test_endpoints_return_bounded_reproducible_summaries(monkeypatch, prices):
    monkeypatch.setattr(routes, "load_prices", lambda _: (prices, "Test fixture", None))
    client = TestClient(app)
    payload = {"weights": {"SPY": .7, "IEF": .3}, "simulations": 1000, "horizon": 4,
               "bootstrap_method": "moving_block", "block_length": 3, "as_of": "2024-04-01"}
    results = {}
    for path in ("run", "compare", "distributions", "paths", "convergence"):
        response = client.post(f"/api/simulation/{path}", json=payload)
        assert response.status_code == 200, response.text
        results[path] = response.json()
    primary = results["run"]
    assert primary["paths"] == results["paths"]["paths"]
    assert primary["convergence"] == results["convergence"]["convergence"]
    assert primary["distributions"] == results["distributions"]["distributions"]
    assert all(sum(v["counts"]) == 1000 for v in primary["distributions"].values())
    modeled = results["compare"]["models"]
    assert modeled["gaussian"]["metrics"] == primary["metrics"]
    assert modeled["bootstrap"]["metadata"]["covariance_estimator"] is None
    assert modeled["bootstrap"]["metadata"]["model_parameters"]["block_length"] == 3
    assert primary["metadata"]["estimation_end"] <= payload["as_of"]
    rejected = client.post("/api/simulation/compare", json={**payload, "expected_returns": {"method": "zero"}})
    assert rejected.status_code == 422


def test_live_cache_optional_smoke(monkeypatch):
    cache = settings.data_dir / "processed" / "prices.parquet"
    if not cache.exists():
        pytest.skip("Daily market cache absent")
    monkeypatch.setattr(settings, "data_dir", cache.parent.parent)
    response = TestClient(app).post("/api/simulation/run", json={
        "optimizer": {"assets": ["SPY", "IEF", "GLD"], "method": "risk_parity"},
        "simulations": 2500, "horizon": 21, "model": "student_t"})
    assert response.status_code == 200, response.text
    assert response.json()["metadata"]["optimization_method"] == "risk_parity"


def test_shared_selected_universe_matches_optimizer_and_risk_covariance(prices, monkeypatch):
    from app.risk import routes as risk_routes
    from app.portfolio import routes as optimizer_routes

    for module in (routes, risk_routes, optimizer_routes):
        monkeypatch.setattr(module, "load_prices", lambda _: (prices, "Daily calibration fixture", None))
    client = TestClient(app)
    selection = ["SPY", "IEF", "GLD"]
    assumptions = {"covariance": "ledoit_wolf", "estimation_window": 252, "confidence": .975}
    optimization = client.post("/api/portfolio/optimize", json={
        **assumptions, "assets": selection, "constraints": {"asset_weights": {"GLD": {"maximum": 0}}}})
    assert optimization.status_code == 200, optimization.text
    optimized = optimization.json()
    inputs = {**assumptions, "weights": optimized["weights"], "calibration_assets": selection}
    risk = client.post("/api/risk", json=inputs)
    simulation = client.post("/api/simulation/run", json={**inputs, "simulations": 45_000, "horizon": 1})
    assert risk.status_code == simulation.status_code == 200
    risk, simulation = risk.json(), simulation.json()
    assert risk["covariance"] == optimized["metadata"]["covariance"] == simulation["metadata"]["covariance_details"]
    assert risk["metrics"]["annualized_volatility"] == pytest.approx(optimized["annualized_volatility"])
    empirical_sd = simulation["metrics"]["standard_deviation"]
    assert empirical_sd*np.sqrt(252) == pytest.approx(optimized["annualized_volatility"], rel=.02)
    assert simulation["metadata"]["weights"]["GLD"] == 0.
