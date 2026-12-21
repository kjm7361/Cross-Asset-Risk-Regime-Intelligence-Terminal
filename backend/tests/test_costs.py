from datetime import date
from math import prod
from threading import Event

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.research import benchmark_routes, replay_jobs, walkforward
from app.research.costs import Proportional, RATES, account, sensitivity, turnover
from app.research.walkforward import Result, mark, trade
from test_conventional import pair
from test_research_dataset import prices, frozen
from test_walkforward import cash, replay


def test_analytical():
    a, b = {"A":.6,"B":.4}, {"B":.6,"A":.4}
    assert turnover(a,a) == 0
    assert turnover({"CASH":1},a) == turnover({"A":1},{"B":1}) == 1
    assert turnover(a,b) == pytest.approx(.2)
    assert turnover({"CASH":.5,"A":.5},{"A":1}) == .5
    model = Proportional()
    assert model.charge(1e6,turnover(a,b)) == pytest.approx(200)
    assert model.charge(1e6,1) == 1000
    assert model.charge(1e6,0) == 0
    state,_ = trade(cash(),a,{"A":10,"B":20},model)
    assert state.nav == pytest.approx(99.9)
    for move in (.3,1.,4.):
        assert mark(state,{"A":10*move,"B":20*move},date(2018,1,3)).weights == pytest.approx(a)


@pytest.mark.parametrize("k",[-1,1,10000,True,10.,float("nan"),float("inf"),"10"])
def test_strict_rates(k):
    with pytest.raises(ValueError):
        Proportional(bps=k)


@pytest.mark.parametrize("v",[-.1,1.1,np.nan,np.inf])
def test_invalid_inputs(v):
    with pytest.raises(ValueError):
        turnover({"A":v},{"B":1})
    with pytest.raises(ValueError):
        Proportional().charge(1,v)
    with pytest.raises(ValueError):
        Proportional().charge(v if v!=1.1 else 0,1)


def test_randomized_drift():
    rng = np.random.default_rng(19)
    for _ in range(100):
        w, target = rng.dirichlet(np.ones(5),2)
        p, q = np.exp(rng.normal(size=(2,5)))
        assets = list("ABCDE")
        state,_ = trade(cash(),dict(zip(assets,w)),dict(zip(assets,p)))
        drift = mark(state,dict(zip(assets,q)),date(2018,1,3))
        values = 100*w*q/p
        expected = values/values.sum()
        assert drift.nav == pytest.approx(values.sum())
        assert drift.weights == pytest.approx(dict(zip(assets,expected)))
        t = turnover(drift.weights,dict(reversed(list(zip(assets,target)))))
        assert 0 <= t <= 1
        assert t == pytest.approx(np.maximum(target-expected,0).sum())


@pytest.mark.parametrize("capital",[1e-8,1.,1e6])
def test_independent_share_path(prices,tmp_path,capital):
    panel = prices.copy()
    panel.loc["2018-01-02":"2018-02-05"] = 100
    panel.loc["2018-02-01":"2018-02-05","SPY"] = [210,231,231]
    result = sensitivity(replay(frozen(panel,tmp_path)[2],wealth=capital))
    assert Result.model_validate_json(result.model_dump_json()) == result
    assert len({s.configuration_hash for s in result.scenarios}) == 5
    last = float("inf")
    for s,k in zip(result.scenarios,RATES,strict=True):
        rate = k/10000
        shares = capital*(1-rate)/1100
        before = shares*1210
        t = 210/1210-1/11
        after = before*(1-rate*t)
        expected = after*(10/11+1.1/11)
        first, second = s.settlements
        assert first.fee == pytest.approx(capital*rate)
        assert second.turnover == pytest.approx(t)
        assert second.before == pytest.approx(before)
        assert second.sales-second.purchases == pytest.approx(second.fee,abs=capital*1e-12)
        assert s.net.nav/capital == pytest.approx(expected/capital)
        assert s.net.nav <= last
        last = s.net.nav
        assert s.net.nav/s.gross.nav == pytest.approx(prod(1-f.rate for f in s.settlements))
        assert s.balances[0].net_return is None
        assert s.balances[-3].net_return == pytest.approx(1.1*(1-rate*t)-1)
        assert s.balances[-2].net_return == pytest.approx(.1/11)
        assert s.paid == pytest.approx(capital*rate+before*rate*t)
        if k:
            assert s.terminal_difference > s.paid
        else:
            assert s.gross == s.net


def test_delay_gap_future_and_terminal(pair):
    a,b = [sensitivity(replay(r)) for r in pair]
    assert a.decisions[:2] == b.decisions[:2]
    for left,right in zip(a.scenarios,b.scenarios,strict=True):
        assert left.settlements[0] == right.settlements[0]
        assert left.balances[:-3] == right.balances[:-3]
        missing,resumed,_ = right.balances[-3:]
        assert missing.fee == 0 and missing.nav is None and missing.net_return is None
        assert resumed.net_return is None and resumed.gap_return is not None
        assert right.fills == 2 and right.delayed == 1
        assert resumed.fee == right.settlements[1].fee
        assert right.settlements[1].delay_sessions == 1
    terminal = account(replay(pair[0],"2018-02-01"),Proportional())
    assert terminal.fills == 1 and terminal.paid == pytest.approx(.001)
    assert terminal.balances[-1].fee == 0


def test_stale_order(prices,tmp_path):
    panel = prices.copy()
    panel.loc["2018-01-02":"2018-01-30","SPY"] = np.nan
    path = replay(frozen(panel,tmp_path)[2])
    s = account(path,Proportional())
    # The missing month also disqualifies a fresh target at the next signal.
    assert s.cancelled == s.failed == 1 and s.fills == 0
    assert s.paid == 0 and s.coverage < .95
    assert all(b.nav==1 and not b.fee for b in s.balances)
    with pytest.raises(ValueError,match="duplicate"):
        account(path.model_copy(update={"executions":path.executions*2}),Proportional())


def test_jobs(pair,monkeypatch):
    for module in (walkforward,replay_jobs):
        monkeypatch.setattr(module,"frozen_reader",lambda:pair[0])
    base = "/api/benchmarks"
    body = dict(strategy="E",config={"through":"2018-02-05"},sensitivity=True)
    with TestClient(app) as client:
        assert [v["bps"] for v in client.get(base+"/costs").json()] == list(RATES)
        for patch in ({"cost":{}},{"sensitivity":1},{"config":{"through":"2022-01-03"}},
                      {"strategy":"X"},{"dataset":"alternate"},{"sensitivity":False,"cost":{"bps":-1}}):
            assert client.post(base+"/jobs",json=body|patch).status_code == 422
        for patch,n in (({},5),({"cost":{},"sensitivity":False},1)):
            ident = client.post(base+"/jobs",json=body|patch).json()["id"]
            benchmark_routes.jobs.lookup(ident)["future"].result(timeout=20)
            result = client.get(f"{base}/jobs/{ident}/result").json()
            assert len(result["scenarios"]) == n
            assert result["scenarios"][-1]["paid"] > 0

        started,release = Event(),Event()
        original = replay_jobs.run
        def blocked(*args):
            started.set()
            assert release.wait(10)
            return original(*args)
        monkeypatch.setattr(replay_jobs,"run",blocked)
        ident = client.post(base+"/jobs",json=body).json()["id"]
        url = f"{base}/jobs/{ident}"
        try:
            assert started.wait(5)
            assert client.delete(url).json()["cancel_requested"]
        finally:
            release.set()
        benchmark_routes.jobs.lookup(ident)["future"].result(timeout=20)
        assert client.get(url).json()["status"] == "cancelled"
        assert client.get(url+"/result").status_code == 409
