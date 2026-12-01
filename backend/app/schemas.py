from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel

from .risk.schemas import PortfolioRequest as PortfolioRequest, VaRBacktestRequest as VaRBacktestRequest

class Asset(BaseModel):
    ticker: str
    name: str
    asset_class: str

class SeriesPoint(BaseModel):
    date: date
    value: float

class Metric(BaseModel):
    key: str
    label: str
    value: float | str
    unit: str = ""
    window: str
    as_of: date

class Dashboard(BaseModel):
    dataset_id: str
    source: str
    source_kind: Literal["real_historical", "derived", "synthetic"] = "real_historical"
    updated_at: datetime
    date_start: date
    date_end: date
    metrics: list[Metric]
    normalized_prices: dict[str, list[SeriesPoint]]
    regime: list[dict]
    correlation: dict[str, dict[str, float]]
    observations: int
    limitations: list[str]


class AssetCoverage(BaseModel):
    start: date
    end: date
    observations: int
    missing: int


class DatasetMetadata(BaseModel):
    dataset_id: str
    dataset_sha256: str
    hash_scheme: str
    software: dict[str, str]
    source: str
    updated_at: datetime
    coverage: dict[str, AssetCoverage]
    model_universe: list[str]
    common_start: date | None
    common_end: date | None
    common_observations: int
    adjustment: str
    missing_policy: str
