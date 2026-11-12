import numpy as np
import pandas as pd
from app.analytics import max_drawdown, risk_metrics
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
    m = risk_metrics(pd.Series([-.10,-.04,-.01,.01,.02,.03,.04,.05]), .75)
    assert m["historical_es"] >= m["historical_var"]

def test_duplicate_dates_rejected():
    import pytest
    idx = pd.to_datetime(["2024-01-01","2024-01-01"])
    with pytest.raises(Exception): validate_prices(pd.DataFrame({"A":[1,2]}, index=idx))

