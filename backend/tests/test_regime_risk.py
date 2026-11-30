"""Independent numerical references, point-in-time safeguards, and API tests."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scipy.optimize import brentq
from scipy.stats import norm

from app.main import app
from app.regime_risk import routes
from app.regime_risk.allocation import run_allocation
from app.regime_risk.model import RegimeModel, alignment, check_convergence
from app.regime_risk.schemas import AllocationRequest, Calibration, RiskRequest, SimulationRequest, StressRequest
from app.regime_risk.simulation import markov_paths, switching_simulation
from app.regime_risk.statistics import ConditionalStatistics, fit_estimate, mixture_estimate, total_covariance, weighted_moments
from app.regime_risk.stress import stress_comparison
from app.regime_risk.tails import mixture_tail
from app.regime_risk.transitions import expected_counts, forecasts, transition_matrix


@pytest.fixture(scope="module")
def prices():
    rng = np.random.default_rng(2026)
    n = 900
    state = np.repeat([.005,.019]*9,50)
    market = rng.normal(0,state,n)
    yields = rng.normal(0,.005,n)
    changes = np.column_stack([market, -.25*market+yields, yields*.2+rng.normal(0,.001,n),
        .25*market+rng.normal(0,.004,n),.5*market+rng.normal(0,.006,n),
        -.15*market+rng.normal(0,.008,n)])
    frame = np.vstack([np.ones(changes.shape[1]),np.cumprod(1+changes,axis=0)])*100
    return pd.DataFrame(frame,index=pd.bdate_range("2020-01-02",periods=n+1),
                        columns=["SPY","IEF","SHY","LQD","HYG","GLD"])


PARAMS = {"assets": ["SPY","IEF","GLD"],"training_window":400,"estimation_window":240,"minimum_observations":10}
WEIGHTS = {"SPY":.6,"IEF":.4}


@pytest.fixture(scope="module")
def fitted(prices):
    return RegimeModel(prices,"Deterministic test fixture",Calibration(**PARAMS))


def test_transition_forecasts_first_visit_entry_and_persistence():
    p = np.array([.8,.2])
    P = transition_matrix([[.9,.1],[.2,.8]])
    horizon = forecasts(p,P,3,1)
    np.testing.assert_allclose(horizon[0]["probabilities"],[.76,.24])
    np.testing.assert_allclose(horizon[-1]["probabilities"],p@np.linalg.matrix_power(P,3))
    assert horizon[0]["first_passage"] == pytest.approx(.24)
    assert horizon[0]["entry_probability"] == pytest.approx(.8*.1)
    assert horizon[1]["first_passage"] == pytest.approx(1-.76*.9)
    assert horizon[2]["remain_given_state"] == pytest.approx(.8**3)
    assert horizon[2]["continuous_from_current"] == pytest.approx(.2*.8**3)
    assert np.all(np.diff([v["first_passage"] for v in horizon])>=0)
    assert np.all(np.diff([v["entry_probability"] for v in horizon])>=0)


@pytest.mark.parametrize("bad", [[[.7,.2],[.5,.5]], [[1,0]], [[1.,0],[-.01,1.01]], [[np.nan,1],[0,1]]])
def test_invalid_transition_matrix_rejected(bad):
    with pytest.raises(ValueError):
        transition_matrix(bad)


def test_simulated_transition_frequencies_approach_two_state_reference():
    P = np.array([[.9,.1],[.22,.78]])
    initial = np.array([.75,.25])
    labels = markov_paths(np.random.default_rng(784),initial,P,24000,20)
    frequencies = np.bincount((2*labels[:,:-1]+labels[:,1:]).ravel(),minlength=4).reshape(2,2)
    for i in range(2):
        n = frequencies[i].sum()
        se = np.sqrt(P[i,0]*(1-P[i,0])/n)
        assert frequencies[i,0]/n == pytest.approx(P[i,0],abs=5*se)
    observed = (labels[:,-1]==1).mean()
    target = (initial@np.linalg.matrix_power(P,19))[1]
    assert observed == pytest.approx(target,abs=5*np.sqrt(target*(1-target)/len(labels)))


def test_forward_pair_responsibilities_independent_reference():
    p = np.array([[.6,.4],[.5,.5]])
    log_emissions = np.log([[.5,.5],[.8,.2]])
    matrix = np.array([[.9,.1],[.25,.75]])
    pairs = expected_counts(p,log_emissions,matrix)
    hand = np.array([[.432,.012],[.08,.06]])
    np.testing.assert_allclose(pairs[0],hand/hand.sum())


def test_weighted_moments_ess_and_unavailable_state():
    x = np.array([[.0,.1],[.1,.3],[.2,.5]])
    w = np.array([1.,2,1])
    mean,covariance = weighted_moments(x,w)
    np.testing.assert_allclose(mean,[.1,.3])
    np.testing.assert_allclose(covariance,np.array([[.008,.016],[.016,.032]]))
    frame=pd.DataFrame(x,index=pd.bdate_range("2021-01-01",periods=3),columns=["SPY","IEF"])
    state=fit_estimate(frame,w,0,"Calm",2,.25)
    assert state.ess == pytest.approx(8/3)
    assert state.covariance.iloc[0,1] == pytest.approx(.012)
    assert np.linalg.eigvalsh(state.covariance).min()>=0
    assert fit_estimate(frame,w,0,"Calm",3).covariance is None
    assert mixture_estimate([state,fit_estimate(frame,w,1,"Stress",3)],[.5,.5],frame).covariance is None


def test_law_of_total_covariance_includes_between_state_variation():
    p=np.array([.25,.75])
    a=np.array([[0.,0.],[2.,4.]])
    b=np.array([np.eye(2),2*np.eye(2)])
    mean,cov=total_covariance(a,b,p)
    np.testing.assert_allclose(mean,[1.5,3.])
    np.testing.assert_allclose(cov,[[2.5,1.5],[1.5,4.75]])
    assert np.linalg.eigvalsh(cov).min()>0


@pytest.mark.parametrize("confidence",[.90,.95,.975,.99])
def test_complete_normal_mixture_var_and_es_against_reference(confidence):
    means=np.array([-.01,.06])
    scales=np.array([.015,.025])
    weights=np.array([.8,.2])
    quantile=brentq(lambda x:.8*norm.cdf(x,means[0],scales[0])+.2*norm.cdf(x,means[1],scales[1])-confidence,-1,1)
    tail_mean=sum(weight*norm.expect(loc=mean,scale=sd,lb=quantile,epsabs=1e-14,epsrel=1e-13) for weight,mean,sd in zip(weights,means,scales))/(1-confidence)
    var,es=mixture_tail(means,scales,weights,confidence)
    assert var==pytest.approx(quantile,abs=1e-11)
    assert es==pytest.approx(tail_mean,abs=1e-11)
    assert abs(var-np.dot(weights,means+norm.ppf(confidence)*scales))>.01


def test_mixture_atoms_integrate_only_the_required_mass():
    var,es=mixture_tail(np.array([0.,.1]),np.zeros(2),np.array([.96,.04]),.95)
    assert var==pytest.approx(0,abs=1e-12)
    assert es==pytest.approx(.08)


def test_latent_state_alignment_and_model_convergence():
    features=["market_return","realized_volatility"]
    means=np.array([[-.01,.02],[.001,.005],[.0,.01]])
    np.testing.assert_array_equal(alignment(features,means),[1,2,0])
    permutation=[2,0,1]
    np.testing.assert_array_equal(means[permutation][alignment(features,means[permutation])],means[[1,2,0]])
    watch=SimpleNamespace(tol=.001,monitor_=SimpleNamespace(history=[1.,2.]))
    assert check_convergence(watch)==(False,2,1.)
    watch.monitor_.history=[1.,.5]
    assert not check_convergence(watch)[0]
    watch.monitor_.history=[1.,float("nan")]
    with pytest.raises(ValueError,match="non-finite"):
        check_convergence(watch)


def test_model_uses_only_a_chronological_training_prefix(fitted):
    assert fitted.train.index[-1] < fitted.features.index[0] <= fitted.features.index[-1]
    overview=fitted.overview()
    for field in ("filtered","predicted","smoothed"):
        assert all(sum(row[field])==pytest.approx(1) for row in overview["timeline"])
    np.testing.assert_allclose(overview["predicted"],np.asarray(overview["filtered"])@fitted.matrix)
    assert {row["label"] for row in overview["states"]}=={"Calm","Stress"}


def test_hard_and_weighted_estimators_report_consistent_daily_state_statistics(prices):
    for method in ("hard","weighted"):
        settings=RiskRequest(**PARAMS,weights=WEIGHTS,assignment=method)
        stats=ConditionalStatistics(RegimeModel(prices,"Fixture",settings))
        for fit in stats.states:
            if fit.covariance is None:
                continue
            np.testing.assert_allclose(fit.mean,fit.weights@stats.frame.to_numpy(),atol=1e-14)
            assert np.linalg.eigvalsh(fit.covariance).min()>=-1e-15
            assert fit.ess<=fit.count+1e-6
        output=stats.risk_summary(settings)
        assert output["unconditional"]["effective_observations"]==pytest.approx(len(stats.frame))
        assert output["unconditional"]["historical_es"]>=output["unconditional"]["historical_var"]
        assert output["mixture"]["gaussian_es"]>=output["mixture"]["gaussian_var"]


@pytest.mark.parametrize("method", ["minimum_variance","mean_variance","risk_parity","maximum_diversification","minimum_cvar"])
def test_regime_optimizer_reuses_constraints_and_records_applied_weights(fitted,method):
    request=AllocationRequest(**PARAMS,method=method,constraints={"default_weight":{"minimum":.1},
        "asset_classes":{"Equities":{"maximum":.55}},"previous_weights":{"SPY":.45,"IEF":.3,"GLD":.25},"max_turnover":.15},
        transaction_cost_bps=25,turnover_penalty=.001,smoothing=.2)
    output=run_allocation(ConditionalStatistics(fitted),request)
    for name in ("unconditional","rolling","hard_current","predictive_mixture","portfolio_blend"):
        row=output["allocations"][name]
        assert isinstance(row,dict),(name,row)
        assert sum(row["weights"].values())==pytest.approx(1)
        assert min(row["weights"].values())>=.1-1e-7
        assert row["weights"]["SPY"]<=.55+1e-7
        assert row["turnover"]<=.15+1e-7
        assert row["transaction_cost_fraction"]==pytest.approx(row["turnover"]*.0025)
    assert output["filtered_probabilities"]==fitted.current.tolist()


def test_minimum_rebalance_spacing_holds_without_changing_probabilities(fitted):
    prior={"SPY":.45,"IEF":.3,"GLD":.25}
    request=AllocationRequest(**PARAMS,constraints={"previous_weights":prior},minimum_rebalance_days=10,
                              last_rebalanced=fitted.features.index[-1].date())
    out=run_allocation(ConditionalStatistics(fitted),request)
    assert out["allocations"]["predictive_mixture"]["weights"]==prior
    assert out["allocations"]["predictive_mixture"]["status"]=="held"
    assert out["forecast_probabilities"]==fitted.mixture_weights.tolist()


@pytest.mark.parametrize("model",["gaussian","student_t"])
def test_switching_simulation_reproducibility_and_accounting(fitted, model):
    req=SimulationRequest(**PARAMS,weights=WEIGHTS,simulations=1000,horizon=8,model=model,
                          initial_probabilities=[.7,.3],transition_matrix=[[.8,.2],[.3,.7]])
    stats=ConditionalStatistics(fitted)
    first,second=switching_simulation(stats,req),switching_simulation(stats,req)
    for key in ("occupancy","occupancy_histograms","transition_counts","transition_frequencies"):
        assert first[key]==second[key]
    assert first["switching"]["metrics"]==second["switching"]["metrics"]
    assert np.sum(first["transition_counts"])==7000
    np.testing.assert_allclose(np.sum(first["occupancy"],axis=1),1)
    np.testing.assert_array_equal(np.sum(first["occupancy_histograms"],axis=1),1000)
    assert len(first["switching"]["paths"]["sample_paths"])==8


def test_conditional_stress_volatility_and_psd(fitted):
    req=StressRequest(**PARAMS,weights=WEIGHTS,dependence={"volatility_multiplier":2})
    stats=ConditionalStatistics(fitted)
    out=stress_comparison(stats,req)
    assert out["scenarios"]["selected_covariance_shock"]["annualized_volatility"]==pytest.approx(
        2*out["scenarios"]["selected_state"]["annualized_volatility"])
    assert out["scenarios"]["predictive_mixture"]["gaussian_es"] == pytest.approx(
        stats.risk_summary(req)["mixture"]["gaussian_es"])


def test_future_data_modification_does_not_change_decisions_or_simulation_inputs(prices):
    cutoff=prices.index[-65]
    changed=prices.copy()
    future = changed.index > cutoff
    changed.loc[future] *= np.linspace(.6,1.4,future.sum())[:,None]
    calibration=Calibration(**PARAMS,as_of=cutoff.date())
    a,b=[RegimeModel(p,"Fixture",calibration) for p in (prices,changed)]
    assert a.dataset_id==b.dataset_id
    np.testing.assert_array_equal(a.filtered,b.filtered)
    np.testing.assert_array_equal(a.matrix,b.matrix)
    sa,sb=[ConditionalStatistics(m) for m in (a,b)]
    for fit_a,fit_b in zip(sa.states,sb.states):
        np.testing.assert_array_equal(fit_a.covariance,fit_b.covariance)
        np.testing.assert_array_equal(fit_a.mean,fit_b.mean)
    allocation=AllocationRequest(**PARAMS,as_of=cutoff.date())
    first = run_allocation(sa,allocation)["allocations"]
    second = run_allocation(sb,allocation)["allocations"]
    for key, result in first.items():
        assert isinstance(result,dict),(key,result)
        # Solvers may change the last bit with memory alignment. Keep the comparison
        # far tighter than the allocations' stated feasibility tolerance.
        assert result["weights"] == pytest.approx(second[key]["weights"],rel=0,abs=1e-12)
        assert result["annualized_volatility"] == pytest.approx(second[key]["annualized_volatility"],rel=0,abs=1e-14)

    request=SimulationRequest(**PARAMS,as_of=cutoff.date(),weights=WEIGHTS,simulations=1000,horizon=5)
    assert sa.risk_summary(request)["mixture"]==sb.risk_summary(request)["mixture"]
    assert switching_simulation(sa,request)["switching"]["metrics"]==switching_simulation(sb,request)["switching"]["metrics"]


def test_missing_rows_and_insufficient_hmm_history(prices):
    with pytest.raises(ValueError,match="training"):
        RegimeModel(prices.iloc[:300],"Fixture",Calibration(**PARAMS))
    changed=prices.copy()
    changed.loc[changed.index[-5],"GLD"]=np.nan
    fit=RegimeModel(changed,"Fixture",Calibration(**PARAMS))
    stats=ConditionalStatistics(fit)
    assert len(stats.frame)==PARAMS["estimation_window"]-2
    assert any("Incomplete" in warning for warning in fit.warnings)


def test_api_contract_all_variants(prices,monkeypatch):
    monkeypatch.setattr(routes,"load_prices",lambda _: (prices,"Fixture",None))
    client=TestClient(app)
    risk={**PARAMS,"weights":WEIGHTS}
    cases={"statistics":PARAMS,"covariance":PARAMS,"transitions":PARAMS,"uncertainty":PARAMS,
           "risk":risk,"optimize":PARAMS,"simulate":{**risk,"simulations":1000,"horizon":2},
           "stress":{**risk,"dependence":{"mode":"cross_asset_crowding","strength":.3}}}
    for route,body in cases.items():
        response=client.post("/api/regime-risk/"+route,json=body)
        assert response.status_code==200,(route,response.text)
        metadata=response.json()["metadata"]
        assert metadata["training_end"]<metadata["estimation_start"]<=metadata["decision_timestamp"]
    unknown=client.post("/api/regime-risk/risk",json={**risk,"misleading_unknown":5})
    invalid=client.post("/api/regime-risk/simulate",json={**risk,"transition_matrix":[[.4,.4],[.5,.5]]})
    assert unknown.status_code==invalid.status_code==422


def test_calm_to_stress_bridge_conditions_on_endpoint():
    from app.regime_risk.transitions import bridge_occupancy

    P = np.array([[.9,.1],[.25,.75]])
    p, endpoint = bridge_occupancy(P,2,0,1)
    calm_through_first_step = .9*.1
    stress_from_first_step = .1*.75
    assert endpoint == pytest.approx(calm_through_first_step + stress_from_first_step)
    assert p[0] == pytest.approx(calm_through_first_step / (2*endpoint))
    assert p.sum() == pytest.approx(1.)
    with pytest.raises(ValueError,match="unreachable"):
        bridge_occupancy(np.eye(2),2,0,1)
