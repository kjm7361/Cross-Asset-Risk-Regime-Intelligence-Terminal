"""Portfolio snapshots and endpoint-independent risk calculations."""
from datetime import datetime, timezone

import pandas as pd

from ..data_engine import dataset_version
from .benchmark import benchmark_metrics
from .covariance import decompose, estimate_covariance, validate_covariance
from .inputs import prepare_returns, prices_at, weighted_returns
from .performance import drawdown, drawdown_path, performance, points, rolling_metrics
from .tail import InsufficientTailData, estimate_tail

TAIL_ASSUMPTIONS = {
    "loss": "L = minus compounded simple return. Positive denotes loss. Monetary loss equals L times notional.",
    "historical_quantile": "Inverse empirical CDF without interpolation. ES integrates exactly the upper tail mass.",
    "gaussian": "Fit a normal distribution directly to compounded horizon losses using sample standard deviation.",
    "cornish_fisher": "Normal quantile corrected using adjusted sample skewness and excess kurtosis.",
    "weighted_tail": "Recent complete horizon losses receive exponentially higher weight.",
}


def metadata(prices, source, settings, returns, frequency, annualization, analysis,
             assumptions, warnings, covariance=None):
    return {"dataset_id": dataset_version(prices, source), "source": source,
            "calculated_at": datetime.now(timezone.utc),
            "estimation_start": returns.index[0] if len(returns) else None,
            "estimation_end": returns.index[-1] if len(returns) else None,
            "observations": len(returns), "return_frequency": frequency,
            "annualization_factor": annualization, "horizon_observations": settings.horizon,
            "requested_estimation_window": settings.estimation_window,
            "confidence": settings.confidence, "covariance_estimator": covariance,
            "assumptions": assumptions, "warnings": list(dict.fromkeys(warnings)), "analysis": analysis}


def envelope(meta):
    return {"metadata": meta, "source": meta["source"], "confidence": meta["confidence"],
            "horizon_observations": meta["horizon_observations"]}


class PortfolioSnapshot:
    def __init__(self, prices, source, settings, volatility_multipliers=None):
        prices = prices_at(prices, settings.as_of)
        self.prices, self.source, self.settings = prices, source, settings
        assets = settings.calibration_assets or list(settings.weights)
        self.weights = pd.Series(settings.weights).reindex(assets, fill_value=0.)
        self.benchmark_weights = ({settings.benchmark: 1.} if isinstance(settings.benchmark, str)
                                  else settings.benchmark)
        returns, self.frequency, self.annualization = prepare_returns(
            prices, set(assets) | set(self.benchmark_weights or {}), settings.return_frequency)
        self.assets = returns.loc[:, self.weights.index]
        if settings.estimation_window is not None:
            self.assets = self.assets.tail(settings.estimation_window)
        self.benchmark_returns = weighted_returns(returns, self.benchmark_weights) if self.benchmark_weights else None
        self.warnings = []
        self.unshocked_assets = self.assets
        self.volatility_factors = None
        if volatility_multipliers:
            if unknown := set(volatility_multipliers) - set(settings.weights):
                raise ValueError(f"volatility multipliers require invested assets: {', '.join(sorted(unknown))}")
            mean = self.assets.dropna().mean()
            factors = pd.Series(volatility_multipliers).reindex(self.assets.columns, fill_value=1.)
            self.volatility_factors = factors
            self.assets = mean + (self.assets - mean) * factors
            if (self.assets <= -1).any().any():
                raise ValueError("volatility shock produced an asset loss of 100% or more")
        self.portfolio = weighted_returns(self.assets, self.weights.to_dict())
        self.complete = self.portfolio.dropna()
        if len(self.complete) < 2:
            raise ValueError("at least two complete portfolio returns are required")
        missing = len(self.portfolio) - len(self.complete)
        if missing:
            self.warnings.append(f"{missing} scheduled return rows were incomplete. Descriptive wealth and duration use observed returns only.")
        if settings.estimation_window and len(self.portfolio) < settings.estimation_window:
            self.warnings.append("The dataset provides fewer periods than the requested estimation window.")

    def response(self, warnings=(), assumptions=None, estimator=None, **fields):
        conventions = {"weights": "Constant target weights rebalanced each return period before costs.",
                       "missing": "Complete-case estimates. Rolling charts and compounded horizons exclude windows crossing missing rows.",
                       "annualization": "252 daily, 52 weekly, 12 monthly. Volatility uses the square-root annualization convention.",
                       "portfolio_weights": self.settings.weights,
                       "calibration_assets": self.weights.index.tolist(),
                       "benchmark_weights": self.benchmark_weights,
                       "risk_free_rate": self.settings.risk_free_rate,
                       "rolling_window": self.settings.rolling_window,
                       "covariance_span": self.settings.covariance_span,
                       "covariance": "Periodic asset covariance reused from the dependency engine. Rolling uses the trailing complete window.",
                       "tail_half_life": self.settings.tail_half_life}
        conventions.update(assumptions or {})
        meta = metadata(self.prices, self.source, self.settings, self.complete, self.frequency,
                        self.annualization, "descriptive", conventions, [*self.warnings, *warnings], estimator)
        return {**envelope(meta), **fields}

    def covariance(self, method=None):
        method = method or self.settings.covariance
        matrix, details = estimate_covariance(self.unshocked_assets, method, self.settings.rolling_window,
                                              self.settings.covariance_span)
        if self.volatility_factors is not None:
            scaled = matrix.mul(self.volatility_factors, axis=0).mul(self.volatility_factors, axis=1)
            matrix, details = validate_covariance(scaled, details)
        return decompose(matrix, self.weights, self.annualization), details

    def tail(self, methods, *, partial=False):
        results = {}
        for method in methods:
            try:
                results[method] = estimate_tail(self.portfolio, self.settings.confidence, self.settings.horizon,
                                                method, self.settings.tail_half_life, self.settings.notional)
            except InsufficientTailData as exc:
                if not partial:
                    raise
                results[method] = {"method": method, "var": None, "expected_shortfall": None,
                                   "monetary_var": None, "monetary_expected_shortfall": None,
                                   "horizon_observations": exc.observations, "effective_observations": None,
                                   "expected_effective_tail_observations": None, "warnings": [str(exc)]}
        return results

    def rolling(self):
        return rolling_metrics(self.portfolio, self.settings.rolling_window, self.annualization)

    def drawdown(self):
        return {**drawdown(self.complete), "series": points(drawdown_path(self.complete))}

    def benchmark(self):
        if self.benchmark_returns is None:
            raise ValueError("provide a benchmark ticker or benchmark weight map")
        return benchmark_metrics(self.assets, self.portfolio, self.benchmark_returns,
                                 self.annualization, self.settings.risk_free_rate)

    def summary(self):
        decomposition, covariance = self.covariance()
        tails = self.tail(("historical", "gaussian", "cornish_fisher", "ewma_historical"), partial=True)
        benchmark = None
        benchmark_warning = []
        if self.benchmark_weights:
            try:
                benchmark = self.benchmark()
            except ValueError as exc:
                benchmark_warning.append(str(exc))
        metrics = performance(self.complete, self.annualization, self.settings.risk_free_rate)
        metrics.update(self.rolling(), annualized_volatility=decomposition["annualized_volatility"],
                       historical_var=tails["historical"]["var"], gaussian_var=tails["gaussian"]["var"],
                       historical_es=tails["historical"]["expected_shortfall"], gaussian_es=tails["gaussian"]["expected_shortfall"],
                       beta=benchmark["beta"] if benchmark else None,
                       tracking_error=benchmark["tracking_error"] if benchmark else None)
        warnings = benchmark_warning + covariance["warnings"] + [warning for tail in tails.values() for warning in tail["warnings"]]
        if benchmark:
            warnings.extend(benchmark["warnings"])
        return self.response(warnings, TAIL_ASSUMPTIONS, self.settings.covariance,
                             metrics=metrics, risk_contributions=decomposition["assets"],
                             decomposition=decomposition, covariance=covariance, tail=tails, benchmark=benchmark,
                             drawdown=self.drawdown(), return_frequency=self.frequency,
                             annualization_factor=self.annualization, estimation_observations=len(self.complete),
                             conventions={**TAIL_ASSUMPTIONS, "var_es": TAIL_ASSUMPTIONS["loss"],
                                          "historical_horizon": "Overlapping compounded returns.",
                                          "gaussian_horizon": TAIL_ASSUMPTIONS["gaussian"]})
