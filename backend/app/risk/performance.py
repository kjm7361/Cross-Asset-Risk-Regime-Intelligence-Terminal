"""Performance of periodic simple returns with a starting wealth of one."""
import numpy as np
import pandas as pd


def drawdown_path(returns: pd.Series) -> pd.Series:
    wealth = (1 + returns).cumprod()
    peak = wealth.cummax().clip(lower=1)
    return (wealth / peak - 1).clip(upper=0)


def date_label(index) -> str:
    return index.date().isoformat() if hasattr(index, "date") else str(index)


def drawdown(returns: pd.Series) -> dict:
    path = drawdown_path(returns)
    trough = int(path.argmin())
    worst = float(path.iloc[trough])
    if worst == 0:
        return {"max_drawdown": 0., "peak": None, "trough": None, "recovery": None,
                "drawdown_duration": 0, "recovery_duration": 0, "underwater_duration": 0}
    peaks = np.flatnonzero(path.iloc[:trough].to_numpy() == 0)
    peak = int(peaks[-1]) if len(peaks) else -1
    recoveries = np.flatnonzero(path.iloc[trough + 1:].to_numpy() == 0)
    recovery = int(recoveries[0]) + trough + 1 if len(recoveries) else None
    return {"max_drawdown": worst, "peak": date_label(path.index[peak]) if peak >= 0 else None,
            "trough": date_label(path.index[trough]),
            "recovery": date_label(path.index[recovery]) if recovery is not None else None,
            "drawdown_duration": trough - peak,
            "recovery_duration": recovery - trough if recovery is not None else None,
            "underwater_duration": (recovery if recovery is not None else len(path) - 1) - peak}


def performance(returns: pd.Series, annualization: int, annual_risk_free: float) -> dict:
    sigma = float(returns.std(ddof=1)) if returns.nunique() > 1 else 0.
    rate = np.expm1(np.log1p(annual_risk_free) / annualization)
    excess = returns - rate
    downside = float(np.sqrt(np.mean(np.minimum(excess, 0)**2) * annualization))
    annual_return = float(np.expm1(np.log1p(returns).sum() * annualization / len(returns))) if returns.min() > -1 else -1.
    worst = drawdown(returns)["max_drawdown"]
    return {"period_volatility": sigma, "daily_volatility": sigma if annualization == 252 else None,
            "realized_annualized_volatility": sigma * np.sqrt(annualization),
            "annualized_return": annual_return, "downside_deviation": downside,
            "sharpe_ratio": float(excess.mean() * np.sqrt(annualization) / sigma) if sigma else None,
            "sortino_ratio": float(excess.mean() * annualization / downside) if downside else None,
            "calmar_ratio": annual_return / -worst if worst else None, "max_drawdown": worst}


def rolling_metrics(returns: pd.Series, window: int, annualization: int) -> dict:
    rolling = returns.rolling(window)
    volatility = rolling.std(ddof=1) * np.sqrt(annualization)

    def worst_drawdown(values):
        wealth = np.r_[1., np.cumprod(1 + values)]
        return float(np.min(wealth / np.maximum.accumulate(wealth) - 1))

    worst = rolling.apply(worst_drawdown, raw=True)
    return {"rolling_volatility": points(volatility), "rolling_max_drawdown": points(worst)}


def points(series: pd.Series) -> list[dict]:
    return [{"date": date_label(date), "value": float(value)} for date, value in series.dropna().items()]
