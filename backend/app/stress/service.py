from datetime import datetime, timezone
from time import perf_counter

import pandas as pd

from ..data_engine import dataset_version
from ..portfolio.optimizer import PortfolioOptimizer
from ..portfolio.schemas import OptimizationRequest
from ..risk.inputs import validate_weights
from ..simulation.engine import calibrate, simulate
from ..simulation.models import covariance_factor
from ..simulation.schemas import SimulationRequest
from . import dependence, historical, shocks
from .factors import factor_fit
from .reverse import reverse


class StressEngine:
    def __init__(self, prices, source, macro):
        self.prices, self.source, self.macro = prices, source, macro

    def price_prefix(self, cutoff):
        return self.prices.loc[:pd.Timestamp(cutoff)] if cutoff else self.prices

    def metadata(self, request, model, started, *, prices=None, weights=None, assumptions=(), warnings=(),
                 configuration=None, cutoff=None):
        data = self.price_prefix(cutoff) if prices is None else prices
        portfolio = getattr(request, "portfolio", None)
        return {"dataset_id": dataset_version(data, self.source), "source": self.source, "model": model,
                "calculated_at": datetime.now(timezone.utc), "elapsed_ms": (perf_counter()-started)*1000,
                "weights": weights, "notional": portfolio.notional if portfolio else None,
                "as_of": cutoff, "assumptions": list(assumptions), "warnings": list(dict.fromkeys(warnings)),
                "configuration": request.model_dump(mode="json") | (configuration or {})}

    def holdings(self, portfolio, calibration, cutoff):
        prices = self.price_prefix(cutoff)
        if portfolio.optimizer is None:
            weights = portfolio.weights
            if portfolio.calibration_assets:
                weights = {asset: weights.get(asset, 0.) for asset in portfolio.calibration_assets}
        else:
            request = OptimizationRequest(**portfolio.optimizer.model_dump(), return_frequency="daily",
                                          covariance=calibration.covariance, confidence=calibration.confidence,
                                          estimation_window=calibration.estimation_window)
            fitted = PortfolioOptimizer(prices, self.source, request)
            # Retain the calibration universe, including zero optimizer weights.
            weights = fitted.optimize(include_frontier=False)["weights"]
        if len(weights) > 40 or set(weights)-set(self.prices):
            raise ValueError("stress testing requires at most 40 known asset tickers")
        return weights

    def replay(self, request):
        started = perf_counter()
        _, _, first, end = historical.definition(request.window)
        cutoff = min(first, request.calibration.as_of) if request.calibration.as_of else first
        weights = self.holdings(request.portfolio, request.calibration, cutoff)
        prices = self.price_prefix(end)
        output = historical.replay(prices, weights, request.portfolio, request.window)
        output["metadata"] = self.metadata(request, "historical_replay", started, prices=prices,
            weights=weights, cutoff=cutoff, assumptions=[
                "Observed adjusted-close returns applied to a hypothetical allocation; no trading costs.",
                "Optimized weights use only data available by the starting close or earlier calibration cutoff.",
                "The descriptive starting regime uses the existing trailing SPY baseline."],
            warnings=["Manual weights are assumed available at the starting close. Their historical provenance cannot be verified."])
        return output

    def exposure(self, request):
        started = perf_counter()
        cutoff = request.calibration.as_of
        weights = self.holdings(request.portfolio, request.calibration, cutoff)
        fit = factor_fit(self.prices, self.macro, list(weights), request.factors, request.calibration)
        return {"fit": fit, "metadata": self.metadata(request, "factor_regression", started, weights=weights,
                    cutoff=cutoff, assumptions=["Aligned daily linear factor regression with an unpenalized intercept.",
                                               "Ridge penalizes standardized factor slopes only."], warnings=fit["warnings"])}

    def hypothetical(self, request):
        started = perf_counter()
        cutoff = request.calibration.as_of
        weights = self.holdings(request.portfolio, request.calibration, cutoff)
        result, durations = shocks.evaluate_shock(self.prices, self.macro, weights, request.portfolio.notional,
                                                  request.shock, request.calibration)
        model = "factor_estimate" if result["fit"] is not None else "deterministic_shock"
        warning = result["fit"]["warnings"] if result["fit"] else []
        result["metadata"] = self.metadata(request, model, started, weights=weights, cutoff=cutoff,
            configuration={"applied_modified_durations": durations}, warnings=warning,
            assumptions=["One-step linear revaluation on the submitted weights; the regression intercept is excluded.",
                         "Direct overrides replace preset values. Presets add within the same shock dimension.",
                         "Duration impact uses −modified duration × yield change; convexity and carry are omitted.",
                         "When permitted, direct and modeled price changes add on the same simple-return scale."])
        return result

    def covariance(self, request):
        started = perf_counter()
        cutoff = request.calibration.as_of
        weights = self.holdings(request.portfolio, request.calibration, cutoff)
        output, calibrated = dependence.fit_covariance(self.price_prefix(cutoff), weights, request.calibration,
                                                        request.dependence, request.mean_shocks)
        _, _, before, after, _, _ = calibrated
        output["metadata"] = self.metadata(request, "distributional_covariance", started, weights=weights,
            cutoff=cutoff, assumptions=["One-period Gaussian VaR and ES, using fitted daily moments.",
                                       "Covariance and drift change distributions without an immediate deterministic profit or loss."],
            warnings=before["warnings"]+after["warnings"],
            configuration={"baseline_covariance_details": before, "stressed_covariance_details": after})
        return output

    def reverse(self, request):
        started = perf_counter()
        cutoff = request.calibration.as_of
        weights = self.holdings(request.portfolio, request.calibration, cutoff)
        result, fit, slopes = reverse(self.prices, self.macro, weights, request)
        warnings = list(fit["warnings"]) if fit else []
        if result["status"] == "unreachable":
            warnings.append("The target cannot be reached within the submitted shock bounds.")
        result["metadata"] = self.metadata(request, "reverse_linear_scenario", started, weights=weights,
            cutoff=cutoff, assumptions=["A one-dimensional linear shock sensitivity is solved over fixed bounds.",
                                       "A zero portfolio loading cannot reach a positive target. Other shock directions may have other solutions."],
            warnings=warnings, configuration={"asset_shock_slopes": slopes, "factor_calibration": fit})
        return result

    def monte_carlo(self, request):
        started = perf_counter()
        cutoff = request.calibration.as_of
        prices = self.price_prefix(cutoff)
        weights = self.holdings(request.portfolio, request.calibration, cutoff)
        simulation = SimulationRequest(weights=validate_weights(weights), calibration_assets=list(weights),
            as_of=cutoff, covariance=request.calibration.covariance, confidence=request.calibration.confidence,
            estimation_window=request.calibration.estimation_window, model=request.model,
            simulations=request.simulations, horizon=request.horizon, seed=request.seed, notional=request.portfolio.notional,
            strategy=request.portfolio.strategy, rebalance_interval=request.portfolio.rebalance_interval,
            degrees_of_freedom=request.degrees_of_freedom)
        _, fitted = dependence.fit_covariance(prices, weights, request.calibration, request.dependence, request.mean_shocks)
        historical, _, _, _, meta = calibrate(prices, self.source, simulation, require_covariance=False)
        baseline, stressed, before, after, means, new_means = fitted
        if request.portfolio.optimizer:
            meta["optimization_method"] = request.portfolio.optimizer.method
        output = {}
        for key, matrix, model_details, drift in (
            ("baseline", baseline, before, means), ("stressed", stressed, after, new_means)
        ):
            params = (historical, drift, covariance_factor(matrix.to_numpy(), symmetric=True), model_details, meta)
            output[key] = simulate(simulation, params, request.model, include_paths=False, include_convergence=False)
        output["metadata"] = self.metadata(request, "conditional_simulation_pair", started, weights=weights,
            cutoff=cutoff, assumptions=["Baseline and stressed runs use the same seed and parametric draws' random streams.",
                                       "Stresses alter daily drift and covariance rather than applying an immediate price jump."],
            warnings=before["warnings"]+after["warnings"])
        return output
