from dataclasses import replace
from datetime import date
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.research import benchmark_routes, replay_jobs, walkforward
from app.research.benchmarks import Benchmark, paired, solve
from app.research.conditional import REGIMES, RegimeStrategy, occupation, state_estimates
from app.research.walkforward import Config, Fit, Result, _replay
from test_conventional import context, diagonal, pair
from test_research_dataset import prices


def fixture():
    frame = diagonal([.01,.011,.012,.013,.014])
    frame.iloc[:50] += .01
    frame.iloc[50:] -= .02
    posterior = np.repeat([[.9,.1],[.2,.8]],50,axis=0)
    fit = Fit(signal=date(2017,12,29),start=date(2015,1,2),end=date(2016,12,30),
              identifier="a"*64,parameters={"order":[0,1],"transmat_":[[.8,.2],[.3,.7]]},
              iterations=10,converged=True)
    return replace(context(frame),fit=fit,config=Config(hmm=True),intervals=2,
                   filtered=pd.DataFrame(posterior,index=frame.index),
                   executable_prediction=(.5,.5))


def test_markov_reference():
    first, average = occupation([.2,.8],[[.8,.2],[.3,.7]],2)
    np.testing.assert_allclose(first,[.5,.5])
    np.testing.assert_allclose(average,[.525,.475])
    with pytest.raises(ValueError):
        occupation([.2,.8],[[.8,.3],[.3,.7]],2)


def test_hand_moments_and_shrinkage():
    frame = pd.DataFrame([[0.,0.],[2.,4.],[4.,2.]],index=pd.date_range("2017-01-01",periods=3))
    p = np.array([[.5,.5],[.75,.25],[.25,.75]])
    hard = state_estimates(frame,p,"R1",2)[0]
    np.testing.assert_allclose(hard.mean,[1,2])
    np.testing.assert_allclose(hard.covariance,[[2,4],[4,8]])
    soft = state_estimates(frame,p,"R2",2)[0]
    assert soft.ess == pytest.approx(36/14)
    np.testing.assert_allclose(soft.mean,[5/3,7/3])
    np.testing.assert_allclose(soft.covariance,[[34/11,26/11],[26/11,58/11]])
    shrunk = state_estimates(frame,p,"R4",2)[0]
    np.testing.assert_allclose(shrunk.covariance,[[34/11,.85*26/11],[.85*26/11,58/11]])
    assert np.linalg.eigvalsh(shrunk.covariance).min() >= 0


@pytest.mark.parametrize("code",REGIMES)
def test_reference_and_permutation(code):
    c = fixture()
    target = RegimeStrategy(code).decide(c)
    assert not target.fallback and sum(target.weights.values()) == pytest.approx(1)
    assert min(target.weights.values()) >= 0 and max(target.weights.values()) <= .300000000001
    permuted = c.fit.model_copy(update={"parameters":{"order":[1,0],"transmat_":[[.7,.3],[.2,.8]]}})
    again = RegimeStrategy(code).decide(replace(c,fit=permuted))
    assert target.weights == pytest.approx(again.weights)
    a = target.conditional
    if code in ("R1","R2"):
        assert a.selected == 1
        return
    mean = np.array([s.mean for s in a.states])
    cov = np.array([s.covariance for s in a.states])
    delta = mean[0]-mean[1]
    expected = .525*cov[0]+.475*cov[1]
    between = .525*.475*np.outer(delta,delta)
    np.testing.assert_allclose(a.within,expected)
    np.testing.assert_allclose(a.between,between)
    np.testing.assert_allclose(a.covariance,expected+between)
    np.testing.assert_allclose(target.forecast,.5*(cov[0]+cov[1])+.25*np.outer(delta,delta))
    assert not np.allclose(target.forecast,a.covariance)
    if code=="R5":
        w = np.array(list(target.weights.values()))
        shares = w*((expected+between)@w)/a.variance
        assert target.objective == pytest.approx(sum((shares-.2)**2))
    if code=="R6":
        p = c.filtered.values
        np.testing.assert_allclose(a.scenarios,(p/p.sum(axis=0))@[.525,.475])
        loss = -c.returns.values@np.array(list(target.weights.values()))
        assert target.objective == pytest.approx(min(z+20*np.dot(a.scenarios,np.maximum(loss-z,0)) for z in loss))


def test_weighted_tail_independent_optimum():
    # Worst 5% consists of all 2% crash mass and 3% from the next loss.
    frame = diagonal([.01]*5)
    frame.iloc[:] = 0.
    frame.iloc[0] = [-.1,-.2,-.3,-.4,-.5]
    frame.iloc[1] = -.01
    masses = np.r_[.02,.08,np.full(len(frame)-2,.9/(len(frame)-2))]
    solution = solve(context(frame),frame,frame.cov(),{"estimator":"sample","warnings":[]},False,masses)
    np.testing.assert_allclose(list(solution["weights"].values()),[.3,.3,.3,.1,0],atol=1e-9)
    assert solution["diagnostics"]["objective"] == pytest.approx(.4*.22+.6*.01)


@pytest.mark.parametrize("cause",["rare","convergence","solver","invalid","confidence"])
def test_explicit_fallback(cause,monkeypatch):
    c = fixture()
    if cause=="rare":
        c.filtered.iloc[:-1] = [1.,0.]
    elif cause=="convergence":
        c = replace(c,fit=c.fit.model_copy(update={"converged":False}))
    elif cause=="invalid":
        c.fit.parameters["transmat_"][0][0] = -1
    elif cause=="confidence":
        c = replace(c,config=Config(hmm=True,model=c.config.model.model_copy(update={"minimum_regime_confidence":.9})))
    else:
        def fail(*args):
            raise ValueError("solver failure")
        monkeypatch.setattr("app.research.conditional.solve",fail)
    target = RegimeStrategy("R3").decide(c)
    assert target.fallback=="E" and target.warnings
    assert target.weights == Benchmark("E").decide(c).weights
    if cause=="confidence":
        retained = RegimeStrategy("R3").decide(replace(c,previous_target=dict.fromkeys(c.assets,.2)))
        assert retained.fallback=="previous_target"


@pytest.mark.parametrize("code",REGIMES)
def test_cutoff_and_fill_mutation(code,pair):
    model = pair[0].plan.model.model_copy(update={"refit":"quarterly"})
    config = Config(hmm=True,through=date(2018,2,6),model=model)
    a,b = [_replay(reader,config,RegimeStrategy(code)) for reader in pair]
    assert a.fits==b.fits and len(a.fits)==1
    assert a.decisions==b.decisions and a.executions[1].target==b.executions[1].target
    assert a.executions[1].actual != b.executions[1].actual
    assert a.fits[0].end < a.decisions[0].start
    assert a.decisions[0].target.conditional.intervals==21
    assert Result.model_validate_json(a.model_dump_json())==a
    e = _replay(pair[0],config.model_copy(update={"hmm":False}),Benchmark("E"))
    assert paired([a,e])["coverage"] == 1


def test_regime_api(pair,monkeypatch):
    for module in (walkforward,replay_jobs):
        monkeypatch.setattr(module,"frozen_reader",lambda:pair[0])
    with TestClient(app) as api:
        base = "/api/benchmarks"
        assert len(api.get(base+"/regimes").json())==6
        body = {"strategy":"R3","config":{"hmm":True,"through":"2022-01-03"}}
        assert api.post(base+"/jobs",json=body).status_code==422
        body["config"]["through"]="2018-02-05"
        ident = api.post(base+"/jobs",json=body).json()["id"]
        benchmark_routes.jobs.lookup(ident)["future"].result(timeout=30)
        result = api.get(base+"/jobs/"+ident+"/result").json()
        assert result["fits"] and result["decisions"][0]["target"]["conditional"]["first"]


def test_exploratory_shrinkage_and_constraints():
    c = fixture()
    model = c.config.model.model_copy(update={"minimum_regime_confidence":0.})
    c = replace(c,config=Config(hmm=True,exploratory_lw=True,max_weight=.2,model=model))
    target = RegimeStrategy("R4").decide(c)
    assert not target.fallback and target.conditional.shrinkage=="exploratory_lw_0.15"
    assert target.weights == pytest.approx(dict.fromkeys(c.assets,.2))


def test_frozen_previous_hold_on_double_failure(monkeypatch):
    c = fixture()
    held = dict.fromkeys(c.assets,.2)
    state = c.state.model_copy(update={"cash":0,"weights":held,"shares":held})
    def unavailable(*args):
        raise ValueError("E unavailable")
    monkeypatch.setattr(Benchmark,"decide",unavailable)
    target = RegimeStrategy("R3").decide(replace(c,state=state,model_error="no fit"))
    assert target.fallback=="hold_drift" and target.weights==held


def test_regime_turnover_limit():
    c = fixture()
    held = dict.fromkeys(c.assets,.2)
    state = c.state.model_copy(update={"cash":0,"weights":held,"shares":held})
    target = RegimeStrategy("R3").decide(replace(c,state=state,config=Config(hmm=True,max_turnover=.01)))
    assert not target.fallback
    assert sum(abs(x-.2) for x in target.weights.values())/2 <= .01000001


def test_hmm_training_scaler_and_replay(pair):
    reader = pair[0]
    config = Config(hmm=True,through=date(2018,1,5))
    a,b = [_replay(reader,config,RegimeStrategy("R3")) for _ in range(2)]
    assert a.decisions==b.decisions and a.fits==b.fits and a.executions==b.executions
    fit = a.fits[0]
    prefix = reader.decision(as_of=fit.end,split_id=reader.plan.split.id,
        configuration_hash=reader.plan.configuration_hash(),purpose="scaler audit").hmm_features.tail(1000)
    np.testing.assert_allclose(prefix.mean(),fit.parameters["center"],atol=1e-14)
    np.testing.assert_allclose(prefix.std(ddof=0),fit.parameters["scale"],atol=1e-14)


def test_support_failure_never_drops_state():
    c = fixture()
    c.filtered.iloc[:-1] = [1,0]
    target = RegimeStrategy("R3").decide(c)
    assert target.conditional.states[1].ess == pytest.approx(1)
    assert target.conditional.occupation[1] > 0
    assert target.fallback=="E" and not target.conditional.covariance
