from fastapi.testclient import TestClient
import numpy as np
import pandas as pd
from app.main import app

client = TestClient(app)
def test_dashboard_is_computed():
    data = client.get("/api/dashboard").json()
    assert data["observations"] > 0
    assert data["source_kind"] == "real_historical"
    assert len(data["normalized_prices"]["SPY"]) > 3

def test_weights_must_sum_to_one():
    assert client.post("/api/risk", json={"weights":{"SPY":.4}}).status_code == 422

def test_phase3_risk_endpoint_contract():
    response=client.post("/api/risk",json={"weights":{"SPY":.6,"IEF":.4},"confidence":.99,"horizon":5,
        "estimation_window":252,"benchmark":"SPY"})
    assert response.status_code==200
    data=response.json(); metrics=data["metrics"]
    assert {"annualized_volatility","historical_var","gaussian_var","historical_es","gaussian_es","max_drawdown",
            "rolling_volatility","sharpe_ratio","sortino_ratio","tracking_error","beta"}<=set(metrics)
    assert np.isclose(sum(x["percent"] for x in data["risk_contributions"].values()),1)
    assert data["losses_positive"] is True

def test_phase3_backtest_endpoint_and_validation(monkeypatch):
    from app.risk import routes
    days = pd.bdate_range("2020-01-01", periods=320)
    rng = np.random.default_rng(23)
    fixture = pd.DataFrame({"SPY": 100 * np.exp(rng.normal(0, .01, len(days)).cumsum())}, index=days)
    monkeypatch.setattr(routes, "load_prices", lambda _: (fixture, "Synthetic API fixture", None))
    response=client.post("/api/risk/backtest",json={"weights":{"SPY":1},"confidence":.95,"method":"historical",
        "estimation_window":252,"horizon":1})
    assert response.status_code==200 and response.json()["result"]["available"] is True
    assert client.post("/api/risk",json={"weights":{"SPY":1},"confidence":.975}).status_code==200
    assert client.post("/api/risk",json={"weights":{"SPY":1},"confidence":.96}).status_code==422

def test_milestone2_endpoints_have_structured_results():
    assert client.get("/api/datasets/current").status_code == 200
    assert client.get("/api/dependencies/covariance?window=20").status_code == 200
    network=client.get("/api/dependencies/network?window=20&threshold=.5").json()
    assert "nodes" in network and "warning" in network



def test_all_risk_analysis_routes_support_bundled_historical_prices(tmp_path, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    payload = {"weights": {"SPY": .6, "IEF": .4}, "benchmark": {"SPY": .8, "IEF": .2},
               "confidence": .975, "estimation_window": 20, "rolling_window": 5, "notional": 500_000}
    contracts = {
        "": "metrics", "/var": "estimates", "/expected-shortfall": "estimates",
        "/contributions": "decomposition", "/rolling": "rolling", "/drawdown": "drawdown",
        "/benchmark": "benchmark", "/covariance-comparison": "models", "/sensitivity": "difference",
    }
    responses = {}
    for suffix, field in contracts.items():
        request = payload if suffix != "/sensitivity" else {
            **payload, "scenario": {"weights": {"SPY": .7, "IEF": .3}, "concentration_power": 2,
                                    "volatility_multipliers": {"SPY": 1.2}, "covariance": "ledoit_wolf",
                                    "confidence": .99, "estimation_window": 21}}
        response = client.post(f"/api/risk{suffix}", json=request)
        assert response.status_code == 200, response.text
        data = response.json()
        assert field in data
        assert data["metadata"]["return_frequency"] == "monthly"
        assert data["metadata"]["dataset_id"].startswith("ds_")
        assert data["metadata"]["analysis"] == "descriptive"
        responses[suffix] = data

    assert set(responses["/var"]["estimates"]) == {"historical", "gaussian", "cornish_fisher", "ewma_historical"}
    assert set(responses["/expected-shortfall"]["estimates"]) == {"historical", "gaussian", "ewma_historical"}
    assert all(model["covariance"]["estimator"] == method
               for method, model in responses["/covariance-comparison"]["models"].items())
    scenario = responses["/sensitivity"]
    assert scenario["difference"]["annualized_volatility"] == (
        scenario["modified"]["annualized_volatility"] - scenario["baseline"]["annualized_volatility"])
    assert scenario["difference"]["hhi"] > 0
    assert scenario["metadata"]["confidence"] == .99
    assert scenario["metadata"]["observations"] == 21


def test_risk_routes_report_unavailable_data_and_invalid_inputs(tmp_path, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    payload = {"weights": {"SPY": 1}}
    unavailable = client.post("/api/risk/var", json={**payload, "horizon": 50}).json()
    assert unavailable["estimates"]["historical"]["var"] is None
    assert unavailable["estimates"]["historical"]["horizon_observations"] == 0
    assert unavailable["metadata"]["warnings"]
    assert client.post("/api/risk", json={**payload, "return_frequency": "daily"}).status_code == 422
    assert client.post("/api/risk", json={**payload, "benchmark": "UNKNOWN"}).status_code == 422
    assert client.post("/api/risk/benchmark", json=payload).status_code == 422
    assert client.post("/api/risk/sensitivity", json={
        **payload, "scenario": {"volatility_multipliers": {"UNKNOWN": 1.2}}
    }).status_code == 422

    response = client.post("/api/risk/backtest", json={
        "weight_history": [{"as_of": "2020-01-01", "weights": {"SPY": 1}}],
        "estimation_window": 20, "horizon": 2, "method": "gaussian"})
    assert response.status_code == 200
    data = response.json()
    assert data["metadata"]["analysis"] == "out_of_sample"
    assert not data["result"]["available"]
    assert data["result"]["mode"] == "historical_weights"
    assert data["result"]["observations"] == len(data["result"]["series"]) > 0
    assert client.post("/api/risk/backtest", json={
        **payload, "weight_history": [{"as_of": "2020-01-01", "weights": {"SPY": 1}}]
    }).status_code == 422


def test_covariance_volatility_shock_preserves_selected_shrinkage_model(tmp_path, monkeypatch):
    from app.config import settings
    from app.data_engine import bundled_prices
    from app.risk.inputs import prepare_returns
    from sklearn.covariance import LedoitWolf

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    prices, _ = bundled_prices()
    returns, _, annual = prepare_returns(prices, {"SPY", "IEF"}, "native")
    matrix = LedoitWolf().fit(returns[["SPY", "IEF"]].tail(20)).covariance_
    w = np.array([.6, .4])
    shock = np.diag([1.5, 1])
    expected = np.sqrt(annual * (w @ shock @ matrix @ shock @ w))
    response = client.post("/api/risk/sensitivity", json={
        "weights": {"SPY": .6, "IEF": .4}, "estimation_window": 20, "covariance": "ledoit_wolf",
        "scenario": {"volatility_multipliers": {"SPY": 1.5}},
    })
    assert response.status_code == 200, response.text
    assert np.isclose(response.json()["modified"]["annualized_volatility"], expected)
