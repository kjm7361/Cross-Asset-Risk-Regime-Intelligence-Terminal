from datetime import date
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scipy.stats import norm
from scipy.integrate import quad
from scipy.optimize import brentq

from app.main import app
from app.research.inference import bootstrap,circular,statistic,summarize,holm,Observation,compare
from app.research.forecast_scores import (pinball,fz,covariance_loss,normalization,
    holdings,exceptions,mixture_tail,gaussian_loss)
from app.research.performance import ratios,drawdown,metrics,series
from app.research.evaluation import Evaluation


def test_metrics():
    r = [-.01,.01,.03]
    m = metrics(1,[1,.8,1.21],r)
    assert m.cagr == pytest.approx(1.21**126-1)
    assert m.cumulative == pytest.approx(.21)
    assert m.volatility == pytest.approx(.02*np.sqrt(252))
    assert m.sharpe == pytest.approx(.5*np.sqrt(252))
    d = ratios(r,r,.2,-.1)
    assert d["information"] == pytest.approx(m.sharpe)
    assert d["sortino"] == pytest.approx(2.52/np.sqrt(.0084))
    assert d["calmar"] == 2
    assert ratios([1],[],0,0)["sortino"] is None
    assert ratios([-3,-1]+[0]*28,[],0,0)["es"] == pytest.approx(7/3)


@pytest.mark.parametrize("end",[9,10,12])
def test_duration(end):
    d = drawdown([10,8,None,7,end],list(range(5)))
    assert d["depth"] == pytest.approx(-.3)
    assert d["decline_sessions"]==3 and d["underwater_sessions"]==4
    assert d["recovery"] == (4 if end>=10 else None)


def test_blocks():
    assert circular(np.array([[4,2]]),3,5).tolist()==[[4,0,1,2,3]]
    x = np.array([[1,2],[2,4],[np.nan,50],[3,5.]])
    expected = np.sqrt(252)*(2-11/3/np.sqrt(7/3))
    assert statistic(x[None],True)[0]==pytest.approx(expected)
    assert statistic(x[None,:,::-1],True)[0]==pytest.approx(-expected)
    assert bootstrap(x,2,True,2).status=="INCONCLUSIVE"


@pytest.mark.parametrize("block",[2,3,6,10,21,42])
def test_seed_and_pairing(block):
    x = np.arange(100.)
    a = np.column_stack((x,x))
    a[4,0] = np.nan
    r = bootstrap(a,block,True,80,draws=103,batch=7)
    assert r == bootstrap(a,block,True,80,draws=103,batch=30)
    assert r.effect==0 and r.valid==103 and r.p==1 and sum(r.counts)==103


def test_invalid():
    assert bootstrap(np.ones((100,2)),3,True,36).p is None
    a = np.zeros((100,2))
    a[0]=1
    r = bootstrap(a,1,True,36,draws=200)
    assert r.status=="INCONCLUSIVE" and 0<r.valid<190
    with pytest.raises(ValueError):
        compare("H2",[Observation(day=date(2018,1,4),signal=date(2018,1,2),
                fill=None,left=1,right=2)]*2)


def test_centering():
    r = summarize(1,np.arange(5.))
    assert r["p"]==4/6
    assert r["lower"]==pytest.approx(-1.8)
    assert r["interval"]==pytest.approx((-1.9,1.9))


def test_holm():
    p = dict(H2=.02,H3=None,H4=.01,H5=.021)
    assert holm(p)==dict(H2=.06,H3=None,H4=.04,H5=.06)
    with pytest.raises(ValueError):
        holm(dict(p,H1=.1))


def test_covariance():
    frame = pd.DataFrame([[1,2],[-1,-2],[7,8]])
    for future in (9,100):
        frame.iloc[2]=future
        mean,scale = normalization(frame.iloc[:2])
        assert scale==25 and not mean.any()
    z = np.array([1,2])
    assert covariance_loss(np.outer(z,z),z,25,z)==(0,0)
    assert covariance_loss(np.eye(2),z,25,z)[0]==pytest.approx(17/25)
    assert covariance_loss(np.eye(2),z,0,z)==(None,None)
    assert holdings(SimpleNamespace(weights={"B":1}),("A","B")).tolist()==[0,1]


@pytest.mark.parametrize("u",[0.,2.5])
def test_normal_mixture(u):
    mu = np.array([0.,u])
    q,e = mixture_tail(mu,np.ones(2),np.array([.3,.7]),.95)
    ref = brentq(lambda t:.3*norm.cdf(t)+.7*norm.cdf(t-u)-.95,-10,10)
    assert q==pytest.approx(ref)
    assert e==pytest.approx(quad(lambda t:t*(.3*norm.pdf(t)+.7*norm.pdf(t-u)),ref,np.inf)[0]/.05)
    if not u:
        assert (q,e)==pytest.approx(gaussian_loss(0,1,.95))


def test_tail():
    assert pinball(3,2)==.95 and pinball(1,2)==pytest.approx(.05)
    assert fz(3,2,1) is None and fz(0,0,0) is None
    assert fz(3,2,2)==pytest.approx(10+np.log(2))
    rows = [SimpleNamespace(reason=x is None,right=1,diagnostics=dict(
        gaussian_hit=x,gaussian_fz=None,mixture_fz=None)) for x in [0,1,None,1,0]]
    d = exceptions(rows,"gaussian")
    assert d["consecutive"]==0 and d["low_power"]
    assert d["kupiec"]["statistic"]==pytest.approx(4*np.log(.25/(.05*.95)))


@pytest.mark.parametrize("body",[{"partition":"quarantined"},{"seed":1},{"path":"/tmp"},{"through":"2022-01-03"}])
def test_restricted(body):
    with TestClient(app) as client:
        assert client.post("/api/statistics/jobs",json=body).status_code==422


def test_gap_alignment():
    m = SimpleNamespace(day=1,eligible_for_inference=True,gap_return=.2)
    s = SimpleNamespace(policy=SimpleNamespace(bps=10),balances=[SimpleNamespace(day=1,net_return=.2)])
    path = SimpleNamespace(marks=[m],scenarios=[s])
    assert series(path,10)=={1:None}
    m.day=2
    with pytest.raises(ValueError):
        series(path,10)
