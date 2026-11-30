from fastapi import APIRouter, HTTPException

from ..config import settings
from ..data_engine import load_prices
from .history import DependencyRequest, DependencyResponse, HistoryRequest, HistoryResponse, dependencies, history

router = APIRouter(prefix="/api/risk/dashboard", tags=["Risk dashboard"])


def calculate(request, fn):
    try:
        prices, source, _ = load_prices(settings.data_dir)
        return fn(prices, source, request)
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "DASHBOARD_ESTIMATE_UNAVAILABLE", "message": str(exc)}) from exc


@router.post("/history", response_model=HistoryResponse)
def historical(request: HistoryRequest):
    return calculate(request, history)


@router.post("/dependencies", response_model=DependencyResponse)
def cross_asset(request: DependencyRequest):
    return calculate(request, dependencies)
