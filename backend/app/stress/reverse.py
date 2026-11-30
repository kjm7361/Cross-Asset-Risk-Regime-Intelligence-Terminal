import numpy as np
from scipy.optimize import brentq

from .factors import factor_fit
from .schemas import Shock


def reverse(prices, macro, weights, request):
    kind, exposure = request.kind, request.exposure
    unit = "decimal return"
    fit = None
    if kind == "asset":
        if exposure not in weights:
            raise ValueError("reverse asset must be a portfolio holding")
        slopes = {exposure: 1.}
        Shock(asset_shocks={exposure: request.lower})
        Shock(asset_shocks={exposure: request.upper})
    elif kind == "factor":
        Shock(factor_shocks={exposure: request.lower})
        Shock(factor_shocks={exposure: request.upper})
        fit = factor_fit(prices, macro, list(weights), [exposure], request.calibration)
        unit = fit["units"][exposure]
        slopes = {asset: row["coefficients"][exposure] for asset, row in fit["assets"].items()}
    else:
        if not request.durations or set(request.durations)-set(weights):
            raise ValueError("provide modified durations for the portfolio's exposures")
        Shock(treasury_yield_bp=request.lower)
        Shock(treasury_yield_bp=request.upper)
        slopes = {asset: -duration/10_000 for asset, duration in request.durations.items()}
        unit = "basis points"
    lo, hi = request.lower, request.upper
    if any(min(lo*coef, hi*coef) <= -1 for coef in slopes.values()):
        raise ValueError("reverse model bounds imply an asset return at or below −100%; narrow the search interval")
    slope = -sum(weights[asset]*beta for asset, beta in slopes.items())
    points = [{"shock": float(x), "loss": float(x*slope)} for x in np.linspace(lo, hi, 33)]
    result = {"status": "unreachable", "shock": None, "loss": None, "target": request.target_loss,
              "iterations": 0, "sensitivity": points, "unit": unit}
    f = lambda value: value*slope-request.target_loss
    for end in (lo, hi):
        if abs(f(end)) <= 1e-12:
            result.update(status="converged", shock=end, loss=end*slope)
            return result, fit, slopes
    if f(lo)*f(hi) > 0:
        return result, fit, slopes
    root, diagnostics = brentq(f, lo, hi, full_output=True)
    result.update(status="converged", shock=root, loss=root*slope, iterations=diagnostics.iterations)
    return result, fit, slopes
