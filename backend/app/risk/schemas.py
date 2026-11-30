from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, field_validator, model_validator

from .inputs import normalize_assets, validate_weights

Confidence = Literal[.90, .95, .975, .99]
Covariance = Literal["sample", "rolling", "ewma", "ledoit_wolf"]
Frequency = Literal["native", "daily", "weekly", "monthly"]
TailMethod = Literal["historical", "gaussian", "cornish_fisher", "ewma_historical"]
Weights = dict[str, FiniteFloat]
Window = Annotated[int, Field(ge=20, le=5000)]


class RiskSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confidence: Confidence = .95
    as_of: date | None = None
    horizon: int = Field(default=1, ge=1, le=252)
    return_frequency: Frequency = "native"
    covariance: Covariance = "sample"
    tail_half_life: float = Field(default=60, gt=0, le=5000)


class PortfolioRequest(RiskSettings):
    weights: Weights
    calibration_assets: list[str] | None = Field(default=None, min_length=1, max_length=40)
    estimation_window: Window | None = None
    rolling_window: int = Field(default=20, ge=2, le=1000)
    covariance_span: int = Field(default=60, ge=2, le=5000)
    risk_free_rate: float = Field(default=0, gt=-1, le=1)
    notional: float = Field(default=1, gt=0, le=1e15)
    benchmark: str | Weights | None = None

    @field_validator("weights")
    @classmethod
    def check_weights(cls, value):
        return validate_weights(value)

    @field_validator("benchmark")
    @classmethod
    def check_benchmark(cls, value):
        return validate_weights(value) if isinstance(value, dict) else value

    @model_validator(mode="after")
    def check_calibration(self):
        if self.calibration_assets is not None:
            self.calibration_assets = normalize_assets(self.calibration_assets)
            if not set(self.weights) <= set(self.calibration_assets):
                raise ValueError("calibration assets must contain every invested ticker")
        return self


class WeightDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_of: date
    weights: Weights

    @field_validator("weights")
    @classmethod
    def check_weights(cls, value):
        return validate_weights(value)


class VaRBacktestRequest(RiskSettings):
    horizon: int = Field(default=1, ge=1, le=252)
    weights: Weights | None = None
    calibration_assets: list[str] | None = Field(default=None, min_length=1, max_length=40)
    forecast_from: date | None = None
    weight_history: list[WeightDecision] = Field(default_factory=list, max_length=5000)
    estimation_window: Window = 252
    method: TailMethod = "historical"

    @field_validator("weights")
    @classmethod
    def check_weights(cls, value):
        return validate_weights(value) if value is not None else value

    @model_validator(mode="after")
    def check_history(self):
        if (self.weights is not None) == bool(self.weight_history):
            raise ValueError("provide fixed weights or weight_history")
        dates = [decision.as_of for decision in self.weight_history]
        if dates != sorted(set(dates)):
            raise ValueError("weight_history dates must be unique and strictly increasing")
        if self.calibration_assets is not None:
            self.calibration_assets = normalize_assets(self.calibration_assets)
            if self.weights is None or not set(self.weights) <= set(self.calibration_assets):
                raise ValueError("calibration assets require fixed weights and must include all holdings")
        if self.forecast_from and self.as_of and self.forecast_from >= self.as_of:
            raise ValueError("forecast start must precede the valuation cutoff")
        if self.covariance != "sample":
            raise ValueError("backtests fit portfolio loss distributions directly and do not use asset covariance")
        return self


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weights: Weights | None = None
    volatility_multipliers: dict[str, Annotated[float, Field(gt=0, le=20)]] = Field(default_factory=dict)
    concentration_power: float = Field(default=1, gt=0, le=10)
    covariance: Covariance | None = None
    confidence: Confidence | None = None
    estimation_window: Window | None = None

    @field_validator("weights")
    @classmethod
    def check_weights(cls, value):
        return validate_weights(value) if value is not None else value


class SensitivityRequest(PortfolioRequest):
    scenario: Scenario


class Metadata(BaseModel):
    dataset_id: str
    source: str
    calculated_at: datetime
    estimation_start: date | None
    estimation_end: date | None
    observations: int
    return_frequency: Frequency
    annualization_factor: int
    horizon_observations: int
    requested_estimation_window: int | None
    confidence: Confidence
    covariance_estimator: Covariance | None
    assumptions: dict
    warnings: list[str]
    analysis: Literal["descriptive", "out_of_sample"]


class RiskResponse(BaseModel):
    metadata: Metadata
    source: str
    confidence: Confidence
    horizon_observations: int
    losses_positive: bool = True


class PerformanceMetrics(BaseModel):
    annualized_volatility: float
    realized_annualized_volatility: float
    period_volatility: float
    daily_volatility: float | None
    annualized_return: float
    downside_deviation: float
    sharpe_ratio: float | None
    sortino_ratio: float | None
    calmar_ratio: float | None
    max_drawdown: float


class Point(BaseModel):
    date: date
    value: float


class RollingMetrics(BaseModel):
    rolling_volatility: list[Point]
    rolling_max_drawdown: list[Point]


class DrawdownMetrics(BaseModel):
    max_drawdown: float
    peak: date | None
    trough: date | None
    recovery: date | None
    drawdown_duration: int
    recovery_duration: int | None
    underwater_duration: int
    series: list[Point]


class TailEstimate(BaseModel):
    method: TailMethod
    var: float | None
    expected_shortfall: float | None
    monetary_var: float | None
    monetary_expected_shortfall: float | None
    horizon_observations: int
    effective_observations: float | None
    expected_effective_tail_observations: float | None
    warnings: list[str]


class Contribution(BaseModel):
    weight: float
    marginal: float | None
    component: float
    percent: float | None


class Decomposition(BaseModel):
    annualized_volatility: float
    assets: dict[str, Contribution]
    asset_classes: dict[str, float]
    asset_class_percent: dict[str, float | None]
    diversification_ratio: float | None
    hhi: float
    effective_holdings: float


class CovarianceDetails(BaseModel):
    estimator: Covariance
    observations: int
    start: date
    end: date
    missing_rows: int
    rank: int
    minimum_eigenvalue: float
    condition_number: float | None
    adjustment: str | None
    warnings: list[str]


class BenchmarkMetrics(BaseModel):
    observations: int
    start: date
    end: date
    beta: float | None
    alpha: float | None
    tracking_error: float
    information_ratio: float | None
    benchmark_correlation: float | None
    systematic_variance: float | None
    residual_variance: float | None
    asset_beta: dict[str, float | None]
    warnings: list[str]


class SummaryMetrics(PerformanceMetrics, RollingMetrics):
    historical_var: float | None
    gaussian_var: float | None
    historical_es: float | None
    gaussian_es: float | None
    beta: float | None
    tracking_error: float | None


class SummaryResponse(RiskResponse):
    metrics: SummaryMetrics
    risk_contributions: dict[str, Contribution]
    decomposition: Decomposition
    covariance: CovarianceDetails
    tail: dict[TailMethod, TailEstimate]
    benchmark: BenchmarkMetrics | None
    drawdown: DrawdownMetrics
    return_frequency: Frequency
    annualization_factor: int
    estimation_observations: int
    conventions: dict[str, str]


class TailResponse(RiskResponse):
    notional: float
    estimates: dict[TailMethod, TailEstimate]


class ContributionResponse(RiskResponse):
    decomposition: Decomposition
    covariance: CovarianceDetails


class RollingResponse(RiskResponse):
    rolling: RollingMetrics


class DrawdownResponse(RiskResponse):
    drawdown: DrawdownMetrics


class BenchmarkResponse(RiskResponse):
    benchmark: BenchmarkMetrics


class CovarianceComparison(RiskResponse):
    models: dict[Covariance, ContributionResponse | str]


class SensitivityValues(BaseModel):
    annualized_volatility: float
    hhi: float
    historical_var: float
    gaussian_var: float
    historical_es: float
    gaussian_es: float
    monetary_historical_var: float
    monetary_gaussian_var: float


class SensitivityResponse(RiskResponse):
    baseline: SensitivityValues
    modified: SensitivityValues
    difference: SensitivityValues
    baseline_metadata: Metadata
    baseline_covariance: CovarianceDetails
    modified_covariance: CovarianceDetails
    modified_weights: Weights


class Forecast(BaseModel):
    date: date
    forecast_start: date
    estimation_start: date
    estimation_end: date
    var: float
    actual_loss: float | None
    exception: bool | None
    weights: Weights
    estimation_observations: int
    tail_observations: int
    effective_tail_observations: float
    model_config = ConfigDict(populate_by_name=True)
    realized_return: float | None = Field(alias="return")


class LikelihoodTest(BaseModel):
    statistic: float
    p_value: float


class IndependenceTest(LikelihoodTest):
    transitions: dict[str, int]


class BacktestMetrics(BaseModel):
    available: bool
    reason: str | None = None
    observations: int
    exceptions: int
    exception_rate: float | None
    expected_exception_rate: float
    expected_exceptions: float
    skipped: int
    unscored: int
    mode: Literal["historical_weights", "fixed_weight_hypothetical"]
    warnings: list[str]
    series: list[Forecast]
    kupiec: LikelihoodTest | None = None
    christoffersen: IndependenceTest | None = None
    conditional_coverage: LikelihoodTest | None = None


class BacktestResponse(RiskResponse):
    result: BacktestMetrics
    method: TailMethod
    estimation_window: int
