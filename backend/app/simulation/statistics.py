"""Conditional-on-calibration Monte Carlo summaries."""
import numpy as np
from scipy.stats import binom, kurtosis, skew

from ..risk.tail import CONFIDENCES, empirical_tail

PERCENTILES = (1, 5, 25, 50, 75, 95, 99)
Z95 = 1.959963984540054


def percentile_map(values):
    return dict(zip(map(str, PERCENTILES), np.percentile(values, PERCENTILES).tolist()))


def empirical_quantile_interval(ordered, probability):
    n = len(ordered)
    # Ranks are one-based; use floor/ceiling binomial bounds with finite-support endpoints.
    low, high = binom.ppf([.025, .975], n, probability).astype(int)
    return float(ordered[max(low-1, 0)]), float(ordered[min(high, n-1)])


def normal_estimate(value, se):
    return {"estimate": value, "standard_error": se, "interval_95": (value-Z95*se, value+Z95*se)}


def tail(losses, confidence, ordered=None):
    alpha = 1-confidence
    var, es = empirical_tail(losses, np.full(len(losses), 1/len(losses)), alpha)
    if ordered is None:
        ordered = np.sort(losses)
    # The ES influence function has the same variance as the scaled positive excess.
    excess = np.maximum(losses-var, 0) / alpha
    se = float(excess.std(ddof=1) / np.sqrt(len(losses)))
    return {"estimate": var, "interval_95": empirical_quantile_interval(ordered, confidence)}, normal_estimate(es, se)


def probability(outcomes):
    n = len(outcomes)
    p = float(np.mean(outcomes))
    se = np.sqrt(p*(1-p)/n)
    scale = 1 + Z95**2/n
    center = (p + Z95**2/(2*n))/scale
    half = Z95*np.sqrt(p*(1-p)/n + Z95**2/(4*n*n))/scale
    return {"estimate": p, "standard_error": se, "interval_95": (max(0., center-half), min(1., center+half))}


def histogram(values, bins=48):
    if np.ptp(values) == 0:
        # Use a single sensible-width bin with machine-relative scale.
        midpoint = float(values[0])
        offset = max(abs(midpoint) * 1e-6, 1e-8)
        return {"edges": [midpoint-offset, midpoint+offset], "counts": [len(values)]}
    counts, edges = np.histogram(values, bins=bins)
    return {"edges": edges.tolist(), "counts": counts.tolist()}


def diagnostics(returns, terminal_wealth, drawdowns, request):
    losses = -returns
    ordered = np.sort(losses)
    n = len(returns)
    values = request.notional * terminal_wealth
    sd = float(returns.std(ddof=1)) if np.ptp(returns) else 0.
    var, es = tail(losses, request.confidence, ordered)
    scale = max(1., float(np.max(np.abs(returns))))
    standardized = (returns - returns.mean()) / sd if sd > np.finfo(float).eps*scale else None
    metrics = {
        "mean_return": normal_estimate(float(returns.mean()), sd/np.sqrt(n)),
        "median_return": {"estimate": float(np.median(returns)), "interval_95": empirical_quantile_interval(-ordered[::-1], .5)},
        "standard_deviation": sd, "var": var, "expected_shortfall": es,
        "monetary_var": var["estimate"]*request.notional,
        "monetary_expected_shortfall": es["estimate"]*request.notional,
        "loss_probability": probability(losses > 0),
        "threshold_probability": probability(losses > request.loss_threshold),
        "loss_threshold": request.loss_threshold,
        "median_terminal_value": float(np.median(values)),
        "skewness": float(skew(standardized, bias=False)) if standardized is not None else None,
        "excess_kurtosis": float(kurtosis(standardized, bias=False)) if standardized is not None else None,
        "return_percentiles": percentile_map(returns),
        "terminal_value_percentiles": percentile_map(values),
        "drawdown_percentiles": percentile_map(drawdowns),
    }
    distributions = {"returns": histogram(returns), "losses": histogram(losses),
                     "terminal_values": histogram(values), "maximum_drawdown": histogram(drawdowns)}
    sensitivity = {}
    for confidence in CONFIDENCES:
        point_var, point_es = empirical_tail(losses, np.full(n, 1/n), 1-confidence)
        sensitivity[str(confidence)] = {"var": point_var, "expected_shortfall": point_es}
    return metrics, distributions, sensitivity


def convergence(losses, confidence):
    n = len(losses)
    sample_sizes = sorted({n, *[size for size in (1000, 2000, 5000, 10_000, 25_000, 50_000) if size < n]})
    points = []
    for count in sample_sizes:
        var, es = tail(losses[:count], confidence)
        points.append({"simulations": count, "var": var["estimate"], "expected_shortfall": es["estimate"],
                       "var_interval_95": var["interval_95"], "es_standard_error": es["standard_error"]})
    return points
