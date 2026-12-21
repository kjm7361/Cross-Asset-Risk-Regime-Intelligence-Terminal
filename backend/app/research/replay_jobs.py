"""Bounded validation jobs for developers."""
from uuid import UUID, uuid4
from typing import Literal

from pydantic import StrictBool, Field, model_validator

from ..execution.jobs import Context, Jobs
from .benchmarks import Benchmark, Code, REGISTRY
from .conditional import REGIMES, RegimeCode, RegimeStrategy
from .costs import Proportional, sensitivity
from .schemas import Frozen
from .walkforward import Config, EqualWeight, FixedWeight, Result, Weights, frozen_reader, run


class Request(Frozen):
    experiment: UUID = Field(default_factory=uuid4)
    config: Config = Field(default_factory=Config)
    strategy: Code | RegimeCode | Literal["reference_equal", "reference_fixed"] = "reference_equal"
    cost: Proportional | None = None
    sensitivity: StrictBool = False
    weights: Weights | None = None

    @model_validator(mode="after")
    def check_strategy(self):
        if self.cost and self.sensitivity:
            raise ValueError("choose one policy or the full sensitivity grid")
        if self.strategy in REGIMES and not self.config.hmm:
            raise ValueError("regime strategies require hmm=true")
        if (self.strategy == "reference_fixed") != (self.weights is not None):
            raise ValueError("provide weights only for the fixed strategy")
        return self


class ReplayRoute:
    response_model = Result

    @staticmethod
    def endpoint(request):
        if request.strategy in REGIMES:
            strategy = RegimeStrategy(request.strategy)
        elif request.strategy in REGISTRY:
            strategy = Benchmark(request.strategy)
        else:
            strategy = EqualWeight() if request.weights is None else FixedWeight(request.weights)
        result = run(request.config, strategy).model_copy(update={"experiment": request.experiment})
        if request.sensitivity:
            return sensitivity(result)
        if request.cost:
            return sensitivity(result, (request.cost.bps,))
        return result


class ReplayTool:
    ident = "research.validation"
    route = ReplayRoute


def identity():
    reader = frozen_reader()
    return (reader.manifest.snapshot_id, *((reader.path / name).stat().st_mtime_ns
            for name in ("training.parquet", "validation.parquet")))


class ReplayJobs(Jobs):
    def __init__(self):
        super().__init__(workers=1, queue=2, max_bytes=16_000_000, timeout=120,
                         retention=900, identity=identity)
        self.max_result_bytes = 16_000_000

    def enqueue(self, request: Request, parent="local"):
        split = frozen_reader().plan.split.validation
        if not split.start <= request.config.through <= split.end:
            raise PermissionError("validation only")
        context = Context(experiment_id=str(request.experiment))
        return self.submit(ReplayTool, request.model_copy(deep=True), context, parent)

    def result(self, ident: str):
        with self.lock:
            row = self.lookup(ident)
            if row["status"] != "completed":
                raise ValueError(row["status"])
            return Result.model_validate_json(row["result"])
