from datetime import date, datetime, timezone
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.research import benchmark_routes, replay_jobs, walkforward
from app.research.benchmarks import Benchmark, REGISTRY, paired, policy, solve
from app.research.walkforward import Config, Context, State, _replay
from test_research_dataset import prices, frozen


def context(frame, universe="primary"):
    return Context(datetime(2017,12,29,tzinfo=timezone.utc),tuple(frame.columns),frame,
                   100*(1+frame).cumprod(),State(cash=1,nav=1,weights={},shares={},values={}),
                   Config(universe=universe),"fixture",None,pd.DataFrame(),(),())


def diagonal(vol):
    x = np.tile(np.vstack([np.diag(vol),-np.diag(vol)]),(10,1))
    return pd.DataFrame(x,index=pd.bdate_range(end="2017-12-29",periods=len(x)),
                        columns=["SPY","QQQ","IWM","IEF","TLT"][:len(vol)])


def test_equal_and_membership():
    for n in (4,5):
        c = context(diagonal([.01]*n))
        assert Benchmark("A").decide(c).weights == dict.fromkeys(c.assets,1/n)
    for n in (1,2,3):
        with pytest.raises(ValueError,match="infeasible"):
            Benchmark("A").decide(context(diagonal([.01]*n)))


@pytest.mark.parametrize("extended",[True,False])
def test_policy(extended):
    assets = ["SPY","IWM","IEF","TLT","GLD","VNQ"] + (["UUP"] if extended else [])
    weights = policy(assets,extended)
    assert weights["SPY"] == weights["IWM"] == (.225 if extended else .25)
    assert weights["TLT"] == weights["IEF"] == .175
    assert weights["GLD"] == .1 and weights["VNQ"] == .05
    assert weights.get("UUP",0) == (.05 if extended else 0)
    with pytest.raises(ValueError,match="unavailable"):
        policy(["SPY","IEF"],extended)


def test_training_analytic_and_singular():
    vol = np.array([.010,.011,.012,.011,.010])
    strategy = Benchmark("C")
    strategy.training_end = date(2017,12,29)
    target = strategy.decide(context(diagonal(vol)))
    expected = vol**-2
    np.testing.assert_allclose(list(target.weights.values()),expected/expected.sum(),atol=2e-6)
    panel = diagonal(vol)
    panel["TLT"] = panel["IEF"]
    singular = Benchmark("D").decide(context(panel))
    assert singular.calibration.rank == 4
    assert any("singular" in w for w in singular.warnings)


def test_diagonal_risk_budget_and_binding():
    for vol in ([.01,.011,.012,.011,.01],[.001,.02,.02,.02,.02]):
        frame = diagonal(vol)
        matrix = frame.cov()
        solution = solve(context(frame),frame,matrix,{"estimator":"sample","warnings":[]},True)
        w = np.array(list(solution["weights"].values()))
        inverse = 1/np.array(vol)
        if vol[0] == .01:
            np.testing.assert_allclose(w,inverse/inverse.sum(),atol=1e-6)
        else:
            assert w[0] == pytest.approx(.3)
            assert solution["diagnostics"]["max_risk_budget_error"] > .1
    with pytest.raises(ValueError,match="zero portfolio variance"):
        Benchmark("F").decide(context(diagonal([0.]*5)))


@pytest.mark.parametrize("code",["D","E","F"])
def test_selected_covariance_and_variance(code):
    panel = diagonal([.01,.012,.018,.02,.032])
    panel.iloc[4,1] = np.nan
    clean = panel.dropna().values
    target = Benchmark(code).decide(context(panel))
    centered = clean-clean.mean(axis=0)
    sample = centered.T@centered/(len(clean)-1)
    np.testing.assert_allclose(target.calibration.sample,sample,atol=1e-15)
    expected = sample
    if code != "D":
        empirical = centered.T@centered/len(clean)
        identity = np.eye(5)*np.trace(empirical)/5
        beta = sum(np.square(np.outer(x,x)-empirical).sum() for x in centered)/len(clean)**2
        alpha = min(1,beta/np.square(empirical-identity).sum())
        expected = (1-alpha)*empirical+alpha*identity
        assert target.calibration.shrinkage == pytest.approx(alpha)
    np.testing.assert_allclose(target.forecast,expected,atol=1e-15)
    w = np.array(list(target.weights.values()))
    assert target.calibration.variance == pytest.approx(w@expected@w)
    if code == "F":
        shares = w*(expected@w)/(w@expected@w)
        assert target.objective == pytest.approx(np.square(shares-.2).sum())
        assert target.calibration.concentration == pytest.approx(shares@shares)
    else:
        assert target.objective == pytest.approx(w@expected@w)


@pytest.fixture(scope="module")
def pair(prices,tmp_path_factory):
    changed = prices.copy()
    changed.loc["2018-02-01":,"SPY"] *= 1.4
    changed.loc["2018-02-01","IEF"] = np.nan
    return [frozen(frame,tmp_path_factory.mktemp("benchmark"))[2] for frame in (prices,changed)]


@pytest.mark.parametrize("code",REGISTRY)
def test_future_observation_and_fill_mutation(code,pair):
    a,b = [_replay(r,Config(through=date(2018,3,6)),Benchmark(code)) for r in pair]
    assert a.decisions[:2] == b.decisions[:2]
    assert all(d.target for d in a.decisions)
    assert a.executions[1].actual == date(2018,2,1)
    assert b.executions[1].actual == date(2018,2,2)
    assert a.executions[1].target == b.executions[1].target
    if code == "C":
        assert a.decisions[0].target.calibration.observations == 504
        assert all(d.target == a.decisions[0].target for d in a.decisions+b.decisions)
    if code == "EB":
        assert all(x.target == {"SPY":.6,"IEF":.4} for x in a.executions)
    if code in ("D","E","F"):
        assert a.decisions[-1].target.forecast != b.decisions[-1].target.forecast
        assert a.decisions[-1].target.calibration.observations == 252
    if code == "A":
        assert a.executions[1].turnover > 0


def test_pairing_and_solver_failure(pair,monkeypatch):
    config = Config(through=date(2018,2,5))
    a = _replay(pair[0],config,Benchmark("A"))
    e = _replay(pair[0],config,Benchmark("E"))
    assert paired([a,e])["coverage"] == 1
    for other in [_replay(pair[0],config,Benchmark("EB")),_replay(pair[1],config,Benchmark("E"))]:
        with pytest.raises(ValueError):
            paired([a,other])
    def fail(*args,**kwargs):
        raise ValueError("solver did not converge")
    monkeypatch.setattr("app.research.benchmarks.solve",fail)
    failed = _replay(pair[0],config,Benchmark("E"))
    assert paired([a,failed])["inconclusive"]
    assert all(d.failure and not d.target for d in failed.decisions)


def test_api(pair,monkeypatch):
    for module in (walkforward,replay_jobs):
        monkeypatch.setattr(module,"frozen_reader",lambda:pair[0])
    with TestClient(app) as client:
        base = "/api/benchmarks"
        assert len(client.get(base).json()) == 7
        for body in ({"strategy":"R3"},{"strategy":"E","config":{"through":"2022-01-03"}},
                     {"strategy":"E","config":{"partition":"quarantined"}}):
            assert client.post(base+"/jobs",json=body).status_code == 422
        body = {"strategy":"E","config":{"through":"2018-02-05"}}
        assert client.post(base+"/validate",json=body).status_code == 200
        response = client.post(base+"/jobs",json=body)
        assert response.status_code == 202
        ident = response.json()["id"]
        benchmark_routes.jobs.lookup(ident)["future"].result(timeout=20)
        status = client.get(base+"/jobs/"+ident).json()
        result = client.get(status["result_reference"]).json()
        assert result["decisions"][0]["target"]["calibration"]["estimator"] == "ledoit_wolf"
        assert result["executions"][0]["actual"] == "2018-01-02"


@pytest.mark.parametrize("code",["A","B","C","D","E","F"])
def test_extended_quarterly(code,pair):
    model = pair[0].plan.model.model_copy(update={"rebalance":"quarterly"})
    result = _replay(pair[0],Config(through=date(2018,4,4),universe="extended",model=model),Benchmark(code))
    assert len(result.executions) == 2
    for d in result.decisions:
        assert len(d.assets) == 16 and tuple(d.target.weights) == d.assets
        assert sum(d.target.weights.values()) == pytest.approx(1)
        assert min(d.target.weights.values()) >= 0
        assert max(d.target.weights.values()) <= .30+1e-12


def test_eb_independent_eligibility_and_monthly(prices,tmp_path):
    panel = prices.copy()
    panel.loc["2018-01-31","VNQ"] = np.nan
    reader = frozen(panel,tmp_path)[2]
    result = _replay(reader,Config(through=date(2018,2,5)),Benchmark("EB"))
    assert result.executions[1].target == {"SPY":.6,"IEF":.4}
    model = reader.plan.model.model_copy(update={"rebalance":"quarterly"})
    with pytest.raises(ValueError,match="monthly"):
        _replay(reader,Config(model=model),Benchmark("EB"))


def test_excluded_assets_do_not_change_shrinkage(prices,tmp_path):
    changed = prices.copy()
    changed.loc["2016":"2017","UUP"] *= 10
    a,b = [_replay(frozen(p,tmp_path)[2],Config(through=date(2018,1,5)),Benchmark("E"))
           for p in (prices,changed)]
    assert a.decisions == b.decisions
    assert a.configuration_hash != b.configuration_hash


def test_infeasible_policy_cap():
    frame = diagonal([.01]*4)
    frame.columns = ["SPY","IEF","GLD","VNQ"]
    with pytest.raises(ValueError,match="infeasible"):
        Benchmark("B").decide(context(frame))
