from contextlib import contextmanager
from datetime import date
from time import perf_counter

from fastapi import APIRouter, HTTPException

from ..config import settings
from ..data_engine import load_fred, load_prices
from ..simulation.routes import slots
from . import historical, shocks, storage
from .schemas import (
    ComparisonRequest, ComparisonResponse, CovarianceRequest, CovarianceResponse, CoverageRequest, CoverageResponse,
    FactorRequest, FactorResponse, HistoricalRequest, HistoricalResponse, HypotheticalRequest, ReverseRequest,
    ReverseResponse, SavedResponse, SavedRequest, ShockResponse, StressedSimulationRequest, StressedSimulationResponse,
)
from .service import StressEngine

router = APIRouter(prefix="/api/stress", tags=["Stress testing"])


def engine():
    prices, source, _ = load_prices(settings.data_dir)
    return StressEngine(prices, source, load_fred(settings.data_dir))


@contextmanager
def valid_execution():
    try:
        yield
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "STRESS_INPUT_OR_MODEL_ERROR", "message": str(exc)}) from exc


@router.post("/historical/coverage", response_model=CoverageResponse)
def coverage(body: CoverageRequest):
    started = perf_counter()
    with valid_execution():
        data = engine()
        columns = list(dict.fromkeys([*body.assets, *([body.benchmark] if body.benchmark else [])]))
        definitions = [(key, label, date.fromisoformat(start), date.fromisoformat(end))
                       for key, (label, start, end) in historical.PERIODS.items()]
        if body.custom:
            definitions.append(historical.definition(body.custom))
        checks = [historical.coverage(data.prices, columns, *definition)[0] for definition in definitions]
        return {"scenarios": checks, "presets": {key: params[0] for key, params in shocks.PRESETS.items()},
                "metadata": data.metadata(body, "coverage", started)}


@router.post("/historical", response_model=HistoricalResponse)
def historical_run(body: HistoricalRequest):
    with valid_execution():
        return engine().replay(body)


@router.post("/hypothetical", response_model=ShockResponse)
def hypothetical(body: HypotheticalRequest):
    with valid_execution():
        return engine().hypothetical(body)


@router.post("/factors", response_model=FactorResponse)
def factors(body: FactorRequest):
    with valid_execution():
        return engine().exposure(body)


@router.post("/covariance", response_model=CovarianceResponse)
def covariance(body: CovarianceRequest):
    with valid_execution():
        return engine().covariance(body)


@router.post("/reverse", response_model=ReverseResponse)
def reverse(body: ReverseRequest):
    with valid_execution():
        return engine().reverse(body)


def compare_scenarios(data, body):
    started = perf_counter()
    for items in (body.portfolios, body.scenarios):
        if len({item.name for item in items}) != len(items):
            raise ValueError("comparison names must be unique within portfolios and scenarios")
    rows = []
    for portfolio in body.portfolios:
        for scenario in body.scenarios:
            row = {"portfolio": portfolio.name, "scenario": scenario.name, "result": None, "error": None}
            args = {"portfolio": portfolio, "calibration": body.calibration}
            try:
                if scenario.historical is not None:
                    row["result"] = data.replay(HistoricalRequest(**args, window=scenario.historical))
                elif scenario.shock is not None:
                    row["result"] = data.hypothetical(HypotheticalRequest(**args, shock=scenario.shock))
                else:
                    row["result"] = data.covariance(CovarianceRequest(**args, dependence=scenario.dependence, mean_shocks=scenario.mean_shocks))
            except ValueError as exc:
                row["error"] = str(exc)
            rows.append(row)
    return {"rows": rows, "metadata": data.metadata(body, "scenario_comparison", started,
        assumptions=["Every portfolio uses the same scenario parameters. Compare like metrics within the same scenario."])}


@router.post("/compare", response_model=ComparisonResponse)
def compare(body: ComparisonRequest):
    with valid_execution():
        return compare_scenarios(engine(), body)


@router.post("/monte-carlo", response_model=StressedSimulationResponse)
def monte_carlo(body: StressedSimulationRequest):
    if not slots.acquire(blocking=False):
        raise HTTPException(503, detail={"code": "STRESS_CAPACITY_BUSY", "message": "Simulation capacity is busy. Retry shortly."})
    try:
        with valid_execution():
            return engine().monte_carlo(body)
    finally:
        slots.release()


@router.post("/saved", response_model=SavedResponse, status_code=201)
def save(body: SavedRequest):
    with valid_execution():
        comparison = compare_scenarios(engine(), body.configuration)
        return storage.save(settings.data_dir, body, comparison["metadata"]["dataset_id"], comparison["rows"])


@router.get("/saved", response_model=list[SavedResponse])
def saved():
    return storage.retrieve(settings.data_dir)


@router.get("/saved/{ident}", response_model=SavedResponse)
def saved_by_id(ident: str):
    item = storage.retrieve(settings.data_dir, ident)
    if item is None:
        raise HTTPException(404, detail={"code": "SAVED_SCENARIO_NOT_FOUND", "message": "Saved scenario was not found."})
    return item
