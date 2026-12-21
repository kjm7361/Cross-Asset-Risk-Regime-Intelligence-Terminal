"""Run from backend with python -m benchmarks.conventional."""
import json
import resource
import sys

import numpy as np

from app.execution.matrices import MATRIX_CACHE
from app.research.benchmarks import REGISTRY, Benchmark, paired
from app.research.walkforward import Config, ROOT, Result, run


def summary(result):
    nav = np.array([result.config.wealth]+[m.state.nav for m in result.marks if m.state])
    returns = [m.gross_return for m in result.marks if m.eligible_for_inference]
    return dict(final=nav[-1], gross=nav[-1]/nav[0]-1, volatility=np.std(returns,ddof=1)*np.sqrt(252),
                drawdown=min(nav/np.maximum.accumulate(nav)-1),
                turnover=sum(x.turnover or 0 for x in result.executions),
                scheduled=len(result.decisions), failed=sum(d.failure is not None for d in result.decisions),
                filled=sum(x.actual is not None for x in result.executions),
                delayed=sum(bool(x.delayed) for x in result.executions),
                cancelled=sum(x.status=="cancelled" for x in result.executions),
                missing=sum(bool(m.missing) for m in result.marks),
                fallback=sum(bool(d.target and d.target.fallback) for d in result.decisions),
                violations=sum(d.failure_code=="infeasible_allocation" for d in result.decisions),
                valid=result.available)


if __name__ == "__main__":
    directory = ROOT/"data/research/results/phase4"
    results = []
    for code in REGISTRY:
        strategy = Benchmark(code)
        hits, misses = MATRIX_CACHE.hits, MATRIX_CACHE.misses
        result = run(Config(), strategy)
        path = result.save(directory)
        assert Result.model_validate_json(path.read_bytes()) == result
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform=="darwin" else 1024)
        print(code, path.stem, json.dumps(summary(result)), strategy.times, result.seconds,
              peak, MATRIX_CACHE.hits-hits, MATRIX_CACHE.misses-misses, flush=True)
        if code != "EB":
            results.append(result)
    print(paired(results))
