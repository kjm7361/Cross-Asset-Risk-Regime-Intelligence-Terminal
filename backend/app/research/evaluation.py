"""Fixed development evaluation. No caller-supplied strategy, model, date or file."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import UUID,uuid4
import subprocess

import numpy as np
import pandas as pd
from pydantic import FiniteFloat, JsonValue

from .benchmarks import paired
from .forecast_scores import (covariance_rows, exceptions, normalization, research_returns, tail_rows)
from .inference import Contrast, compare, holm
from .performance import Performance, align, performance, scenario
from .schemas import Frozen
from .validation_inputs import MONTHLY
from .walkforward import ROOT, Config, Result, digest, frozen_reader

LABEL = "VALIDATION-ONLY · EXPLORATORY OR DEVELOPMENT EVIDENCE · NOT A CONFIRMATORY RESULT"
SOURCE = digest({p.name:sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")})


class Evaluation(Frozen):
    label: str = LABEL
    experiment: UUID
    dataset_id: str
    provenance: dict[str,JsonValue]
    performance: dict[str,Performance]
    hypotheses: dict[Literal["H1","H2","H3","H4","H5"],Contrast]
    economic: dict[str,JsonValue]
    tail: dict[str,JsonValue]
    seconds: dict[str,FiniteFloat]


def load_paths(reader,check):
    paths = {}
    for code,(uid,expected) in MONTHLY.items():
        check()
        source = ROOT/"data/research/results/phase6"/f"{uid}.json"
        data = source.read_bytes()
        if sha256(data).hexdigest()!=expected:
            raise ValueError("Phase 6 artifact digest mismatch")
        path = Result.model_validate_json(data)
        if (str(path.experiment)!=uid or path.provenance["strategy"]!=code or
                path.provenance["snapshot"]!=reader.manifest.snapshot_id or
                path.config!=Config(hmm=code.startswith("R")) or
                [s.policy.bps for s in path.scenarios]!=[0,5,10,25,50]):
            raise ValueError("incompatible experiment")
        paths[code] = path
    paired([paths[k] for k in ("E","R1","R2","R3")])
    return paths


def economic(paths,primary):
    r,e = [scenario(paths[k],10) for k in ("R3","E")]
    result = dict(threshold=.10,gross_gap=r.gross.cumulative-e.gross.cumulative,
                  net_gap=r.net.cumulative-e.net.cumulative,fees_gap=r.paid-e.paid,
                  turnover_gap=r.turnover-e.turnover,adverse_gap=scenario(paths["R3"],25).net.cumulative
                  -scenario(paths["E"],25).net.cumulative)
    if primary.p is None:
        return dict(result,status="INCONCLUSIVE")
    return dict(result,positive=primary.effect>0,excess=primary.effect-.10,
                exceeds=primary.effect>.10,lower_exceeds=primary.lower>.10,
                interval_above_zero=primary.interval[0]>0,interval_below_margin=primary.interval[1]<.10,
                nominal_evidence=primary.p<=.05)


def evaluate(check=lambda:None, progress=lambda stage:None, experiment=None):
    start = perf_counter()
    times = {}
    reader = frozen_reader()
    plan = reader.plan
    auth = dict(split_id=plan.split.id,configuration_hash=reader.manifest.plan_sha256,purpose="phase7-validation")
    paths = load_paths(reader,check)
    e = paths["E"]
    training = reader.decision(as_of=plan.split.training.end,**auth)
    marks = reader.validation_marks(through=plan.split.validation.end,**auth)[list(plan.universe.primary)]
    if list(marks.index.date)!=[m.day for m in e.marks]:
        raise ValueError("incomplete trading calendar")
    returns = research_returns(marks)
    mean,scale = normalization(training.simple_returns)
    spy = pd.concat([training.simple_returns.SPY,returns.SPY])
    # Restore trailing SPY volatility at the boundary without scoring that interval.
    spy.loc[marks.index[0]] = marks.SPY.iloc[0]/training.prices.SPY.iloc[-1]-1
    vol = spy.rolling(20).std()
    threshold = float(vol.loc[:plan.split.training.end].quantile(.80))
    high = (vol.shift(1)>threshold).reindex(marks.index)
    high.index = high.index.date
    times["inputs"] = perf_counter()-start
    progress("performance")
    t = perf_counter()
    table = {k:performance(path,e,high) for k,path in paths.items()}
    times["metrics"] = perf_counter()-t
    t = perf_counter()
    rows = {key:align(paths["R3"],e,bps) for key,bps in (("H1",10),("H4",25))}
    times["alignment"] = perf_counter()-t
    t = perf_counter()
    for key in ("H2","H5"):
        rows[key] = covariance_rows(paths,returns,mean,scale,key)
    times["covariance"] = perf_counter()-t
    progress("daily forecasts")
    t = perf_counter()
    rows["H3"] = tail_rows(reader,paths,returns,auth,check)
    tail = {name:exceptions(rows["H3"],name) for name in ("gaussian","mixture")}
    times["tail"] = perf_counter()-t
    contrasts = {}
    for key in sorted(rows):
        progress(key)
        t = perf_counter()
        contrasts[key] = compare(key,rows[key],check)
        times[key] = perf_counter()-t
    adjusted = holm({k:v.primary.p for k,v in contrasts.items() if k!="H1"})
    for key,p in adjusted.items():
        contrasts[key] = contrasts[key].model_copy(update={"adjusted":p})
    meta = dict(source=SOURCE,inputs={k:list(v) for k,v in MONTHLY.items()},
                revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                snapshot=reader.manifest.snapshot_id,plan=reader.manifest.plan_sha256,
                assets=list(plan.universe.primary),training_mean=mean.tolist(),scale=scale,
                threshold=threshold,settings=plan.evaluation.model_dump(mode="json"),
                bootstrap_seed=plan.bootstrap_seed,versions=e.provenance["versions"])
    times["total"] = perf_counter()-start
    return Evaluation(experiment=experiment or uuid4(),dataset_id=plan.dataset.dataset_id,
        provenance=meta,performance=table,hypotheses=contrasts,economic=economic(paths,contrasts["H1"].primary),
        tail=tail,seconds=times)
