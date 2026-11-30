from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, field_validator, model_validator

from ..risk.inputs import normalize_assets, validate_weights
from ..risk.schemas import Confidence, Covariance, Weights, Window
from ..simulation.schemas import DistributionResponse, OptimizerSelection, Strategy

Factor = Literal["equity", "dollar", "commodity", "volatility", "yield_curve_bp", "credit_spread_bp"]
Mode = Literal["none", "equity_crowding", "cross_asset_crowding", "equity_bond_reversal"]
Fraction = Annotated[float, Field(gt=-1, le=10)]
Duration = Annotated[float, Field(ge=0, le=50)]
Multiplier = Annotated[float, Field(gt=0, le=10)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Portfolio(StrictModel):
    name: str = Field(default="Portfolio", min_length=1, max_length=80)
    weights: Weights | None = None
    optimizer: OptimizerSelection | None = None
    calibration_assets: list[str] | None = Field(default=None, min_length=1, max_length=40)
    notional: float = Field(default=1_000_000, gt=0, le=1e15)
    strategy: Strategy = "buy_and_hold"
    rebalance_interval: int | None = Field(default=None, ge=1, le=252)

    @field_validator("weights")
    @classmethod
    def valid(cls, weights):
        return validate_weights(weights) if weights is not None else None

    @model_validator(mode="after")
    def check(self):
        if (self.weights is None) == (self.optimizer is None):
            raise ValueError("specify one of weights or optimizer")
        if self.calibration_assets is not None:
            self.calibration_assets = normalize_assets(self.calibration_assets)
            if self.weights is None or not set(self.weights) <= set(self.calibration_assets):
                raise ValueError("calibration assets require fixed weights and must include every holding")
        if (self.strategy == "periodic") != (self.rebalance_interval is not None):
            raise ValueError("periodic strategy requires a rebalance interval")
        return self


class Calibration(StrictModel):
    as_of: date | None = None
    estimation_window: Window = 252
    covariance: Covariance = "sample"
    confidence: Confidence = .95
    regression: Literal["ols", "ridge"] = "ols"
    ridge_alpha: float = Field(default=1, gt=0, le=10000)


class HistoricalSelection(StrictModel):
    scenario: str | None = None
    start: date | None = None
    end: date | None = None
    benchmark: str | None = "SPY"

    @model_validator(mode="after")
    def ordered(self):
        if self.scenario is not None and (self.start is not None or self.end is not None):
            raise ValueError("provide a predefined scenario or a custom start/end")
        if self.scenario is None and (self.start is None or self.end is None or self.start >= self.end):
            raise ValueError("custom scenario requires ordered start and end")
        return self


class HistoricalRequest(StrictModel):
    portfolio: Portfolio
    window: HistoricalSelection
    calibration: Calibration = Field(default_factory=Calibration)


class CoverageRequest(StrictModel):
    assets: list[str] = Field(min_length=1, max_length=40)
    benchmark: str | None = "SPY"
    custom: HistoricalSelection | None = None


class Shock(StrictModel):
    presets: list[str] = Field(default_factory=list, max_length=20)
    asset_shocks: dict[str, Fraction] = Field(default_factory=dict)
    factor_shocks: dict[Factor, Annotated[float, Field(ge=-2000, le=2000)]] = Field(default_factory=dict)
    treasury_yield_bp: float = Field(default=0, ge=-2000, le=2000)
    durations: dict[str, Duration] = Field(default_factory=dict)
    allow_overlap: bool = False

    @model_validator(mode="after")
    def units(self):
        for factor, magnitude in self.factor_shocks.items():
            if not factor.endswith("_bp") and not -1 < magnitude <= 10:
                raise ValueError(f"{factor} shocks are decimal changes and must lie in (-1, 10]")
        return self


class FactorRequest(StrictModel):
    portfolio: Portfolio
    factors: list[Factor] = Field(min_length=1, max_length=6)
    calibration: Calibration = Field(default_factory=Calibration)

    @field_validator("factors")
    @classmethod
    def unique(cls, factors):
        if len(set(factors)) != len(factors):
            raise ValueError("select unique factors")
        return factors


class HypotheticalRequest(StrictModel):
    portfolio: Portfolio
    shock: Shock
    calibration: Calibration = Field(default_factory=Calibration)


class Dependence(StrictModel):
    mode: Mode = "none"
    strength: float = Field(default=0, ge=0, le=1)
    volatility_multiplier: Multiplier = 1
    asset_multipliers: dict[str, Multiplier] = Field(default_factory=dict)


class CovarianceRequest(StrictModel):
    portfolio: Portfolio
    dependence: Dependence
    calibration: Calibration = Field(default_factory=Calibration)
    mean_shocks: dict[str, Fraction] = Field(default_factory=dict)


class ReverseRequest(StrictModel):
    portfolio: Portfolio
    calibration: Calibration = Field(default_factory=Calibration)
    target_loss: float = Field(gt=0, lt=1)
    kind: Literal["asset", "factor", "treasury_yield_bp"]
    exposure: str
    lower: FiniteFloat = -0.8
    upper: FiniteFloat = 0
    durations: dict[str, Duration] = Field(default_factory=dict)

    @model_validator(mode="after")
    def bounds_order(self):
        if self.lower >= self.upper:
            raise ValueError("reverse bounds must be increasing")
        return self


class Scenario(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    historical: HistoricalSelection | None = None
    shock: Shock | None = None
    dependence: Dependence | None = None
    mean_shocks: dict[str, Fraction] = Field(default_factory=dict)

    @model_validator(mode="after")
    def has_model(self):
        if sum(value is not None for value in (self.historical, self.shock, self.dependence)) != 1:
            raise ValueError("choose exactly one scenario type")
        if self.mean_shocks and self.dependence is None:
            raise ValueError("mean shocks require a distributional scenario")
        return self


class ComparisonRequest(StrictModel):
    portfolios: list[Portfolio] = Field(min_length=1, max_length=6)
    scenarios: list[Scenario] = Field(min_length=1, max_length=8)
    calibration: Calibration = Field(default_factory=Calibration)


class StressedSimulationRequest(CovarianceRequest):
    model: Literal["gaussian", "student_t"] = "gaussian"
    degrees_of_freedom: float = Field(default=7, gt=2, le=1000)
    simulations: int = Field(default=10_000, ge=1000, le=100_000)
    horizon: int = Field(default=21, ge=1, le=252)
    seed: int = Field(default=42, ge=0, le=2**32-1)


class Metadata(BaseModel):
    dataset_id: str
    source: str
    model: str
    calculated_at: datetime
    elapsed_ms: float
    weights: Weights | None
    notional: float | None
    as_of: date | None
    assumptions: list[str]
    warnings: list[str]
    configuration: dict


class Coverage(BaseModel):
    scenario: str
    label: str
    start: date
    end: date
    available: bool
    observations: int
    reason: str | None


class CoverageResponse(BaseModel):
    metadata: Metadata
    scenarios: list[Coverage]
    presets: dict[str, str]


class Attribution(BaseModel):
    asset_return: float
    contribution: float
    monetary_pnl: float


class Observation(BaseModel):
    date: date
    value: float
    drawdown: float
    benchmark_value: float | None = None


class HistoricalResponse(BaseModel):
    metadata: Metadata
    coverage: Coverage
    return_fraction: float
    monetary_pnl: float
    maximum_drawdown: float
    annualized_volatility: float
    worst_daily_loss: float
    recovery_duration: int | None
    benchmark_return: float | None
    relative_return: float | None
    starting_regime: str | None
    assets: dict[str, Attribution]
    path: list[Observation]


class RegressionAsset(BaseModel):
    coefficients: dict[Factor, float]
    intercept: float
    r_squared: float | None
    annualized_residual_volatility: float


class FactorFit(BaseModel):
    start: date
    end: date
    observations: int
    condition_number: float | None
    design_rank: int
    assets: dict[str, RegressionAsset]
    units: dict[Factor, str]
    sources: dict[Factor, str]
    factor_dataset_id: str
    warnings: list[str]


class FactorResponse(BaseModel):
    metadata: Metadata
    fit: FactorFit


class ShockResponse(BaseModel):
    metadata: Metadata
    return_fraction: float
    monetary_pnl: float
    assets: dict[str, Attribution]
    direct_returns: dict[str, float]
    factor_contributions: dict[str, float]
    fit: FactorFit | None


class Contribution(BaseModel):
    weight: float
    marginal: float | None
    component: float
    percent: float | None


class DistributionRisk(BaseModel):
    annualized_volatility: float
    gaussian_var: float
    gaussian_es: float
    diversification_ratio: float | None
    assets: dict[str, Contribution]
    covariance: dict[str, dict[str, float]]


class CovarianceResponse(BaseModel):
    metadata: Metadata
    baseline: DistributionRisk
    stressed: DistributionRisk
    annualized_volatility_change: float
    var_change: float
    es_change: float
    estimation_start: date
    estimation_end: date
    observations: int


class SensitivityPoint(BaseModel):
    shock: float
    loss: float


class ReverseResponse(BaseModel):
    metadata: Metadata
    status: Literal["converged", "unreachable", "non_unique"]
    shock: float | None
    loss: float | None
    target: float
    iterations: int
    sensitivity: list[SensitivityPoint]
    unit: str


class ComparisonRow(BaseModel):
    portfolio: str
    scenario: str
    result: HistoricalResponse | ShockResponse | CovarianceResponse | None
    error: str | None = None


class ComparisonResponse(BaseModel):
    metadata: Metadata
    rows: list[ComparisonRow]


class StressedSimulationResponse(BaseModel):
    metadata: Metadata
    baseline: DistributionResponse
    stressed: DistributionResponse


class SavedRequest(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    configuration: ComparisonRequest


class SavedResponse(SavedRequest):
    id: str
    dataset_id: str
    saved_at: datetime
    resolved: list["SavedAllocation"]


class SavedAllocation(BaseModel):
    portfolio: str
    scenario: str
    weights: Weights | None
    dataset_id: str | None
    error: str | None
