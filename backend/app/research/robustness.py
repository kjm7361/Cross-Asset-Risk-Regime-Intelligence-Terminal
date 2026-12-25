"""Validation-only development matrix. No access to quarantine or selection by returns."""
import json
import subprocess
from time import perf_counter
from uuid import uuid4
import numpy as np
from pydantic import JsonValue

from .robust_paths import verified, checkpoint, comparator, DIR, PIN, ENGINE, ROOT
from .selection import generate, choose, screen, LABEL, PAIRS
from .schemas import Frozen
from .forecast_scores import normalization, covariance_loss, research_returns
from .performance import scenario, series
from .inference import bootstrap
from .stability import diagnostics, support
from .walkforward import digest


class Report(Frozen):
    label: str = LABEL
    manifest: dict[str,JsonValue]
    matrix: list[dict[str,JsonValue]]
    stability: dict[str,JsonValue]
    support: dict[str,JsonValue]
    costs: dict[str,JsonValue]
    seconds: dict[str,float]


def score(path,e,returns,mean,scale):
    calendar = list(returns.index.date)
    orders = [{o.signal:o for o in p.executions} for p in (path,e)]
    loss,variance = {},{}
    for d,b in zip(path.decisions[:-1],e.decisions[:-1],strict=True):
        day = d.close.date()
        if d.close!=b.close or d.assets!=b.assets or tuple(returns)!=d.assets:
            raise ValueError("unmatched decision")
        j = np.searchsorted(calendar,day,side="right")
        key = str(calendar[j+1])
        loss[key] = variance[key] = None
        if any(day not in m or m[day].actual!=calendar[j] or m[day].first_outcome!=calendar[j+1] for m in orders):
            continue
        z = returns.iloc[j+1].to_numpy()-mean
        if d.target and d.target.forecast and b.target and np.isfinite(z).all():
            w = np.array([b.target.weights[a] for a in d.assets])
            loss[key],variance[key] = covariance_loss(d.target.forecast,z,scale,w)
    return loss,variance


def average(values):
    valid = [v for v in values if v is not None]
    return float(np.mean(valid)) if valid else None


def summarize(path):
    s = scenario(path,10)
    return dict(net=s.net.model_dump(),gross=s.gross.model_dump(),fees=s.paid,turnover=s.turnover,
                fallback=s.fallback_rate,violations=s.constraint_violations,failed=s.failed,
                fills=s.fills,cancelled=s.cancelled,nonconverged=sum(not f.converged for f in path.fits),
                experiment=str(path.experiment),configuration=path.configuration_hash,revision=path.revision)


def band(x,daily,check):
    return [bootstrap(x,b,daily,756 if daily else 36,check=check).model_dump(mode="json",exclude={"bins","counts"})
            for b in ((21,10,42) if daily else (3,2,6))]


def contrast(name,base,alt,l,r,check,bps=10):
    x,y = series(base,0 if name=="A7" else 10),series(alt,bps)
    if list(x)!=list(y) or list(l)!=list(r):
        raise ValueError("unmatched calendar")
    a = scenario(base,0 if name=="A7" else 10)
    b = scenario(alt,bps)
    daily = band([(y[d],x[d]) for d in list(x)[1:]],True,check)
    forecasts = band([(l[d],r[d]) for d in l],False,check) if l else []
    return dict(name=name,baseline=str(base.experiment),alternative=str(alt.experiment),bps=bps,
                sharpe=daily,forecast=forecasts,volatility=b.net.volatility-a.net.volatility,
                drawdown=b.net.drawdown-a.net.drawdown,turnover=b.turnover-a.turnover,fallback=b.fallback_rate)


def costs(base):
    ranks = {}
    results = {}
    for code,path in base.items():
        results[code] = [dict(bps=s.policy.bps,gross=s.gross.cumulative,net=s.net.cumulative,
            gross_sharpe=s.gross.sharpe,net_sharpe=s.net.sharpe,paid=s.paid,drag=s.drag,
            gap=s.terminal_difference,turnover=s.turnover) for s in path.scenarios]
    for i,s in enumerate(base["E"].scenarios):
        order = sorted((k for k in base if k!="EB"),key=lambda k:-results[k][i]["net_sharpe"])
        ranks[str(s.policy.bps)] = dict(order=order,changed=sum(a!=b for a,b in zip(
            ranks["0"]["order"],order)) if i else 0)
    return dict(paths=results,ranks=ranks)


def evaluate(check=lambda:None,progress=lambda s:None):
    start = perf_counter()
    reader,base,prior = verified(check)
    plan = reader.plan
    auth = dict(split_id=plan.split.id,configuration_hash=reader.manifest.plan_sha256,purpose="validation robustness")
    training = reader.decision(as_of=plan.split.training.end,**auth)
    mean,scale = normalization(training.simple_returns)
    returns = research_returns(reader.validation_marks(through=plan.split.validation.end,**auth)[list(plan.universe.primary)])
    t = perf_counter()
    configs,skips = generate(plan)
    timing = dict(generation=perf_counter()-t,scoring=0.,inference=0.)
    rows,stability,matrix = [],{},[]
    losses = {}
    for code in ("C","D","E","R1","R2","R3","R4"):
        p = base[code]
        losses[code],var = score(p,base["E"],returns,mean,scale)
        stability[code] = dict(history=diagnostics(p),performance=summarize(p),loss=losses[code],variance=var)
    for i,c in enumerate(configs):
        progress(f"configuration {i+1}/{len(configs)}")
        check()
        row = dict(index=i,**c.model_dump(mode="json"),family=c.eligible_family,
                   schedule=c.config.model.rebalance,states=c.config.model.states)
        rows.append(row)
        try:
            path,meta = checkpoint(c.code,c.config,reader,base,check)
            e,_ = checkpoint("E",comparator(c),reader,base,check)
        except (ValueError,ArithmeticError,RuntimeError) as exc:
            row.update(reasons=["failed"],error=str(exc))
            continue
        t = perf_counter()
        l,v = score(path,e,returns,mean,scale)
        le,ve = score(e,e,returns,mean,scale)
        common = {d:x if le[d] is not None else None for d,x in l.items()}
        a,b = scenario(path,10),scenario(e,10)
        x,y = series(path,10),series(e,10)
        if list(x)!=list(y):
            raise ValueError("calendar mismatch")
        row.update(**summarize(path),loss=common,variance=v,matched_e=summarize(e),
            e_config=e.config.model_dump(mode="json"),e_loss=le,e_variance=ve,profile=meta,
            average_loss=average(common.values()),forecast_coverage=sum(x is not None for x in common.values())/len(l),
            coverage=sum(x[d] is not None and y[d] is not None for d in x)/(len(x)-1),
            feasible=all(s.fills==s.scheduled_signals and not s.constraint_violations for s in (a,b)),
            excess=(a.average_turnover or 0)-(b.average_turnover or 0))
        row["reasons"] = screen(row,plan.search)
        stability[c.key] = diagnostics(path)
        timing["scoring"] += perf_counter()-t
        if c.axis in ("states","turnover_penalty"):
            t = perf_counter()
            matrix.append(contrast("A8" if c.axis=="states" else "A6",base["R3"],path,losses["R3"],l,check))
            timing["inference"] += perf_counter()-t
    groups = {s:choose([r for r in rows if r["schedule"]==s],plan.search) for s in plan.search.rebalance}
    progress("matched contrasts")
    t = perf_counter()
    for name,(a,b) in list(PAIRS.items())[:5]:
        matrix.append(contrast(name,base[a],base[b],losses[a],losses[b],check))
    for s in base["R3"].scenarios[1:]:
        matrix.append(contrast("A7",base["R3"],base["R3"],{}, {},check,s.policy.bps))
    timing["inference"] += perf_counter()-t
    h5 = next(m for m in matrix if m["name"]=="A3")["forecast"][0]
    if h5["effect"]!=prior.hypotheses["H5"].primary.effect:
        raise ValueError("H5 regression")
    progress("state support")
    t = perf_counter()
    daily = support(reader,base["R3"],prior,auth,check)
    timing.update(support=perf_counter()-t,total=perf_counter()-start)
    manifest = dict(label=LABEL,experiment=str(uuid4()),baseline=str(prior.experiment),prior_sha=PIN,
        revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),engine=ENGINE,
        protocol=plan.revision,plan=reader.manifest.plan_sha256,dataset=reader.manifest.source_sha256,
        snapshot=reader.manifest.snapshot_id,validation=plan.split.validation.model_dump(mode="json"),
        execution=plan.execution.model_dump(mode="json"),bootstrap=plan.bootstrap_seed,
        search=plan.search.model_dump(mode="json"),candidates=rows,skips=skips,groups=groups,
        selected=None,status="cross-schedule rule unresolved" if any(g["selected"] for g in groups.values())
        else "no viable R3",independently_reviewed=False)
    return Report(manifest=manifest,matrix=matrix,stability=stability,support=daily,costs=costs(base),seconds=timing)


if __name__=="__main__":
    import resource,sys
    report = evaluate(progress=lambda s:print(s,flush=True))
    key = report.manifest["experiment"]
    payload = report.model_dump_json()
    assert Report.model_validate_json(payload)==report
    with (DIR/f"{key}.json").open("x") as out:
        out.write(payload)
    with (DIR/f"{key}-review.json").open("x") as out:
        json.dump(report.manifest,out,allow_nan=False)
    print(key,len(payload),report.seconds,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1048576 if sys.platform=="darwin" else 1024))
