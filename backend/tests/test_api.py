from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
def test_dashboard_is_computed():
    data = client.get("/api/dashboard").json()
    assert data["observations"] > 0
    assert data["source_kind"] == "real_historical"
    assert len(data["normalized_prices"]["SPY"]) > 3

def test_weights_must_sum_to_one():
    assert client.post("/api/risk", json={"weights":{"SPY":.4}}).status_code == 422

def test_milestone2_endpoints_have_structured_results():
    assert client.get("/api/datasets/current").status_code == 200
    assert client.get("/api/dependencies/covariance?window=20").status_code == 200
    network=client.get("/api/dependencies/network?window=20&threshold=.5").json()
    assert "nodes" in network and "warning" in network

