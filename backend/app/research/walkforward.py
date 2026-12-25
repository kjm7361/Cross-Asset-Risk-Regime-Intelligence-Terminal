"""Validation-only walk-forward replay. Strategies receive isolated decision inputs."""
from copy import copy
from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
from time import perf_counter
from typing import Literal, Protocol
from uuid import UUID, uuid4

import exchange_calendars as xcals
import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from ..regimes import alignment, filtered_probabilities, fit_gaussian_hmm
from .costs import Scenario, turnover as one_way
from .dataset import ResearchReader, Snapshot
from .policy import load_plan
from .schemas import Digest, Frozen, Model, Revision, Seed

ROOT = Path(__file__).resolve().parents[3]
Weights = dict[str, FiniteFloat]


class Config(Frozen):
    partition: Literal["validation"] = "validation"
    through: date = date(2021, 12, 31)
    universe: Literal["primary", "extended"] = "primary"
    model: Model = Field(default_factory=lambda: Model(covariance_estimator="sample"))
    minimum: int = Field(default=2, ge=2)
    hmm: bool = False
    max_weight: FiniteFloat = Field(default=.30,gt=0,le=1)
    max_turnover: FiniteFloat | None = Field(default=None,ge=0,le=1)
    exploratory_lw: bool = False
    seed: Seed = 42
    wealth: FiniteFloat = Field(default=1, gt=0)
    cost_policy: Literal["zero_gross_only"] = "zero_gross_only"


class State(Frozen):
    cash: float
    shares: Weights
    values: Weights
    weights: Weights
    nav: FiniteFloat
    marked: date | None = None


class Fit(Frozen):
    signal: date
    start: date
    end: date
    identifier: Digest
    parameters: dict
    iterations: int
    converged: bool


class Filter:
    """Retain an isolated estimator and advance from the last posterior."""
    def __init__(self, features, day, config, snapshot=""):
        model = config.model
        prefix = features.iloc[:-model.covariance_sessions]
        if model.estimation_window == "rolling":
            prefix = prefix.tail(model.hmm_sessions)
        if len(prefix) < max(config.minimum, model.hmm_sessions):
            raise ValueError("insufficient fitting history")
        self.scaler = StandardScaler().fit(prefix)
        x = self.scaler.transform(prefix)
        # Fixed reduction order keeps independent seeded fits reproducible across snapshot versions.
        with threadpool_limits(limits=1):
            self.hmm = fit_gaussian_hmm(x, model.states, config.seed,
                scope=(snapshot,day,prefix.index[0],prefix.index[-1],config.universe,
                       model.covariance_sessions,model.estimation_window,tuple(prefix),"forward-rank-v1"))
        self.order = alignment(list(prefix), self.hmm.means_)
        params = {name: getattr(self.hmm, name).tolist() for name in
                  ("means_", "covars_", "transmat_", "startprob_")}
        params.update(center=self.scaler.mean_.tolist(), scale=self.scaler.scale_.tolist(),
                      order=self.order.tolist(), seed=config.seed, columns=list(prefix))
        monitor = self.hmm.monitor_
        posterior, _ = filtered_probabilities(self.hmm, x)
        params["training_posterior"] = posterior[-1,self.order].tolist()
        self.fit = Fit(signal=day, start=prefix.index[0].date(), end=prefix.index[-1].date(),
                       identifier=digest(params), parameters=params, iterations=monitor.iter,
                       converged=len(monitor.history) > 1 and
                       abs(monitor.history[-1] - monitor.history[-2]) < self.hmm.tol)
        self.prior = posterior[-1] @ self.hmm.transmat_
        self.last = prefix.index[-1]
        self.history = pd.DataFrame()

    def advance(self, features):
        new = features.loc[features.index > self.last]
        if len(new):
            step = copy(self.hmm)
            step.startprob_ = self.prior.copy()
            post, _ = filtered_probabilities(step, self.scaler.transform(new))
            self.prior = post[-1] @ self.hmm.transmat_
            self.last = new.index[-1]
            self.history = pd.concat([self.history, pd.DataFrame(post[:, self.order], index=new.index)])


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Context:
    close: datetime
    assets: tuple[str, ...]
    returns: pd.DataFrame
    observations: pd.DataFrame
    state: State
    config: Config
    snapshot: str
    fit: Fit | None
    filtered: pd.DataFrame
    predicted: tuple[float, ...]
    executable_prediction: tuple[float, ...]
    intervals: int = 1
    model_error: str | None = None
    previous_target: Weights | None = None


Matrix = tuple[tuple[FiniteFloat, ...], ...]


class StateRecord(Frozen):
    rank: int
    label: str
    count: int
    ess: FiniteFloat
    weights: tuple[FiniteFloat,...]
    mean: tuple[FiniteFloat,...] | None
    covariance: Matrix | None
    condition: FiniteFloat | None
    warning: str | None


class ConditionalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    intervals: int
    probability_type: Literal["forward_filtered"] = "forward_filtered"
    dates: tuple[date,...] = ()
    states: tuple[StateRecord,...] = ()
    selected: int | None = None
    transition: Matrix = ()
    occupation: tuple[FiniteFloat,...] = ()
    first: tuple[FiniteFloat,...] = ()
    shrinkage: str = "none"
    mean: tuple[FiniteFloat,...] = ()
    within: Matrix = ()
    between: Matrix = ()
    covariance: Matrix = ()
    scenarios: tuple[FiniteFloat,...] = ()
    variance: FiniteFloat | None = None
    solver: str | None = None
    status: str | None = None
    iterations: int | None = None
    contributions: dict[str,Weights] = {}
    max_budget_error: FiniteFloat | None = None
    threshold: FiniteFloat | None = None
    reason: str | None = None
    probability_history: Matrix = ()
    solver_message: str | None = None


class Calibration(Frozen):
    estimator: Literal["sample", "ledoit_wolf"]
    assets: tuple[str, ...]
    start: date
    end: date
    observations: int
    input_hash: Digest
    sample: tuple[tuple[FiniteFloat, ...], ...]
    shrinkage: FiniteFloat | None
    variance: FiniteFloat
    frequency: Literal["daily"] = "daily"
    expected_return: Literal["zero"] = "zero"
    rank: int
    solver: str
    status: str
    message: str
    iterations: int
    budgets: Weights
    contributions: dict[str, Weights]
    concentration: FiniteFloat | None
    max_budget_error: FiniteFloat | None


class Target(Frozen):
    conditional: ConditionalRecord | None = None
    calibration: Calibration | None = None
    weights: Weights
    objective: FiniteFloat | None = None
    diagnostics: dict[str, FiniteFloat] = {}
    warnings: tuple[str, ...] = ()
    fallback: str | None = None
    forecast: tuple[tuple[FiniteFloat, ...], ...] | None = None


class Strategy(Protocol):
    identifier: str
    def settings(self) -> dict: ...
    def decide(self, context: Context) -> Target: ...


class EqualWeight:
    identifier = "reference_equal"

    def settings(self):
        return {}

    def decide(self, context):
        return Target(weights=dict.fromkeys(context.assets, 1 / len(context.assets)))


class FixedWeight:
    identifier = "reference_fixed"

    def __init__(self, weights: Weights):
        self.weights = dict(weights)

    def settings(self):
        return {"weights": list(self.weights.items())}

    def decide(self, context):
        return Target(weights=self.weights)


def validate(target, assets, cap):
    if tuple(target.weights) != assets:
        raise ValueError("incorrect asset order or membership")
    w = np.asarray(list(target.weights.values()))
    if not np.isfinite(w).all() or (w < 0).any() or (w > cap + 1e-12).any() or abs(w.sum()-1) > 1e-10:
        raise ValueError("infeasible allocation")


class Decision(Frozen):
    close: datetime
    assets: tuple[str, ...]
    start: date | None
    end: date | None
    observations: int
    input_hash: Digest
    feature_cutoff: date | None
    added: tuple[str, ...]
    removed: tuple[str, ...]
    state: State
    fit_id: str | None
    filtered: tuple[float, ...]
    predicted: tuple[float, ...]
    executable_prediction: tuple[float, ...]
    target: Target | None
    failure: str | None
    failure_code: str | None = None


class Execution(Frozen):
    signal: date
    requested: date
    actual: date | None = None
    first_outcome: date | None = None
    delayed: tuple[date, ...] = ()
    status: Literal["filled", "cancelled", "terminal"]
    pretrade: Weights
    target: Weights
    turnover: float | None = None
    cost: float | None = None


class Mark(Frozen):
    day: date
    state: State | None
    gross_return: float | None
    gap_return: float | None
    missing: tuple[str, ...]
    eligible_for_inference: bool
    net_return: float | None = None
    net_wealth: float | None = None


class Event(Frozen):
    at: datetime
    kind: str
    detail: str = ""


class Result(Frozen):
    scenarios: tuple[Scenario, ...] = ()
    experiment: UUID
    config: Config
    provenance: dict
    configuration_hash: Digest
    revision: Revision
    started: datetime
    completed: datetime
    seconds: float
    decisions: list[Decision]
    executions: list[Execution]
    marks: list[Mark]
    fits: list[Fit]
    events: list[Event]
    scheduled: int
    available: int
    coverage: float | None
    warnings: list[str]

    def save(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.experiment}.json"
        payload = self.model_dump_json()
        with path.open("x") as out:
            out.write(payload)
        return path


def mark(state, prices, day):
    values = {a: q * prices[a] for a, q in state.shares.items()}
    nav = state.cash + sum(values.values())
    return State(cash=state.cash, shares=state.shares, values=values, nav=nav,
                 weights={a: v/nav for a, v in values.items()}, marked=day)


class CostPolicy(Protocol):
    def charge(self, wealth: float, turnover: float) -> float: ...


class ZeroCost:
    def charge(self, wealth, turnover):
        return 0.0


def trade(state, target, prices, policy: CostPolicy = ZeroCost()):
    turnover = one_way(dict(state.weights, CASH=state.cash/state.nav), target)
    investable = state.nav - policy.charge(state.nav, turnover)
    values = {a: investable*w for a, w in target.items() if w}
    shares = {a: v/prices[a] for a, v in values.items()}
    return State(cash=0, shares=shares, values=values, nav=investable,
                 weights=target, marked=state.marked), turnover


def frozen_reader():
    plan = load_plan(ROOT/"research/configs/m4-phase1-design-v1.json")
    frozen = Snapshot.model_validate_json((ROOT/"research/manifests/m4-phase2-xnys.json").read_bytes())
    reader = ResearchReader(ROOT/"data/research/snapshots"/frozen.snapshot_id, plan)
    if reader.manifest != frozen or version("exchange-calendars") != frozen.calendar_version:
        raise ValueError("snapshot or calendar differs from frozen manifest")
    return reader


def run(config: Config, strategy: Strategy) -> Result:
    return _replay(frozen_reader(), config, strategy)


def _replay(reader, config, strategy):
    if not callable(getattr(strategy, "decide", None)) or not callable(getattr(strategy, "settings", None)):
        raise ValueError("unsupported strategy")
    started = datetime.now(timezone.utc)
    clock = perf_counter()
    plan = reader.plan
    split = plan.split.validation
    if not split.start <= config.through <= split.end:
        raise PermissionError("validation only")
    from .benchmarks import Benchmark, validate_config
    benchmark = strategy.identifier if isinstance(strategy, Benchmark) else None
    model = config.model
    regime = bool(benchmark and benchmark.startswith("R"))
    previous_target = None
    if benchmark:
        strategy.frozen = None
        strategy.training_end = plan.split.training.end
        validate_config(benchmark, config, plan, ablation=getattr(strategy,"ablation",False))
    provenance = dict(dataset=plan.dataset.dataset_id, sha256=plan.dataset.sha256,
                      snapshot=reader.manifest.snapshot_id, protocol=plan.protocol_id,
                      revision=plan.revision, split=plan.split.id, plan_hash=plan.configuration_hash(),
                      strategy=strategy.identifier, settings=strategy.settings(),
                      execution=plan.execution.model_dump(mode="json"), python=platform.python_version(),
                      versions={p: version(p) for p in ("numpy","pandas","scipy","hmmlearn",
                                "scikit-learn","exchange-calendars","pyarrow","pydantic")})
    provenance["engine_sha256"] = sha256(Path(__file__).read_bytes()).hexdigest()
    if benchmark:
        provenance["benchmark_sha256"] = sha256(Path(__file__).with_name("benchmarks.py").read_bytes()).hexdigest()
    if regime:
        provenance["conditional_sha256"] = sha256(Path(__file__).with_name("conditional.py").read_bytes()).hexdigest()
    config_hash = digest([config.model_dump(mode="json"), provenance])
    revision = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True).strip()
    auth = dict(split_id=plan.split.id, configuration_hash=plan.configuration_hash(),
                purpose="walk-forward validation")
    calendar = xcals.get_calendar("XNYS", start=str(plan.split.training.start), end=str(split.end))
    days = calendar.sessions_in_range(str(plan.split.training.end), str(split.end))
    days = days.tz_localize(None)
    def ends(freq):
        periods = days.to_period("M" if freq == "monthly" else "Q")
        return set(days[~periods.duplicated(keep="last")])
    signals, refits = ends(model.rebalance), ends(model.refit)
    if pd.Timestamp(config.through) not in days:
        raise ValueError("end must be an XNYS session")
    # Scheduled intervals depend only on the exchange calendar, including the terminal signal.
    horizons = {}
    if regime:
        future = xcals.get_calendar("XNYS",start=str(plan.split.training.end),end=str((pd.Timestamp(split.end)+pd.offsets.MonthEnd(4)).date())).sessions
        periods = future.to_period("M" if model.rebalance=="monthly" else "Q")
        positions = np.flatnonzero(~periods.duplicated(keep="last"))
        horizons = {future[i]: int(j-i) for i,j in zip(positions,positions[1:])}
    days = days[days <= pd.Timestamp(config.through)]
    # Only the accounting loop sees the validation tape. No reference enters Context.
    tape = reader.validation_marks(through=config.through, **auth)
    state = State(cash=config.wealth, nav=config.wealth, shares={}, values={}, weights={})
    pending = lifecycle = None
    gap = invalid = False
    decisions, executions, marks, fits, events, warnings = [], [], [], [], [], []
    for i, stamp in enumerate(days):
        day = stamp.date()
        close = calendar.session_close(stamp).to_pydatetime()
        def emit(kind, detail=""):
            events.append(Event(at=close, kind=kind, detail=detail))
        emit("session")
        terminal = i == len(days)-1
        if i:
            prices = tape.loc[stamp].to_dict()
            emit("observation")
            missing = tuple(a for a in state.shares if pd.isna(prices[a]))
            daily = multi = None
            if missing:
                emit("missing_mark", ",".join(missing))
            else:
                previous = state.nav
                state = mark(state, prices, day)
                if i > 1:
                    if gap:
                        multi = state.nav/previous-1
                    else:
                        daily = state.nav/previous-1
                emit("valuation")
            gap = bool(missing)
            usable = daily is not None and not invalid
            if pending:
                signal, requested, target, delays = pending
                status = None
                turnover = None
                pre = dict(state.weights, CASH=state.cash/state.nav)
                if terminal or stamp in signals:
                    status = "terminal" if terminal else "cancelled"
                    invalid = True
                elif missing or any(pd.isna(prices[a]) for a in target):
                    delays.append(day)
                    emit("delay", "incomplete common close")
                else:
                    state, turnover = trade(state, target, prices)
                    previous_target = target.copy()
                    status = "filled"
                    invalid = False
                    emit("rebalance")
                    emit("cost", "zero_gross_only")
                if status:
                    filled = status == "filled"
                    executions.append(Execution(signal=signal, requested=requested,
                        actual=day if filled else None, first_outcome=days[i+1].date() if filled else None,
                        delayed=delays, status=status, pretrade=pre, target=target,
                        turnover=turnover, cost=0 if filled else None))
                    emit(status)
                    pending = None
            marks.append(Mark(day=day, state=None if missing else state, gross_return=daily,
                              gap_return=multi, missing=missing, eligible_for_inference=usable))
        if stamp not in signals and not (config.hmm and stamp in refits):
            continue
        universe = "equity_bond" if benchmark == "EB" else config.universe
        data = reader.decision(as_of=day, universe=universe, **auth)
        assets = data.eligible_assets
        returns = data.simple_returns.loc[:, list(assets)].iloc[1:]
        if benchmark == "C":
            returns = returns.loc[:plan.split.training.end].dropna().tail(504)
        elif model.estimation_window == "rolling" or config.hmm:
            returns = returns.tail(model.covariance_sessions)
        features = data.hmm_features
        error = None
        if config.hmm:
            try:
                conditional = data.prices.index[-model.covariance_sessions:]
                if not conditional.equals(features.index[-model.covariance_sessions:]):
                    raise ValueError("incomplete conditional feature window")
                if stamp in refits:
                    training_dates = data.prices.index[:-model.covariance_sessions]
                    if model.estimation_window == "rolling":
                        training_dates = training_dates[-model.hmm_sessions:]
                    else:
                        training_dates = training_dates[training_dates >= features.index[0]]
                    if not training_dates.equals(features.index[:-model.covariance_sessions][-len(training_dates):]):
                        raise ValueError("incomplete fitting window")
                    lifecycle = None
                    fit_clock = perf_counter()
                    lifecycle = Filter(features, day, config, reader.manifest.snapshot_id)
                    if getattr(strategy, "ablation", False):
                        strategy.times["fitting"] = strategy.times.get("fitting",0.)+perf_counter()-fit_clock
                    fits.append(lifecycle.fit)
                    emit("refit", lifecycle.fit.identifier)
                if lifecycle is None or not lifecycle.fit.converged:
                    raise ValueError("no converged scheduled fit")
                lifecycle.advance(features)
                if lifecycle.last != stamp:
                    raise ValueError("missing current features")
                emit("filter")
            except (ValueError, RuntimeError, np.linalg.LinAlgError, FloatingPointError) as exc:
                lifecycle = None
                error = str(exc)
                warnings.append(f"{day} {error}")
                emit("model_failure", error)
        if stamp not in signals:
            continue
        emit("decision")
        target = None
        failure_code = None
        history = lifecycle.history.reindex(returns.index) if lifecycle else pd.DataFrame()
        predicted = tuple(lifecycle.prior[lifecycle.order]) if lifecycle else ()
        executable = tuple((lifecycle.prior @ lifecycle.hmm.transmat_)[lifecycle.order]) if lifecycle else ()
        filtered = tuple(history.iloc[-1]) if lifecycle and not error else ()
        fit = lifecycle.fit if lifecycle else None
        input_hash = sha256(pd.util.hash_pandas_object(returns).values.tobytes()).hexdigest()
        try:
            required = max(config.minimum, model.covariance_sessions)
            if benchmark:
                required = config.minimum
                if benchmark in ("D","E","F") and len(returns) < model.covariance_sessions:
                    raise ValueError("insufficient scheduled calibration history")
            if (error and not regime) or gap or not assets or len(returns.dropna()) < required:
                raise ValueError(error or "missing valuation or insufficient common history")
            # Rebuild axes as well as values so callbacks cannot mutate shared index buffers.
            isolated = returns.copy(deep=True)
            isolated.index = returns.index.copy(deep=True)
            isolated.columns = returns.columns.copy(deep=True)
            context = Context(close, assets, isolated,
                              data.prices.loc[returns.index, list(assets)].copy(deep=True),
                              state.model_copy(deep=True), config.model_copy(deep=True),
                              reader.manifest.snapshot_id, fit.model_copy(deep=True) if fit else None,
                              history.copy(deep=True), predicted, executable, horizons.get(stamp,1), error,
                              previous_target.copy() if previous_target else None)
            proposal = Target.model_validate(strategy.decide(context)).model_copy(deep=True)
            if benchmark == "EB" and proposal.weights != {"SPY":.6,"IEF":.4}:
                raise ValueError("invalid contextual target")
            validate(proposal, assets, 1 if benchmark == "EB" else config.max_weight)
            if config.max_turnover is not None and state.shares:
                names = state.weights.keys() | proposal.weights.keys()
                change = sum(abs(state.weights.get(a,0)-proposal.weights.get(a,0)) for a in names)/2
                if change > config.max_turnover + 1e-8:
                    raise ValueError("signal turnover limit exceeded")
            target = proposal
            error = None
            emit("target")
            warnings.extend(f"{day} {message}" for message in target.warnings)
            if target.fallback:
                emit("fallback", target.fallback)
            if target.fallback == "hold_drift":
                emit("hold_drift")
            elif not terminal:
                pending = (day, days[i+1].date(), target.weights, [])
                emit("scheduled")
            else:
                emit("terminal_skip")
        except (ValueError, RuntimeError, TimeoutError) as exc:
            error = str(exc)
            failure_code = getattr(exc, "code", "decision_failed")
            invalid = True
            warnings.append(f"{day} {error}")
            emit("skipped", error)
        prior_assets = decisions[-1].assets if decisions else ()
        decisions.append(Decision(close=close, assets=assets,
            added=tuple(a for a in assets if a not in prior_assets),
            removed=tuple(a for a in prior_assets if a not in assets),
            feature_cutoff=features.index[-1].date() if len(features) else None,
            start=returns.index.min().date() if len(returns) else None,
            end=returns.index[-1].date() if len(returns) else None, observations=len(returns.dropna()), input_hash=input_hash,
            state=state, fit_id=fit.identifier if fit else None, filtered=filtered, predicted=predicted, executable_prediction=executable,
            target=target, failure=error, failure_code=failure_code))
    emit("complete")
    scheduled = len(marks)-1
    available = sum(m.eligible_for_inference for m in marks)
    coverage = available/scheduled if scheduled else None
    if coverage is None or coverage < plan.search.selection_min_completeness:
        warnings.append("inconclusive coverage")
    return Result(experiment=uuid4(), config=config, provenance=provenance, configuration_hash=config_hash,
                  revision=revision, started=started, completed=datetime.now(timezone.utc),
                  seconds=perf_counter()-clock, decisions=decisions, executions=executions, marks=marks,
                  fits=fits, events=events, scheduled=scheduled, available=available,
                  coverage=coverage, warnings=warnings)
