"""Conventional strategies for the registered validation protocol."""
from hashlib import sha256
from time import perf_counter
from typing import Literal

import numpy as np
import pandas as pd

from sklearn.covariance import ledoit_wolf_shrinkage

from ..portfolio.constraints import asset_class
from ..portfolio.optimizer import PortfolioOptimizer
from ..portfolio.schemas import OptimizationRequest
from ..risk.covariance import decompose, estimate_covariance
from .dataset import sessions
from .schemas import Frozen
from .walkforward import Calibration, Config, Context, EqualWeight, Result, Target, validate

Code = Literal["A","B","C","D","E","F","EB"]


class Definition(Frozen):
    code: Literal["A","B","C","D","E","F","EB","R1","R2","R3","R4","R5","R6"]
    name: str
    formula: str
    history: str
    estimator: str = "none"
    cap: float = .30
    universes: tuple[str, ...] = ("primary", "extended")
    schedule: str = "common monthly or quarterly"
    parameters: tuple[str, ...] = ()
    fallback: str = "record failure and retain holdings"
    comparison: str = "exploratory"
    constraints: str = "long only, fully invested"


REGISTRY = {item.code: item for item in (
    Definition(code="A", name="Equal weight", formula="1/N", history="eligibility"),
    Definition(code="B", name="Static allocation", formula="class budget / eligible members",
               history="eligibility and asset classes", parameters=("universe",)),
    Definition(code="C", name="Fixed minimum variance", formula="min w' S w",
               history="last 504 complete training returns", estimator="sample"),
    Definition(code="D", name="Rolling minimum variance", formula="min w' S w",
               history="trailing complete cases", estimator="sample", parameters=("covariance_sessions",)),
    Definition(code="E", name="Ledoit-Wolf minimum variance", formula="min w' LW w",
               history="trailing complete cases", estimator="ledoit_wolf",
               comparison="primary comparator and registered secondary contrasts", parameters=("covariance_sessions",)),
    Definition(code="F", name="Conventional risk parity", formula="min sum (PRC_i - 1/N)^2",
               history="trailing complete cases", estimator="ledoit_wolf", parameters=("covariance_sessions",)),
    Definition(code="EB", name="Equity-bond context", formula="60% SPY, 40% IEF",
               history="SPY and IEF eligibility", cap=1, schedule="monthly", comparison="context only"),
)}


class Infeasible(ValueError):
    code = "infeasible_allocation"


def validate_config(code: Code, config: Config, plan, *, ablation=False):
    model = config.model
    split = plan.split.validation
    if not split.start <= config.through <= split.end:
        raise ValueError("validation partition only")
    if pd.Timestamp(config.through) not in sessions(split.start, split.end):
        raise ValueError("end must be an XNYS session")
    regime = code.startswith("R")
    if config.exploratory_lw and code != "R4":
        raise ValueError("exploratory blend requires R4")
    if config.max_weight not in plan.search.max_weight:
        raise ValueError("unsupported cap")
    if regime and (model.states not in plan.search.states or model.hmm_sessions not in plan.search.hmm_sessions
                   or model.minimum_state_ess not in plan.search.state_ess
                   or model.minimum_regime_confidence not in plan.search.confidence):
        raise ValueError("unsupported regime configuration")
    if config.hmm != regime or model.expected_return != "zero" or (
            model.turnover_penalty and not (ablation and code=="R3" and
            model.turnover_penalty in plan.search.turnover_penalty)):
        raise ValueError("incorrect HMM mode, drift or penalty")
    if model.covariance_sessions not in plan.search.covariance_sessions:
        raise ValueError("unsupported calibration window")
    if code == "EB" and model.rebalance != "monthly":
        raise ValueError("EB requires monthly rebalancing")
    if plan.constraints.max_weight != .30 or plan.constraints.max_turnover is not None:
        raise ValueError("unsupported benchmark constraints")


def policy(assets, extended):
    budgets = {"Equities": .50, "Fixed income": .35, "Commodities": .10, "Real estate": .05}
    if extended:
        budgets.update(Equities=.45, Currency=.05)
    groups = [asset_class(a) for a in assets]
    missing = budgets.keys() - set(groups)
    if missing:
        raise Infeasible(f"unavailable policy classes: {sorted(missing)}")
    return {a: budgets[g]/groups.count(g) for a, g in zip(assets, groups)}


def solve(context, clean, matrix, details, parity, scenarios=None):
    assets = list(context.assets)
    if tuple(matrix.columns) != context.assets or not matrix.index.equals(matrix.columns):
        raise ValueError("covariance order mismatch")
    constraints = {"default_weight":{"maximum":context.config.max_weight}}
    penalty = context.config.model.turnover_penalty if context.state.shares else 0.
    if (context.config.max_turnover is not None or penalty) and context.state.shares:
        if set(context.state.weights)-set(assets):
            raise ValueError("turnover constraint requires compatible holdings")
        constraints.update(previous_weights={a:context.state.weights.get(a,0) for a in assets},
                           max_turnover=context.config.max_turnover if context.config.max_turnover is not None else 1.)
    method = "risk_parity" if parity else "minimum_variance"
    request = OptimizationRequest(assets=assets, method="minimum_cvar" if scenarios is not None else method,
        estimation_window=len(clean), expected_returns={"method":"zero"},
        constraints=constraints, covariance=details["estimator"])
    calibrated = (clean, matrix, details, np.zeros(len(assets)), scenarios)
    optimizer = PortfolioOptimizer(context.observations, context.snapshot, request, calibrated=calibrated, turnover_penalty=penalty)
    return optimizer.optimize(include_frontier=False)


class Benchmark:
    def __init__(self, code: Code):
        self.definition = REGISTRY[code]
        self.identifier = code
        self.frozen = None
        self.training_end = None
        self.times = dict(decision=0., covariance=0., optimization=0.)

    def settings(self):
        return self.definition.model_dump(mode="json")

    def decide(self, context: Context) -> Target:
        start = perf_counter()
        try:
            code = self.identifier
            assets = context.assets
            cap = 1 if code=="EB" else context.config.max_weight
            if len(assets)*cap < 1:
                raise Infeasible("infeasible allocation under asset cap")
            if code == "A":
                target = EqualWeight().decide(context)
            elif code == "B":
                target = Target(weights=policy(assets, context.config.universe == "extended"))
            elif code == "EB":
                if assets != ("SPY","IEF"):
                    raise ValueError("SPY and IEF required")
                target = Target(weights={"SPY":.6,"IEF":.4})
            elif code == "C":
                if context.close.date() == self.training_end:
                    self.frozen = self.estimate(context)
                if self.frozen is None or tuple(self.frozen.weights) != assets:
                    raise Infeasible("frozen training allocation unavailable for current universe")
                target = self.frozen
            else:
                target = self.estimate(context)
            try:
                validate(target, assets, cap)
            except ValueError as exc:
                raise Infeasible(str(exc)) from exc
            return target
        finally:
            self.times["decision"] += perf_counter()-start

    def estimate(self, context):
        started = perf_counter()
        clean = context.returns.dropna()
        if tuple(clean.columns) != context.assets or len(clean) < 20:
            raise ValueError("insufficient or misordered calibration inputs")
        method = self.definition.estimator
        matrix, details = estimate_covariance(clean, method, len(clean), 60)
        sample = clean.cov()
        intensity = ledoit_wolf_shrinkage(clean) if method == "ledoit_wolf" else None
        self.times["covariance"] += perf_counter()-started
        parity = self.identifier == "F"
        started = perf_counter()
        solution = solve(context, clean, matrix, details, parity)
        self.times["optimization"] += perf_counter()-started
        diag = solution["diagnostics"]
        weights = solution["weights"]
        risk = decompose(matrix, pd.Series(weights), 1)
        variance = risk["annualized_volatility"]**2
        budgets = {}
        contributions = {}
        concentration = None
        if parity:
            budgets = dict.fromkeys(weights, 1/len(weights))
            contributions = risk["assets"]
            concentration = sum(x["percent"]**2 for x in contributions.values())
        calibration = Calibration(estimator=method, start=clean.index[0].date(), end=clean.index[-1].date(),
            observations=len(clean), assets=context.assets, sample=sample.values.tolist(),
            input_hash=sha256(pd.util.hash_pandas_object(clean).values.tobytes()).hexdigest(),
            shrinkage=intensity, variance=variance, rank=details["rank"], solver=diag["solver"],
            status=diag["status"], message=diag["message"], iterations=diag["iterations"],
            budgets=budgets, contributions=contributions, concentration=concentration,
            max_budget_error=diag["max_risk_budget_error"])
        return Target(weights=weights, forecast=matrix.values.tolist(), calibration=calibration,
            objective=diag["objective"] if parity else variance,
            diagnostics={"max_constraint_violation":diag["max_constraint_violation"]},
            warnings=details["warnings"]+diag["warnings"])


def paired(results: list[Result]):
    if len(results) < 2:
        raise ValueError("two or more benchmark results required")
    from .conditional import REGIMES
    definitions = REGISTRY | REGIMES
    def signature(r):
        p = r.provenance
        code = p["strategy"]
        if code not in definitions or code == "EB" or p["settings"] != definitions[code].model_dump(mode="json"):
            raise ValueError("ineligible benchmark")
        return (r.config.model_dump(exclude={"hmm","exploratory_lw"}), p["snapshot"], p["plan_hash"], p["execution"],
                [(d.close,d.assets) for d in r.decisions], [m.day for m in r.marks])
    base = signature(results[0])
    if len({r.provenance["strategy"] for r in results}) != len(results):
        raise ValueError("duplicate strategy")
    for r in results:
        if r.provenance["strategy"] in ("D", "E", "F", *REGIMES):
            for decision in r.decisions:
                if decision.target and decision.end != decision.close.date():
                    raise ValueError("unmatched estimation cutoff")
    if any(signature(r) != base for r in results[1:]):
        raise ValueError("unmatched schedules, constraints or data")
    conditional_inputs = [r for r in results if r.provenance["strategy"] in ("D","E","F",*REGIMES)]
    if conditional_inputs:
        def inputs(r):
            return [(d.start,d.end,d.observations,d.input_hash) for d in r.decisions]
        reference = inputs(conditional_inputs[0])
        if any(inputs(r) != reference for r in conditional_inputs[1:]):
            raise ValueError("unmatched historical calibration inputs")
    executions = {}
    for result in results:
        for order in result.executions:
            dates = (order.requested, order.actual, order.first_outcome, order.status)
            if executions.setdefault(order.signal, dates) != dates:
                raise ValueError("unmatched execution opportunities")
    common = set.intersection(*[{m.day for m in r.marks if m.eligible_for_inference} for r in results])
    scheduled = len(results[0].marks)-1
    ratio = len(common)/scheduled if scheduled else 0
    return {"scheduled":scheduled, "paired":len(common), "coverage":ratio, "inconclusive":ratio < .95}
