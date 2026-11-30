from dataclasses import replace

import numpy as np

from ..stress.dependence import transform
from .statistics import mixture_estimate
from .transitions import bridge_occupancy


def stress_comparison(statistics, request):
    model = statistics.model
    states, frame = statistics.states, statistics.frame
    def evaluate(fit, components=None):
        return statistics.risk(fit,request.weights,request.confidence,request.benchmark,components=components) or fit.warning

    def stressed(fit, label):
        if fit.covariance is None:
            return fit.warning
        cov, details = transform(fit.covariance,fit.details,request.dependence)
        risk = evaluate(replace(fit,covariance=cov,details=details,label=label,weights=np.empty(0)))
        risk["warnings"].extend(details["warnings"])
        return risk

    endpoint = None
    try:
        calm_to_state, endpoint = bridge_occupancy(model.matrix,request.persistent_days,0,len(states)-1)
        transition_mix = mixture_estimate(states,calm_to_state,frame)
        transition_mix.label = "Calm-to-high-volatility bridge"
        bridge = evaluate(transition_mix,(states,calm_to_state))
    except ValueError as exc:
        bridge = str(exc)
    selected = states[request.selected_state]
    high = states[-1]
    scenarios = {
        "current_filtered_state": evaluate(states[model.current_state]),
        "selected_state": evaluate(selected),
        "predictive_mixture": evaluate(statistics.mixture,(states,model.mixture_weights)),
        "calm_to_stress": bridge,
        "persistent_high_volatility": evaluate(replace(high,label=f"Persistent {high.label} assumption")),
        "selected_covariance_shock": stressed(selected,"Selected state covariance shock"),
        "mixture_covariance_shock": stressed(statistics.mixture,"Predictive moment-matched covariance shock"),
    }
    metadata = model.metadata("filtered, forecast occupation and hypothetical fixed-state assumptions",request.weights)
    metadata["assumptions"].append(f"Stress metrics are one-day risk, not deterministic P&L. The Calm-to-high-volatility bridge spans {request.persistent_days} steps.")
    return {"metadata": metadata,"baseline": evaluate(statistics.unconditional),"scenarios": scenarios,"calm_to_stress_endpoint_probability": endpoint}
