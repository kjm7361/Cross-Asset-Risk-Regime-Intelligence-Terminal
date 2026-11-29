from fastapi import APIRouter, HTTPException

from ..config import settings
from ..data_engine import load_prices
from .optimizer import PortfolioOptimizer
from .schemas import FrontierResponse, OptimizationRequest, OptimizationResponse

router = APIRouter(prefix="/api/portfolio", tags=["portfolio optimization"])


def calculate(body: OptimizationRequest, frontier_only: bool):
    prices, source, _ = load_prices(settings.data_dir)
    try:
        optimizer = PortfolioOptimizer(prices, source, body)
        if frontier_only:
            return {"frontier": optimizer.frontier(), "metadata": optimizer.metadata}
        return optimizer.optimize()
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "PORTFOLIO_OPTIMIZATION_FAILED", "message": str(exc)}) from exc


@router.post("/optimize", response_model=OptimizationResponse)
def optimize(body: OptimizationRequest):
    return calculate(body, frontier_only=False)


@router.post("/efficient-frontier", response_model=FrontierResponse)
def efficient_frontier(body: OptimizationRequest):
    return calculate(body, frontier_only=True)
