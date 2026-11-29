from threading import BoundedSemaphore
from time import perf_counter

from fastapi import APIRouter, HTTPException

from ..config import settings
from ..data_engine import load_prices
from .engine import MODELS, calibrate, simulate
from .schemas import (ComparisonResponse, ConvergenceResponse, DistributionResponse, PathResponse,
                      SimulationRequest, SimulationResponse)

router = APIRouter(prefix="/api/simulation", tags=["Monte Carlo risk"])
slots = BoundedSemaphore(2)


def calculate(body, *, compare=False, paths=False, convergence=False):
    if not slots.acquire(blocking=False):
        raise HTTPException(503, detail={"message": "Simulation capacity is busy. Retry shortly."})
    started = perf_counter()
    try:
        if (compare or body.model == "bootstrap") and body.expected_returns.method != "historical":
            raise ValueError("historical bootstrap requires historical expected returns")
        prices, source, _ = load_prices(settings.data_dir)
        calibration = calibrate(prices, source, body, require_covariance=compare or body.model != "bootstrap")
        fit_ms = (perf_counter()-started)*1000
        results = {}
        for model in MODELS if compare else (body.model,):
            result = simulate(body, calibration, model, include_paths=paths, include_convergence=convergence)
            result["metadata"]["elapsed_ms"] += fit_ms
            results[model] = result
        return {"models": results} if compare else results[body.model]
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "SIMULATION_INPUT_OR_MODEL_ERROR", "message": str(exc)}) from exc
    finally:
        slots.release()


@router.post("/run", response_model=SimulationResponse)
def run(body: SimulationRequest):
    return calculate(body, paths=True, convergence=True)


@router.post("/compare", response_model=ComparisonResponse)
def compare(body: SimulationRequest):
    return calculate(body, compare=True)


@router.post("/distributions", response_model=DistributionResponse)
def distributions(body: SimulationRequest):
    return calculate(body)


@router.post("/paths", response_model=PathResponse)
def paths(body: SimulationRequest):
    return calculate(body, paths=True)


@router.post("/convergence", response_model=ConvergenceResponse)
def convergence(body: SimulationRequest):
    return calculate(body, convergence=True)
