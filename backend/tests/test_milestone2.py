import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from sklearn.preprocessing import StandardScaler
from app.dependencies import covariance_matrix, correlation_network, pca_analysis, rolling_covariance
from app.regimes import build_features, chronological_split, filtered_probabilities, fit_hmm_candidates, walk_forward_probabilities

def synthetic_prices(n=320, seed=7):
    rng=np.random.default_rng(seed); idx=pd.bdate_range("2018-01-01",periods=n)
    common=rng.normal(0.0002,.008,n)
    data={"SPY":common+rng.normal(0,.004,n),"IEF":-.15*common+rng.normal(.0001,.003,n),
          "SHY":rng.normal(.00005,.0007,n),"LQD":.2*common+rng.normal(.0001,.0025,n),
          "HYG":.6*common+rng.normal(.0002,.004,n)}
    return pd.DataFrame({k:100*np.exp(np.cumsum(v)) for k,v in data.items()},index=idx)

def test_hmm_probabilities_and_transition_matrix():
    f=build_features(synthetic_prices())
    result=fit_hmm_candidates(f,states=(2,),seed=11)
    timeline=result["timeline"]
    assert all(np.isclose(sum(x["filtered"]),1) and np.isclose(sum(x["predicted"]),1) and np.isclose(sum(x["smoothed"]),1) for x in timeline)
    trans=np.asarray(result["transition_matrix"])
    assert np.all(trans>=0) and np.allclose(trans.sum(axis=1),1)

def test_hmm_reproducible_fixed_seed():
    f=build_features(synthetic_prices())
    a=fit_hmm_candidates(f,states=(2,),seed=19); b=fit_hmm_candidates(f,states=(2,),seed=19)
    assert np.allclose(a["transition_matrix"],b["transition_matrix"])

def test_chronological_split_has_no_overlap():
    train,val=chronological_split(build_features(synthetic_prices()))
    assert train.index.max()<val.index.min()

def test_future_changes_do_not_change_earlier_filtered_estimates():
    f=build_features(synthetic_prices()); cut=160
    scaler=StandardScaler().fit(f.iloc[:120]); model=GaussianHMM(2,covariance_type="full",n_iter=200,random_state=4).fit(scaler.transform(f.iloc[:120]))
    original,_=filtered_probabilities(model,scaler.transform(f))
    changed=f.copy(); changed.iloc[cut:]*=5
    modified,_=filtered_probabilities(model,scaler.transform(changed))
    assert np.allclose(original[:cut],modified[:cut])

def test_covariances_are_symmetric_and_psd():
    r=synthetic_prices().pct_change().dropna()
    for method in ["sample","ewma","ledoit_wolf"]:
        cov=covariance_matrix(r,method)
        assert np.allclose(cov,cov.T)
        assert np.linalg.eigvalsh(cov).min()>-1e-10

def test_pca_variance_and_dimensions():
    result=pca_analysis(synthetic_prices().pct_change().dropna())
    assert np.isclose(sum(result["explained_variance_ratio"]),1)
    assert len(result["loadings"])==len(result["assets"])

def test_rolling_covariance_is_chronological():
    r=synthetic_prices().pct_change().dropna(); series=rolling_covariance(r,"SPY","IEF",20)
    expected=r.SPY.iloc[:20].cov(r.IEF.iloc[:20])
    assert np.isclose(series.iloc[0],expected)

def test_network_edges_match_threshold_and_no_duplicates():
    result=correlation_network(synthetic_prices(),window=100,threshold=.2)
    pairs={(e["source"],e["target"]) for e in result["edges"]}
    assert len(pairs)==len(result["edges"])
    assert all(e["weight"]>=.2 and e["source"]!=e["target"] for e in result["edges"])
    assert set(result["statistics"]["eigenvector_centrality"])=={n["id"] for n in result["nodes"]}
    assert result["statistics"]["community_count"]>=1

def test_walk_forward_training_dates_precede_signals():
    f=build_features(synthetic_prices(420)); rows=walk_forward_probabilities(f,n_states=2,minimum_train=140,refit_interval=60,seed=5)
    assert rows and all(x["trained_through"]<x["date"] for x in rows)
    assert all(np.isclose(sum(x["filtered"]),1) and np.isclose(sum(x["predicted"]),1) for x in rows)

def test_fred_features_use_only_timestamp_available_values():
    prices=synthetic_prices(); idx=prices.index
    macro=pd.DataFrame({"credit_spread":np.linspace(3,5,len(idx)),"yield_curve_slope":np.linspace(1,-1,len(idx))},index=idx)
    f=build_features(prices,macro=macro)
    assert "credit_spread_change" in f and "yield_curve_slope" in f
    changed=macro.copy(); changed.loc[f.index[-1]:,"credit_spread"]=99
    earlier=build_features(prices,macro=changed).loc[:f.index[-2]]
    assert np.allclose(f.loc[earlier.index],earlier)

