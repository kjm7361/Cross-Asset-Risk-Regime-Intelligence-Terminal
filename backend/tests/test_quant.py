import numpy as np
import pandas as pd
from scipy.stats import norm
from app.analytics import max_drawdown, risk_metrics, risk_contributions, var_backtest, horizon_returns
from app.data_engine import returns, validate_prices

def test_arithmetic_returns_known_values():
    p = pd.DataFrame({"A":[100.,110.,99.]}, index=pd.date_range("2024-01-01", periods=3))
    assert np.allclose(returns(p)["A"], [.1,-.1])

def test_log_returns_known_values():
    p = pd.DataFrame({"A":[100.,110.]}, index=pd.date_range("2024-01-01", periods=2))
    assert np.isclose(returns(p, log=True).iloc[0,0], np.log(1.1))

def test_drawdown_known_value():
    assert np.isclose(max_drawdown(pd.Series([.1,-.2,.05])), -.2)

def test_expected_shortfall_not_less_than_var():
    m = risk_metrics(pd.Series([-.10,-.04,-.01,.01,.02,.03,.04,.05]), .90)
    assert m["historical_es"] >= m["historical_var"]

def test_duplicate_dates_rejected():
    import pytest
    idx = pd.to_datetime(["2024-01-01","2024-01-01"])
    with pytest.raises(Exception): validate_prices(pd.DataFrame({"A":[1,2]}, index=idx))

def test_gaussian_var_and_es_known_case():
    x=pd.Series([-1.,1.],index=pd.bdate_range("2024-01-01",periods=2))
    m=risk_metrics(x,.95,annualization=1)
    sigma=x.std(ddof=1); z=norm.ppf(.05)
    assert np.isclose(m["gaussian_var"],-sigma*z)
    assert np.isclose(m["gaussian_es"],sigma*norm.pdf(z)/.05)

def test_horizon_returns_are_compounded():
    x=pd.Series([.1,-.1,.2])
    assert np.allclose(horizon_returns(x,2).dropna(),[-.01,.08])

def test_sharpe_sortino_tracking_error_and_beta_known_cases():
    idx=pd.bdate_range("2024-01-01",periods=5); benchmark=pd.Series([-.02,-.01,0,.01,.02],index=idx)
    portfolio=2*benchmark
    m=risk_metrics(portfolio,.95,annualization=1,benchmark=benchmark)
    assert np.isclose(m["beta"],2)
    assert np.isclose(m["tracking_error"],benchmark.std(ddof=1))
    assert np.isclose(m["sharpe_ratio"],0)
    assert m["sortino_ratio"] is not None

def test_zero_volatility_is_handled_without_infinity():
    x=pd.Series([.01,.01,.01,.01])
    m=risk_metrics(x,.95,annualization=1)
    assert m["annualized_volatility"]==0
    assert m["sharpe_ratio"] is None
    assert m["sortino_ratio"] is None

def test_missing_observations_are_dropped_and_zero_variance_benchmark_is_safe():
    idx=pd.bdate_range("2024-01-01",periods=6)
    x=pd.Series([.01,np.nan,-.02,.03,np.nan,.01],index=idx)
    benchmark=pd.Series([.01,.01,.01,.01,.01,.01],index=idx)
    m=risk_metrics(x,.95,annualization=1,benchmark=benchmark,rolling_window=2)
    assert np.isfinite(m["annualized_volatility"])
    assert m["beta"] is None
    assert len(m["rolling_volatility"])==3

def test_risk_contributions_sum_to_portfolio_volatility():
    idx=pd.bdate_range("2024-01-01",periods=4)
    r=pd.DataFrame({"A":[.01,-.01,.02,0],"B":[0,.01,-.01,.02]},index=idx); w=pd.Series({"A":.6,"B":.4})
    result=risk_contributions(r,w,annualization=1)
    cov=r.cov(); sigma=np.sqrt(w.to_numpy()@cov.to_numpy()@w.to_numpy())
    assert np.isclose(sum(v["component"] for v in result.values()),sigma)
    assert np.isclose(sum(v["percent"] for v in result.values()),1)

def test_var_backtest_known_exception_count_and_tests():
    idx=pd.bdate_range("2020-01-01",periods=100)
    x=pd.Series(np.r_[np.zeros(20),np.tile([0,0,0,0,0,0,0,0,0,-1.],8)],index=idx)
    result=var_backtest(x,.90,"historical",20,1)
    assert result["available"] is True
    assert result["exceptions"]==8
    assert 0<=result["kupiec"]["p_value"]<=1
    assert 0<=result["christoffersen"]["p_value"]<=1

def test_var_backtest_short_sample_is_explicitly_unavailable():
    x=pd.Series(np.linspace(-.02,.02,40))
    result=var_backtest(x,.95,"gaussian",20,1)
    assert result["available"] is False and result["observations"]==20

def test_invalid_confidence_and_short_horizon_sample_rejected():
    import pytest
    with pytest.raises(ValueError): risk_metrics(pd.Series([-.1,.1]),.96)
    with pytest.raises(ValueError): risk_metrics(pd.Series([-.1,.1]),.95,horizon=3)

