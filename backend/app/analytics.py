"""Market regimes and compatibility entry points for portfolio analytics."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data_engine import returns
from .risk.backtest import backtest
from .risk.benchmark import benchmark_metrics
from .risk.covariance import decompose, estimate_covariance
from .risk.inputs import validate_weights
from .risk.performance import drawdown_path, performance, rolling_metrics
from .risk.tail import CONFIDENCES, METHODS, estimate_tail, horizon_returns

TRADING_DAYS = 252


def max_drawdown(r: pd.Series) -> float:
    path = drawdown_path(r.dropna())
    return float(path.min()) if len(path) else 0.


def periods_per_year(index: pd.Index) -> int:
    if len(index) < 2 or not isinstance(index, pd.DatetimeIndex):
        return TRADING_DAYS
    days = float(index.to_series().diff().dt.days.dropna().median())
    return 12 if days >= 20 else 52 if days >= 5 else TRADING_DAYS


def validate_confidence(confidence: float) -> None:
    if confidence not in CONFIDENCES:
        raise ValueError("unsupported confidence level")


def risk_metrics(r: pd.Series, confidence: float = .95, annualization: int | None = None, horizon: int = 1,
                 risk_free_rate: float = 0., benchmark: pd.Series | None = None, rolling_window: int = 20) -> dict:
    x = r.dropna().astype(float)
    if len(x) < 2:
        raise ValueError("at least two return observations are required")
    annual = annualization or periods_per_year(r.index)
    result = performance(x, annual, risk_free_rate)
    result.update(annualized_volatility=result["realized_annualized_volatility"], beta=None, tracking_error=None)
    for method in ("historical", "gaussian"):
        tail = estimate_tail(r, confidence, horizon, method)
        result.update({f"{method}_var": tail["var"], f"{method}_es": tail["expected_shortfall"]})
    result.update(rolling_metrics(x, rolling_window, annual))
    if benchmark is not None:
        comparison = benchmark_metrics(x.to_frame("asset"), x, benchmark, annual, risk_free_rate)
        result.update(tracking_error=comparison["tracking_error"], beta=comparison["beta"])
    return result


def portfolio_returns(price_frame: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    weights = validate_weights(weights)
    missing = set(weights) - set(price_frame.columns)
    if missing:
        raise ValueError(f"unknown assets: {', '.join(sorted(missing))}")
    return returns(price_frame[list(weights)]).dropna() @ pd.Series(weights)


def classify_regime(r: pd.DataFrame, window: int = 3) -> pd.DataFrame:
    market = r.mean(axis=1, skipna=True)
    vol = market.rolling(window, min_periods=2).std() * np.sqrt(periods_per_year(market.index))
    threshold = vol.expanding(min_periods=3).median()
    labels = np.where(vol > threshold, np.where(market < 0, "Market stress", "High-volatility expansion"),
                      np.where(market < 0, "Defensive / contractionary", "Low-volatility expansion"))
    confidence = (vol.sub(threshold).abs() / threshold.replace(0, np.nan)).clip(0, 1).fillna(0)
    return pd.DataFrame({"regime": labels, "confidence": confidence}, index=r.index)


def risk_contributions(r: pd.DataFrame, weights: pd.Series, annualization: int | None = None) -> dict:
    covariance, _ = estimate_covariance(r, "sample", 20, 60)
    return decompose(covariance, weights.reindex(covariance.columns, fill_value=0),
                     annualization or periods_per_year(r.index))["assets"]


def var_backtest(r: pd.Series, confidence: float = .95, method: str = "historical",
                 estimation_window: int = 252, horizon: int = 1) -> dict:
    validate_confidence(confidence)
    if method not in METHODS:
        raise ValueError("unsupported backtest method")
    return backtest(r.to_frame("portfolio"), {"portfolio": 1.}, confidence, method, estimation_window, horizon)
