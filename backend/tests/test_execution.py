from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from time import monotonic, sleep
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.data_engine import dataset_identity, load_prices, write_parquet
from app.execution.cache import Cache
from app.execution.jobs import Context, Jobs
from app.main import app


class Number(BaseModel):
    value: int


def tool(endpoint):
    return SimpleNamespace(ident="test",route=SimpleNamespace(endpoint=endpoint,response_model=Number))


def await_state(manager, ident, state):
    deadline=monotonic()+3
    while monotonic()<deadline:
        with manager.lock:
            row=manager.view(manager.lookup(ident))
        if row["status"]==state:
            return row
        sleep(.005)
    pytest.fail(f"job did not enter {state}: {row}")


def test_cache_singleflight_invalidation_and_memory_budget():
    cache=Cache(4,max_entries=2)
    shared=Barrier(2)
    release=Event()
    def compute():
        shared.wait(timeout=2)
        assert release.wait(2)
        return b"ab"
    with ThreadPoolExecutor(2) as pool:
        first=pool.submit(cache.get,"a",compute,len)
        shared.wait(timeout=2)
        second=pool.submit(cache.get,"a",lambda:b"wrong",len)
        until=monotonic()+2
        while cache.metrics()["shared"]==0 and monotonic()<until:
            sleep(.005)
        cache.clear()
        assert cache.get("a",lambda:b"cd",len)==(b"cd","miss")
        release.set()
        assert first.result()==(b"ab","miss")
        assert second.result()==(b"ab","shared")
    assert cache.get("a",lambda:b"wrong",len)==(b"cd","hit")
    cache.get("b",lambda:b"efg",len)
    assert cache.metrics()["bytes"]==3
    expiring=Cache(4,ttl=0)
    assert expiring.get("key",lambda:b"a",len)==(b"a","miss")
    assert expiring.get("key",lambda:b"b",len)==(b"b","miss")


def test_dataset_read_cache_isolated_from_mutation_replacement_and_cutoff(tmp_path):
    path=tmp_path/"processed"
    path.mkdir()
    prices=pd.DataFrame({"SPY":[100.,102.,104.],"IEF":[100.,101.,102.]},index=pd.bdate_range("2020-01-02",periods=3))
    file=path/"prices.parquet"
    write_parquet(prices,file)
    signature=dataset_identity(tmp_path)
    subset=load_prices(tmp_path,columns=["SPY"],through=prices.index[1])[0]
    assert list(subset)==["SPY"] and len(subset)==2
    subset.iloc[-1,0]=900.
    assert load_prices(tmp_path,columns=["SPY"],through=prices.index[1])[0].iloc[-1,0]==102.
    prices.iloc[-1,0]=500.
    write_parquet(prices,file)
    assert dataset_identity(tmp_path)!=signature
    assert load_prices(tmp_path)[0].SPY.iloc[-1]==500.
    assert load_prices(tmp_path,columns=["SPY"],through=prices.index[1])[0].SPY.iloc[-1]==102.


def test_job_capacity_queued_cancellation_and_real_running_state():
    manager=Jobs(1,1,4096,3,30,lambda:"dataset")
    started,release=Event(),Event()
    def work(body):
        started.set()
        assert release.wait(2)
        return body
    try:
        running=manager.submit(tool(work),Number(value=1),Context(),"parent")
        assert started.wait(2)
        queued=manager.submit(tool(work),Number(value=2),Context(),"parent")
        with pytest.raises(HTTPException) as error:
            manager.submit(tool(work),Number(value=3),Context(),"parent")
        assert error.value.status_code==503
        assert manager.cancel(queued["id"])["status"]=="cancelled"
        state=manager.cancel(running["id"])
        assert state["status"]=="running" and state["cancel_requested"]
        release.set()
        assert await_state(manager,running["id"],"cancelled")["result_reference"] is None
    finally:
        release.set()
        manager.pool.shutdown()


def test_job_deadline_and_dataset_changes_fail_closed():
    signature=["before"]
    manager=Jobs(1,2,4096,.04,30,lambda:signature[0])
    try:
        slow=manager.submit(tool(lambda body:(sleep(.08),body)[1]),Number(value=1),Context(),"trace")
        state=await_state(manager,slow["id"],"failed")
        assert state["deadline_exceeded"] and state["error"]["code"]=="JOB_TIMEOUT"
        def changed(body):
            signature[0]="after"
            return body
        job=manager.submit(tool(changed),Number(value=2),Context(),"trace")
        assert await_state(manager,job["id"],"failed")["error"]["code"]=="DATASET_CHANGED"
    finally:
        manager.pool.shutdown()


def test_job_api_traces_typed_registry_and_seeded_equivalence():
    with TestClient(app) as client:
        tools={item["id"]:item for item in client.get("/api/tools").json()}
        assert "properties" in tools["risk.summary"]["input_schema"]
        assert "properties" in tools["simulation.run"]["output_schema"]
        bad=client.post("/api/jobs",json={"operation":"risk.summary","configuration":{"weights":{"SPY":2}}})
        assert bad.status_code==422 and bad.json()["detail"]["code"]=="INVALID_TOOL_INPUT"
        body={"weights":{"SPY":.6,"IEF":.4},"estimation_window":60}
        direct=client.post("/api/risk",json=body)
        payload={"operation":"risk.summary","configuration":body,"context":{"experiment_id":"test","attempt":2}}
        def submit_and_read():
            response=client.post("/api/jobs",json=payload)
            assert response.status_code==202,response.text
            row=response.json()
            assert row["parent_request_id"]==response.headers["X-Request-ID"]
            assert row["context"]["attempt"]==2
            deadline=monotonic()+3
            while monotonic()<deadline:
                row=client.get(f"/api/jobs/{row['id']}").json()
                if row["status"] in {"completed","failed"}:
                    break
                sleep(.01)
            assert row["status"]=="completed",row
            return row,client.get(row["result_reference"]).json()
        first, result=submit_and_read()
        second, repeated=submit_and_read()
        assert result["metrics"]==direct.json()["metrics"]
        assert repeated==result
        assert second["cache_status"]=="hit"
        trace=client.get("/api/execution/diagnostics").json()["events"]
        assert any(event["id"]==first["id"] and event["parent_request_id"]==first["parent_request_id"] for event in trace)
        assert client.delete("/api/execution/cache").status_code==200
        assert client.get(first["result_reference"]).status_code==200
        assert client.get("/api/jobs",params={"limit":1}).json()[0]["id"]==second["id"]


def test_concurrent_job_cache_keys_include_seed_horizon_cutoff_and_asset_order():
    manager=Jobs(2,4,4096,3,30,lambda:"dataset")
    class Calculation(BaseModel):
        value: int = 0
        seed: int = 42
        horizon: int = 5
        as_of: str = "2022-12-01"
        assets: tuple[str,...] = ("SPY","IEF")
    def result(body):
        return Number(value=body.seed+body.horizon)
    try:
        configurations=[Calculation(),Calculation(seed=10),Calculation(horizon=1),
                        Calculation(as_of="2020-01-01"),Calculation(assets=("IEF","SPY"))]
        jobs=[manager.submit(tool(result),config,Context(),"request")["id"] for config in configurations]
        for ident in jobs:
            assert await_state(manager,ident,"completed")["cache_status"]=="miss"
        assert manager.cache.metrics()["misses"]==5
        for ident,config in zip(jobs,configurations,strict=True):
            assert Number.model_validate_json(manager.records[ident]["result"]).value==config.seed+config.horizon
    finally:
        manager.pool.shutdown()
