from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..portfolio.schemas import ExpectedReturns, Method, PortfolioConstraints
from ..risk.inputs import normalize_assets, validate_weights
from ..risk.schemas import Confidence, Covariance, CovarianceDetails, Weights, Window

Model = Literal["gaussian", "student_t", "bootstrap"]
Bootstrap = Literal["independent", "moving_block"]
Strategy = Literal["buy_and_hold", "periodic"]


class OptimizerSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assets: list[str] = Field(min_length=1, max_length=40)
    method: Method
    risk_aversion: float = Field(default=4, gt=0, le=10_000)
    constraints: PortfolioConstraints = Field(default_factory=PortfolioConstraints)


class SimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weights: Weights | None = None
    calibration_assets: list[str] | None = Field(default=None, min_length=1, max_length=40)
    optimizer: OptimizerSelection | None = None
    simulations: int = Field(default=10_000, ge=1_000, le=100_000)
    horizon: int = Field(default=21, ge=1, le=252)
    seed: int = Field(default=42, ge=0, le=2**32-1)
    notional: float = Field(default=1_000_000, ge=1e-6, le=1e15)
    estimation_window: Window = 252
    as_of: date | None = None
    confidence: Confidence = .95
    model: Model = "gaussian"
    covariance: Covariance = "sample"
    rolling_window: int = Field(default=20, ge=2, le=1000)
    covariance_span: int = Field(default=60, ge=2, le=5000)
    expected_returns: ExpectedReturns = Field(default_factory=ExpectedReturns)
    degrees_of_freedom: float = Field(default=7, gt=2, le=1000)
    bootstrap_method: Bootstrap = "independent"
    block_length: int = Field(default=5, ge=2, le=252)
    strategy: Strategy = "buy_and_hold"
    rebalance_interval: int | None = Field(default=None, ge=1, le=252)
    loss_threshold: float = Field(default=.1, ge=0, le=1)

    @field_validator("weights")
    @classmethod
    def normalized(cls, value):
        return validate_weights(value) if value is not None else None

    @model_validator(mode="after")
    def compatible_settings(self):
        if (self.optimizer is None) == (self.weights is None):
            raise ValueError("provide weights or optimizer settings")
        if self.calibration_assets is not None:
            if self.weights is None:
                raise ValueError("optimizer settings already specify the calibration assets")
            assets = normalize_assets(self.calibration_assets)
            if not set(self.weights) <= set(assets):
                raise ValueError("calibration assets must contain every invested ticker")
            self.calibration_assets = assets
        if (self.strategy == "periodic") != (self.rebalance_interval is not None):
            raise ValueError("supply a rebalance interval only for periodic rebalancing")
        return self


class ModelParameters(BaseModel):
    expected_returns: ExpectedReturns
    daily_means: dict[str, float]
    degrees_of_freedom: float | None
    bootstrap_method: Bootstrap | None
    block_length: int | None
    eligible_blocks: int | None
    strategy: Strategy
    rebalance_interval: int | None
    loss_threshold: float
    optimizer: OptimizerSelection | None


class Metadata(BaseModel):
    dataset_id: str
    source: str
    as_of: date | None
    estimation_start: date
    estimation_end: date
    observations: int
    return_frequency: Literal["daily"] = "daily"
    model: Model
    model_parameters: ModelParameters
    seed: int
    simulations: int
    horizon: int
    notional: float
    confidence: Confidence
    weights: Weights
    calibration_assets: list[str]
    optimization_method: Method | None
    covariance_estimator: Covariance | None
    configured_covariance: Covariance
    covariance_details: CovarianceDetails | None
    elapsed_ms: float
    source_kind: Literal["synthetic_simulation"] = "synthetic_simulation"
    assumptions: list[str]
    warnings: list[str]


class Estimate(BaseModel):
    estimate: float
    standard_error: float | None = None
    interval_95: tuple[float, float] | None = None


class Metrics(BaseModel):
    mean_return: Estimate
    median_return: Estimate
    standard_deviation: float
    var: Estimate
    expected_shortfall: Estimate
    monetary_var: float
    monetary_expected_shortfall: float
    loss_probability: Estimate
    threshold_probability: Estimate
    loss_threshold: float
    median_terminal_value: float
    skewness: float | None
    excess_kurtosis: float | None
    return_percentiles: dict[str, float]
    terminal_value_percentiles: dict[str, float]
    drawdown_percentiles: dict[str, float]


class Histogram(BaseModel):
    edges: list[float]
    counts: list[int]


class Distributions(BaseModel):
    returns: Histogram
    losses: Histogram
    terminal_values: Histogram
    maximum_drawdown: Histogram


class Paths(BaseModel):
    days: list[int]
    initial_value: float
    fan_observations: int
    percentiles: dict[str, list[float]]
    sample_paths: list[list[float]]


class TailPoint(BaseModel):
    var: float
    expected_shortfall: float


class ConvergencePoint(TailPoint):
    simulations: int
    var_interval_95: tuple[float, float]
    es_standard_error: float | None = None


class SimulationResponse(BaseModel):
    metadata: Metadata
    metrics: Metrics
    distributions: Distributions
    paths: Paths
    sensitivity: dict[str, TailPoint]
    convergence: list[ConvergencePoint]


class DistributionResponse(BaseModel):
    metadata: Metadata
    metrics: Metrics
    distributions: Distributions


class PathResponse(BaseModel):
    metadata: Metadata
    paths: Paths


class ConvergenceResponse(BaseModel):
    metadata: Metadata
    convergence: list[ConvergencePoint]


class ComparisonResponse(BaseModel):
    models: dict[Model, DistributionResponse]
