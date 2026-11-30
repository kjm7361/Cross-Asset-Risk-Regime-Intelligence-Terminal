import numpy as np
import pandas as pd

from ..portfolio.constraints import TOLERANCE, asset_class
from ..portfolio.optimizer import PortfolioOptimizer
from ..portfolio.schemas import OptimizationRequest
from ..risk.covariance import estimate_covariance
from .statistics import fit_estimate


def run_allocation(statistics, request):
    model = statistics.model
    assets, frame = model.assets, statistics.frame
    prior_weights = request.constraints.previous_weights
    decision_rules = (request.minimum_confidence or request.smoothing or request.minimum_rebalance_days or request.persistence > 1)
    if decision_rules and set(prior_weights)-set(assets):
        raise ValueError("allocation hold and smoothing rules require prior weights confined to the selected assets")
    if request.last_rebalanced and pd.Timestamp(request.last_rebalanced)>model.features.index[-1]:
        raise ValueError("the previous rebalance date is after the decision cutoff")
    constraints = request.constraints
    if request.turnover_penalty and constraints.max_turnover is None:
        constraints = constraints.model_copy(update={"max_turnover": 1.})
    base = OptimizationRequest(assets=assets, method=request.method, confidence=request.confidence,
                               risk_aversion=request.risk_aversion, constraints=constraints,
                               return_frequency="daily", estimation_window=request.estimation_window)
    current = model.current_state
    unconditional = statistics.unconditional
    prior = np.array([prior_weights.get(asset, 0.) for asset in assets]) if prior_weights else None
    blocks = []
    if max(model.current) < request.minimum_confidence:
        blocks.append("Hold: filtered confidence below threshold.")
    if request.last_rebalanced and (model.features.index[-1]-pd.Timestamp(request.last_rebalanced)).days < request.minimum_rebalance_days:
        blocks.append("Hold: minimum calendar-day rebalance spacing has not elapsed.")
    recent = model.filtered[-request.persistence:].argmax(axis=1)
    if len(recent) < request.persistence or np.any(recent != current):
        blocks.append("Hold: filtered state persistence requirement not met.")
    rolling = None
    try:
        cov, detail = estimate_covariance(model.returns, "rolling", request.rolling_window, 60)
        selected = model.returns.tail(request.rolling_window).index
        rolling = fit_estimate(frame, frame.index.isin(selected).astype(float), None, "Rolling", 20)
        rolling.covariance, rolling.details = cov, detail
    except ValueError as exc:
        rolling_error = str(exc)
    allocations = {}
    solver = None

    def summary(proposed, diagnostics, adaptive):
        weights = proposed.copy()
        notes = []
        if adaptive and blocks:
            weights = prior.copy()
            notes.extend(blocks)
        elif adaptive and request.smoothing:
            weights = (1-request.smoothing)*weights + request.smoothing*prior
            notes.append("Allocation smoothed with prior weights; HMM probabilities unchanged.")
        violation = solver.constraints.violation(solver.constraints.vector(weights))
        if violation > TOLERANCE:
            raise ValueError(f"applied stability rule conflicts with constraints (violation {violation:.3g})")
        turnover = solver.constraints.turnover(weights)
        pnl_cost = turnover*request.transaction_cost_bps/10000 if turnover is not None else None
        sigma = lambda w: float(np.sqrt(max(0., w@unconditional.covariance.to_numpy()@w)*252))
        vol = sigma(weights)
        groups = {}
        for asset, weight in zip(assets,weights):
            group = asset_class(asset)
            groups[group] = groups.get(group,0.)+weight
        return {"weights": dict(zip(assets, weights)), "asset_class_weights": groups, "proposed_weights": dict(zip(assets, proposed)),
                "weight_changes": {asset: float(weights[i]-prior[i]) for i,asset in enumerate(assets)} |
                    {asset: -value for asset,value in prior_weights.items() if asset not in assets} if prior is not None else None,
                "turnover": turnover, "transaction_cost_fraction": pnl_cost,
                "annualized_volatility": vol, "volatility_change": vol-sigma(prior) if prior is not None and np.isclose(prior.sum(),1) else None,
                "max_constraint_violation": violation, "solver": diagnostics["solver"],
                "status": "held" if adaptive and blocks else diagnostics["status"],
                "diagnostics": diagnostics["message"], "iterations": diagnostics["iterations"],
                "rules": [*notes,*diagnostics.get("warnings", [])]}

    def optimize(fit):
        nonlocal solver
        if fit is None or fit.covariance is None:
            raise ValueError(rolling_error if fit is None else fit.warning)
        solver = PortfolioOptimizer(model.prices, model.source, base,
            calibrated=(frame, fit.covariance, fit.details, fit.mean, fit.weights), turnover_penalty=request.turnover_penalty)
        result = solver.optimize(include_frontier=False)
        proposed = np.asarray(list(result["weights"].values()))
        return proposed, result["diagnostics"]

    def hard_fit(state):
        return fit_estimate(frame, (statistics.labels==state).astype(float), state,
                            model.states[state]["label"], request.minimum_observations,
                            request.shrinkage if request.covariance=="shrinkage" else 0.)
    hard = hard_fit(current)
    hard_selected = hard_fit(request.selected_state)
    for key, fit in (("unconditional", unconditional), ("rolling", rolling),
                     ("hard_current", hard), ("hard_selected", hard_selected), ("predictive_mixture", statistics.mixture)):
        try:
            proposed, diagnostics = optimize(fit)
            allocations[key] = summary(proposed, diagnostics, key in ("hard_current","hard_selected","predictive_mixture"))
        except ValueError as exc:
            allocations[key] = str(exc)
    try:
        active = [(fit, probability) for fit, probability in zip(statistics.states,model.mixture_weights) if probability>0]
        blend = sum(probability*optimize(fit)[0] for fit,probability in active)
        allocations["portfolio_blend"] = summary(blend, {"solver": "component optimizers",
            "status": "blended", "message": "Forecast-weighted average of separately optimized portfolios.",
            "iterations": 0}, True)
    except ValueError as exc:
        allocations["portfolio_blend"] = str(exc)
    warnings = ["Common comparison volatility uses the unconditional covariance. Turnover is one-way; transaction costs are estimated from executed turnover.",
                "CVaR optimization uses weighted empirical scenarios. The parametric mixture tail is computed separately in conditional risk."]
    return {"metadata": model.metadata("filtered decision rules; predicted average occupation", warnings=warnings),
            "method": request.method,"confidence":request.confidence, "forecast_probabilities": model.mixture_weights.tolist(),
            "filtered_probabilities": model.current.tolist(), "allocations": allocations}
