"""Forward-only regime strategies using the registered validation clock."""
from time import perf_counter
from typing import Literal

import numpy as np
import pandas as pd

from ..regime_risk.model import LABELS
from ..regime_risk.statistics import fit_estimate, mixture_estimate
from ..regime_risk.transitions import transition_matrix
from ..risk.covariance import decompose, estimate_covariance, validate_covariance
from .benchmarks import Benchmark, Definition, solve
from .walkforward import ConditionalRecord, StateRecord, Target, validate

RegimeCode = Literal["R1","R2","R3","R4","R5","R6"]
REGIMES = {
    code: Definition(code=code, name=name, estimator=method, formula=objective,
        history="training-only Gaussian HMM, aligned forward filter and complete daily return vectors",
        parameters=("states","hmm_sessions","covariance_sessions","minimum_state_ess",
                    "minimum_regime_confidence","refit","rebalance","max_weight"),
        fallback="same-date E, then feasible drift or missing opportunity",
        comparison=role)
    for code,name,method,objective,role in (
        ("R1","Hard state","hard sample","min conditional variance","H5"),
        ("R2","Probability weighted","weighted","min conditional variance","H5"),
        ("R3","Predictive mixture","occupation mixture","min mixture variance","H1 candidate, H2–H4"),
        ("R4","Conditional shrinkage","shrunk occupation mixture","min mixture variance","exploratory"),
        ("R5","Regime risk parity","occupation mixture","min squared risk share errors","exploratory"),
        ("R6","Regime minimum CVaR","occupation scenarios","min weighted daily 95% CVaR","exploratory"),
    )
}


def probabilities(values):
    p = np.asarray(values, dtype=float)
    if not np.isfinite(p).all() or (p < 0).any() or not np.allclose(p.sum(axis=-1),1,atol=1e-9,rtol=0):
        raise ValueError("invalid probability mass")
    return p


def occupation(current, transition, intervals):
    if intervals < 1:
        raise ValueError("no scheduled holding interval")
    matrix = transition_matrix(transition)
    p = probabilities(current) @ matrix
    path = []
    for _ in range(intervals):
        p = p @ matrix
        path.append(p)
    return path[0], np.mean(path,axis=0)


def state_estimates(frame, posterior, code, minimum, blend=None):
    posterior = probabilities(posterior)
    labels = LABELS[posterior.shape[1]]
    estimates = []
    for k, label in enumerate(labels):
        weights = (posterior.argmax(axis=1)==k).astype(float) if code=="R1" else posterior[:,k]
        state = fit_estimate(frame, weights, k, label, minimum,
                             .15 if code=="R4" and blend is None else 0.)
        if blend is not None and state.covariance is not None:
            state.covariance,state.details = validate_covariance(
                .85*state.covariance + .15*blend, state.details)
        estimates.append(state)
    return estimates


def record(state):
    return StateRecord(rank=state.state,label=state.label,count=state.count,ess=state.ess,
        weights=state.weights.tolist(), warning=state.warning,
        mean=None if state.mean is None else state.mean.tolist(),
        covariance=None if state.covariance is None else state.covariance.values.tolist(),
        condition=None if state.details is None else state.details["condition_number"])


class RegimeStrategy(Benchmark):
    def __init__(self, code: RegimeCode):
        self.definition = REGIMES[code]
        self.identifier = code
        self.times = dict(moments=0.,mixture=0.,optimization=0.)

    def decide(self, context):
        audit = ConditionalRecord(intervals=context.intervals)
        try:
            if context.model_error or context.fit is None or not context.fit.converged:
                raise ValueError(context.model_error or "no converged fit")
            if context.fit.end >= context.returns.index[0].date():
                raise ValueError("fit overlaps conditional observations")
            if not context.filtered.index.equals(context.returns.index):
                raise ValueError("misaligned filtered history")
            current = probabilities(context.filtered.iloc[-1].to_numpy())
            if context.config.max_turnover is not None and context.previous_target:
                turnover = sum(abs(context.previous_target.get(a,0)-context.state.weights.get(a,0))
                               for a in set(context.previous_target) | set(context.state.weights))/2
                if current.max() < context.config.model.minimum_regime_confidence and turnover > context.config.max_turnover:
                    raise ValueError("confidence floor and infeasible previous turnover")
            if current.max() < context.config.model.minimum_regime_confidence:
                if context.previous_target and tuple(context.previous_target)==context.assets:
                    audit.reason = "confidence floor"
                    retained = Target(weights=context.previous_target, fallback="previous_target",
                                      warnings=("confidence floor",), conditional=audit)
                    validate(retained,context.assets,context.config.max_weight)
                    return retained
                raise ValueError("confidence floor")
            return self.allocate(context,current,audit)
        except (ValueError,RuntimeError,np.linalg.LinAlgError,FloatingPointError) as exc:
            reason = str(exc)
            audit.reason = reason
            try:
                fallback_context = context
                if context.config.model.turnover_penalty:
                    from dataclasses import replace
                    model = context.config.model.model_copy(update={"turnover_penalty":0.})
                    fallback_context = replace(context,config=context.config.model_copy(update={"model":model}))
                alternative = Benchmark("E").decide(fallback_context)
                return alternative.model_copy(update={"fallback":"E","conditional":audit,
                    "warnings":(reason,*alternative.warnings)})
            except (ValueError,RuntimeError,np.linalg.LinAlgError) as failure:
                held = context.state.weights
                if tuple(held) == context.assets:
                    drift = Target(weights=held, fallback="hold_drift", conditional=audit,
                                   warnings=(reason, f"E unavailable: {failure}"))
                    validate(drift, context.assets, context.config.max_weight)
                    return drift
                raise ValueError(f"{reason}; E unavailable: {failure}") from failure

    def allocate(self, context, current, audit):
        code = self.identifier
        clean = context.returns.dropna()
        if tuple(clean.columns)!=context.assets or len(clean)<20:
            raise ValueError("insufficient aligned observations")
        params = context.fit.parameters
        order = params["order"]
        matrix = transition_matrix(np.asarray(params["transmat_"])[np.ix_(order,order)])
        first, occupation_weights = occupation(current,matrix,context.intervals)
        if not np.allclose(first,context.executable_prediction,atol=1e-10,rtol=0):
            raise ValueError("inconsistent executable horizon")
        selected = int(current.argmax())
        single = code in ("R1","R2")
        weights = np.eye(len(current))[selected] if single else occupation_weights
        start = perf_counter()
        blend = None
        if code=="R4" and context.config.exploratory_lw:
            blend = estimate_covariance(clean,"ledoit_wolf",len(clean),60)[0]
        states = state_estimates(clean,context.filtered.loc[clean.index].to_numpy(),code,
                                 context.config.model.minimum_state_ess,blend)
        self.times["moments"] += perf_counter()-start
        audit.dates = tuple(clean.index.date)
        audit.probability_history = context.filtered.loc[clean.index].values.tolist()
        audit.states = tuple(map(record,states))
        audit.selected = selected if single else None
        audit.transition = matrix.tolist()
        audit.occupation = occupation_weights.tolist()
        audit.first = first.tolist()
        audit.shrinkage = ("exploratory_lw_0.15" if blend is not None else "diagonal_0.15") if code=="R4" else "none"
        for state,p in zip(states,weights):
            if p>0 and state.warning:
                raise ValueError(state.warning)
        start = perf_counter()
        estimate = mixture_estimate(states,weights,clean)
        daily = estimate if single else mixture_estimate(states,first,clean)
        if daily.warning or estimate.warning:
            raise ValueError(daily.warning or estimate.warning)
        within = sum(p*s.covariance.values for p,s in zip(weights,states) if p>0)
        audit.mean = estimate.mean.tolist()
        audit.within = within.tolist()
        audit.between = (estimate.covariance.values-within).tolist()
        audit.covariance = estimate.covariance.values.tolist()
        scenarios = probabilities(estimate.weights) if code=="R6" else None
        if scenarios is not None:
            audit.scenarios = scenarios.tolist()
        self.times["mixture"] += perf_counter()-start
        start = perf_counter()
        solution = solve(context,clean,estimate.covariance,estimate.details,code=="R5",scenarios)
        self.times["optimization"] += perf_counter()-start
        diag = solution["diagnostics"]
        risk = decompose(estimate.covariance,pd.Series(solution["weights"]),1)
        audit.variance = risk["annualized_volatility"]**2
        audit.solver = diag["solver"]
        audit.status = diag["status"]
        audit.solver_message = diag["message"]
        audit.iterations = diag["iterations"]
        if code=="R5":
            audit.contributions = risk["assets"]
            audit.max_budget_error = diag["max_risk_budget_error"]
        if code=="R6":
            audit.threshold = solution["historical_var"]
        target = Target(weights=solution["weights"],conditional=audit,
            forecast=daily.covariance.values.tolist(),
            objective=diag["objective"] if code in ("R5","R6") else audit.variance,
            warnings=diag["warnings"]+estimate.details["warnings"],
            diagnostics={"max_constraint_violation":diag["max_constraint_violation"]})
        validate(target,context.assets,context.config.max_weight)
        return target
