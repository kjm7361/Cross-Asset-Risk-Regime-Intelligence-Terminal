from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.stats import norm
from .data_engine import returns

TRADING_DAYS = 252

def max_drawdown(r: pd.Series) -> float:
    wealth = (1 + r.dropna()).cumprod()
    return float((wealth / wealth.cummax() - 1).min()) if len(wealth) else 0.0

def periods_per_year(index: pd.Index) -> int:
    if len(index) < 2: return TRADING_DAYS
    days = float(pd.Series(pd.DatetimeIndex(index)).diff().dt.days.dropna().median())
    return 12 if days >= 20 else 52 if days >= 5 else TRADING_DAYS

def risk_metrics(r: pd.Series, confidence: float = .95, annualization: int | None = None) -> dict[str, float]:
    x = r.dropna().astype(float)
    if len(x) < 2: raise ValueError("at least two return observations are required")
    vol = float(x.std(ddof=1) * np.sqrt(annualization or periods_per_year(x.index)))
    q = float(x.quantile(1-confidence))
    es_tail = x[x <= q]
    return {"annualized_volatility": vol, "historical_var": -q,
            "historical_es": -float(es_tail.mean()), "max_drawdown": max_drawdown(x),
            "gaussian_var": -float(x.mean() + x.std(ddof=1)*norm.ppf(1-confidence))}

def portfolio_returns(price_frame: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    missing = set(weights) - set(price_frame.columns)
    if missing: raise ValueError(f"unknown assets: {', '.join(sorted(missing))}")
    r = returns(price_frame[list(weights)]).dropna()
    return r @ pd.Series(weights)

def classify_regime(r: pd.DataFrame, window: int = 3) -> pd.DataFrame:
    market = r.mean(axis=1, skipna=True)
    vol = market.rolling(window, min_periods=2).std() * np.sqrt(periods_per_year(market.index))
    threshold = vol.expanding(min_periods=3).median()
    labels = np.where(vol > threshold, np.where(market < 0, "Market stress", "High-volatility expansion"),
                      np.where(market < 0, "Defensive / contractionary", "Low-volatility expansion"))
    confidence = (vol.sub(threshold).abs() / threshold.replace(0, np.nan)).clip(0, 1).fillna(0)
    return pd.DataFrame({"regime": labels, "confidence": confidence}, index=r.index)

def risk_contributions(r: pd.DataFrame, weights: pd.Series) -> dict:
    cov = r.cov() * TRADING_DAYS
    w = weights.reindex(cov.columns).fillna(0).to_numpy()
    sigma = float(np.sqrt(w @ cov.to_numpy() @ w))
    mcr = cov.to_numpy() @ w / sigma if sigma else np.zeros_like(w)
    crc = w * mcr
    return {k: {"weight": float(w[i]), "marginal": float(mcr[i]), "component": float(crc[i]),
                "percent": float(crc[i]/sigma) if sigma else 0} for i, k in enumerate(cov.columns)}

