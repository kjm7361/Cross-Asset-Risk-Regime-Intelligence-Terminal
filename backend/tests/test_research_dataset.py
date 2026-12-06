"""Controlled synthetic preparation and isolation tests."""
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.data_engine import UNIVERSE, dataset_digest
from app.main import app
from app.research.acquisition import FIELDS, acquire_yahoo, validate_bars
from app.research.dataset import (ResearchReader, Snapshot, align_prices, eligible_mask, prepare,
                                  released_macro, research_returns, sessions)
from app.research.policy import load_plan
from app.research.schemas import Interval, ResearchPlan

ROOT=Path(__file__).resolve().parents[2]
SOURCE="controlled synthetic fixture"
CUTOFF=date(2020,1,31)


def plan_for(values):
    plan=load_plan(ROOT/"research/configs/m4-phase1-design-v1.json").model_dump(mode="json")
    digest=dataset_digest(values,SOURCE)
    plan["dataset"].update(sha256=digest,dataset_id="ds_"+digest[:12],rows=len(values))
    for asset in plan["dataset"]["assets"]:
        quotes=values[asset["ticker"]].dropna()
        asset.update(first_close=quotes.index[0].date(),last_close=quotes.index[-1].date(),
                     observations=len(quotes),missing=len(values)-len(quotes))
    return ResearchPlan.model_validate(plan)


@pytest.fixture(scope="module")
def prices():
    dates=sessions(date(2005,1,3),date(2026,11,10))
    plan=load_plan(ROOT/"research/configs/m4-phase1-design-v1.json")
    rng=np.random.default_rng(123)
    values=pd.DataFrame(100*np.exp(np.cumsum(rng.normal(0,.01,(len(dates),16)),axis=0)),
                        index=dates,columns=plan.universe.extended)
    for asset in plan.dataset.assets:
        values.loc[values.index<pd.Timestamp(asset.first_close),asset.ticker]=np.nan
    return values


def frozen(values,tmp_path):
    plan=plan_for(values)
    path,manifest=prepare(values,SOURCE,datetime(2026,12,2,tzinfo=timezone.utc),plan,tmp_path,"a"*40)
    reader=ResearchReader(path,plan)
    access={"split_id":plan.split.id,"configuration_hash":plan.configuration_hash(),"purpose":"synthetic validation"}
    return path,manifest,reader,access


def test_exchange_calendar_and_missing_quotes():
    calendar=sessions(date(2012,10,26),date(2012,11,1))
    assert calendar.strftime("%Y-%m-%d").tolist()==["2012-10-26","2012-10-31","2012-11-01"]
    quotes=pd.DataFrame({"SPY":[100,120]},index=calendar[[0,2]])
    aligned,issues=align_prices(quotes,calendar)
    assert aligned.SPY.isna().sum()==1
    assert research_returns(aligned).SPY.isna().all()
    assert {x.code for x in issues}=={"absent_sessions","missing_after_asset_entry"}


@pytest.mark.parametrize("bad",[0,-1,np.inf])
def test_invalid_prices_rejected(bad):
    calendar=sessions(date(2020,1,2),date(2020,1,6))
    with pytest.raises(ValueError,match="positive and finite"):
        align_prices(pd.DataFrame({"SPY":[100,101,bad]},index=calendar),calendar)


def test_rejects_duplicate_nonmonotone_and_pre_inception():
    dates=sessions(date(2005,1,3),date(2005,1,5))
    for index in (dates[[0,0,1]],dates[::-1]):
        with pytest.raises(ValueError,match="timestamps|dates"):
            align_prices(pd.DataFrame({"SPY":[1,2,3]},index=index),dates)
    with pytest.raises(ValueError,match="pre-inception"):
        align_prices(pd.DataFrame({"HYG":[1,2,3]},index=dates),dates)


def test_independent_adjusted_split_distribution_and_extreme_return():
    idx=sessions(date(2020,1,2),date(2020,1,7))
    # A 2:1 split, then an independently adjusted cash distribution.
    raw=pd.Series([100,50,48,96],index=idx)
    adjusted=pd.DataFrame({"SPY":[48,48,48,96]},index=idx)
    aligned,_=align_prices(adjusted,idx)
    assert raw.pct_change().iloc[1]==-.5
    np.testing.assert_allclose(research_returns(aligned).SPY.iloc[1:],[0,0,1])
    np.testing.assert_allclose(research_returns(aligned,True).SPY.iloc[1:],[0,0,np.log(2)])


def test_eligibility_requires_adjacent_history_and_current_quote():
    frame=pd.DataFrame({"SPY":[np.nan,1,2,np.nan,3,4,5,np.nan]})
    mask=eligible_mask(frame,["SPY"],2,.60,lookback=5)
    assert mask.SPY.tolist()==[False,False,False,False,False,True,True,False]


def test_decision_requires_shared_history_across_eligible_assets(prices,tmp_path):
    values = prices.copy()
    prefix = values.loc[:pd.Timestamp(CUTOFF)]
    values.loc[prefix.index[-60:-50], "SPY"] = np.nan
    values.loc[prefix.index[-30:-20], "IEF"] = np.nan
    _,_,reader,access = frozen(values,tmp_path)
    universe = reader.plan.universe
    for name in ("primary", "extended"):
        assets = getattr(universe, name)
        mask = eligible_mask(values.loc[:pd.Timestamp(CUTOFF)], assets,
                             universe.min_complete_returns, universe.min_predecision_completeness)
        assert mask.iloc[-1].all()
        assert reader.decision(as_of=CUTOFF, universe=name, **access).eligible_assets == ()


def test_provider_validation_and_bounded_retry(tmp_path):
    index=pd.date_range("2020-01-02",periods=4)
    bars=pd.DataFrame({field:np.arange(1,5,dtype=float) for field in FIELDS},index=index)
    for bad in (bars.drop(columns="Adj Close"),bars.assign(Volume=-1.)):
        with pytest.raises(ValueError):
            validate_bars(bad)
    payload=pd.concat({ticker:bars for ticker in UNIVERSE},axis=1)
    attempts=[]
    def fetch(*_,**kwargs):
        attempts.append(kwargs)
        return pd.DataFrame() if len(attempts)==1 else payload
    path,metadata=acquire_yahoo(tmp_path,date(2020,1,2),date(2020,1,6),fetch=fetch,pause=lambda _:None)
    assert (path/"bars.parquet").exists() and len(metadata["attempt_errors"])==1
    assert attempts[0]["auto_adjust"] is False and attempts[0]["end"]=="2020-01-07"


def test_provider_failure_keeps_failure_record_without_prices(tmp_path):
    path,metadata=acquire_yahoo(tmp_path,date(2020,1,2),date(2020,1,6),fetch=lambda *_,**kw:pd.DataFrame(),
                              pause=lambda _:None)
    assert metadata["status"]=="unavailable" and not (path/"bars.parquet").exists()
    assert len(metadata["attempt_errors"])==3


def test_snapshot_reproducibility_integrity_and_quarantine(prices,tmp_path,monkeypatch):
    path,manifest,reader,access=frozen(prices,tmp_path/"one")
    alternate,manifest2,_,_=frozen(prices,tmp_path/"two")
    assert manifest.snapshot_id==manifest2.snapshot_id
    assert [p.file_sha256 for p in manifest.partitions]==[p.file_sha256 for p in manifest2.partitions]
    assert Snapshot.model_validate_json((path/"manifest.json").read_text())==manifest
    assert (path/"quarantine"/"quarantined.parquet").exists()
    with pytest.raises(FileExistsError):
        frozen(prices,tmp_path/"one")
    original=pd.read_parquet
    def refuse_quarantine(path,*args,**kwargs):
        assert "quarantine" not in str(path)
        return original(path,*args,**kwargs)
    monkeypatch.setattr(pd,"read_parquet",refuse_quarantine)
    assert reader.decision(as_of=CUTOFF,**access).prices.index[-1].date()==CUTOFF
    with pytest.raises(PermissionError):
        reader.decision(as_of=date(2022,1,3),**access)
    with pytest.raises(PermissionError):
        reader.validation_outcomes(fill=date(2021,12,31),interval=Interval(start="2022-01-03",end="2022-01-03"),**access)
    with pytest.raises(PermissionError):
        reader.decision(as_of=CUTOFF,**{**access,"configuration_hash":"0"*64})
    with (path/"training.parquet").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError,match="integrity"):
        reader.decision(as_of=CUTOFF,**access)


def test_future_mutation_does_not_affect_returns_features_or_covariance(prices,tmp_path):
    _,manifest,reader,access=frozen(prices,tmp_path)
    prior=reader.decision(as_of=CUTOFF,window=252,**access)
    future=prices.copy()
    future.loc[future.index>pd.Timestamp(CUTOFF),"SPY"]*=1.05
    _,revised,new_reader,new_access=frozen(future,tmp_path)
    assert manifest.snapshot_id!=revised.snapshot_id
    after=new_reader.decision(as_of=CUTOFF,window=252,**new_access)
    for name in ("prices","simple_returns","log_returns","hmm_features"):
        pd.testing.assert_frame_equal(getattr(prior,name),getattr(after,name))
    assert prior.eligible_assets==after.eligible_assets
    pd.testing.assert_frame_equal(prior.simple_returns.cov(),after.simple_returns.cov())
    pd.testing.assert_series_equal(prior.simple_returns.SPY.rolling(20).std(),after.simple_returns.SPY.rolling(20).std())
    prior.simple_returns.iloc[-1,0]=100
    assert reader.decision(as_of=CUTOFF,window=252,**access).simple_returns.iloc[-1,0]!=100


def test_validation_outcomes_are_separate_and_fill_aligned(prices,tmp_path):
    _,_,reader,access=frozen(prices,tmp_path)
    interval=Interval(start="2020-02-04",end="2020-02-04")
    realized=reader.validation_outcomes(fill=date(2020,2,3),interval=interval,**access)
    assert list(realized.index)==[pd.Timestamp("2020-02-04")]
    assert realized.iloc[0].SPY==pytest.approx(prices.loc["2020-02-04","SPY"]/prices.loc["2020-02-03","SPY"]-1)
    with pytest.raises(PermissionError):
        reader.validation_outcomes(fill=date(2020,2,4),interval=interval,**access)


def test_macro_release_and_vintage_boundaries():
    frame=pd.DataFrame({"reference_date":["2019-12-31"]*3,"value":[1.,2.,3.],
        "released_at":pd.to_datetime(["2020-01-20","2020-02-01","2020-01-20"],utc=True),
        "vintage_at":pd.to_datetime(["2020-01-20","2020-02-01","2020-02-02"],utc=True)})
    cutoff=pd.Timestamp("2020-01-31",tz="UTC")
    assert released_macro(frame,cutoff).value.tolist()==[1.]
    frame.loc[1:,"value"]=9.
    assert released_macro(frame,cutoff).value.tolist()==[1.]
    with pytest.raises(ValueError,match="release and vintage"):
        released_macro(frame.drop(columns="vintage_at"),cutoff)


def test_research_reader_is_not_a_public_route():
    with TestClient(app) as api:
        assert api.get("/api/research/quarantined").status_code==404
        assert not any("/api/research" in route for route in api.get("/openapi.json").json()["paths"])
