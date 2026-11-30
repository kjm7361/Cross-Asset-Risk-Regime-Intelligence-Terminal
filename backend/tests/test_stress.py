"""Independent numerical references and stress laboratory contracts."""
from datetime import date

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scipy.stats import norm

from app.config import settings
from app.main import app
from app.stress import routes
from app.stress.dependence import transform
from app.stress.factors import factor_fit, regress
from app.stress.historical import PERIODS, coverage
from app.stress.schemas import Calibration, CovarianceRequest, Dependence, HistoricalRequest, HypotheticalRequest, ReverseRequest, StressedSimulationRequest
from app.stress.service import StressEngine
from app.stress.shocks import PRESETS


@pytest.fixture
def daily():
    rng = np.random.default_rng(21)
    index = pd.bdate_range("2019-01-02", periods=440)
    market, rates = rng.normal(0, [.009, 2.], size=(len(index), 2)).T
    returns = {"SPY": market, "IEF": .2*market + .0001*np.roll(rates, 1), "GLD": rng.normal(0,.006,len(index)),
               "UUP": rng.normal(0,.004,len(index)), "DBC": rng.normal(0,.01,len(index))}
    prices = pd.DataFrame({k:100*np.cumprod(1+v) for k,v in returns.items()}, index=index)
    macro = pd.DataFrame({"yield_curve_slope": np.cumsum(rates)/100,
                          "credit_spread": np.cumsum(rng.normal(0, 3, len(index)))/100}, index=index)
    return prices, macro


@pytest.fixture
def data(daily):
    return StressEngine(daily[0], "Fixed test prices", daily[1])


def test_replay_compounding_pnl_and_drawdown_for_both_strategies():
    index = pd.bdate_range("2023-01-02", periods=10)
    r = np.array([[.2, 0], [-.2, .1], [0,.1]])
    prices = pd.DataFrame(np.vstack([np.ones((7,2)),np.cumprod(1+r, axis=0)])*100,
                          index=index, columns=["SPY","IEF"])
    engine = StressEngine(prices,"Fixture",None)
    window = {"start":index[-4].date(), "end":index[-1].date(),"benchmark":"SPY"}
    buy_hold = engine.replay(HistoricalRequest(portfolio={"weights":{"SPY":.5,"IEF":.5},"notional":100},
                                               window=window))
    periodic = engine.replay(HistoricalRequest(portfolio={"weights":{"SPY":.5,"IEF":.5},"notional":100,
                                               "strategy":"periodic","rebalance_interval":1},window=window))
    assert buy_hold["return_fraction"] == pytest.approx(.085)
    assert buy_hold["assets"]["SPY"]["monetary_pnl"] == pytest.approx(-2)
    assert buy_hold["benchmark_return"] == pytest.approx(-.04)
    assert buy_hold["maximum_drawdown"] == pytest.approx(1-1.03/1.1)
    assert buy_hold["recovery_duration"] is None
    assert periodic["return_fraction"] == pytest.approx(1.1*.95*1.05-1)
    assert periodic["worst_daily_loss"] == pytest.approx(.05)
    for result in (buy_hold,periodic):
        assert sum(a["monetary_pnl"] for a in result["assets"].values()) == pytest.approx(result["monetary_pnl"])


def test_coverage_rejects_missing_prices_and_out_of_range(daily):
    p,_ = daily
    start, end = p.index[50],p.index[75]
    assert coverage(p,["SPY","GLD"],"custom","Custom",start.date(),end.date())[0]["available"]
    p = p.copy()
    p.loc[p.index[55], "GLD"] = np.nan
    row = coverage(p,["SPY","GLD"],"custom","Custom",start.date(),end.date())[0]
    assert not row["available"] and "consecutive" in row["reason"]
    assert not coverage(p,["SPY"],"early","Early",date(2008,1,1),date(2008,12,31))[0]["available"]


def test_direct_asset_and_monetary_contributions(data):
    body = HypotheticalRequest(portfolio={"weights":{"SPY":.6,"IEF":.4},"notional":2_000_000},
                               shock={"asset_shocks":{"SPY":-.2,"IEF":.03}})
    result = data.hypothetical(body)
    assert result["return_fraction"] == pytest.approx(-.108)
    assert result["monetary_pnl"] == pytest.approx(-216000)
    assert result["assets"]["SPY"]["monetary_pnl"] == pytest.approx(-240000)
    assert sum(a["monetary_pnl"] for a in result["assets"].values()) == pytest.approx(result["monetary_pnl"])


def test_duration_bp_conversion_and_reverse_yield(data):
    portfolio = {"weights":{"SPY":.6,"IEF":.4}}
    result = data.hypothetical(HypotheticalRequest(portfolio=portfolio,shock={"treasury_yield_bp":100,"durations":{"IEF":7.5}}))
    assert result["assets"]["IEF"]["asset_return"] == pytest.approx(-.075)
    assert result["return_fraction"] == pytest.approx(-.03)
    reversed_result = data.reverse(ReverseRequest(portfolio=portfolio,target_loss=.06,kind="treasury_yield_bp",
                                                  exposure="treasury",durations={"IEF":7.5},lower=0,upper=300))
    assert reversed_result["shock"] == pytest.approx(200)
    assert reversed_result["loss"] == pytest.approx(.06)


@pytest.mark.parametrize("preset", list(PRESETS))
def test_every_hypothetical_preset_executes(data, preset):
    result = data.hypothetical(HypotheticalRequest(portfolio={"weights":{"SPY":.6,"IEF":.4}},
                                                  shock={"presets":[preset]}))
    assert np.isfinite(result["monetary_pnl"])
    assert result["metadata"]["model"] in ("deterministic_shock","factor_estimate")


def test_overlapping_shocks_are_explicit_and_unknown_assets_rejected(data):
    params = {"portfolio":{"weights":{"SPY":1}}}
    with pytest.raises(ValueError,match="allow_overlap"):
        data.hypothetical(HypotheticalRequest(**params,shock={"asset_shocks":{"SPY":-.1},"factor_shocks":{"equity":-.1}}))
    result = data.hypothetical(HypotheticalRequest(**params,shock={"asset_shocks":{"SPY":-.1},
                                                "factor_shocks":{"equity":-.1},"allow_overlap":True}))
    assert result["return_fraction"] == pytest.approx(-.2)
    with pytest.raises(ValueError,match="holdings"):
        data.hypothetical(HypotheticalRequest(**params,shock={"asset_shocks":{"IEF":-.1}}))


def test_ols_and_ridge_coefficients_against_hand_calculations():
    x = np.array([[-1.,2],[0,0],[1,2],[0,4]])
    y = (1.5+x@np.array([2.,-.5]))[:,None]
    beta, intercept, residual, *_ = regress(x,y,"ols",1)
    np.testing.assert_allclose(beta[:,0],[2.,-.5])
    np.testing.assert_allclose(intercept,[1.5])
    np.testing.assert_allclose(residual,0,atol=1e-12)
    # Orthogonal columns of standardized design have norm squared 4.
    ridge = regress(x,y,"ridge",4)[0]
    np.testing.assert_allclose(ridge[:,0],[1.,-.25])


def test_factor_macro_in_basis_points_and_no_future_leakage(daily):
    p,m = daily
    cutoff = p.index[-60]
    calibration = Calibration(as_of=cutoff.date(),estimation_window=200)
    fit = factor_fit(p,m,["IEF"],["equity","yield_curve_bp"],calibration)
    assert fit["assets"]["IEF"]["coefficients"]["yield_curve_bp"] == pytest.approx(.0001,rel=1e-7)
    assert fit["assets"]["IEF"]["coefficients"]["equity"] == pytest.approx(.2)
    assert fit["units"]["yield_curve_bp"] == "basis points"
    p2,m2 = p.copy(),m.copy()
    p2.loc[p2.index>cutoff] *= 4
    m2.loc[m2.index>cutoff] += 30
    assert factor_fit(p2,m2,["IEF"],["equity","yield_curve_bp"],calibration) == fit
    with pytest.raises(ValueError,match="insufficient"):
        factor_fit(p,m,["IEF"],["equity"],Calibration(estimation_window=20))
    with pytest.raises(ValueError,match="FRED"):
        factor_fit(p,None,["IEF"],["credit_spread_bp"],calibration)


@pytest.mark.parametrize("mode", ["none","equity_crowding","cross_asset_crowding","equity_bond_reversal"])
def test_covariance_transform_psd_diagonal_and_correlation(mode):
    assets = ["SPY","IWM","IEF"]
    base = pd.DataFrame(np.array([[1,.2,-.3],[.2,1,-.1],[-.3,-.1,1]])*.0001,index=assets,columns=assets)
    config = Dependence(mode=mode,strength=0 if mode=="none" else 1,volatility_multiplier=2)
    changed, _ = transform(base,{"missing_rows":0},config)
    np.testing.assert_allclose(np.diag(changed),np.diag(base)*4)
    assert np.linalg.eigvalsh(changed).min() >= -1e-12
    if mode=="equity_crowding":
        assert changed.loc["SPY","IWM"] == pytest.approx(.0004)
    elif mode=="equity_bond_reversal":
        assert changed.loc["SPY","IEF"] == pytest.approx(-4*base.loc["SPY","IEF"])


def test_stressed_gaussian_var_es_reference_and_point_in_time(data, daily):
    cutoff = daily[0].index[-55]
    request=CovarianceRequest(portfolio={"weights":{"SPY":1}},
        calibration={"as_of":cutoff.date(),"confidence":.975,"estimation_window":60},
        dependence={"volatility_multiplier":2},mean_shocks={"SPY":-.005})
    result=data.covariance(request)
    returns=daily[0].loc[:cutoff,"SPY"].pct_change().tail(60)
    sd=2*returns.std()
    z=norm.ppf(.975)
    assert result["stressed"]["gaussian_var"] == pytest.approx(-returns.mean()+.005+sd*z)
    assert result["stressed"]["gaussian_es"] == pytest.approx(-returns.mean()+.005+sd*norm.pdf(z)/.025)
    altered=daily[0].copy()
    altered.loc[altered.index>cutoff,"SPY"] *= 5
    changed=StressEngine(altered,data.source,daily[1]).covariance(request)
    for key in ("baseline","stressed","estimation_end","observations"):
        assert changed[key] == result[key]
    assert changed["metadata"]["dataset_id"] == result["metadata"]["dataset_id"]


def test_reverse_asset_root_and_unreachable_target(data):
    body={"portfolio":{"weights":{"SPY":.6,"IEF":.4}},"target_loss":.15,"kind":"asset","exposure":"SPY"}
    result=data.reverse(ReverseRequest(**body))
    assert result["status"]=="converged"
    assert result["shock"] == pytest.approx(-.25)
    result=data.reverse(ReverseRequest(**body,lower=-.1))
    assert result["status"]=="unreachable" and result["shock"] is None


def test_conditional_monte_carlo_reuse_seed_and_optimizer(data):
    portfolio={"optimizer":{"assets":["SPY","IEF","GLD"],"method":"minimum_variance","constraints":{"default_weight":{"minimum":.1}}},
               "notional":2_000_000}
    body=StressedSimulationRequest(portfolio=portfolio,dependence={"volatility_multiplier":2},simulations=2000,horizon=1)
    first,second=data.monte_carlo(body),data.monte_carlo(body)
    for mode in ("baseline","stressed"):
        assert first[mode]["metrics"] == second[mode]["metrics"]
        assert first[mode]["metadata"]["seed"]==42
        assert first[mode]["metadata"]["optimization_method"]=="minimum_variance"
        assert all(weight >= .1-1e-7 for weight in first[mode]["metadata"]["weights"].values())
    assert first["baseline"]["metadata"]["weights"]==first["stressed"]["metadata"]["weights"]
    assert first["stressed"]["metrics"]["standard_deviation"] == pytest.approx(2*first["baseline"]["metrics"]["standard_deviation"],rel=1e-10)


def test_historical_optimizer_calibrates_before_first_close(data, daily):
    request=HistoricalRequest(portfolio={"optimizer":{"assets":["SPY","IEF"],"method":"minimum_variance",
                              "constraints":{"default_weight":{"minimum":.2}}}},
                              window={"scenario":"covid_2020"})
    result=data.replay(request)
    altered=daily[0].copy()
    altered.loc[altered.index>"2020-02-28","SPY"] *= 1.1
    changed=StressEngine(altered,data.source,daily[1]).replay(request)
    assert changed["metadata"]["weights"] == result["metadata"]["weights"]
    assert changed["return_fraction"] != result["return_fraction"]


def test_route_contract_and_durable_scenario_save(monkeypatch,tmp_path,data):
    monkeypatch.setattr(settings,"data_dir",tmp_path)
    monkeypatch.setattr(routes,"engine",lambda:data)
    client=TestClient(app)
    portfolio={"name":"Current","weights":{"SPY":.6,"IEF":.4}}
    alternate={"name":"Equal","optimizer":{"assets":["SPY","IEF"],"method":"equal_weight"}}
    shock={"asset_shocks":{"SPY":-.2}}
    scenario={"name":"Equity shock","shock":shock}
    dependence={"mode":"cross_asset_crowding","strength":.25}
    requests={
        "historical/coverage":{"assets":["SPY","IEF"]},
        "historical":{"portfolio":portfolio,"window":{"scenario":"covid_2020"}},
        "hypothetical":{"portfolio":portfolio,"shock":shock},
        "factors":{"portfolio":portfolio,"factors":["equity","yield_curve_bp"]},
        "covariance":{"portfolio":portfolio,"dependence":dependence},
        "reverse":{"portfolio":portfolio,"kind":"asset","exposure":"SPY","target_loss":.1},
        "monte-carlo":{"portfolio":portfolio,"dependence":dependence,"simulations":1000},
        "compare":{"portfolios":[portfolio,alternate],"scenarios":[scenario,{"name":"Volatility","dependence":dependence,
                                                                            "mean_shocks":{"SPY":-.005}}]},
    }
    responses={}
    for path,payload in requests.items():
        response=client.post(f"/api/stress/{path}",json=payload)
        assert response.status_code==200,(path,response.text)
        responses[path]=response.json()
    assert len(responses["historical/coverage"]["scenarios"])==len(PERIODS)
    rows=responses["compare"]["rows"]
    assert len(rows)==4
    assert rows[0]["result"]["monetary_pnl"]==responses["hypothetical"]["monetary_pnl"]
    assert rows[1]["result"]["stressed"]["gaussian_var"]>responses["covariance"]["stressed"]["gaussian_var"]
    saved=client.post("/api/stress/saved",json={"name":"Durable test","configuration":requests["compare"]})
    assert saved.status_code==201,saved.text
    item=saved.json()
    assert item["resolved"][0]["weights"]==portfolio["weights"]
    assert TestClient(app).get("/api/stress/saved/"+item["id"]).json()==item
    assert client.get("/api/stress/saved").json()==[item]
    assert client.get("/api/stress/saved/missing").status_code==404
    assert client.post("/api/stress/hypothetical",json={"portfolio":portfolio,"shock":{"asset_shocks":{"SPY":-1}}}).status_code==422
