from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from ..portfolio.schemas import Method, PortfolioConstraints
from ..risk.inputs import normalize_assets, validate_weights
from ..risk.schemas import Confidence, CovarianceDetails, Weights
from ..simulation.schemas import SimulationResponse, Strategy
from ..stress.schemas import Dependence, StrictModel

Measure = Literal["hard", "weighted"]
Estimator = Literal["sample", "shrinkage"]
Target = Literal["unconditional", "current", "state", "mixture"]


class Calibration(StrictModel):
    assets: list[str] = Field(min_length=1, max_length=16)
    as_of: date | None = None
    states: int = Field(default=2, ge=2, le=5)
    training_window: int = Field(default=1000, ge=120, le=5000)
    estimation_window: int = Field(default=504, ge=30, le=1500)
    minimum_observations: int = Field(default=20, ge=5, le=200)
    seed: int = Field(default=42, ge=0, le=2**31-1)
    assignment: Measure = "weighted"
    covariance: Estimator = "sample"
    shrinkage: float = Field(default=.15, ge=0, le=1)
    forecast_horizon: int = Field(default=5, ge=1, le=252)
    selected_state: int = Field(default=0, ge=0, le=4)

    @field_validator("assets")
    @classmethod
    def normalize(cls, assets):
        return normalize_assets(assets)

    @model_validator(mode="after")
    def valid_state(self):
        if self.selected_state >= self.states:
            raise ValueError("selected state must exist in the requested model")
        return self


class RiskRequest(Calibration):
    weights: Weights
    confidence: Confidence = .95
    benchmark: str | None = "SPY"

    @field_validator("weights")
    @classmethod
    def check(cls, weights):
        return validate_weights(weights)

    @model_validator(mode="after")
    def check_universe(self):
        if not set(self.weights) <= set(self.assets):
            raise ValueError("weights must refer to selected calibration assets")
        return self


class AllocationRequest(Calibration):
    method: Method = "minimum_variance"
    confidence: Confidence = .95
    risk_aversion: float = Field(default=4, gt=0, le=10000)
    constraints: PortfolioConstraints = Field(default_factory=PortfolioConstraints)
    rolling_window: int = Field(default=60, ge=20, le=252)
    minimum_confidence: float = Field(default=0, ge=0, le=1)
    smoothing: float = Field(default=0, ge=0, le=1)
    turnover_penalty: float = Field(default=0, ge=0, le=10)
    transaction_cost_bps: float = Field(default=0, ge=0, le=1000)
    minimum_rebalance_days: int = Field(default=0, ge=0, le=252)
    last_rebalanced: date | None = None
    persistence: int = Field(default=1, ge=1, le=40)

    @model_validator(mode="after")
    def previous_required(self):
        if (self.minimum_confidence or self.smoothing or self.turnover_penalty or
                self.minimum_rebalance_days or self.persistence > 1) and not self.constraints.previous_weights:
            raise ValueError("decision rules and turnover penalty require previous weights")
        if self.minimum_rebalance_days and not self.last_rebalanced:
            raise ValueError("minimum rebalance spacing requires a prior rebalance date")
        return self


Probability = Annotated[float, Field(ge=0, le=1)]


class SimulationRequest(RiskRequest):
    model: Literal["gaussian", "student_t"] = "gaussian"
    degrees_of_freedom: float = Field(default=8, gt=2, le=1000)
    simulations: int = Field(default=5000, ge=1000, le=100000)
    horizon: int = Field(default=21, ge=1, le=252)
    simulation_seed: int = Field(default=42, ge=0, le=2**32-1)
    notional: float = Field(default=1_000_000, gt=0, le=1e15)
    strategy: Strategy = "buy_and_hold"
    rebalance_interval: int | None = Field(default=None, ge=1, le=252)
    initial_type: Literal["predicted", "filtered"] = "predicted"
    initial_probabilities: list[Probability] | None = Field(default=None, min_length=2, max_length=5)
    transition_matrix: list[list[Probability]] | None = Field(default=None, min_length=2, max_length=5)
    dependence: Dependence | None = None

    @model_validator(mode="after")
    def scenario_parameters(self):
        if (self.strategy == "periodic") != (self.rebalance_interval is not None):
            raise ValueError("periodic rebalancing requires an interval")
        if self.initial_probabilities is not None and (len(self.initial_probabilities) != self.states
                or abs(sum(self.initial_probabilities)-1) > 1e-9):
            raise ValueError("initial probabilities must sum to one and match the state count")
        if self.transition_matrix is not None and (len(self.transition_matrix) != self.states
                or any(len(row) != self.states or abs(sum(row)-1) > 1e-9 for row in self.transition_matrix)):
            raise ValueError("transition matrix must be square, match state count, and have unit row sums")
        return self


class StressRequest(RiskRequest):
    dependence: Dependence
    persistent_days: int = Field(default=21, ge=1, le=252)


class Metadata(BaseModel):
    dataset_id: str
    source: str
    model_version: str
    seed: int
    decision_timestamp: date
    training_start: date
    training_end: date
    estimation_start: date
    estimation_end: date
    probability_type: str
    filtered_probabilities: list[float]
    predicted_probabilities: list[float]
    forecast_horizon: int
    configuration: dict
    assignment: Measure
    covariance_estimator: Estimator
    elapsed_ms: float
    weights: Weights | None
    assets: list[str]
    assumptions: list[str]
    warnings: list[str]


class State(BaseModel):
    id: int
    label: str
    market_return: float
    trailing_volatility: float
    expected_duration: float | None


class History(BaseModel):
    date: date
    state: int
    filtered: list[float]
    predicted: list[float]
    smoothed: list[float]


class TransitionPoint(BaseModel):
    horizon: int
    probabilities: list[float]
    first_passage: float
    entry_probability: float
    remain_given_state: float
    continuous_from_current: float


class TransitionResponse(BaseModel):
    metadata: Metadata
    states: list[State]
    current_state: int
    filtered: list[float]
    predicted: list[float]
    transition_matrix: list[list[float]]
    forecast: list[TransitionPoint]
    timeline: list[History]
    entropy: float
    normalized_entropy: float
    selected_state: int


class Covariance(BaseModel):
    state: int | None
    label: str
    observations: int
    effective_observations: float
    mean: Weights | None
    annualized_asset_volatility: Weights | None
    covariance: dict[str, Weights] | None
    correlation: dict[str, dict[str, float | None]] | None
    diagnostics: CovarianceDetails | None
    warning: str | None


class CovarianceResponse(BaseModel):
    metadata: Metadata
    states: list[Covariance]
    unconditional: Covariance
    mixture: Covariance
    predictive_probabilities: list[float]


class RiskMeasure(BaseModel):
    label: str
    annualized_volatility: float
    downside_deviation: float | None
    benchmark_beta: float | None
    mean_conditioned_drawdown: float | None
    drawdown_95: float | None
    historical_var: float | None
    historical_es: float | None
    gaussian_var: float
    gaussian_es: float
    effective_tail_observations: float | None
    observations: int
    effective_observations: float
    asset_class_weights: Weights
    asset_class_risk: dict[str, float | None]
    warnings: list[str]


class RiskResponse(BaseModel):
    metadata: Metadata
    confidence: Confidence
    states: list[RiskMeasure | None]
    unconditional: RiskMeasure
    current: RiskMeasure | None
    mixture: RiskMeasure | None
    predictive_probabilities: list[float]


class Allocation(BaseModel):
    weights: Weights
    asset_class_weights: Weights
    proposed_weights: Weights
    weight_changes: Weights | None
    turnover: float | None
    transaction_cost_fraction: float | None
    annualized_volatility: float
    volatility_change: float | None
    max_constraint_violation: float
    solver: str
    status: str
    diagnostics: str
    iterations: int
    rules: list[str]


class AllocationResponse(BaseModel):
    metadata: Metadata
    method: Method
    forecast_probabilities: list[float]
    confidence: Confidence
    filtered_probabilities: list[float]
    allocations: dict[str, Allocation | str]


class SimulationPair(BaseModel):
    metadata: Metadata
    baseline: SimulationResponse
    switching: SimulationResponse
    initial_probabilities: list[float]
    transition_matrix: list[list[float]]
    occupancy: list[list[float]]
    occupancy_histograms: list[list[int]]
    transition_counts: list[list[int]]
    transition_frequencies: list[list[float | None]]
    states: list[State]


class StressResponse(BaseModel):
    metadata: Metadata
    baseline: RiskMeasure
    scenarios: dict[str, RiskMeasure | str]
    calm_to_stress_endpoint_probability: float | None


class UncertaintyResponse(BaseModel):
    metadata: Metadata
    converged: bool
    iterations: int
    likelihood_delta: float | None
    normalized_entropy: float
    transition_early: list[list[float | None]]
    transition_late: list[list[float | None]]
    transition_max_absolute_change: float | None
    half_window_effective_observations: list[float]
    window_volatility_change: dict[int, float] | None
    state_volatility_gaps: list[float]
