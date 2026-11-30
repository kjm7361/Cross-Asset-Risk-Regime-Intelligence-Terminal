"""Independent public references and deterministic metamorphic checks."""
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.covariance import LedoitWolf

from app.data_engine import DataError, dataset_version, returns, validate_prices
from app.dependencies import correlation_network, covariance_matrix, pca_analysis
from app.portfolio.optimizer import PortfolioOptimizer
from app.portfolio.schemas import OptimizationRequest
from app.regime_risk.statistics import total_covariance
from app.regime_risk.transitions import forecasts
from app.regimes import build_features, filtered_probabilities
from app.risk.benchmark import benchmark_metrics
from app.risk.covariance import decompose
from app.risk.performance import drawdown
from app.risk.schemas import PortfolioRequest
from app.risk.service import PortfolioSnapshot
from app.risk.tail import empirical_tail, gaussian_loss


FIXTURES = json.loads((Path(__file__).parent / "benchmarks/quantitative_reference.json").read_text())["fixtures"]


def as_prices(sample):
    return pd.DataFrame(np.vstack([np.ones(sample.shape[1]), np.cumprod(1+sample, axis=0)]),
                        columns=["SPY", "IEF"], index=pd.bdate_range("2020-01-02", periods=len(sample)+1))


def reference(case):
    x = case["inputs"]
    match case["id"]:
        case "GMV-2":
            # Balanced sign combinations have zero means and unit covariance after scaling.
            design = np.tile([[1, 1], [1, -1], [-1, 1], [-1, -1]], (10, 1))*np.sqrt(39/40)
            sample = design @ np.linalg.cholesky(x["covariance"]).T
            fit = PortfolioOptimizer(as_prices(sample), "fixture", OptimizationRequest(
                assets=["SPY", "IEF"], method="minimum_variance", estimation_window=40))
            return list(fit.optimize(include_frontier=False)["weights"].values())
        case "NORMAL-95":
            return gaussian_loss(x["mean"], x["sigma"], x["confidence"])
        case "DISCRETE-95":
            return empirical_tail(np.array(x["losses"]), np.array(x["weights"]), 1-x["confidence"])
        case "MIX-COV":
            mean, cov = total_covariance(np.array(x["means"])[:, None], np.array(x["variances"])[:, None, None], np.array(x["probabilities"]))
            return [mean[0], cov[0, 0]]
        case "MARKOV-HIT":
            last = forecasts(np.array(x["initial"]), np.array(x["transition"]), x["horizon"], x["target"])[-1]
            return [last["probabilities"][1], last["first_passage"]]
        case "GAP-RETURN":
            values = returns(pd.DataFrame({"SPY":x["prices"]}, index=pd.bdate_range("2020-01-02", periods=4))).SPY
            return [None if pd.isna(v) else v for v in values]
        case "DRAWDOWN-4":
            event = drawdown(pd.Series(x["returns"]))
            return {key:event[key] for key in case["expected"]}
        case _:
            raise AssertionError(case["id"])


@pytest.mark.parametrize("case", FIXTURES, ids=lambda fixture: fixture["id"])
def test_reference_fixture(case):
    actual, expected = reference(case), case["expected"]
    pairs = ((actual[key], value) for key, value in expected.items()) if isinstance(expected, dict) else zip(actual, expected, strict=True)
    for observed, target in pairs:
        assert observed == (pytest.approx(target, abs=case["atol"], rel=0) if target is not None else None)


def test_hmm_forward_and_smoothing_against_latent_path_enumeration():
    from hmmlearn.hmm import GaussianHMM
    from scipy.stats import norm

    model = GaussianHMM(n_components=2, covariance_type="diag")
    model.startprob_ = np.array([1., 0.])
    model.transmat_ = np.array([[.7, .3], [.15, .85]])
    model.means_ = np.array([[0.], [2.]])
    model.covars_ = np.array([[1.], [.5]])
    x = np.array([[.4], [1.5], [-.3]])
    filtered, predicted = filtered_probabilities(model, x)
    def enumerate_paths(n):
        masses = {}
        for path in itertools.product(range(2), repeat=n):
            mass = model.startprob_[path[0]]
            for i, state in enumerate(path):
                mass *= norm.pdf(x[i, 0], model.means_[state, 0], np.sqrt([1., .5][state]))
                if i:
                    mass *= model.transmat_[path[i-1],state]
            masses[path] = mass
        return masses
    for i in range(len(x)):
        masses = enumerate_paths(i+1)
        assert filtered[i,1] == pytest.approx(sum(m for p,m in masses.items() if p[-1]==1)/sum(masses.values()))
    masses = enumerate_paths(len(x))
    assert model.score(x) == pytest.approx(np.log(sum(masses.values())))
    np.testing.assert_allclose(model.predict_proba(x)[:,1], [sum(m for p,m in masses.items() if p[i]==1)/sum(masses.values()) for i in range(len(x))])
    np.testing.assert_allclose(predicted[1:], filtered[:-1] @ model.transmat_)
    # Extreme emission evidence must not revive a state with structurally zero prior.
    exact, _ = filtered_probabilities(model, np.array([[500.]]))
    assert exact[0].tolist() == [1., 0.]


def test_asset_beta_uses_the_same_benchmark_rows_in_both_moments():
    index = pd.bdate_range("2024-01-02", periods=4)
    benchmark = pd.Series([-.03, .01, .02, .10], index=index)
    asset = 2*benchmark
    asset.iloc[-1] = np.nan
    result = benchmark_metrics(asset.to_frame("A"), benchmark, benchmark, 252, 0)
    assert result["asset_beta"]["A"] == pytest.approx(2)


def test_network_does_not_turn_undefined_correlation_into_zero_edges():
    prices = as_prices(np.column_stack([np.linspace(-.02,.02,40),np.zeros(40)]))
    for method in ("pearson", "spearman"):
        assert correlation_network(prices, 30, 0, method)["edges"] == []


def test_pca_eigenvalues_and_reconstruction_against_numpy():
    x = np.random.default_rng(77).normal(size=(31,4))
    x[:,1] += x[:,0]
    result = pca_analysis(pd.DataFrame(x))
    corr = np.corrcoef(x, rowvar=False)
    eigenvalues = np.linalg.eigvalsh(corr)[::-1]
    loadings = np.asarray(result["loadings"])
    np.testing.assert_allclose(result["eigenvalues"], eigenvalues, atol=1e-12)
    np.testing.assert_allclose(loadings @ loadings.T, np.eye(4), atol=1e-12)
    np.testing.assert_allclose((loadings.T*eigenvalues) @ loadings, corr, atol=1e-12)


@pytest.mark.parametrize("rho", [-.999999, -.8, 0., .8, 1.])
def test_euler_finite_difference_and_asset_permutation(rho):
    matrix = np.array([[.04,.02*rho],[.02*rho,.01]])
    weights = np.array([.82,.18])
    labels = ["SPY","IEF"]
    result = decompose(pd.DataFrame(matrix,index=labels,columns=labels), pd.Series(weights,index=labels), 1)
    def objective(w):
        return np.sqrt(w @ matrix @ w)
    for i, ticker in enumerate(labels):
        shift = np.eye(2)[i]*1e-6
        assert result["assets"][ticker]["marginal"] == pytest.approx((objective(weights+shift)-objective(weights-shift))/2e-6, abs=1e-9)
    assert sum(row["component"] for row in result["assets"].values()) == pytest.approx(objective(weights))
    reversed_fit = decompose(pd.DataFrame(matrix[::-1,::-1],index=labels[::-1],columns=labels[::-1]), pd.Series(weights,index=labels), 1)
    assert reversed_fit["annualized_volatility"] == pytest.approx(result["annualized_volatility"])


def test_ledoit_wolf_same_calibration_universe_matches_optimizer_even_at_zero_weight():
    prices = as_prices(np.random.default_rng(18).normal(size=(60,2), scale=[.02,.01]))
    optimizer = PortfolioOptimizer(prices,"fixture",OptimizationRequest(assets=["IEF","SPY"], method="minimum_variance",
        covariance="ledoit_wolf", estimation_window=60, constraints={"asset_weights":{"SPY":{"maximum":0}}}))
    optimized = optimizer.optimize(include_frontier=False)
    assert optimized["weights"]["SPY"] == 0
    risk = PortfolioSnapshot(prices,"fixture",PortfolioRequest(weights=optimized["weights"], calibration_assets=["IEF","SPY"],
        covariance="ledoit_wolf",estimation_window=60))
    reference_cov = LedoitWolf().fit(returns(prices)[["IEF","SPY"]].to_numpy()).covariance_
    np.testing.assert_allclose(optimizer.covariance, reference_cov)
    assert risk.covariance()[0]["annualized_volatility"] == pytest.approx(optimized["annualized_volatility"])
    np.testing.assert_allclose(covariance_matrix(returns(prices), "sample"), np.cov(returns(prices).T))


def test_market_features_lag_same_day_macro_observations():
    rng = np.random.default_rng(81)
    idx = pd.bdate_range("2020-01-02", periods=110)
    prices = pd.DataFrame(np.exp(np.cumsum(rng.normal(0,.02,(110,5)), axis=0)), index=idx, columns=["SPY","IEF","SHY","LQD","HYG"])
    macro = pd.DataFrame({"credit_spread":rng.normal(size=110), "yield_curve_slope":rng.normal(size=110)}, index=idx)
    cutoff = idx[90]
    baseline = build_features(prices, macro=macro).loc[:cutoff]
    macro.loc[cutoff:] += 100
    prices.loc[idx[91]:] *= 100
    pd.testing.assert_frame_equal(build_features(prices, macro=macro).loc[:cutoff], baseline)


def test_price_validation_and_provenance_distinguish_asset_identity():
    frame = as_prices(np.array([[.1,.2],[-.1,-.2]]))
    assert dataset_version(frame,"fixture") != dataset_version(frame.rename(columns={"SPY":"GLD"}),"fixture")
    frame.iloc[-1,0] = np.inf
    with pytest.raises(DataError, match="finite"):
        validate_prices(frame)


def test_legacy_walk_forward_carries_training_posterior_and_ignores_future(monkeypatch):
    from scipy.stats import norm
    from app.regimes import walk_forward_probabilities
    from hmmlearn.hmm import GaussianHMM

    model = GaussianHMM(n_components=2, covariance_type="diag")
    model.startprob_ = np.array([.95,.05])
    model.transmat_ = np.array([[.9,.1],[.12,.88]])
    model.means_ = np.array([[0.,0.],[1.,1.]])
    model.covars_ = np.array([[1.,1.],[1.,1.]])
    monkeypatch.setattr("app.regimes.fit_gaussian_hmm", lambda *args, **kwargs: model)
    time = pd.bdate_range("2024-01-01",periods=8)
    sample = pd.DataFrame({"market_return":[1.,2.,3.,4.,18.,-10.,0.,4.],
                           "realized_volatility":[2.,4.,6.,8.,36.,20.,5.,8.]}, index=time)
    prior = model.startprob_.copy()
    train = sample.iloc[:4].to_numpy()
    scaled = (train-train.mean(axis=0))/train.std(axis=0)
    for row in scaled:
        posterior = prior*np.prod(norm.pdf(row,model.means_),axis=1)
        prior = posterior/posterior.sum() @ model.transmat_
    forecasts = walk_forward_probabilities(sample,n_states=2,minimum_train=4,refit_interval=4)
    assert forecasts[0]["predicted"] == pytest.approx(prior)
    sample.iloc[5:] *= 100
    revised = walk_forward_probabilities(sample,n_states=2,minimum_train=4,refit_interval=4)
    assert revised[0] == forecasts[0]


def test_gaussian_simulated_tails_against_analytic_loss_distribution():
    from statistics import NormalDist
    from app.simulation.models import gaussian
    from math import exp, pi, sqrt

    count = 50000
    mu, sigma, confidence = -.001, .02, .95
    outcomes = gaussian(np.random.default_rng(708), count, 1, np.array([mu]), np.array([[sigma]]))
    var, es = empirical_tail(-outcomes[:,0,0], np.full(count,1/count), 1-confidence)
    z = NormalDist().inv_cdf(confidence)
    density = exp(-z*z/2)/sqrt(2*pi)
    # Four asymptotic standard errors for the quantile. The ES tolerance is
    # four standard errors from the Gaussian positive-part second moment.
    alpha = 1-confidence
    se_var = sigma*sqrt(confidence*alpha/count)/density
    excess_mean = density-z*alpha
    excess_second = alpha*(1+z*z)-z*density
    se_es = sigma*sqrt((excess_second-excess_mean**2)/count)/alpha
    assert var == pytest.approx(-mu+sigma*z, abs=4*se_var)
    assert es == pytest.approx(-mu+sigma*density/alpha, abs=4*se_es)


def test_three_asset_frontier_matches_equality_constrained_kkt():
    labels = ["SPY", "IEF", "GLD"]
    signs = np.array(list(itertools.product([-1, 1], repeat=3))*5)
    target_daily_cov = np.diag([.0004, .0001, .00025])
    sample = (signs*np.sqrt(39/40)) @ np.linalg.cholesky(target_daily_cov).T
    idx = pd.bdate_range("2021-01-04", periods=len(sample)+1)
    prices = pd.DataFrame(np.vstack([np.ones(3), np.cumprod(1+sample, axis=0)]), index=idx, columns=labels)
    means = np.array([.09,.04,.06])
    optimizer = PortfolioOptimizer(prices,"fixture",OptimizationRequest(
        assets=labels, estimation_window=40, frontier_points=8,
        expected_returns={"method":"custom","annual_returns":dict(zip(labels,means))}))
    frontier = optimizer.frontier()
    last_mean, last_vol = -np.inf, -np.inf
    interior = 0
    for point in frontier:
        w = np.array([point["weights"][asset] for asset in labels])
        actual_mean = means@w
        actual_vol = np.sqrt(252*(w@target_daily_cov@w))
        assert actual_mean >= last_mean-1e-8
        assert actual_vol >= last_vol-1e-8
        assert point["annualized_volatility"] == pytest.approx(actual_vol, abs=1e-9)
        a = np.stack([np.ones(3),means])
        inv_cov = np.linalg.inv(target_daily_cov)
        reference = inv_cov@a.T@np.linalg.solve(a@inv_cov@a.T,[1,actual_mean])
        if np.min(reference)>1e-5:
            np.testing.assert_allclose(w,reference,atol=1e-6,rtol=0)
            interior += 1
        last_mean,last_vol = actual_mean,actual_vol
    assert interior >= 2
    assert frontier[-1]["expected_return"] == pytest.approx(max(means))


def test_legacy_hmm_validation_score_is_conditional_and_absorbing_duration_unbounded(monkeypatch):
    from hmmlearn.hmm import GaussianHMM
    from sklearn.preprocessing import StandardScaler
    from app.regimes import fit_hmm_candidates

    model = GaussianHMM(n_components=2,covariance_type="diag")
    model.startprob_ = np.array([1.,0.])
    model.transmat_ = np.eye(2)
    model.means_ = np.array([[0.,0.],[2.,2.]])
    model.covars_ = np.ones((2,2))
    monkeypatch.setattr("app.regimes.fit_gaussian_hmm",lambda *args,**kwargs:model)
    rng = np.random.default_rng(11)
    frame = pd.DataFrame(rng.normal(size=(124,2)), index=pd.bdate_range("2020-01-01", periods=124),
                         columns=["market_return","equity_bond_correlation"])
    output = fit_hmm_candidates(frame, states=(2,), train_fraction=.75)
    training, validation = frame.iloc[:93],frame.iloc[93:]
    tail = StandardScaler().fit(training).transform(validation)
    # The chain stays in state zero, with independent unit Gaussian coordinates.
    reference = np.sum(-np.log(2*np.pi)-np.square(tail).sum(axis=1)/2)
    assert output["candidates"][0]["validation_log_likelihood"] == pytest.approx(reference)
    assert output["expected_durations"] == [None,None]
    assert output["state_statistics"][1]["volatility"] is None


def test_public_benchmark_contract_separates_reference_and_critique_cases():
    from math import sqrt

    data = json.loads((Path(__file__).parent / "benchmarks/quantitative_reference.json").read_text())
    assert data["partition"] == "public_development"
    assert {"fixture_id", "method"} <= set(data["required_provenance"])
    critiques = {case["id"]:case for case in data["methodology_fixtures"]}
    ids = [case["id"] for case in data["fixtures"]] + list(critiques)
    assert len(ids) == len(set(ids))
    assert {case["expected"]["error_code"] for case in critiques.values()} == {
        "incorrect_annualization", "future_information", "budget_constraint", "unsupported_causal_inference",
    }
    for case in critiques.values():
        assert case["expected"]["accepted"] is False
        assert case["derivation"] and case["assumptions"] and case["atol"] >= 0
    case = critiques["ERR-ANNUALIZATION"]
    assert case["expected"]["annualized_volatility"] == pytest.approx(
        case["inputs"]["daily_volatility"] * sqrt(case["inputs"]["periods_per_year"]), abs=case["atol"])
    case = critiques["ERR-WEIGHTS"]
    assert sum(case["candidate"]["weights"]) == pytest.approx(case["expected"]["weight_sum"], abs=case["atol"])
    case = critiques["ERR-CUTOFF"]
    assert pd.Timestamp(case["candidate"]["last_fit_observation"]) > pd.Timestamp(case["inputs"]["decision_date"])
