"""Analytical references and chronological invariants for the risk engine."""
from math import log

import numpy as np
import pandas as pd
import pytest
from scipy.stats import chi2, norm
from sklearn.covariance import LedoitWolf

from app.data_engine import bundled_prices
from app.risk.backtest import backtest, coverage_tests
from app.risk.benchmark import benchmark_metrics
from app.risk.covariance import decompose, estimate_covariance
from app.risk.inputs import prepare_returns, validate_weights
from app.risk.performance import drawdown, performance, rolling_metrics
from app.risk.tail import estimate_tail


def series(values):
    return pd.Series(values, index=pd.bdate_range("2020-01-01", periods=len(values)))


@pytest.mark.parametrize(("confidence", "quantile", "es"), [
    (.90, .03, .10), (.95, .10, .10), (.975, .10, .10), (.99, .10, .10)
])
def test_historical_inverse_cdf_and_monetary_conversion(confidence, quantile, es):
    result = estimate_tail(series([-.10, -.03, -.01, 0, .01, .02, .03, .04, .05, .06]),
                           confidence, 1, "historical", notional=1_000_000)
    assert result["var"] == pytest.approx(quantile)
    assert result["expected_shortfall"] == pytest.approx(es)
    assert result["monetary_var"] == pytest.approx(quantile * 1e6)
    assert result["monetary_expected_shortfall"] == pytest.approx(es * 1e6)
    assert result["warnings"]


def test_weighted_es_uses_fractional_boundary_probability_and_ties():
    # Half-life one gives masses 1/7, 2/7, 4/7. At 90% the top observation
    # contributes all 10% of the required tail, despite its 1/7 mass.
    result = estimate_tail(series([-.3, -.1, -.1]), .90, 1, "ewma_historical", half_life=1)
    assert result["var"] == pytest.approx(.3)
    assert result["expected_shortfall"] == pytest.approx(.3)
    assert result["effective_observations"] == pytest.approx(49 / 21)
    # Uniform 15-observation sample: top 1.5 observations at 90%.
    result = estimate_tail(series([-.3, -.1, -.1] + [.02]*12), .90, 1, "historical")
    assert result["var"] == pytest.approx(.1)
    assert result["expected_shortfall"] == pytest.approx((.3 + .05) / 1.5)


def test_gaussian_uses_horizon_distribution_and_known_normal_es():
    r = series([.1, -.1, .2, -.2])
    losses = np.array([.01, -.08, .04])
    z = norm.ppf(.975)
    result = estimate_tail(r, .975, 2, "gaussian")
    assert result["horizon_observations"] == 3
    assert result["var"] == pytest.approx(losses.mean() + losses.std(ddof=1)*z)
    assert result["expected_shortfall"] == pytest.approx(losses.mean() + losses.std(ddof=1)*norm.pdf(z)/.025)


def test_cornish_fisher_matches_symmetric_four_point_moments():
    # For four centered points [-2,-1,1,2], adjusted Fisher kurtosis = -3.3.
    r = series(np.array([-2., -1., 1., 2.]) / 100)
    z = norm.ppf(.95)
    result = estimate_tail(r, .95, 1, "cornish_fisher")
    assert result["var"] == pytest.approx(np.sqrt(10/3)/100 * (z - 3.3/24*(z**3 - 3*z)))
    assert result["expected_shortfall"] is None


def test_contributions_for_negative_hedge_and_concentrated_portfolio():
    covariance = pd.DataFrame([[.04, -.018], [-.018, .01]], index=["SPY", "IEF"], columns=["SPY", "IEF"])
    result = decompose(covariance, pd.Series({"SPY": .9, "IEF": .1}), 1)
    sigma = np.sqrt(.9**2*.04 + 2*.9*.1*(-.018) + .1**2*.01)
    assert result["annualized_volatility"] == pytest.approx(sigma)
    assert result["assets"]["IEF"]["marginal"] == pytest.approx((.9*(-.018) + .1*.01)/sigma)
    assert result["assets"]["IEF"]["component"] < 0
    assert sum(item["component"] for item in result["assets"].values()) == pytest.approx(sigma)
    assert sum(result["asset_class_percent"].values()) == pytest.approx(1)
    assert result["diversification_ratio"] == pytest.approx((.9*.2 + .1*.1)/sigma)
    assert result["hhi"] == pytest.approx(.82)
    assert result["effective_holdings"] == pytest.approx(1/.82)
    focused = decompose(covariance.loc[["SPY"], ["SPY"]], pd.Series({"SPY": 1.}), 1)
    assert focused["annualized_volatility"] == pytest.approx(.2)
    assert focused["effective_holdings"] == 1


def test_perfectly_correlated_and_offsetting_assets_are_valid_singular_models():
    x = series([-.02, -.01, .01, .02])
    for sign, expected in ((1, x.std()), (-1, 0)):
        covariance, details = estimate_covariance(pd.DataFrame({"A": x, "B": sign*x}), "sample", 3, 60)
        assert details["rank"] == 1
        result = decompose(covariance, pd.Series({"A": .5, "B": .5}), 1)
        assert result["annualized_volatility"] == pytest.approx(expected)
        if sign == -1:
            assert result["assets"]["A"]["percent"] is None
            assert result["diversification_ratio"] is None


def test_covariance_estimators_match_independent_calculations():
    x = pd.DataFrame({"A": series([-.05, .02, .01, .07, -.01]),
                      "B": series([.03, .05, -.01, .01, -.05])})
    exp = np.exp(-np.arange(4, -1, -1)*5/(4*3))
    exp /= exp.sum()
    z = x.to_numpy() - exp @ x.to_numpy()
    expected = {"sample": np.cov(x.T), "rolling": np.cov(x.tail(3).T),
                "ledoit_wolf": LedoitWolf().fit(x).covariance_, "ewma": z.T @ np.diag(exp) @ z}
    for method, matrix in expected.items():
        computed, details = estimate_covariance(x, method, 3, 3)
        np.testing.assert_allclose(computed, matrix, atol=1e-15)
        assert details["observations"] == (3 if method == "rolling" else 5)
        assert np.linalg.eigvalsh(computed).min() >= -1e-15


def test_benchmark_regression_variance_and_active_return():
    b = series([-.02, -.01, 0., .01, .02])
    residual = series([.005, -.01, .01, -.01, .005])
    p = .001 + 1.5*b + residual
    result = benchmark_metrics(pd.DataFrame({"A": p, "B": b}), p, b, 1, 0)
    assert result["beta"] == pytest.approx(1.5)
    assert result["asset_beta"] == pytest.approx({"A": 1.5, "B": 1})
    assert result["alpha"] == pytest.approx(.001)
    tracking = np.sqrt(.5**2*b.var() + residual.var())
    assert result["tracking_error"] == pytest.approx(tracking)
    assert result["information_ratio"] == pytest.approx(.001/tracking)
    assert result["benchmark_correlation"] == pytest.approx(1.5*b.std()/p.std())
    assert result["systematic_variance"] + result["residual_variance"] == pytest.approx(p.var())


def test_performance_rolls_from_unit_wealth_and_applies_periodic_hurdle():
    r = series([-.2, .1, .15, -.1, .2])
    hurdle = .01
    result = performance(r, 2, (1 + hurdle)**2 - 1)
    excess = np.array(r) - hurdle
    downside = np.sqrt(2 * np.square(excess[excess < 0]).sum()/len(r))
    assert result["sharpe_ratio"] == pytest.approx(excess.mean()/r.std()*np.sqrt(2))
    assert result["sortino_ratio"] == pytest.approx(2*excess.mean()/downside)
    assert result["downside_deviation"] == pytest.approx(downside)
    expected_return = np.prod(1 + np.array(r))**(2/5) - 1
    assert result["annualized_return"] == pytest.approx(expected_return)
    assert result["calmar_ratio"] == pytest.approx(expected_return/.2)
    event = drawdown(r)
    assert (event["drawdown_duration"], event["recovery_duration"], event["underwater_duration"]) == (1, 2, 3)
    rolling = rolling_metrics(r, 2, 2)
    assert [point["value"] for point in rolling["rolling_max_drawdown"]] == pytest.approx([-.2, 0, -.1, -.1])
    assert rolling["rolling_volatility"][0]["value"] == pytest.approx(.3)


def test_zero_volatility_and_unrecovered_drawdown():
    p = performance(series([0.] * 4), 252, 0)
    assert p["daily_volatility"] == 0
    assert p["sharpe_ratio"] is None and p["sortino_ratio"] is None and p["calmar_ratio"] is None
    assert drawdown(series([-.3, .05]))["recovery_duration"] is None


def test_missing_returns_preserve_horizon_and_rolling_gaps():
    prices = pd.DataFrame({"A": series([100., 90., np.nan, 80., 88., 90., 92.])})
    returns, frequency, annual = prepare_returns(prices, {"A"}, "daily")
    assert frequency == "daily" and annual == 252
    assert returns.A.iloc[1:3].isna().all()
    tails = estimate_tail(returns.A, .95, 2, "historical")
    assert tails["horizon_observations"] == 2
    assert len(rolling_metrics(returns.A, 2, annual)["rolling_volatility"]) == 2
    with pytest.raises(ValueError, match="missing"):
        estimate_covariance(returns, "rolling", 5, 60)
    with pytest.raises(ValueError, match="Insufficient"):
        estimate_tail(returns.A, .95, 4, "historical")


def test_kupiec_and_christoffersen_against_explicit_likelihoods():
    flags = [False, False, True, True, False, True, False, False, True, True]
    result = coverage_tests(flags, .10)
    uc = 2*(10*log(.5) - 5*log(.1) - 5*log(.9))
    # Transition matrix [[2,3],[2,2]], Bernoulli probability 5/9 under independence.
    ind = 2*(2*log(2/5) + 3*log(3/5) + 4*log(.5) - 4*log(4/9) - 5*log(5/9))
    assert result["christoffersen"]["transitions"] == {"n00": 2, "n01": 3, "n10": 2, "n11": 2}
    for name, statistic, df in (("kupiec", uc, 1), ("christoffersen", ind, 1),
                                ("conditional_coverage", uc+ind, 2)):
        assert result[name]["statistic"] == pytest.approx(statistic)
        assert result[name]["p_value"] == pytest.approx(chi2.sf(statistic, df))
    zero = coverage_tests([False]*35, .1)
    assert zero["kupiec"]["statistic"] == pytest.approx(-70*log(.9))
    assert zero["christoffersen"]["statistic"] == 0


@pytest.mark.parametrize("method", ("historical", "gaussian", "cornish_fisher", "ewma_historical"))
def test_future_real_market_prices_and_weight_decisions_do_not_leak(method):
    prices, _ = bundled_prices()
    prices = prices[["SPY", "IEF"]].copy()
    cutoff = prices.index[-2]
    later = prices.index > cutoff
    changed = prices.copy()
    changed.loc[later, "SPY"] *= np.linspace(.55, 1.5, later.sum())
    original_schedule = [(prices.index[0], {"SPY": 1.}), (prices.index[-1], {"IEF": 1.})]
    altered_schedule = [(prices.index[0], {"SPY": 1.}), (prices.index[-2], {"IEF": .5, "SPY": .5})]

    def estimates(frame, schedule):
        returns, _, _ = prepare_returns(frame, {"SPY", "IEF"}, "native")
        result = backtest(returns, None, .95, method, 20, 2, schedule=schedule)
        assert result["mode"] == "historical_weights"
        for forecast in result["series"]:
            assert forecast["estimation_end"] < forecast["forecast_start"] < forecast["date"]
        return {row["date"]: row["var"] for row in result["series"] if row["date"] <= str(cutoff.date())}

    baseline = estimates(prices, original_schedule)
    assert baseline
    assert estimates(changed, altered_schedule) == baseline
    assert estimates(prices.loc[:cutoff], original_schedule) == baseline
    missing_realized = prices.copy()
    missing_realized.loc[cutoff, "SPY"] = np.nan
    assert estimates(missing_realized, original_schedule) == baseline


def test_historical_decision_between_closes_applies_to_next_investable_period():
    dates = pd.bdate_range("2020-01-01", periods=70)
    returns = pd.DataFrame({"A": .01, "B": -.02}, index=dates)
    origin = pd.Timestamp(dates[19])
    schedule = [(dates[0], {"A": 1.}), (origin.replace(hour=12), {"B": 1.})]
    result = backtest(returns, None, .95, "gaussian", 20, 2, schedule=schedule)
    first, second = result["series"][:2]
    assert first["weights"] == {"A": 1.}
    assert first["actual_loss"] == pytest.approx(1 - 1.01*.98)
    assert second["weights"] == {"B": 1.}
    assert first["date"] < second["forecast_start"]


@pytest.mark.parametrize("weights", ({}, {"A": .2}, {"A": 1.2, "B": -.2}, {"A": float("nan")}))
def test_invalid_weights_fail(weights):
    with pytest.raises(ValueError):
        validate_weights(weights)


def test_downsampling_uses_complete_bins_and_preserves_missing_last_quote():
    dates = pd.bdate_range("2021-01-01", "2021-02-17")
    prices = pd.DataFrame({"A": np.arange(len(dates)) + 100., "B": 200.}, index=dates)
    prices.loc["2021-01-15", "B"] = np.nan
    weekly, frequency, annualization = prepare_returns(prices, {"A", "B"}, "weekly")
    assert (frequency, annualization) == ("weekly", 52)
    assert weekly.index[-1] == pd.Timestamp("2021-02-12")
    assert weekly.loc["2021-01-08", "A"] == pytest.approx(.05)
    assert weekly.loc["2021-01-15":"2021-01-22", "B"].isna().all()
    monthly, frequency, annualization = prepare_returns(prices, {"A"}, "monthly")
    assert (frequency, annualization) == ("monthly", 12)
    assert monthly.empty  # February is incomplete, and January has no preceding bin.


def test_future_prices_change_realized_loss_only_for_existing_origin():
    dates = pd.bdate_range("2021-01-01", periods=80)
    rng = np.random.default_rng(42)
    prices = pd.DataFrame({"A": 100*np.exp(rng.normal(0, .005, len(dates)).cumsum())}, index=dates)
    shock = prices.copy()
    shock.loc[dates[21], "A"] *= .9
    gap = prices.copy()
    gap.loc[dates[21], "A"] = np.nan

    def first(frame):
        returns, _, _ = prepare_returns(frame, {"A"}, "daily")
        return backtest(returns, {"A": 1.}, .95, "historical", 20, 2)["series"][0]

    reference, shocked, missing = map(first, [prices, shock, gap])
    assert reference["var"] == shocked["var"] == missing["var"]
    assert reference["estimation_end"] == str(dates[20].date())
    # The first return cancels by the end of a two-period horizon, so shock the final quote too.
    assert reference["actual_loss"] == pytest.approx(shocked["actual_loss"])
    shock.loc[dates[22], "A"] *= .9
    assert first(shock)["actual_loss"] > reference["actual_loss"]
    assert missing["actual_loss"] is None and missing["exception"] is None
