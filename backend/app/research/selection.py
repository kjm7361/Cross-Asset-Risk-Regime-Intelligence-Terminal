"""Ordered, validation-only design. Selection never reads performance statistics."""
from typing import Literal
from pydantic import JsonValue
from math import fsum

from .schemas import Frozen
from .walkforward import Config, digest

AXES = ("states","hmm_sessions","covariance_sessions","refit","rebalance","shrinkage",
        "state_ess","confidence","turnover_penalty","max_weight","estimation_window")
PAIRS = {"A1":("C","D"),"A2":("D","R1"),"A3":("R1","R2"),"A4":("R3","R4"),
         "A5":("R2","R3"),"A6":("R3","turnover_penalty"),"A7":("gross","net"),"A8":("R3","states")}
LABEL = "VALIDATION-ONLY · EXPLORATORY MODEL DEVELOPMENT · SUBJECT TO MODEL-SELECTION BIAS · NOT CONFIRMATORY EVIDENCE"


class Candidate(Frozen):
    axis: str
    original: JsonValue
    value: JsonValue
    code: Literal["R3","R4"]
    config: Config
    key: str
    eligible_family: bool


def generate(plan):
    base = Config(hmm=True)
    configs,skips = [],[]
    def add(axis,old,value,config,code="R3"):
        key = digest([code,config.model_dump(mode="json")])
        if any(c.key==key for c in configs) or len(configs)>=plan.search.candidate_limit:
            skips.append(dict(axis=axis,value=value,reason="duplicate" if any(c.key==key for c in configs) else "budget"))
            return
        configs.append(Candidate(axis=axis,original=old,value=value,code=code,key=key,config=config,
                                 eligible_family=code=="R3" and not config.model.turnover_penalty))
    add("default",None,None,base)
    for axis in AXES:
        values = ("expanding",) if axis=="estimation_window" else getattr(plan.search,axis)
        for value in values:
            data = base.model_dump()
            if axis=="shrinkage":
                data["exploratory_lw"] = value=="ledoit_wolf"
                add(axis,"none",value,Config(**data),"R3" if value=="none" else "R4")
                continue
            field = {"state_ess":"minimum_state_ess","confidence":"minimum_regime_confidence"}.get(axis,axis)
            obj = data if axis=="max_weight" else data["model"]
            old = obj[field]
            obj[field] = value
            add(axis,old,value,Config(**data))
    return configs,skips


def screen(row,search):
    reasons = []
    if not row["family"]:
        reasons.append("exploratory")
    if min(row["coverage"],row["forecast_coverage"])<search.selection_min_completeness:
        reasons.append("coverage")
    if not row["feasible"]:
        reasons.append("infeasible")
    if row["fallback"]>search.fallback_limit:
        reasons.append("fallback")
    if row["excess"]>search.turnover_excess_limit+1e-12:
        reasons.append("turnover")
    return reasons


def choose(rows,search):
    pool = [r for r in rows if not r["reasons"]]
    if not pool:
        return dict(status="no viable R3",selected=None)
    calendar = list(pool[0]["loss"])
    if any(list(r["loss"])!=calendar for r in pool):
        raise ValueError("different opportunity schedules")
    common = [d for d in calendar if all(r["loss"][d] is not None for r in pool)]
    if not calendar or len(common)<len(calendar)*search.selection_min_completeness:
        return dict(status="inconclusive intersection",selected=None,dates=common)
    scores = {r["key"]:fsum(r["loss"][d] for d in common)/len(common) for r in pool}
    bound = min(scores.values())*(1+search.relative_loss_tie)
    tied = sorted((r for r in pool if scores[r["key"]]<=bound),
                  key=lambda r:(r["turnover"],r["states"],r["key"]))
    return dict(status="proposed within schedule",scores=scores,dates=common,bound=bound,
                tie_order=[r["key"] for r in tied],selected=tied[0]["key"])
