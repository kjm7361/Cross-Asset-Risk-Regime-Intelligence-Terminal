from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field, model_validator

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

class PortfolioRequest(BaseModel):
    weights: dict[str, float] = Field(min_length=1)
    confidence: float = Field(default=.95, gt=.5, lt=1)
    @model_validator(mode="after")
    def valid_weights(self):
        if abs(sum(self.weights.values()) - 1) > 1e-6:
            raise ValueError("weights must sum to 1")
        if any(v < 0 for v in self.weights.values()):
            raise ValueError("weights must be non-negative")
        return self

