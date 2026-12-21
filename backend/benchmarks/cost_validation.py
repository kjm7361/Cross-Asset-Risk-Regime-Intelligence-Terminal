"""Run from backend with python -m benchmarks.cost_validation. Validation only."""
import json
import re
import resource
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np

from app.regimes import HMM_CACHE
from app.research import costs
from app.research.benchmarks import Benchmark, REGISTRY, paired
from app.research.conditional import REGIMES, RegimeStrategy
from app.research.walkforward import Config, ROOT, Result, run

DIRECTORY = ROOT/"data/research/results"


def reference(result, code):
    phase = 5 if code in REGIMES else 4
    report = (ROOT/f"docs/MILESTONE_4_PHASE_{phase}_REPORT.md").read_text()
    ident = re.search(rf"^- {code} · ([a-f0-9-]+)", report, re.M)[1]
    path = DIRECTORY/f"phase{phase}"/f"{ident}.json"
    if not path.exists():
        return None
    prior = Result.model_validate_json(path.read_bytes())
    assert prior.config == result.config
    assert prior.provenance["snapshot"] == result.provenance["snapshot"]
    assert [e.actual for e in prior.executions] == [e.actual for e in result.executions]
    np.testing.assert_allclose([m.state.nav for m in prior.marks],
                               [m.state.nav for m in result.marks], rtol=1e-10)
    np.testing.assert_allclose([e.turnover for e in prior.executions],
                               [e.turnover for e in result.executions], atol=1e-10)
    return ident


def measure(code, schedule):
    strategy = RegimeStrategy(code) if code in REGIMES else Benchmark(code)
    config = Config(hmm=code in REGIMES)
    config = config.model_copy(update={"model":config.model.model_copy(update={"rebalance":schedule})})
    path = run(config, strategy)
    baseline = reference(path,code) if schedule == "monthly" else None
    ledger = 0.
    original = costs.settle

    def timed(*args):
        nonlocal ledger
        start = perf_counter()
        fill = original(*args)
        ledger += perf_counter()-start
        return fill

    start = perf_counter()
    with patch.object(costs,"settle",timed):
        result = costs.sensitivity(path)
    replay = perf_counter()-start
    assert [b.nav for b in result.scenarios[0].balances] == [m.state.nav for m in path.marks]
    assert [b.net_return for b in result.scenarios[0].balances] == [m.gross_return for m in path.marks]
    start = perf_counter()
    artifact = result.save(DIRECTORY/"phase6")
    serialization = perf_counter()-start
    assert Result.model_validate_json(artifact.read_bytes()) == result
    for s in result.scenarios:
        print(json.dumps(dict(strategy=code, schedule=schedule, experiment=str(path.experiment),
            baseline=baseline, seconds=path.seconds, replay=replay, ledger=ledger,
            serialization=serialization, size=artifact.stat().st_size,
            **s.model_dump(exclude={"balances","settlements"}))), flush=True)
    return result


if __name__ == "__main__":
    start = perf_counter()
    for schedule in ("monthly","quarterly"):
        pair = []
        for code in (*REGISTRY,*REGIMES):
            if code == "EB" and schedule == "quarterly":
                continue
            result = measure(code,schedule)
            if code in ("E","R3"):
                pair.append(result)
        print(json.dumps({schedule:paired(pair)}),flush=True)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(2**20 if sys.platform=="darwin" else 1024)
    print(json.dumps(dict(seconds=perf_counter()-start,peak_mib=peak,hits=HMM_CACHE.hits,misses=HMM_CACHE.misses)))
