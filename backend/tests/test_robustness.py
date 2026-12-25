from time import perf_counter
from threading import Event
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.research import robust_routes
from app.research.selection import generate, choose, screen
from app.research.stability import entropy, duration, covariance, ess
from app.research.policy import load_plan
from app.research.walkforward import ROOT
from app.research.robust_paths import comparator
from app.research.benchmarks import validate_config

plan = load_plan(ROOT/"research/configs/m4-phase1-design-v1.json")
search = plan.search


def test_registry():
    specs,skips = generate(plan)
    assert generate(plan)==(specs,skips)
    assert len(set(s.key for s in specs))==len(specs)==21
    assert all(r["reason"]=="duplicate" for r in skips)
    assert [s.value for s in specs[:10]]==[None,3,4,5,756,1260,126,504,"quarterly","quarterly"]
    assert len(generate(plan.model_copy(update={"search":search.model_copy(update={"candidate_limit":3})}))[0])==3
    assert sum(s.eligible_family for s in specs)==17
    for s in specs:
        e = comparator(s)
        assert e.max_weight==s.config.max_weight
        assert e.model.rebalance==s.config.model.rebalance
        assert e.model.covariance_sessions==s.config.model.covariance_sessions
        if s.config.model.turnover_penalty:
            assert not s.eligible_family
            with pytest.raises(ValueError):
                validate_config("R3",s.config,plan)
        if s.code=="R4":
            assert not s.eligible_family


def row(name="a",loss=1,turnover=1,states=2):
    return dict(key=name,loss={i:loss for i in range(20)},states=states,turnover=turnover,
                coverage=.95,forecast_coverage=.95,family=True,feasible=True,fallback=.1,excess=.1,reasons=[])


@pytest.mark.parametrize("k,v",[("family",False),("feasible",False),("fallback",.101),
                                ("coverage",.94),("forecast_coverage",.94),("excess",.10001)])
def test_screen(k,v):
    a = row()
    assert not screen(a,search)
    a[k] = v
    a["reasons"] = screen(a,search)
    assert a["reasons"] and choose([a],search)["selected"] is None


@pytest.mark.parametrize("x,y,winner",[(1,1.01,"b"),(1,1.0101,"a"),(0,0,"b"),(0,.0001,"a")])
def test_relative_ties(x,y,winner):
    pool = [row(loss=x),dict(row("b",y,.8),sharpe=999)]
    assert choose(pool,search)["selected"]==winner
    assert choose(pool[::-1],search)==choose(pool,search)


def test_dates():
    a,b = row(),row("b")
    a["loss"][0]=None
    assert choose([b,a],search)["selected"]=="a"
    b["states"]=1
    assert choose([a,b],search)["selected"]=="b"
    b["loss"][1]=None
    assert choose([a,b],search)["selected"] is None
    del b["loss"][1]
    with pytest.raises(ValueError):
        choose([a,b],search)


def test_probabilities():
    assert ess([2,1])==pytest.approx(1.8)
    assert entropy([.25]*4)==pytest.approx(1)
    assert entropy([0,1])==0
    assert duration([[1,0],[.25,.75]])==[None,4]
    assert duration([[1-1e-9,1e-9],[0,1]])[0]>1e8


@pytest.mark.parametrize("p",[[1],[.1,.5],[-1,2],[np.nan,0]])
def test_invalid(p):
    with pytest.raises(ValueError):
        entropy(p)


def test_covariance():
    x = covariance(2*np.eye(3),np.eye(3))
    assert x["relative"]==1 and x["rank"]==pytest.approx(3)
    assert x["condition"]==1 and x["minimum"]==x["maximum"]==2
    assert covariance(np.diag([1.,0]))["singular"]
    assert covariance(np.diag([1.,-1]))["psd_violation"]


@pytest.mark.parametrize("body",[dict(partition="quarantined"),dict(states=8),dict(grid=[]),dict(path="x")])
def test_api(body):
    with TestClient(app) as client:
        assert len(client.get("/api/robustness").json()["candidates"])==21
        assert client.post("/api/robustness/jobs",json=body).status_code==422


def test_cancel(monkeypatch):
    entered = Event()
    release = Event()
    def blocked(check,progress):
        entered.set()
        assert release.wait(5)
        check()
        raise AssertionError()
    monkeypatch.setattr(robust_routes.jobs,"identity",lambda:"test")
    monkeypatch.setattr(robust_routes,"evaluate",blocked)
    with TestClient(app) as client:
        url="/api/robustness/jobs"
        ident=client.post(url,json={}).json()["id"]
        try:
            assert entered.wait(5)
            t=perf_counter()
            assert client.delete(url+"/"+ident).json()["cancel_requested"]
        finally:
            release.set()
        robust_routes.jobs.lookup(ident)["future"].result(timeout=10)
        print("cancel",perf_counter()-t)
        assert client.get(url+"/"+ident).json()["status"]=="cancelled"
        assert client.get(url+"/"+ident+"/result").status_code==409
