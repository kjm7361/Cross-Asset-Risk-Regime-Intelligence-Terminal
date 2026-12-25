"""Content-verified local checkpoints, each containing one completed path."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from uuid import UUID

from .benchmarks import Benchmark
from .conditional import RegimeStrategy
from .costs import sensitivity
from .dataset import file_sha
from .evaluation import Evaluation, load_paths
from .selection import generate, LABEL
from .walkforward import Result, ROOT, Config, digest, frozen_reader, run

DIR = ROOT/"data/research/results/phase8"
PRIOR = ROOT/"data/research/results/phase7/88d917cc-7e20-4731-ae5f-00d9b910ca76.json"
PIN = "5b64a4bdf4f682d79c298689ff37fcac7508b55ecc4d309582c4116399b1fd40"
ENGINE = digest({str(p.relative_to(ROOT)):file_sha(p) for p in (ROOT/"backend/app").rglob("*.py")
                 if p.name not in {"robustness.py","robust_routes.py","stability.py","main.py"}})


def verified(check):
    reader = frozen_reader()
    for part in reader.manifest.partitions:
        if part.label in ("training","validation") and file_sha(reader.path/f"{part.label}.parquet")!=part.file_sha256:
            raise ValueError("invalid partition")
    if file_sha(PRIOR)!=PIN:
        raise ValueError("corrected Phase 7 artifact required")
    return reader,load_paths(reader,check),Evaluation.model_validate_json(PRIOR.read_bytes())


def comparator(c):
    model = Config().model.model_copy(update=dict(rebalance=c.config.model.rebalance,
        covariance_sessions=c.config.model.covariance_sessions))
    return Config(model=model,max_weight=c.config.max_weight)


def checkpoint(code,config,reader,base,check):
    check()
    if config==base[code].config:
        return base[code],dict(source="pinned")
    key = digest([ENGINE,PIN,reader.manifest.snapshot_id,reader.manifest.plan_sha256,code,
                  config.model_dump(mode="json"),base[code].provenance["versions"]])
    DIR.mkdir(parents=True,exist_ok=True)
    index = DIR/f"{key}.json"
    if index.exists():
        meta = json.loads(index.read_bytes())
        path = DIR/(str(UUID(meta["id"]))+".json")
        if meta["key"]!=key or file_sha(path)!=meta["sha"]:
            raise ValueError("corrupt checkpoint")
        result = Result.model_validate_json(path.read_bytes())
        if (result.config!=config or result.provenance["strategy"]!=code or
                result.provenance["snapshot"]!=reader.manifest.snapshot_id or
                result.marks[-1].day!=config.through or len(result.scenarios)!=5):
            raise ValueError("incompatible checkpoint")
        return result,meta
    strategy = Benchmark(code) if code=="E" else RegimeStrategy(code)
    strategy.ablation = True
    result = run(config,strategy)
    check()
    t = perf_counter()
    result = sensitivity(result)
    meta = dict(key=key,id=str(result.experiment),label=LABEL,accounting=perf_counter()-t,
                runtime=result.seconds,times=strategy.times)
    path = result.save(DIR)
    meta["sha"] = file_sha(path)
    temp = DIR/f"{result.experiment}.tmp"
    temp.write_text(json.dumps(meta))
    temp.replace(index)
    return result,meta


if __name__=="__main__":
    from ..regimes import HMM_CACHE
    t = perf_counter()
    reader,base,_ = verified(lambda:None)
    for i,c in enumerate(generate(reader.plan)[0]):
        for code,cfg in ((c.code,c.config),("E",comparator(c))):
            path,meta = checkpoint(code,cfg,reader,base,lambda:None)
            print(i,code,c.axis,c.value,path.available,sum(d.failure is not None for d in path.decisions),
                  round(path.seconds,2),HMM_CACHE.hits,HMM_CACHE.misses,flush=True)
    print(perf_counter()-t)
