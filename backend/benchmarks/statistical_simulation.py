"""Synthetic development diagnostics only, independent of ETF data."""
from time import perf_counter
import json

import numpy as np
from scipy.stats import binomtest

from app.research.inference import bootstrap


def sample(rng,name,n):
    a,b = rng.standard_normal((2,n))
    x = np.column_stack([a,.7*a+np.sqrt(.51)*b])*.01
    if name=="same":
        x[:,1] = x[:,0]
    if name=="heavy":
        x = rng.standard_t(6,size=x.shape)*.01
    if name=="ar":
        for i in range(1,n):
            x[i] += .5*x[i-1]
    if name=="scale":
        x[:,0] *= 3
    if name=="missing":
        x[::40,0] = np.nan
    if name=="flat":
        x = x*1e-9+1e-8
    if name=="extreme":
        x[0] = [-.95,2.]
    effect = {"positive":.5,"negative":-.5}.get(name,0.)
    x[:,0] += effect*.01/np.sqrt(252)
    return x,effect


if __name__=="__main__":
    start = perf_counter()
    rng = np.random.default_rng(20260402)
    streams = np.random.SeedSequence(20260401).spawn(1000)
    for name in ("same","null","positive","negative","ar","heavy","scale","missing","flat","extreme"):
        trials = 100 if name in ("null","positive","negative") else 10
        runs = []
        for i in range(trials):
            x,effect = sample(rng,name,800)
            seed = int(streams.pop().generate_state(1)[0])
            for block in ((10,21,42) if name=="ar" else (21,)):
                runs.append(bootstrap(x,block,True,756,draws=199,seed=seed))
        for block in sorted({r.block for r in runs}):
            group = [r for r in runs if r.block==block and r.p is not None]
            hits = sum(r.p<=.05 for r in group)
            print(json.dumps(dict(case=name,block=block,n=len(group),rejections=hits,
                mc95=list(binomtest(hits,len(group)).proportion_ci(method="wilson")),
                covered=sum(r.interval[0]<=effect<=r.interval[1] for r in group) if name!="extreme" else None,
                invalid=sum(r.attempted-r.valid for r in group))),flush=True)
    print(perf_counter()-start)
