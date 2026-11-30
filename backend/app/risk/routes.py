from contextlib import contextmanager

import pandas as pd
from fastapi import APIRouter, HTTPException

from ..config import settings
from ..data_engine import load_prices
from .backtest import backtest
from .covariance import METHODS
from .inputs import prepare_returns, prices_at
from .schemas import (BacktestResponse, BenchmarkResponse, ContributionResponse, CovarianceComparison,
                      DrawdownResponse, PortfolioRequest, RollingResponse, SensitivityRequest,
                      SensitivityResponse, SummaryResponse, TailResponse, VaRBacktestRequest)
from .sensitivity import sensitivity
from .service import PortfolioSnapshot, TAIL_ASSUMPTIONS, envelope, metadata

router = APIRouter(prefix="/api/risk", tags=["portfolio risk"])


@contextmanager
def validated():
    try:
        yield
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "INVALID_RISK_INPUT", "message": str(exc)}) from exc


def snapshot(body):
    prices, source, _ = load_prices(settings.data_dir)
    return PortfolioSnapshot(prices, source, body)


@router.post("", response_model=SummaryResponse)
def summary(body: PortfolioRequest):
    with validated():
        return snapshot(body).summary()


def tail(body, methods):
    portfolio = snapshot(body)
    estimates = portfolio.tail(methods, partial=True)
    warnings = [warning for estimate in estimates.values() for warning in estimate["warnings"]]
    return portfolio.response(warnings, TAIL_ASSUMPTIONS, estimates=estimates, notional=body.notional)


@router.post("/var", response_model=TailResponse)
def value_at_risk(body: PortfolioRequest):
    with validated():
        return tail(body, ("historical", "gaussian", "cornish_fisher", "ewma_historical"))


@router.post("/expected-shortfall", response_model=TailResponse)
def expected_shortfall(body: PortfolioRequest):
    with validated():
        return tail(body, ("historical", "gaussian", "ewma_historical"))


@router.post("/contributions", response_model=ContributionResponse)
def contributions(body: PortfolioRequest):
    with validated():
        portfolio = snapshot(body)
        result, details = portfolio.covariance()
        return portfolio.response(details["warnings"], estimator=body.covariance,
                                  decomposition=result, covariance=details)


@router.post("/rolling", response_model=RollingResponse)
def rolling(body: PortfolioRequest):
    with validated():
        portfolio = snapshot(body)
        result = portfolio.rolling()
        warnings = [] if result["rolling_volatility"] else ["No complete rolling window is available."]
        return portfolio.response(warnings, rolling=result)


@router.post("/drawdown", response_model=DrawdownResponse)
def drawdown(body: PortfolioRequest):
    with validated():
        portfolio = snapshot(body)
        return portfolio.response(drawdown=portfolio.drawdown())


@router.post("/benchmark", response_model=BenchmarkResponse)
def benchmark(body: PortfolioRequest):
    with validated():
        portfolio = snapshot(body)
        result = portfolio.benchmark()
        return portfolio.response(result["warnings"], benchmark=result)


@router.post("/covariance-comparison", response_model=CovarianceComparison)
def covariance_comparison(body: PortfolioRequest):
    with validated():
        portfolio = snapshot(body)
        models = {}
        warnings = []
        for method in METHODS:
            try:
                result, details = portfolio.covariance(method)
            except ValueError as exc:
                models[method] = str(exc)
                warnings.append(f"{method}: {exc}")
            else:
                models[method] = portfolio.response(details["warnings"], estimator=method,
                                                    decomposition=result, covariance=details)
        return portfolio.response(warnings, models=models)


@router.post("/sensitivity", response_model=SensitivityResponse)
def risk_sensitivity(body: SensitivityRequest):
    with validated():
        prices, source, _ = load_prices(settings.data_dir)
        return sensitivity(prices, source, body)


@router.post("/backtest", response_model=BacktestResponse)
def backtest_risk(body: VaRBacktestRequest):
    with validated():
        prices, source, _ = load_prices(settings.data_dir)
        prices = prices_at(prices, body.as_of)
        schedule = [(pd.Timestamp(decision.as_of), decision.weights) for decision in body.weight_history]
        assets = set(body.weights or {}).union(*(weights for _, weights in schedule))
        weights = body.weights
        if body.calibration_assets:
            assets = set(body.calibration_assets)
            weights = {asset: body.weights.get(asset, 0.) for asset in body.calibration_assets}
        returns, frequency, annual = prepare_returns(prices, assets, body.return_frequency)
        result = backtest(returns, weights, body.confidence, body.method, body.estimation_window,
                          body.horizon, body.tail_half_life, schedule, body.forecast_from)
        series = result["series"]
        assumptions = {**TAIL_ASSUMPTIONS,
                       "forecasts": "Rolling training precedes the start close-to-close interval. Realized horizons do not overlap.",
                       "weights": "Each forecast uses weights effective at its origin. Realized returns use weights available at each preceding close.",
                       "rebalancing": "Targets are rebalanced at the observation frequency, without costs or slippage.",
                       "tail_half_life": body.tail_half_life}
        meta = metadata(prices, source, body, returns, frequency, annual, "out_of_sample", assumptions, result["warnings"])
        meta.update(estimation_start=series[0]["estimation_start"] if series else None,
                    estimation_end=series[-1]["estimation_end"] if series else None,
                    observations=result["observations"])
        return {**envelope(meta), "method": body.method,
                "estimation_window": body.estimation_window, "result": result}
