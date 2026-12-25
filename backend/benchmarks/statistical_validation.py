"""Run the frozen validation evaluation and verify JSON reconstruction."""
import json
import resource
import sys
from time import perf_counter

from app.research.evaluation import evaluate, Evaluation, ROOT

if __name__ == "__main__":
    result = evaluate(progress=lambda s:print(s,flush=True))
    destination = ROOT/"data/research/results/phase7"
    destination.mkdir(exist_ok=True,parents=True)
    start = perf_counter()
    path = destination/f"{result.experiment}.json"
    with path.open("x") as out:
        out.write(result.model_dump_json())
    seconds = perf_counter()-start
    assert Evaluation.model_validate_json(path.read_bytes())==result
    print(result.label,path,result.seconds,seconds,path.stat().st_size)
    for key,c in result.hypotheses.items():
        print(key,c.primary.model_dump(exclude={"bins","counts"}),c.adjusted,c.exclusions)
    print("peak MiB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1048576 if sys.platform=="darwin" else 1024))
