import numpy as np


def portfolio_paths(returns, weights, rebalance_interval=None):
    """Normalized wealth, excluding the initial day."""
    if not np.isfinite(returns).all() or np.any(returns <= -1):
        raise ValueError("simulated daily asset return at or below −100%, or non-finite; price paths are invalid. "
                         "Use an alternative model, a larger Student-t degree of freedom, or a lower-volatility calibration.")
    horizon = returns.shape[1]
    interval = rebalance_interval or horizon
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        if interval == 1:
            wealth = np.cumprod(1 + returns @ weights, axis=1)
        else:
            wealth = np.empty(returns.shape[:2])
            capital = 1.
            for start in range(0, horizon, interval):
                section = slice(start, start + interval)
                assets = np.cumprod(1 + returns[:, section], axis=1)
                # Use gains near unit wealth to avoid spurious loss events from weight rounding.
                gains = 1 + (assets - 1) @ weights
                change = np.where(gains > .5, gains, assets @ weights)
                wealth[:, section] = capital * change
                capital = wealth[:, min(start + interval, horizon)-1, None]
    if np.any(wealth <= 0) or not np.isfinite(wealth).all():
        raise ValueError("simulated wealth exceeded representable positive values")
    return wealth


def maximum_drawdowns(wealth):
    peak = np.maximum.accumulate(np.maximum(wealth, 1.), axis=1)
    np.divide(wealth, peak, out=peak)
    np.subtract(1, peak, out=peak)
    return np.max(peak, axis=1)
