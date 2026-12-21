"""Default validation replays only. Run with python -m benchmarks.regime_validation."""
import json
import resource
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np

from app.regimes import HMM_CACHE
from app.research import walkforward as wf
from app.research.benchmarks import Benchmark, paired
from app.research.conditional import REGIMES, RegimeStrategy
from benchmarks.conventional import summary


def measure(strategy, directory):
    times = {"fitting":0., "filtering":0.}
    def timed(fn, name):
        def wrapped(*args, **kwargs):
            start = perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                times[name] += perf_counter()-start
        return wrapped
    hits = HMM_CACHE.hits
    with patch.object(wf,"fit_gaussian_hmm",timed(wf.fit_gaussian_hmm,"fitting")), \
         patch.object(wf,"filtered_probabilities",timed(wf.filtered_probabilities,"filtering")):
        result = wf.run(wf.Config(hmm=strategy.identifier in REGIMES),strategy)
    path = result.save(directory)
    assert wf.Result.model_validate_json(path.read_bytes()) == result
    active = [d for d in result.decisions if d.close.date()<result.config.through]
    records = [d.target.conditional for d in active if d.target and d.target.conditional]
    ess = [s.ess for a in records for s in a.states]
    occupancy = [a.occupation for a in records if a.occupation]
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(2**20 if sys.platform=="darwin" else 1024)
    for d in result.decisions:
        if d.target:
            wf.validate(d.target,d.assets,result.config.max_weight)
    metrics = dict(summary(result),experiment=str(result.experiment),seconds=result.seconds,
        fits=len(result.fits),nonconverged=sum(not f.converged for f in result.fits),
        fallback=sum(bool(d.target and d.target.fallback) for d in active),
        fallback_all=sum(bool(d.target and d.target.fallback) for d in result.decisions),
        forecasts=sum(bool(d.target and d.target.forecast) for d in active),
        occupancy=np.mean(occupancy,axis=0).tolist() if occupancy else [],
        ess=np.percentile(ess,[0,50,100]).tolist() if ess else [],
        peak=peak,hits=HMM_CACHE.hits-hits,**times,**strategy.times)
    print(strategy.identifier,json.dumps(metrics),flush=True)
    return result


if __name__ == "__main__":
    directory = wf.ROOT/"data/research/results/phase5"
    results = {code:measure(Benchmark(code),directory) for code in ("D","E","F")}
    for code in REGIMES:
        results[code] = measure(RegimeStrategy(code),directory)
    for left,right in (("D","R1"),("R1","R2"),("E","R3"),("R3","R4"),("F","R5")):
        print(left+"/"+right,json.dumps(paired([results[left],results[right]])))
