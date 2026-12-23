"""Paired, calendar-preserving inference. No market data or model access."""
from collections import Counter
from datetime import date
from typing import Literal

import numpy as np
from pydantic import FiniteFloat

from .schemas import Frozen


class Observation(Frozen):
    day: date
    signal: date
    fill: date | None
    left: FiniteFloat | None
    right: FiniteFloat | None
    reason: str | None = None
    fallback: str | None = None
    bps: int | None = None
    # Model-specific fields, e.g. conditional exceptions and FZ0 scores
    diagnostics: dict[str, FiniteFloat | None] = {}


class Bootstrap(Frozen):
    status: Literal["AVAILABLE","INCONCLUSIVE"]
    reason: str | None = None
    block: int
    seed: int
    scheduled: int
    paired: int
    coverage: FiniteFloat
    attempted: int = 0
    valid: int = 0
    invalid: dict[str,int] = {}
    effect: FiniteFloat | None = None
    mean: FiniteFloat | None = None
    bias: FiniteFloat | None = None
    se: FiniteFloat | None = None
    lower: FiniteFloat | None = None
    interval: tuple[FiniteFloat,FiniteFloat] | None = None
    p: FiniteFloat | None = None
    bins: list[FiniteFloat] = []
    counts: list[int] = []


def circular(starts, block, n):
    return ((starts[...,None]+np.arange(block)) % n).reshape(len(starts),-1)[:,:n]


def statistic(x, sharpe):
    """Batch × scheduled dates × two legs. Mask first, never compact the calendar."""
    mask = np.isfinite(x).all(axis=2)
    n = mask.sum(axis=1)
    values = np.where(mask[...,None],x,0.)
    with np.errstate(invalid="ignore",divide="ignore",over="ignore"):
        mean = values.sum(axis=1)/n[:,None]
        if sharpe:
            dev = np.where(mask[...,None],values-mean[:,None,:],0.)
            sd = np.sqrt((dev*dev).sum(axis=1)/(n[:,None]-1))
            flat = (np.where(mask[...,None],values,-np.inf).max(axis=1)
                    == np.where(mask[...,None],values,np.inf).min(axis=1))
            mean = np.sqrt(252)*mean/np.where(flat,np.nan,sd)
        return mean[:,0]-mean[:,1]


def summarize(observed, draws):
    q = np.quantile(draws,[.025,.95,.975],method="linear")
    counts,bins = np.histogram(draws,bins=50)
    return dict(mean=draws.mean(),bias=draws.mean()-observed,se=draws.std(ddof=1),
                lower=2*observed-q[1],interval=(2*observed-q[2],2*observed-q[0]),
                p=(1+np.count_nonzero(draws-observed >= observed))/(len(draws)+1),
                counts=counts.tolist(),bins=bins.tolist())


def bootstrap(x, block, sharpe, minimum, *, seed=20260401, draws=9999, batch=128, check=lambda:None):
    x = np.asarray(x,float).reshape(-1,2)
    n = len(x)
    paired = int(np.isfinite(x).all(axis=1).sum())
    info = dict(scheduled=n,paired=paired,coverage=paired/n if n else 0,block=block,seed=seed)
    if paired < minimum or info["coverage"] < .95:
        return Bootstrap(**info,status="INCONCLUSIVE",reason="insufficient pairs or coverage")
    observed = statistic(x[None],sharpe)[0]
    if not np.isfinite(observed):
        return Bootstrap(**info,status="INCONCLUSIVE",reason="undefined observed statistic")
    rng = np.random.default_rng(seed)
    estimates = np.empty(draws)
    for i in range(0,draws,batch):
        check()
        starts = rng.integers(n,size=(min(batch,draws-i),(n+block-1)//block))
        estimates[i:i+batch] = statistic(x[circular(starts,block,n)],sharpe)
    valid = estimates[np.isfinite(estimates)]
    info.update(effect=observed,attempted=draws,valid=len(valid),
                invalid={"undefined variance or insufficient finite rows":draws-len(valid)})
    if len(valid)<max(2,.95*draws):
        return Bootstrap(**info,status="INCONCLUSIVE",reason="insufficient valid replications")
    return Bootstrap(**info,status="AVAILABLE",**summarize(observed,valid))


def holm(p):
    if set(p) != {"H2","H3","H4","H5"}:
        raise ValueError("secondary family must remain fixed")
    values = {k:1. if v is None else v for k,v in p.items()}
    running = 0.
    adjusted = dict.fromkeys(p)
    for i,k in enumerate(sorted(values,key=values.get)):
        if not 0 <= values[k] <= 1:
            raise ValueError("invalid p-value")
        running = min(1.,max(running,(4-i)*values[k]))
        if p[k] is not None:
            adjusted[k] = running
    return adjusted


class Contrast(Frozen):
    primary: Bootstrap
    sensitivity: list[Bootstrap]
    adjusted: FiniteFloat | None = None
    left_valid: int
    right_valid: int
    exclusions: dict[str,int]
    rows: list[Observation]


def compare(code, rows, check=lambda:None):
    if any(a.day>=b.day for a,b in zip(rows,rows[1:])):
        raise ValueError("outcomes must be distinct and chronological")
    forecast = code in ("H2","H5")
    blocks = (3,2,6) if forecast else (21,10,42)
    x = [(r.left,r.right) if not r.reason else (None,None) for r in rows]
    main,*extra = [bootstrap(x,b,code in ("H1","H4"),36 if forecast else 756,check=check)
                   for b in blocks]
    return Contrast(primary=main,sensitivity=extra,rows=rows,
                    left_valid=sum(r.left is not None for r in rows),
                    right_valid=sum(r.right is not None for r in rows),
                    exclusions=Counter(r.reason or "missing leg" for r in rows
                                       if r.reason or r.left is None or r.right is None))
