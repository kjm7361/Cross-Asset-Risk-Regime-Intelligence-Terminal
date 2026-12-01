"""Loss distributions and coherent upper-tail functionals."""
import numpy as np
import pandas as pd
from scipy.stats import norm, skew, kurtosis

METHODS = ("historical", "gaussian", "cornish_fisher", "ewma_historical")
CONFIDENCES = (.90, .95, .975, .99)


class InsufficientTailData(ValueError):
    def __init__(self, observations):
        super().__init__('Insufficient complete compounded observations for tail estimation.')
        self.observations = observations


def horizon_returns(returns: pd.Series, horizon: int) -> pd.Series:
    if horizon < 1:
        raise ValueError("horizon must be positive")
    if horizon == 1:
        return returns.astype(float)
    return (1 + returns).rolling(horizon).apply(np.prod, raw=True) - 1


def uniform_sorted_tail(ascending, alpha):
    """Exact empirical tail with a shared ascending sort."""
    descending = ascending[::-1]
    size = alpha * len(descending)
    nearest = round(size)
    if nearest > 0 and abs(size-nearest) <= 8*np.finfo(float).eps*len(descending):
        size = float(nearest)
    whole = min(int(size), len(descending)-1)
    es = (descending[:whole].sum() + (size-whole)*descending[whole]) / size
    return float(descending[whole]), float(es)


def empirical_tail(losses: np.ndarray, weights: np.ndarray, alpha: float) -> tuple[float, float]:
    """VaR uses the inverse CDF; ES integrates the top alpha probability mass."""
    if np.all(weights == weights[0]):
        return uniform_sorted_tail(np.sort(losses), alpha)
    order = np.argsort(losses, kind="stable")[::-1]
    losses, weights = losses[order], weights[order]
    cumulative = np.cumsum(weights)
    threshold = min(np.searchsorted(cumulative, alpha + 8 * np.finfo(float).eps, side="right"), len(losses) - 1)
    previous = cumulative - weights
    mass = np.clip(alpha - previous, 0, weights)
    return float(losses[threshold]), float(losses @ mass / alpha)


def gaussian_loss(mean: float, volatility: float, confidence: float) -> tuple[float, float]:
    z = norm.ppf(confidence)
    return float(mean + volatility*z), float(mean + volatility*norm.pdf(z)/(1-confidence))


def estimate_tail(returns: pd.Series, confidence: float, horizon: int, method: str,
                  half_life: float = 60, notional: float = 1) -> dict:
    if confidence not in CONFIDENCES or method not in METHODS:
        raise ValueError("unsupported confidence or tail method")
    aggregated = horizon_returns(returns, horizon)
    valid = aggregated.notna().to_numpy()
    losses = -aggregated.to_numpy()[valid]
    n = len(losses)
    if n < (4 if method == "cornish_fisher" else 2):
        raise InsufficientTailData(n)
    alpha = 1 - confidence
    weights = np.full(n, 1 / n)
    if method == "ewma_historical":
        ages = (len(aggregated) - 1 - np.flatnonzero(valid)).astype(float)
        ages -= ages.min()
        weights = np.exp2(-ages / half_life)
        weights /= weights.sum()
    effective_n = float(1 / (weights @ weights))
    independent_approx = min(effective_n, n / horizon)
    warnings = []
    if independent_approx * alpha < 10:
        warnings.append("Fewer than 10 expected effective tail observations; estimates are statistically fragile.")
    if horizon > 1:
        warnings.append("Compounded estimation windows overlap; observations are dependent.")
    es = None
    if method in ("historical", "ewma_historical"):
        var, es = empirical_tail(losses, weights, alpha)
    else:
        mean = float(losses.mean())
        volatility = float(losses.std(ddof=1)) if np.ptp(losses) else 0.0
        z = norm.ppf(confidence)
        if method == "gaussian":
            _, es = gaussian_loss(mean, volatility, confidence)
        elif volatility:
            s, k = skew(losses, bias=False), kurtosis(losses, fisher=True, bias=False)
            correction = s / 6 * (z**2 - 1) + k / 24 * (z**3 - 3*z) - s**2 / 36 * (2*z**3 - 5*z)
            slope = 1 + s*z / 3 + k*(z**2 - 1) / 8 - s**2*(6*z**2 - 5) / 36
            if slope <= 0:
                warnings.append("Cornish–Fisher expansion is locally nonmonotone; VaR is unavailable.")
                z = None
            else:
                z += correction
            warnings.append("Cornish–Fisher VaR is a moment expansion sensitive to extreme skewness and kurtosis.")
        var = mean + volatility * z if z is not None else None
    return {"method": method, "var": var, "expected_shortfall": es,
            "monetary_var": var * notional if var is not None else None,
            "monetary_expected_shortfall": es * notional if es is not None else None,
            "horizon_observations": n, "effective_observations": effective_n,
            "expected_effective_tail_observations": independent_approx * alpha, "warnings": warnings}
