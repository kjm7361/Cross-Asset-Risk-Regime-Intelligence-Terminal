from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, field_validator, model_validator

from ..risk.inputs import validate_weights
from ..risk.schemas import Confidence, Covariance, CovarianceDetails, Frequency, Weights, Window

Method = Literal["equal_weight", "minimum_variance", "mean_variance", "risk_parity",
                 "maximum_diversification", "minimum_cvar"]
Fraction = Annotated[float, Field(ge=0, le=1)]


class Bounds(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minimum: Fraction = 0
    maximum: Fraction = 1

    @model_validator(mode="after")
    def ordered(self):
        if self.minimum > self.maximum:
            raise ValueError("minimum cannot exceed maximum")
        return self


class WeightOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minimum: Fraction | None = None
    maximum: Fraction | None = None


class PortfolioConstraints(BaseModel):
    model_config = ConfigDict(extra="forbid")
    default_weight: Bounds = Field(default_factory=Bounds)
    asset_weights: dict[str, WeightOverride] = Field(default_factory=dict)
    asset_classes: dict[str, Bounds] = Field(default_factory=dict)
    previous_weights: Weights | None = None
    max_turnover: Fraction | None = None

    @field_validator("previous_weights")
    @classmethod
    def normalize_previous(cls, value):
        return validate_weights(value) if value is not None else None

    @model_validator(mode="after")
    def turnover_requires_holdings(self):
        if self.max_turnover is not None and self.previous_weights is None:
            raise ValueError("turnover limits require previous weights")
        return self


class ExpectedReturns(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["historical", "zero", "custom"] = "historical"
    annual_returns: dict[str, FiniteFloat] | None = None

    @model_validator(mode="after")
    def custom_requires_returns(self):
        if (self.method == "custom") != (self.annual_returns is not None):
            raise ValueError("annual_returns must be supplied only for custom expected returns")
        return self


class OptimizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assets: list[str] = Field(min_length=1, max_length=40)
    method: Method = "minimum_variance"
    estimation_window: Window = 60
    return_frequency: Frequency = "native"
    covariance: Covariance = "sample"
    rolling_window: int = Field(default=20, ge=2, le=1000)
    covariance_span: int = Field(default=60, ge=2, le=5000)
    risk_aversion: float = Field(default=4, gt=0, le=10_000)
    confidence: Confidence = .95
    frontier_points: int = Field(default=12, ge=2, le=40)
    expected_returns: ExpectedReturns = Field(default_factory=ExpectedReturns)
    constraints: PortfolioConstraints = Field(default_factory=PortfolioConstraints)
    benchmark: str | None = None

    @field_validator("assets")
    @classmethod
    def unique_assets(cls, assets):
        normalized = [asset.strip().upper() for asset in assets]
        if any(not asset for asset in normalized) or len(set(normalized)) != len(normalized):
            raise ValueError("select unique, nonempty asset tickers")
        return normalized


class Allocation(BaseModel):
    weights: Weights
    expected_return: float
    annualized_volatility: float


class Diagnostics(BaseModel):
    solver: str
    status: Literal["optimal", "converged", "evaluated"]
    message: str
    iterations: int
    objective: float
    max_constraint_violation: float
    max_risk_budget_error: float | None = None
    warnings: list[str]


class BenchmarkComparison(BaseModel):
    ticker: str
    observations: int
    benchmark_annualized_return: float
    benchmark_annualized_volatility: float
    portfolio_annualized_return: float
    portfolio_annualized_volatility: float
    tracking_error: float
    beta: float | None


class OptimizationMetadata(BaseModel):
    dataset_id: str
    source: str
    estimation_start: date
    estimation_end: date
    observations: int
    return_frequency: Frequency
    annualization: int
    covariance: CovarianceDetails
    expected_returns: ExpectedReturns
    expected_asset_returns: dict[str, float]
    assumptions: list[str]
    warnings: list[str]


class FrontierResponse(BaseModel):
    frontier: list[Allocation]
    metadata: OptimizationMetadata


class OptimizationResponse(FrontierResponse, Allocation):
    method: Method
    diagnostics: Diagnostics
    asset_class_exposure: dict[str, float]
    turnover: float | None
    historical_var: float
    historical_es: float
    confidence: Confidence
    benchmark: BenchmarkComparison | None
