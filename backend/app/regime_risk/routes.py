from contextlib import contextmanager

import numpy as np
from fastapi import APIRouter, HTTPException

from ..config import settings
from ..data_engine import load_prices
from ..simulation.routes import slots
from .allocation import run_allocation
from .model import RegimeModel
from .schemas import (AllocationRequest, AllocationResponse, Calibration, CovarianceResponse, RiskRequest,
                      RiskResponse, SimulationPair, SimulationRequest, StressRequest, StressResponse,
                      TransitionResponse, UncertaintyResponse)
from .simulation import switching_simulation
from .statistics import ConditionalStatistics, fit_estimate
from .stress import stress_comparison
from .transitions import expected_counts, transition_estimate

router = APIRouter(prefix="/api/regime-risk", tags=["Regime-aware risk"])


@contextmanager
def fitted(body):
    try:
        prices, source, _ = load_prices(settings.data_dir)
        yield RegimeModel(prices, source, body)
    except (ValueError, np.linalg.LinAlgError) as exc:
        raise HTTPException(422, detail={"code": "REGIME_RISK_INPUT_OR_MODEL_ERROR","message": str(exc)}) from exc


@router.post("/transitions", response_model=TransitionResponse)
def transitions(body: Calibration):
    with fitted(body) as model:
        return model.overview()


@router.post("/statistics", response_model=CovarianceResponse)
@router.post("/covariance", response_model=CovarianceResponse)
def covariance(body: Calibration):
    with fitted(body) as model:
        return ConditionalStatistics(model).covariance()


@router.post("/risk", response_model=RiskResponse)
def risk(body: RiskRequest):
    with fitted(body) as model:
        return ConditionalStatistics(model).risk_summary(body)


@router.post("/optimize", response_model=AllocationResponse)
def optimize(body: AllocationRequest):
    with fitted(body) as model:
        return run_allocation(ConditionalStatistics(model), body)


@router.post("/simulate", response_model=SimulationPair)
def simulate(body: SimulationRequest):
    if not slots.acquire(blocking=False):
        raise HTTPException(503, detail={"code": "REGIME_CAPACITY_BUSY","message": "Simulation capacity is busy."})
    try:
        with fitted(body) as model:
            return switching_simulation(ConditionalStatistics(model),body)
    finally:
        slots.release()


@router.post("/stress", response_model=StressResponse)
def stress(body: StressRequest):
    with fitted(body) as model:
        return stress_comparison(ConditionalStatistics(model), body)


@router.post("/uncertainty", response_model=UncertaintyResponse)
def uncertainty(body: Calibration):
    with fitted(body) as model:
        stats = ConditionalStatistics(model)
        pairs = expected_counts(model.filtered,model.emissions,model.matrix)
        split = len(pairs)//2
        early = transition_estimate(pairs[:split].sum(axis=0))
        late = transition_estimate(pairs[split:].sum(axis=0))
        diffs = [abs(x-y) for a,b in zip(early,late) for x,y in zip(a,b) if x is not None and y is not None]
        frame = stats.frame.tail(body.estimation_window//2)
        if len(frame):
            subset = [fit_estimate(frame, fit.weights[-len(frame):],fit.state,fit.label,body.minimum_observations,
                                  body.shrinkage if body.covariance == "shrinkage" else 0.) for fit in stats.states]
        else:
            subset = []
        changes = {fit.state: float((np.sqrt(alt.covariance.to_numpy().sum().clip(min=0)) -
                                     np.sqrt(fit.covariance.to_numpy().sum().clip(min=0)))*np.sqrt(252)/len(model.assets))
                   for fit,alt in zip(stats.states,subset) if fit.covariance is not None and alt.covariance is not None}
        meta = model.metadata("forward-filtered transition evidence",warnings=(
            "Split transition estimates use forward pair responsibilities from one fitted model. Sparse rows are unavailable.",
            "Window volatility sensitivity compares the full window with its recent half for an equal-weight portfolio.",
            "These diagnostics do not quantify investment or model parameter confidence intervals."))
        return {"metadata": meta,"converged":model.converged,"iterations":model.iterations,
                "likelihood_delta":model.delta,"normalized_entropy":model.entropy/np.log(body.states),
                "transition_early":early,"transition_late":late,"transition_max_absolute_change":max(diffs) if diffs else None,
                "state_volatility_gaps":model.volatility_gaps,"half_window_effective_observations":[x.ess for x in subset],
                "window_volatility_change": changes or None}
