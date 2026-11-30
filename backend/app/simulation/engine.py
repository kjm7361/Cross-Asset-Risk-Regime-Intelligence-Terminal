"""Chronological model calibration and bounded Monte Carlo execution."""
from time import perf_counter

import numpy as np
import pandas as pd

from ..data_engine import dataset_version
from ..portfolio.optimizer import PortfolioOptimizer, expected_asset_returns
from ..portfolio.schemas import OptimizationRequest
from ..risk.covariance import estimate_covariance
from ..risk.inputs import prepare_returns
from .models import covariance_factor, eligible_block_starts, gaussian, historical_bootstrap, student_t
from .paths import maximum_drawdowns, portfolio_paths
from .statistics import convergence, diagnostics

MODELS = ("gaussian", "student_t", "bootstrap")
FAN_PATHS = 8192
SAMPLE_PATHS = 8
MAX_ASSET_DRAWS = 500_000_000
MIN_OBSERVATIONS = 20


def calibrate(prices, source, request, *, require_covariance):
    if request.as_of is not None:
        prices = prices.loc[:pd.Timestamp(request.as_of)]
    assets = (request.optimizer.assets if request.optimizer is not None else
              request.calibration_assets or list(request.weights))
    if len(assets) > 40 or request.simulations * request.horizon * len(assets) > MAX_ASSET_DRAWS:
        raise ValueError("simulation exceeds the 40-asset or 500 million asset-day draw limit")
    if request.optimizer is not None:
        optimizer = PortfolioOptimizer(prices, source, OptimizationRequest(
            **request.optimizer.model_dump(), estimation_window=request.estimation_window,
            return_frequency="daily", covariance=request.covariance, confidence=request.confidence,
            rolling_window=request.rolling_window, covariance_span=request.covariance_span,
            expected_returns=request.expected_returns))
        assets = optimizer.assets
        matrix, covariance_details = optimizer.covariance, optimizer.covariance_details
        weights = None
    else:
        matrix, covariance_details = None, None
        weights = request.weights

    returns, _, annual = prepare_returns(prices, set(assets), "daily")
    sample = returns.loc[:, assets].tail(request.estimation_window)
    clean = sample.dropna()
    if len(clean) < MIN_OBSERVATIONS:
        raise ValueError("Monte Carlo simulation requires at least 20 complete daily returns")
    if request.optimizer is not None:
        weights = optimizer.optimize(include_frontier=False)["weights"]
    means = expected_asset_returns(clean, assets, request.expected_returns, annual) / annual
    factor = None
    if require_covariance:
        if matrix is None:
            matrix, covariance_details = estimate_covariance(sample, request.covariance,
                                                             request.rolling_window, request.covariance_span)
        factor = covariance_factor(matrix.to_numpy())
    warnings = []
    if len(clean) < len(sample):
        warnings.append(f"Excluded {len(sample)-len(clean)} incomplete rows; block sampling respects those gaps.")
    if len(sample) < request.estimation_window:
        warnings.append("The available history is shorter than the requested estimation window.")
    metadata = {"dataset_id": dataset_version(prices, source), "source": source, "as_of": request.as_of,
                "estimation_start": clean.index[0], "estimation_end": clean.index[-1], "observations": len(clean),
                "seed": request.seed, "simulations": request.simulations, "horizon": request.horizon,
                "notional": request.notional, "confidence": request.confidence,
                "weights": dict(zip(assets, (float(weights.get(asset, 0)) for asset in assets))),
                "calibration_assets": assets, "optimization_method": request.optimizer.method if request.optimizer else None,
                "configured_covariance": request.covariance, "warnings": warnings}
    return sample.to_numpy(), means, factor, covariance_details, metadata


def simulate(request, calibration, model, *, include_paths=True, include_convergence=True, draw_override=None):
    start = perf_counter()
    historical, means, factor, covariance_details, base = calibration
    n, horizon = request.simulations, request.horizon
    gaussian_seed, radial_seed, selection_seed = np.random.SeedSequence(request.seed).spawn(3)
    rng = np.random.default_rng(gaussian_seed)
    radial = np.random.default_rng(radial_seed)
    selector = np.random.default_rng(selection_seed)
    weights = np.asarray(list(base["weights"].values()))
    terminal, drawdowns = np.empty(n), np.empty(n)
    if include_paths:
        selected = np.sort(selector.choice(n, min(FAN_PATHS, n), replace=False))
        fan = np.empty((len(selected), horizon + 1))
        fan[:, 0] = request.notional
    else:
        selected = np.empty(0, dtype=int)
    assumptions = ["Synthetic paths conditional on the fitted daily model. Intervals quantify simulation sampling error only.",
                   "Simple asset returns compound without trading costs. The terminal loss is one minus normalized wealth.",
                   "Values at or below −100% for any daily asset return invalidate the run."]
    warnings = list(base["warnings"])
    length, starts = None, None
    if model == "bootstrap":
        if request.expected_returns.method != "historical":
            raise ValueError("historical bootstrap requires historical expected returns; it samples unmodified vectors")
        length = request.block_length if request.bootstrap_method == "moving_block" else 1
        starts = eligible_block_starts(historical, length)
        if len(starts) < (2 if length > 1 else MIN_OBSERVATIONS):
            raise ValueError("insufficient complete contiguous observations for the bootstrap block length")
        assumptions.append("Historical vectors are sampled with replacement. The configured covariance estimator does not change bootstrap draws.")
        if length > 1:
            by_offset = np.stack([historical[starts+offset].mean(axis=0) for offset in range(length)])
            offset_counts = np.bincount(np.arange(horizon) % length, minlength=length)
            means = np.average(by_offset, weights=offset_counts, axis=0)
            assumptions.append("Moving blocks preserve modeled ordering within blocks; block boundaries are independent.")
            if len(starts) < 20:
                warnings.append("Fewer than 20 eligible moving-block starts; historical coverage is limited.")
    elif draw_override is not None:
        assumptions.append("Daily innovations are independent conditional on the simulated Markov state sequence.")
    elif model == "student_t":
        assumptions.append("Independent daily multivariate Student-t draws use a shared radial scale across assets and match fitted covariance.")
        if request.degrees_of_freedom <= 4:
            warnings.append("The daily Student-t fourth moment is infinite at these degrees of freedom; empirical kurtosis and SE estimates can be unstable.")
    else:
        assumptions.append("Independent daily multivariate normal simple returns use the fitted drift and covariance.")
    if length is None:
        warnings.extend(covariance_details["warnings"])
    if n*(1-request.confidence) < 30:
        warnings.append("The selected confidence leaves fewer than 30 expected simulated tail outcomes.")
    if include_paths and n > FAN_PATHS:
        warnings.append(f"Fan quantiles use a uniform fixed-seed sample of {FAN_PATHS:,} paths; terminal risk uses all simulations.")
    assumptions.append("Hold asset units throughout." if request.strategy == "buy_and_hold"
                       else f"Reset to target weights every {request.rebalance_interval} trading days.")
    chunk = min(512, max(1, 500_000 // (horizon*len(weights))))
    for first in range(0, n, chunk):
        last = min(first+chunk, n)
        size = last-first
        if draw_override is not None:
            draws = draw_override(rng, radial, size, horizon)
        elif model == "gaussian":
            draws = gaussian(rng, size, horizon, means, factor)
        elif model == "student_t":
            draws = student_t(rng, radial, size, horizon, means, factor, request.degrees_of_freedom)
        else:
            draws = historical_bootstrap(rng, size, horizon, historical, length, starts)
        wealth = portfolio_paths(draws, weights, request.rebalance_interval)
        # The conservative upper bound keeps squared deviations and notional conversion finite.
        if np.max(wealth) > 1e100:
            raise ValueError("simulated wealth exceeds the supported numerical range")
        terminal[first:last] = wealth[:, -1]
        drawdowns[first:last] = maximum_drawdowns(wealth)
        if include_paths:
            left, right = selected.searchsorted([first, last])
            fan[left:right, 1:] = request.notional*wealth[selected[left:right]-first]
    returns = terminal-1
    metrics, distributions, sensitivity = diagnostics(returns, terminal, drawdowns, request)
    result = {"metrics": metrics, "distributions": distributions, "sensitivity": sensitivity}
    if include_paths:
        percentiles = np.percentile(fan, [5, 25, 50, 75, 95], axis=0)
        # Select display paths independently of their performance.
        individual = selector.choice(len(fan), SAMPLE_PATHS, replace=False)
        result["paths"] = {"days": list(range(horizon+1)), "initial_value": request.notional,
                           "fan_observations": len(fan), "percentiles": dict(zip(("5", "25", "50", "75", "95"), percentiles.tolist())),
                           "sample_paths": fan[individual].tolist()}
    if include_convergence:
        result["convergence"] = convergence(-returns, request.confidence)
    result["metadata"] = {**base, "model": model, "covariance_details": covariance_details if length is None else None,
                          "covariance_estimator": request.covariance if length is None else None,
                          "elapsed_ms": (perf_counter()-start)*1000, "assumptions": assumptions,
                          "warnings": list(dict.fromkeys(warnings)),
                          "model_parameters": {"expected_returns": request.expected_returns,
                                               "daily_means": dict(zip(base["calibration_assets"], means)),
                                               "degrees_of_freedom": request.degrees_of_freedom if model == "student_t" else None,
                                               "bootstrap_method": request.bootstrap_method if length is not None else None,
                                               "block_length": length, "eligible_blocks": len(starts) if starts is not None else None,
                                               "strategy": request.strategy, "rebalance_interval": request.rebalance_interval,
                                               "optimizer": request.optimizer, "loss_threshold": request.loss_threshold}}
    return result
