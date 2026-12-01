"""Release acceptance paths using the local adjusted-close ETF cache."""
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

WEIGHTS = {"SPY": .6, "IEF": .4}
ASSETS = list(WEIGHTS)
CALIBRATION = {"assets": ASSETS, "as_of": "2025-12-31", "training_window": 1000, "estimation_window": 504}


@pytest.fixture
def client():
    with TestClient(app) as instance:
        yield instance


@pytest.fixture
def daily(client):
    data = client.get("/api/datasets/current").json()
    if "local cache" not in data["source"] or data["coverage"]["SPY"]["end"] < "2025-12-31":
        pytest.skip("Release workflow requires the daily ETF cache through 2025-12-31")
    return client


def post(client, route, body, status=200):
    response = client.post(route, json=body)
    assert response.status_code == status, response.text[:2000]
    return response


def test_portfolio_constraints_to_risk_and_seeded_path_models(daily):
    result = post(daily, "/api/portfolio/optimize", {
        "assets": ASSETS, "as_of": "2025-12-31", "return_frequency": "daily",
        "estimation_window": 252, "constraints": {"asset_weights": {"SPY": {"minimum": .20, "maximum": .40}}},
    }).json()
    weights = result["weights"]
    assert .20-1e-8 <= weights["SPY"] <= .40+1e-8
    base = {"weights": weights, "calibration_assets": ASSETS, "as_of": "2025-12-31", "estimation_window": 252,
            "return_frequency": "daily", "horizon": 5}
    risk = post(daily, "/api/risk", base).json()
    assert risk["metrics"]["annualized_volatility"] == pytest.approx(result["annualized_volatility"])
    assert risk["metadata"]["dataset_id"] == result["metadata"]["dataset_id"]
    del base["return_frequency"]
    for model, method in (("gaussian", "independent"), ("student_t", "independent"),
                          ("bootstrap", "independent"), ("bootstrap", "moving_block")):
        sim = post(daily, "/api/simulation/run", {**base, "simulations": 1000, "seed": 13,
                   "model": model, "bootstrap_method": method, "block_length": 3}).json()
        assert sim["metadata"]["weights"] == pytest.approx(weights)
        assert sim["metadata"]["dataset_id"] == risk["metadata"]["dataset_id"]
        assert sim["metadata"]["estimation_end"] == risk["metadata"]["estimation_end"]
        assert len(sim["paths"]["percentiles"]["50"]) == 6
        assert sim["metrics"]["expected_shortfall"]["estimate"] >= sim["metrics"]["var"]["estimate"]


def test_stress_comparison_reconciles_real_monetary_attribution(daily):
    response = post(daily, "/api/stress/compare", {
        "portfolios": [{"weights": WEIGHTS,"notional": 1000000}],
        "scenarios": [{"name": "COVID-19", "historical": {"scenario": "covid_2020"}},
                      {"name": "Direct", "shock": {"asset_shocks": {"SPY": -.2, "IEF": .02}}}],
    }).json()
    actual = {}
    for row in response["rows"]:
        result = row["result"]
        assert result and row["error"] is None
        actual[row["scenario"]] = result["monetary_pnl"]
        assert sum(asset["monetary_pnl"] for asset in result["assets"].values()) == pytest.approx(result["monetary_pnl"])
    assert actual["Direct"] == pytest.approx(-112000)


def test_regime_workflow_uses_one_timeline_and_reuses_allocated_weights(daily):
    transitions = post(daily, "/api/regime-risk/transitions", CALIBRATION).json()
    covariance = post(daily, "/api/regime-risk/covariance", CALIBRATION).json()
    allocation = post(daily, "/api/regime-risk/optimize", CALIBRATION).json()
    strategy = allocation["allocations"]["unconditional"]
    weights = strategy["weights"]
    risk = post(daily, "/api/regime-risk/risk", {**CALIBRATION, "weights": weights}).json()
    assert sum(transitions["filtered"]) == pytest.approx(1)
    assert risk["metadata"]["weights"] == pytest.approx(weights)
    for field in ("dataset_id", "model_version", "decision_timestamp", "estimation_start", "estimation_end"):
        assert len({x["metadata"][field] for x in (transitions, covariance, allocation, risk)}) == 1
    assert risk["unconditional"]["annualized_volatility"] == pytest.approx(strategy["annualized_volatility"])


def test_job_result_matches_direct_seed_and_has_a_parent_trace(daily):
    payload = {"weights": WEIGHTS, "as_of": "2025-12-31", "simulations": 1000, "seed": 83, "horizon": 5}
    direct = post(daily, "/api/simulation/run", payload).json()
    submitted = post(daily, "/api/jobs", {"operation": "simulation.run", "configuration": payload,
                       "context": {"experiment_id": "release-check", "tool_call_id": "simulation-1"}},status=202)
    row = submitted.json()
    assert row["status"] == "queued"
    assert row["parent_request_id"] == submitted.headers["X-Request-ID"]
    until = monotonic()+5
    while row["status"] in {"queued", "running"} and monotonic()<until:
        sleep(.02)
        row = daily.get(f"/api/jobs/{row['id']}").json()
    assert row["status"] == "completed", row
    result = daily.get(row["result_reference"]).json()
    for group in ("paths", "metrics", "sensitivity"):
        assert result[group] == direct[group]
    assert row["dataset_id"] == direct["metadata"]["dataset_id"]
    assert any(event.get("id")==row["id"] and event.get("parent_request_id")==row["parent_request_id"]
               for event in daily.get("/api/execution/diagnostics").json()["events"])


def test_monthly_fallback_provenance_and_daily_rejection(client, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    data = client.get("/api/datasets/current").json()
    assert "Bundled historical sample" in data["source"]
    assert len(data["dataset_sha256"]) == 64
    assert data["dataset_id"] == "ds_" + data["dataset_sha256"][:12]
    assert {"numpy","pandas","fastapi","hmmlearn"} <= data["software"].keys()
    summary = post(client, "/api/risk", {"weights": WEIGHTS, "return_frequency": "native"}).json()
    assert summary["metadata"]["return_frequency"] == "monthly"
    assert summary["metadata"]["dataset_id"] == data["dataset_id"]
    post(client, "/api/simulation/run", {"weights": WEIGHTS, "simulations": 1000}, status=422)


def test_openapi_and_tool_registry_use_the_same_model_contracts(client):
    api = client.get("/openapi.json").json()
    schemas = api["components"]["schemas"]
    tools = client.get("/api/tools").json()
    assert len(tools) == 12 and len({tool["id"] for tool in tools}) == 12
    assert all("input_schema" in tool and "output_schema" in tool for tool in tools)
    entry = next(tool for tool in tools if tool["id"]=="simulation.run")
    operation = api["paths"]["/api/simulation/run"]["post"]
    ref = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"].split("/")[-1]
    assert entry["input_schema"]["properties"].keys() == schemas[ref]["properties"].keys()
