import numpy as np
import pandas as pd
from ..execution.matrices import get_frame, matrix_key


def validate_weights(weights: dict[str, float]) -> dict[str, float]:
    values = np.asarray(list(weights.values()))
    if not len(values) or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("weights must be finite, nonnegative and nonempty")
    if abs(values.sum() - 1) > 1e-6:
        raise ValueError("weights must sum to 1")
    total = float(values.sum())
    return {ticker: weight / total for ticker, weight in weights.items() if weight > 0}


def normalize_assets(assets: list[str]) -> list[str]:
    normalized = [asset.strip().upper() for asset in assets]
    if any(not asset for asset in normalized) or len(set(normalized)) != len(normalized):
        raise ValueError("select unique, nonempty asset tickers")
    return normalized


def prices_at(prices: pd.DataFrame, as_of) -> pd.DataFrame:
    if as_of is None:
        return prices
    selected = prices.loc[:pd.Timestamp(as_of)]
    if selected.empty:
        raise ValueError("market data are unavailable on or before the valuation date")
    return selected


def prepare_returns(prices: pd.DataFrame, assets: set[str], requested: str) -> tuple[pd.DataFrame, str, int]:
    if missing := assets - set(prices):
        raise ValueError(f"unknown assets: {', '.join(sorted(missing))}")
    x = prices.loc[:, sorted(assets)]
    if len(x) < 3:
        raise ValueError("at least three price observations are required")
    if np.isinf(x.to_numpy()).any():
        raise ValueError("prices contain infinite observations")
    # Infer from a fixed initial prefix so appending later data cannot change the forecast frequency.
    initial = x.index[:21]
    days = (initial[1:] - initial[:-1]).days
    native = "monthly" if np.median(days) >= 20 else "weekly" if np.median(days) >= 5 else "daily"
    annual = {"daily": 252, "weekly": 52, "monthly": 12}
    frequency = native if requested == "native" else requested
    if annual[frequency] > annual[native]:
        raise ValueError(f"{frequency} returns are unavailable from {native} prices")
    if frequency != "daily":
        period = "W-FRI" if frequency == "weekly" else "M"
        if frequency == native:
            labels = x.index.to_period(period)
            if labels.has_duplicates:
                raise ValueError(f"multiple prices occur in a native {frequency} period")
            index = pd.period_range(labels[0], labels[-1], freq=period)
            dates = pd.Series(x.index, index=labels).reindex(index)
            x = x.set_axis(labels).reindex(index)
            # Keep actual native quote dates and insert a missing row for absent periods.
            x.index = pd.DatetimeIndex(dates.fillna(pd.Series(index.to_timestamp(how="end").normalize(), index=index)))
        else:
            rule = "W-FRI" if frequency == "weekly" else "ME"
            x = x.resample(rule).agg(lambda column: column.iloc[-1] if len(column) else np.nan)
            # Only calendar bins knowable by the final recorded quote are included.
            x = x.loc[:prices.index[-1]]
    key = ("scheduled-returns-v1",frequency,matrix_key(x))
    return get_frame(key,lambda:x.pct_change(fill_method=None).iloc[1:]), frequency, annual[frequency]


def weighted_returns(returns: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    return returns.loc[:, list(weights)] @ pd.Series(weights)
