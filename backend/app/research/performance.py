"""Financial diagnostics on the Phase 6 gross and settlement ledgers."""
from datetime import date
from pydantic import FiniteFloat
from .schemas import Frozen

import numpy as np
import pandas as pd

from ..risk.tail import empirical_tail
from .costs import metrics
from .inference import Observation


class ChartRow(Frozen):
    day: date
    net: FiniteFloat | None
    gross: FiniteFloat | None
    relative: FiniteFloat | None
    volatility: FiniteFloat | None
    sharpe: FiniteFloat | None
    drawdown: FiniteFloat | None
    concentration: FiniteFloat | None
    turnover: FiniteFloat | None
    high: bool


class Performance(Frozen):
    net: dict[str,FiniteFloat | None]
    gross: dict[str,FiniteFloat | None]
    drawdown: dict[str,date | FiniteFloat | bool | None]
    relative: FiniteFloat | None
    high_sessions: int
    high_mean_loss: FiniteFloat | None
    high_worst_drawdown: FiniteFloat | None
    turnover: FiniteFloat
    average: FiniteFloat | None
    movement: FiniteFloat
    paid: FiniteFloat
    drag: FiniteFloat
    failures: int
    cancelled: int
    violations: int
    failure_rate: FiniteFloat | None
    fallback: FiniteFloat | None
    missing: FiniteFloat
    concentration: FiniteFloat | None
    unavailable: dict[str,str]
    history: list[ChartRow]


def scenario(path, bps):
    return next(s for s in path.scenarios if s.policy.bps==bps)


def series(path,bps):
    s = scenario(path,bps)
    values = {}
    for m,b in zip(path.marks,s.balances,strict=True):
        if m.day!=b.day or m.day in values:
            raise ValueError("misaligned settlement dates")
        values[m.day] = b.net_return if m.eligible_for_inference and m.gap_return is None else None
    return values


def align(left,right,bps):
    x,y = series(left,bps),series(right,bps)
    if list(x)!=list(y):
        raise ValueError("different trading calendars")
    rows = []
    orders = {o.actual:o for o in left.executions if o.actual}
    fallback = {d.close.date():d.target.fallback if d.target else d.failure for d in left.decisions}
    active = None
    for i,day in enumerate(x):
        if i:
            reason = None
            if x[day] is None or y[day] is None:
                marks = left.marks[i],right.marks[i]
                reason = ("missing mark" if any(m.missing for m in marks) else
                          "gap" if any(m.gap_return is not None for m in marks) else "ineligible")
            signal = active.signal if active else left.decisions[0].close.date()
            rows.append(Observation(day=day,signal=signal,fill=active.actual if active else None,
                left=x[day],right=y[day],bps=bps,reason=reason,fallback=fallback.get(signal)))
        active = orders.get(day,active)
    return rows


def drawdown(nav,dates):
    a = np.asarray(nav,float)
    peak = np.fmax.accumulate(a)
    depth = a/peak-1
    trough = int(np.nanargmin(depth))
    start = int(np.flatnonzero(a[:trough+1]==peak[trough])[-1])
    recovered = np.flatnonzero(a[trough:]>=peak[trough])
    end = trough+int(recovered[0]) if len(recovered) else None
    return dict(depth=depth[trough],peak=dates[start],trough=dates[trough],
                recovery=dates[end] if end is not None else None,censored=end is None,
                decline_sessions=trough-start,recovery_sessions=end-trough if end is not None else None,
                underwater_sessions=(end if end is not None else len(a)-1)-start)


def ratios(r,active,cagr,depth):
    r = np.asarray(r,float)
    downside = np.sqrt(252*np.mean(np.minimum(r,0)**2)) if len(r) else None
    var,es = empirical_tail(-r,np.full(len(r),1/len(r)),.05) if len(r) else (None,None)
    return dict(downside=downside,sortino=252*r.mean()/downside if downside else None,
                calmar=cagr/abs(depth) if depth and cagr is not None else None,
                information=np.sqrt(252)*np.mean(active)/np.std(active,ddof=1)
                if len(active)>1 and np.ptp(active)>0 else None,var=var,es=es)


def performance(path,benchmark,high):
    s,e = scenario(path,10),scenario(benchmark,10)
    x,y = series(path,10),series(benchmark,10)
    if list(x)!=list(y):
        raise ValueError("different trading calendars")
    days = list(x)
    a = pd.Series(x,dtype=float)
    valid = a.dropna().to_numpy()
    active = (a-pd.Series(y,dtype=float)).dropna().to_numpy()
    nav = pd.Series([b.nav for b in s.balances],index=days,dtype=float)
    base = pd.Series([b.nav for b in e.balances],index=days,dtype=float)
    metric = metrics(s.initial,[b.nav for b in s.balances],
                     valid.tolist()).model_dump()
    if len(valid) and np.ptp(valid)==0:
        metric.update(sharpe=None,volatility=0. if len(valid)>1 else None)
    dd = drawdown([s.initial,*nav],[None,*days])
    metric.update(ratios(valid,active,metric["cagr"],dd["depth"]))
    rolling = a.rolling(63)
    vol = rolling.std()*np.sqrt(252)
    concentration = [sum(v*v for v in m.state.weights.values()) if m.state else None for m in path.marks]
    frame = pd.DataFrame(dict(net=nav,gross=[m.state.nav if m.state else None for m in path.marks],
        relative=nav/base-1,volatility=vol,sharpe=rolling.mean()*252/vol.where(vol>0),
        drawdown=nav/nav.rolling(63).max()-1,concentration=concentration,
        turnover=pd.Series([b.turnover for b in s.balances],index=days).rolling(63).sum(),
        high=high.reindex(days).values),index=days)
    flagged = frame.high.fillna(False).astype(bool)
    depths = nav/nav.cummax().clip(lower=s.initial)-1
    stress = a[flagged].dropna()
    return Performance(net=metric,gross=s.gross.model_dump(),drawdown=dd,
        relative=metric["nav"]/e.net.nav-1 if metric["nav"] and e.net.nav else None,
        high_sessions=len(stress),high_mean_loss=-stress.mean() if len(stress) else None,
        high_worst_drawdown=depths[stress.index].min() if len(stress) else None,
        turnover=s.turnover,average=s.average_turnover,movement=2*s.turnover,paid=s.paid,drag=s.drag,
        failures=s.failed,cancelled=s.cancelled,violations=s.constraint_violations,
        failure_rate=(s.failed+s.cancelled)/s.scheduled_signals if s.scheduled_signals else None,
        fallback=s.fallback_rate,missing=1-len(valid)/(len(days)-1),
        concentration=frame.concentration.mean(),unavailable={k:"insufficient sample, missing endpoint or zero denominator"
        for k,v in metric.items() if v is None},history=frame.rename_axis("day").reset_index().astype(object)
        .where(lambda f:f.notna(),None).to_dict("records"))
