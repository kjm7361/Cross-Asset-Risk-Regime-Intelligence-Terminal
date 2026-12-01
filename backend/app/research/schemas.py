"""Immutable design records. Importing this module does not load market data."""
from datetime import date, datetime
from hashlib import sha256
import json
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from ..data_engine import UNIVERSE

Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{1,79}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Revision = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
Seed = Annotated[int, Field(ge=0, le=2**31-1)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Cost = Annotated[float, Field(ge=0, le=250)]
StrategyId = Literal["A","B","C","D","E","F","EB","R1","R2","R3","R4","R5","R6"]


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Interval(Frozen):
    start: date
    end: date

    @model_validator(mode="after")
    def ordered(self):
        if self.start > self.end:
            raise ValueError("an inclusive interval requires start on or before end")
        return self


class AssetCoverage(Frozen):
    ticker: str
    first_close: date
    last_close: date
    observations: int = Field(gt=0)
    missing: int = Field(ge=0)

    @model_validator(mode="after")
    def ordered(self):
        if self.ticker not in UNIVERSE or self.first_close >= self.last_close:
            raise ValueError("invalid ETF coverage")
        return self


class Dataset(Frozen):
    dataset_id: str = Field(pattern=r"^ds_[0-9a-f]{12}$")
    sha256: Digest
    hash_scheme: Literal["schema-and-indexed-rows-v2"]
    source: Literal["yahoo_adjusted_close"]
    frequency: Literal["daily"]
    exchange_timezone: Literal["America/New_York"]
    coverage: Interval
    rows: int = Field(ge=504)
    assets: tuple[AssetCoverage, ...]

    @model_validator(mode="after")
    def consistent(self):
        if self.coverage.start == self.coverage.end:
            raise ValueError("dataset coverage must span multiple dates")
        if self.dataset_id != "ds_" + self.sha256[:12]:
            raise ValueError("dataset_id must match the content digest")
        if len({a.ticker for a in self.assets}) != len(self.assets):
            raise ValueError("duplicate ETF in coverage metadata")
        for asset in self.assets:
            if (asset.first_close < self.coverage.start or asset.last_close > self.coverage.end
                    or asset.observations + asset.missing != self.rows):
                raise ValueError("asset coverage is inconsistent with the source grid")
        return self


class Universe(Frozen):
    primary: tuple[str, ...] = Field(min_length=2)
    extended: tuple[str, ...] = Field(min_length=2)
    regime_features: tuple[str, ...] = ("SPY","IEF","SHY","LQD","HYG")
    min_complete_returns: int = Field(ge=252)
    min_predecision_completeness: Fraction = Field(default=.98, gt=0)
    missing_policy: Literal["no_fill_common_paired"] = "no_fill_common_paired"

    @model_validator(mode="after")
    def supported(self):
        for values in (self.primary, self.extended, self.regime_features):
            if len(set(values)) != len(values) or set(values) - UNIVERSE.keys():
                raise ValueError("ETF universes must contain unique supported tickers")
        if not set(self.primary) <= set(self.extended):
            raise ValueError("extended universe must include the primary universe")
        return self


class ChronologicalSplit(Frozen):
    id: Identifier
    training: Interval
    validation: Interval
    locked: Interval
    locked_history_previously_visible: bool

    @model_validator(mode="after")
    def disjoint(self):
        if any(interval.start == interval.end for interval in (self.training,self.validation,self.locked)):
            raise ValueError("each partition must span multiple dates")
        if not self.training.end < self.validation.start or not self.validation.end < self.locked.start:
            raise ValueError("training, validation and locked outcome intervals must be strictly chronological and disjoint")
        return self


class Search(Frozen):
    states: tuple[Literal[2,3,4,5], ...] = Field(min_length=1)
    hmm_sessions: tuple[int, ...] = Field(min_length=1)
    covariance_sessions: tuple[int, ...] = Field(min_length=1)
    refit: tuple[Literal["monthly","quarterly"], ...]
    rebalance: tuple[Literal["monthly","quarterly"], ...]
    shrinkage: tuple[Literal["none","diagonal_0.15","ledoit_wolf"], ...]
    state_ess: tuple[int, ...]
    confidence: tuple[Fraction, ...]
    turnover_penalty: tuple[Annotated[float, Field(ge=0,le=1)], ...]
    max_weight: tuple[Fraction, ...]
    candidate_limit: int = Field(ge=1,le=32)
    selection_rule: Literal["validation_paired_forecast_loss_with_stability_tiebreak"]
    selection_min_completeness: Fraction = Field(default=.95,gt=0)
    fallback_limit: Fraction = .10
    turnover_excess_limit: Fraction = .10
    relative_loss_tie: Fraction = .01

    @model_validator(mode="after")
    def bounded(self):
        for values in (self.states,self.hmm_sessions,self.covariance_sessions,self.refit,self.rebalance,
                       self.shrinkage,self.state_ess,self.confidence,self.turnover_penalty,self.max_weight):
            if not values or len(set(values)) != len(values):
                raise ValueError("search grid must specify unique candidates for every parameter")
        if any(not 252 <= n <= 5000 for n in self.hmm_sessions):
            raise ValueError("invalid HMM training window")
        if any(not 60 <= n <= 1500 for n in self.covariance_sessions):
            raise ValueError("invalid covariance window")
        if any(n < 10 or n > min(self.covariance_sessions) for n in self.state_ess):
            raise ValueError("state ESS is inconsistent with covariance windows")
        if 0 in self.max_weight or any(v < 1/16 for v in self.max_weight):
            raise ValueError("infeasible maximum asset weight")
        return self


class Model(Frozen):
    states: Literal[2,3,4,5] = 2
    hmm_sessions: int = Field(default=1000, ge=252, le=5000)
    covariance_sessions: int = Field(default=252, ge=60, le=1500)
    refit: Literal["monthly","quarterly"] = "monthly"
    rebalance: Literal["monthly","quarterly"] = "monthly"
    estimation_window: Literal["rolling","expanding"] = "rolling"
    covariance_estimator: Literal["sample","ledoit_wolf","conditional_diagonal"]
    minimum_state_ess: int = Field(default=30,ge=10,le=252)
    minimum_regime_confidence: Fraction = 0
    turnover_penalty: float = Field(default=0,ge=0,le=1)
    expected_return: Literal["zero","historical_conditional"] = "zero"

    @model_validator(mode="after")
    def enough_rows(self):
        if self.minimum_state_ess > self.covariance_sessions:
            raise ValueError("ESS minimum exceeds covariance window")
        return self


class Constraints(Frozen):
    long_only: Literal[True] = True
    fully_invested: Literal[True] = True
    max_weight: Fraction = Field(default=.30,gt=0)
    max_turnover: Fraction | None = None


class Execution(Frozen):
    signal: Literal["session_close_after_data_available"]
    fill: Literal["next_valid_session_close"]
    first_realized_return: Literal["first_close_to_close_after_fill"]
    holding: Literal["drift_between_fills"]
    turnover: Literal["half_l1_including_cash"]
    cost_bps_per_half_l1: Cost
    sensitivity_bps_per_half_l1: tuple[Cost, ...]
    annual_cash_rate: FiniteFloat = Field(default=0,gt=-1,le=1)

    @model_validator(mode="after")
    def cost_grid(self):
        costs = self.sensitivity_bps_per_half_l1
        if tuple(sorted(set(costs))) != costs or 0 not in costs or self.cost_bps_per_half_l1 not in costs:
            raise ValueError("sorted unique costs must include zero and the primary cost")
        return self


class Evaluation(Frozen):
    primary_metric: Literal["paired_net_sharpe_delta"]
    covariance_loss: Literal["normalized_squared_frobenius"]
    tail_loss: Literal["pinball_95"]
    annualization: Literal[252]
    bootstrap: Literal["paired_circular_moving_block"]
    alpha: Literal[0.05]
    bootstrap_draws: int = Field(ge=1999,le=100000)
    block_length: int = Field(ge=2,le=100)
    sensitivity_blocks: tuple[int, ...]
    minimum_paired_sessions: int = Field(ge=252)
    minimum_forecast_opportunities: int = Field(default=36,ge=20)
    forecast_block_sizes: tuple[int, ...] = (2,3,6)
    primary_forecast_block: int = 3
    secondary_cost_bps_per_half_l1: Cost = 25
    tail_confidence: Literal[0.95] = .95
    min_valid_bootstrap_fraction: Fraction = Field(default=.95,gt=0)
    economic_sharpe_margin: float = Field(gt=0,le=1)
    secondary_adjustment: Literal["holm"]

    @model_validator(mode="after")
    def valid_blocks(self):
        lengths = self.sensitivity_blocks
        if (tuple(sorted(set(lengths))) != lengths or self.block_length not in lengths
                or any(n < 2 or n > self.minimum_paired_sessions//5 for n in lengths)):
            raise ValueError("invalid bootstrap sensitivity blocks")
        forecast = self.forecast_block_sizes
        if (tuple(sorted(set(forecast))) != forecast or self.primary_forecast_block not in forecast
                or any(n < 2 or n > self.minimum_forecast_opportunities//5 for n in forecast)):
            raise ValueError("invalid forecast-opportunity bootstrap blocks")
        return self


class ResearchPlan(Frozen):
    protocol_id: Identifier
    revision: int = Field(ge=1)
    amends_protocol: Digest | None = None
    change_reason: Annotated[str, Field(min_length=10,max_length=500)] | None = None
    dataset: Dataset
    universe: Universe
    split: ChronologicalSplit
    strategies: tuple[StrategyId, ...]
    primary_strategy: Literal["R3"]
    comparator: Literal["E"]
    model: Model
    constraints: Constraints
    search: Search
    execution: Execution
    evaluation: Evaluation
    hmm_seed: Seed
    bootstrap_seed: Seed
    simulation_seed: Seed

    @model_validator(mode="after")
    def coherent(self):
        if (self.revision>1) != (self.amends_protocol is not None and self.change_reason is not None):
            raise ValueError("protocol revisions must identify the superseded hash and rationale")
        if self.revision==1 and (self.amends_protocol or self.change_reason):
            raise ValueError("initial revision cannot amend an earlier protocol")
        if len(self.strategies) != 13 or len(set(self.strategies)) != len(self.strategies):
            raise ValueError("specify every prespecified strategy exactly once")
        coverage = {asset.ticker:asset for asset in self.dataset.assets}
        required = set(self.universe.extended) | set(self.universe.regime_features)
        if required - coverage.keys():
            raise ValueError("missing coverage for configured assets")
        if not (self.dataset.coverage.start <= self.split.training.start
                and self.split.locked.end <= self.dataset.coverage.end):
            raise ValueError("proposed splits exceed the inspected dataset coverage")
        if any(coverage[ticker].first_close > self.split.training.start
               for ticker in set(self.universe.primary) | set(self.universe.regime_features)):
            raise ValueError("primary assets and model features must be available at training start")
        if any(coverage[ticker].observations <= self.universe.min_complete_returns for ticker in required):
            raise ValueError("dataset metadata fails the minimum observed price count")
        if (self.evaluation.secondary_cost_bps_per_half_l1 <= self.execution.cost_bps_per_half_l1
                or self.evaluation.secondary_cost_bps_per_half_l1 not in self.execution.sensitivity_bps_per_half_l1):
            raise ValueError("the adverse secondary cost must be above the primary cost and on the declared grid")
        if min(self.constraints.max_weight,*self.search.max_weight)*len(self.universe.primary)<1:
            raise ValueError("individual weight cap is infeasible for the primary universe")
        return self

    def configuration_hash(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"),sort_keys=True,separators=(",",":"),allow_nan=False)
        return sha256(payload.encode()).hexdigest()


class RunRequest(Frozen):
    experiment_id: UUID
    mode: Literal["validation","final_test"]
    configuration_hash: Digest
    dataset_sha256: Digest
    split_id: Identifier
    decision: date
    last_fit_observation: date
    last_feature_observation: date
    fill: date
    outcome: Interval


class FutureApproval(Frozen):
    """Proposed approval record. Phase 1 does not consume or grant approvals."""
    id: UUID
    configuration_hash: Digest
    dataset_sha256: Digest
    split_id: Identifier
    selected_artifact_sha256: Digest
    code_revision: Revision
    independent_reviewer: Identifier
    approved_at: AwareDatetime


class SoftwareVersion(Frozen):
    name: str
    version: str


class Metric(Frozen):
    name: Identifier
    value: FiniteFloat | None
    unit: str


class ExperimentRecord(Frozen):
    experiment_id: UUID
    hypothesis_id: Literal["H1","H2","H3","H4","H5"]
    strategy_id: StrategyId
    mode: Literal["validation","final_test"]
    dataset_id: str = Field(pattern=r"^ds_[0-9a-f]{12}$")
    dataset_sha256: Digest
    split_id: Identifier
    configuration_hash: Digest
    git_revision: Revision
    model: Model
    seed: Seed
    recorded_at: AwareDatetime
    execution_seconds: Annotated[FiniteFloat,Field(ge=0)] | None = None
    software: tuple[SoftwareVersion, ...]
    metrics: tuple[Metric, ...] = ()
    warnings: tuple[str, ...] = ()
    artifacts: tuple[str, ...] = ()
    request_id: Identifier | None = None
    job_id: Identifier | None = None
    approval_id: UUID | None = None
